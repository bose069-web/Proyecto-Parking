# prueba_servo.py · comprobación de la fase 2: abrir y cerrar la barrera
#
# Mueve el servo de la barrera (SG90 en GPIO13) de 0° a 90° y vuelve a 0°,
# con el mismo cálculo de pulso que usa el firmware (50 Hz, 0,5 a 2,5 ms).
# Es la prueba del servo que acompaña a prueba_led.py, para hacerla a mano
# desde el REPL de Viper IDE antes de arrancar el firmware completo.
#
# CABLEADO (SG90, 3 hilos)
#   marrón  -> GND
#   rojo    -> V5 / 5V   (alimentación)
#   amarillo/naranja -> IO13 / GPIO13   (señal PWM)
#
# USO EN LA PLACA
#   Copiar este fichero a la placa y ejecutarlo desde el REPL de Viper IDE:
#       import prueba_servo; prueba_servo.main()
#   Se mueve sin parar hasta Ctrl-C; al parar suelta el PWM (el servo deja de
#   zumbar). Para una sola pasada:
#       prueba_servo.barrido(prueba_servo.crea_pwm(), veces=1)
#
# USO EN EL PC (sin placa): lo ejecuta prueba_servo_en_pc.py con un PWM falso.
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import time

from machine import Pin, PWM

SERVO_POR_DEFECTO = 13

# Mismos valores que barrera.py: 50 Hz y pulsos de 0,5 a 2,5 ms.
FRECUENCIA_HZ = 50
PULSO_MIN_NS = 500_000
PULSO_MAX_NS = 2_500_000
ANGULO_CERRADO = 0
ANGULO_ABIERTO = 90


def angulo_a_pulso(angulo):
    """Pulso en nanosegundos para un ángulo entre 0 y 180 grados."""
    angulo = max(0, min(180, int(angulo)))
    return PULSO_MIN_NS + (PULSO_MAX_NS - PULSO_MIN_NS) * angulo // 180


def crea_pwm(pin=SERVO_POR_DEFECTO):
    """Crea el PWM del servo a 50 Hz y lo deja en 0 grados."""
    pwm = PWM(Pin(pin), freq=FRECUENCIA_HZ)
    pwm.duty_ns(angulo_a_pulso(ANGULO_CERRADO))
    return pwm


def barrido(pwm, veces=3, pausa=1.0):
    """Abre (90°) y cierra (0°) `veces` veces, con `pausa` segundos en cada posición."""
    for _ in range(veces):
        pwm.duty_ns(angulo_a_pulso(ANGULO_ABIERTO))
        time.sleep(pausa)
        pwm.duty_ns(angulo_a_pulso(ANGULO_CERRADO))
        time.sleep(pausa)


def main(pin=SERVO_POR_DEFECTO):
    pwm = crea_pwm(pin)
    print("[SERVO] barriendo 0 -> 90 -> 0 en GPIO%d (Ctrl+C para parar)" % pin)
    try:
        while True:
            barrido(pwm)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            pwm.deinit()
        except AttributeError:      # PWM falso del PC
            pass
        print("[SERVO] PWM soltado; el servo queda donde está")


if __name__ == "__main__":
    main()
