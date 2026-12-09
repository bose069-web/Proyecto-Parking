# prueba_en_pc.py · ejecuta el firmware del ESP32 en el PC, sin placa
#
# POR QUÉ EXISTE
# El 9/12/2026 se comprobó que en este PC hay MicroPython (v1.22.1, puerto unix)
# pero no hay placa. El puerto unix NO tiene machine.PWM ni machine.Pin: es un
# POSIX y no puede mover un servo. Lo que sí puede es ejecutar la MISMA clase
# que va a la placa si le damos un PWM falso.
#
# Este guion hace tres cosas:
#   1. Mete un módulo `machine` falso en sys.modules, que cuenta los pulsos en
#      lugar de mover nada.
#   2. Importa `barrera.py` tal cual, sin tocar una línea del firmware.
#   3. Le pasa una secuencia de órdenes y comprueba que el estado y los ángulos
#      son los que toca. Si algo falla, sale con código 1.
#
# USO
#   python3 prueba_en_pc.py          # en CPython o en MicroPython, da igual
#
# Lo que este guion NO demuestra: que el servo gire de verdad. Eso necesita la
# placa, la fuente de alimentación y el pin correcto.

import json
import sys

# --- 1. El machine falso -----------------------------------------------------

class _Pin:
    def __init__(self, numero, *a, **k):
        self.numero = numero


class _PWM:
    """Apunta cada pulso en lugar de generarlo."""

    ultimo = None
    historial = []

    def __init__(self, pin, freq=50, duty=0, **k):
        self.pin = pin
        self.freq = freq
        self.pulsos = []

    def duty_ns(self, ns):
        _PWM.ultimo = ns
        _PWM.historial.append(ns)
        self.pulsos.append(ns)

    def deinit(self):
        pass


# Sin `types`: MicroPython no lo trae, y este guion tiene que correr en los dos.
class _MachineFalso:
    Pin = _Pin
    PWM = _PWM


sys.modules["machine"] = _MachineFalso()

# --- 2. El firmware de verdad ------------------------------------------------

import barrera as B  # noqa: E402  (importa DESPUÉS de inyectar machine)

# --- 3. La batería de comprobaciones -----------------------------------------

fallos = []


def comprueba(nombre, obtenido, esperado):
    if obtenido != esperado:
        fallos.append(f"{nombre}: se esperaba {esperado!r} y salió {obtenido!r}")
        print(f"  FALLO  {nombre}: {obtenido!r} != {esperado!r}")
    else:
        print(f"  ok     {nombre}: {obtenido!r}")


def pulso_de(angulo):
    """El pulso que le toca a un ángulo, con la misma regla que el firmware."""
    return 500_000 + (2_500_000 - 500_000) * angulo // 180


print("== El firmware del ESP32, corriendo en el PC ==")
print("PWM falso instalado: los pulsos se apuntan, no se generan.")

servo = B.Servo(pin=13)
barrera = B.Barrera(servo, parking=1, segundos_abierta=1)

print("\n-- Estado inicial --")
comprueba("arranca cerrada", barrera.estado, "cerrada")
comprueba("el servo está a 0 grados", servo.angulo, 0)
comprueba("pulso de 0 grados", _PWM.ultimo, pulso_de(0))

print("\n-- Una orden de abrir --")
r = barrera.procesar_orden({"accion": "abrir", "matricula": "4821kjm"})
comprueba("la orden se acepta", r["ok"], True)
comprueba("estado abierta", r["estado"], "abierta")
comprueba("la matrícula se normaliza", r["matricula"], "4821KJM")
comprueba("el servo va a 90 grados", servo.angulo, 90)
comprueba("pulso de 90 grados", _PWM.ultimo, pulso_de(90))

print("\n-- Abrir otra vez mientras ya está abierta --")
r = barrera.procesar_orden({"accion": "abrir", "matricula": "1234BBB"})
comprueba("no se mueve otra vez", r.get("nota"), "ya estaba abierta")
comprueba("el servo sigue a 90", servo.angulo, 90)

print("\n-- Órdenes que se tienen que rechazar --")
for carga, motivo in [
    ({"accion": "abrir"}, "falta la matrícula"),
    ({"accion": "explotar"}, "acción desconocida: 'explotar'"),
    ("no soy un objeto", "la orden no es un objeto JSON"),
]:
    r = barrera.procesar_orden(carga)
    comprueba(f"rechaza {carga!r}", r["ok"], False)
    comprueba(f"  motivo", r["motivo"], motivo)

comprueba("y el servo no se ha movido", servo.angulo, 90)

print("\n-- El cierre automático --")
comprueba("todavía no toca cerrar", barrera.comprobar_cierre(), None)
import time
time.sleep(1.1)
r = barrera.comprobar_cierre()
comprueba("cierra al cumplirse el tiempo", r["estado"] if r else None, "cerrada")
comprueba("el servo vuelve a 0", servo.angulo, 0)
comprueba("la matrícula se borra", barrera.matricula, None)

print("\n-- El JSON de estado que se publica --")
e = barrera.estado_json()
print("  ", json.dumps(e))
comprueba("lleva el parking", e["parking"], 1)
comprueba("lleva el estado", e["estado"], "cerrada")

print("\n== Resumen ==")
if fallos:
    print(f"{len(fallos)} comprobaciones fallidas:")
    for f in fallos:
        print("  -", f)
    sys.exit(1)
print("Todas las comprobaciones han pasado. La lógica del firmware es correcta;")
print("lo que no se ha probado es el giro real del servo, que necesita la placa.")
sys.exit(0)
