#!/usr/bin/env python3
"""Prueba de extremo a extremo del lector de matrículas con cámara.

La cámara es solo de administración. La prueba crea una cuenta de cliente, un
vehículo y una reserva (el camino normal del cliente), y comprueba que:
  - el cliente NO puede entrar en /camara.php ni llamar a /ocr.php ni a
    /api/acceso.php (403), y que su Control de acceso no enlaza la cámara;
  - el operador (solo consulta) tampoco;
  - un auxiliar de Parc Central sí: ve solo su parking, lee la imagen con
    /ocr.php y registra entrada y salida por /api/acceso.php, con el aviso al
    puente de la barrera (que es lo que mueve el servo).

Contra el stack real de la VM, con el servicio OCR, el puente y el simulador
arrancados.

Uso:
    python3 tests/prueba_camara.py --host https://127.0.0.1:9443
"""
from __future__ import annotations

import argparse
import glob
import io
import re
import time
from datetime import datetime, timedelta

import requests
import urllib3
from PIL import Image, ImageDraw, ImageFont

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

OK = 0
FALLOS = 0
CLAVES = ("DejaVuSans-Bold", "LiberationSans-Bold", "Ubuntu-Bold",
          "FreeSansBold", "NotoSans-Bold")


def check(nombre: str, condicion: bool, detalle: str = "") -> bool:
    global OK, FALLOS
    if condicion:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FALLOS += 1
        print(f"  FALLO {nombre}" + (f" :: {detalle}" if detalle else ""))
    return condicion


def csrf(html: str) -> str | None:
    m = re.search(r'name="_csrf" value="([^"]+)"', html)
    return m.group(1) if m else None


def es_json(r: requests.Response) -> bool:
    return r.headers.get("Content-Type", "").startswith("application/json")


def matricula_nueva() -> str:
    n = int(time.time() * 1000) % 10000
    consonantes = "BCDFGHJKLMNPRSTVWXYZ"
    l1 = consonantes[(n // 17) % len(consonantes)]
    l2 = consonantes[(n // 23) % len(consonantes)]
    l3 = consonantes[(n // 31) % len(consonantes)]
    return f"{n:04d}{l1}{l2}{l3}"


def dni_unico() -> str:
    # Con la letra de control correcta: el alta la comprueba.
    n = int(time.time() * 7) % 100000000
    return f"{n:08d}" + "TRWAGMYFPDXBNJZSQVHLCKE"[n % 23]


def fuente() -> str:
    todas = glob.glob("/usr/share/fonts/**/*.ttf", recursive=True)
    for clave in CLAVES:
        for ruta in todas:
            if clave in ruta:
                return ruta
    raise SystemExit("No hay ninguna tipografía legible en /usr/share/fonts.")


def imagen_matricula(matricula: str) -> bytes:
    img = Image.new("RGB", (820, 240), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([8, 8, 812, 232], outline="black", width=7)
    d.text((60, 50), matricula, font=ImageFont.truetype(fuente(), 110), fill="black")
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=92)
    return out.getvalue()


def registrar_cliente(s, base: str, email: str, clave: str) -> None:
    r = s.get(base + "/register.php", timeout=15)
    r = s.post(base + "/register.php",
               data={"nombre": "Camara", "apellidos": "Prueba",
                     "email": email, "telefono": "600000001",
                     "documento_ident": dni_unico(),
                     "password": clave, "password2": clave,
                     "_csrf": csrf(r.text)},
               timeout=20, allow_redirects=True)
    check("el registro crea la cuenta", "Cuenta creada" in r.text or "Entrar" in r.text)


def login_admin(base: str, email: str, clave: str) -> requests.Session:
    s = requests.Session()
    s.verify = False
    r = s.get(base + "/admin/login.php", timeout=15)
    r = s.post(base + "/admin/login.php",
               data={"email": email, "password": clave, "_csrf": csrf(r.text)},
               timeout=15, allow_redirects=False)
    check(f"login de administración {email} (303)", r.status_code == 303, f"rebut {r.status_code}")
    return s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="https://127.0.0.1:9443")
    args = ap.parse_args()
    base = args.host.rstrip("/")
    print(f"Sobre {base}\n")

    print("1. Sin sesión no se usa la cámara")
    anon = requests.Session()
    anon.verify = False
    r = anon.get(base + "/camara.php", timeout=15, allow_redirects=False)
    check("GET /camara.php redirige al login de administración",
          r.status_code == 303 and "/admin/login.php" in r.headers.get("Location", ""),
          f"{r.status_code} {r.headers.get('Location')}")
    for ruta in ("/ocr.php", "/api/acceso.php"):
        r = anon.post(base + ruta, timeout=15)
        check(f"POST {ruta} sin sesión da 403 JSON sin_permiso",
              r.status_code == 403 and es_json(r) and r.json().get("motivo") == "sin_permiso",
              f"{r.status_code} {r.text[:120]}")

    print("\n2. El cliente hace su reserva pero NO usa la cámara")
    s = requests.Session()
    s.verify = False
    s.headers.update({"User-Agent": "tarraco-camara/1.0"})
    email = f"camara.{int(time.time())}@example.com"
    clave = "Clave12345"
    matricula = matricula_nueva()
    print(f"    cuenta {email} · matrícula {matricula}")

    registrar_cliente(s, base, email, clave)
    r = s.get(base + "/login.php", timeout=15)
    r = s.post(base + "/login.php",
               data={"email": email, "password": clave, "_csrf": csrf(r.text)},
               timeout=15, allow_redirects=False)
    check("login del cliente (303)", r.status_code == 303, f"rebut {r.status_code}")

    r = s.get(base + "/vehicles.php", timeout=15)
    r = s.post(base + "/vehicles.php",
               data={"accion": "crear", "matricula": matricula, "tipo_vehiculo": "COCHE",
                     "marca": "Camara", "modelo": "Prueba", "color": "Gris",
                     "_csrf": csrf(r.text)},
               timeout=20, allow_redirects=True)
    check("el vehículo se da de alta", matricula in r.text)

    r = s.get(base + "/reservation.php", timeout=15)
    token = csrf(r.text)
    m = re.search(r'name="id_vehiculo"[^>]*>.*?value="(\d+)"[^>]*>\s*' + re.escape(matricula),
                  r.text, re.S)
    id_vehiculo = m.group(1) if m else None
    check("el vehículo aparece en el formulario de reserva", id_vehiculo is not None)
    entrada = (datetime.now() + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M")
    salida = (datetime.now() + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
    r = s.post(base + "/reservation.php",
               data={"id_parking": 1, "id_vehiculo": id_vehiculo,
                     "entrada": entrada, "salida": salida,
                     "observaciones": "Reserva de la prueba de cámara",
                     "condiciones": "1", "_csrf": token},
               timeout=20)
    check("la reserva queda ACTIVA", "badge-ACTIVA" in r.text, r.text[:120])

    r = s.get(base + "/camara.php", timeout=15, allow_redirects=False)
    check("con sesión de cliente, /camara.php redirige al login de administración",
          r.status_code == 303 and "/admin/login.php" in r.headers.get("Location", ""),
          f"{r.status_code} {r.headers.get('Location')}")

    r = s.get(base + "/access-control.php", timeout=15)
    check("el Control de acceso del cliente ya no enlaza la cámara",
          r.status_code == 200 and "/camara.php" not in r.text)
    check("el Control de acceso del cliente sigue teniendo su formulario",
          'name="matricula"' in r.text and 'value="ENTRADA"' in r.text)
    token_cli = csrf(r.text)

    jpg = imagen_matricula(matricula)
    r = s.post(base + "/ocr.php", data={"_csrf": token_cli},
               files={"foto": ("captura.jpg", jpg, "image/jpeg")}, timeout=20)
    check("un cliente no puede llamar a /ocr.php (403 sin_permiso)",
          r.status_code == 403 and es_json(r) and r.json().get("motivo") == "sin_permiso",
          f"{r.status_code} {r.text[:120]}")
    r = s.post(base + "/api/acceso.php",
               data={"_csrf": token_cli, "id_parking": 1, "matricula": matricula, "movimiento": "ENTRADA"},
               timeout=20)
    check("un cliente no puede llamar a /api/acceso.php (403 sin_permiso)",
          r.status_code == 403 and es_json(r) and r.json().get("motivo") == "sin_permiso",
          f"{r.status_code} {r.text[:120]}")

    r = s.get(base + "/dashboard.php", timeout=15)
    check("el menú del cliente no enseña Cámara", 'href="/camara.php"' not in r.text)

    print("\n3. Administración: el auxiliar de Parc Central sí")
    aux = login_admin(base, "aux.parc@tarraco.local", "AuxParc1234")
    r = aux.get(base + "/camara.php", timeout=15)
    check("GET /camara.php da 200 con sesión de administración", r.status_code == 200,
          f"rebut {r.status_code}")
    check("la página trae el vídeo, la guía y el token CSRF",
          all(x in r.text for x in ('id="camara-video"', 'id="camara-guia"',
                                    'data-camara', 'data-csrf')))
    check("el formulario propone un parking y entrada/salida",
          'id="id_parking"' in r.text and 'value="ENTRADA"' in r.text and 'value="SALIDA"' in r.text)
    check("el auxiliar ve su parking y no los demás",
          "Parc Central" in r.text and "Port Esportiu" not in r.text, r.text[:120])
    check("la página carga camara.js",
          re.search(r'<script src="/js/camara\.js(\?v=\d+)?" defer></script>', r.text) is not None)
    pp = r.headers.get("Permissions-Policy", "")
    check("Permissions-Policy permite la cámara a la propia página",
          "camera=(self)" in pp, f"rebut {pp!r}")
    check("Content-Security-Policy sigue sin unsafe-inline en scripts",
          "script-src 'self'" in r.headers.get("Content-Security-Policy", ""),
          r.headers.get("Content-Security-Policy", ""))
    r = aux.get(base + "/js/camara.js", timeout=15)
    check("camara.js se sirve y llama a los dos endpoints",
          r.status_code == 200 and "/ocr.php" in r.text and "/api/acceso.php" in r.text)
    r = aux.get(base + "/access-control.php", timeout=15)
    check("el Control de acceso del administrador sí enlaza con la cámara",
          'href="/camara.php' in r.text)
    r = aux.get(base + "/admin/index.php", timeout=15)
    check("el menú de administración enseña Cámara", 'href="/camara.php"' in r.text)

    print("\n4. /ocr.php (lectura de la imagen) como administración")
    r = aux.get(base + "/camara.php", timeout=15)
    token = csrf(r.text)
    r = aux.get(base + "/ocr.php", timeout=15)
    check("GET /ocr.php da 405 JSON",
          r.status_code == 405 and r.json().get("ok") is False, f"{r.status_code}")

    r = aux.post(base + "/ocr.php", files={"foto": ("captura.jpg", jpg, "image/jpeg")}, timeout=30)
    check("POST /ocr.php sin CSRF da 403 JSON",
          r.status_code == 403 and r.json().get("motivo") == "csrf", f"{r.status_code} {r.text[:120]}")

    r = aux.post(base + "/ocr.php", data={"_csrf": token},
                 files={"foto": ("captura.jpg", b"esto no es una imagen", "image/jpeg")}, timeout=20)
    check("una imagen que no es imagen da 415 JSON",
          r.status_code == 415 and r.json().get("ok") is False, f"{r.status_code} {r.text[:120]}")

    r = aux.post(base + "/ocr.php", data={"_csrf": token},
                 files={"foto": ("vacia.jpg", b"", "image/jpeg")}, timeout=20)
    check("un fichero vacío no se acepta",
          r.status_code == 413 and r.json().get("ok") is False, f"{r.status_code} {r.text[:120]}")

    r = aux.post(base + "/ocr.php", data={"_csrf": token},
                 files={"foto": ("captura.jpg", jpg, "image/jpeg")}, timeout=30)
    datos = r.json() if es_json(r) else {}
    check("POST /ocr.php lee la matrícula de la imagen generada",
          r.status_code == 200 and datos.get("ok") is True and datos.get("matricula") == matricula,
          f"{r.status_code} {r.text[:200]}")

    print("\n5. /api/acceso.php (entrada, salida y aviso al servo)")
    r = aux.get(base + "/camara.php", timeout=15)
    token = csrf(r.text)

    r = aux.post(base + "/api/acceso.php",
                 data={"id_parking": 1, "matricula": matricula, "movimiento": "ENTRADA"},
                 timeout=20)
    check("POST /api/acceso.php sin CSRF da 403 JSON",
          r.status_code == 403 and r.json().get("motivo") == "csrf", f"{r.status_code} {r.text[:120]}")

    r = aux.post(base + "/api/acceso.php",
                 data={"_csrf": token, "id_parking": 1, "matricula": matricula, "movimiento": "ENTRADA"},
                 timeout=20)
    datos = r.json() if r.status_code == 200 else {}
    check("la entrada por la API se autoriza",
          datos.get("ok") is True and datos.get("movimiento") == "ENTRADA"
          and datos.get("reserva", {}).get("estado") == "EN_CURSO",
          f"{r.status_code} {r.text[:240]}")
    barrera_entrada = datos.get("barrera") or {}
    check("la entrada avisa al puente y la orden sale hacia la barrera",
          barrera_entrada.get("enviada") is True,
          f"{barrera_entrada}")

    r = aux.post(base + "/api/acceso.php",
                 data={"_csrf": token, "id_parking": 1, "matricula": matricula, "movimiento": "SALIDA"},
                 timeout=20)
    datos = r.json() if r.status_code == 200 else {}
    check("la salida por la API se registra",
          datos.get("ok") is True and datos.get("reserva", {}).get("estado") == "FINALIZADA",
          f"{r.status_code} {r.text[:240]}")
    barrera_salida = datos.get("barrera") or {}
    check("la salida también avisa al puente y la orden sale hacia la barrera",
          barrera_salida.get("enviada") is True, f"{barrera_salida}")

    r = aux.post(base + "/api/acceso.php",
                 data={"_csrf": token, "id_parking": 1, "matricula": "9999ZZZ", "movimiento": "ENTRADA"},
                 timeout=20)
    datos = r.json() if r.status_code == 200 else {}
    check("una matrícula desconocida se deniega por la API",
          datos.get("ok") is False and "no está registrada" in (datos.get("mensaje") or "").lower(),
          f"{r.status_code} {r.text[:240]}")
    check("una matrícula denegada no avisa a la barrera",
          not datos.get("barrera") or datos["barrera"].get("enviada") is not True,
          f"{datos.get('barrera')}")

    r = aux.post(base + "/api/acceso.php",
                 data={"_csrf": token, "id_parking": 1, "matricula": matricula, "movimiento": "SALIDA"},
                 timeout=20)
    # La reserva ya está FINALIZADA: la API responde ok=false con el motivo, no un error de servidor.
    check("una salida sin estancia en curso se deniega con mensaje",
          r.status_code == 200 and r.json().get("ok") is False,
          f"{r.status_code} {r.text[:200]}")

    r = aux.post(base + "/api/acceso.php",
                 data={"_csrf": token, "id_parking": 2, "matricula": matricula, "movimiento": "ENTRADA"},
                 timeout=20)
    check("el auxiliar no registra en un parking que no es el suyo (403)",
          r.status_code == 403 and es_json(r) and r.json().get("motivo") == "sin_permiso",
          f"{r.status_code} {r.text[:160]}")

    print("\n6. Operador (solo consulta) y otro administrador")
    ope = login_admin(base, "operador@tarraco.local", "Oper1234")
    r = ope.get(base + "/camara.php", timeout=15)
    check("el operador no ve la cámara (solo consulta)",
          "Solo consulta" in r.text and "camara-video" not in r.text)
    token_ope = csrf(r.text)
    r = ope.post(base + "/ocr.php", data={"_csrf": token_ope},
                 files={"foto": ("captura.jpg", jpg, "image/jpeg")}, timeout=20)
    check("el operador no puede usar /ocr.php (403)",
          r.status_code == 403 and r.json().get("motivo") == "sin_permiso",
          f"{r.status_code} {r.text[:120]}")

    port = login_admin(base, "admin.port@tarraco.local", "AdminPort1234")
    r = port.get(base + "/camara.php", timeout=15)
    check("el administrador de Port Esportiu ve solo su parking",
          r.status_code == 200 and "Port Esportiu" in r.text and "Parc Central" not in r.text,
          r.text[:120])

    print(f"\nRESULTADO: {OK}/{OK + FALLOS} comprobaciones correctas.")
    return 0 if FALLOS == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
