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
#   WIFI_SSID = "mi-red"
#   WIFI_PASS = "la-clave-del-wifi"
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

import json
import sys
import time

import mqtt_min
from barrera import Barrera, Led, Servo

# Valores de arranque. Los de verdad se ponen en config.py o por argumentos.
CONFIG = {
    "wifi_ssid": None,
    "wifi_pass": None,
    "host": "192.168.1.50",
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


def conecta_wifi(ssid, clave, espera=15):
    """Conecta el WiFi si hay ssid. En el PC no hay módulo network y se salta."""
    if not ssid:
        traza("[WIFI] sin ssid: se supone que ya hay red (modo PC)")
        return True
    try:
        import network
    except ImportError:
        traza("[WIFI] este MicroPython no tiene network; se sigue sin WiFi")
        return False

    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        traza("[WIFI] conectando a %s..." % ssid)
        wlan.connect(ssid, clave)
    for _ in range(espera * 2):
        if wlan.isconnected():
            traza("[WIFI] conectado: %s" % (wlan.ifconfig()[0],))
            return True
        time.sleep(0.5)
    traza("[WIFI] no se ha conectado en %d s" % espera)
    return False


def sincroniza_reloj(espera=10):
    """Pone en hora el RTC del ESP32 con NTP.

    Sin esto, la placa arranca en 2000-01-01 y mbedtls rechaza el certificado
    del broker con "not yet valid": el certificado se emitió en 2026. En el
    puerto unix de MicroPython no hay `ntptime` y el reloj ya es el del PC, así
    que la falta del módulo no es un error.
    """
    try:
        import ntptime
    except ImportError:
        traza("[RELOJ] sin ntptime (modo PC); se usa el reloj del sistema")
        return True

    # Hay dos generaciones de la API y no coinciden:
    #   - `ntptime.settime()` existe en todas las versiones de MicroPython;
    #   - `ntptime.sntp_sync(host)` y `ntptime.time()` son de las recientes.
    # En la placa (v1.26.1) `sntp_sync` NO existe, así que se prueba primero
    # lo que hay y se cae a `settime()`, que es el camino que funciona.
    tiene_sntp_sync = hasattr(ntptime, "sntp_sync")

    for intento in range(3):
        try:
            if tiene_sntp_sync:
                ntptime.sntp_sync("pool.ntp.org")
            else:
                ntptime.host = "pool.ntp.org"
                ntptime.settime()
            anio = time.localtime()[0]
            if anio < 2020:
                raise OSError("el RTC sigue en %d" % anio)
            traza("[RELOJ] sincronizado: %s" % (time.localtime(),))
            return True
        except (OSError, AttributeError) as exc:
            traza("[RELOJ] intento %d fallido: %s" % (intento + 1, exc))
            time.sleep(2)
    # Último recurso: si el RTC ya tenía una fecha plausible, se sigue.
    anio = time.localtime()[0]
    if anio >= 2020:
        traza("[RELOJ] sin NTP, pero el RTC marca %d: se sigue" % anio)
        return True
    traza("[RELOJ] ERROR: el RTC marca %d y no hay NTP. Con TLS el certificado "
          "no se podrá validar." % anio)
    return False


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
                i += 2
                continue
        traza("[CONFIG] argumento ignorado: %s" % arg)
        i += 1
    return cfg


def tema_obre(parking):
    return "tarraco/barrera/%d/obre" % parking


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

    conecta_wifi(cfg["wifi_ssid"], cfg["wifi_pass"])

    if cfg["tls"]:
        # El certificado se emitió con fecha real: sin reloj correcto, mbedtls
        # lo declara "not yet valid" y el handshake falla.
        sincroniza_reloj()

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
    )

    # El callback solo cambia el estado. Publicar aquí dentro anidaría la
    # espera del PUBACK con la lectura del mensaje: se publica en el bucle.
    pendiente = [None]
    ultima = [None]

    def al_recibir(_tema, carga, _qos, _retain):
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
        cliente.conectar(espera=10)
        cliente.suscribir(tema_obre(parking), qos=1)
        traza("[MQTT] conectado a %s:%d como %s" % (cfg["host"], int(cfg["puerto"]), cfg["usuario"]))
        traza("[MQTT] suscrito a %s" % tema_obre(parking))
        publica(cliente, parking, "estado", {
            "barrera": "esp32",
            "parking": parking,
            "estado": barrera.estado,
            "matricula": ultima[0] if barrera.estado == "abierta" else None,
            "ts": marca_de_tiempo(),
        }, retain=True)
        traza("[MQTT] estado publicado: %s" % barrera.estado)

    try:
        conecta()
    except mqtt_min.ErrorMQTT as exc:
        traza("[ERROR] %s" % exc)
        return 2

    inicio = time.time()
    proximo_intento = 0.0
    try:
        while True:
            try:
                cliente.bucle(0.2)
            except mqtt_min.ErrorMQTT as exc:
                traza("[MQTT] conexion perdida: %s" % exc)
                if time.time() >= proximo_intento:
                    proximo_intento = time.time() + 3.0
                    try:
                        conecta()
                    except mqtt_min.ErrorMQTT as segundo:
                        traza("[MQTT] reintento fallido: %s" % segundo)

            if pendiente[0] is not None and cliente.conectado:
                estado, matricula = pendiente[0]
                pendiente[0] = None
                if publica_seguro(cliente, parking, "estado", {
                    "barrera": "esp32",
                    "parking": parking,
                    "estado": estado,
                    "matricula": matricula,
                    "ts": marca_de_tiempo(),
                }, retain=True):
                    traza("[MQTT] estado publicado: %s" % estado)
                publica_seguro(cliente, parking, "evento", {
                    "barrera": "esp32",
                    "parking": parking,
                    "evento": estado,
                    "matricula": matricula,
                    "ts": marca_de_tiempo(),
                }, retain=False)
                if estado == "abierta":
                    traza("[BARRERA] abierta matricula=%s" % (matricula or "?"))
                else:
                    traza("[BARRERA] cerrada")

            if led is not None:
                if barrera.estado == "abierta":
                    led.encender()
                else:
                    led.apagar()

            cerrada = barrera.comprobar_cierre()
            if cerrada and cliente.conectado:
                if publica_seguro(cliente, parking, "estado", {
                    "barrera": "esp32",
                    "parking": parking,
                    "estado": "cerrada",
                    "matricula": ultima[0],
                    "ts": marca_de_tiempo(),
                }, retain=True):
                    traza("[MQTT] estado publicado: cerrada")
                publica_seguro(cliente, parking, "evento", {
                    "barrera": "esp32",
                    "parking": parking,
                    "evento": "cerrada",
                    "matricula": ultima[0],
                    "ts": marca_de_tiempo(),
                }, retain=False)
                traza("[BARRERA] cerrada")

            if cfg["tiempo_limite"] and time.time() - inicio >= float(cfg["tiempo_limite"]):
                traza("[FIN] tiempo de prueba cumplido")
                break
    finally:
        cliente.desconectar()
        servo.suelta()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
