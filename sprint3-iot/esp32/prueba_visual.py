# prueba_visual.py · prueba lenta de servo y LED, para mirar la placa
#
# Hace tres fases, cada una con su mensaje por consola:
#   1. El LED parpadea seis veces, despacio.
#   2. El servo va de 0 a 90 y vuelve, tres veces.
#   3. El LED parpadea otra vez, para confirmar que sigue siendo el mismo.
#
# Sirve para separar dos cosas que se confunden: si el LED que se ve es el de
# alimentación (no parpadea nunca) o el de GPIO2 (parpadea con este programa).
#
# USO
#   mpremote connect /dev/ttyUSB0 run esp32/prueba_visual.py
#
# Antes hay que quitar el main.py de la placa, o el REPL no queda libre.
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import time

from machine import Pin, PWM

PIN_SERVO = 13
PIN_LED = 2

# 50 Hz y pulsos de 0,5 a 2,5 ms: el mismo cálculo que usa el firmware.
PULSO_MIN_NS = 500_000
PULSO_MAX_NS = 2_500_000


def angulo_a_pulso(angulo):
    return PULSO_MIN_NS + (PULSO_MAX_NS - PULSO_MIN_NS) * angulo // 180


led = Pin(PIN_LED, Pin.OUT)
servo = PWM(Pin(PIN_SERVO), freq=50)

print("")
print("=" * 46)
print(" PRUEBA VISUAL · servo GPIO%d y LED GPIO%d" % (PIN_SERVO, PIN_LED))
print("=" * 46)
print("Preparate. Empieza en 3 segundos.")
time.sleep(3)

# --- Fase 1: LED -----------------------------------------------------------
print("")
print(">>> FASE 1: LED. Seis parpadeos de 1,5 s.")
for i in range(6):
    led.value(1)
    print("    %d  LED ENCENDIDO" % (i + 1))
    time.sleep(1.5)
    led.value(0)
    print("    %d  led apagado" % (i + 1))
    time.sleep(1.5)

time.sleep(2)

# --- Fase 2: servo ---------------------------------------------------------
print("")
print(">>> FASE 2: SERVO. Tres veces 0 -> 90 -> 0.")
servo.duty_ns(angulo_a_pulso(0))
time.sleep(1)
for i in range(3):
    print("    %d  ABRIENDO a 90 grados" % (i + 1))
    servo.duty_ns(angulo_a_pulso(90))
    time.sleep(3)
    print("    %d  CERRANDO a 0 grados" % (i + 1))
    servo.duty_ns(angulo_a_pulso(0))
    time.sleep(3)

time.sleep(2)

# --- Fase 3: LED otra vez --------------------------------------------------
print("")
print(">>> FASE 3: LED otra vez, seis parpadeos. Si ahora no parpadea, el de")
print("    la fase 1 era otro (o el de esta placa es el de alimentacion).")
for i in range(6):
    led.value(1)
    print("    %d  LED ENCENDIDO" % (i + 1))
    time.sleep(1.5)
    led.value(0)
    print("    %d  led apagado" % (i + 1))
    time.sleep(1.5)

# Dejar el servo suelto: sin pulso no zumba ni se calienta.
servo.deinit()
led.value(0)
print("")
print("FIN DE LA PRUEBA")
