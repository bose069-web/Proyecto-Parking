#!/usr/bin/env python3
"""
Circuito completo del Sprint 3 en este PC, sin hardware.

Hace el recorrido entero de la demostración:

    foto de la matrícula -> OCR -> comprobación de que ha pagado
    -> orden MQTT QoS 1 -> broker -> firmware del ESP32 (MicroPython)
    -> servo a 90° (PWM falso) -> estado "abierta" -> cierre automático

Si no hay foto, genera una de ejemplo con Pillow. La comprobación de pago es
una lista en memoria: en el despliegue real la hace `AccessControl` contra
MariaDB, y el que publica es `pont_barrera.py` con paho y TLS. Aquí se usa el
mismo tema y el mismo JSON, con el cliente mínimo, para poder enseñar el
circuito sin la VM, sin Docker y sin placas.

USO
    python3 circuito_local.py
    python3 circuito_local.py --imagen /ruta/foto.jpg
    python3 circuito_local.py --matricula 1234BBB        # sin OCR
    python3 circuito_local.py --matricula 0000ZZZ        # caso denegado
    python3 circuito_local.py --segundos 2

Sale con 0 si el ciclo se completa (o si la denegación es correcta) y 1 si no.

ASIX2 0379 · Sprint 3 (IOT) · Grupo 6
"""

from __future__ import annotations

import argparse
import glob
import json
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
SPRINT = BASE.parent
sys.path.insert(0, str(SPRINT / "mqtt"))
sys.path.insert(0, str(SPRINT / "matriculas"))

from lee_matricula import leer_matricula  # noqa: E402
from mini_broker import Broker  # noqa: E402
from mqtt_min import ClienteMQTT  # noqa: E402

USUARIOS = {"tarraco-app": "app-circuito", "barrera-sim": "barrera-circuito"}
MATRICULAS_PAGADAS = ["4821KJM", "1234BBB", "9057LRX"]
MATRICULA_DEMO = "4821KJM"
PULSOS = {
    "[PWM] duty_ns=500000": "0°",
    "[PWM] duty_ns=1500000": "90°",
}


class Salida:
    """Lee la salida del firmware en un hilo."""

    def __init__(self, proceso):
        self.proceso = proceso
        self.lineas = []
        self._hilo = threading.Thread(target=self._lee, daemon=True)
        self._hilo.start()

    def _lee(self):
        for linea in self.proceso.stdout:
            self.lineas.append(linea.rstrip("\n"))
        self.proceso.wait()

    def espera(self, fragmento, timeout, desde=0):
        fin = time.time() + timeout
        while time.time() < fin:
            for i in range(desde, len(self.lineas)):
                if fragmento in self.lineas[i]:
                    return i + 1
            time.sleep(0.05)
        return -1


def genera_imagen(destino: Path, matricula: str) -> Path:
    """Genera una matrícula impresa, como la que se fotografiaría."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise SystemExit("ERROR: falta Pillow para generar la imagen de ejemplo.")

    candidatas = []
    for clave in ("DejaVuSans-Bold", "LiberationSans-Bold", "Ubuntu-Bold", "FreeSansBold"):
        candidatas += glob.glob("/usr/share/fonts/**/%s.ttf" % clave, recursive=True)
    if not candidatas:
        raise SystemExit("ERROR: no hay tipografías legibles para generar la imagen.")

    imagen = Image.new("RGB", (820, 240), "white")
    dibujo = ImageDraw.Draw(imagen)
    dibujo.rectangle([8, 8, 812, 232], outline="black", width=7)
    fuente = ImageFont.truetype(candidatas[0], 110)
    dibujo.text((60, 50), matricula, font=fuente, fill="black")
    imagen.save(destino)
    return destino


def arranca_firmware(puerto: int, segundos: float, tiempo_limite: float):
    orden = [
        "micropython",
        str(SPRINT / "esp32" / "arranca_en_pc.py"),
        "--host", "127.0.0.1",
        "--puerto", str(puerto),
        "--usuario", "barrera-sim",
        "--contrasena", USUARIOS["barrera-sim"],
        "--sin-tls",
        "--parking", "1",
        "--segundos", "%.1f" % segundos,
        "--tiempo-limite", "%.1f" % tiempo_limite,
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


def espera_estado(app, recibidos, estado, timeout, desde=0):
    fin = time.time() + timeout
    while time.time() < fin:
        app.bucle(0.05)
        if any(r[1].get("estado") == estado for r in recibidos[desde:]):
            return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Circuito foto -> OCR -> MQTT -> barrera, todo en este PC."
    )
    parser.add_argument("--imagen", help="foto de la matrícula; si falta, se genera una")
    parser.add_argument("--matricula", help="matrícula ya tecleada; se salta el OCR")
    parser.add_argument("--segundos", type=float, default=1.5,
                        help="tiempo que la barrera queda abierta (por defecto 1,5)")
    args = parser.parse_args()

    inicio = time.time()

    def traza(texto):
        print("[%5.1f s] %s" % (time.time() - inicio, texto), flush=True)

    print("=" * 68)
    print(" CIRCUITO COMPLETO DEL SPRINT 3 · sin hardware")
    print("=" * 68)

    # -- 1. La foto y la matrícula ---------------------------------------
    if args.matricula:
        matricula = args.matricula.strip().upper()
        traza("OCR omitido: matrícula tecleada %s" % matricula)
    else:
        temporal = Path(tempfile.mkdtemp(prefix="sprint3-circuito-"))
        if args.imagen:
            imagen = Path(args.imagen)
            if not imagen.is_file():
                traza("ERROR: no existe la imagen %s" % imagen)
                return 1
        else:
            imagen = genera_imagen(temporal / "matricula.png", MATRICULA_DEMO)
        traza("foto: %s" % imagen)
        resultado = leer_matricula(imagen)
        if not resultado.get("ok"):
            traza("ERROR de OCR: %s" % resultado.get("motivo"))
            return 1
        matricula = resultado["matricula"]
        traza("OCR: %s" % matricula)

    # -- 2. ¿Ha pagado? (aquí, una lista; en la VM, MariaDB) --------------
    pagadas = {m.upper() for m in MATRICULAS_PAGADAS}
    autorizado = matricula in pagadas
    if autorizado:
        traza("PAGO: SÍ. La aplicación autoriza la apertura.")
    else:
        traza("PAGO: NO. La aplicación no publicará ninguna orden.")

    # -- 3. Broker --------------------------------------------------------
    broker = Broker("127.0.0.1", 0, USUARIOS, verboso=False).arranca()
    traza("broker MQTT en 127.0.0.1:%d (usuario y contraseña)" % broker.puerto)

    # -- 4. La aplicación se suscribe al estado ---------------------------
    app = ClienteMQTT("app-circuito", "127.0.0.1", broker.puerto,
                      "tarraco-app", USUARIOS["tarraco-app"])
    app.conectar(espera=5)
    recibidos = []
    app.al_recibir = lambda tema, carga, qos, retain: recibidos.append(
        (tema, json.loads(carga.decode("utf-8")), retain)
    )
    app.suscribir("tarraco/barrera/1/#", qos=1)
    traza("aplicación suscrita a tarraco/barrera/1/#")

    # -- 5. La barrera (firmware real bajo MicroPython) -------------------
    firmware = arranca_firmware(broker.puerto, args.segundos, args.segundos + 6)
    if not firmware.espera("[MQTT] estado publicado: cerrada", 10) > 0:
        traza("ERROR: la barrera no arranca. Salida:")
        print("\n".join(firmware.lineas))
        app.desconectar()
        broker.para()
        return 1
    traza("barrera conectada y cerrada (estado retenido)")

    # -- 6. La orden (solo si ha pagado) ----------------------------------
    if not autorizado:
        # Se espera un poco con la barrera viva y se comprueba que NO se mueve.
        fin = time.time() + max(2.0, args.segundos)
        while time.time() < fin:
            app.bucle(0.05)
        pulsos = [l for l in firmware.lineas if l.startswith("[PWM]")]
        estados = [r[1].get("estado") for r in recibidos if r[0].endswith("/estado")]
        firmware.proceso.terminate()
        firmware.proceso.wait(timeout=10)
        app.desconectar()
        broker.para()

        print("\n" + "-" * 68)
        print(" RESUMEN")
        print("   matrícula leída ....... %s" % matricula)
        print("   pago .................. no")
        print("   órdenes publicadas .... ninguna")
        print("   estados vistos ........ %s" % (", ".join(estados) or "ninguno"))
        print("   pulsos del servo ...... %s" % (", ".join(PULSOS.get(p, p) for p in pulsos) or "ninguno"))
        print("-" * 68)
        if pulsos != ["[PWM] duty_ns=500000"]:
            print("RESULTADO: FALLA (la barrera se movió sin autorización).")
            return 1
        if any(e == "abierta" for e in estados):
            print("RESULTADO: FALLA (se publicó un estado abierta sin orden).")
            return 1
        print("RESULTADO: DENEGADO correctamente. La barrera quedó cerrada y no hubo orden.")
        return 0

    orden = {"accion": "abrir", "matricula": matricula,
             "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
    app.publicar("tarraco/barrera/1/obre", json.dumps(orden), qos=1)
    traza("orden publicada (QoS 1): %s" % json.dumps(orden))

    # -- 7. El ciclo de la barrera ---------------------------------------
    if not espera_estado(app, recibidos, "abierta", 5):
        traza("ERROR: la aplicación no ve el estado abierta.")
        print("\n".join(firmware.lineas))
        firmware.proceso.terminate()
        app.desconectar()
        broker.para()
        return 1
    traza("estado recibido: ABIERTA (matrícula %s)" % matricula)
    marca = len(recibidos)

    if not espera_estado(app, recibidos, "cerrada", max(5, args.segundos + 4), desde=marca):
        traza("ERROR: la barrera no se cierra sola.")
        print("\n".join(firmware.lineas))
        firmware.proceso.terminate()
        app.desconectar()
        broker.para()
        return 1
    traza("estado recibido: CERRADA (cierre automático)")

    # El evento de cierre se publica justo después del estado. Se atiende un
    # poco más el socket para no perderlo antes de resumir.
    fin = time.time() + 0.6
    while time.time() < fin:
        app.bucle(0.05)

    firmware.proceso.wait(timeout=10)
    app.desconectar()
    broker.para()

    # -- 8. Resumen -------------------------------------------------------
    pulsos = [l for l in firmware.lineas if l.startswith("[PWM]")]
    eventos = [r[1].get("evento") for r in recibidos if r[0].endswith("/evento")]
    print("\n" + "-" * 68)
    print(" RESUMEN")
    print("   matrícula leída ....... %s" % matricula)
    print("   pago .................. sí")
    print("   orden MQTT ............ publicada con QoS 1")
    print("   estados vistos ........ %s" % ", ".join(
        r[1].get("estado") for r in recibidos if r[0].endswith("/estado")))
    print("   eventos vistos ........ %s" % ", ".join(eventos))
    print("   pulsos del servo ...... %s" % ", ".join(PULSOS.get(p, p) for p in pulsos))
    print("   salida del firmware ... %d" % firmware.proceso.returncode)
    print("-" * 68)

    if firmware.proceso.returncode != 0:
        print("RESULTADO: FALLA (el firmware no termina limpio).")
        return 1
    if pulsos.count("[PWM] duty_ns=1500000") != 1 or pulsos.count("[PWM] duty_ns=500000") < 2:
        print("RESULTADO: FALLA (los pulsos del servo no son los esperados).")
        return 1
    print("RESULTADO: CIRCUITO COMPLETO. La barrera obedeció a la matrícula autorizada.")
    print("Lo que NO demuestra: giro real del servo, cámara en vivo, Mosquitto ni la ACL.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
