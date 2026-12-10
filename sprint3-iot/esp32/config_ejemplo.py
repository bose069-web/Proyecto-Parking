# config_ejemplo.py · plantilla de configuración del ESP32
#
# Copiar a `config.py` y rellenar con los valores reales:
#
#   cp config_ejemplo.py config.py
#
# `config.py` está en el .gitignore y NO se sube al repositorio: lleva la
# contraseña del WiFi y la del broker. En la placa se copia por separado,
# junto a `barrera.py`, `mqtt_min.py`, `cliente_barrera.py` y `ca.crt`.
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

# --- WiFi -------------------------------------------------------------------
WIFI_SSID = "NOMBRE-DE-LA-RED"
WIFI_PASS = "CLAVE-DEL-WIFI"

# --- Broker MQTT ------------------------------------------------------------
# En el despliegue del Sprint 2, el broker corre en la VM y publica el 8883.
HOST = "192.168.98.16"
PUERTO = 8883
USUARIO = "barrera-sim"
CONTRASENA = "LA-CONTRASENA-QUE-DIJO-crea-credencials.sh"

# TLS obligatorio: el certificado del servidor se verifica con esta CA.
TLS = True
CA = "ca.crt"

# --- Barrera ----------------------------------------------------------------
PARKING = 1
PIN_SERVO = 13
SEGUNDOS_ABIERTA = 5

# 0 = sin límite (lo normal en la placa). En el PC se pone un número para que
# las pruebas terminen solas.
TIEMPO_LIMITE = 0
