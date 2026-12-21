#!/usr/bin/env python3
"""Prueba de la barrera **como cliente**, no como administrador.

Hace exactamente lo que haría un alumno en la web, con su propia cuenta:

  1. Se registra y entra.
  2. Da de alta su vehículo.
  3. Hace una reserva para dentro de 10 minutos (4 horas de franja) y paga.
     El coche NO está dentro todavía: la reserva queda ACTIVA.
  4. Desde Control de acceso, teclea su matrícula y registra la entrada:
     la reserva pasa a EN_CURSO y se envía la orden de apertura.
  5. Registra la salida enseguida, antes de la hora prevista: queda
     FINALIZADA, sin exceso, y se envía otra orden de apertura.

Se ejecuta desde el portátil, contra el 9443. Imprime el estado de la reserva
en la base de datos para que no haya duda de en qué estado estaba. Con
`--comproba-barrera` exige además que la web confirme el aviso al puente.
"""
from __future__ import annotations

import argparse
import re
import string
import os
import sys
import time
from datetime import datetime, timedelta

ap = argparse.ArgumentParser(description="Prueba de la barrera como cliente.")
ap.add_argument("--minutos", type=int, default=10,
                help="minutos a partir de ahora en que empieza la reserva (por defecto 10)")
ap.add_argument("--espera", choices=("autoriza", "deniega"), default="autoriza",
                help="qué tiene que pasar al registrar la entrada")
ap.add_argument("--comproba-barrera", action="store_true",
                help="exige que la web confirme que el puente aceptó la orden")
args = ap.parse_args()

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Con la VM en modo puente la web está en https://<IP de la VM> (443).
# TARRACO_URL permite apuntar a otra URL sin tocar el guion.
BASE = os.environ.get("TARRACO_URL", "https://127.0.0.1:9443")
OK = 0
FALLOS = 0


def check(nombre: str, cond: bool, detalle: str = "") -> bool:
    global OK, FALLOS
    if cond:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FALLOS += 1
        print(f"  FALLO {nombre}" + (f" :: {detalle}" if detalle else ""))
    return cond


def csrf(html: str):
    m = re.search(r'name="_csrf" value="([^"]+)"', html)
    return m.group(1) if m else None


def alertas(html: str):
    out = []
    for cls, txt in re.findall(r'class="alert alert-(\w+)"[^>]*>\s*(.{0,400}?)</div>', html, re.S):
        out.append((cls, re.sub(r"<[^>]+>", " ", txt).strip()))
    return out


def matricula():
    """Cuatro cifras y tres letras, distinta en cada ejecución."""
    n = time.time_ns()
    letras = "BCDFGHJKLMNPRSTVWXYZ"
    return "%04d%s%s%s" % (
        n % 10000,
        letras[(n // 10) % len(letras)],
        letras[(n // 100) % len(letras)],
        letras[(n // 1000) % len(letras)],
    )


def dni_unico():
    """DNI con la letra de control correcta (User::letraDocumentoValida)."""
    n = time.time_ns() % 100000000
    return "%08d%s" % (n, "TRWAGMYFPDXBNJZSQVHLCKE"[n % 23])


mat = matricula()
email = f"cliente.{int(time.time())}@example.com"
clave = "Clave12345"

s = requests.Session()
s.verify = False
s.headers.update({"User-Agent": "tarraco-cliente/1.0"})

print(f"Cuenta: {email} · matrícula {mat} · contraseña {clave}\n")

# --- 1. registro -----------------------------------------------------------
print("1. Registro y sesión como cliente")
r = s.get(BASE + "/register.php", timeout=15)
r = s.post(BASE + "/register.php", data={
    "nombre": "Prueba", "apellidos": "Cliente",
    "email": email, "telefono": "600000000",
    "documento_ident": dni_unico(),
    "password": clave, "password2": clave,
    "_csrf": csrf(r.text),
}, timeout=20, allow_redirects=True)
check("el registro responde sin error visible", "error" not in r.text.lower() or "Entrar" in r.text)

r = s.get(BASE + "/login.php", timeout=15)
r = s.post(BASE + "/login.php",
           data={"email": email, "password": clave, "_csrf": csrf(r.text)},
           timeout=15, allow_redirects=False)
check("entra como cliente (303)", r.status_code == 303, f"rebut {r.status_code}")

r = s.get(BASE + "/dashboard.php", timeout=15)
es_cliente = "Hola," in r.text
check("el panel es el de cliente (no el de admin)", es_cliente,
      "no aparece 'Hola,' — puede que la cuenta no sea de cliente")

# --- 2. vehículo -----------------------------------------------------------
print("\n2. Alta del vehículo")
r = s.get(BASE + "/vehicles.php", timeout=15)
t = csrf(r.text)
r = s.post(BASE + "/vehicles.php", data={
    "accion": "crear", "matricula": mat, "tipo_vehiculo": "COCHE",
    "marca": "Seat", "modelo": "Ibiza", "color": "Rojo",
    "_csrf": t,
}, timeout=15, allow_redirects=True)
check("el vehículo queda dado de alta", mat in r.text, r.text[:120])

# --- 3. reserva ------------------------------------------------------------
print("\n3. Reserva para dentro de %d minutos" % args.minutos)
entrada = (datetime.now() + timedelta(minutes=args.minutos)).strftime("%Y-%m-%dT%H:%M")
salida = (datetime.now() + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")

r = s.get(BASE + "/reservation.php", timeout=15)
m = re.search(r'name="id_vehiculo"[^>]*>\s*<option value="(\d+)"', r.text)
if not m:
    m = re.search(r'<option value="(\d+)"[^>]*>[^<]*' + re.escape(mat), r.text)
id_vehiculo = m.group(1) if m else None
check("el vehículo aparece en el formulario de reserva", id_vehiculo is not None)

r = s.post(BASE + "/reservation.php", data={
    "id_parking": 1, "id_vehiculo": id_vehiculo,
    "entrada": entrada, "salida": salida,
    "observaciones": "Prueba como cliente",
    "condiciones": "1", "_csrf": csrf(r.text),
}, timeout=20)
codigo = None
m = re.search(r"(TR-\d{4}-[0-9A-F]{8})", r.text)
codigo = m.group(1) if m else None
check("la reserva se crea con código", codigo is not None, r.text[:200])
if codigo:
    print(f"        reserva {codigo}")
check("la reserva pagada deja el coche FUERA (ACTIVA, no EN_CURSO)",
      "badge-ACTIVA" in r.text and "badge-EN_CURSO" not in r.text
      and "todavía no consta dentro" in r.text.lower(),
      "el detalle no separa reserva pagada de vehículo dentro")
m = re.search(r"reservation\.php\?id=(\d+)", r.url or "")
if not m:
    m = re.search(r"reservation-pdf\.php\?id=(\d+)", r.text)
id_reserva = m.group(1) if m else None

# --- 4. entrada ------------------------------------------------------------
print("\n4. Entrada desde Control de acceso, como cliente")
r = s.get(BASE + "/access-control.php", timeout=15)
check("el cliente ve la página de control de acceso", r.status_code == 200)

r = s.post(BASE + "/access-control.php", data={
    "id_parking": 1, "matricula": mat, "movimiento": "ENTRADA",
    "_csrf": csrf(r.text),
}, timeout=20)
al = alertas(r.text)
autorizado = any(t == "success" and "autorizado" in x.lower() for t, x in al)
if args.espera == "autoriza":
    check("la entrada se autoriza como cliente", autorizado,
          f"alertas={[(t, x[:70]) for t, x in al]}")
    if args.comproba_barrera:
        check("la web confirma el aviso al puente de la barrera",
              any(t == "info" and "orden de apertura enviada" in x.lower() for t, x in al),
              f"alertas={[(t, x[:70]) for t, x in al]}")
    if id_reserva:
        det = s.get(f"{BASE}/reservation.php?id={id_reserva}", timeout=15)
        check("tras la entrada la reserva pasa a EN_CURSO (coche dentro)",
              "badge-EN_CURSO" in det.text and "está dentro del parking" in det.text.lower())
else:
    denegado = any(t == "danger" and "denegado" in x.lower() for t, x in al)
    check("la entrada se deniega, como se esperaba", denegado,
          f"alertas={[(t, x[:70]) for t, x in al]}")
    for t, x in al:
        if t == "danger":
            print("        motivo:", x[:120])

# --- 5. salida -------------------------------------------------------------
if args.espera != "autoriza":
    print(f"\nRESULTADO: {OK} correctas, {FALLOS} fallos")
    print(f"MATRICULA={mat}")
    sys.exit(0 if FALLOS == 0 else 1)

print("\n5. Salida, también como cliente")
r = s.get(BASE + "/access-control.php", timeout=15)
r = s.post(BASE + "/access-control.php", data={
    "id_parking": 1, "matricula": mat, "movimiento": "SALIDA",
    "_csrf": csrf(r.text),
}, timeout=20)
al = alertas(r.text)
salida_ok = any(t == "success" for t, x in al)
check("la salida se registra como cliente", salida_ok,
      f"alertas={[(t, x[:70]) for t, x in al]}")
check("salir antes de la hora prevista no cobra exceso",
      any(t == "success" and "dentro del tiempo previsto" in x.lower() for t, x in al),
      f"alertas={[(t, x[:70]) for t, x in al]}")
if args.comproba_barrera:
    check("la web confirma el segundo aviso al puente (salida)",
          any(t == "info" and "orden de apertura enviada" in x.lower() for t, x in al),
          f"alertas={[(t, x[:70]) for t, x in al]}")
if id_reserva:
    det = s.get(f"{BASE}/reservation.php?id={id_reserva}", timeout=15)
    check("tras la salida la reserva queda FINALIZADA (coche fuera)",
          "badge-FINALIZADA" in det.text, "el detalle no muestra FINALIZADA")

print(f"\nRESULTADO: {OK} correctas, {FALLOS} fallos")
print(f"MATRICULA={mat}")
sys.exit(0 if FALLOS == 0 else 1)
