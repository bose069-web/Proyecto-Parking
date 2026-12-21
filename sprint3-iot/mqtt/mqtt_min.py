# mqtt_min.py · cliente MQTT 3.1.1 escrito a mano, para CPython y MicroPython
#
# POR QUÉ EXISTE
# En el ESP32 no hay `umqtt.simple` instalado y en el portátil de clase no hay
# paho. Este módulo habla MQTT 3.1.1 directamente sobre un socket, sin
# dependencias, y el mismo fichero funciona en los dos sitios. Se copia tal
# cual a la placa, junto a `barrera.py` y `cliente_barrera.py`.
#
# LO QUE IMPLEMENTA
#   - CONNECT con usuario y contraseña, y CONNACK.
#   - PUBLISH QoS 0 y QoS 1 (espera el PUBACK).
#   - SUBSCRIBE / SUBACK y recepción de PUBLISH con PUBACK.
#   - PINGREQ automático para que el broker no corte la conexión.
#   - TLS opcional con la CA del servidor, sin saltarse la verificación.
#
# LO QUE NO IMPLEMENTA
#   - QoS 2, will, sesiones duraderas ni reconexión automática. La reconexión
#     la decide el programa que lo usa (el firmware lo hace en su bucle).
#   - El callback `al_recibir` NO debe publicar dentro: la espera del PUBACK
#     se anidaría. Se cambia estado y se publica al volver al bucle.
#
# USO
#   from mqtt_min import ClienteMQTT
#   c = ClienteMQTT("barrera-1", "192.168.1.50", usuario="barrera-sim",
#                   contrasena="...", tls=True, ca="ca.crt")
#   c.conectar()
#   c.suscribir("tarraco/barrera/1/obre", qos=1)
#   c.publicar("tarraco/barrera/1/estado", '{"estado":"cerrada"}', qos=1, retain=True)
#   while True:
#       c.bucle(0.2)
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import select
import socket
import sys
import time

try:
    import ssl
except ImportError:          # el ESP32 sin TLS compilado no lo trae
    ssl = None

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

# Códigos de error de socket que significan "todavía no hay datos".
# En el ESP32 el timeout de un socket sale como ETIMEDOUT = 116, y mbedtls lo
# devuelve en negativo (-116). Sin el 116 el cliente interpretaba un simple
# timeout como conexión perdida y reconectaba en bucle (pasó el 11/12/2026).
_ESPERAS = (11, 110, 116, 10035, -11, -110, -116)  # EAGAIN, ETIMEDOUT, WSAEWOULDBLOCK
# mbedtls devuelve el errno en negativo, por eso están las dos formas.

# Reloj monótono para TODOS los plazos. `time.time()` no sirve aquí: en el
# ESP32 es la hora del RTC, y el firmware la pone en hora por NTP justo antes
# de conectar. Si el reloj salta a mitad de una espera, el plazo queda en el
# pasado y el bucle termina sin haber leído nada. Pasó en la placa el
# 11/12/2026: el CONNACK se perdió porque `fin` había quedado 24 s atrás.
# `ticks_ms` es monótono y no salta; en CPython se usa `monotonic`.
try:
    _ahora_ms = time.ticks_ms
    _ms_desde = time.ticks_diff
except AttributeError:                     # CPython
    def _ahora_ms():
        return int(time.monotonic() * 1000)

    def _ms_desde(ahora, antes):
        return ahora - antes


class ErrorMQTT(Exception):
    """Fallo de protocolo, de red o de autenticación."""


def _es_ipv4(texto):
    """True si `texto` es una IPv4 con los cuatro octetos en rango."""
    partes = texto.split(".")
    if len(partes) != 4:
        return False
    for parte in partes:
        if not parte.isdigit() or int(parte) > 255:
            return False
    return True


def _recoge_basura():
    """gc.collect() si existe: deja hueco antes de pedir memoria a mbedtls."""
    try:
        import gc
        gc.collect()
    except ImportError:
        pass


def memoria():
    """Texto con la memoria libre, para las trazas.

    En el ESP32 lo que cuenta para el TLS es el montículo de ESP-IDF (de ahí
    saca mbedtls sus ~35 KB), no `gc.mem_free()`: se da el bloque libre más
    grande de IDF. En el PC solo hay el de gc.
    """
    partes = []
    try:
        import gc
        partes.append("gc libre=%d" % gc.mem_free())
    except (ImportError, AttributeError):
        pass
    try:
        import esp32
        regiones = esp32.idf_heap_info(esp32.HEAP_DATA)
        partes.append("IDF libre=%d bloque mayor=%d" % (
            sum(r[1] for r in regiones), max(r[2] for r in regiones)))
    except (ImportError, AttributeError, ValueError):
        pass
    return ", ".join(partes) or "sin datos"


def _es_timeout(exc):
    codigo = exc.args[0] if exc.args else None
    if codigo in _ESPERAS:
        return True
    clase = getattr(socket, "timeout", None)
    return clase is not None and isinstance(exc, clase)


def _entero2(n):
    return bytes(((n >> 8) & 0xFF, n & 0xFF))


def _longitud(n):
    salida = bytearray()
    while True:
        byte = n % 128
        n //= 128
        if n:
            byte |= 0x80
        salida.append(byte)
        if not n:
            return bytes(salida)


def _cadena(texto):
    datos = texto.encode("utf-8")
    return _entero2(len(datos)) + datos


def _lee_cadena(datos, pos):
    largo = (datos[pos] << 8) | datos[pos + 1]
    pos += 2
    return datos[pos:pos + largo].decode("utf-8", "replace"), pos + largo


def paquete_publicacion(tema, carga, qos, retain, pid):
    """Construye un PUBLISH. Se expone para las pruebas del broker."""
    cuerpo = bytearray()
    codificado = tema.encode("utf-8")
    cuerpo += _entero2(len(codificado)) + codificado
    if qos > 0:
        cuerpo += _entero2(pid)
    cuerpo += carga
    flags = (qos << 1) | (1 if retain else 0)
    return bytes(((PUBLISH << 4) | flags,)) + _longitud(len(cuerpo)) + bytes(cuerpo)


class ClienteMQTT:
    """Cliente MQTT 3.1.1 mínimo, síncrono y sin hilos."""

    def __init__(self, cliente_id, host, puerto=1883, usuario=None, contrasena=None,
                 keepalive=60, tls=False, ca=None, server_hostname=None):
        self.cliente_id = cliente_id
        self.host = host
        # Nombre con el que se verifica el certificado del servidor (SNI y CN).
        # Si no se da, es el mismo `host`. Sirve para conectar a una IP
        # resuelta aparte (por ejemplo por mDNS) y seguir verificando el
        # certificado contra el nombre, que es lo que lleva el SAN.
        self.server_hostname = server_hostname or host
        self.puerto = puerto
        self.usuario = usuario
        self.contrasena = contrasena
        self.keepalive = keepalive
        self.tls = tls
        self.ca = ca

        self.al_recibir = None       # funcion(tema, carga, qos, retain)
        self.conectado = False
        self.ultimo_envio = 0
        self.ultimo_recibido = 0

        self._sock = None
        self._crudo = None   # socket TCP de debajo del TLS
        # Contexto TLS con la CA ya cargada. Se crea una vez y se reutiliza en
        # cada reconexión: crearlo cada vez parsea la CA de nuevo en el
        # montículo de ESP-IDF y lo fragmenta, y ese montículo es justo el que
        # mbedtls necesita para el handshake (issue #7).
        self._contexto = None
        self._buf = b""
        self._pid = 0
        self._puback = None
        self._suback = None

    # -- conexión ----------------------------------------------------------

    def conectar(self, espera=10.0):
        """Abre el socket, hace CONNECT y espera el CONNACK."""
        self.cerrar()
        # getaddrinfo puede devolver IPv6 e IPv4. Se prueban todos hasta que
        # uno conecte: en una red IPv4, el primero (::1) falla y el segundo no.
        sock = None
        errores = []
        # Una IPv4 literal no pasa por el DNS: en la placa, getaddrinfo()
        # con una IP seguia preguntando al router y podia tardar o fallar
        # (OSError -202) cuando el DNS de la red no respondia. La
        # direccion se monta a mano y se salta getaddrinfo. Solo en el ESP32:
        # el puerto unix de MicroPython pide la sockaddr en bytes y connect()
        # con una tupla lanza TypeError; ahi se sigue usando getaddrinfo(),
        # que con una IP literal no pregunta a nadie.
        if _es_ipv4(self.host) and getattr(sys, "platform", "") == "esp32":
            direcciones = [(socket.AF_INET, socket.SOCK_STREAM, 0, None,
                            (self.host, self.puerto))]
        else:
            try:
                direcciones = socket.getaddrinfo(self.host, self.puerto)
            except OSError as exc:
                raise ErrorMQTT("no se puede resolver %s: %s" % (self.host, exc))
            # getaddrinfo sin tipo devuelve también UDP y crudo. Solo sirve
            # TCP: el UDP "conecta" siempre y luego recv() falla con
            # ECONNREFUSED si no hay nada escuchando (medido el 21/12/2026:
            # el error salía como "error leyendo del broker" en vez de
            # "no se puede conectar").
            direcciones = [d for d in direcciones if d[1] == socket.SOCK_STREAM]
        for familia, tipo, _proto, _canon, direccion in direcciones:
            intento = socket.socket(familia, tipo)
            intento.settimeout(espera)
            try:
                try:
                    intento.connect(direccion)
                except TypeError:
                    # El puerto unix de MicroPython no acepta la tupla
                    # (ip, puerto): quiere el sockaddr codificado que da
                    # getaddrinfo. Con una IPv4 literal no pregunta al DNS.
                    # En el ESP32 la tupla vale y no se llega aquí.
                    direccion = socket.getaddrinfo(self.host, self.puerto)[0][-1]
                    intento.connect(direccion)
            except OSError as exc:
                errores.append(str(exc))
                try:
                    intento.close()
                except OSError:
                    pass
                continue
            sock = intento
            break
        if sock is None:
            raise ErrorMQTT("no se puede conectar a %s:%d: %s" % (
                self.host, self.puerto, "; ".join(errores) or "sin direcciones"))

        self._crudo = sock
        if self.tls:
            sock = self._envuelve_tls(sock)

        self._sock = sock
        self._buf = b""
        self._envia(self._paquete_connect())
        paquete = self._espera_paquete(CONNACK, espera)
        if paquete is None:
            self.cerrar()
            raise ErrorMQTT("el broker no responde al CONNECT en %.0f s" % espera)
        cuerpo = paquete[2]
        if len(cuerpo) < 2:
            self.cerrar()
            raise ErrorMQTT("CONNACK truncado")
        codigo = cuerpo[1]
        if codigo != 0:
            self.cerrar()
            raise ErrorMQTT("el broker rechaza la conexión: %s" % _motivo_connack(codigo))
        self.conectado = True
        self.ultimo_envio = _ahora_ms()
        self.ultimo_recibido = self.ultimo_envio

    def prepara_tls(self):
        """Crea el contexto TLS y carga la CA, si no estaba ya.

        Se puede llamar pronto (al arrancar, antes de la WiFi y de importar
        el resto) para que la CA se parsee con el montículo aún entero. Lanza
        ErrorMQTT si no hay ssl, CA o memoria.
        """
        if self._contexto is not None or ssl is None or not hasattr(ssl, "SSLContext"):
            return
        if not self.ca:
            raise ErrorMQTT("TLS activado sin CA: no se puede verificar el servidor")
        _recoge_basura()
        try:
            contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            contexto.verify_mode = ssl.CERT_REQUIRED
            contexto.load_verify_locations(self.ca)
        except (OSError, ValueError) as exc:
            raise ErrorMQTT("no se puede cargar la CA %s: %s" % (self.ca, exc))
        self._contexto = contexto

    def _envuelve_tls(self, sock):
        if ssl is None:
            raise ErrorMQTT("este firmware de MicroPython no trae módulo ssl")
        if not self.ca:
            raise ErrorMQTT("TLS activado sin CA: no se puede verificar el servidor")
        try:
            if hasattr(ssl, "SSLContext"):
                try:
                    self.prepara_tls()
                except ErrorMQTT:
                    sock.close()
                    raise
                contexto = self._contexto
                _recoge_basura()
                # El SSLSocket de MicroPython no siempre expone settimeout.
                # El plazo se pone en el socket crudo, que es el que lee
                # mbedtls por debajo.
                sock.settimeout(10)
                return contexto.wrap_socket(sock, server_hostname=self.server_hostname)
            return ssl.wrap_socket(
                sock,
                server_hostname=self.server_hostname,
                cert_reqs=ssl.CERT_REQUIRED,
                ca_certs=self.ca,
            )
        except (OSError, ValueError) as exc:
            try:
                sock.close()
            except OSError:
                pass
            # mbedtls lanza ValueError cuando el CN del certificado no coincide
            # con el nombre al que se conecta. Es un fallo de verificación, no
            # una excepción rara: se trata como tal.
            raise ErrorMQTT("fallo de TLS con %s: %s" % (self.ca, exc))

    def _paquete_connect(self):
        flags = 0x02  # clean session
        if self.usuario:
            flags |= 0x80
        if self.contrasena:
            flags |= 0x40
        cuerpo = _cadena("MQTT") + bytes((4, flags)) + _entero2(self.keepalive)
        cuerpo += _cadena(self.cliente_id)
        if self.usuario:
            cuerpo += _cadena(self.usuario)
        if self.contrasena:
            cuerpo += _cadena(self.contrasena)
        return bytes((CONNECT << 4,)) + _longitud(len(cuerpo)) + cuerpo

    def desconectar(self):
        """Manda DISCONNECT (cierre ordenado) y cierra el socket."""
        if self._sock is not None and self.conectado:
            try:
                self._envia(bytes((DISCONNECT << 4, 0)))
            except ErrorMQTT:
                pass
        self.cerrar()

    def cerrar(self):
        self.conectado = False
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        if self._crudo is not None and self._crudo is not self._sock:
            try:
                self._crudo.close()
            except OSError:
                pass
        self._sock = None
        self._crudo = None
        self._buf = b""

    # -- operaciones -------------------------------------------------------

    def publicar(self, tema, carga, qos=0, retain=False, espera=10.0):
        """Publica y, con QoS 1, espera el PUBACK. Devuelve el id de paquete."""
        if not self.conectado:
            raise ErrorMQTT("el cliente no está conectado")
        if isinstance(carga, str):
            carga = carga.encode("utf-8")
        pid = 0
        if qos > 0:
            pid = self._siguiente_pid()
            self._puback = None
        self._envia(paquete_publicacion(tema, carga, qos, retain, pid))
        if qos == 0:
            return 0

        fin = _ahora_ms() + int(espera * 1000)
        while _ms_desde(_ahora_ms(), fin) < 0:
            restante = max(0.0, _ms_desde(fin, _ahora_ms()) / 1000.0)
            self._recibe(min(0.2, restante))
            self._atiende_pendientes()
            if self._puback == pid:
                return pid
        raise ErrorMQTT("sin PUBACK para el tema %s en %.0f s" % (tema, espera))

    def suscribir(self, filtro, qos=1, espera=10.0):
        """Se suscribe a un filtro y espera el SUBACK. Devuelve el QoS concedido."""
        if not self.conectado:
            raise ErrorMQTT("el cliente no está conectado")
        pid = self._siguiente_pid()
        self._suback = None
        cuerpo = _entero2(pid) + _cadena(filtro) + bytes((qos,))
        self._envia(bytes((SUBSCRIBE << 4 | 0x02,)) + _longitud(len(cuerpo)) + cuerpo)

        fin = _ahora_ms() + int(espera * 1000)
        while _ms_desde(_ahora_ms(), fin) < 0:
            restante = max(0.0, _ms_desde(fin, _ahora_ms()) / 1000.0)
            self._recibe(min(0.2, restante))
            self._atiende_pendientes()
            if self._suback is not None:
                concedido = self._suback
                if concedido == 0x80:
                    raise ErrorMQTT("el broker rechaza la suscripción a %s" % filtro)
                return concedido
        raise ErrorMQTT("sin SUBACK para %s en %.0f s" % (filtro, espera))

    def bucle(self, espera=0.2):
        """Atiende lo que llegue y mantiene viva la conexión. No bloquea más de `espera`."""
        if not self.conectado:
            return
        self._recibe(espera)
        self._atiende_pendientes()
        self._latido()

    # -- entrada -----------------------------------------------------------

    def _recibe(self, espera):
        if self._sock is None or espera <= 0:
            return

        # Dos caminos, porque los dos TLS no se comportan igual.
        #
        # CPython (y cualquier socket normal): recv() con timeout. Al expirar
        # lanza, se captura y se sigue; el socket queda utilizable.
        #
        # SSLSocket de MicroPython: NO se le pone timeout de lectura. En esta
        # placa un read que expira devuelve ETIMEDOUT (-116) y deja el socket
        # inservible para escribir: el siguiente write falla con el mismo
        # -116. Medido el 11/12/2026 con los tres modos (timeout, no bloqueante
        # y poll). Por eso se espera con poll() y se lee sin bloquear.
        if hasattr(self._sock, "settimeout"):
            self._sock.settimeout(espera)
            try:
                datos = self._sock.recv(1024)
            except OSError as exc:
                if _es_timeout(exc):
                    return
                self.cerrar()
                raise ErrorMQTT("error leyendo del broker: %s" % exc)
            if not datos:
                # En un socket normal, recv() vacío es que el broker ha cerrado.
                self.cerrar()
                raise ErrorMQTT("el broker ha cerrado la conexión")
            self._buf += datos
            self.ultimo_recibido = _ahora_ms()
            return

        try:
            datos = self._lee_tls(max(1, int(espera * 1000)))
        except OSError as exc:
            # En el SSLSocket de MicroPython, un error de socket que no sea
            # un timeout (broker caído, cable, reset del AP) salía como
            # OSError crudo y no como ErrorMQTT: el bucle del firmware solo
            # atrapa ErrorMQTT y la placa se quedaba en el REPL. Medido el
            # 21/12/2026 revisando el camino de `_lee_tls`.
            self.cerrar()
            raise ErrorMQTT("error leyendo del broker: %s" % exc)
        if datos:
            self._buf += datos
            self.ultimo_recibido = _ahora_ms()

    def _lee_tls(self, espera_ms):
        """Lee de un SSLSocket de MicroPython, sin timeouts a medias.

        Tres rarezas de este puerto obligan a hacerlo así:
          1. read(n) intenta rellenar n bytes y, si expira a mitad, pierde lo
             que ya había leído.
          2. Un read que expira deja el socket TLS inservible para escribir.
          3. mbedtls puede tener varios paquetes descifrados en su buffer, y
             poll() sobre el socket crudo no los ve.

        Por eso: se espera con poll() a que haya algo, se pasa a no
        bloqueante y se drena byte a byte hasta que read() devuelve vacío.
        Así salen todos los paquetes buffered y no se pierde nada.
        """
        if self._crudo is not None:
            vigilante = select.poll()
            vigilante.register(self._crudo, select.POLLIN)
            if not vigilante.poll(espera_ms):
                return b""

        # A partir de aquí se lee sin bloquear. Nunca con timeout: en esta
        # placa deja el socket TLS sin poder escribir.
        if self._crudo is not None:
            self._crudo.setblocking(False)

        datos = b""
        try:
            while len(datos) < 8192:
                try:
                    if hasattr(self._sock, "recv"):
                        trozo = self._sock.recv(1024)
                    else:
                        trozo = self._sock.read(1)
                except OSError as exc:
                    if _es_timeout(exc):
                        break
                    raise
                if trozo is None or not trozo:
                    # None = todavía no hay nada (no bloqueante). b"" = cerrado.
                    break
                datos += trozo
        finally:
            if self._crudo is not None:
                try:
                    self._crudo.setblocking(True)
                except OSError:
                    pass
        return datos

    def _siguiente_paquete(self):
        if len(self._buf) < 2:
            return None
        multiplicador = 1
        valor = 0
        i = 1
        while True:
            if i >= len(self._buf):
                return None
            byte = self._buf[i]
            valor += (byte & 0x7F) * multiplicador
            i += 1
            if not byte & 0x80:
                break
            multiplicador *= 128
            if i > 4:
                raise ErrorMQTT("longitud restante inválida")
        total = i + valor
        if len(self._buf) < total:
            return None
        cabecera = self._buf[0]
        cuerpo = self._buf[i:total]
        self._buf = self._buf[total:]
        return cabecera >> 4, cabecera & 0x0F, cuerpo

    def _atiende_pendientes(self):
        while True:
            paquete = self._siguiente_paquete()
            if paquete is None:
                return
            self._atiende(paquete)

    def _atiende(self, paquete):
        tipo, flags, cuerpo = paquete
        if tipo == PUBLISH:
            self._recibe_publicacion(flags, cuerpo)
        elif tipo == PUBACK:
            self._puback = (cuerpo[0] << 8) | cuerpo[1]
        elif tipo == SUBACK:
            # Cuerpo: id de paquete (2 bytes) + un código por filtro.
            # El código está en el índice 2, no en el 1: el 1 es la parte
            # baja del id y coincidía por casualidad con el primer paquete.
            self._suback = cuerpo[2] if len(cuerpo) >= 3 else 0x80
        elif tipo in (PINGRESP, UNSUBACK):
            pass
        else:
            # Un paquete que no esperamos no rompe nada: se ignora.
            pass

    def _recibe_publicacion(self, flags, cuerpo):
        qos = (flags >> 1) & 0x03
        retain = bool(flags & 0x01)
        tema, pos = _lee_cadena(cuerpo, 0)
        pid = None
        if qos > 0:
            pid = (cuerpo[pos] << 8) | cuerpo[pos + 1]
            pos += 2
        carga = cuerpo[pos:]

        if self.al_recibir is not None:
            self.al_recibir(tema, carga, qos, retain)
        if qos == 1 and pid is not None:
            self._envia(bytes((PUBACK << 4, 2)) + _entero2(pid))

    def _espera_paquete(self, tipo_esperado, espera):
        """Lee hasta encontrar un paquete del tipo pedido (atiende los demás)."""
        fin = _ahora_ms() + int(espera * 1000)
        while _ms_desde(_ahora_ms(), fin) < 0:
            paquete = self._siguiente_paquete()
            if paquete is None:
                restante = max(0.0, _ms_desde(fin, _ahora_ms()) / 1000.0)
                self._recibe(min(0.2, restante))
                continue
            if paquete[0] == tipo_esperado:
                return paquete
            self._atiende(paquete)
        return None

    # -- salida ------------------------------------------------------------

    def _envia(self, datos):
        if self._sock is None:
            raise ErrorMQTT("el socket está cerrado")
        # La lectura deja el socket en 10 ms para no esperar de más. Antes de
        # escribir se le da margen: mbedtls puede devolver WANT_WRITE.
        vigilado = self._sock if hasattr(self._sock, "settimeout") else self._crudo
        if vigilado is not None:
            vigilado.settimeout(5)
        try:
            enviado = 0
            while enviado < len(datos):
                # MicroPython: el socket TLS solo tiene write(); el normal y
                # el de CPython tienen send().
                if hasattr(self._sock, "send"):
                    escrito = self._sock.send(datos[enviado:])
                else:
                    escrito = self._sock.write(datos[enviado:])
                if escrito is None:
                    escrito = len(datos) - enviado
                enviado += escrito
        except OSError as exc:
            self.cerrar()
            raise ErrorMQTT("error escribiendo al broker: %s" % exc)
        self.ultimo_envio = _ahora_ms()

    def _latido(self):
        if self.keepalive <= 0:
            return
        ahora = _ahora_ms()
        # Sin nada del broker en 1,5 keepalives (ni el PINGRESP), la conexión
        # está muerta aunque el socket no lo diga: pasa al cortarse la WiFi o
        # al reiniciar el broker sin FIN. Se cierra para que el llamante
        # reconecte; si no, la barrera se quedaría sorda sin saberlo.
        if _ms_desde(ahora, self.ultimo_recibido) >= self.keepalive * 1500:
            self.cerrar()
            raise ErrorMQTT("el broker no contesta en %d s" % int(self.keepalive * 1.5))
        if _ms_desde(ahora, self.ultimo_envio) >= self.keepalive * 750:
            self._envia(bytes((PINGREQ << 4, 0)))

    def _siguiente_pid(self):
        self._pid = (self._pid % 65535) + 1
        return self._pid


def _motivo_connack(codigo):
    motivos = {
        1: "versión de protocolo no aceptada",
        2: "identificador de cliente rechazado",
        3: "servidor no disponible",
        4: "usuario o contraseña incorrectos",
        5: "no autorizado",
    }
    return motivos.get(codigo, "código %d" % codigo)
