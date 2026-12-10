# prueba_led.py · comprobación de la fase 1: encender y apagar el LED
#
# En la placa DevKit el LED suele estar en GPIO2. En algunas variantes se
# enciende con nivel bajo; si al arrancar se queda encendido y al llamar a
# off() se apaga, el montaje es el contrario y hay que invertir los niveles.
#
# USO EN LA PLACA
#   Copiar este fichero como main.py, o ejecutarlo desde el REPL:
#       import prueba_led; prueba_led.main()
#
# USO EN EL PC (sin placa): lo ejecuta prueba_led_en_pc.py con un Pin falso.
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import time

from machine import Pin

LED_POR_DEFECTO = 2


def parpadea(led, veces=3, pausa=0.5):
    """Enciende y apaga el LED `veces` veces. Se puede probar con pausa=0."""
    for _ in range(veces):
        led.on()
        time.sleep(pausa)
        led.off()
        time.sleep(pausa)


def main():
    led = Pin(LED_POR_DEFECTO, Pin.OUT)
    print("[LED] parpadeando en GPIO%d (Ctrl+C para parar)" % LED_POR_DEFECTO)
    while True:
        parpadea(led)


if __name__ == "__main__":
    main()
