#!/usr/bin/env python3
"""Prueba de los reintentos de conexión del firmware, sin placa.

Comprueba los dos fallos que dejaron la placa sin servo el 18/12/2026:

  1. El broker (o la red) todavía no está cuando arranca la placa: el
     firmware no se rinde con `return 2`; sigue intentándolo y conecta en
     cuanto el broker aparece.
  2. El broker se cae a mitad de sesión: el firmware lo nota, reconecta solo
     (aunque el primer intento falle), se vuelve a suscribir y obedece una
     orden de apertura nueva.

Usa CPython sobre el firmware real (`cliente_barrera.py`, `mqtt_min.py`,
`barrera.py` con el `machine` falso) y el broker mínimo del laboratorio.
El PWM es falso: se comprueba el pulso calculado (1.500.000 ns a 90°), no el
giro del servo.

USO
    python3 esp32/prueba_reconexion_en_pc.py

ASIX2 0379 · Sprint 3 (IOT) · Grupo 6
"""

from __future__ import annotations

import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
SPRINT = BASE.parent
sys.path.insert(0, str(SPRINT / "mqtt"))

from mini_broker import Broker  # noqa: E402
from mqtt_min import ClienteMQTT  # noqa: E402

USUARIOS = {"tarraco-app": "app-integracion", "barrera-sim": "barrera-integracion"}
PULSO_ABIERTO = "[PWM] duty_ns=1500000"


class Salida:
    """Lee la salida del firmware en un hilo y permite esperar por una línea."""

    def __init__(self, proceso: subprocess.Popen) -> None:
        self.proceso = proceso
        self.lineas: list[str] = []
        self._hilo = threading.Thread(target=self._lee, daemon=True)
        self._hilo.start()

    def _lee(self) -> None:
        assert self.proceso.stdout is not None
        for linea in self.proceso.stdout:
            self.lineas.append(linea.rstrip("\n"))
        self.proceso.wait()

    def espera(self, fragmento: str, timeout: float, desde: int = 0) -> int:
        """Devuelve el índice siguiente a la línea encontrada, o -1."""
        fin = time.time() + timeout
        while time.time() < fin:
            for i in range(desde, len(self.lineas)):
                if fragmento in self.lineas[i]:
                    return i + 1
            time.sleep(0.05)
        return -1

    def texto(self) -> str:
        return "\n".join(self.lineas)


def puerto_libre() -> int:
    """Un puerto TCP libre en 127.0.0.1 (se cierra enseguida para el broker)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    puerto = sock.getsockname()[1]
    sock.close()
    return puerto


def arranca_firmware(puerto: int, limite: int) -> Salida:
    orden = [
        sys.executable, "-u", str(BASE / "arranca_en_pc.py"),
        "--usuario", "barrera-sim",
        "--contrasena", USUARIOS["barrera-sim"],
        "--host", "127.0.0.1",
        "--puerto", str(puerto),
        "--sin-tls",
        "--parking", "1",
        "--segundos", "1",
        "--tiempo-limite", str(limite),
    ]
    proceso = subprocess.Popen(
        orden,
        cwd=str(SPRINT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    return Salida(proceso)


def cierra(firmware: Salida | None) -> None:
    if firmware is None:
        return
    if firmware.proceso.poll() is None:
        firmware.proceso.terminate()
        try:
            firmware.proceso.wait(timeout=5)
        except subprocess.TimeoutExpired:
            firmware.proceso.kill()


def main() -> int:
    fallos: list[str] = []
    comprobaciones = 0

    def comprueba(nombre: str, condicion: bool, detalle: str = "") -> None:
        nonlocal comprobaciones
        comprobaciones += 1
        if condicion:
            print(f"  ok     {nombre}")
        else:
            fallos.append(f"{nombre}: {detalle}" if detalle else nombre)
            print(f"  FALLO  {nombre}  {detalle}")

    # ------------------------------------------------------------------
    print("== 1. El broker no está cuando arranca la placa (arranca tarde) ==")
    puerto = puerto_libre()
    firmware = arranca_firmware(puerto, 14)
    broker = None
    app = None
    try:
        time.sleep(2.0)
        comprueba("el firmware sigue vivo sin broker",
                  firmware.proceso.poll() is None,
                  f"código={firmware.proceso.poll()}: {firmware.texto()}")
        broker = Broker("127.0.0.1", puerto, USUARIOS, verboso=False).arranca()
        pos = firmware.espera("[MQTT] estado publicado: cerrada", 10)
        comprueba("reintenta y conecta cuando aparece el broker", pos > 0,
                  firmware.texto())

        app = ClienteMQTT("app-reconexion-a", "127.0.0.1", puerto,
                          "tarraco-app", USUARIOS["tarraco-app"])
        app.conectar(espera=5)
        app.al_recibir = lambda *_a: None
        base = pos
        app.publicar("tarraco/barrera/1/obre",
                     '{"accion":"abrir","matricula":"1111AAA"}', qos=1)
        pos = firmware.espera("[BARRERA] abierta matricula=1111AAA", 5, base)
        comprueba("y obedece la orden de apertura", pos > 0, firmware.texto())
        # El pulso se escribe antes de la línea [BARRERA] abierta: se busca
        # desde el estado publicado, no desde la apertura.
        pos = firmware.espera(PULSO_ABIERTO, 2, base)
        comprueba("el servo recibe el pulso de 90 grados", pos > 0, firmware.texto())

        app.desconectar()
        app = None
        codigo = firmware.proceso.wait(timeout=20)
        comprueba("termina con código 0", codigo == 0, f"código={codigo}")
        comprueba("no hay trazas de error de Python",
                  "Traceback" not in firmware.texto(), firmware.texto())
    finally:
        if app is not None:
            app.desconectar()
        cierra(firmware)
        if broker is not None:
            broker.para()

    # ------------------------------------------------------------------
    print("\n== 2. El broker se cae a mitad de sesión y vuelve ==")
    puerto = puerto_libre()
    broker = Broker("127.0.0.1", puerto, USUARIOS, verboso=False).arranca()
    firmware = arranca_firmware(puerto, 12)
    app = None
    try:
        pos = firmware.espera("[MQTT] estado publicado: cerrada", 10)
        comprueba("conecta al arrancar", pos > 0, firmware.texto())

        broker.para()
        broker = None
        pos = firmware.espera("[MQTT] conexion perdida", 5, pos)
        comprueba("el firmware detecta la caída", pos > 0, firmware.texto())

        time.sleep(1.0)
        broker = Broker("127.0.0.1", puerto, USUARIOS, verboso=False).arranca()
        pos = firmware.espera("[MQTT] estado publicado: cerrada", 12, pos)
        comprueba("vuelve a conectar solo y republica el estado", pos > 0,
                  firmware.texto())

        app = ClienteMQTT("app-reconexion-b", "127.0.0.1", puerto,
                          "tarraco-app", USUARIOS["tarraco-app"])
        app.conectar(espera=5)
        app.al_recibir = lambda *_a: None
        app.publicar("tarraco/barrera/1/obre",
                     '{"accion":"abrir","matricula":"2222BBB"}', qos=1)
        pos = firmware.espera("[BARRERA] abierta matricula=2222BBB", 5, pos)
        comprueba("y obedece órdenes después de reconectar", pos > 0,
                  firmware.texto())
        app.desconectar()
        app = None

        codigo = firmware.proceso.wait(timeout=20)
        comprueba("termina con código 0", codigo == 0, f"código={codigo}")
        comprueba("no hay trazas de error de Python",
                  "Traceback" not in firmware.texto(), firmware.texto())
    finally:
        if app is not None:
            app.desconectar()
        cierra(firmware)
        if broker is not None:
            broker.para()

    print("\n== 3. Error de socket en el camino TLS de MicroPython → ErrorMQTT ==")
    import socket as _socket

    from mqtt_min import ErrorMQTT as _ErrorMQTT

    a, b = _socket.socketpair()
    b.send(b"x")  # deja `a` con datos: poll() dice que hay algo que leer

    class SockFalso:
        """Lo justo de un SSLSocket de MicroPython: read() y close(), sin recv."""

        def __init__(self) -> None:
            self.cerrado = False

        def read(self, _n: int) -> bytes:
            raise OSError(104, "Connection reset by peer")

        def close(self) -> None:
            self.cerrado = True

    cliente = ClienteMQTT("x", "127.0.0.1")
    cliente._sock = SockFalso()
    cliente._crudo = a
    cliente.conectado = True
    capturado = None
    try:
        cliente._recibe(0.2)
    except _ErrorMQTT as exc:
        capturado = exc
    except OSError as exc:
        capturado = None
        print(f"  OSError crudo: {exc!r}")
    comprueba("un OSError de lectura llega como ErrorMQTT", capturado is not None,
              repr(capturado))
    comprueba("el cliente queda desconectado tras el error", cliente.conectado is False,
              repr(cliente.conectado))
    b.close()
    a.close()

    print("\n== Resumen ==")
    if fallos:
        print(f"{comprobaciones} comprobaciones, {len(fallos)} fallos:")
        for fallo in fallos:
            print("  -", fallo)
        return 1
    print(f"{comprobaciones} comprobaciones, todas en verde.")
    print("Cubre los reintentos de WiFi/broker y la reconexión en el bucle; NO")
    print("cubre la asociación real al AP ni el giro del servo (placa).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
