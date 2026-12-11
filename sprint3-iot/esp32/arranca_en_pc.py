# arranca_en_pc.py · lanzador de laboratorio del firmware de la barrera
#
# En la placa, `cliente_barrera.py` se arranca solo (main.py). En el PC hace
# falta instalar antes el `machine` falso, porque el puerto unix de
# MicroPython no tiene PWM. Eso es lo único que hace este fichero.
#
# No es firmware: en la placa no se copia.
#
# USO (desde la carpeta sprint3-IOT)
#   micropython esp32/arranca_en_pc.py --host 127.0.0.1 --puerto 1883 \
#       --usuario barrera-sim --contrasena ... --sin-tls --tiempo-limite 8
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import sys

try:
    # En CPython, al escribir por una tubería la salida se queda en el búfer y
    # la prueba no vería nada hasta el final. En MicroPython no existe este
    # método y no hace falta: ya escribe línea a línea.
    sys.stdout.reconfigure(line_buffering=True)
except (AttributeError, ValueError):
    pass

BASE = __file__
# `__file__` puede venir con separadores de Windows (\\) o de POSIX (/).
# Se normaliza a / para que el mismo lanzador sirva en el portátil de clase
# (Linux) y en el PC de casa (Windows). Sin esto, en Windows BASE quedaba en
# "." y no se encontraban ni machine_falso ni mqtt_min.
BASE = BASE.replace("\\", "/")
if "/" in BASE:
    BASE = BASE.rsplit("/", 1)[0]
else:
    BASE = "."

sys.path.insert(0, BASE)
sys.path.insert(0, BASE + "/../mqtt")

import machine_falso  # noqa: E402

machine_falso.instala(eco=True)

import cliente_barrera  # noqa: E402

raise SystemExit(cliente_barrera.main())
