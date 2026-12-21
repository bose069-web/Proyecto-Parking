#!/usr/bin/env python3
"""
Puente entre la aplicación Tarraco Parkings y el broker MQTT.

Hace dos cosas, según cómo se arranque:

  1. Servidor HTTP (modo por defecto). Escucha en 127.0.0.1:8099 y atiende
     POST /obre con un cuerpo como {"parking": 1, "matricula": "1234ABC"}.
     Valida el cuerpo, publica la orden en tarraco/barrera/<parking>/obre con
     QoS 1 y responde 200 con el resultado, o 400/503 con el error.

  2. Modo CLI: --obre <parking> <matricula> publica una orden y termina. Sirve
     para probar el broker sin la aplicación y sin el servidor HTTP.

La configuración va por variables de entorno:

    MQTT_HOST   host del broker            (por defecto localhost)
    MQTT_PORT   puerto MQTT sobre TLS      (por defecto 8883)
    MQTT_CA     ruta al ca.crt             (por defecto mosquitto/certs/ca.crt)
    MQTT_USER   usuario                    (por defecto tarraco-app)
    MQTT_PASS   contraseña                 (obligatoria, no tiene valor por defecto)
    PONT_TOKEN  secreto compartido con la aplicación (recomendado; si falta,
                el endpoint queda abierto a quien alcance el puerto)

TLS es obligatorio: el cliente no arranca si no puede cargar la CA. No hay
opción de conectar en claro ni de desactivar la verificación.

Ejemplos:

    python3 pont_barrera.py --help
    python3 pont_barrera.py
    python3 pont_barrera.py --obre 1 1234ABC

ASIX2 0379 · Sprint 3 (IOT) · Grupo 6
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import signal
import ssl
import sys
import threading
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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

# Ruta por defecto de la CA: la que deja crea-credencials.sh, relativa a este
# fichero, para que funcione sin exportar nada.
CA_POR_DEFECTO = str(Path(__file__).resolve().parent.parent / "mqtt" / "mosquitto" / "certs" / "ca.crt")

QOS_ORDEN = 1
# Estados (retained) de todas las barreras: sirven para saber en qué parkings
# hay una barrera escuchando.
TEMA_ESTADOS = "tarraco/barrera/+/estado"
# Segundos que se espera el PUBACK antes de dar 503. Tiene que ser menor que
# el plazo con el que llama la aplicación (CURLOPT_TIMEOUT_MS = 2000 en
# AccessControl::avisarBarrera): con 10 s la aplicación se cansaba antes y
# decía "el puente no ha confirmado" aunque la barrera se hubiera abierto.
ESPERA_PUBLICACION = 1.5


class ErrorPublicacion(Exception):
    """La orden no se ha podido publicar en el broker."""


class ErrorConfiguracion(Exception):
    """Falta un dato de configuración o la CA no se puede leer."""


def marca_de_tiempo() -> str:
    """Instante actual en ISO 8601 con zona horaria UTC."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ClienteBarreras:
    """Cliente MQTT con TLS obligatorio y reconexión automática."""

    def __init__(self) -> None:
        self.host = os.environ.get("MQTT_HOST", "localhost")
        self.puerto = int(os.environ.get("MQTT_PORT", "8883"))
        self.ca = os.environ.get("MQTT_CA", CA_POR_DEFECTO)
        self.usuario = os.environ.get("MQTT_USER", "tarraco-app")
        self.contrasena = os.environ.get("MQTT_PASS", "")
        self._conectado = threading.Event()
        self._cliente: mqtt.Client | None = None
        # Barreras que han publicado su estado (retained), por parking. Sirve
        # para avisar cuando una orden va a un parking donde no escucha nadie:
        # la placa del aula solo está en un parking y, desde la web, es fácil
        # registrar la entrada en otro.
        self._barreras: dict[int, dict[str, Any]] = {}
        self._cerrojo = threading.Lock()

    # -- configuración -----------------------------------------------------

    def validar(self) -> None:
        if not self.contrasena:
            raise ErrorConfiguracion(
                "Falta MQTT_PASS. Expórtala antes de arrancar:\n"
                "  export MQTT_PASS='la contraseña de tarraco-app'"
            )
        if not Path(self.ca).is_file():
            raise ErrorConfiguracion(
                f"No se encuentra la CA en {self.ca}.\n"
                "Genera los certificados con mqtt/crea-credencials.sh, o apunta\n"
                "MQTT_CA a un ca.crt que exista."
            )

    def conectar(self) -> None:
        """Crea el cliente, activa TLS y espera la primera conexión."""
        self.validar()

        cliente = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="tarraco-pont",
            protocol=mqtt.MQTTv311,
            clean_session=True,
        )
        cliente.username_pw_set(self.usuario, self.contrasena)

        # TLS obligatorio. tls_set con la CA del proyecto: el certificado del
        # servidor se verifica siempre, y no se abre ninguna puerta para
        # saltarse la comprobación.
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
            raise ErrorConfiguracion(
                f"No se puede conectar a {self.host}:{self.puerto} con TLS: {exc}"
            ) from exc

        # loop_start() se encarga de la reconexión y de los PUBACK.
        cliente.loop_start()
        if not self._conectado.wait(timeout=10):
            cliente.loop_stop()
            raise ErrorPublicacion(
                f"El broker {self.host}:{self.puerto} no ha aceptado la conexión "
                "en 10 segundos. Revisa las credenciales y el certificado."
            )
        self._cliente = cliente

    def _al_conectar(self, cliente: mqtt.Client, _datos: Any, _flags: Any, rc: Any, _props: Any = None) -> None:
        if getattr(rc, "value", rc) == 0:
            self._conectado.set()
            print(f"Conectado a {self.host}:{self.puerto} como {self.usuario}", flush=True)
            # La ACL deja a tarraco-app leer el estado. Al suscribirse llegan
            # los retained de todas las barreras que se han anunciado.
            cliente.subscribe(TEMA_ESTADOS, qos=1)
        else:
            self._conectado.clear()
            print(f"ERROR: el broker rechaza la conexión: {rc}", flush=True)

    def _al_desconectar(self, _cliente: mqtt.Client, _datos: Any, _flags: Any, rc: Any, _props: Any = None) -> None:
        self._conectado.clear()
        if getattr(rc, "value", rc) != 0:
            print(f"Aviso: desconectado del broker ({rc}). Reconectando...", flush=True)

    def _al_recibir(self, _cliente: mqtt.Client, _datos: Any, mensaje: Any) -> None:
        partes = mensaje.topic.split("/")
        if len(partes) != 4 or not partes[2].isdigit():
            return
        parking = int(partes[2])
        with self._cerrojo:
            if not mensaje.payload:
                # Retained borrado: ya no hay barrera en ese parking.
                self._barreras.pop(parking, None)
                return
            try:
                estado = json.loads(mensaje.payload.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return
            if isinstance(estado, dict):
                self._barreras[parking] = estado

    def barreras(self) -> dict[int, dict[str, Any]]:
        """Copia de las barreras conocidas: {parking: último estado}."""
        with self._cerrojo:
            return dict(self._barreras)

    def cerrar(self) -> None:
        if self._cliente is not None:
            self._cliente.disconnect()
            self._cliente.loop_stop()

    # -- publicación -------------------------------------------------------

    def publicar_orden(self, parking: int, matricula: str) -> dict[str, Any]:
        """Publica la orden de apertura y devuelve el JSON enviado."""
        if self._cliente is None or not self._conectado.is_set():
            # Sin conexión no se publica: paho guardaría la orden QoS 1 en su
            # cola y la mandaría al reconectar, y la barrera se abriría sola
            # minutos después, cuando la aplicación ya ha dicho que no.
            raise ErrorPublicacion("El broker no está conectado; la orden no se envía.")

        tema = f"tarraco/barrera/{parking}/obre"
        orden = {"accion": "abrir", "matricula": matricula, "ts": marca_de_tiempo()}
        carga = json.dumps(orden, ensure_ascii=False)

        info = self._cliente.publish(tema, carga, qos=QOS_ORDEN)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise ErrorPublicacion(f"El broker ha rechazado la publicación (rc={info.rc}).")

        try:
            info.wait_for_publish(timeout=ESPERA_PUBLICACION)
        except (ValueError, RuntimeError) as exc:
            raise ErrorPublicacion(f"Sin confirmación del broker: {exc}") from exc

        if not info.is_published():
            raise ErrorPublicacion(
                "Sin PUBACK del broker en "
                f"{ESPERA_PUBLICACION:.1f} segundos. La orden no se ha entregado."
            )

        conocidas = self.barreras()
        return {
            "ok": True,
            "tema": tema,
            "qos": QOS_ORDEN,
            "orden": orden,
            # False: la orden ha llegado al broker, pero en ese parking no se
            # ha anunciado ninguna barrera, así que no la va a recibir nadie.
            "barrera_en_parking": parking in conocidas,
            "parkings_con_barrera": sorted(conocidas),
        }


def normaliza_matricula(valor: Any) -> str:
    """Devuelve la matrícula en mayúsculas y sin espacios, o '' si no sirve."""
    if not isinstance(valor, str):
        return ""
    limpia = "".join(valor.split()).upper()
    if not limpia or len(limpia) > 16:
        return ""
    return limpia


def crea_manejador(barreras: ClienteBarreras, token: str = ""):
    """Devuelve la clase del handler HTTP con el cliente MQTT ya enlazado.

    Si `token` no está vacío, POST /obre exige la cabecera
    `X-Tarraco-Token` con ese valor. La comparación es en tiempo constante:
    el token no se filtra por el tiempo de respuesta.
    """

    class Manejador(BaseHTTPRequestHandler):
        server_version = "TarracoBridge/1.0"

        # -- utilidades ----------------------------------------------------

        def _responde(self, estado: HTTPStatus, cuerpo: dict[str, Any]) -> None:
            datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
            self.send_response(estado)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)

        def _error(self, estado: HTTPStatus, mensaje: str) -> None:
            self._responde(estado, {"ok": False, "error": mensaje})

        def log_message(self, formato: str, *args: Any) -> None:
            # Log en una línea, con la marca de tiempo delante.
            sys.stdout.write(f"{marca_de_tiempo()} {self.address_string()} {formato % args}\n")

        # -- rutas ---------------------------------------------------------

        def do_GET(self) -> None:  # noqa: N802 - lo impone BaseHTTPRequestHandler
            if self.path.rstrip("/") == "/salud":
                conectado = barreras._conectado.is_set()  # noqa: SLF001
                self._responde(
                    HTTPStatus.OK,
                    {
                        "ok": conectado,
                        "mqtt": "conectado" if conectado else "desconectado",
                        "barreras": {str(k): v for k, v in sorted(barreras.barreras().items())},
                    },
                )
                return
            self._error(HTTPStatus.NOT_FOUND, "Ruta no encontrada. Usa POST /obre o GET /salud.")

        def do_POST(self) -> None:  # noqa: N802 - lo impone BaseHTTPRequestHandler
            if self.path.rstrip("/") != "/obre":
                self._error(HTTPStatus.NOT_FOUND, "Ruta no encontrada. Solo existe POST /obre.")
                return

            # Autenticación del nodo antes de leer el cuerpo: un cliente sin
            # token no llega ni a enviar una matrícula.
            if token:
                # A bytes: compare_digest rechaza str con caracteres no ASCII,
                # y una cabecera puede traer cualquier cosa.
                recibido = self.headers.get("X-Tarraco-Token", "").encode("utf-8", "surrogateescape")
                if not hmac.compare_digest(recibido, token.encode("utf-8")):
                    print(
                        f"{marca_de_tiempo()} RECHAZADO {self.address_string()}: "
                        "token de dispositivo ausente o incorrecto",
                        flush=True,
                    )
                    self._error(HTTPStatus.UNAUTHORIZED, "Token de dispositivo inválido o ausente.")
                    return

            try:
                longitud = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._error(HTTPStatus.BAD_REQUEST, "Content-Length no es un número.")
                return

            if longitud <= 0 or longitud > 4096:
                self._error(HTTPStatus.BAD_REQUEST, "El cuerpo tiene que medir entre 1 y 4096 bytes.")
                return

            crudo = self.rfile.read(longitud)
            try:
                datos = json.loads(crudo.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._error(HTTPStatus.BAD_REQUEST, f"El cuerpo no es JSON válido: {exc}")
                return

            if not isinstance(datos, dict):
                self._error(HTTPStatus.BAD_REQUEST, 'El cuerpo tiene que ser un objeto: {"parking": 1, "matricula": "1234ABC"}.')
                return

            parking = datos.get("parking")
            if isinstance(parking, str) and parking.isdigit():
                parking = int(parking)
            if not isinstance(parking, int) or isinstance(parking, bool) or parking < 1:
                self._error(HTTPStatus.BAD_REQUEST, "Falta 'parking' o no es un entero positivo.")
                return

            matricula = normaliza_matricula(datos.get("matricula"))
            if not matricula:
                self._error(HTTPStatus.BAD_REQUEST, "Falta 'matricula' o está vacía.")
                return

            try:
                resultado = barreras.publicar_orden(parking, matricula)
            except ErrorPublicacion as exc:
                self._error(HTTPStatus.SERVICE_UNAVAILABLE, str(exc))
                return

            print(
                f"{marca_de_tiempo()} Orden publicada: parking={parking} matricula={matricula}",
                flush=True,
            )
            if not resultado["barrera_en_parking"]:
                print(
                    f"{marca_de_tiempo()} AVISO: en el parking {parking} no hay ninguna barrera "
                    f"anunciada; las hay en {resultado['parkings_con_barrera'] or 'ninguno'}.",
                    flush=True,
                )
            self._responde(HTTPStatus.OK, {"ok": True, "publicado": resultado})

    return Manejador


def sirve_http(barreras: ClienteBarreras, host: str, puerto: int, token: str = "") -> int:
    servidor = ThreadingHTTPServer((host, puerto), crea_manejador(barreras, token))
    servidor.daemon_threads = True
    print(f"Servidor HTTP escuchando en http://{host}:{puerto}", flush=True)
    if not token:
        print(
            "AVISO: PONT_TOKEN no está definido. Cualquiera que alcance este\n"
            "       puerto puede abrir la barrera. Definelo también en la\n"
            "       aplicación (misma variable) para que las dos hablen igual.",
            flush=True,
        )
    print(f"  POST http://{host}:{puerto}/obre  {{\"parking\": 1, \"matricula\": \"1234ABC\"}}", flush=True)
    print(f"  GET  http://{host}:{puerto}/salud", flush=True)

    parar = threading.Event()

    def _senal(_signum: int, _frame: Any) -> None:
        print("\nCerrando...", flush=True)
        parar.set()

    signal.signal(signal.SIGINT, _senal)
    signal.signal(signal.SIGTERM, _senal)

    hilo = threading.Thread(target=servidor.serve_forever, name="http", daemon=True)
    hilo.start()
    try:
        while not parar.is_set():
            parar.wait(0.5)
    finally:
        servidor.shutdown()
        servidor.server_close()
        barreras.cerrar()
    return 0


def construye_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pont_barrera.py",
        description=(
            "Puente entre la aplicación Tarraco Parkings y el broker MQTT. "
            "Sin argumentos arranca el servidor HTTP; con --obre publica una "
            "orden suelta y termina."
        ),
        epilog=(
            "Variables de entorno: MQTT_HOST (localhost), MQTT_PORT (8883), "
            "MQTT_CA (mqtt/mosquitto/certs/ca.crt), MQTT_USER (tarraco-app), "
            "MQTT_PASS (obligatoria) y PONT_TOKEN (secreto compartido con la "
            "aplicación; sin él el puerto queda abierto). El TLS no se puede "
            "desactivar.\n\n"
            "Ejemplo: MQTT_PASS=... python3 pont_barrera.py --obre 1 1234ABC"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--obre",
        nargs=2,
        metavar=("PARKING", "MATRICULA"),
        help="publica una orden de apertura y termina (no arranca el servidor HTTP)",
    )
    parser.add_argument(
        "--http-host",
        default=os.environ.get("HTTP_HOST", "127.0.0.1"),
        help="dirección del servidor HTTP (por defecto 127.0.0.1, solo local)",
    )
    parser.add_argument(
        "--http-port",
        type=int,
        default=int(os.environ.get("HTTP_PORT", "8099")),
        help="puerto del servidor HTTP (por defecto 8099)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = construye_parser().parse_args(argv)
    barreras = ClienteBarreras()

    try:
        barreras.conectar()
    except (ErrorConfiguracion, ErrorPublicacion) as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 2

    if args.obre:
        parking_texto, matricula_texto = args.obre
        try:
            parking = int(parking_texto)
        except ValueError:
            sys.stderr.write(f"ERROR: el parking tiene que ser un número, no {parking_texto!r}.\n")
            barreras.cerrar()
            return 2
        if parking < 1:
            sys.stderr.write("ERROR: el parking tiene que ser mayor que cero.\n")
            barreras.cerrar()
            return 2

        matricula = normaliza_matricula(matricula_texto)
        if not matricula:
            sys.stderr.write("ERROR: la matrícula no puede estar vacía.\n")
            barreras.cerrar()
            return 2

        try:
            resultado = barreras.publicar_orden(parking, matricula)
        except ErrorPublicacion as exc:
            sys.stderr.write(f"ERROR: {exc}\n")
            barreras.cerrar()
            return 1

        print(json.dumps(resultado, ensure_ascii=False, indent=2), flush=True)
        barreras.cerrar()
        return 0

    try:
        return sirve_http(barreras, args.http_host, args.http_port, os.environ.get("PONT_TOKEN", ""))
    except OSError as exc:
        sys.stderr.write(
            f"ERROR: no se puede escuchar en {args.http_host}:{args.http_port}: {exc}\n"
            "       ¿Hay otro proceso usando el puerto? Prueba --http-port 8100.\n"
        )
        barreras.cerrar()
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
