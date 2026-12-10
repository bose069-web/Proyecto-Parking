# machine_falso.py · un `machine` de mentira para probar el firmware en el PC
#
# El puerto unix de MicroPython no tiene machine.PWM ni machine.Pin (no puede
# generar pulsos). Este módulo se mete en sys.modules["machine"] antes de
# importar `barrera.py`, y así el MISMO firmware corre en el PC apuntando los
# pulsos en lugar de generarlos.
#
# No es firmware: es utillaje de laboratorio. En la placa no se copia.
#
# USO
#   import machine_falso
#   machine_falso.instala()             # opcional: eco=False
#   import barrera                      # ya ve el machine falso
#   print(machine_falso.PWM.ultimo)     # 500000 = 0 grados
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import sys


class Pin:
    """Pin de mentira: guarda el número y apunta los cambios de nivel."""

    IN = 0
    OUT = 1
    historial = []

    def __init__(self, numero, modo=None, *args, **kwargs):
        self.numero = numero
        self.modo = modo
        self.nivel = 0

    def on(self):
        self.nivel = 1
        Pin.historial.append((self.numero, 1))

    def off(self):
        self.nivel = 0
        Pin.historial.append((self.numero, 0))

    def value(self, nivel=None):
        if nivel is None:
            return self.nivel
        self.nivel = 1 if nivel else 0
        Pin.historial.append((self.numero, self.nivel))


class PWM:
    """PWM de mentira: apunta cada pulso en vez de generarlo."""

    ultimo = None
    historial = []
    eco = False

    def __init__(self, pin, freq=50, duty=0, **kwargs):
        self.pin = pin
        self.freq = freq
        self.pulsos = []

    def duty_ns(self, ns):
        PWM.ultimo = ns
        PWM.historial.append(ns)
        self.pulsos.append(ns)
        if PWM.eco:
            print("[PWM] duty_ns=%d" % ns)

    def duty(self, valor):
        # El firmware usa duty_ns; se deja por si alguna prueba usa duty.
        self.duty_ns(valor)

    def deinit(self):
        pass


class _MachineFalso:
    Pin = Pin
    PWM = PWM


def instala(eco=False):
    """Mete el módulo falso en sys.modules. Devuelve el propio módulo."""
    PWM.eco = eco
    modulo = _MachineFalso()
    sys.modules["machine"] = modulo
    return modulo


def reinicia():
    """Borra el historial entre pruebas."""
    PWM.ultimo = None
    PWM.historial = []
    Pin.historial = []
