#!/usr/bin/env python3
"""
prueba_servidor_ocr.py · el servicio OCR responde bien por HTTP

Arranca el servidor en un puerto libre, le manda una imagen de matrícula
generada con Pillow y comprueba la respuesta. No toca la VM ni la aplicación:
sirve para ver en dos segundos que el servidor, Pillow y Tesseract están bien.

USO
    python3 ocr/prueba_servidor_ocr.py
    python3 ocr/prueba_servidor_ocr.py --token secreto   # prueba el token
"""

from __future__ import annotations

import argparse
import glob
import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.stderr.write("ERROR: falta Pillow (sudo apt-get install -y python3-pil).\n")
    raise SystemExit(2)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from servidor_ocr import crea_manejador, tesseract_instalado  # noqa: E402

CLAVES = ("DejaVuSans-Bold", "LiberationSans-Bold", "Ubuntu-Bold",
          "FreeSansBold", "NotoSans-Bold")
MATRICULA = "4821KJM"


def fuente() -> str:
    todas = glob.glob("/usr/share/fonts/**/*.ttf", recursive=True)
    for clave in CLAVES:
        for ruta in todas:
            if clave in ruta:
                return ruta
    raise SystemExit("No hay ninguna tipografía legible en /usr/share/fonts.")


def imagen_matricula(matricula: str) -> bytes:
    """Dibuja una matrícula como la del lector: 820x240, marco negro y letra gorda."""
    img = Image.new("RGB", (820, 240), "white")
    dibujo = ImageDraw.Draw(img)
    dibujo.rectangle([8, 8, 812, 232], outline="black", width=7)
    dibujo.text((60, 50), matricula, font=ImageFont.truetype(fuente(), 110), fill="black")
    from io import BytesIO

    salida = BytesIO()
    img.save(salida, format="JPEG", quality=92)
    return salida.getvalue()


def peticion(url: str, cuerpo: bytes | None = None, cabeceras: dict[str, str] | None = None) -> tuple[int, dict]:
    req = urllib.request.Request(url, data=cuerpo, headers=cabeceras or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description="Prueba HTTP del servicio OCR.")
    ap.add_argument("--token", default="", help="si se indica, el servidor exige este token")
    args = ap.parse_args()

    if not tesseract_instalado():
        sys.stderr.write("ERROR: falta tesseract (sudo apt-get install -y tesseract-ocr).\n")
        return 2

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), crea_manejador(args.token))
    servidor.daemon_threads = True
    puerto = servidor.server_address[1]
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    base = f"http://127.0.0.1:{puerto}"

    ok = 0
    total = 0

    def comprueba(nombre: str, condicion: bool, detalle: str = "") -> None:
        nonlocal ok, total
        total += 1
        if condicion:
            ok += 1
            print(f"  OK    {nombre}")
        else:
            print(f"  FALLO {nombre}" + (f" :: {detalle}" if detalle else ""))

    try:
        estado, datos = peticion(base + "/salud")
        comprueba("GET /salud responde 200 y ok", estado == 200 and datos.get("ok") is True, f"{estado} {datos}")

        cabeceras = {"Content-Type": "image/jpeg"}
        if args.token:
            cabeceras["X-Tarraco-Token"] = args.token

        estado, datos = peticion(base + "/lee", imagen_matricula(MATRICULA), cabeceras)
        comprueba("POST /lee lee la matrícula de la imagen",
                  estado == 200 and datos.get("ok") is True and datos.get("matricula") == MATRICULA,
                  f"{estado} {datos}")

        # Un folio en blanco no tiene matrícula: el servicio contesta 200 con ok=false.
        from io import BytesIO
        en_blanco = BytesIO()
        Image.new("RGB", (640, 240), "white").save(en_blanco, format="JPEG")
        estado, datos = peticion(base + "/lee", en_blanco.getvalue(), cabeceras)
        comprueba("una imagen sin texto devuelve ok=false sin romper el servicio",
                  estado == 200 and datos.get("ok") is False, f"{estado} {datos}")

        estado, datos = peticion(base + "/lee", b"esto no es una imagen", cabeceras)
        comprueba("un cuerpo que no es imagen se rechaza con 415",
                  estado == 415 and datos.get("ok") is False, f"{estado} {datos}")

        estado, datos = peticion(base + "/lee", b"", cabeceras)
        comprueba("un cuerpo vacío se rechaza con 413", estado == 413, f"{estado} {datos}")

        estado, datos = peticion(base + "/otra-cosa", b"", cabeceras)
        comprueba("una ruta que no existe da 404", estado == 404, f"{estado} {datos}")

        if args.token:
            estado, datos = peticion(base + "/lee", imagen_matricula(MATRICULA),
                                     {"Content-Type": "image/jpeg"})
            comprueba("sin token, POST /lee da 401", estado == 401, f"{estado} {datos}")
            estado, datos = peticion(base + "/lee", imagen_matricula(MATRICULA),
                                     {"Content-Type": "image/jpeg", "X-Tarraco-Token": "malo"})
            comprueba("con token incorrecto, POST /lee da 401", estado == 401, f"{estado} {datos}")
    finally:
        servidor.shutdown()
        servidor.server_close()

    print(f"\nRESULTADO: {ok}/{total} comprobaciones correctas.")
    return 0 if ok == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
