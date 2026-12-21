#!/usr/bin/env python3
"""Prueba de extremo a extremo del lado cliente contra el stack real.

Se ejecuta desde el anfitrión y habla con la VM por el puerto reenviado 8443.
El cliente es el portátil y el servidor es la máquina virtual: dos máquinas
distintas, que es lo que se quería demostrar.

Recorre el flujo completo de un cliente: registro, login, reserva con cálculo
de precio, resguardo PDF, consulta, entrada y salida por el control de acceso.
Después, el panel de administración.

Uso:
    PYTHONPATH=Maquinas/_pylib python3 tarraco-parkings/tests/e2e_client.py
    ... --host https://127.0.0.1:8443
"""
from __future__ import annotations

import argparse
import html
import re
from html.parser import HTMLParser
import string
import sys
import time
from datetime import datetime, timedelta

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

OK = 0
FALLOS = 0
letras_abc = string.ascii_lowercase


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


def alertas(html: str) -> list[tuple[str, str]]:
    """Devuelve [(tipo, texto)] de los bloques .alert de la página."""
    salida = []
    for cls, txt in re.findall(r'class="alert alert-(\w+)"[^>]*>\s*(.{0,400}?)</div>', html, re.S):
        salida.append((cls, re.sub(r"<[^>]+>", " ", txt)))
    return salida


def matricula_unica() -> str:
    """Matrícula distinta en cada ejecución (4 dígitos + 3 letras).

    Antes la prueba usaba 1234JKL, que ya viene dentro de un parking en los
    datos semilla: la segunda ejecución la encontraba EN_CURSO y la entrada se
    denegaba. Con una matrícula propia la prueba se puede repetir.
    """
    n = int(time.time()) % 10000
    letras = "".join(letras_abc[(n // (26 ** i)) % 26] for i in range(3))
    return f"{n:04d}{letras.upper()}"


def dni_unico() -> str:
    n = int(time.time()) % 100000000
    # Con la letra de control correcta: el alta la comprueba.
    return f"{n:08d}" + "TRWAGMYFPDXBNJZSQVHLCKE"[n % 23]


def proximo_dia(iso_dia: int, hora: str) -> str:
    """Fecha datetime-local del próximo día de la semana (1=lunes ... 7=domingo)."""
    hoy = datetime.now()
    delta = (iso_dia - hoy.isoweekday()) % 7
    if delta == 0:
        delta = 7
    return (hoy + timedelta(days=delta)).strftime("%Y-%m-%d") + "T" + hora


def registrar_cliente(s, base: str, email: str, clave: str) -> None:
    """Da de alta una cuenta nueva desde el formulario público."""
    r = s.get(base + "/register.php", timeout=15)
    token = csrf(r.text)
    r = s.post(base + "/register.php",
               data={"nombre": "Prueba", "apellidos": "Automática",
                     "email": email, "telefono": "600000000",
                     "documento_ident": dni_unico(),
                     "password": clave, "password2": clave,
                     "_csrf": token},
               timeout=20, allow_redirects=True)
    check("el registro crea la cuenta", "Cuenta creada" in r.text or "Entrar" in r.text)


class _Formulario(HTMLParser):
    """Valores de los formularios de una página, como los mandaría el navegador.

    `formularios` tiene una lista de pares (nombre, valor) por cada <form>
    que apunta a `accion`.
    """

    def __init__(self, accion: str):
        super().__init__()
        self.accion, self.dentro, self.datos = accion, False, []
        self.formularios = []
        self._select = None
        self._area = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.dentro = a.get("action", "").endswith(self.accion) and a.get("method", "").lower() == "post"
            self.datos = []
        if not self.dentro:
            return
        if tag == "input" and a.get("name"):
            tipo = a.get("type", "text")
            if tipo in ("checkbox", "radio") and "checked" not in a:
                return
            if tipo not in ("submit", "button"):
                self.datos.append((a["name"], a.get("value", "")))
        elif tag == "select":
            self._select = a.get("name")
        elif tag == "option" and self._select and "selected" in a:
            self.datos.append((self._select, a.get("value", "")))
        elif tag == "textarea":
            self._area = a.get("name")
            self.datos.append((self._area, ""))

    def handle_data(self, data):
        if self._area and self.datos and self.datos[-1][0] == self._area:
            self.datos[-1] = (self._area, self.datos[-1][1] + data)

    def handle_endtag(self, tag):
        if tag == "form":
            if self.dentro:
                self.formularios.append(self.datos)
            self.dentro = False
        elif tag == "select":
            self._select = None
        elif tag == "textarea":
            self._area = None


def desactiva_parkings_de_prueba(adm, base: str) -> int:
    """Deja inactivos los parkings que crea esta prueba.

    Antes se quedaban activos: tras unas cuantas pasadas había 17 «Parking
    E2E», «Parking Horario» y «Parking <b>XSS</b>» en los desplegables de
    reserva y de la cámara, y desde fuera parecía que el parking 1 se había
    llenado de parkings (issue #7).
    """
    r = adm.get(base + "/admin/parkings.php", timeout=15)
    ids = set()
    for fila in re.findall(r"<tr>.*?</tr>", r.text, re.S):
        nombre = html.unescape(re.sub(r"<[^>]+>", "", fila))
        m = re.search(r"/admin/parkings\.php\?edit=(\d+)", fila)
        if m and "Activo" in fila and re.search(r"Parking (E2E|Horario|<b>\"XSS\"</b>) \d+", nombre):
            ids.add(int(m.group(1)))
    hechos = 0
    for id_parking in sorted(ids):
        r = adm.get(f"{base}/admin/parkings.php?edit={id_parking}", timeout=15)
        f = _Formulario("/admin/parkings.php")
        f.feed(r.text)
        editar = [d for d in f.formularios if ("accion", "actualizar") in d]
        if not editar:
            continue
        datos = [(k, v) for k, v in editar[0] if k != "activo"]
        r = adm.post(base + "/admin/parkings.php", data=datos, timeout=20, allow_redirects=True)
        if "Parking actualizado" in r.text:
            hechos += 1
    return hechos


def login_admin(base: str, email: str, clave: str):
    """Devuelve (sesión, respuesta) tras entrar por el login de administración."""
    sesion = requests.Session()
    sesion.verify = False
    r = sesion.get(base + "/admin/login.php", timeout=15)
    r = sesion.post(base + "/admin/login.php",
                    data={"email": email, "password": clave, "_csrf": csrf(r.text)},
                    timeout=15, allow_redirects=False)
    return sesion, r


def alta_vehiculo(s, base: str, matricula: str) -> None:
    """Añade un vehículo a la cuenta recién creada."""
    r = s.get(base + "/vehicles.php", timeout=15)
    token = csrf(r.text)
    r = s.post(base + "/vehicles.php",
               data={"accion": "crear", "matricula": matricula,
                     "tipo_vehiculo": "COCHE", "marca": "Prueba",
                     "modelo": "E2E", "color": "Gris", "_csrf": token},
               timeout=20, allow_redirects=True)
    check("el vehículo de la prueba se da de alta",
          matricula in r.text, "la matrícula no aparece en el listado")


def total_de(html: str) -> str | None:
    """Importe del bloque .grand del resumen de precio."""
    m = re.search(r'class="grand">\s*<span>Total</span>\s*<span>([\d.,]+)\s*€</span>', html)
    return m.group(1) if m else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="https://127.0.0.1:8443")
    ap.add_argument("--cliente", default="pere.brau@example.com")
    ap.add_argument("--clave", default="Client1234")
    ap.add_argument("--admin", default="admin@tarraco.local")
    ap.add_argument("--clave-admin", default="Admin1234")
    args = ap.parse_args()

    base = args.host.rstrip("/")
    s = requests.Session()
    s.verify = False
    s.headers.update({"User-Agent": "tarraco-e2e/1.0"})
    print(f"Sobre {base}\n")

    # ---------------------------------------------------------------- 1. público
    print("1. Páginas públicas")
    for ruta in ("/", "/login.php", "/register.php", "/admin/login.php"):
        r = s.get(base + ruta, timeout=15, allow_redirects=False)
        check(f"GET {ruta} -> 200", r.status_code == 200, f"rebut {r.status_code}")

    r = s.get(base + "/", timeout=15)
    check("la portada lista los tres parkings",
          all(p in r.text for p in ("Parc Central", "Port Esportiu", "Estació de Trens")))
    check("la portada muestra plazas libres", bool(re.search(r"\d+ plazas libres", r.text)))

    # El test de certificado: el cliente verifica que el TLS responde.
    r = requests.get(base + "/", verify=False, timeout=15)
    check("TLS responde y sirve HTML", "text/html" in r.headers.get("Content-Type", ""))

    # --------------------------------------------------------------- 2. cuenta
    print("\n2. Cuenta nueva y sesión de cliente")

    # La cuenta y el vehículo son propios de esta ejecución: así la prueba no
    # depende de los datos semilla ni de lo que hayan dejado otras pasadas.
    email = f"e2e.{int(time.time())}@example.com"
    # 10 caracteres como mínimo: es la política de contraseñas del Sprint 3
    # (Security::validaContrasena). Con 9 el alta se rechaza y el login
    # posterior falla por «cuenta inexistente», que despista.
    clave = "Clave12345"
    matricula = matricula_unica()
    print(f"    cuenta {email} · matrícula {matricula}")

    registrar_cliente(s, base, email, clave)
    r = s.get(base + "/login.php", timeout=15)
    token = csrf(r.text)
    check("el formulario trae token CSRF", token is not None)

    r = s.post(base + "/login.php",
               data={"email": args.cliente, "password": "clave-incorrecta", "_csrf": token},
               timeout=15, allow_redirects=True)
    check("una contraseña incorrecta no abre sesión",
          "no son correctos" in r.text or "Entrar" in r.text)

    r = s.get(base + "/login.php", timeout=15)
    token = csrf(r.text)
    r = s.post(base + "/login.php",
               data={"email": email, "password": clave, "_csrf": token},
               timeout=15, allow_redirects=False)
    check("login correcto redirige (303)", r.status_code == 303, f"rebut {r.status_code}")

    r = s.get(base + "/dashboard.php", timeout=15)
    check("el panel del cliente carga", r.status_code == 200 and "Hola," in r.text)

    alta_vehiculo(s, base, matricula)

    # Control de acceso: exige sesión (redirige al login si no la hay).
    anon = requests.Session(); anon.verify = False
    r = anon.get(base + "/access-control.php", timeout=15, allow_redirects=False)
    check("el control de acceso exige sesión", r.status_code == 303, f"rebut {r.status_code}")

    # -------------------------------------------------------------- 3. reserva
    print("\n3. Reserva con cálculo de precio")
    r = s.get(base + "/reservation.php", timeout=15)
    token = csrf(r.text)
    check("el formulario de reserva carga", r.status_code == 200 and token is not None)

    # El identificador del vehículo sale del propio formulario.
    m = re.search(r'name="id_vehiculo"[^>]*>.*?value="(\d+)"[^>]*>\s*' + re.escape(matricula),
                  r.text, re.S)
    id_vehiculo = m.group(1) if m else None
    check("el vehículo nuevo aparece en el formulario de reserva", id_vehiculo is not None)

    r = s.post(base + "/reservation.php",
               data={"id_parking": 1, "id_vehiculo": id_vehiculo,
                     "entrada": "2020-01-01T10:00", "salida": "2020-01-01T12:00",
                     "_csrf": token},
               timeout=15)
    check("una franja pasada se rechaza",
          "ya ha empezado" in r.text or "no es válida" in r.text.lower())

    entrada = (datetime.now() + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M")
    salida = (datetime.now() + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")

    # Aceptar las condiciones es obligatorio. Sin la casilla no debe crearse nada.
    r = s.post(base + "/reservation.php",
               data={"id_parking": 1, "id_vehiculo": id_vehiculo,
                     "entrada": entrada, "salida": salida, "_csrf": token},
               timeout=20)
    check("la reserva se rechaza si no se aceptan las condiciones",
          "condiciones" in r.text.lower() and "TR-" not in r.text)

    r = s.post(base + "/reservation.php",
               data={"id_parking": 1, "id_vehiculo": id_vehiculo,
                     "entrada": entrada, "salida": salida,
                     "observaciones": "Reserva de la prueba e2e",
                     "condiciones": "1", "_csrf": token},
               timeout=20)
    check("la reserva se crea", r.status_code == 200, f"rebut {r.status_code}")
    check("la reserva pagada queda ACTIVA y el vehículo aún no consta dentro",
          "badge-ACTIVA" in r.text and "badge-EN_CURSO" not in r.text
          and "todavía no consta dentro" in r.text.lower(),
          "el detalle no distingue reserva pagada de vehículo dentro")

    m = re.search(r"(TR-\d{4}-[0-9A-F]{8})", r.text)
    codigo = m.group(1) if m else None
    check("la reserva tiene código", codigo is not None, r.text[:200])

    total = total_de(r.text)
    check("el detalle muestra el total", total is not None)

    if codigo and total:
        # 4 h * 1,80 = 7,20 base + 0,72 gestión = 7,92
        limpio = total.replace(".", "").replace(",", "")
        check("el precio cuadra con la tarifa (7,92 €)", limpio == "792", f"rebut {total}")

    r = s.get(base + "/my-reservations.php", timeout=15)
    check("la reserva aparece en el historial", codigo is not None and codigo in r.text)

    # Identificador interno para comprobar después el aislamiento entre clientes.
    m = re.search(r"/reservation\.php\?id=(\d+)", r.text)
    id_reserva = m.group(1) if m else None

    # El resguardo PDF es lo que se enseña en el acceso al parking.
    if id_reserva:
        r = s.get(base + f"/reservation-pdf.php?id={id_reserva}", timeout=20)
        check("el resguardo de la reserva se descarga en PDF",
              r.status_code == 200 and r.content[:5] == b"%PDF-",
              f"rebut {r.status_code}, {r.headers.get('Content-Type')}")
        check("el PDF lleva el código de reserva",
              codigo is not None and codigo.encode() in r.content)

    # ------------------------------------------------------- 4. acceso entrada
    print("\n4. Control de acceso (entrada y salida)")
    r = s.get(base + "/access-control.php", timeout=15)
    token = csrf(r.text)

    r = s.post(base + "/access-control.php",
               data={"id_parking": 1, "matricula": matricula, "movimiento": "ENTRADA",
                     "_csrf": token},
               timeout=15)
    al = alertas(r.text)
    check("la entrada se autoriza",
          any(t == "success" and "autorizado" in x.lower() for t, x in al),
          f"alertas={[(t, x.strip()[:60]) for t, x in al]}")

    r = s.get(base + "/dashboard.php", timeout=15)
    check("el panel refleja la reserva en curso", "EN_CURSO" in r.text or "en curso" in r.text)

    if id_reserva:
        r_det = s.get(f"{base}/reservation.php?id={id_reserva}", timeout=15)
        check("tras registrar la entrada la reserva pasa a EN_CURSO",
              "badge-EN_CURSO" in r_det.text
              and "está dentro del parking" in r_det.text.lower(),
              "el detalle no muestra el vehículo dentro")

    r = s.get(base + "/access-control.php", timeout=15)
    token = csrf(r.text)
    r = s.post(base + "/access-control.php",
               data={"id_parking": 1, "matricula": "9999ZZZ", "movimiento": "ENTRADA",
                     "_csrf": token},
               timeout=15)
    al = alertas(r.text)
    check("una matrícula desconocida se deniega",
          any(t == "danger" and "denegado" in x.lower() for t, x in al),
          f"alertas={[(t, x.strip()[:60]) for t, x in al]}")
    check("la denegación explica el motivo",
          any("no está registrada" in x.lower() for _, x in al))

    r = s.get(base + "/access-control.php", timeout=15)
    token = csrf(r.text)
    r = s.post(base + "/access-control.php",
               data={"id_parking": 1, "matricula": matricula, "movimiento": "SALIDA",
                     "_csrf": token},
               timeout=15)
    al = alertas(r.text)
    # El mensaje del modelo dice solo cómo ha ido la salida («Dentro del tiempo
    # previsto» o «Exceso de N h: importe»); el encabezado lo pone la vista.
    check("la salida se registra",
          any(t == "success" and ("dentro del tiempo" in x.lower() or "exceso" in x.lower())
              for t, x in al),
          f"alertas={[(t, x.strip()[:60]) for t, x in al]}")
    check("salir antes de la hora prevista no cobra exceso",
          any(t == "success" and "dentro del tiempo previsto" in x.lower() for t, x in al),
          f"alertas={[(t, x.strip()[:60]) for t, x in al]}")

    if id_reserva:
        r_det = s.get(f"{base}/reservation.php?id={id_reserva}", timeout=15)
        check("tras la salida la reserva queda FINALIZADA",
              "badge-FINALIZADA" in r_det.text,
              "el detalle no muestra la reserva finalizada")

    # -------------------------------------------------------- 5. otro cliente
    print("\n5. Aislamiento entre clientes")
    otro = requests.Session(); otro.verify = False
    r = otro.get(base + "/login.php", timeout=15)
    t2 = csrf(r.text)
    r = otro.post(base + "/login.php",
                  data={"email": "dhruva.mehta@example.com", "password": "Client1234", "_csrf": t2},
                  timeout=15, allow_redirects=False)
    check("un segundo cliente entra", r.status_code == 303)

    if codigo:
        r = otro.get(base + "/my-reservations.php", timeout=15)
        check("el segundo cliente no ve la reserva del primero",
              codigo not in r.text)

    if id_reserva:
        r = otro.get(f"{base}/reservation.php?id={id_reserva}", timeout=15)
        check("el segundo cliente no puede abrir el detalle de la reserva ajena",
              "No existe ninguna reserva tuya" in r.text)

    # ------------------------------------------------------- 6. administración
    print("\n6. Panel de administración")
    adm = requests.Session(); adm.verify = False
    r = adm.get(base + "/admin/login.php", timeout=15)
    t3 = csrf(r.text)
    r = adm.post(base + "/admin/login.php",
                 data={"email": args.admin, "password": args.clave_admin, "_csrf": t3},
                 timeout=15, allow_redirects=False)
    check("el administrador entra", r.status_code == 303, f"rebut {r.status_code}")

    r = adm.get(base + "/admin/index.php", timeout=15)
    check("el panel de administración carga", r.status_code == 200 and "Resumen general" in r.text)
    check("el panel muestra ingresos", "Ingresos" in r.text)

    r = adm.get(base + "/admin/reservations.php", timeout=15)
    check("el listado de reservas carga", r.status_code == 200)
    check("la reserva de la prueba aparece al administrador",
          codigo is not None and codigo in r.text)

    r = adm.get(base + "/admin/users.php", timeout=15)
    check("el listado de clientes carga", r.status_code == 200 and "Clientes" in r.text)

    # La traza de auditoría se escribe desde diez sitios y hasta el 23/10/2026
    # no había forma de leerla desde la aplicación.
    r = adm.get(base + "/admin/audit.php", timeout=15)
    check("la auditoría carga y muestra acciones",
          r.status_code == 200 and "Auditoría" in r.text and "<tr>" in r.text)

    # Un cliente no puede entrar al panel de administración.
    r = s.get(base + "/admin/index.php", timeout=15, allow_redirects=False)
    check("un cliente no accede al panel de administración", r.status_code == 303)

    # ------------------------------------------------------------ 7. métricas
    # ------------------------------------------- 7. alta de parking completo
    print("\n7. Alta de un parking desde el panel")
    # El 23/10/2026 un parking creado desde el panel nacía con capacidad pero
    # sin plazas ni tarifa: aparecía en el desplegable con «0 libres» y no se
    # podía reservar en él. Esta sección comprueba que el ciclo se cierra.
    nombre = "Parking E2E " + str(int(time.time()) % 100000)
    r = adm.get(base + "/admin/parkings.php", timeout=15)
    t4 = csrf(r.text)
    r = adm.post(base + "/admin/parkings.php",
                 data={"accion": "crear", "nombre": nombre,
                       "direccion": "Calle de la Prueba, 1", "ciudad": "Tarragona",
                       "capacidad_total": "3", "precio_hora": "2.25",
                       "horario": "24 h", "activo": "1", "_csrf": t4},
                 timeout=20, allow_redirects=True)
    check("el parking se crea", "Parking creado" in r.text, r.text[:200])

    # El alta tiene que quedar en la traza: es lo que hace útil la auditoría.
    r = adm.get(base + "/admin/audit.php?tabla=PARKING", timeout=15)
    check("el alta del parking queda auditada",
          r.status_code == 200 and "PARKING" in r.text and "CREAR" in r.text)

    # Debe salir en el desplegable del cliente con sus tres plazas libres.
    r = s.get(base + "/reservation.php", timeout=15)
    check("el parking nuevo aparece con sus plazas libres",
          f"{nombre} — 3 libres" in r.text,
          "no aparece o no cuenta las plazas")

    # Y el precio tiene que salir de la tarifa creada con el parking.
    m = re.search(r'name="id_parking"[^>]*>(.*?)</select>', r.text, re.S)
    id_nuevo = None
    if m:
        op = re.search(r'value="(\d+)"[^>]*>\s*' + re.escape(nombre), m.group(1), re.S)
        id_nuevo = op.group(1) if op else None
    check("el parking nuevo tiene identificador", id_nuevo is not None)

    if id_nuevo:
        entrada2 = (datetime.now() + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")
        salida2 = (datetime.now() + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
        r = s.get(f"{base}/quote.php?id_parking={id_nuevo}&id_vehiculo={id_vehiculo}"
                  f"&entrada={entrada2}&salida={salida2}", timeout=15)
        datos = r.json() if r.headers.get("Content-Type", "").startswith("application/json") else {}
        check("el parking nuevo cotiza con su tarifa",
              datos.get("ok") is True and datos.get("precio_hora", "").startswith("2,25"),
              str(datos)[:160])

    # ------------------------------------------ 7.b. horario semanal
    print("\n7.b. Horario semanal del parking")
    horario_nombre = "Parking Horario " + str(int(time.time()) % 100000)
    r = adm.get(base + "/admin/parkings.php", timeout=15)
    t6 = csrf(r.text)
    r = adm.post(base + "/admin/parkings.php",
                 data={"accion": "crear", "nombre": horario_nombre,
                       "direccion": "Calle del Horario, 1", "ciudad": "Tarragona",
                       "capacidad_total": "2", "precio_hora": "2.00",
                       "modo_horario": "semanal",
                       "dias_semana[]": ["1", "2", "3"],
                       "hora_apertura": "10:00", "hora_cierre": "16:00",
                       "activo": "1", "_csrf": t6},
                 timeout=20, allow_redirects=True)
    check("el parking con horario semanal se crea",
          "Parking creado" in r.text and horario_nombre in r.text, r.text[:180])
    m = re.search(re.escape(horario_nombre) + r".*?/admin/parkings\.php\?edit=(\d+)", r.text, re.S)
    id_horario = m.group(1) if m else None
    check("el parking con horario tiene identificador", id_horario is not None)

    if id_horario:
        r = adm.get(f"{base}/admin/parkings.php?edit={id_horario}", timeout=15)
        check("el formulario conserva el horario semanal (días y horas)",
              'value="semanal" selected' in r.text
              and len(re.findall(r'name="dias_semana\[\]" value="[123]"[^>]*checked', r.text)) == 3
              and 'value="10:00"' in r.text and 'value="16:00"' in r.text,
              "no se conservan días u horas al editar")

        r = s.get(base + "/reservation.php", timeout=15)
        check("el horario semanal se muestra al reservar",
              f"{horario_nombre} — 2 libres · Lunes a miércoles de 10:00 a 16:00" in r.text,
              "el desplegable no muestra el horario")

        cerrado = proximo_dia(4, "11:00")
        r = s.post(base + "/reservation.php",
                   data={"id_parking": id_horario, "id_vehiculo": id_vehiculo,
                         "entrada": cerrado, "salida": cerrado.replace("11:00", "12:00"),
                         "condiciones": "1", "_csrf": csrf(r.text)},
                   timeout=20)
        check("una reserva en día cerrado se rechaza",
              "cerrado ese día" in r.text.lower(), r.text[:160])

        fuera = proximo_dia(1, "17:00")
        r = s.post(base + "/reservation.php",
                   data={"id_parking": id_horario, "id_vehiculo": id_vehiculo,
                         "entrada": fuera, "salida": fuera.replace("17:00", "18:00"),
                         "condiciones": "1", "_csrf": csrf(r.text)},
                   timeout=20)
        check("una reserva fuera de la franja horaria se rechaza",
              "fuera del horario" in r.text.lower(), r.text[:160])

        valida = proximo_dia(2, "10:00")
        r = s.post(base + "/reservation.php",
                   data={"id_parking": id_horario, "id_vehiculo": id_vehiculo,
                         "entrada": valida, "salida": valida.replace("10:00", "12:00"),
                         "observaciones": "Prueba de horario",
                         "condiciones": "1", "_csrf": csrf(r.text)},
                   timeout=20)
        check("una reserva dentro del horario se acepta",
              "Reserva confirmada" in r.text and re.search(r"TR-\d{4}-[0-9A-F]{8}", r.text) is not None,
              r.text[:200])

    # ------------------------------------------------ 8. baja de una plaza
    print("\n8. Retirada de una plaza")
    if id_nuevo:
        r = adm.get(f"{base}/admin/parkings.php?edit={id_nuevo}", timeout=15)
        t5 = csrf(r.text)
        m = re.search(r'name="id_plaza" value="(\d+)"', r.text)
        id_plaza = m.group(1) if m else None
        check("la página del parking lista sus plazas", id_plaza is not None)

        if id_plaza:
            r = adm.post(base + "/admin/parkings.php",
                         data={"accion": "estado_plaza", "id_plaza": id_plaza,
                               "estado": "FUERA_SERVICIO", "volver": id_nuevo,
                               "_csrf": t5},
                         timeout=20, allow_redirects=True)
            check("la plaza queda fuera de servicio",
                  "fuera de servicio" in r.text.lower(), r.text[:160])

            r = s.get(base + "/reservation.php", timeout=15)
            check("la disponibilidad baja a dos plazas",
                  f"{nombre} — 2 libres" in r.text,
                  "la plaza retirada se sigue ofreciendo")

    print("\n9. Métricas")
    r = requests.get(base + "/metrics.php", verify=False, timeout=15)
    if r.status_code == 403:
        # Con la VM en modo puente la prueba se lanza desde la LAN, y las
        # métricas solo se sirven a loopback y a la red de Docker
        # (Metrics::origenPermitido): el 403 es lo correcto desde fuera.
        check("metrics.php está protegido desde fuera de la VM (403)", True)
        print("        (contenido de las métricas: ejecutar desde la propia VM)")
    else:
        check("metrics.php responde", r.status_code == 200)
        check("expone reservas activas", "tarraco_reservas_activas" in r.text)
        check("expone contadores HTTP", "tarraco_http_requests_total" in r.text)
        check("expone ingresos", "tarraco_ingresos_confirmados" in r.text)

    # ------------------------------------------------ 10. roles intermedios
    print("\n10. Roles intermedios")

    # ADMIN_PARKING: solo su parking, sin clientes globales ni cuentas admin.
    s_par, r = login_admin(base, "admin.parc@tarraco.local", "AdminParc1234")
    check("el administrador de Parc Central entra", r.status_code == 303,
          f"rebut {r.status_code}")
    r = s_par.get(base + "/admin/index.php", timeout=15)
    check("el panel del administrador de parking está limitado a su parking",
          "Parc Central" in r.text and "Port Esportiu" not in r.text)
    r = s_par.get(base + "/admin/parkings.php", timeout=15)
    check("el administrador de parking solo ve su parking",
          "Parc Central" in r.text and "Port Esportiu" not in r.text
          and "Nuevo parking" not in r.text)
    r = s_par.get(base + "/admin/users.php", timeout=15, allow_redirects=True)
    check("el administrador de parking no gestiona clientes globales",
          "no tiene acceso" in r.text)
    r = s_par.get(base + "/admin/admins.php", timeout=15, allow_redirects=True)
    check("el administrador de parking no gestiona cuentas de administración",
          "Solo un superadministrador" in r.text)

    r = s_par.get(base + "/admin/parkings.php", timeout=15)
    t_par = csrf(r.text)
    r = s_par.post(base + "/admin/parkings.php",
                   data={"accion": "crear", "nombre": "No permitido",
                         "direccion": "Calle de Prueba, 9", "ciudad": "Tarragona",
                         "capacidad_total": "2", "precio_hora": "1.50",
                         "modo_horario": "24h", "activo": "1", "_csrf": t_par},
                   timeout=15, allow_redirects=True)
    check("el administrador de parking no puede crear parkings",
          "Solo un administrador global" in r.text)

    r = s_par.get(base + "/admin/parkings.php", timeout=15)
    r = s_par.post(base + "/admin/parkings.php",
                   data={"accion": "actualizar", "id_parking": "2",
                         "nombre": "Port Esportiu HACK", "direccion": "Moll de Llevant, s/n",
                         "ciudad": "Tarragona", "capacidad_total": "12",
                         "modo_horario": "24h", "activo": "1", "_csrf": t_par},
                   timeout=15, allow_redirects=True)
    check("el administrador de parking no puede modificar otro parking",
          "no está asignado" in r.text and "Port Esportiu HACK" not in r.text)

    r = s_par.get(base + "/admin/audit.php", timeout=15)
    tb = re.search(r"<tbody>(.*?)</tbody>", r.text, re.S)
    tb = tb.group(1) if tb else ""
    check("la auditoría del administrador de parking solo muestra sus parkings",
          "RESERVA" in tb and "TARIFA" not in tb)

    # AUXILIAR_PARKING: consulta y registra accesos en su parking, no edita.
    s_aux, r = login_admin(base, "aux.parc@tarraco.local", "AuxParc1234")
    check("el auxiliar de Parc Central entra", r.status_code == 303,
          f"rebut {r.status_code}")
    r = s_aux.get(base + "/admin/parkings.php?edit=1", timeout=15)
    check("el auxiliar ve el parking en solo consulta",
          "solo consulta" in r.text.lower() and 'value="actualizar"' not in r.text)
    r = s_aux.get(base + "/admin/reservations.php", timeout=15)
    check("el auxiliar no ve botones de editar ni cancelar reservas",
          "Editar" not in r.text and 'data-confirm="¿Cancelar la reserva' not in r.text)
    r = s_aux.get(base + "/access-control.php?parking=1", timeout=15)
    check("el auxiliar tiene el formulario de acceso de su parking",
          'action="/access-control.php"' in r.text and "Port Esportiu" not in r.text)
    r = s_aux.get(base + "/access-control.php?parking=2", timeout=15)
    check("el auxiliar no ve otros parkings en control de acceso",
          "Port Esportiu" not in r.text)

    # OPERADOR: solo consulta, ni edita parkings ni registra accesos.
    s_ope, r = login_admin(base, "operador@tarraco.local", "Oper1234")
    check("el operador entra", r.status_code == 303, f"rebut {r.status_code}")
    r = s_ope.get(base + "/admin/parkings.php?edit=1", timeout=15)
    check("el operador no tiene formulario de edición de parkings",
          "solo consulta" in r.text.lower() and 'value="actualizar"' not in r.text)
    r = s_ope.get(base + "/access-control.php?parking=1", timeout=15)
    check("el operador ve el control de acceso sin formulario",
          'action="/access-control.php"' not in r.text and "Solo consulta" in r.text)
    r = s_ope.get(base + "/admin/users.php", timeout=15)
    check("el operador puede consultar clientes",
          r.status_code == 200 and "Clientes" in r.text)

    # ADMIN global: trabaja en todos los parkings, pero no gestiona cuentas.
    s_ges, r = login_admin(base, "gestor@tarraco.local", "Gestor1234")
    check("el administrador global entra", r.status_code == 303, f"rebut {r.status_code}")
    r = s_ges.get(base + "/admin/admins.php", timeout=15, allow_redirects=True)
    check("el administrador global no gestiona cuentas de administración",
          "Solo un superadministrador" in r.text)
    r = s_ges.get(base + "/admin/parkings.php?edit=1", timeout=15)
    check("el administrador global puede editar cualquier parking",
          'value="actualizar"' in r.text)

    # SUPERADMIN: gestiona las cuentas de administración.
    s_sup, r = login_admin(base, args.admin, args.clave_admin)
    r = s_sup.get(base + "/admin/admins.php", timeout=15)
    check("el superadministrador ve las cuentas de administración",
          r.status_code == 200 and "admin.parc@tarraco.local" in r.text
          and "aux.parc@tarraco.local" in r.text)
    t_sup = csrf(r.text)
    r = s_sup.post(base + "/admin/admins.php",
                   data={"accion": "crear", "nombre": "Sin Parking",
                         "email": f"e2e.sinpark.{int(time.time())}@tarraco.local",
                         "rol": "ADMIN_PARKING", "password": "PruebaRol1234",
                         "activo": "1", "_csrf": t_sup},
                   timeout=15, allow_redirects=True)
    check("no se crea un administrador de parking sin parking asignado",
          "al menos un parking" in r.text.lower())

    rol_email = f"e2e.aux.{int(time.time())}@tarraco.local"
    r = s_sup.get(base + "/admin/admins.php", timeout=15)
    t_sup = csrf(r.text)
    r = s_sup.post(base + "/admin/admins.php",
                   data={"accion": "crear", "nombre": "Auxiliar E2E",
                         "email": rol_email, "rol": "AUXILIAR_PARKING",
                         "password": "PruebaRol1234", "parkings[]": ["2"],
                         "activo": "1", "_csrf": t_sup},
                   timeout=15, allow_redirects=True)
    check("el superadministrador crea un auxiliar de un parking",
          "Cuenta de administración creada" in r.text)
    m = re.search(r"/admin/admins\.php\?edit=(\d+)", r.url or "")
    id_admin_nuevo = m.group(1) if m else None
    check("la cuenta nueva tiene identificador", id_admin_nuevo is not None)

    if id_admin_nuevo:
        r = s_sup.get(f"{base}/admin/admins.php?edit={id_admin_nuevo}", timeout=15)
        check("el formulario guarda el rol y el parking asignado",
              'value="AUXILIAR_PARKING" selected' in r.text
              and bool(re.search(r'name="parkings\[\]" value="2"\s+checked', r.text))
              and not bool(re.search(r'name="parkings\[\]" value="1"\s+checked', r.text)))

        s_new, r = login_admin(base, rol_email, "PruebaRol1234")
        check("el auxiliar nuevo puede entrar", r.status_code == 303, f"rebut {r.status_code}")
        r = s_new.get(base + "/admin/parkings.php", timeout=15)
        check("el auxiliar nuevo solo ve el parking asignado",
              "Port Esportiu" in r.text and "Parc Central" not in r.text)

        # El cambio de rol se nota en la sesión ya abierta: checkAdmin() lo
        # refresca en cada petición. Se pasa a OPERADOR (consulta global).
        r = s_sup.get(base + "/admin/admins.php", timeout=15)
        t_sup = csrf(r.text)
        r = s_sup.post(base + "/admin/admins.php",
                       data={"accion": "actualizar", "id_admin": id_admin_nuevo,
                             "nombre": "Auxiliar E2E", "email": rol_email,
                             "rol": "OPERADOR", "activo": "1", "_csrf": t_sup},
                       timeout=15, allow_redirects=True)
        check("el superadministrador cambia el rol de la cuenta",
              "actualizada" in r.text, r.text[:120])
        r = s_new.get(base + "/admin/parkings.php", timeout=15)
        check("el cambio de rol se aplica en la sesión ya abierta",
              "Parc Central" in r.text and "Port Esportiu" in r.text
              and "solo consulta" in r.text.lower()
              and 'value="actualizar"' not in r.text,
              "la sesión sigue con el rol anterior")

        r = s_sup.get(base + "/admin/admins.php", timeout=15)
        t_sup = csrf(r.text)
        r = s_sup.post(base + "/admin/admins.php",
                       data={"accion": "actualizar", "id_admin": id_admin_nuevo,
                             "nombre": "Auxiliar E2E", "email": rol_email,
                             "rol": "OPERADOR", "_csrf": t_sup},
                       timeout=15, allow_redirects=True)
        check("el superadministrador desactiva la cuenta",
              "actualizada" in r.text)
        s_off, r = login_admin(base, rol_email, "PruebaRol1234")
        check("una cuenta de administración desactivada no entra",
              r.status_code != 303, f"rebut {r.status_code}")
        r = s_new.get(base + "/admin/index.php", timeout=15, allow_redirects=False)
        check("desactivar la cuenta corta también la sesión abierta",
              r.status_code == 303 and r.headers.get("Location") == "/admin/login.php",
              f"rebut {r.status_code} {r.headers.get('Location')}")

    # ------------------------------------------ 10.b. intentos de saltarse el ámbito
    print("\n10.b. Seguridad: intentos de saltarse el ámbito")

    # Un POST de administración sin token CSRF tiene que ser 403, no un 500.
    r = s_sup.post(base + "/admin/admins.php",
                   data={"accion": "crear", "nombre": "Sin CSRF",
                         "email": "sin.csrf@tarraco.local", "rol": "OPERADOR",
                         "password": "PruebaRol1234", "activo": "1"},
                   timeout=15, allow_redirects=False)
    check("un POST de administración sin CSRF se rechaza con 403",
          r.status_code == 403, f"rebut {r.status_code}")

    r = s_par.get(base + "/admin/parkings.php?edit=2", timeout=15, allow_redirects=True)
    check("un administrador de parking no puede abrir otro parking ni por URL",
          "no está asignado" in r.text, r.text[:160])

    r = s_par.get(base + "/admin/reservations.php", timeout=15)
    check("el listado de reservas del administrador de parking no mezcla parkings",
          "Port Esportiu" not in r.text)

    r = adm.get(base + "/admin/parkings.php?edit=2", timeout=15)
    m = re.search(r'name="id_plaza" value="(\d+)"', r.text)
    id_plaza_p2 = m.group(1) if m else None
    if id_plaza_p2:
        r = s_par.get(base + "/admin/parkings.php", timeout=15)
        t_par2 = csrf(r.text)
        r = s_par.post(base + "/admin/parkings.php",
                       data={"accion": "estado_plaza", "id_plaza": id_plaza_p2,
                             "estado": "FUERA_SERVICIO", "volver": "2",
                             "_csrf": t_par2},
                       timeout=15, allow_redirects=True)
        check("un administrador de parking no puede retirar una plaza ajena",
              "no está asignado" in r.text)

    r = s_par.get(base + "/admin/reservations.php", timeout=15)
    m = re.search(r"/admin/reservations\.php\?edit=(\d+)", r.text)
    id_res_p1 = m.group(1) if m else None
    if id_res_p1:
        r = s_aux.get(base + "/admin/reservations.php", timeout=15)
        t_aux = csrf(r.text)
        r = s_aux.post(base + "/admin/reservations.php",
                       data={"accion": "cancelar", "id_reserva": id_res_p1,
                             "_csrf": t_aux},
                       timeout=15, allow_redirects=True)
        check("un auxiliar no puede cancelar reservas aunque fabrique el POST",
              "solo consulta" in r.text.lower())

    r = s_ope.get(base + "/admin/index.php", timeout=15)
    t_ope = csrf(r.text)
    r = s_ope.post(base + "/access-control.php",
                   data={"id_parking": "1", "matricula": "1234JKL",
                         "movimiento": "ENTRADA", "_csrf": t_ope},
                   timeout=15)
    check("un operador no puede registrar accesos aunque fabrique el POST",
          "no puede registrar movimientos" in r.text)

    r = s_ope.get(base + "/admin/parkings.php?edit=1", timeout=15)
    t_ope = csrf(r.text)
    r = s_ope.post(base + "/admin/parkings.php",
                   data={"accion": "tarifa", "id_parking": "1",
                         "tipo_plaza": "ESTANDAR", "precio_hora": "0.01",
                         "fecha_inicio_vigencia": "2026-12-14", "_csrf": t_ope},
                   timeout=15, allow_redirects=True)
    check("un operador no puede añadir tarifas aunque fabrique el POST",
          "no modificarlo" in r.text)

    # ------------------------------------ 11. Defensas anti inyección de código
    print("\n11. Defensas anti inyección de código")

    # 11.1 Inyección SQL en el login: una comilla no cambia la consulta.
    inj = requests.Session(); inj.verify = False
    r = inj.get(base + "/login.php", timeout=15)
    t_inj = csrf(r.text)
    sqli_email = "admin@tarraco.local' OR '1'='1' -- " + str(int(time.time()))
    r = inj.post(base + "/login.php",
                 data={"email": sqli_email, "password": "x", "_csrf": t_inj},
                 timeout=15, allow_redirects=False)
    check("SQLi en el login de cliente no abre sesión",
          r.status_code == 200 and r.headers.get("Location") is None,
          f"rebut {r.status_code} {r.headers.get('Location')}")

    r = inj.get(base + "/admin/login.php", timeout=15)
    t_inj = csrf(r.text)
    r = inj.post(base + "/admin/login.php",
                 data={"email": "' OR '1'='1' -- " + str(int(time.time())),
                       "password": "x", "_csrf": t_inj},
                 timeout=15, allow_redirects=False)
    check("SQLi en el login de administración no abre sesión",
          r.status_code == 200 and r.headers.get("Location") is None,
          f"rebut {r.status_code} {r.headers.get('Location')}")

    # 11.2 Inyección SQL en filtros de búsqueda: se buscan los textos y no hay
    # error de base de datos ni se sale de la página.
    sql_err = ("SQLSTATE", "Fatal error", "You have an error in your SQL",
               "Warning: mysqli", "mysqli_sql_exception")
    for ruta in ("/admin/reservations.php?q=" + "%27%20OR%201%3D1%20--%20",
                 "/admin/users.php?q=" + "%27%20UNION%20SELECT%201%2C2%2C3%20--%20",
                 "/admin/audit.php?tabla=" + "%27%20OR%201%3D1%20--%20"):
        r = adm.get(base + ruta, timeout=15)
        check(f"el filtro {ruta.split('?')[0].split('/')[-1]} resiste SQLi",
              r.status_code == 200 and not any(x in r.text for x in sql_err),
              f"rebut {r.status_code}")

    # 11.3 SQLi en la matrícula del control de acceso: se normaliza a letras y
    # números, así que la comilla ni siquiera llega a la consulta.
    r = s.get(base + "/access-control.php?parking=1", timeout=15)
    t_inj = csrf(r.text)
    r = s.post(base + "/access-control.php",
               data={"id_parking": "1", "matricula": "1234' OR '1'='1",
                     "movimiento": "ENTRADA", "_csrf": t_inj},
               timeout=15)
    check("SQLi en la matrícula se normaliza y no autoriza",
          r.status_code == 200 and not any(x in r.text for x in sql_err)
          and "Acceso denegado" in r.text)

    # 11.4 XSS almacenado: un nombre con etiquetas se guarda, pero se sirve
    # escapado en todas las pantallas.
    r = s.get(base + "/profile.php", timeout=15)
    t_inj = csrf(r.text)
    xss_name = "<script>alert('xss')</script>"
    r = s.post(base + "/profile.php",
               data={"accion": "perfil", "nombre": xss_name,
                     "apellidos": "Automática", "email": email,
                     "telefono": "600000000", "_csrf": t_inj},
               timeout=15, allow_redirects=True)
    check("un nombre con <script> se guarda sin romper el perfil",
          "Perfil actualizado" in r.text and xss_name not in r.text,
          "el perfil devuelve el nombre sin escapar")
    check("el nombre con <script> se sirve escapado en el perfil",
          "&lt;script&gt;alert(&#039;xss&#039;)&lt;/script&gt;" in r.text)
    r = s.get(base + "/dashboard.php", timeout=15)
    check("el nombre con <script> se sirve escapado en el panel",
          "&lt;script&gt;" in r.text and xss_name not in r.text)

    # Se deja el nombre como estaba para no ensuciar los datos.
    r = s.get(base + "/profile.php", timeout=15)
    t_inj = csrf(r.text)
    s.post(base + "/profile.php",
           data={"accion": "perfil", "nombre": "Prueba", "apellidos": "Automática",
                 "email": email, "telefono": "600000000", "_csrf": t_inj},
           timeout=15, allow_redirects=True)

    # 11.5 XSS almacenado en un parking desde el panel: la portada y las
    # métricas lo escapan (en métricas, además, comilla y barra invertida).
    xss_parking = 'Parking <b>"XSS"</b> ' + str(int(time.time()) % 100000)
    r = adm.get(base + "/admin/parkings.php", timeout=15)
    t_inj = csrf(r.text)
    r = adm.post(base + "/admin/parkings.php",
                 data={"accion": "crear", "nombre": xss_parking,
                       "direccion": "Calle Inyección, 1", "ciudad": "Tarragona",
                       "capacidad_total": "2", "precio_hora": "2.00",
                       "modo_horario": "24h", "activo": "1", "_csrf": t_inj},
                 timeout=15, allow_redirects=True)
    check("el parking con etiquetas en el nombre se crea",
          "Parking creado" in r.text)
    r = inj.get(base + "/", timeout=15)
    check("la portada sirve el nombre del parking escapado",
          "&lt;b&gt;&quot;XSS&quot;&lt;/b&gt;" in r.text and "<b>\"XSS\"</b>" not in r.text)
    m = re.search(r"Parking &lt;b&gt;&quot;XSS&quot;&lt;/b&gt;.*?/admin/parkings\.php\?edit=(\d+)",
                  adm.get(base + "/admin/parkings.php", timeout=15).text, re.S)
    id_xss = m.group(1) if m else None
    check("el parking de prueba aparece en el panel", id_xss is not None)

    r = inj.get(base + "/metrics.php", timeout=15)
    if r.status_code == 403:
        check("las métricas no se sirven desde fuera de la VM (403), ni con un nombre con comillas", True)
    else:
        check("las métricas escapan la comilla del nombre del parking",
              r.status_code == 200 and 'parking="Parking <b>\\"XSS\\"</b> ' in r.text,
              r.text[:300])

    if id_xss:
        r = adm.get(base + "/admin/parkings.php?edit=" + id_xss, timeout=15)
        t_inj = csrf(r.text)
        adm.post(base + "/admin/parkings.php",
                 data={"accion": "actualizar", "id_parking": id_xss,
                       "nombre": xss_parking, "direccion": "Calle Inyección, 1",
                       "ciudad": "Tarragona", "capacidad_total": "2",
                       "modo_horario": "24h", "_csrf": t_inj},
                 timeout=15, allow_redirects=True)

    # 11.6 Caracteres de control: un salto de línea en el nombre del parking
    # serviría para inyectar una línea falsa en las métricas. Se rechaza.
    r = adm.get(base + "/admin/parkings.php", timeout=15)
    t_inj = csrf(r.text)
    r = adm.post(base + "/admin/parkings.php",
                 data={"accion": "crear", "nombre": "Parking\nmalo",
                       "direccion": "Calle Control, 1", "ciudad": "Tarragona",
                       "capacidad_total": "2", "precio_hora": "2.00",
                       "modo_horario": "24h", "activo": "1", "_csrf": t_inj},
                 timeout=15, allow_redirects=True)
    check("un nombre de parking con salto de línea se rechaza",
          "caracteres de control" in r.text.lower(), r.text[:160])

    # 11.7 XSS reflejado en campos de búsqueda y de login.
    r = adm.get(base + "/admin/reservations.php?q=%3Cscript%3Ealert(1)%3C%2Fscript%3E",
                timeout=15)
    check("la búsqueda de reservas sirve el texto escapado",
          "&lt;script&gt;alert(1)&lt;/script&gt;" in r.text
          and "<script>alert(1)</script>" not in r.text)

    r = inj.get(base + "/login.php", timeout=15)
    t_inj = csrf(r.text)
    r = inj.post(base + "/login.php",
                 data={"email": '"><script>alert(1)</script>',
                       "password": "x", "_csrf": t_inj},
                 timeout=15)
    check("el correo del login se sirve escapado tras un intento fallido",
          "&lt;script&gt;alert(1)&lt;/script&gt;" in r.text
          and "<script>alert(1)</script>" not in r.text)

    # 11.8 Traversal de rutas: los identificadores se convierten a entero y
    # config/, src/ y templates/ no están bajo el DocumentRoot. Las páginas de
    # cliente exigen sesión, así que se prueban con la sesión del cliente.
    for ruta, esperado in (
        ("/reservation.php?id=../../config/config.php", 404),
        ("/reservation-pdf.php?id=../../../etc/passwd", 400),
    ):
        r = s.get(base + ruta, timeout=15, allow_redirects=False)
        check(f"traversal bloqueado en {ruta}",
              r.status_code == esperado,
              f"rebut {r.status_code}")
    for ruta, esperado in (
        ("/config/config.php", 404),
        ("/src/Database.php", 404),
        ("/templates/header.php", 404),
        ("/%2e%2e%2fconfig%2fconfig.php", 404),
    ):
        r = inj.get(base + ruta, timeout=15, allow_redirects=False)
        check(f"traversal bloqueado en {ruta}",
              r.status_code == esperado,
              f"rebut {r.status_code}")
    r = inj.get(base + "/uploads/", timeout=15)
    check("el listado de uploads no está permitido",
          r.status_code in (403, 404), f"rebut {r.status_code}")

    # ------------------------------------------- limpieza
    print("\nLimpieza: parkings de prueba")
    desactivados = desactiva_parkings_de_prueba(adm, base)
    r = adm.get(base + "/admin/parkings.php", timeout=15)
    quedan = [f for f in re.findall(r"<tr>.*?</tr>", r.text, re.S)
              if "Activo" in f and re.search(r"Parking (E2E|Horario|&lt;b&gt;)", f)]
    check(f"los parkings de prueba quedan inactivos ({desactivados} desactivados)", quedan == [],
          f"siguen activos {len(quedan)}")

    print(f"\nRESULTADO: {OK}/{OK + FALLOS} comprobaciones correctas.")
    return 0 if FALLOS == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
