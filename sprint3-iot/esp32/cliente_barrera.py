# cliente_barrera.py · firmware principal de la barrera · Sprint 3 (IOT)
#
# QUÉ HACE
# Es el programa que va en el ESP32: conecta el WiFi, se conecta al broker
# MQTT, se suscribe a las órdenes de su parking y mueve el servo cuando llega
# una orden de abrir. Publica el estado (retenido) y los eventos.
#
# Este fichero NO habla con la cámara ni con la base de datos: eso lo hace la
# aplicación. La barrera solo obedece órdenes ya autorizadas.
#
# DÓNDE VA CADA COSA EN LA PLACA
#   /barrera.py           control del servo (sin red)
#   /mqtt_min.py          cliente MQTT escrito a mano (sin umqtt)
#   /cliente_barrera.py   este fichero
#   /config.py            WiFi, broker, contraseña, parking y pin (NO se sube)
#   /ca.crt               certificado de la CA del broker (para TLS)
#
# CONFIGURACIÓN
# `config.py`, al lado de este fichero, con estas constantes:
#
#   WIFI_REDES = [("mi-red", "la-clave-del-wifi"), ("otra-red", "su-clave")]
#   (o, como antes, WIFI_SSID = "mi-red" y WIFI_PASS = "la-clave-del-wifi")
#   HOST = "192.168.98.16"
#   PUERTO = 8883
#   USUARIO = "barrera-sim"
#   CONTRASENA = "la-del-broker"
#   TLS = True
#   CA = "ca.crt"
#   PARKING = 1
#   PIN_SERVO = 13
#   SEGUNDOS_ABIERTA = 5
#   TIEMPO_LIMITE = 0        # 0 = para siempre; en el PC, segundos de prueba
#
# En el PC se puede arrancar sin config.py, con argumentos:
#   micropython arranca_en_pc.py --host 127.0.0.1 --puerto 1883 --sin-tls ...
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import gc
import json
import sys
import time

import mqtt_min
from barrera import Barrera, Led, Servo

# Reloj monotono para los plazos. En el ESP32 `time.time()` es un entero de
# segundos desde 2000 y los float son de 32 bits: `time.time() + 2.0` pierde
# la fraccion y la comparacion se vuelve falsa (medido el 18/12/2026: el
# bucle de mDNS no llegaba a ejecutarse ni una vez). Se usan ticks_ms, que
# no salta cuando el RTC se pone en hora, y en CPython monotonic.
_ahora_ms = mqtt_min._ahora_ms
_ms_desde = mqtt_min._ms_desde

# Valores de arranque. Los de verdad se ponen en config.py o por argumentos.
CONFIG = {
    "wifi_ssid": None,
    "wifi_pass": None,
    "wifi_redes": None,
    "host": "192.168.1.50",
    "hosts": None,
    "ntp": None,
    "puerto": 8883,
    "usuario": "barrera-sim",
    "contrasena": "",
    "tls": True,
    "ca": "ca.crt",
    "parking": 1,
    "pin": 13,
    "pin_led": 2,
    "led_activo_bajo": False,
    "segundos": 5.0,
    "tiempo_limite": 0.0,
}

AYUDA = """\
Uso: cliente_barrera.py [opciones]

  --host DIRECCION      broker MQTT            (config.py: HOST)
  --puerto N            puerto del broker      (config.py: PUERTO)
  --usuario NOMBRE      usuario MQTT           (config.py: USUARIO)
  --contrasena CLAVE    contraseña MQTT        (config.py: CONTRASENA)
  --sin-tls             no usa TLS (solo laboratorio en localhost)
  --ca FICHERO          certificado de la CA   (config.py: CA)
  --parking N           número de parking      (config.py: PARKING)
  --pin N               pin del servo          (config.py: PIN_SERVO)
  --pin-led N           pin del LED de estado  (config.py: PIN_LED; 0 = sin LED)
  --segundos N          tiempo abierta         (config.py: SEGUNDOS_ABIERTA)
  --tiempo-limite N     segundos y termina; 0 = sin límite
"""


def marca_de_tiempo():
    t = time.localtime()
    return "%04d-%02d-%02dT%02d:%02d:%02d" % (t[0], t[1], t[2], t[3], t[4], t[5])


def traza(texto):
    print(texto)


def _lista_de_redes(redes):
    """Normaliza lo que haya en config.py a una lista de pares (ssid, clave).

    Acepta una red suelta (texto), una lista de nombres (redes abiertas) y
    una lista de pares `("ssid", "clave")`.
    """
    if not redes:
        return []
    if isinstance(redes, (str, bytes)):
        return [(redes, "")]
    salida = []
    for red in redes:
        if isinstance(red, (str, bytes)):
            salida.append((red, ""))
        elif isinstance(red, (list, tuple)):
            if len(red) >= 2:
                salida.append((red[0], red[1] or ""))
            elif len(red) == 1:
                salida.append((red[0], ""))
    return salida


def _nombre_de_red(valor):
    """El escáner de MicroPython puede devolver el SSID como texto o bytes."""
    if isinstance(valor, bytes):
        try:
            return valor.decode("utf-8")
        except UnicodeError:
            return valor.decode("utf-8", "replace")
    return valor


def _redes_a_la_vista(wlan):
    """Nombres de las redes que el escáner ve ahora, o None si no puede."""
    try:
        vistas = wlan.scan()
    except Exception as exc:
        traza("[WIFI] el escáner no responde (%s); se prueban todas las redes" % exc)
        return None
    nombres = []
    for red in vistas:
        if red and red[0]:
            nombres.append(_nombre_de_red(red[0]))
    return nombres


def conecta_wifi(ssid, clave=None, espera=15, intentos=20, al_paso=None):
    """Conecta el WiFi probando, en orden, las redes de config.py.

    Se puede llamar con una sola red, como antes:

        conecta_wifi("pedro", "hola1234")

    o con la lista de `WIFI_REDES`:

        conecta_wifi([("pedro", "hola1234"), ("dlink", "la-clave")])

    Si el escáner ve alguna de las redes de la lista, se prueban primero esas
    (en el orden de config.py) y una red caída no gasta la espera; después se
    prueban las demás. En el PC no hay módulo network y se salta.

    `al_paso` es una función opcional que se llama cada medio segundo mientras
    se espera la asociación: el bucle principal la usa para cerrar el servo a
    su hora aunque la reconexión lo tenga ocupado.
    """
    if isinstance(ssid, (list, tuple)):
        redes = _lista_de_redes(ssid)
    elif ssid:
        redes = [(ssid, clave or "")]
    else:
        redes = []
    if not redes:
        traza("[WIFI] sin ssid: se supone que ya hay red (modo PC)")
        return True
    try:
        import network
    except ImportError:
        traza("[WIFI] este MicroPython no tiene network; se sigue sin WiFi")
        return True

    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if wlan.isconnected():
        traza("[WIFI] ya conectado: %s" % (wlan.ifconfig()[0],))
        return True
    # Sin ahorro de energía: con el AP de clase flojo (dlink a -84 dBm) el
    # modem-sleep corta la asociación a mitad (medido el 21/12/2026: pm=1).
    try:
        wlan.config(pm=0)   # PM_NONE
    except Exception:
        pass

    vistas = _redes_a_la_vista(wlan)
    if vistas:
        # Solo las que el escáner ve: una red que no está gasta 3x20 s por
        # vuelta (pedro ya no existe; dlink es la única).
        orden = [red for red in redes if _nombre_de_red(red[0]) in vistas]
    else:
        orden = list(redes)
    if not orden:
        traza("[WIFI] ninguna de las %d redes de config.py a la vista" % len(redes))
        return False

    for numero, red in enumerate(orden, 1):
        nombre = _nombre_de_red(red[0])
        clave_red = red[1] or ""
        # El AP de clase llega flojo (-77 dBm) y la asociación falla a ratos:
        # se reintenta. Medido el 18/12/2026: conectó en el 5.º intento.
        for intento in range(1, max(1, int(intentos)) + 1):
            traza("[WIFI] conectando a %s (%d de %d, intento %d)..." % (
                nombre, numero, len(orden), intento))
            try:
                wlan.disconnect()
            except Exception:
                pass
            time.sleep(0.3)
            try:
                if clave_red:
                    wlan.connect(nombre, clave_red)
                else:
                    wlan.connect(nombre)
            except Exception as exc:
                traza("[WIFI] no se ha podido conectar a %s: %s" % (nombre, exc))
                time.sleep(1)
                continue
            for paso in range(max(1, int(espera * 2))):
                if wlan.isconnected():
                    traza("[WIFI] conectado: %s" % (wlan.ifconfig()[0],))
                    return True
                # 201 NO_AP_FOUND, 202 AUTH_FAIL, 203 ASSOC_FAIL, 204/205
                # HANDSHAKE_TIMEOUT: con la señal muy floja (dlink a -78/-84
                # dBm) la autenticación falla en 1-2 s. Antes se esperaban los
                # 15-20 s enteros antes de reintentar; ahora se corta y se
                # vuelve a llamar a connect() en seguida.
                if paso >= 2:
                    try:
                        if wlan.status() in (201, 202, 203, 204, 205):
                            break
                    except Exception:
                        pass
                if al_paso is not None:
                    try:
                        al_paso()
                    except Exception:
                        pass
                time.sleep(0.5)
            if paso >= max(1, int(espera * 2)) - 1:
                traza("[WIFI] %s no responde en %d s" % (nombre, espera))
    traza("[WIFI] ninguna de las %d redes ha funcionado" % len(orden))
    return False


def wifi_conectado():
    """True si la placa ya tiene red (o si esto es el PC, sin módulo network).

    Sirve para no volver a escanear cuando lo que se ha caído es solo el
    broker. En CPython y en el puerto unix de MicroPython no hay `network`:
    se responde True y la red la pone el sistema.
    """
    try:
        import network
    except ImportError:
        return True
    try:
        return bool(network.WLAN(network.STA_IF).isconnected())
    except Exception:
        return False


def resuelve_host(nombre):
    """IPv4 (texto) para un nombre: un literal, o lo que diga getaddrinfo.

    En el ESP32 `socket.getaddrinfo()` pregunta por mDNS a los nombres
    `*.local` (lo hace lwIP): `tarraco-mqtt.local` lo contesta el respondedor
    del portátil (`tools/descubre_broker.py`). Así el broker se busca por
    nombre y no por la IP, que cambia con la red (`pedro`, `dlink`, ...).
    """
    if not nombre:
        return None
    if mqtt_min._es_ipv4(nombre):
        return nombre
    try:
        import socket
        for info in socket.getaddrinfo(nombre, 0):
            if info[0] != socket.AF_INET:
                continue
            direccion = info[4]
            if isinstance(direccion, (tuple, list)):
                # CPython y el puerto esp32: sockaddr = (ip, puerto).
                ip = direccion[0] if direccion else None
            elif isinstance(direccion, (bytes, bytearray)) and len(direccion) >= 8:
                # Puerto unix de MicroPython: sockaddr codificado (familia 2
                # bytes, puerto 2, IPv4 4 bytes en big-endian).
                ip = "%d.%d.%d.%d" % (direccion[4], direccion[5], direccion[6], direccion[7])
            else:
                ip = None
            if ip and mqtt_min._es_ipv4(ip):
                return ip
    except Exception as exc:
        traza("[RED] no se puede resolver %s: %s" % (nombre, exc))
    return None


def sincroniza_reloj(espera=10, hosts=None):
    """Pone en hora el RTC del ESP32 con NTP.

    Sin esto, la placa arranca en 2000-01-01 y mbedtls rechaza el certificado
    del broker con "not yet valid": el certificado se emitió en 2026. En el
    puerto unix de MicroPython no hay `ntptime` y el reloj ya es el del PC, así
    que la falta del módulo no es un error.

    `hosts` es la lista de servidores NTP (config.py: NTP_HOSTS). Se prueba
    primero uno por IP, sin DNS: el DNS del router falla a ratos y con él
    `pool.ntp.org` se queda en OSError y el reloj sin arreglar.
    """
    try:
        import ntptime
    except ImportError:
        traza("[RELOJ] sin ntptime (modo PC); se usa el reloj del sistema")
        return True

    if not hosts:
        hosts = ["192.168.128.90", "pool.ntp.org"]

    # Hay dos generaciones de la API y no coinciden:
    #   - `ntptime.settime()` existe en todas las versiones de MicroPython;
    #   - `ntptime.sntp_sync(host)` y `ntptime.time()` son de las recientes.
    # En la placa (v1.26.1) `sntp_sync` NO existe, así que se prueba primero
    # lo que hay y se cae a `settime()`, que es el camino que funciona.
    tiene_sntp_sync = hasattr(ntptime, "sntp_sync")

    for intento in range(3):
        for host in hosts:
            try:
                if tiene_sntp_sync:
                    ntptime.sntp_sync(host)
                else:
                    ntptime.host = host
                    ntptime.settime()
                anio = time.localtime()[0]
                if anio < 2020:
                    raise OSError("el RTC sigue en %d" % anio)
                traza("[RELOJ] sincronizado con %s: %s" % (host, time.localtime()))
                return True
            except (OSError, AttributeError) as exc:
                traza("[RELOJ] %s falló (intento %d): %s" % (host, intento + 1, exc))
        time.sleep(2)
    # Último recurso: si el RTC ya tenía una fecha plausible, se sigue.
    anio = time.localtime()[0]
    if anio >= 2020:
        traza("[RELOJ] sin NTP, pero el RTC marca %d: se sigue" % anio)
        return True
    traza("[RELOJ] ERROR: el RTC marca %d y no hay NTP. Con TLS el certificado "
          "no se podrá validar." % anio)
    return False


def servidores_ntp(cfg):
    """Servidores NTP a probar: primero la máquina del broker, luego NTP_HOSTS.

    El portátil del broker siempre está en la misma red que la placa y tiene
    la hora bien: con `tools/servidor_ntp.py` corriendo, da la hora aunque la
    red no tenga Internet. Antes solo se probaban `192.168.128.90` (de otra
    red) y `pool.ntp.org`; en `dlink` fallaban los dos, el RTC se quedaba en
    2000 y el handshake TLS no terminaba.
    """
    lista = []
    for host in cfg.get("hosts") or [cfg.get("host")]:
        ip = resuelve_host(host)
        if ip and ip not in lista:
            lista.append(ip)
    for host in cfg.get("ntp") or ["192.168.128.90", "pool.ntp.org"]:
        if host and host not in lista:
            lista.append(host)
    return lista


def config_de_argv(argv=None):
    """config.py primero, argumentos después. Devuelve un diccionario."""
    cfg = dict(CONFIG)
    try:
        import config as local
    except ImportError:
        local = None
    if local is not None:
        for clave in list(cfg):
            nombre = clave.upper()
            if hasattr(local, nombre):
                cfg[clave] = getattr(local, nombre)
        if hasattr(local, "NTP_HOSTS"):
            cfg["ntp"] = local.NTP_HOSTS

    if argv is None:
        # En algunas placas sys.argv no existe: se arranca por import main.
        argv = list(getattr(sys, "argv", []))[1:]
    else:
        argv = list(argv)
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--ayuda", "--help"):
            print(AYUDA)
            raise SystemExit(0)
        if arg == "--sin-tls":
            cfg["tls"] = False
            i += 1
            continue
        if arg.startswith("--") and i + 1 < len(argv):
            nombre = arg[2:].replace("-", "_")
            valor = argv[i + 1]
            if nombre in cfg:
                if nombre in ("puerto", "parking", "pin", "pin_led"):
                    valor = int(valor)
                elif nombre in ("segundos", "tiempo_limite"):
                    valor = float(valor)
                cfg[nombre] = valor
                if nombre == "host":
                    cfg["hosts"] = [valor]
                i += 2
                continue
        traza("[CONFIG] argumento ignorado: %s" % arg)
        i += 1
    # Lista de redes: si config.py trae WIFI_REDES se usa tal cual. Si solo
    # trae las constantes antiguas WIFI_SSID/WIFI_PASS, se monta con esa red.
    if not cfg.get("wifi_redes") and cfg.get("wifi_ssid"):
        cfg["wifi_redes"] = [(cfg["wifi_ssid"], cfg.get("wifi_pass") or "")]
    # Lista de brokers a probar: HOSTS si esta en config.py; si no, el HOST
    # de siempre como unica direccion.
    if cfg.get("hosts"):
        if not isinstance(cfg["hosts"], (list, tuple)):
            cfg["hosts"] = [cfg["hosts"]]
        else:
            cfg["hosts"] = list(cfg["hosts"])
        cfg["host"] = cfg["hosts"][0]
    elif cfg.get("host"):
        cfg["hosts"] = [cfg["host"]]
    else:
        cfg["hosts"] = []
    # Servidores NTP: NTP_HOSTS de config.py; si no esta, la lista de casa.
    if cfg.get("ntp"):
        if not isinstance(cfg["ntp"], (list, tuple)):
            cfg["ntp"] = [cfg["ntp"]]
        else:
            cfg["ntp"] = list(cfg["ntp"])
    return cfg


def tema_obre(parking):
    return "tarraco/barrera/%d/obre" % parking


def candidatos_broker(hosts):
    """Parejas (nombre_para_el_certificado, direccion) a probar, en orden.

    Primero cada nombre tal cual (se resuelve por mDNS o por el DNS del
    router). Si un nombre no resuelve, se prueba con cada IPv4 de HOSTS: el
    socket va a la IP pero el certificado se verifica contra el nombre, que
    es lo que mbedtls acepta seguro. Verificar con una IP literal como
    server_hostname puede dar «CN mismatch» (medido con el MicroPython del PC
    el 21/12/2026). Al final, las IPv4 tal cual, por si el certificado las
    lleva en el SAN.
    """
    nombres = [h for h in hosts if h and not mqtt_min._es_ipv4(h)]
    ips = [h for h in hosts if h and mqtt_min._es_ipv4(h)]
    pares = []
    for nombre in nombres:
        pares.append((nombre, nombre))
    for nombre in nombres:
        for ip in ips:
            pares.append((nombre, ip))
    for ip in ips:
        pares.append((ip, ip))
    return pares


def publica(cliente, parking, sufijo, datos, retain):
    carga = json.dumps(datos)
    cliente.publicar("tarraco/barrera/%d/%s" % (parking, sufijo), carga, qos=1, retain=retain)


def publica_seguro(cliente, parking, sufijo, datos, retain):
    """Publica sin tumbar el bucle si la conexión se cae a mitad.

    Si falla, el estado se volverá a publicar al reconectar; lo que no puede
    pasar es que una excepción de red deje el firmware sin bucle.
    """
    try:
        publica(cliente, parking, sufijo, datos, retain)
        return True
    except mqtt_min.ErrorMQTT as exc:
        traza("[MQTT] fallo al publicar %s: %s" % (sufijo, exc))
        return False


def main(cfg=None):
    cfg = cfg or config_de_argv()
    parking = int(cfg["parking"])

    traza("[ARRANQUE] parking=%d pin=%d segundos=%.1f" % (parking, int(cfg["pin"]), float(cfg["segundos"])))

    if not cfg["contrasena"]:
        traza("[ERROR] falta la contraseña MQTT. Ponla en config.py o con --contrasena.")
        return 2

    inicio = _ahora_ms()
    limite_ms = int(float(cfg.get("tiempo_limite") or 0) * 1000)

    def caducado():
        return limite_ms > 0 and _ms_desde(_ahora_ms(), inicio) >= limite_ms

    # WiFi: al arrancar se insiste hasta conectar. Sin red no se puede hacer
    # nada más; antes se hacía un solo intento y, si fallaba, la placa se
    # quedaba en el REPL hasta que alguien la reseteara.
    while not conecta_wifi(cfg.get("wifi_redes")):
        if caducado():
            traza("[FIN] tiempo de prueba cumplido sin WiFi")
            return 2
        traza("[WIFI] sin red; se vuelve a intentar en 3 s")
        time.sleep(3)

    if cfg["tls"]:
        # El certificado se emitió con fecha real: sin reloj correcto, mbedtls
        # lo declara "not yet valid" y el handshake falla. Se insiste hasta
        # tener hora; en el PC no hay ntptime y devuelve True a la primera.
        while not sincroniza_reloj(hosts=servidores_ntp(cfg)):
            if caducado():
                traza("[FIN] tiempo de prueba cumplido sin reloj")
                return 2
            traza("[RELOJ] sin hora válida; se vuelve a intentar en 3 s")
            time.sleep(3)

    servo = Servo(int(cfg["pin"]))
    barrera = Barrera(servo, parking, float(cfg["segundos"]))
    traza("[SERVO] en posicion cerrada")

    # LED de estado: encendido mientras la barrera está abierta. Al arrancar
    # parpadea tres veces, que es la comprobación de la fase 1 del enunciado
    # sobre la placa de verdad.
    led = None
    if int(cfg.get("pin_led") or 0) > 0:
        led = Led(int(cfg["pin_led"]), bool(cfg.get("led_activo_bajo")))
        led.parpadea(3, 0.2)
        traza("[LED] en GPIO%d, parpadeo de arranque hecho" % int(cfg["pin_led"]))

    cliente = mqtt_min.ClienteMQTT(
        "barrera-%d" % parking,
        cfg["host"],
        int(cfg["puerto"]),
        cfg["usuario"],
        cfg["contrasena"],
        keepalive=30,
        tls=bool(cfg["tls"]),
        ca=cfg["ca"],
        server_hostname=cfg["host"],
    )
    if cfg["tls"]:
        # La CA se carga una sola vez y el contexto se reutiliza en cada
        # reconexión (antes se creaba y se parseaba en cada intento).
        try:
            cliente.prepara_tls()
            traza("[TLS] CA cargada; %s" % mqtt_min.memoria())
        except mqtt_min.ErrorMQTT as exc:
            traza("[TLS] %s (se reintenta al conectar)" % exc)

    # El callback solo cambia el estado. Publicar aquí dentro anidaría la
    # espera del PUBACK con la lectura del mensaje: se publica en el bucle.
    pendiente = [None]
    ultima = [None]
    parking_actual = [parking]

    def al_recibir(tema, carga, _qos, _retain):
        # Acepta órdenes de CUALQUIER parking (tarraco/barrera/<n>/obre): la
        # placa es la única barrera del montaje y en la web es fácil registrar
        # el acceso en otro parking (la app avisa, pero la orden sale). El
        # estado y el evento se publican en el parking de la orden recibida.
        for parte in tema.split("/"):
            if parte.isdigit():
                parking_actual[0] = int(parte)
                break
        try:
            orden = json.loads(carga.decode("utf-8"))
        except (ValueError, UnicodeError):
            traza("[MQTT] orden ilegible, se ignora")
            return
        resultado = barrera.procesar_orden(orden)
        if not resultado.get("ok"):
            traza("[MQTT] orden rechazada: %s" % resultado.get("motivo"))
            return
        if resultado.get("estado") == "abierta":
            ultima[0] = resultado.get("matricula") or ultima[0]
            pendiente[0] = ("abierta", ultima[0])
            traza("[ORDEN] abrir matricula=%s" % (ultima[0] or "?"))
        else:
            pendiente[0] = ("cerrada", ultima[0])
            traza("[ORDEN] cerrar")

    cliente.al_recibir = al_recibir

    def conecta():
        """Conecta al primer broker de `cfg["hosts"]` que conteste.

        Cada nombre se resuelve en el momento (DNS del router o mDNS para los
        *.local). Si la IP del portatil cambia, la siguiente reconexion
        resuelve el mismo nombre a la IP nueva: no hay que tocar config.py.
        El socket va a la IP, pero el certificado se verifica contra el
        nombre (`server_hostname`), que es lo que lleva el SAN del servidor.
        """
        ultimo = None
        for nombre, direccion in candidatos_broker(cfg["hosts"]):
            gc.collect()
            if mqtt_min._es_ipv4(direccion):
                ip = direccion
            else:
                ip = resuelve_host(direccion)
            if not ip:
                traza("[MQTT] no se puede resolver %s" % direccion)
                ultimo = mqtt_min.ErrorMQTT("no se puede resolver %s" % direccion)
                continue
            cliente.host = ip
            cliente.server_hostname = nombre
            try:
                gc.collect()
                traza("[MEM] antes del TLS: %s" % mqtt_min.memoria())
                cliente.conectar(espera=10)
                cliente.suscribir("tarraco/barrera/+/obre", qos=1)
                # El estado se publica enseguida para que la aplicación sepa
                # que la placa está viva. Si el PUBACK no llega, se cierra y
                # se prueba el siguiente broker.
                publica(cliente, parking, "estado", {
                    "barrera": "esp32",
                    "parking": parking,
                    "estado": barrera.estado,
                    "matricula": ultima[0] if barrera.estado == "abierta" else None,
                    "ts": marca_de_tiempo(),
                }, retain=True)
            except mqtt_min.ErrorMQTT as exc:
                cliente.cerrar()
                traza("[MQTT] %s (%s): %s" % (nombre, ip, exc))
                ultimo = exc
                continue
            if nombre == ip:
                traza("[MQTT] conectado a %s:%d como %s" % (ip, int(cfg["puerto"]), cfg["usuario"]))
            else:
                traza("[MQTT] conectado a %s (%s):%d como %s" % (
                    nombre, ip, int(cfg["puerto"]), cfg["usuario"]))
            traza("[MQTT] suscrito a tarraco/barrera/+/obre")
            traza("[MQTT] estado publicado: %s" % barrera.estado)
            return
        raise mqtt_min.ErrorMQTT("ningun broker responde (%s)" % ultimo)

    def atiende_servo():
        """Cierra el servo si toca y actualiza el LED; deja el aviso en `pendiente`."""
        cerrada = barrera.comprobar_cierre()
        if cerrada:
            pendiente[0] = ("cerrada", ultima[0])
        if led is not None:
            if barrera.estado == "abierta":
                led.encender()
            else:
                led.apagar()
        return cerrada

    # El bucle no se rinde al primer fallo: si el WiFi o el broker se caen, se
    # reintenta cada 3 s. Antes el único reintento estaba dentro del `except`;
    # si ese intento fallaba, `cliente.conectado` quedaba en False, `bucle()`
    # volvía sin hacer nada y la placa se quedaba desconectada hasta el
    # siguiente reset.
    REINTENTO_MS = 3000
    proximo_intento = _ahora_ms()
    conectado_alguna_vez = False

    try:
        while True:
            if cliente.conectado:
                try:
                    cliente.bucle(0.2)
                except mqtt_min.ErrorMQTT as exc:
                    traza("[MQTT] conexion perdida: %s" % exc)
                    cliente.cerrar()
                    proximo_intento = _ahora_ms() + REINTENTO_MS
            elif _ms_desde(_ahora_ms(), proximo_intento) >= 0:
                if not wifi_conectado():
                    traza("[WIFI] red caida; reconectando...")
                    conecta_wifi(cfg.get("wifi_redes"), al_paso=atiende_servo)
                if wifi_conectado():
                    try:
                        conecta()
                        conectado_alguna_vez = True
                    except mqtt_min.ErrorMQTT as exc:
                        traza("[MQTT] reintento fallido: %s" % exc)
                        proximo_intento = _ahora_ms() + REINTENTO_MS
                else:
                    proximo_intento = _ahora_ms() + REINTENTO_MS
            else:
                time.sleep(0.2)

            # La barrera se cierra a su hora aunque esta vuelta se haya pasado
            # esperando la red.
            atiende_servo()

            if pendiente[0] is not None and cliente.conectado:
                estado, matricula = pendiente[0]
                pendiente[0] = None
                destino = parking_actual[0]
                if publica_seguro(cliente, destino, "estado", {
                    "barrera": "esp32",
                    "parking": destino,
                    "estado": estado,
                    "matricula": matricula,
                    "ts": marca_de_tiempo(),
                }, retain=True):
                    traza("[MQTT] estado publicado: %s" % estado)
                publica_seguro(cliente, destino, "evento", {
                    "barrera": "esp32",
                    "parking": destino,
                    "evento": estado,
                    "matricula": matricula,
                    "ts": marca_de_tiempo(),
                }, retain=False)
                if estado == "abierta":
                    traza("[BARRERA] abierta matricula=%s" % (matricula or "?"))
                else:
                    traza("[BARRERA] cerrada")

            if caducado():
                traza("[FIN] tiempo de prueba cumplido")
                break
    finally:
        cliente.desconectar()
        servo.suelta()
    # Si había tiempo límite y nunca se llegó a conectar (p. ej. TLS con una
    # CA ajena), el código de salida es de error para que las pruebas lo vean.
    return 0 if conectado_alguna_vez else 2


if __name__ == "__main__":
    raise SystemExit(main())
