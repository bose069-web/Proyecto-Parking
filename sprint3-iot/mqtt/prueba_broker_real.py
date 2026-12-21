#!/usr/bin/env python3
"""
Prueba contra el Mosquitto real del Sprint 3, con TLS y ACL de verdad.

Es el mismo cliente MQTT que va en el ESP32 (`mqtt_min.py`), sin paho y sin
`umqtt`, hablando con el broker de la VM por la IP del aula. Comprueba el
contrato completo y termina con el número de fallos:

  1. Los dos usuarios conectan por TLS con la CA del grupo.
  2. `tarraco-app` publica la orden y `barrera-sim` la recibe.
  3. `barrera-sim` publica el estado (retenido) y `tarraco-app` lo recibe.
  4. Con una CA ajena la conexión se rechaza (el TLS no es decorativo).
  5. El estado retenido se entrega a quien se suscribe después.

USO
    export MQTT_HOST=192.168.98.16
    export MQTT_CA=/ruta/a/ca.crt
    export MQTT_PASS_APP=... MQTT_PASS_BARRERA=...
    python3 mqtt/prueba_broker_real.py

Sale con 0 si todo pasa. Sin MQTT_CA no arranca: no hay opción de saltarse la
verificación del certificado.

ASIX2 0379 · Sprint 3 (IOT) · Grupo 6
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mqtt_min import ClienteMQTT, ErrorMQTT  # noqa: E402

HOST = os.environ.get("MQTT_HOST", "192.168.98.16")
PUERTO = int(os.environ.get("MQTT_PORT", "8883"))
CA = os.environ.get("MQTT_CA", "")
PASS_APP = os.environ.get("MQTT_PASS_APP", "")
PASS_BARRERA = os.environ.get("MQTT_PASS_BARRERA", "")

fallos: list[str] = []
pruebas = 0


def comprueba(nombre: str, condicion: bool, detalle: str = "") -> None:
    global pruebas
    pruebas += 1
    if condicion:
        print(f"  ok     {nombre}")
    else:
        fallos.append(f"{nombre}: {detalle}" if detalle else nombre)
        print(f"  FALLO  {nombre}  {detalle}")


def atiende(cliente: ClienteMQTT, segundos: float) -> None:
    fin = time.time() + segundos
    while time.time() < fin:
        cliente.bucle(0.05)


def ca_ajena() -> str | None:
    """Genera una CA que no tiene nada que ver con la del broker."""
    if shutil.which("openssl") is None:
        return None
    carpeta = tempfile.mkdtemp(prefix="ca-ajena-")
    cert = str(Path(carpeta) / "ca-ajena.crt")
    clave = str(Path(carpeta) / "ca-ajena.key")
    resultado = subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
         "-keyout", clave, "-out", cert, "-days", "1", "-subj", "/CN=otra-ca"],
        capture_output=True, text=True,
    )
    return cert if resultado.returncode == 0 else None


def main() -> int:
    if not CA or not Path(CA).is_file():
        sys.stderr.write(
            "ERROR: falta MQTT_CA o el fichero no existe.\n"
            "       Es el ca.crt que genera crea-credencials.sh en la VM:\n"
            "       export MQTT_CA=/ruta/a/ca.crt\n"
        )
        return 2
    if not PASS_APP or not PASS_BARRERA:
        sys.stderr.write("ERROR: faltan MQTT_PASS_APP y MQTT_PASS_BARRERA.\n")
        return 2

    print(f"broker: {HOST}:{PUERTO} · CA: {CA}")

    # -- 1. TLS con la CA del grupo ---------------------------------------
    print("\n== 1. Conexión por TLS con la CA del grupo ==")
    barrera = ClienteMQTT("prueba-barrera-1", HOST, PUERTO, "barrera-sim", PASS_BARRERA,
                          tls=True, ca=CA)
    app = ClienteMQTT("prueba-app", HOST, PUERTO, "tarraco-app", PASS_APP, tls=True, ca=CA)
    try:
        barrera.conectar(espera=10)
        app.conectar(espera=10)
        comprueba("barrera-sim conecta por TLS", barrera.conectado)
        comprueba("tarraco-app conecta por TLS", app.conectado)
    except ErrorMQTT as exc:
        print(f"  FALLO  no se puede conectar: {exc}")
        return 1

    # -- 2. Orden y estado -------------------------------------------------
    print("\n== 2. La orden va y el estado vuelve ==")
    recibidas: list[tuple[str, dict]] = []
    estados: list[tuple[str, dict, bool]] = []
    barrera.al_recibir = lambda t, c, q, r: recibidas.append((t, json.loads(c.decode())))
    app.al_recibir = lambda t, c, q, r: estados.append((t, json.loads(c.decode()), r))

    comprueba("tarraco-app se suscribe al estado",
              app.suscribir("tarraco/barrera/1/estado") == 1)
    comprueba("barrera-sim se suscribe a las órdenes",
              barrera.suscribir("tarraco/barrera/1/obre") == 1)

    app.publicar("tarraco/barrera/1/obre",
                 '{"accion":"abrir","matricula":"4821KJM"}', qos=1)
    atiende(barrera, 4)
    comprueba("la orden llega a la barrera", len(recibidas) == 1, str(recibidas))
    if recibidas:
        comprueba("la orden lleva la matrícula",
                  recibidas[0][1].get("matricula") == "4821KJM", str(recibidas[0]))

    barrera.publicar("tarraco/barrera/1/estado",
                     '{"estado":"abierta","matricula":"4821KJM"}', qos=1, retain=True)
    atiende(app, 4)
    # Al suscribirse llega primero el retenido que hubiera de antes (por
    # ejemplo, el del simulador o el de una pasada anterior). El estado nuevo
    # es el último o, como mínimo, uno de los recibidos: se busca por valor,
    # no por posición.
    comprueba("el estado llega a la aplicación", len(estados) >= 1, str(estados))
    abierta = next((e for e in estados if e[1].get("estado") == "abierta"), None)
    comprueba("el estado dice abierta", abierta is not None, str(estados))
    if abierta is not None:
        comprueba("el estado abierta lleva la matrícula",
                  abierta[1].get("matricula") == "4821KJM", str(abierta))

    # -- 3. Retenido para un suscriptor tardío -----------------------------
    print("\n== 3. El retenido se entrega al que llega después ==")
    tarde = ClienteMQTT("prueba-tarde", HOST, PUERTO, "tarraco-app", PASS_APP,
                        tls=True, ca=CA)
    tarde.conectar(espera=10)
    vistos: list[tuple[str, dict, bool]] = []
    tarde.al_recibir = lambda t, c, q, r: vistos.append((t, json.loads(c.decode()), r))
    tarde.suscribir("tarraco/barrera/1/estado")
    atiende(tarde, 3)
    comprueba("el suscriptor tardío recibe el estado retenido", len(vistos) >= 1, str(vistos))
    if vistos:
        comprueba("y viene marcado como retenido", vistos[0][2] is True, str(vistos[0]))
    tarde.desconectar()

    # Limpieza: la prueba deja un estado retenido "abierta" que no es real.
    # Se borra el retenido (carga vacía con retain) para que el broker no
    # enseñe un estado falso; la placa publicará el suyo al conectar.
    barrera.publicar("tarraco/barrera/1/estado", b"", qos=1, retain=True)

    app.desconectar()
    barrera.desconectar()

    # -- 4. TLS negativo ---------------------------------------------------
    print("\n== 4. Con una CA ajena no se entra ==")
    otra = ca_ajena()
    if otra is None:
        print("  AVISO: sin openssl no se puede generar la CA ajena; se omite.")
    else:
        intruso = ClienteMQTT("prueba-intruso", HOST, PUERTO, "tarraco-app", PASS_APP,
                              tls=True, ca=otra)
        try:
            intruso.conectar(espera=8)
            comprueba("con una CA ajena la conexión se rechaza", False,
                      "ha conectado con una CA que no es la del broker")
            intruso.cerrar()
        except ErrorMQTT as exc:
            comprueba("con una CA ajena la conexión se rechaza",
                      "fallo de TLS" in str(exc), str(exc))

    # -- 5. Sin credenciales ----------------------------------------------
    print("\n== 5. Sin credenciales no se entra ==")
    anonimo = ClienteMQTT("prueba-anonimo", HOST, PUERTO, tls=True, ca=CA)
    try:
        anonimo.conectar(espera=8)
        comprueba("sin usuario el broker rechaza", False, "ha conectado sin usuario")
        anonimo.cerrar()
    except ErrorMQTT as exc:
        comprueba("sin usuario el broker rechaza",
                  "rechaza la conexión" in str(exc), str(exc))

    print()
    if fallos:
        print(f"{len(fallos)} de {pruebas} comprobaciones han fallado:")
        for fallo in fallos:
            print("  -", fallo)
        return 1
    print(f"{pruebas} comprobaciones, todas en verde, contra el Mosquitto real.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
