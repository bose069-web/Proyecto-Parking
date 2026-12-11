# prueba_led_patron.py · prueba de LED con un patrón que se distingue de lejos
#
# Pensada para mirar la placa sin dudar de lo que se está viendo:
#
#   1. TRES destellos LENTOS   (1 s encendido, 1 s apagado)
#   2. pausa de 3 s
#   3. TRES destellos RÁPIDOS  (0,15 s encendido, 0,15 s apagado)
#   4. pausa de 3 s
#   5. UN encendido LARGO      (5 s encendido, y se apaga)
#
# Si se ve ese patrón, el LED está gobernado por el programa. Si el LED no
# cambia nunca, es el de alimentación.
#
# USO
#   mpremote connect /dev/ttyUSB0 exec "import os; os.remove('main.py')"
#   mpremote connect /dev/ttyUSB0 run esp32/prueba_led_patron.py
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import time

from machine import Pin

PIN_LED = 2

led = Pin(PIN_LED, Pin.OUT)
led.value(0)

print("")
print("================================")
print(" PRUEBA DE LED · GPIO%d" % PIN_LED)
print("================================")
print("Patron: 3 lentos, pausa, 3 rapidos, pausa, 1 largo.")
print("Empieza en 5 segundos. No apartes la vista.")
time.sleep(5)

# --- 1. Tres destellos lentos ---------------------------------------------
print(">>> 1/3  TRES LENTOS")
for i in range(3):
    led.value(1)
    print("    lento %d  ENCENDIDO" % (i + 1))
    time.sleep(1.0)
    led.value(0)
    print("    lento %d  apagado" % (i + 1))
    time.sleep(1.0)

print("    ...pausa de 3 s...")
time.sleep(3)

# --- 2. Tres destellos rápidos -------------------------------------------
print(">>> 2/3  TRES RAPIDOS")
for i in range(3):
    led.value(1)
    time.sleep(0.15)
    led.value(0)
    time.sleep(0.15)
    print("    rapido %d hecho" % (i + 1))

print("    ...pausa de 3 s...")
time.sleep(3)

# --- 3. Un encendido largo ------------------------------------------------
print(">>> 3/3  UN ENCENDIDO LARGO DE 5 SEGUNDOS")
led.value(1)
time.sleep(5)
led.value(0)
print("    apagado")

print("")
print("FIN. El LED queda apagado.")
