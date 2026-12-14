#!/usr/bin/env python3
"""Revisión estática de defensas contra inyección de código.

No sustituye a las pruebas contra la aplicación en marcha (`tests/e2e_client.py`
tiene la sección 11 con SQLi, XSS, traversal y métricas), pero cubre lo que el
HTTP no enseña: que no haya funciones peligrosas en el código, que ninguna
consulta concatene directamente una variable de la petición y que las salidas
pasan por el escapado con ENT_QUOTES.

Uso:
    python3 tests/check_injection.py

Sale con 0 si no hay hallazgos y 1 si hay alguno.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"


def strip_comments(src: str) -> str:
    """Quita comentarios PHP (//, # y /* */) respetando cadenas."""
    out: list[str] = []
    i, n = 0, len(src)
    quote = ""
    while i < n:
        ch = src[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(src[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = ""
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if src.startswith("//", i) or ch == "#":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if src.startswith("/*", i):
            end = src.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def strip_strings(src: str) -> str:
    """Sustituye el contenido de las cadenas por vacío para buscar llamadas."""
    out: list[str] = []
    i, n = 0, len(src)
    while i < n:
        ch = src[i]
        if ch in ("'", '"'):
            quote = ch
            i += 1
            while i < n and src[i] != quote:
                if src[i] == "\\":
                    i += 2
                else:
                    i += 1
            i += 1
            out.append(quote + quote)
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def revisa_php(path: Path) -> list[str]:
    errores: list[str] = []
    raw = path.read_text(encoding="utf-8")
    codigo = strip_comments(raw)
    sin_cadenas = strip_strings(codigo)
    rel = path.relative_to(APP.parent)

    # 1. Funciones peligrosas. PDO::exec() con SQL fijo es legítimo; la función
    #    exec() de PHP no se usa en ninguna parte.
    peligrosas = ("eval", "shell_exec", "system", "passthru", "popen",
                  "proc_open", "pcntl_exec", "create_function", "unserialize",
                  "extract")
    for nombre in peligrosas:
        if re.search(r"(?<![A-Za-z0-9_>])" + nombre + r"\s*\(", sin_cadenas):
            errores.append(f"{rel}: aparece la función peligrosa {nombre}()")
    if re.search(r"(?<![A-Za-z0-9_>])exec\s*\(", sin_cadenas):
        errores.append(f"{rel}: aparece la función exec()")

    # 2. Inclusión de ficheros con datos de la petición.
    if re.search(r"\b(?:include|require)(?:_once)?\b[^;]*\$_", codigo):
        errores.append(f"{rel}: include/require con datos de la petición")

    # 3. Consultas SQL que concatenan una variable de la petición.
    for m in re.finditer(
        r"(['\"])(?:(?!\1).){0,400}\b(?:SELECT|INSERT|UPDATE|DELETE|ORDER\s+BY|LIMIT)\b"
        r"(?:(?!\1).){0,400}\1\s*\.\s*\$_",
        codigo,
        re.IGNORECASE | re.DOTALL,
    ):
        errores.append(f"{rel}: consulta SQL concatenada con una variable de la petición")

    # 4. Salida directa de una variable de la petición.
    if re.search(r"(?:\becho\s+|\<\?=\s*)\$_(?:GET|POST|REQUEST|COOKIE|FILES)\b", codigo):
        errores.append(f"{rel}: superglobal impreso sin escapar")

    # 5. htmlspecialchars sin ENT_QUOTES.
    lineas = codigo.splitlines()
    for i, linea in enumerate(lineas):
        if "htmlspecialchars" not in linea:
            continue
        bloque = linea
        j = i + 1
        while ";" not in bloque and j < len(lineas):
            bloque += " " + lineas[j]
            j += 1
        if "ENT_QUOTES" not in bloque:
            errores.append(f"{rel}: htmlspecialchars sin ENT_QUOTES")

    # 6. La sesión y la configuración no deben imprimir errores en pantalla.
    return errores


def main() -> int:
    ficheros = sorted(APP.rglob("*.php"))
    errores: list[str] = []
    for f in ficheros:
        errores.extend(revisa_php(f))

    php_ini = APP / "docker" / "php.ini"
    ini = php_ini.read_text(encoding="utf-8") if php_ini.is_file() else ""
    if "display_errors = Off" not in ini:
        errores.append("app/docker/php.ini: display_errors no está en Off")

    db = APP / "config" / "database.php"
    if "PDO::ATTR_EMULATE_PREPARES" not in db.read_text(encoding="utf-8") \
            or "false" not in db.read_text(encoding="utf-8"):
        errores.append("app/config/database.php: las sentencias preparadas nativas no están activas")

    htaccess = APP / "public" / ".htaccess"
    texto_ht = htaccess.read_text(encoding="utf-8") if htaccess.is_file() else ""
    for extension in ("sql", "md", "ini", "log", "env"):
        if extension not in texto_ht:
            errores.append(f"app/public/.htaccess: no se deniega la extensión .{extension}")

    uploads = APP / "public" / "uploads" / ".htaccess"
    if not uploads.is_file() or "Require all denied" not in uploads.read_text(encoding="utf-8"):
        errores.append("app/public/uploads/.htaccess: no deniega la ejecución de scripts")

    print(f"Archivos PHP revisados: {len(ficheros)}")
    if errores:
        print("\nHALLAZGOS:")
        for e in errores:
            print("  x " + e)
        return 1

    print("Sin funciones peligrosas, sin SQL concatenado con la petición,")
    print("sin salida de superglobales sin escapar, htmlspecialchars con ENT_QUOTES,")
    print("preparadas nativas activas, display_errors Off y .htaccess restrictivo.")
    print("RESULTADO: sin hallazgos de inyección en el código.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
