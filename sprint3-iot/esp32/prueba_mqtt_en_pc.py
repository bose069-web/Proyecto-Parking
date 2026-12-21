#!/usr/bin/env python3
"""
Prueba de integración: el firmware real de la barrera contra el broker mínimo.

Arranca `mini_broker.py`, lanza `esp32/cliente_barrera.py` con el lanzador de
laboratorio y comprueba el ciclo entero:

    conexión -> estado retenido "cerrada" -> orden de abrir -> servo a 90°
    -> estado "abierta" -> cierre automático -> servo a 0° -> estado "cerrada"

Se ejecuta de tres formas:
  1. Firmware bajo MicroPython, TCP en localhost.
  2. Firmware bajo CPython, TCP en localhost (el mismo fichero, sin cambios).
  3. Firmware bajo MicroPython, TLS con un certificado propio y verificado.
     Esto demuestra que el cliente del ESP32 no se salta la comprobación del
     servidor. NO demuestra Mosquitto: el broker es el mínimo de laboratorio.

El PWM es falso: lo que se comprueba es el pulso que calcula el firmware
(500.000 ns a 0°, 1.500.000 ns a 90°), no el giro del servo.

USO
    python3 prueba_mqtt_en_pc.py              # los tres escenarios
    python3 prueba_mqtt_en_pc.py --sin-tls    # solo TCP
    python3 prueba_mqtt_en_pc.py --solo-mp    # se salta CPython

Sale con 0 si todo pasa.

ASIX2 0379 · Sprint 3 (IOT) · Grupo 6
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
SPRINT = BASE.parent
sys.path.insert(0, str(SPRINT / "mqtt"))

from mini_broker import Broker  # noqa: E402
from mqtt_min import ClienteMQTT  # noqa: E402

USUARIOS = {"tarraco-app": "app-integracion", "barrera-sim": "barrera-integracion"}
PULSO_CERRADO = "[PWM] duty_ns=500000"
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


def prepara_certificados(destino: Path) -> tuple[str, str] | None:
    """Genera una CA y un certificado de servidor para localhost."""
    if shutil.which("openssl") is None:
        return None
    cert = destino / "cert.pem"
    clave = destino / "key.pem"
    orden = [
        "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
        "-keyout", str(clave), "-out", str(cert), "-days", "1",
        "-subj", "/CN=localhost",
        "-addext", "subjectAltName=DNS:localhost",
    ]
    resultado = subprocess.run(orden, capture_output=True, text=True)
    if resultado.returncode != 0:
        print("  AVISO: openssl no ha podido generar el certificado:")
        print("        ", resultado.stderr.strip().splitlines()[-1] if resultado.stderr else "")
        return None
    return str(cert), str(clave)


def genera_ca_ajena(destino: Path) -> str | None:
    """Genera otra CA distinta, para comprobar que el cliente la rechaza."""
    if shutil.which("openssl") is None:
        return None
    cert = destino / "ca-ajena.pem"
    clave = destino / "ca-ajena.key"
    orden = [
        "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
        "-keyout", str(clave), "-out", str(cert), "-days", "1",
        "-subj", "/CN=otra-ca-que-no-es-la-del-broker",
        "-addext", "subjectAltName=DNS:otra.invalid",
    ]
    resultado = subprocess.run(orden, capture_output=True, text=True)
    return str(cert) if resultado.returncode == 0 else None


def escenario_tls_rechazado(cert: str, clave: str, ca_ajena: str) -> list[str]:
    """El broker usa su certificado; el cliente confía en otra CA. Debe fallar."""
    fallos: list[str] = []
    print("\n== MicroPython · TLS con una CA que no es la del broker ==")
    broker = Broker("127.0.0.1", 0, USUARIOS, verboso=False, cert=cert, clave=clave).arranca()
    try:
        orden = [
            "micropython", str(BASE / "arranca_en_pc.py"),
            "--host", "localhost", "--puerto", str(broker.puerto),
            "--usuario", "barrera-sim", "--contrasena", USUARIOS["barrera-sim"],
            "--ca", ca_ajena, "--tiempo-limite", "5",
        ]
        resultado = subprocess.run(orden, cwd=str(SPRINT), capture_output=True,
                                   text=True, timeout=30)
        salida = (resultado.stdout or "") + (resultado.stderr or "")
        fallo_tls = "fallo de TLS" in salida
        if resultado.returncode != 0 and fallo_tls:
            print("  ok     con una CA ajena la conexión se rechaza")
        else:
            fallos.append(f"con una CA ajena no ha fallado (código={resultado.returncode})")
            print(f"  FALLO  con una CA ajena no ha fallado (código={resultado.returncode})")
        if "[MQTT] suscrito a" in salida:
            fallos.append("con una CA ajena llegó a suscribirse")
            print("  FALLO  con una CA ajena llegó a suscribirse")
        else:
            print("  ok     y no llega a suscribirse")
    finally:
        broker.para()
    return fallos


def arranca_firmware(runtime: str, puerto: int, parking: int = 1,
                     cert: str | None = None) -> Salida:
    orden = [runtime]
    if runtime != "micropython":
        orden.append("-u")  # sin buffer: la prueba lee la salida mientras corre
    orden += [
        str(BASE / "arranca_en_pc.py"),
        "--usuario", "barrera-sim",
        "--contrasena", USUARIOS["barrera-sim"],
        "--parking", str(parking),
        "--segundos", "1",
        "--tiempo-limite", "9",
    ]
    if cert:
        orden += ["--host", "localhost", "--puerto", str(puerto), "--ca", cert]
    else:
        orden += ["--host", "127.0.0.1", "--puerto", str(puerto), "--sin-tls"]

    proceso = subprocess.Popen(
        orden,
        cwd=str(SPRINT),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL if cert else subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    return Salida(proceso)


def escenario(runtime: str, cert: str | None = None, clave: str | None = None) -> list[str]:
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

    broker = Broker("127.0.0.1", 0, USUARIOS, verboso=False, cert=cert, clave=clave).arranca()
    firmware = arranca_firmware(runtime, broker.puerto, cert=cert)
    app = None
    try:
        pos = firmware.espera("[MQTT] estado publicado: cerrada", 10)
        comprueba("el firmware conecta y publica el estado inicial", pos > 0, firmware.texto())

        app = ClienteMQTT("app-integracion", "localhost" if cert else "127.0.0.1", broker.puerto,
                          "tarraco-app", USUARIOS["tarraco-app"], tls=bool(cert), ca=cert)
        app.conectar(espera=5)
        recibidos: list[tuple[str, dict, bool]] = []

        def guarda(tema, carga, _qos, retain):
            import json
            recibidos.append((tema, json.loads(carga.decode("utf-8")), retain))

        app.al_recibir = guarda
        app.suscribir("tarraco/barrera/1/#", qos=1)

        fin = time.time() + 3
        while time.time() < fin and not any(r[1].get("estado") == "cerrada" for r in recibidos):
            app.bucle(0.05)
        comprueba("la aplicación recibe el estado retenido al suscribirse",
                  any(r[1].get("estado") == "cerrada" and r[2] for r in recibidos),
                  str(recibidos))

        app.publicar("tarraco/barrera/1/obre",
                     '{"accion":"abrir","matricula":"4821KJM"}', qos=1)

        pos = firmware.espera("[PWM] duty_ns=1500000", 5, pos)
        comprueba("la orden mueve el servo a 90 grados", pos > 0, firmware.texto())
        apertura = firmware.espera("[BARRERA] abierta matricula=4821KJM", 5, pos)
        comprueba("el firmware canta la apertura con la matrícula", apertura > 0, firmware.texto())

        # El cierre automático mueve el servo ANTES de imprimir "[BARRERA]
        # cerrada", así que el pulso se busca desde la apertura, no desde el
        # aviso de cierre.
        pos = firmware.espera("[BARRERA] cerrada", 6, apertura)
        comprueba("la barrera se cierra sola", pos > 0, firmware.texto())
        pos = firmware.espera("[PWM] duty_ns=500000", 3, apertura)
        comprueba("el servo vuelve a 0 grados", pos > 0, firmware.texto())

        fin = time.time() + 2
        while time.time() < fin and not (
            "abierta" in [r[1].get("estado") for r in recibidos]
            and any(r[0].endswith("/evento") and r[1].get("evento") == "cerrada" for r in recibidos)
        ):
            app.bucle(0.05)
        estados = [r[1].get("estado") for r in recibidos if r[0].endswith("/estado")]
        comprueba("la aplicación ve abierta y luego cerrada",
                  "abierta" in estados and estados.count("cerrada") >= 2, str(estados))
        abierta = next((r for r in recibidos if r[1].get("estado") == "abierta"), None)
        comprueba("el estado abierta lleva la matrícula",
                  abierta is not None and abierta[1].get("matricula") == "4821KJM", str(abierta))
        eventos = [r[1].get("evento") for r in recibidos if r[0].endswith("/evento")]
        comprueba("los eventos de apertura y cierre llegan",
                  "abierta" in eventos and "cerrada" in eventos, str(eventos))

        print("  -- órdenes que no deben mover la barrera --")
        antes = len(firmware.lineas)
        app.publicar("tarraco/barrera/1/obre", '{"accion":"abrir"}', qos=1)
        pos = firmware.espera("[MQTT] orden rechazada", 3, antes)
        comprueba("una orden sin matrícula se rechaza", pos > 0, firmware.texto())
        time.sleep(0.5)
        comprueba("y el servo no se mueve",
                  sum(1 for l in firmware.lineas if l == PULSO_ABIERTO) == 1,
                  str([l for l in firmware.lineas if "PWM" in l]))

        antes = len(firmware.lineas)
        app.publicar("tarraco/barrera/2/obre",
                     '{"accion":"abrir","matricula":"9999ZZZ"}', qos=1)
        # La placa es la única barrera del montaje: obedece órdenes de
        # cualquier parking (tarraco/barrera/+/obre) y publica el estado en
        # ese mismo parking.
        pos = firmware.espera("[BARRERA] abierta matricula=9999ZZZ", 5, antes)
        comprueba("una orden de otro parking también llega (la placa es la única barrera)",
                  pos > 0, firmware.texto())

        codigo = firmware.proceso.wait(timeout=15)
        comprueba("el firmware termina con código 0", codigo == 0, f"código={codigo}")
        comprueba("no hay trazas de error de Python",
                  "Traceback" not in firmware.texto(), firmware.texto())

    finally:
        if app is not None:
            app.desconectar()
        if firmware.proceso.poll() is None:
            firmware.proceso.terminate()
            try:
                firmware.proceso.wait(timeout=5)
            except subprocess.TimeoutExpired:
                firmware.proceso.kill()
        broker.para()

    print(f"  {comprobaciones} comprobaciones, {len(fallos)} fallos")
    return fallos


def main() -> int:
    parser = argparse.ArgumentParser(description="Integración firmware + broker mínimo.")
    parser.add_argument("--solo-mp", action="store_true", help="solo ejecuta MicroPython")
    parser.add_argument("--sin-tls", action="store_true", help="no ejecuta el escenario TLS")
    args = parser.parse_args()

    escenarios: list[tuple[str, str, str | None, str | None]] = [
        ("MicroPython · TCP", "micropython", None, None),
    ]
    if not args.solo_mp:
        escenarios.append(("CPython · TCP", sys.executable, None, None))

    temporal = None
    if not args.sin_tls:
        temporal = tempfile.mkdtemp(prefix="sprint3-tls-")
        certificados = prepara_certificados(Path(temporal))
        if certificados is None:
            print("AVISO: sin openssl no se puede probar TLS; se omite el escenario.")
        else:
            escenarios.append(("MicroPython · TLS verificado", "micropython",
                               certificados[0], certificados[1]))

    ca_ajena = None
    if temporal is not None:
        ca_ajena = genera_ca_ajena(Path(temporal))

    todos: list[str] = []
    for etiqueta, runtime, cert, clave in escenarios:
        print(f"\n== {etiqueta} ==")
        try:
            todos += [f"[{etiqueta}] {fallo}" for fallo in escenario(runtime, cert, clave)]
        except FileNotFoundError:
            print(f"  AVISO: no se encuentra {runtime}; se salta")
            if runtime == "micropython":
                return 2
        except subprocess.TimeoutExpired:
            todos.append(f"[{etiqueta}] el firmware no termina")

    if ca_ajena and escenarios[-1][2]:
        try:
            todos += ["[TLS con CA ajena] " + f for f in
                      escenario_tls_rechazado(escenarios[-1][2], escenarios[-1][3], ca_ajena)]
        except subprocess.TimeoutExpired:
            todos.append("[TLS con CA ajena] la prueba no termina")

    print("\n== Resumen ==")
    if todos:
        print(f"{len(todos)} fallos:")
        for fallo in todos:
            print("  -", fallo)
        return 1
    print("Integración en verde: el firmware real obedece al broker, mueve el servo")
    print("(PWM falso) y verifica el certificado del servidor cuando hay TLS.")
    print("NO se ha probado el giro real, ni Mosquitto, ni la ACL: placa y VM.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
