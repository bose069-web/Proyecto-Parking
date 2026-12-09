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
#
# LO QUE ESTA PRUEBA NO CUBRE
#   - Letra escrita a mano: no se puede simular con una tipografía. Hace falta
#     una foto real de un papel con rotulador.
#   - Captura desde webcam: este PC no tiene cámara (/dev/video* vacío).
#   - Fotos con poca luz, reflejos o matrícula en ángulo. Se probarán con fotos
#     de móvil cuando las haya.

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


def tipografias():
    todas = glob.glob("/usr/share/fonts/**/*.ttf", recursive=True)
    return [f for f in todas if any(k in f for k in CLAVES)]


def main() -> int:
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

    print(f"\naciertos: {aciertos}/{len(MATRICULAS)} (mínimo exigido {MINIMO})")
    if aciertos < MINIMO:
        print("El lector no llega al mínimo. Revisa el preprocesado antes de seguir.")
        return 1
    print("El lector pasa. Lo que no cubre: letra a mano y foto real de webcam.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
