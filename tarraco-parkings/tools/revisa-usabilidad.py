#!/usr/bin/env python3
"""Repaso de usabilidad leyendo el HTML que generan las vistas PHP.

No hay intérprete PHP ni navegador en este PC, así que esto no sustituye a
probar la aplicación: es un rastreo estático del marcado que sí se puede leer.
Cada hallazgo trae fichero, línea y el motivo, para poder discutirlo con datos.

Cómo se lee una vista: se sustituye cada bloque `<?php ... ?>` y cada `<?= ... ?>`
por espacios, conservando los saltos de línea. Así los números de línea del
informe son los del fichero y las etiquetas HTML quedan enteras, sin que un
`?>` dentro de un atributo corte la etiqueta a la mitad.

Uso:
    python tools/revisa-usabilidad.py [--min-severidad media]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
VISTAS = sorted(RAIZ.glob("app/public/**/*.php")) + sorted(RAIZ.glob("app/templates/*.php"))

ETIQUETAS_GENERICAS = {
    "aquí", "aqui", "clic aquí", "click aquí", "pincha aquí", "más", "ver más",
    "leer más", "detalles", "detalle", "enlace", "este enlace", "ver", "»",
    "ver más »", "más información",
}

RE_PHP = re.compile(r"<\?(?:php|=|).*?\?>", re.DOTALL)
RE_INPUT = re.compile(r"<(input|select|textarea)\b([^>]*)>", re.IGNORECASE)
RE_ID = re.compile(r'\bid\s*=\s*"([^"]*)"', re.IGNORECASE)
RE_LABEL_FOR = re.compile(r'<label[^>]*\bfor\s*=\s*"([^"]*)"', re.IGNORECASE)
RE_A = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.IGNORECASE | re.DOTALL)
RE_BUTTON = re.compile(r"<button\b([^>]*)>", re.IGNORECASE)
RE_IMG = re.compile(r"<img\b([^>]*)>", re.IGNORECASE)
RE_TABLE = re.compile(r"<table\b[^>]*>(.*?)</table>", re.IGNORECASE | re.DOTALL)
RE_H = re.compile(r"<h([1-6])\b", re.IGNORECASE)
RE_DATETIME = re.compile(r'<input[^>]*type\s*=\s*"datetime-local"[^>]*>', re.IGNORECASE)

# Hallazgos revisados y aceptados, con el motivo. Se imprimen aparte para que
# el informe no los mezcle con lo que queda por arreglar, pero sin esconderlos.
ACEPTADOS = {
    "app/public/admin/reservations.php:datetime-local sin min": (
        "el administrador corrige reservas ya creadas y puede necesitar una "
        "hora pasada; el servidor sigue validando el rango"
    ),
}


def aplana(texto: str) -> str:
    """Sustituye los bloques PHP por espacios, conservando los saltos de línea."""
    def espacios(m: re.Match[str]) -> str:
        return "".join("\n" if c == "\n" else " " for c in m.group(0))

    return RE_PHP.sub(espacios, texto)


def linea_de(texto: str, pos: int) -> int:
    return texto.count("\n", 0, pos) + 1


def texto_plano(fragmento: str) -> str:
    sin_tags = re.sub(r"<[^>]+>", " ", fragmento)
    return re.sub(r"\s+", " ", sin_tags).strip().lower()


def revisa(fichero: Path) -> list[tuple[str, str, str]]:
    original = fichero.read_text(encoding="utf-8", errors="replace")
    texto = aplana(original)
    rel = fichero.relative_to(RAIZ).as_posix()
    hallazgos: list[tuple[str, str, str]] = []

    for ident in {m.group(1) for m in RE_ID.finditer(texto)}:
        repeticiones = len(re.findall(r'id\s*=\s*"%s"' % re.escape(ident), texto))
        if repeticiones > 1:
            primera = RE_ID.search(texto, texto.find('id="%s"' % ident))
            hallazgos.append(("media", f"{rel}:{linea_de(texto, primera.start()) if primera else 0}",
                              f'id="{ident}" repetido {repeticiones} veces en la misma página'))

    for_label = set(RE_LABEL_FOR.findall(texto))
    for m in RE_INPUT.finditer(texto):
        etiqueta, attrs = m.group(1).lower(), m.group(2)
        lin = linea_de(texto, m.start())
        bajo = attrs.lower()
        if 'type="hidden"' in bajo:
            continue
        if re.search(r'type\s*=\s*"(submit|button|image|reset)"', bajo):
            continue
        tiene = bool(re.search(r"aria-label\s*=|aria-labelledby\s*=", bajo))
        ident = RE_ID.search(attrs)
        if ident and ident.group(1) in for_label:
            tiene = True
        if not tiene:
            antes = texto[max(0, m.start() - 600):m.start()]
            if antes.rfind("<label") > antes.rfind("</label>"):
                tiene = True
        if not tiene:
            hallazgos.append(("alta", f"{rel}:{lin}", f"<{etiqueta}> sin etiqueta asociada"))
        if 'type="password"' in bajo and "autocomplete" not in bajo:
            hallazgos.append(("baja", f"{rel}:{lin}",
                              "campo de contraseña sin autocomplete"))
        if 'type="email"' in bajo and "autocomplete" not in bajo:
            hallazgos.append(("baja", f"{rel}:{lin}", "campo de correo sin autocomplete"))

    for m in RE_DATETIME.finditer(texto):
        if "min=" not in m.group(0).lower():
            hallazgos.append(("media", f"{rel}:{linea_de(texto, m.start())}",
                              "datetime-local sin min: el navegador deja elegir horas pasadas"))

    for m in RE_A.finditer(texto):
        attrs, interior = m.group(1), m.group(2)
        visible = texto_plano(interior)
        if visible in ETIQUETAS_GENERICAS:
            hallazgos.append(("media", f"{rel}:{linea_de(texto, m.start())}",
                              f"texto de enlace poco descriptivo: «{visible}»"))
        if re.search(r"target\s*=\s*['\"]_blank", attrs, re.IGNORECASE) and \
                "noopener" not in attrs.lower():
            hallazgos.append(("baja", f"{rel}:{linea_de(texto, m.start())}",
                              "enlace a otra pestaña sin rel=noopener"))

    for m in RE_BUTTON.finditer(texto):
        if "type=" not in m.group(1).lower():
            hallazgos.append(("baja", f"{rel}:{linea_de(texto, m.start())}",
                              "<button> sin type: dentro de un formulario actúa como submit"))

    for m in RE_IMG.finditer(texto):
        if "alt=" not in m.group(1).lower():
            hallazgos.append(("alta", f"{rel}:{linea_de(texto, m.start())}", "<img> sin alt"))

    for m in RE_TABLE.finditer(texto):
        if "<caption" not in m.group(1).lower():
            hallazgos.append(("baja", f"{rel}:{linea_de(texto, m.start())}", "tabla sin <caption>"))

    niveles = [(int(m.group(1)), linea_de(texto, m.start())) for m in RE_H.finditer(texto)]
    for (previo, _), (actual, lin) in zip(niveles, niveles[1:]):
        if actual - previo > 1:
            hallazgos.append(("media", f"{rel}:{lin}",
                              f"salto de encabezado h{previo} a h{actual}"))

    return hallazgos


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-severidad", default="baja", choices=["alta", "media", "baja"])
    args = parser.parse_args(argv[1:])

    orden = {"alta": 0, "media": 1, "baja": 2}
    limite = orden[args.min_severidad]

    todos: list[tuple[str, str, str]] = []
    for fichero in VISTAS:
        todos += [h for h in revisa(fichero) if orden[h[0]] <= limite]

    todos.sort(key=lambda h: (orden[h[0]], h[1]))

    quedan: list[tuple[str, str, str]] = []
    aceptados: list[tuple[str, str]] = []
    for severidad, donde, que in todos:
        clave = f"{donde.split(':')[0]}:{que.split(':')[0]}"
        if clave in ACEPTADOS:
            aceptados.append((donde, f"{que} — aceptado: {ACEPTADOS[clave]}"))
        else:
            quedan.append((severidad, donde, que))

    for severidad, donde, que in quedan:
        print(f"{severidad.upper():5} {donde:44} {que}")

    if aceptados:
        print("\nRevisados y aceptados (no se tocan):")
        for donde, que in aceptados:
            print(f"  {donde:44} {que}")

    print(f"\n{len(VISTAS)} vistas, {len(quedan)} hallazgos por corregir "
          f"({sum(1 for h in quedan if h[0] == 'alta')} altos, "
          f"{sum(1 for h in quedan if h[0] == 'media')} medios, "
          f"{sum(1 for h in quedan if h[0] == 'baja')} bajos), "
          f"{len(aceptados)} aceptados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
