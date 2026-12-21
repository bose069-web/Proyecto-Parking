#!/usr/bin/env python3
"""Servidor NTP mínimo para dar la hora a la placa sin Internet.

Por qué: con TLS, la placa tiene que saber la fecha para aceptar el
certificado del broker (emitido en 2026). Arranca en el año 2000 y la pone en
hora con NTP. En la red `dlink` no llega ni `192.168.128.90` (es de otra red)
ni `pool.ntp.org` (sin DNS o sin Internet), así que el reloj se queda en 2000
y el handshake TLS no termina.

La solución es que el portátil del broker, que ya tiene la hora bien, la sirva
él mismo. El firmware pregunta primero a la IP del broker (cliente_barrera.py,
sincroniza_reloj), así que basta con tener esto corriendo en el portátil.

Uso (el puerto 123 necesita root):
    sudo python3 tools/servidor_ntp.py            # escucha en 0.0.0.0:123
    sudo python3 tools/servidor_ntp.py --verboso  # una línea por petición

Prueba desde otro equipo:  ntpdate -q <ip-del-portatil>
Solo usa la biblioteca estándar.
"""
import argparse
import socket
import struct
import sys
import time

# Segundos entre 1900-01-01 (época NTP) y 1970-01-01 (época Unix).
DESFASE_NTP = 2208988800


def marca_ntp(t: float) -> bytes:
    """Marca de tiempo NTP de 64 bits: segundos y fracción."""
    segundos = int(t) + DESFASE_NTP
    fraccion = int((t - int(t)) * (1 << 32)) & 0xFFFFFFFF
    return struct.pack("!II", segundos & 0xFFFFFFFF, fraccion)


def respuesta(peticion: bytes, recibida: float) -> bytes | None:
    """Arma la respuesta de servidor (modo 4) a una petición de cliente."""
    if len(peticion) < 48:
        return None
    version = (peticion[0] >> 3) & 0x07 or 4
    modo = peticion[0] & 0x07
    if modo != 3:                      # solo se contesta a clientes
        return None
    cabecera = struct.pack(
        "!BBbbII4s",
        (0 << 6) | (version << 3) | 4,  # LI=0, versión del cliente, modo servidor
        2,                              # estrato 2: reloj sincronizado del sistema
        peticion[2],                    # intervalo de sondeo: el del cliente
        -20,                            # precisión ~1 µs
        0,                              # retardo raíz
        0,                              # dispersión raíz
        b"LOCL",                        # referencia: reloj local
    )
    ahora = time.time()
    return (
        cabecera
        + marca_ntp(ahora)              # referencia
        + peticion[40:48]               # originate = transmit del cliente
        + marca_ntp(recibida)           # receive
        + marca_ntp(time.time())        # transmit (lo único que lee ntptime)
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--puerto", type=int, default=123)
    ap.add_argument("--verboso", action="store_true")
    args = ap.parse_args(argv)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((args.host, args.puerto))
    except PermissionError:
        print(f"ERROR: el puerto {args.puerto} necesita root. Lánzalo con sudo.", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"ERROR: no se puede escuchar en {args.host}:{args.puerto}: {exc}", file=sys.stderr)
        print("¿Hay otro servidor NTP (chrony, ntpd) ocupando el puerto?", file=sys.stderr)
        return 2

    print(f"Servidor NTP en {args.host}:{args.puerto} (hora local: {time.strftime('%Y-%m-%d %H:%M:%S')})",
          flush=True)
    try:
        while True:
            datos, origen = sock.recvfrom(512)
            recibida = time.time()
            salida = respuesta(datos, recibida)
            if salida is None:
                continue
            sock.sendto(salida, origen)
            if args.verboso:
                print(f"{time.strftime('%H:%M:%S')} hora enviada a {origen[0]}", flush=True)
    except KeyboardInterrupt:
        return 0
    finally:
        sock.close()


if __name__ == "__main__":
    raise SystemExit(main())
