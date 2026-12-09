# lee_matricula.py · leer la matrícula de una foto, sin OpenCV
#
# POR QUÉ ASÍ
# El 9/12/2026 se comprobó lo que hay de verdad en el portátil de clase:
#   - Tesseract 5.3.4 instalado, con los idiomas `eng` y `osd` (no hay `spa`).
#   - Pillow instalado.
#   - NO hay OpenCV (cv2), NI numpy, NI pytesseract, NI webcam (/dev/video* vacío).
# Así que el preprocesado se hace con Pillow y Tesseract se llama por subproceso.
# Para una matrícula española el idioma no importa: son cuatro cifras y tres
# consonantes, y se le pasan a Tesseract como lista blanca de caracteres.
#
# LO QUE ESTÁ PROBADO Y LO QUE NO
#   Probado aquí: una imagen de matrícula impresa se lee exacta (4821KJM) con
#   recorte de la vía y binarizado. Ver `prueba_lee_matricula.py`.
#   No probado: una foto real de un papel escrito a mano, ni la captura desde
#   una webcam, porque este PC no tiene cámara.
#
# USO
#   python3 lee_matricula.py foto.jpg
#   python3 lee_matricula.py foto.jpg --depura     # guarda los pasos intermedios
#   from lee_matricula import leer_matricula
#   leer_matricula("foto.jpg")   ->  {"ok": True, "matricula": "4821KJM", "texto": ...}

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

try:
    from PIL import Image, ImageOps
except ImportError:
    sys.stderr.write("ERROR: falta Pillow.\n")
    raise SystemExit(2)

# Matrícula española desde el año 2000: cuatro cifras y tres consonantes.
# No lleva vocales, ni Q, ni Ñ, para que no se confunda con palabras.
PATRON = re.compile(r"^[0-9]{4}[BCDFGHJKLMNPRSTVWXYZ]{3}$")
CONSONANTES = "BCDFGHJKLMNPRSTVWXYZ"
BLANCA = "0123456789" + CONSONANTES

# Las dos formas de leer que se prueban, de la más estricta a la más suelta.
MODOS = (
    ("--psm 7", 7),     # una sola línea de texto
    ("--psm 8", 8),     # una sola palabra
    ("--psm 13", 13),   # línea cruda, sin maquetación
)

# Recortes que se prueban sobre la imagen original, en proporción del ancho y
# del alto. No hay un recorte bueno para todas las fotos, y probar cuatro
# cuesta milisegundos. El del medio es el que mejor va cuando la matrícula
# ocupa el centro; el grande sirve cuando la foto ya viene ajustada.
RECORTES = (
    (0.04, 0.10, 0.96, 0.90),
    (0.02, 0.05, 0.98, 0.95),
    (0.08, 0.18, 0.92, 0.82),
    (0.00, 0.00, 1.00, 1.00),
)


def _limpia(bruto: str) -> str:
    """Quita todo lo que no sea cifra o consonante y pasa a mayúsculas."""
    return "".join(c for c in bruto.upper() if c in BLANCA)


def _tesseract(ruta: Path, psm: int) -> str:
    orden = [
        "tesseract", str(ruta), "-",
        "--psm", str(psm),
        "-c", "tessedit_char_whitelist=" + BLANCA,
    ]
    r = subprocess.run(orden, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return ""
    return r.stdout


def prepara(ruta: Path, recorte=None, depura: bool = False) -> Path:
    """Recorta, pasa a gris y binariza. Devuelve la imagen preparada.

    El recorte es lo que más mejora el resultado: en la prueba del 9/12, sin
    recortar Tesseract leía «[4821 KjM |» y recortando leía «4821KJM». El
    marco de la matrícula se confunde con una letra.
    """
    im = Image.open(ruta)
    im = ImageOps.exif_transpose(im)      # las fotos de móvil vienen giradas
    ancho, alto = im.size

    # Si la imagen es muy grande, se reduce: Tesseract va mejor entre 300 y
    # 1000 px de ancho para una línea de texto.
    if ancho > 1200:
        factor = 1200 / ancho
        im = im.resize((1200, int(alto * factor)))

    gris = im.convert("L")
    w, h = gris.size
    x0, y0, x1, y1 = recorte or RECORTES[0]
    gris = gris.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1)))

    # Binarizado simple. Pillow no necesita numpy para esto.
    bw = gris.point(lambda p: 0 if p < 128 else 255)

    if depura:
        destino = ruta.with_name(ruta.stem + "-prep.png")
        bw.save(destino)
        print(f"  preparada: {destino}")

    return _guarda_temporal(bw, ruta)


def _guarda_temporal(im, original: Path) -> Path:
    tmp = original.with_name(original.stem + "-tmp-prep.png")
    im.save(tmp)
    return tmp


def leer_matricula(ruta, depura: bool = False) -> dict:
    """Devuelve la matrícula leída, o el motivo por el que no se ha podido."""
    ruta = Path(ruta)
    if not ruta.is_file():
        return {"ok": False, "motivo": f"no existe el fichero: {ruta}"}

    try:
        # Se prueba cada recorte por separado y se para en el primero que da
        # una matrícula válida. Es barato y sube el acierto de dos a cinco de
        # seis en las pruebas del 9/12 con tipografías legibles.
        intentos = []
        for recorte in RECORTES:
            preparada = prepara(ruta, recorte, depura)
            for etiqueta, psm in MODOS:
                bruto = _tesseract(preparada, psm)
                limpio = _limpia(bruto)
                intentos.append({"recorte": recorte, "modo": etiqueta,
                                 "bruto": bruto.strip(), "limpio": limpio})

                if PATRON.match(limpio):
                    return {"ok": True, "matricula": limpio, "intentos": intentos}
                # A veces Tesseract pega la matrícula a otra cosa: se busca dentro.
                for trozo in re.findall(r"[0-9]{4}[BCDFGHJKLMNPRSTVWXYZ]{3}", limpio):
                    return {"ok": True, "matricula": trozo, "intentos": intentos,
                            "nota": "encontrada dentro de un texto más largo"}
    except Exception as exc:                      # noqa: BLE001
        return {"ok": False, "motivo": f"no se pudo preparar la imagen: {exc}"}

    return {"ok": False, "motivo": "ningún recorte ni modo ha dado una matrícula válida",
            "intentos": intentos}


def main() -> int:
    p = argparse.ArgumentParser(description="Lee la matrícula de una foto.")
    p.add_argument("imagen")
    p.add_argument("--depura", action="store_true",
                   help="guarda la imagen preparada, para ver qué ve Tesseract")
    a = p.parse_args()

    r = leer_matricula(a.imagen, depura=a.depura)
    print()
    if r["ok"]:
        print("MATRÍCULA:", r["matricula"])
        if r.get("nota"):
            print("nota:", r["nota"])
        return 0

    print("NO SE HA PODIDO LEER:", r["motivo"])
    for i in r.get("intentos", []):
        print(f"  {i['modo']}: bruto={i['bruto']!r} limpio={i['limpio']!r}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
