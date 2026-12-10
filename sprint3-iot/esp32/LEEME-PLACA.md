# De la mesa a la placa · guía del ESP32

Todo lo de esta guía necesita la placa delante. **Nada de esto se ha ejecutado
todavía**: en el portátil de clase no hay ESP32, ni servo, ni fuente. Lo que sí
está probado es el mismo firmware en el PC, con un PWM falso
(`prueba_en_pc.py`) y contra el broker (`prueba_mqtt_en_pc.py`).

## 1. Material

- ESP32 DevKit (WROOM-32 o similar) con cable USB de datos.
- Servo SG90 o MG90S.
- Fuente de 5 V para el servo (no alimentarlo del pin 3V3 del ESP32).
- Cables dupont y una protoboard.
- LED: el de la propia placa, normalmente en GPIO2.

## 2. Cableado

| Servo | Va a |
|---|---|
| Significado (naranja o amarillo) | GPIO13 |
| VCC (rojo) | 5 V de la fuente externa |
| GND (marrón o negro) | GND de la fuente **y** GND del ESP32 |

El GND común es obligatorio: sin él, el pulso del GPIO13 no tiene referencia y
el servo tiembla o no se mueve.

El GPIO13 está puesto en `config_ejemplo.py` porque es un pin PWM válido y no
está ocupado por el LED ni por el USB. Si la placa que se compre usa otro,
basta cambiarlo en `config.py`; el firmware lo lee de ahí.

## 3. Flashear MicroPython

Sin probar en la placa. Los comandos son los de la documentación oficial; hay
que sustituir el puerto y el nombre del binario por los reales.

```bash
pip install esptool
esptool.py --chip esp32 --port /dev/ttyUSB0 erase_flash
esptool.py --chip esp32 --port /dev/ttyUSB0 write_flash -z 0x1000 \
    esp32-20240602-v1.23.0.bin
```

Después de flashear, el REPL tiene que responder:
`import sys; print(sys.implementation)`.

## 4. Copiar los ficheros

En la placa van cinco ficheros, todos en la raíz:

| Fichero | De dónde sale |
|---|---|
| `barrera.py` | `esp32/barrera.py`, tal cual |
| `mqtt_min.py` | `mqtt/mqtt_min.py`, tal cual |
| `cliente_barrera.py` | `esp32/cliente_barrera.py`, tal cual |
| `config.py` | copia de `esp32/config_ejemplo.py`, rellenada |
| `ca.crt` | `mqtt/mosquitto/certs/ca.crt`, la que genera `crea-credencials.sh` |

Primero se crea `config.py` a partir de la plantilla y se rellena:

```bash
cd Projecte/projecte1-26-27/sprint3-IOT
cp esp32/config_ejemplo.py esp32/config.py
${EDITOR:-nano} esp32/config.py
```

La forma que fija el plan (T05) es **Viper IDE**: se abre la placa por USB, se
elige el puerto y se suben los ficheros desde el panel de ficheros del IDE. Si
no está disponible, `mpremote` hace lo mismo desde la terminal:

Con `mpremote`:

```bash
cd Projecte/projecte1-26-27/sprint3-IOT
mpremote connect /dev/ttyUSB0 fs cp esp32/barrera.py :barrera.py
mpremote connect /dev/ttyUSB0 fs cp mqtt/mqtt_min.py :mqtt_min.py
mpremote connect /dev/ttyUSB0 fs cp esp32/cliente_barrera.py :cliente_barrera.py
mpremote connect /dev/ttyUSB0 fs cp esp32/config.py :config.py
mpremote connect /dev/ttyUSB0 fs cp mqtt/mosquitto/certs/ca.crt :ca.crt
```

`config.py` no se sube al repositorio: lleva la contraseña del WiFi y la del
broker. El `.gitignore` de `sprint3-iot/` lo excluye.

## 5. Primera prueba, por orden

1. **LED.** Copiar `esp32/prueba_led.py` como `main.py` y reiniciar. Tiene que
   parpadear tres veces. Si se queda encendido y `off()` lo apaga, el LED de
   esa placa es activo en bajo: invertir los niveles.
2. **Servo.** Con el servo ya cableado, ejecutar en el REPL:

   ```python
   import barrera
   s = barrera.Servo(13)
   s.mover(0)    # cerrado
   s.mover(90)   # abierto
   s.mover(0)
   ```

   Si el servo zumba y no se mueve, o se mueve al revés, revisar la fuente y el
   rango de pulsos. El firmware usa 0,5 a 2,5 ms a 50 Hz.
3. **MQTT.** Ejecutar `import cliente_barrera; cliente_barrera.main()`. Tiene
   que imprimir `[MQTT] suscrito a tarraco/barrera/1/obre` y publicar el estado
   retenido `cerrada`.
4. **Orden.** Desde la VM, con el broker y el `admin-lab`:

   ```bash
   mosquitto_pub -h localhost -p 8883 --cafile ca.crt \
     -u admin-lab -P "$MQTT_PASS_ADMIN" -q 1 \
     -t 'tarraco/barrera/1/obre' -m '{"accion":"abrir","matricula":"4821KJM"}'
   ```

   El servo tiene que ir a 90°, la consola tiene que imprimir `[BARRERA]
   abierta matricula=4821KJM`, y a los 5 segundos volver a 0°.

## 5.b El reloj de la placa, y por qué importa

El ESP32 no tiene reloj de verdad: al arrancar cree que es 1 de enero de 2000.
El certificado del broker se emitió en diciembre de 2026, así que mbedtls lo
declara **«not yet valid»** y el handshake TLS falla. Esto no se puede ver en el
PC, donde el reloj es el del sistema y siempre es correcto.

Por eso el firmware llama a `sincroniza_reloj()` antes de conectar, que usa
`ntptime` contra `pool.ntp.org` con tres intentos. En el puerto unix no existe
`ntptime`, y la falta del módulo se trata como normal: se sigue con el reloj del
PC. En la placa, si no hay NTP y el RTC no tiene una fecha plausible, el
firmware lo dice en la consola:

```
[RELOJ] ERROR: el RTC marca 2000 y no hay NTP. Con TLS el certificado no se podrá validar.
```

Si eso aparece, hay que abrir el puerto 123 UDP en la red o poner el reloj a
mano con `rtc.datetime((2026, 12, 10, 3, 16, 0, 0, 0))` antes de conectar.

## 6. Rarezas de MicroPython que el cliente ya resuelve

Están comprobadas en el puerto unix de MicroPython 1.22 y son la razón de que
`mqtt_min.py` tenga el código que tiene:

- `SSLSocket` no tiene `send` ni `recv`, sino `write` y `read`.
- `read(n)` intenta rellenar `n` bytes y, si el socket expira a mitad, pierde
  lo que ya había leído.
- Un `read` que expira **deja el socket TLS inservible para escribir**: el
  siguiente `write` devuelve `-110`.
- `poll()` sobre el socket crudo no ve los paquetes que mbedtls ya tiene
  descifrados en su buffer.

Por eso el cliente espera con `poll`, pasa a no bloqueante y drena byte a byte
hasta que `read(1)` devuelve vacío. Así no hay timeouts a medias, no se pierden
paquetes y las escrituras siguen funcionando. En el ESP32 hay que confirmar que
el `ssl` compilado se comporta igual; si no, el cliente sigue funcionando por
TCP y el TLS se prueba primero en el PC.

## 7. Lo que no se puede decir todavía

- Que el servo gire: falta verlo con la placa y la fuente.
- Que el LED de la placa concreta se encienda: falta probarlo.
- Que el `ca.crt` y el TLS funcionen en el ESP32: en el PC funcionan con
  mbedtls, pero el binario de la placa puede ser distinto.
- Que la cámara lea una matrícula en vivo: falta cámara.
