#!/usr/bin/env python3
"""Respondedor mDNS para que la placa encuentre el broker por nombre.

PROBLEMA
La IP del portátil que hace de broker cambia con la red (`pedro`, `dlink`,
otra...) y la placa no puede llevar una IP fija en `config.py`. El nombre sí
es estable: el firmware pregunta por `tarraco-mqtt.local` por mDNS (UDP
224.0.0.251:5353, con el bit QU para que la respuesta sea unicast) y este
programa, que corre en el portátil, contesta con la IP de la interfaz que
tiene la ruta hacia la placa.

Por qué no basta avahi: en la red de clase el multicast del ESP32 llega al
portátil, pero avahi no contesta a estas consultas (se ha medido: la placa
se queda esperando y al final cae al DNS del router, que tarda 12 s o más).
Este respondedor escucha en el mismo grupo y contesta él mismo.

QUÉ NOMBRES CONTESTA
  - `tarraco-mqtt.local` (el nombre fijo del broker; va en el SAN del cert).
  - `<hostname>.local` del portátil (además del fijo, por comodidad).
Se puede añadir alguno más con `--nombres`.

USO
    python3 tools/descubre_broker.py                # en primer plano
    python3 tools/descubre_broker.py --probar       # una consulta de prueba
    python3 tools/descubre_broker.py --ip X.X.X.X   # forzar la IP de la respuesta

Se ejecuta en el PORTÁTIL (el host de la VM), no dentro de la VM: es el que
está en la misma red que la placa. `tools/consola_placa.py` lo arranca solo.

ASIX2 0379 · Sprint 3 (IOT) · Grupo 6
"""

from __future__ import annotations

import argparse
import socket
import struct
import subprocess
import sys
import threading
import time

GRUPO = "224.0.0.251"
PUERTO_MDNS = 5353
NOMBRE_BROKER = "tarraco-mqtt.local"


def _es_ipv4(texto: str) -> bool:
    partes = texto.split(".")
    if len(partes) != 4:
        return False
    try:
        return all(0 <= int(p) <= 255 for p in partes)
    except ValueError:
        return False


def ip_hacia(destino: str) -> str:
    """IP local de la interfaz por la que sale el tráfico hacia `destino`.

    `ip route get` dice la ruta exacta que usará el sistema para ese destino
    (y por tanto la interfaz que comparte subred con la placa). Si no está
    `ip`, se usa el truco de conectar un socket UDP al destino: connect() no
    manda nada y getsockname() da la IP local de la salida.
    """
    try:
        r = subprocess.run(
            ["ip", "-4", "route", "get", destino],
            capture_output=True, text=True, timeout=2,
        )
        if r.returncode == 0:
            palabras = r.stdout.split()
            for i, palabra in enumerate(palabras):
                if palabra == "src" and i + 1 < len(palabras) and _es_ipv4(palabras[i + 1]):
                    return palabras[i + 1]
    except Exception:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.2)
        s.connect((destino, 9))
        ip = s.getsockname()[0]
        s.close()
        if _es_ipv4(ip):
            return ip
    except Exception:
        pass
    return ""


def _nombre_a_bytes(nombre: str) -> bytes:
    salida = b""
    for parte in nombre.strip(".").split("."):
        datos = parte.encode("utf-8")
        salida += bytes((len(datos),)) + datos
    return salida + b"\x00"


def _lee_nombre(datos: bytes, pos: int):
    """Lee un nombre DNS (admite punteros de compresión). Devuelve (nombre, pos)."""
    etiquetas = []
    fin = None
    saltos = 0
    while True:
        if pos >= len(datos):
            return ".".join(etiquetas), len(datos)
        largo = datos[pos]
        if largo == 0:
            pos += 1
            break
        if (largo & 0xC0) == 0xC0:
            if fin is None:
                fin = pos + 2
            pos = ((largo & 0x3F) << 8) | datos[pos + 1]
            saltos += 1
            if saltos > 8:
                return ".".join(etiquetas), fin or pos
            continue
        pos += 1
        etiquetas.append(datos[pos:pos + largo].decode("utf-8", "replace"))
        pos += largo
    return ".".join(etiquetas), (fin if fin is not None else pos)


def nombres_preguntados(datos: bytes):
    """[(nombre, tipo)] de las preguntas de un paquete DNS, o [] si no es."""
    if len(datos) < 12:
        return []
    qd = (datos[4] << 8) | datos[5]
    pos = 12
    preguntas = []
    try:
        for _ in range(qd):
            nombre, pos = _lee_nombre(datos, pos)
            if pos + 4 > len(datos):
                break
            tipo, _clase = struct.unpack("!HH", datos[pos:pos + 4])
            pos += 4
            preguntas.append((nombre, tipo))
    except Exception:
        return []
    return preguntas


def respuesta_a(datos: bytes, nombres, ip: str):
    """Si la consulta pregunta por alguno de `nombres` (tipo A), la respuesta."""
    preguntas = nombres_preguntados(datos)
    if not preguntas:
        return None
    buscados = [n.lower() for n in nombres]
    elegidas = [(n, t) for (n, t) in preguntas if n.lower() in buscados and t in (1, 255)]
    if not elegidas:
        return None
    # Se contesta con una cabecera estándar: mismas preguntas y un registro A
    # por cada nombre pedido. El cliente mira la IP; el TTL es corto (5 s)
    # para que si la IP del portátil cambia, el siguiente arranque la vea.
    cabecera = struct.pack("!HHHHHH", 0, 0x8400, len(elegidas), len(elegidas), 0, 0)
    cuerpo = b""
    for nombre, tipo in elegidas:
        cuerpo += _nombre_a_bytes(nombre) + struct.pack("!HH", tipo, 1)
        # La respuesta usa el nombre en forma completa (sin punteros): más
        # bytes, pero se entiende igual y no depende de las posiciones.
    registros = b""
    for nombre, _tipo in elegidas:
        registros += (_nombre_a_bytes(nombre)
                      + struct.pack("!HHIH", 1, 1, 5, 4)
                      + socket.inet_aton(ip))
    return cabecera + cuerpo + registros


class Respondedor:
    """Hilo que escucha el grupo mDNS y contesta por los nombres del broker."""

    def __init__(self, nombres=None, ip_fijada=None, puerto=PUERTO_MDNS, verbose=False):
        self.nombres = list(nombres or [NOMBRE_BROKER, socket.gethostname() + ".local"])
        self.nombres = [n.lower() for n in self.nombres]
        self.ip_fijada = ip_fijada
        self.puerto = puerto
        self.verbose = verbose
        self.sock = None
        self.hilo = None
        self.parar = threading.Event()
        self.contador = 0

    def abre(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:  # SO_REUSEPORT en Linux: convive con avahi, que ya tiene el 5353
            s.setsockopt(socket.SOL_SOCKET, 15, 1)
        except OSError:
            pass
        s.bind(("", self.puerto))
        s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                     struct.pack("4s4s", socket.inet_aton(GRUPO), socket.inet_aton("0.0.0.0")))
        s.settimeout(0.5)
        self.sock = s

    def _atiende(self, datos: bytes, origen):
        ip = self.ip_fijada or ip_hacia(origen[0])
        if not ip:
            return None
        r = respuesta_a(datos, self.nombres, ip)
        if r:
            self.sock.sendto(r, origen)
            self.contador += 1
        if self.verbose:
            preguntas = nombres_preguntados(datos)
            print("%s consulta de %s %s -> %s" % (
                time.strftime("%H:%M:%S"), origen, preguntas,
                ("respuesta %s" % ip) if r else "no es para mi"), flush=True)
        return r

    def _bucle(self):
        while not self.parar.is_set():
            try:
                datos, origen = self.sock.recvfrom(1024)
            except socket.timeout:
                continue
            except OSError:
                if self.parar.is_set():
                    break
                time.sleep(0.2)
                continue
            try:
                self._atiende(datos, origen)
            except Exception:
                pass

    def arranca(self):
        if self.hilo is not None and self.hilo.is_alive():
            return
        self.abre()
        self.parar.clear()
        self.hilo = threading.Thread(target=self._bucle, name="mdns-broker", daemon=True)
        self.hilo.start()

    def para(self):
        self.parar.set()
        if self.hilo is not None:
            self.hilo.join(timeout=2)
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None


def consulta_de_prueba(nombre: str, espera: float = 2.0):
    """Manda una consulta mDNS como la de la placa y devuelve la IP o None."""
    pkt = (b"\x00\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00"
           + _nombre_a_bytes(nombre) + b"\x00\x01\x80\x01")
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(0.4)
    s.sendto(pkt, (GRUPO, PUERTO_MDNS))
    fin = time.time() + espera
    ip = None
    while time.time() < fin and not ip:
        try:
            datos, _origen = s.recvfrom(512)
        except socket.timeout:
            continue
        if len(datos) < 12:
            continue
        an = (datos[6] << 8) | datos[7]
        pos = 12
        qd = (datos[4] << 8) | datos[5]
        try:
            for _ in range(qd):
                _, pos = _lee_nombre(datos, pos)
                pos += 4
            for _ in range(an):
                _, pos = _lee_nombre(datos, pos)
                tipo = (datos[pos] << 8) | datos[pos + 1]
                largo = (datos[pos + 8] << 8) | datos[pos + 9]
                pos += 10
                if tipo == 1 and largo == 4:
                    ip = ".".join(str(b) for b in datos[pos:pos + 4])
                    break
                pos += largo
        except Exception:
            pass
    s.close()
    return ip


def main() -> int:
    ap = argparse.ArgumentParser(description="Respondedor mDNS del broker Tarraco.")
    ap.add_argument("--ip", help="IP fija para la respuesta (por defecto, la de la ruta)")
    ap.add_argument("--nombres", default=None,
                    help="lista separada por comas (por defecto: tarraco-mqtt.local y <hostname>.local)")
    ap.add_argument("--probar", action="store_true",
                    help="manda una consulta por tarraco-mqtt.local y dice qué IP vuelve")
    args = ap.parse_args()

    nombres = [NOMBRE_BROKER, socket.gethostname() + ".local"]
    if args.nombres:
        nombres = [n.strip().lower() for n in args.nombres.split(",") if n.strip()]

    if args.probar:
        ip = consulta_de_prueba(NOMBRE_BROKER)
        print("consulta a %s -> %s" % (NOMBRE_BROKER, ip or "sin respuesta"))
        return 0 if ip else 1

    resp = Respondedor(nombres=nombres, ip_fijada=args.ip, verbose=True)
    resp.arranca()
    print("respondedor mDNS escuchando en %s:%d" % (GRUPO, PUERTO_MDNS))
    print("nombres: %s" % ", ".join(nombres))
    print("Ctrl-C para parar")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        resp.para()
        print("\nparado (%d respuestas)" % resp.contador)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
