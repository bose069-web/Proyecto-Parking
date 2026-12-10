#!/usr/bin/env python3
# prueba_led_en_pc.py · ejecuta la comprobación del LED sin placa
#
# Instala el machine falso, importa prueba_led.py tal cual y comprueba la
# secuencia de niveles. Lo que NO demuestra: que el LED se encienda de verdad.
#
# USO
#   python3 prueba_led_en_pc.py
#   micropython prueba_led_en_pc.py
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import sys

import machine_falso

machine_falso.instala()
machine_falso.reinicia()

import prueba_led  # noqa: E402

fallos = []


def comprueba(nombre, obtenido, esperado):
    if obtenido != esperado:
        fallos.append("%s: %r != %r" % (nombre, obtenido, esperado))
        print("  FALLO  %s: %r != %r" % (nombre, obtenido, esperado))
    else:
        print("  ok     %s: %r" % (nombre, obtenido))


print("== Comprobación del LED, con un Pin falso ==")
led = machine_falso.Pin(prueba_led.LED_POR_DEFECTO, machine_falso.Pin.OUT)
prueba_led.parpadea(led, veces=3, pausa=0)

comprueba("tres encendidos y tres apagados", machine_falso.Pin.historial,
          [(2, 1), (2, 0), (2, 1), (2, 0), (2, 1), (2, 0)])
comprueba("el LED queda apagado", led.value(), 0)

print("\n== Resumen ==")
if fallos:
    print("%d fallos" % len(fallos))
    sys.exit(1)
print("Secuencia correcta. El encendido físico necesita la placa.")
sys.exit(0)
