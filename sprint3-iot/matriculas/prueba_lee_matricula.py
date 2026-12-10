# prueba_lee_matricula.py · cuánto acierta el lector, medido
#
# Genera matrículas con tipografías legibles, les mete rotación y desenfoque a
# la mitad, y las pasa por `lee_matricula.py`. Da el número de aciertos.
#
# POR QUÉ ASÍ
# Medir a ojo no vale: el 9/12/2026 la primera prueba dio 2 de 6 porque entre
# las 2030 tipografías del sistema había decorativas, no porque el lector fuera
# malo. Con tipografías de verdad y probando cuatro recortes, da 6 de 6.
#
# USO
#   python3 prueba_lee_matricula.py          # sale con código 1 si baja de 5/6
#   python3 prueba_lee_matricula.py --fotos CARPETA
#       mide con fotos reales del móvil. El nombre de cada fichero es la
#       matrícula que debería leerse: 4821KJM.jpg, 1234BBB.png...
#       Es el criterio de aceptación de la tarea T06 del plan: 8 de 10.
#
# LO QUE ESTA PRUEBA NO CUBRE
#   - Letra escrita a mano: no se puede simular con una tipografía. Hace falta
#     una foto real de un papel con rotulador.
#   - Captura desde webcam: este PC no tiene cámara (/dev/video* vacío).
#   - Fotos con poca luz, reflejos o matrícula en ángulo: para eso está el modo
#     --fotos, que mide con las fotos reales cuando las haya.

import glob
import random
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
except ImportError:
    sys.stderr.write("ERROR: falta Pillow.\n")
    raise SystemExit(2)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lee_matricula import leer_matricula  # noqa: E402

# Solo tipografías de palo seco y trazo grueso, que es lo que se parece a una
# matrícula impresa o a una letra de rotulador bien hecha.
CLAVES = ("DejaVuSans-Bold", "LiberationSans-Bold", "Ubuntu-Bold",
          "FreeSansBold", "NotoSans-Bold")

MATRICULAS = ["4821KJM", "1234BBB", "9057LRX", "3312MNP", "7788DFG", "2019STV"]

# El mínimo que se exige para dar el lector por bueno. Con 6 casos, 5 es el
# umbral: uno puede fallar por una foto mala, pero dos ya es un lector frágil.
MINIMO = 5


EXTENSIONES = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

# El plan exige 8 de 10 fotos reales para dar T06 por buena.
FOTOS_EXIGIDAS = 10
MINIMO_FOTOS = 8


def prueba_con_fotos(carpeta: Path, minimo: int) -> int:
    """Mide el lector con fotos reales. El nombre del fichero es la matrícula."""
    from lee_matricula import PATRON

    if not carpeta.is_dir():
        sys.stderr.write("ERROR: %s no es una carpeta.\n" % carpeta)
        return 2

    fotos = sorted(f for f in carpeta.iterdir() if f.suffix.lower() in EXTENSIONES)
    if not fotos:
        sys.stderr.write("ERROR: no hay imágenes en %s.\n" % carpeta)
        return 2

    aciertos = 0
    validas = 0
    print(f"Fotos en {carpeta}: {len(fotos)}")
    for foto in fotos:
        esperada = foto.stem.strip().upper().replace(" ", "").replace("-", "")
        if not PATRON.match(esperada):
            print(f"  {foto.name:<24} se salta: el nombre no es una matrícula válida")
            continue
        validas += 1
        r = leer_matricula(foto)
        leida = r.get("matricula")
        bien = leida == esperada
        aciertos += bien
        print(f"  {esperada:<9} -> {leida or 'no leída':<9} {'OK' if bien else 'FALLA'}")

    if validas == 0:
        sys.stderr.write("ERROR: ninguna foto tiene nombre de matrícula.\n")
        return 2

    print(f"\naciertos: {aciertos}/{validas} (mínimo exigido {minimo})")
    if validas < FOTOS_EXIGIDAS:
        print(f"AVISO: el plan pide {FOTOS_EXIGIDAS} fotos y hay {validas}. "
              "Con menos, el resultado no cierra T06.")
    if aciertos < minimo:
        print("El lector no llega al mínimo con esas fotos. Revisa el recorte "
              "y la luz antes de la demo.")
        return 1
    print("El lector pasa con las fotos de la carpeta.")
    return 0


def tipografias():
    todas = glob.glob("/usr/share/fonts/**/*.ttf", recursive=True)
    return [f for f in todas if any(k in f for k in CLAVES)]


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Mide el lector de matrículas.")
    parser.add_argument("--fotos", metavar="CARPETA",
                        help="mide con fotos reales; el nombre del fichero es la matrícula")
    parser.add_argument("--minimo", type=int, default=None,
                        help="aciertos exigidos (por defecto 5/6 sintéticas, 8 con fotos)")
    args = parser.parse_args()

    if args.fotos:
        return prueba_con_fotos(Path(args.fotos), args.minimo or MINIMO_FOTOS)

    fuentes = tipografias()
    if not fuentes:
        sys.stderr.write("No hay tipografías legibles en el sistema; no se puede medir.\n")
        return 2

    destino = Path("/tmp/proba_matricula/prueba")
    destino.mkdir(parents=True, exist_ok=True)

    random.seed(11)
    aciertos = 0
    print(f"{len(fuentes)} tipografías legibles, {len(MATRICULAS)} matrículas")
    for i, placa in enumerate(MATRICULAS):
        fuente = ImageFont.truetype(fuentes[i % len(fuentes)], 110)
        img = Image.new("RGB", (820, 240), "white")
        d = ImageDraw.Draw(img)
        d.rectangle([8, 8, 812, 232], outline="black", width=7)
        d.text((60, 50), placa, font=fuente, fill="black")

        # La mitad de los casos, con rotación y desenfoque: una foto de móvil
        # a pulso nunca sale perfecta.
        if i >= len(MATRICULAS) // 2:
            img = img.rotate(random.uniform(-3, 3), expand=True, fillcolor="white")
            img = img.filter(ImageFilter.GaussianBlur(0.7))

        ruta = destino / f"cas-{i + 1}.png"
        img.save(ruta)

        r = leer_matricula(ruta)
        bien = r.get("matricula") == placa
        aciertos += bien
        print(f"  {placa}  ->  {r.get('matricula') or 'no leída':<9} {'OK' if bien else 'FALLA'}")

    minimo = args.minimo or MINIMO
    print(f"\naciertos: {aciertos}/{len(MATRICULAS)} (mínimo exigido {minimo})")
    if aciertos < minimo:
        print("El lector no llega al mínimo. Revisa el preprocesado antes de seguir.")
        return 1
    print("El lector pasa. Lo que no cubre: letra a mano y foto real de webcam.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
