#!/usr/bin/env python3
"""
Servicio de lectura de matrículas para la página de la cámara.

La aplicación PHP no sabe ejecutar Tesseract: vive en un contenedor con Apache
y PHP. Este servicio corre en el host de la VM, al lado del puente MQTT, y
recibe el recorte que el navegador acaba de capturar de la webcam. Lo pasa por
`matriculas/lee_matricula.py` (Pillow + Tesseract, sin OpenCV) y devuelve la
matrícula leída en JSON.

  GET  /salud   dice si el servicio y Tesseract están listos
  POST /lee     cuerpo = imagen (JPEG, PNG, WEBP o BMP); devuelve
                {"ok": true, "matricula": "4821KJM"} o {"ok": false, "motivo": ...}

La configuración va por variables de entorno o por argumentos:

    OCR_TOKEN   secreto compartido con la aplicación (cabecera X-Tarraco-Token)
    --http-host dirección de escucha (por defecto 127.0.0.1; en la VM 0.0.0.0
                para que la llegue el contenedor por host.docker.internal)
    --http-port puerto (por defecto 8098)

La imagen no se guarda: se escribe en un directorio temporal que se borra al
terminar la petición. Los registros dicen la matrícula y lo que ha tardado,
nunca el contenido de la imagen.

ASIX2 0379 · Sprint 3 (IOT) · Grupo 6
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import shutil
import signal
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "matriculas"))

# Pillow se importa dentro de lee_matricula.py. Se comprueba aquí para dar un
# error legible en vez de una traza al arrancar.
try:
    from lee_matricula import leer_matricula
    from PIL import Image  # noqa: F401 - solo para saber que Pillow está
except ImportError as exc:  # pragma: no cover - depende del entorno
    sys.stderr.write(
        f"ERROR: faltan dependencias del lector ({exc}).\n"
        "       Instálalas con: sudo apt-get install -y tesseract-ocr python3-pil\n"
    )
    raise SystemExit(2) from exc

# Una captura del recuadro de la cámara no llega a 200 KB. El tope es holgado
# para que quepa una foto de móvil, pero corta un cuerpo absurdo antes de
# escribirlo en disco o de pasarlo por Tesseract.
TAMANO_MAXIMO = 2 * 1024 * 1024

# Tesseract es un subproceso: dos a la vez ya saturan la VM de 4 GB. Las
# peticiones que llegan de más esperan su turno en vez de abrir más procesos.
MAX_SIMULTANEAS = 2


def marca_de_tiempo() -> str:
    """Instante actual en ISO 8601 con zona horaria UTC."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def extension_de(datos: bytes) -> str | None:
    """Reconoce el formato por los primeros bytes, sin fiarse del cliente."""
    if datos[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if datos[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if datos[:4] == b"RIFF" and datos[8:12] == b"WEBP":
        return ".webp"
    if datos[:2] == b"BM":
        return ".bmp"
    return None


def tesseract_instalado() -> bool:
    return shutil.which("tesseract") is not None


def crea_manejador(token: str = "", semaforo: threading.Semaphore | None = None):
    """Devuelve la clase del handler con el token y el turno ya enlazados.

    Si `token` no está vacío, POST /lee exige la cabecera X-Tarraco-Token. La
    comparación es en tiempo constante, igual que en el puente.
    """
    turno = semaforo or threading.Semaphore(MAX_SIMULTANEAS)

    class Manejador(BaseHTTPRequestHandler):
        server_version = "TarracoOCR/1.0"

        # -- utilidades ----------------------------------------------------

        def _responde(self, estado: HTTPStatus, cuerpo: dict[str, Any]) -> None:
            datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
            self.send_response(estado)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(datos)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(datos)

        def _error(self, estado: HTTPStatus, mensaje: str) -> None:
            self._responde(estado, {"ok": False, "error": mensaje})

        def log_message(self, formato: str, *args: Any) -> None:
            sys.stdout.write(f"{marca_de_tiempo()} {self.address_string()} {formato % args}\n")
            sys.stdout.flush()

        # -- rutas ---------------------------------------------------------

        def do_GET(self) -> None:  # noqa: N802 - lo impone BaseHTTPRequestHandler
            if self.path.rstrip("/") == "/salud":
                listo = tesseract_instalado()
                self._responde(
                    HTTPStatus.OK if listo else HTTPStatus.SERVICE_UNAVAILABLE,
                    {
                        "ok": listo,
                        "servicio": "ocr-matriculas",
                        "tesseract": listo,
                    },
                )
                return
            self._error(HTTPStatus.NOT_FOUND, "Ruta no encontrada. Usa POST /lee o GET /salud.")

        def do_POST(self) -> None:  # noqa: N802 - lo impone BaseHTTPRequestHandler
            if self.path.rstrip("/") != "/lee":
                self._error(HTTPStatus.NOT_FOUND, "Ruta no encontrada. Solo existe POST /lee.")
                return

            # El token se comprueba antes de leer el cuerpo: quien no lo tiene
            # no llega a mandar una imagen ni a ocupar un turno de Tesseract.
            if token:
                recibido = self.headers.get("X-Tarraco-Token", "").encode("utf-8", "surrogateescape")
                if not hmac.compare_digest(recibido, token.encode("utf-8")):
                    print(
                        f"{marca_de_tiempo()} RECHAZADO {self.address_string()}: "
                        "token ausente o incorrecto",
                        flush=True,
                    )
                    self._error(HTTPStatus.UNAUTHORIZED, "Token inválido o ausente.")
                    return

            if not tesseract_instalado():
                self._error(HTTPStatus.SERVICE_UNAVAILABLE, "Tesseract no está instalado en este servidor.")
                return

            try:
                longitud = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._error(HTTPStatus.BAD_REQUEST, "Content-Length no es un número.")
                return

            if longitud <= 0 or longitud > TAMANO_MAXIMO:
                self._error(
                    HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                    f"El cuerpo tiene que medir entre 1 y {TAMANO_MAXIMO} bytes.",
                )
                return

            datos = self.rfile.read(longitud)
            extension = extension_de(datos)
            if extension is None:
                self._error(
                    HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                    "El cuerpo no es una imagen JPEG, PNG, WEBP ni BMP.",
                )
                return

            empezado = time.monotonic()
            with tempfile.TemporaryDirectory(prefix="tarraco-ocr-") as carpeta:
                ruta = Path(carpeta) / f"captura{extension}"
                ruta.write_bytes(datos)
                with turno:
                    try:
                        resultado = leer_matricula(ruta)
                    except Exception as exc:  # noqa: BLE001 - el servicio no debe caerse por una imagen
                        print(
                            f"{marca_de_tiempo()} ERROR al leer la captura: {exc}",
                            flush=True,
                        )
                        self._error(HTTPStatus.INTERNAL_SERVER_ERROR, "No se ha podido procesar la imagen.")
                        return

            tardado = int((time.monotonic() - empezado) * 1000)

            if resultado.get("ok") and resultado.get("matricula"):
                matricula = str(resultado["matricula"])
                print(
                    f"{marca_de_tiempo()} leida {matricula} ({tardado} ms, {longitud} bytes)",
                    flush=True,
                )
                self._responde(HTTPStatus.OK, {"ok": True, "matricula": matricula, "ms": tardado})
                return

            motivo = str(resultado.get("motivo") or "No se ha podido leer ninguna matrícula.")
            print(
                f"{marca_de_tiempo()} sin lectura ({tardado} ms, {longitud} bytes): {motivo}",
                flush=True,
            )
            self._responde(HTTPStatus.OK, {"ok": False, "motivo": motivo, "ms": tardado})

    return Manejador


def sirve_http(host: str, puerto: int, token: str = "") -> int:
    servidor = ThreadingHTTPServer((host, puerto), crea_manejador(token))
    servidor.daemon_threads = True
    print(f"Servidor OCR escuchando en http://{host}:{puerto}", flush=True)
    if not token:
        print(
            "AVISO: OCR_TOKEN no está definido. Cualquiera que alcance este\n"
            "       puerto puede mandar imágenes al lector. Definelo también en\n"
            "       la aplicación (misma variable) para que las dos hablen igual.",
            flush=True,
        )
    if not tesseract_instalado():
        print("AVISO: tesseract no está en el PATH; /lee responderá 503.", flush=True)
    print(f"  POST http://{host}:{puerto}/lee   (cuerpo: imagen JPEG)", flush=True)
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
    return 0


def construye_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="servidor_ocr.py",
        description="Servicio HTTP que lee matrículas de las imágenes que le manda la aplicación.",
        epilog=(
            "Variables de entorno: OCR_TOKEN (secreto compartido con la aplicación; "
            "sin él el puerto queda abierto).\n\n"
            "Ejemplo: OCR_TOKEN=... python3 ocr/servidor_ocr.py --http-host 0.0.0.0"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--http-host",
        default=os.environ.get("OCR_HOST", "127.0.0.1"),
        help="dirección del servidor HTTP (por defecto 127.0.0.1, solo local)",
    )
    parser.add_argument(
        "--http-port",
        type=int,
        default=int(os.environ.get("OCR_PORT", "8098")),
        help="puerto del servidor HTTP (por defecto 8098)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = construye_parser().parse_args(argv)
    return sirve_http(args.http_host, args.http_port, os.environ.get("OCR_TOKEN", ""))


if __name__ == "__main__":
    raise SystemExit(main())
