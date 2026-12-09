#!/usr/bin/env python3
"""
Simulador de la barrera del Sprint 3 (IOT).

Hace de ESP32 mientras no hay maquinario: se suscribe a las órdenes de
apertura, "mueve" un servo imaginario (0° a 90° y vuelta a 0°), enciende y
apaga un LED simulado y publica el estado en los temas del proyecto.

Temas:

    tarraco/barrera/<parking>/obre    se suscribe (orden que manda la aplicación)
    tarraco/barrera/<parking>/estado  publica, retained (abierta o cerrada)
    tarraco/barrera/<parking>/evento  publica, no retained (apertura y cierre)

Configuración por variables de entorno, las mismas que el puente:

    MQTT_HOST   host del broker       (por defecto localhost)
    MQTT_PORT   puerto MQTT sobre TLS (por defecto 8883)
    MQTT_CA     ruta al ca.crt        (por defecto mqtt/mosquitto/certs/ca.crt)
    MQTT_USER   usuario               (por defecto barrera-sim)
    MQTT_PASS   contraseña            (obligatoria)

Ejemplos:

    python3 simulador_barrera.py --help
    python3 simulador_barrera.py --parking 1
    python3 simulador_barrera.py --parking 2 --temps-obert 3

ASIX2 0379 · Sprint 3 (IOT) · Grupo 6
"""

from __future__ import annotations

import argparse
import json
import os
import re
import ssl
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import paho.mqtt.client as mqtt
except ImportError:  # pragma: no cover - depende del entorno
    sys.stderr.write(
        "ERROR: falta la librería paho-mqtt.\n"
        "       Instálala con: pip install -r requirements.txt\n"
    )
    raise SystemExit(2)

CA_POR_DEFECTO = str(Path(__file__).resolve().parent.parent / "mqtt" / "mosquitto" / "certs" / "ca.crt")

# Ángulos del servo y tiempos de la secuencia, en segundos.
ANGULO_CERRADO = 0
ANGULO_ABIERTO = 90
PAUSA_MOVIMIENTO = 0.8


def marca_de_tiempo() -> str:
    """Instante actual en ISO 8601 con zona horaria UTC."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def traza(texto: str) -> None:
    print(f"{marca_de_tiempo()} {texto}", flush=True)


class BarreraSimulada:
    """Barrera de mentira: servo, LED y los tres temas del proyecto."""

    def __init__(self, parking: int | None, segundos_abierta: float) -> None:
        self.parking_fijo = parking
        self.segundos_abierta = segundos_abierta
        self.estado = "cerrada"
        self._cerrojo = threading.Lock()  # una apertura cada vez, en orden
        self._cliente: mqtt.Client | None = None
        self._conectado = threading.Event()
        self._parar = threading.Event()

        self.host = os.environ.get("MQTT_HOST", "localhost")
        self.puerto = int(os.environ.get("MQTT_PORT", "8883"))
        self.ca = os.environ.get("MQTT_CA", CA_POR_DEFECTO)
        self.usuario = os.environ.get("MQTT_USER", "barrera-sim")
        self.contrasena = os.environ.get("MQTT_PASS", "")

    # -- MQTT --------------------------------------------------------------

    def validar(self) -> None:
        if not self.contrasena:
            raise SystemExit(
                "ERROR: falta MQTT_PASS.\n"
                "       export MQTT_PASS='la contraseña de barrera-sim'"
            )
        if not Path(self.ca).is_file():
            raise SystemExit(
                f"ERROR: no se encuentra la CA en {self.ca}.\n"
                "       Genera los certificados con mqtt/crea-credencials.sh."
            )

    def conectar(self) -> None:
        self.validar()
        cliente = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"tarraco-sim-{self.parking_fijo or 'todas'}",
            protocol=mqtt.MQTTv311,
            clean_session=True,
        )
        cliente.username_pw_set(self.usuario, self.contrasena)
        cliente.tls_set(
            ca_certs=self.ca,
            cert_reqs=ssl.CERT_REQUIRED,
            tls_version=ssl.PROTOCOL_TLS_CLIENT,
        )
        cliente.reconnect_delay_set(min_delay=1, max_delay=60)
        cliente.on_connect = self._al_conectar
        cliente.on_disconnect = self._al_desconectar
        cliente.on_message = self._al_recibir

        try:
            cliente.connect(self.host, self.puerto, keepalive=30)
        except (OSError, ssl.SSLError) as exc:
            raise SystemExit(f"ERROR: no se puede conectar a {self.host}:{self.puerto}: {exc}") from exc

        cliente.loop_start()
        if not self._conectado.wait(timeout=10):
            cliente.loop_stop()
            raise SystemExit(
                "ERROR: el broker no ha aceptado la conexión en 10 segundos.\n"
                "       Revisa MQTT_PASS, MQTT_USER y el certificado."
            )
        self._cliente = cliente

    def _al_conectar(self, cliente: mqtt.Client, _datos: Any, _flags: Any, rc: Any, _props: Any = None) -> None:
        if getattr(rc, "value", rc) != 0:
            self._conectado.clear()
            traza(f"ERROR: el broker rechaza la conexión: {rc}")
            return

        self._conectado.set()
        tema = self.tema("obre")
        cliente.subscribe(tema, qos=1)
        traza(f"Conectado a {self.host}:{self.puerto} como {self.usuario}")
        traza(f"Escuchando en {tema}")
        # El estado se publica retained para que la aplicación sepa cómo está
        # la barrera en cuanto se suscriba, sin esperar a un evento.
        self.publica_estado("cerrada")

    def _al_desconectar(self, _cliente: mqtt.Client, _datos: Any, _flags: Any, rc: Any, _props: Any = None) -> None:
        self._conectado.clear()
        if getattr(rc, "value", rc) != 0:
            traza(f"Aviso: desconectado ({rc}). Reintentando...")

    # -- temas y publicación ----------------------------------------------

    def tema(self, sufijo: str, parking: int | None = None) -> str:
        numero = parking if parking is not None else self.parking_fijo
        if numero is None:
            return f"tarraco/barrera/+/{sufijo}"
        return f"tarraco/barrera/{numero}/{sufijo}"

    def publica(self, sufijo: str, datos: dict[str, Any], parking: int, retained: bool) -> None:
        if self._cliente is None:
            return
        tema = self.tema(sufijo, parking)
        carga = json.dumps(datos, ensure_ascii=False)
        info = self._cliente.publish(tema, carga, qos=1, retain=retained)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            traza(f"ERROR: no se ha podido publicar en {tema} (rc={info.rc})")

    def publica_estado(self, estado: str, parking: int | None = None, matricula: str = "") -> None:
        numero = parking if parking is not None else self.parking_fijo
        if numero is None:
            return
        self.estado = estado
        self.publica(
            "estado",
            {
                "barrera": "sim",
                "estado": estado,
                "matricula": matricula,
                "parking": numero,
                "ts": marca_de_tiempo(),
            },
            parking=numero,
            retained=True,
        )

    def publica_evento(self, evento: str, parking: int, matricula: str) -> None:
        self.publica(
            "evento",
            {
                "barrera": "sim",
                "evento": evento,
                "estado": self.estado,
                "matricula": matricula,
                "parking": parking,
                "ts": marca_de_tiempo(),
            },
            parking=parking,
            retained=False,
        )

    # -- secuencia del servo ----------------------------------------------

    def _al_recibir(self, _cliente: mqtt.Client, _datos: Any, mensaje: mqtt.MQTTMessage) -> None:
        coincidencia = re.fullmatch(r"tarraco/barrera/(\d+)/obre", mensaje.topic)
        if not coincidencia:
            return
        parking = int(coincidencia.group(1))

        try:
            orden = json.loads(mensaje.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            traza(f"Aviso: orden ilegible en {mensaje.topic}, se ignora")
            return

        if not isinstance(orden, dict) or orden.get("accion") != "abrir":
            traza(f"Aviso: orden sin accion=abrir en {mensaje.topic}, se ignora")
            return

        matricula = str(orden.get("matricula", "")).upper() or "SIN-MATRICULA"
        traza(f"Orden recibida para el parking {parking}: matrícula {matricula}")

        hilo = threading.Thread(
            target=self.ciclo_apertura,
            args=(parking, matricula),
            name=f"apertura-{parking}",
            daemon=True,
        )
        hilo.start()

    def ciclo_apertura(self, parking: int, matricula: str) -> None:
        # Si llegan dos órdenes a la vez, la segunda espera: una barrera física
        # tampoco puede abrirse dos veces en paralelo.
        with self._cerrojo:
            traza("[SERVO] 0° -> 90°  (abriendo)")
            traza("[LED]   encendido")
            self.publica_estado("abierta", parking=parking, matricula=matricula)
            self.publica_evento("abierta", parking=parking, matricula=matricula)
            time.sleep(PAUSA_MOVIMIENTO)

            traza(f"[ESTADO] abierta durante {self.segundos_abierta:.0f} s")
            if self._parar.wait(self.segundos_abierta):
                traza("[SERVO] cierre forzado por parada")
            time.sleep(PAUSA_MOVIMIENTO)

            traza("[SERVO] 90° -> 0°  (cerrando)")
            self.publica_estado("cerrada", parking=parking, matricula=matricula)
            self.publica_evento("cerrada", parking=parking, matricula=matricula)
            traza("[LED]   apagado")

    # -- ciclo de vida -----------------------------------------------------

    def parar(self) -> None:
        self._parar.set()
        if self._cliente is not None:
            self._cliente.disconnect()
            self._cliente.loop_stop()


def construye_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="simulador_barrera.py",
        description=(
            "Simula la barrera del parking mientras no hay ESP32. Se suscribe a "
            "las órdenes de apertura, hace la secuencia del servo y publica el "
            "estado y los eventos."
        ),
        epilog=(
            "Variables de entorno: MQTT_HOST (localhost), MQTT_PORT (8883), "
            "MQTT_CA (mqtt/mosquitto/certs/ca.crt), MQTT_USER (barrera-sim) "
            "y MQTT_PASS (obligatoria).\n\n"
            "Ejemplo: MQTT_PASS=... python3 simulador_barrera.py --parking 1"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--parking",
        type=int,
        default=None,
        help="número de parking que atiende este simulador; sin él escucha todos",
    )
    parser.add_argument(
        "--temps-obert",
        type=float,
        default=5.0,
        metavar="SEGUNDOS",
        help="cuánto tiempo queda abierta la barrera (por defecto 5)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = construye_parser().parse_args(argv)

    if args.parking is not None and args.parking < 1:
        sys.stderr.write("ERROR: el parking tiene que ser mayor que cero.\n")
        return 2
    if args.temps_obert <= 0:
        sys.stderr.write("ERROR: --temps-obert tiene que ser mayor que cero.\n")
        return 2

    barrera = BarreraSimulada(args.parking, args.temps_obert)
    try:
        barrera.conectar()
    except SystemExit as exc:
        sys.stderr.write(f"{exc}\n")
        return 2

    traza("Simulador en marcha. Ctrl+C para parar.")
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        traza("Parando el simulador...")
    finally:
        barrera.parar()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
