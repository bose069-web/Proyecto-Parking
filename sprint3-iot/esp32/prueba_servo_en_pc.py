#!/usr/bin/env python3
# prueba_servo_en_pc.py · ejecuta la comprobación del servo sin placa
#
# Instala el machine falso, importa prueba_servo.py tal cual y comprueba la
# secuencia de pulsos (0° -> 90° -> 0°). Lo que NO demuestra: que el servo
# gire de verdad; eso necesita la placa y la alimentación de 5V.
#
# USO
#   python3 prueba_servo_en_pc.py
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import sys

import machine_falso

machine_falso.instala()
machine_falso.reinicia()

import prueba_servo  # noqa: E402

fallos = []


def comprueba(nombre, obtenido, esperado):
    if obtenido != esperado:
        fallos.append("%s: %r != %r" % (nombre, obtenido, esperado))
        print("  FALLO  %s: %r != %r" % (nombre, obtenido, esperado))
    else:
        print("  ok     %s: %r" % (nombre, obtenido))


print("== Comprobación del servo, con un PWM falso ==")
pwm = prueba_servo.crea_pwm(13)
prueba_servo.barrido(pwm, veces=2, pausa=0)

esperado = [
    prueba_servo.angulo_a_pulso(0),   # crea_pwm deja el servo en 0°
    prueba_servo.angulo_a_pulso(90),
    prueba_servo.angulo_a_pulso(0),
    prueba_servo.angulo_a_pulso(90),
    prueba_servo.angulo_a_pulso(0),
]
comprueba("pulsos de dos barridos (0°, 90°, 0°, 90°, 0°)",
          list(machine_falso.PWM.historial), esperado)
comprueba("90 grados son 1,5 ms", prueba_servo.angulo_a_pulso(90), 1_500_000)
comprueba("0 grados son 0,5 ms", prueba_servo.angulo_a_pulso(0), 500_000)
comprueba("el PWM va a 50 Hz", pwm.freq, 50)

print("\n== Resumen ==")
if fallos:
    print("%d fallos" % len(fallos))
    sys.exit(1)
print("Secuencia correcta. El giro físico necesita la placa.")
sys.exit(0)
