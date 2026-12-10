#!/usr/bin/env python3
"""
Prueba del broker mínimo y del cliente MQTT, por protocolo.

No usa paho ni Mosquitto: arranca `mini_broker.py` en un hilo, en un puerto
libre de localhost, y habla con él usando `mqtt_min.py`, que es el mismo
cliente que va al ESP32. Comprueba lo que el proyecto necesita de verdad:

  1. Sin credenciales o con credenciales malas no se entra.
  2. Un cliente se suscribe y otro publica; el mensaje llega entero.
  3. QoS 1: el publicador recibe su PUBACK.
  4. Los comodines + y # reparten donde toca y no donde no toca.
  5. Un mensaje retenido se entrega al suscribirse tarde, con retain=1.
  6. Una carga vacía con retain borra el mensaje retenido.
  7. PINGREQ recibe PINGRESP.
  8. Un paquete basura cierra esa conexión pero no tumba el broker.

USO
    python3 prueba_mini_broker.py
Sale con 0 si todo pasa y 1 si algo falla.

ASIX2 0379 · Sprint 3 (IOT) · Grupo 6
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mini_broker import Broker, PINGREQ, PINGRESP  # noqa: E402
from mqtt_min import ClienteMQTT, ErrorMQTT  # noqa: E402

USUARIOS = {"tarraco-app": "app-de-laboratorio", "barrera-sim": "barrera-de-laboratorio"}

fallos: list[str] = []
comprobaciones = 0


def comprueba(nombre: str, condicion: bool, detalle: str = "") -> None:
    global comprobaciones
    comprobaciones += 1
    if condicion:
        print(f"  ok     {nombre}")
    else:
        fallos.append(f"{nombre}: {detalle}" if detalle else nombre)
        print(f"  FALLO  {nombre}  {detalle}")


def mensajes(cliente: ClienteMQTT) -> list[tuple[str, bytes, int, bool]]:
    recibidos: list[tuple[str, bytes, int, bool]] = []
    cliente.al_recibir = lambda tema, carga, qos, retain: recibidos.append((tema, carga, qos, retain))
    return recibidos


def espera(cliente: ClienteMQTT, segundos: float = 3.0) -> None:
    """Da tiempo a que lleguen mensajes, atendiendo el socket."""
    fin = time.time() + segundos
    while time.time() < fin:
        cliente.bucle(0.05)


def main() -> int:
    broker = Broker("127.0.0.1", 0, USUARIOS, verboso=False).arranca()
    print(f"broker de prueba en 127.0.0.1:{broker.puerto}\n")

    try:
        print("== 1. Autenticación ==")
        anonimo = ClienteMQTT("anonimo", "127.0.0.1", broker.puerto)
        try:
            anonimo.conectar(espera=3)
            comprueba("sin usuario no se entra", False, "ha conectado")
        except ErrorMQTT as exc:
            comprueba("sin usuario no se entra", "usuario o contraseña" in str(exc), str(exc))
        anonimo.cerrar()

        malo = ClienteMQTT("malo", "127.0.0.1", broker.puerto, "tarraco-app", "no-es-la-buena")
        try:
            malo.conectar(espera=3)
            comprueba("con contraseña mala no se entra", False, "ha conectado")
        except ErrorMQTT as exc:
            comprueba("con contraseña mala no se entra", "usuario o contraseña" in str(exc), str(exc))
        malo.cerrar()

        app = ClienteMQTT("app-prueba", "127.0.0.1", broker.puerto, "tarraco-app", USUARIOS["tarraco-app"])
        app.conectar(espera=3)
        comprueba("con credenciales buenas se entra", app.conectado)

        barrera = ClienteMQTT("barrera-prueba", "127.0.0.1", broker.puerto, "barrera-sim", USUARIOS["barrera-sim"])
        barrera.conectar(espera=3)
        comprueba("el segundo cliente también entra", barrera.conectado)

        print("\n== 2. Suscripción y entrega QoS 1 ==")
        ordenes = mensajes(barrera)
        qos_concedido = barrera.suscribir("tarraco/barrera/1/obre", qos=1)
        comprueba("SUBACK concede QoS 1", qos_concedido == 1, f"concedido={qos_concedido}")

        # El id de paquete ya no es 1: si el cliente leyera el byte
        # equivocado del SUBACK, devolvería el id en vez del QoS concedido.
        otro_qos = barrera.suscribir("tarraco/barrera/1/evento", qos=1)
        comprueba("SUBACK con otro id también concede QoS 1", otro_qos == 1, f"concedido={otro_qos}")

        estados = mensajes(app)
        app.suscribir("tarraco/barrera/+/estado", qos=1)

        carga = b'{"accion":"abrir","matricula":"4821KJM"}'
        pid = app.publicar("tarraco/barrera/1/obre", carga, qos=1)
        comprueba("el publicador recibe PUBACK", pid > 0, f"pid={pid}")

        espera(barrera)
        comprueba("la orden llega a la barrera", len(ordenes) == 1, f"recibidos={len(ordenes)}")
        if ordenes:
            tema, recibida, qos, retain = ordenes[0]
            comprueba("el tema es el de la orden", tema == "tarraco/barrera/1/obre", tema)
            comprueba("la carga llega byte a byte", recibida == carga, repr(recibida))
            comprueba("la orden llega con QoS 1", qos == 1, f"qos={qos}")
            comprueba("la orden no viene retenida", retain is False, f"retain={retain}")

        print("\n== 3. Comodines y aislamiento entre parkings ==")
        app.publicar("tarraco/barrera/1/estado", b'{"estado":"abierta"}', qos=1, retain=True)
        espera(app)
        comprueba("el comodín + recibe el estado", len(estados) == 1, f"recibidos={len(estados)}")
        if estados:
            # MQTT 3.1.1: la entrega a una suscripción que ya existía lleva
            # retain=0. El retain=1 se reserva para el mensaje que se entrega
            # al crear la suscripción (lo comprueba el apartado 4).
            comprueba("la entrega viva no lleva retain", estados[0][3] is False, f"retain={estados[0][3]}")

        ordenes.clear()
        estados.clear()
        app.publicar("tarraco/barrera/2/obre", b'{"accion":"abrir","matricula":"9999ZZZ"}', qos=1)
        espera(barrera)
        comprueba("la barrera del 1 no ve la orden del 2", len(ordenes) == 0, f"recibidos={len(ordenes)}")

        app2 = ClienteMQTT("app-todos", "127.0.0.1", broker.puerto, "tarraco-app", USUARIOS["tarraco-app"])
        app2.conectar(espera=3)
        recibidos_todos = mensajes(app2)
        app2.suscribir("tarraco/#", qos=0)
        # Al suscribirse a tarraco/# llegan también los retenidos que ya
        # había, y lo hacen después del SUBACK. Por eso no se cuenta "cuántos
        # llegan" sino cuántos son del tema del evento: así la prueba no puede
        # pasar por el retenido de otro tema.
        carga_evento = b'{"evento":"abierta"}'
        app.publicar("tarraco/barrera/2/evento", carga_evento, qos=0)
        espera(app2)
        del_evento = [r for r in recibidos_todos if r[0] == "tarraco/barrera/2/evento"]
        comprueba("el comodín # recibe el evento",
                  len(del_evento) == 1 and del_evento[0][1] == carga_evento,
                  f"del_evento={del_evento}")
        comprueba("el evento llega una sola vez", len(del_evento) == 1, f"veces={len(del_evento)}")
        app2.desconectar()

        print("\n== 4. Mensaje retenido para un suscriptor tardío ==")
        app.publicar("tarraco/barrera/3/estado", b'{"estado":"cerrada","parking":3}', qos=1, retain=True)
        espera(app, 0.5)

        tardio = ClienteMQTT("tardio", "127.0.0.1", broker.puerto, "tarraco-app", USUARIOS["tarraco-app"])
        tardio.conectar(espera=3)
        recibidos_tardio = mensajes(tardio)
        tardio.suscribir("tarraco/barrera/3/estado", qos=1)
        espera(tardio)
        comprueba("el suscriptor tardío recibe el retenido", len(recibidos_tardio) == 1, f"recibidos={len(recibidos_tardio)}")
        if recibidos_tardio:
            comprueba("el retenido llega con retain=1", recibidos_tardio[0][3] is True)
            comprueba("el retenido conserva la carga", recibidos_tardio[0][1] == b'{"estado":"cerrada","parking":3}')

        print("\n== 5. Borrado del retenido con carga vacía ==")
        app.publicar("tarraco/barrera/3/estado", b"", qos=1, retain=True)
        espera(app, 0.5)
        nuevo = ClienteMQTT("nuevo", "127.0.0.1", broker.puerto, "tarraco-app", USUARIOS["tarraco-app"])
        nuevo.conectar(espera=3)
        recibidos_nuevo = mensajes(nuevo)
        nuevo.suscribir("tarraco/barrera/3/estado", qos=1)
        espera(nuevo, 0.5)
        comprueba("el retenido borrado no se entrega", len(recibidos_nuevo) == 0, f"recibidos={len(recibidos_nuevo)}")
        nuevo.desconectar()
        tardio.desconectar()

        print("\n== 6. PING ==")
        app._envia(bytes((PINGREQ << 4, 0)))
        respuesta = app._espera_paquete(PINGRESP, 3)
        comprueba("PINGREQ recibe PINGRESP", respuesta is not None)

        print("\n== 7. Paquete basura ==")
        import socket as _socket

        basura = _socket.create_connection(("127.0.0.1", broker.puerto), timeout=2)
        basura.sendall(b"\x00\x00")  # tipo 0, no es CONNECT
        basura.settimeout(2)
        try:
            resto = basura.recv(16)
        except OSError:
            resto = b""
        basura.close()
        comprueba("el broker cierra la conexión basura", resto == b"", repr(resto))

        sano = ClienteMQTT("sano", "127.0.0.1", broker.puerto, "tarraco-app", USUARIOS["tarraco-app"])
        sano.conectar(espera=3)
        comprueba("el broker sigue vivo después de la basura", sano.conectado)
        sano.desconectar()

        app.desconectar()
        barrera.desconectar()

    finally:
        broker.para()

    print("\n== Resumen ==")
    if fallos:
        print(f"{len(fallos)} de {comprobaciones} comprobaciones han fallado:")
        for fallo in fallos:
            print("  -", fallo)
        return 1
    print(f"{comprobaciones} comprobaciones, todas en verde.")
    print("Cubre el contrato MQTT del proyecto; NO cubre TLS ni la ACL de Mosquitto.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
