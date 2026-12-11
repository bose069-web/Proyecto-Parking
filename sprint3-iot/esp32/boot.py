# boot.py · arranque mínimo de la placa · Sprint 3 (IOT)
#
# QUÉ HACE Y QUÉ NO
# Este fichero se ejecuta antes de main.py, en cada arranque. No conecta el
# WiFi, no arranca la barrera y no se queda en bucle: solo deja el diagnóstico
# en la consola y devuelve el control. No bloquea el REPL; es `main.py` el que
# decide si arranca la barrera o no.
#
# Lo que imprime sirve para tres cosas:
#   - saber qué firmware lleva la placa (1.26.1, 1.29.0, ...);
#   - saber por qué se ha reiniciado (PWRON_RESET, WDT_RESET, ...);
#   - ver la lista de ficheros de la raíz, que es la que enseña Viper IDE.
#
# Si el firmware no trae `machine` (por ejemplo, el puerto unix de MicroPython
# o CPython en el PC), lo dice y sigue: este fichero nunca puede impedir que
# la placa arranque.
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import gc
import os
import sys

gc.collect()


def _version():
    try:
        v = sys.implementation.version
        return "%d.%d.%d" % (v[0], v[1], v[2])
    except Exception:
        return "desconocida"


def _causa_reset():
    try:
        import machine
    except ImportError:
        return "sin machine (modo PC)"

    # Los valores numéricos cambian entre puertos y versiones. En vez de
    # escribirlos a mano, se leen las constantes que traiga este firmware.
    nombres = {}
    for nombre in ("PWRON_RESET", "HARD_RESET", "WDT_RESET",
                   "DEEPSLEEP_RESET", "SOFT_RESET", "BROWN_OUT_RESET"):
        valor = getattr(machine, nombre, None)
        if valor is not None:
            nombres[valor] = nombre

    try:
        causa = machine.reset_cause()
    except Exception:
        # Este fichero es diagnóstico: si el puerto no implementa
        # reset_cause(), se dice y se sigue. Nunca debe impedir el arranque.
        return "desconocida"
    return nombres.get(causa, str(causa))


def _ficheros():
    try:
        return ", ".join(os.listdir())
    except Exception as exc:
        return "no se puede listar /: %s" % exc


print("")
print("[BOOT] MicroPython %s" % _version())
print("[BOOT] reinicio: %s" % _causa_reset())
print("[BOOT] ficheros en /: %s" % _ficheros())
print("[BOOT] main.py decide si arranca la barrera.")
