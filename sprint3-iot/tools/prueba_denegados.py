#!/usr/bin/env python3
"""Prueba de los dos casos denegados contra la web real.

Entra como administrador y registra dos accesos que NO deben abrir la barrera:
  - una matrícula registrada pero sin reserva activa
  - una matrícula que no existe en la base de datos

Lo que se comprueba después es en el broker: ningún mensaje en
`tarraco/barrera/1/obre`.
"""
import os
import re
import sys

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Con la VM en modo puente la web está en https://<IP de la VM> (443).
BASE = os.environ.get("TARRACO_URL", "https://127.0.0.1:9443")
s = requests.Session()
s.verify = False


def csrf(html: str) -> str:
    m = re.search(r'name="_csrf" value="([^"]+)"', html)
    if not m:
        raise SystemExit("sin token CSRF")
    return m.group(1)


r = s.get(BASE + "/admin/login.php", timeout=15)
r = s.post(
    BASE + "/admin/login.php",
    data={"email": "admin@tarraco.local", "password": "Admin1234", "_csrf": csrf(r.text)},
    timeout=15,
    allow_redirects=True,
)
print("login admin:", r.status_code, "Hola" in r.text or "admin" in r.url)

r = s.get(BASE + "/access-control.php", timeout=15)
token = csrf(r.text)
print("token del formulario:", token[:12])

for matricula in ("7621DHL", "0000ZZZ"):
    r = s.post(
        BASE + "/access-control.php",
        data={
            "id_parking": "1",
            "matricula": matricula,
            "movimiento": "ENTRADA",
            "_csrf": token,
        },
        timeout=15,
    )
    autorizado = "Acceso autorizado" in r.text
    denegado = "Acceso denegado" in r.text
    print(f"  {matricula}: autorizado={autorizado} denegado={denegado}")
    # El token se renueva en cada respuesta con formulario.
    m = re.search(r'name="_csrf" value="([^"]+)"', r.text)
    if m:
        token = m.group(1)

sys.exit(0)
