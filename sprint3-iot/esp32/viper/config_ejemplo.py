# config_ejemplo.py · plantilla de configuración del ESP32
#
# Copiar a `config.py` y rellenar con los valores reales:
#
#   cp config_ejemplo.py config.py
#
# `config.py` está en el .gitignore y NO se sube al repositorio: lleva la
# contraseña del WiFi y la del broker. En la placa se copia por separado,
# junto a `barrera.py`, `mqtt_min.py`, `cliente_barrera.py`, `ca.crt`,
# `boot.py` y `main.py`.
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

# --- WiFi -------------------------------------------------------------------
# Redes a las que se puede conectar la placa, en orden de preferencia. Al
# arrancar se prueban todas: primero las que el escáner ve ahora mismo. El
# ESP32 solo entiende 2,4 GHz: si el AP va a 5 GHz no lo verá.
#
# La versión anterior de config.py traía WIFI_SSID y WIFI_PASS; si solo están
# esas dos, el firmware las usa como una única red (sigue funcionando).
WIFI_REDES = [
    ("NOMBRE-DE-LA-RED", "CLAVE-DEL-WIFI"),
    ("OTRA-RED", "CLAVE-DE-LA-OTRA-RED"),
]

# --- Broker MQTT ------------------------------------------------------------
# El broker se llama por NOMBRE, no por IP: la IP del portátil cambia con la
# red (pedro, dlink, ...) y el nombre no. `tarraco-mqtt.local` lo contesta el
# respondedor mDNS del portátil (tools/descubre_broker.py); si no está, el
# firmware pasa al siguiente de HOSTS (una IP de respaldo). El certificado
# del servidor lleva ese nombre en el SAN y se verifica contra él.
HOST = "tarraco-mqtt.local"
HOSTS = ["tarraco-mqtt.local", "192.168.98.55"]
# Servidores NTP a probar, en orden. El primero por IP no necesita DNS.
NTP_HOSTS = ["192.168.128.90", "pool.ntp.org"]
PUERTO = 8883
USUARIO = "barrera-sim"
CONTRASENA = "LA-CONTRASENA-QUE-DIJO-crea-credencials.sh"

# TLS obligatorio: el certificado del servidor se verifica con esta CA.
TLS = True
CA = "ca.crt"

# --- Barrera ----------------------------------------------------------------
PARKING = 1
# GPIO13 (serigrafía IO13). Cualquier GPIO normal vale para PWM; NO valen IO34,
# IO35, IO36 ni IO39 (solo entrada), ni IO0/IO2/IO12/IO15 (arranque).
PIN_SERVO = 13
SEGUNDOS_ABIERTA = 5
# LED de estado: se enciende mientras la barrera está abierta. GPIO2 es el LED
# azul integrado de la DevKit; si el tuyo va al revés, LED_ACTIVO_BAJO = True.
# Pon PIN_LED = 0 para no usar LED.
PIN_LED = 2
LED_ACTIVO_BAJO = False

# 0 = sin límite (lo normal en la placa). En el PC se pone un número para que
# las pruebas terminen solas.
TIEMPO_LIMITE = 0

# --- Arranque ---------------------------------------------------------------
# False = al enchufar la placa, main.py NO arranca la barrera: el REPL y el
# explorador de ficheros de Viper IDE quedan libres. Es lo que se quiere
# mientras se revisa el proyecto en clase.
# True = arranca sola al dar corriente, como en la demo y el vídeo.
AUTARRANQUE = False
