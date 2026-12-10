#!/usr/bin/env python3
"""
Broker MQTT 3.1.1 mínimo para probar el Sprint 3 sin Docker y sin red.

QUÉ ES Y QUÉ NO ES
Este fichero NO sustituye a Mosquitto. Es un broker de laboratorio, escrito
solo con la biblioteca estándar, para poder demostrar en este PC el contrato
de mensajes del proyecto: conexión con usuario y contraseña, suscripción con
comodines, QoS 1, mensajes retenidos y PING. El broker de verdad, con TLS,
persistencia y ACL, es `mosquitto` dentro del stack del Sprint 2.

Lo que implementa de MQTT 3.1.1:
  - CONNECT / CONNACK, con usuario y contraseña opcionales.
  - PUBLISH QoS 0 y QoS 1 (el QoS 2 se rechaza cerrando la conexión).
  - PUBACK de las entregas QoS 1.
  - SUBSCRIBE / SUBACK y UNSUBSCRIBE / UNSUBACK.
  - Comodines `+` (un nivel) y `#` (todos los niveles).
  - Mensajes retenidos: se guarda el último de cada tema y se entrega al
    suscribirse; una carga vacía con retain lo borra.
  - PINGREQ / PINGRESP.
  - Will: se acepta en el CONNECT pero no se publica. No hace falta aquí.

Lo que NO implementa, a propósito:
  - ACL y persistencia. La ACL se prueba en Mosquitto; aquí se prueba el
    formato de los paquetes. TLS sí se puede activar con --cert y --clave,
    para comprobar que el cliente del ESP32 verifica el certificado.
  - Reenvío de mensajes QoS 1 si el suscriptor no confirma. En localhost no
    aporta nada a la prueba y duplicaría código.

USO
    python3 mini_broker.py                        # 127.0.0.1:1883, anónimo
    python3 mini_broker.py --usuarios usuarios.txt
    python3 mini_broker.py --puerto 0 --verboso  # puerto libre, lo imprime
    python3 mini_broker.py --cert cert.pem --clave key.pem   # con TLS

El fichero de usuarios tiene una línea por usuario:

    tarraco-app:contrasena
    barrera-sim:otra-contrasena

Es texto en claro y solo vale para el laboratorio: el `passwd` de Mosquitto
usa hash PBKDF2 y lo genera `crea-credencials.sh`.

ASIX2 0379 · Sprint 3 (IOT) · Grupo 6
"""

from __future__ import annotations

import argparse
import select
import signal
import socket
import ssl
import sys
import threading
import time

# Tipos de paquete MQTT 3.1.1 (el nibble alto del primer byte).
CONNECT = 1
CONNACK = 2
PUBLISH = 3
PUBACK = 4
SUBSCRIBE = 8
SUBACK = 9
UNSUBSCRIBE = 10
UNSUBACK = 11
PINGREQ = 12
PINGRESP = 13
DISCONNECT = 14

# Códigos de retorno del CONNACK.
RC_ACEPTADO = 0
RC_CREDENCIALES = 4
RC_NO_AUTORIZADO = 5

# Segundos que se espera a que un suscriptor admita una escritura antes de
# darlo por perdido. Sin esto, un cliente atascado bloquea al publicador.
ESPERA_ESCRITURA = 2.0


def marca_de_tiempo() -> str:
    return time.strftime("%H:%M:%S")


class Broker:
    """Broker MQTT mínimo. Se arranca en un hilo y se para con `para()`."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        puerto: int = 1883,
        usuarios: dict[str, str] | None = None,
        verboso: bool = True,
        cert: str | None = None,
        clave: str | None = None,
    ) -> None:
        self.host = host
        self.puerto_pedido = puerto
        self.puerto = puerto
        self.usuarios = usuarios          # None = se permite anónimo
        self.verboso = verboso
        self.cert = cert
        self.clave = clave
        self._contexto_tls = None

        self.retenidos: dict[str, tuple[bytes, int]] = {}
        self._clientes: dict[str, "_Conexion"] = {}
        self._cerrojo = threading.Lock()
        self._parar = threading.Event()
        self._sock: socket.socket | None = None
        self._hilo: threading.Thread | None = None
        self._pid = 0

    # -- ciclo de vida -----------------------------------------------------

    def arranca(self) -> "Broker":
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((self.host, self.puerto_pedido))
        self.puerto = sock.getsockname()[1]
        sock.listen(16)
        sock.settimeout(0.5)
        if self.cert:
            if not self.clave:
                raise SystemExit("ERROR: --cert necesita también --clave")
            self._contexto_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            self._contexto_tls.load_cert_chain(self.cert, self.clave)
        self._sock = sock
        self._hilo = threading.Thread(target=self._acepta, name="mqtt-acepta", daemon=True)
        self._hilo.start()
        self.traza("broker escuchando en %s:%d" % (self.host, self.puerto))
        return self

    def para(self) -> None:
        self._parar.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        with self._cerrojo:
            conexiones = list(self._clientes.values())
        for conexion in conexiones:
            conexion.cierra()
        if self._hilo is not None:
            self._hilo.join(timeout=2)

    def traza(self, texto: str) -> None:
        if self.verboso:
            print("%s [broker] %s" % (marca_de_tiempo(), texto), flush=True)

    # -- aceptación --------------------------------------------------------

    def _acepta(self) -> None:
        assert self._sock is not None
        while not self._parar.is_set():
            try:
                sock, direccion = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            if self._contexto_tls is not None:
                try:
                    sock = self._contexto_tls.wrap_socket(sock, server_side=True)
                except (ssl.SSLError, OSError) as exc:
                    self.traza("TLS rechazado desde %s: %s" % (direccion, exc))
                    try:
                        sock.close()
                    except OSError:
                        pass
                    continue
            hilo = threading.Thread(
                target=self._atiende,
                args=(sock, direccion),
                name="mqtt-cliente",
                daemon=True,
            )
            hilo.start()

    def _atiende(self, sock: socket.socket, direccion) -> None:
        conexion = _Conexion(sock, direccion)
        sock.settimeout(60.0)  # un cliente mudo se cierra; el PING lo evita
        try:
            while not self._parar.is_set():
                cabecera = _lee(sock, 1)[0]
                longitud = _lee_longitud(sock)
                cuerpo = _lee(sock, longitud) if longitud else b""
                tipo = cabecera >> 4
                flags = cabecera & 0x0F

                if tipo == CONNECT:
                    if not self._conecta(conexion, cuerpo):
                        return
                elif not conexion.autenticada:
                    # Antes de CONNECT no se atiende nada más.
                    return
                elif tipo == PUBLISH:
                    self._publica(conexion, flags, cuerpo)
                elif tipo == SUBSCRIBE:
                    self._suscribe(conexion, cuerpo)
                elif tipo == UNSUBSCRIBE:
                    self._desuscribe(conexion, cuerpo)
                elif tipo == PINGREQ:
                    conexion.envia(bytes((PINGRESP << 4, 0)))
                elif tipo == DISCONNECT:
                    return
                elif tipo == PUBACK:
                    pass  # las entregas QoS 1 del broker no se reintentan
                else:
                    self.traza("paquete %d no soportado; se cierra" % tipo)
                    return
        except (OSError, ValueError, IndexError) as exc:
            self.traza("conexión %s cerrada: %s" % (direccion, exc))
        finally:
            self._quita(conexion)

    # -- CONNECT -----------------------------------------------------------

    def _conecta(self, conexion: "_Conexion", cuerpo: bytes) -> bool:
        cliente_id, usuario, contrasena = _parsea_connect(cuerpo)

        if self.usuarios is not None:
            if usuario is None or self.usuarios.get(usuario) != contrasena:
                self.traza("rechazo a %r: credenciales incorrectas" % usuario)
                conexion.envia(bytes((CONNACK << 4, 2, 0, RC_CREDENCIALES)))
                return False

        if not cliente_id:
            # MQTT 3.1.1 permite id vacío con clean session: se inventa uno.
            cliente_id = "anon-%d" % (time.time() * 1000)

        with self._cerrojo:
            anterior = self._clientes.get(cliente_id)
            self._clientes[cliente_id] = conexion
        if anterior is not None:
            self.traza("el cliente %r se reconecta; se cierra el anterior" % cliente_id)
            anterior.cierra()

        conexion.cliente_id = cliente_id
        conexion.usuario = usuario
        conexion.autenticada = True
        conexion.envia(bytes((CONNACK << 4, 2, 0, RC_ACEPTADO)))
        self.traza("conectado %r (usuario %r)" % (cliente_id, usuario))
        return True

    # -- PUBLISH -----------------------------------------------------------

    def _publica(self, conexion: "_Conexion", flags: int, cuerpo: bytes) -> None:
        qos = (flags >> 1) & 0x03
        retain = bool(flags & 0x01)
        if qos == 2:
            self.traza("QoS 2 no soportado; se cierra la conexión")
            conexion.cierra()
            return
        if qos == 3:
            raise ValueError("QoS inválido")

        tema, pos = _lee_cadena(cuerpo, 0)
        pid = None
        if qos > 0:
            pid = _lee_entero2(cuerpo, pos)
            pos += 2
        carga = cuerpo[pos:]

        if retain:
            with self._cerrojo:
                if carga:
                    self.retenidos[tema] = (carga, qos)
                else:
                    self.retenidos.pop(tema, None)
            self.traza("retenido %r (%d bytes)" % (tema, len(carga)))

        # El PUBACK va primero. Si se reparte antes, un suscriptor lento
        # retrasa la confirmación al publicador y este acaba rindiéndose con
        # "sin PUBACK" aunque el mensaje ya esté en el broker.
        if qos == 1 and pid is not None:
            conexion.envia(bytes((PUBACK << 4, 2)) + _entero2(pid))

        self._reparte(tema, carga, qos, retain=False)

    def _reparte(self, tema: str, carga: bytes, qos: int, retain: bool) -> None:
        with self._cerrojo:
            conexiones = list(self._clientes.values())
        for destino in conexiones:
            if not destino.autenticada:
                continue
            mejor = None
            # Copia bajo cerrojo: el hilo del suscriptor puede estar
            # añadiendo o quitando filtros mientras este hilo reparte.
            with destino._subs_lock:
                filtros = list(destino.subs.items())
            for filtro, qos_suscrito in filtros:
                if tema_coincide(filtro, tema):
                    candidato = min(qos, qos_suscrito)
                    if mejor is None or candidato > mejor:
                        mejor = candidato
            if mejor is None:
                continue
            self._entrega(destino, tema, carga, mejor, retain)

    def _entrega(self, destino: "_Conexion", tema: str, carga: bytes, qos: int, retain: bool) -> None:
        pid = self._nuevo_pid() if qos > 0 else None
        paquete = _paquete_publicacion(tema, carga, qos, retain, pid)
        try:
            destino.envia(paquete, espera=ESPERA_ESCRITURA)
        except OSError as exc:
            self.traza("se descarta al suscriptor %r: %s" % (destino.cliente_id, exc))
            self._quita(destino)

    # -- SUBSCRIBE / UNSUBSCRIBE ------------------------------------------

    def _suscribe(self, conexion: "_Conexion", cuerpo: bytes) -> None:
        pid = _lee_entero2(cuerpo, 0)
        pos = 2
        codigos = bytearray()
        nuevos: list[tuple[str, int]] = []
        while pos < len(cuerpo):
            filtro, pos = _lee_cadena(cuerpo, pos)
            qos = cuerpo[pos] & 0x03
            pos += 1
            if qos > 1:
                codigos.append(0x80)
                continue
            with conexion._subs_lock:
                conexion.subs[filtro] = qos
            nuevos.append((filtro, qos))
            codigos.append(qos)
            self.traza("%r se suscribe a %r (QoS %d)" % (conexion.cliente_id, filtro, qos))

        cuerpo_suback = _entero2(pid) + bytes(codigos)
        conexion.envia(bytes((SUBACK << 4,)) + _longitud(len(cuerpo_suback)) + cuerpo_suback)

        # Los retenidos se entregan después del SUBACK y con retain=1.
        with self._cerrojo:
            retenidos = list(self.retenidos.items())
        for filtro, qos_suscrito in nuevos:
            for tema, (carga, qos_guardado) in retenidos:
                if tema_coincide(filtro, tema):
                    self._entrega(conexion, tema, carga, min(qos_guardado, qos_suscrito), True)

    def _desuscribe(self, conexion: "_Conexion", cuerpo: bytes) -> None:
        pid = _lee_entero2(cuerpo, 0)
        pos = 2
        while pos < len(cuerpo):
            filtro, pos = _lee_cadena(cuerpo, pos)
            with conexion._subs_lock:
                conexion.subs.pop(filtro, None)
            self.traza("%r se desuscribe de %r" % (conexion.cliente_id, filtro))
        conexion.envia(bytes((UNSUBACK << 4, 2)) + _entero2(pid))

    # -- utilidades --------------------------------------------------------

    def _nuevo_pid(self) -> int:
        with self._cerrojo:
            self._pid = (self._pid % 65535) + 1
            return self._pid

    def _quita(self, conexion: "_Conexion") -> None:
        conexion.cierra()
        with self._cerrojo:
            if self._clientes.get(conexion.cliente_id) is conexion:
                del self._clientes[conexion.cliente_id]
        if conexion.cliente_id:
            self.traza("desconectado %r" % conexion.cliente_id)


class _Conexion:
    """Un cliente conectado: socket, suscripciones y cerrojo de escritura."""

    def __init__(self, sock: socket.socket, direccion) -> None:
        self.sock = sock
        self.direccion = direccion
        self.cliente_id = ""
        self.usuario = None
        self.autenticada = False
        self.subs: dict[str, int] = {}
        self._subs_lock = threading.Lock()
        self._envio = threading.Lock()
        self._cerrada = False

    def envia(self, datos: bytes, espera: float | None = None) -> None:
        """Envía todo. Con `espera`, no se queda colgado en un cliente lento.

        Se comprueba con select si el socket admite escritura antes de enviar,
        en lugar de tocar settimeout: cambiar el plazo desde otro hilo podría
        cortar la lectura que ese mismo cliente esté haciendo.
        """
        with self._envio:
            if self._cerrada:
                raise OSError("conexión cerrada")
            if espera is not None:
                try:
                    _, listos, _ = select.select([], [self.sock], [], espera)
                except (OSError, ValueError) as exc:
                    raise OSError("no se puede comprobar la escritura: %s" % exc)
                if not listos:
                    raise OSError("el cliente no admite escritura en %.1f s" % espera)
            self.sock.sendall(datos)

    def cierra(self) -> None:
        with self._envio:
            if self._cerrada:
                return
            self._cerrada = True
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Formato de los paquetes
# ---------------------------------------------------------------------------


def _entero2(n: int) -> bytes:
    return bytes(((n >> 8) & 0xFF, n & 0xFF))


def _lee_entero2(datos: bytes, pos: int) -> int:
    return (datos[pos] << 8) | datos[pos + 1]


def _longitud(n: int) -> bytes:
    salida = bytearray()
    while True:
        byte = n % 128
        n //= 128
        if n:
            byte |= 0x80
        salida.append(byte)
        if not n:
            return bytes(salida)


def _lee_longitud(sock: socket.socket) -> int:
    valor = 0
    multiplicador = 1
    for _ in range(4):
        byte = _lee(sock, 1)[0]
        valor += (byte & 0x7F) * multiplicador
        if not byte & 0x80:
            return valor
        multiplicador *= 128
    raise ValueError("longitud restante inválida")


def _lee(sock: socket.socket, cuantos: int) -> bytes:
    datos = b""
    while len(datos) < cuantos:
        trozo = sock.recv(cuantos - len(datos))
        if not trozo:
            raise OSError("el cliente ha cerrado la conexión")
        datos += trozo
    return datos


def _lee_cadena(datos: bytes, pos: int) -> tuple[str, int]:
    largo = _lee_entero2(datos, pos)
    pos += 2
    return datos[pos:pos + largo].decode("utf-8", "replace"), pos + largo


def _paquete_publicacion(tema: str, carga: bytes, qos: int, retain: bool, pid: int | None) -> bytes:
    cuerpo = bytearray()
    codificado = tema.encode("utf-8")
    cuerpo += _entero2(len(codificado)) + codificado
    if qos > 0:
        assert pid is not None
        cuerpo += _entero2(pid)
    cuerpo += carga

    flags = (qos << 1) | (1 if retain else 0)
    return bytes(((PUBLISH << 4) | flags,)) + _longitud(len(cuerpo)) + bytes(cuerpo)


def _parsea_connect(cuerpo: bytes) -> tuple[str, str | None, str | None]:
    nombre, pos = _lee_cadena(cuerpo, 0)
    if nombre != "MQTT":
        raise ValueError("protocolo desconocido: %r" % nombre)
    nivel = cuerpo[pos]
    if nivel != 4:
        raise ValueError("nivel de protocolo no soportado: %d" % nivel)
    flags = cuerpo[pos + 1]
    pos += 4  # nivel, flags, keepalive (2 bytes)

    cliente_id, pos = _lee_cadena(cuerpo, pos)
    if flags & 0x04:  # will
        _, pos = _lee_cadena(cuerpo, pos)
        largo = _lee_entero2(cuerpo, pos)
        pos += 2 + largo
    usuario = None
    contrasena = None
    if flags & 0x80:
        usuario, pos = _lee_cadena(cuerpo, pos)
    if flags & 0x40:
        largo = _lee_entero2(cuerpo, pos)
        pos += 2
        contrasena = cuerpo[pos:pos + largo].decode("utf-8", "replace")
        pos += largo
    return cliente_id, usuario, contrasena


def tema_coincide(filtro: str, tema: str) -> bool:
    """Compara un filtro MQTT con un tema, con + y #."""
    if tema.startswith("$") and filtro[:1] in ("+", "#"):
        return False
    partes_filtro = filtro.split("/")
    partes_tema = tema.split("/")
    for i, parte in enumerate(partes_filtro):
        if parte == "#":
            return i == len(partes_filtro) - 1
        if i >= len(partes_tema):
            return False
        if parte != "+" and parte != partes_tema[i]:
            return False
    return len(partes_filtro) == len(partes_tema)


def lee_usuarios(ruta: str) -> dict[str, str]:
    usuarios: dict[str, str] = {}
    with open(ruta, "r", encoding="utf-8") as fichero:
        for numero, linea in enumerate(fichero, 1):
            limpia = linea.strip()
            if not limpia or limpia.startswith("#"):
                continue
            if ":" not in limpia:
                raise SystemExit("ERROR: %s línea %d sin ':'" % (ruta, numero))
            usuario, contrasena = limpia.split(":", 1)
            usuarios[usuario] = contrasena
    if not usuarios:
        raise SystemExit("ERROR: %s no tiene ningún usuario" % ruta)
    return usuarios


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mini_broker.py",
        description=(
            "Broker MQTT 3.1.1 mínimo para el laboratorio del Sprint 3. "
            "No sustituye a Mosquitto: no tiene TLS ni ACL."
        ),
    )
    parser.add_argument("--host", default="127.0.0.1", help="dirección de escucha (por defecto 127.0.0.1)")
    parser.add_argument("--puerto", type=int, default=1883, help="puerto (0 elige uno libre)")
    parser.add_argument("--usuarios", help="fichero usuario:contraseña; sin él se permite anónimo")
    parser.add_argument("--verboso", action="store_true", help="escribe cada conexión y suscripción")
    parser.add_argument("--cert", help="certificado del servidor (PEM); activa TLS")
    parser.add_argument("--clave", help="clave privada del servidor (PEM)")
    args = parser.parse_args(argv)

    usuarios = lee_usuarios(args.usuarios) if args.usuarios else None
    broker = Broker(args.host, args.puerto, usuarios, verboso=args.verboso,
                    cert=args.cert, clave=args.clave).arranca()

    # Con un manejador propio de SIGINT, Python ya no lanza KeyboardInterrupt:
    # el bucle tiene que enterarse por este evento o Ctrl+C no para nada.
    parar = threading.Event()

    def _para(_signum, _frame):
        print("\nParando el broker...", flush=True)
        parar.set()

    signal.signal(signal.SIGINT, _para)
    signal.signal(signal.SIGTERM, _para)
    while not parar.wait(0.5):
        pass
    broker.para()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
