# De la mesa a la placa · guía del ESP32

**Estado el 11/12/2026: ejecutado en la placa y funcionando.** Un ESP32
DevKit con 4 MB, un SG90 en GPIO13 y MicroPython 1.26.1. El servo gira, el
cliente conecta por TLS al Mosquitto de la VM, recibe la orden y publica el
estado. Lo que sigue sin probarse es la cámara y la letra a mano.

Los pasos de abajo se escribieron antes de tener la placa. Donde la realidad
dijo otra cosa, está corregido y marcado con la fecha.

> **Nota del 11/12/2026 (noche).** Al final de la clase se borró la flash y se
grabó MicroPython **1.29.0** (`ESP32_GENERIC-20260824-v1.29.0.bin`) para poder
ver la placa en Viper IDE. Todo lo que sigue describe el montaje y el firmware
que funcionaban con 1.26.1; el cableado, los pines y las trampas siguen
valiendo, pero el despliegue ahora se hace con `viper/GUIA-VIPER-IDE.md`. El
antes/después está en `../docs/CANVI-FIRMWARE-20261211.md`. La copia
`flash-original-20261211.bin` es del firmware original, **no** de los ficheros
del proyecto.

## 1. Material

- ESP32 DevKit (WROOM-32 o similar) con cable USB de datos.
- Servo SG90 o MG90S.
- Fuente de 5 V para el servo (no alimentarlo del pin 3V3 del ESP32).
- Cables dupont y una protoboard.
- LED: el de la propia placa, normalmente en GPIO2.

## 2. Cableado

| Cable del servo | Va a |
|---|---|
| Señal (naranja, amarillo o blanco) | **GPIO13** (serigrafía `IO13`) |
| VCC (rojo) | **`5V`** de la placa |
| GND (marrón o negro) | **`GND`** de la placa |

El `3V3` **no** se usa para el servo: el SG90 trabaja entre 4,8 y 6 V. La señal
del GPIO13 sí es de 3,3 V y el SG90 la acepta sin conversor.

**Corregido el 11/12/2026.** Esta tabla decía GPIO4 porque se escribió antes de
tener la placa. El montaje que se probó en el aula y el que llevan
`config.py` y `config_ejemplo.py` es **GPIO13**. Si el servo está en IO4 y el
firmware pulsa IO13, el servo no se mueve y parece un fallo de firmware.

### 2.1 Qué pines sirven y cuáles no

No todos los pines de la placa pueden mover un servo. En un ESP32 DevKit, con
un SG90 de 9 g:

| Pin | ¿Sirve? | Por qué |
|---|---|---|
| `IO4`, `IO5`, `IO13`, `IO14`, `IO16`, `IO17`, `IO18`, `IO19`, `IO21`, `IO22`, `IO23`, `IO25`, `IO26`, `IO27`, `IO32`, `IO33` | **sí** | salidas normales, cualquiera vale para PWM |
| `IO34`, `IO35`, `IO36`, `IO39` | **no** | son **solo entrada**: no pueden generar el pulso |
| `IO0`, `IO2`, `IO12`, `IO15` | **no** | pines de arranque (*strapping*); el servo puede impedir que la placa arranque |
| `IO6`–`IO11` | **no** | conectados a la memoria flash |
| `3V3`, `5V`, `GND`, `RST`, `EN` | **no** | alimentación o reset |

`IO13` es el que usa `config_ejemplo.py` porque está libre en casi todas las
placas, no es de arranque y no lleva el LED integrado. Si la placa concreta lo
ocupa, cualquier otro de la primera fila sirve: se cambia `PIN_SERVO` en
`config.py` y el firmware lo lee de ahí.

**Comprueba la serigrafía, no la posición.** Las DevKit de 30 y de 38 pines
colocan los mismos GPIO en sitios distintos, y los clones cambian el orden de
los tres cables del servo. Si el conector no dice cuál es cuál, manda el color
habitual (marrón GND, rojo VCC, naranja señal), pero si el servo trae etiquetas,
mandan las etiquetas.

El GND común es obligatorio cuando el servo va con fuente propia: sin él, el
pulso del GPIO13 no tiene referencia y el servo tiembla o no se mueve.

### 2.2 Montaje, paso a paso

1. **Tres cables de la placa a la protoboard.** `GND`, `5V` y `IO13`, cada uno en
   una columna distinta (por ejemplo `e1`, `e2`, `e3`). En la protoboard los
   agujeros de una misma columna están unidos; columnas distintas no.
2. **El conector del servo** entra en `a1`, `a2`, `a3`, un cable por columna.
   Con el servo mirando hacia ti, el orden es GND, VCC, señal; compruébalo en
   el conector antes de meterlo.
3. **Conecta primero GND y señal y el rojo al final.** No rompe nada al revés,
   pero así evitas chispazos en la línea de señal.
4. **USB a la placa.** Con un SG90 de 9 g el `5V` de la placa aguanta: consume
   unos 10 mA en reposo y ronda los 700 mA solo si se bloquea. Si ves la placa
   reiniciarse al mover el servo, es que el USB no da: pasa el servo a una
   fuente de 5 V / 2 A y une el GND de esa fuente con el GND del ESP32.
5. **Condensador de 470 µF** entre `5V` y `GND`, lo más cerca posible del servo.
   No es obligatorio; si el servo tiembla o la placa se reinicia, ponlo.

Si el servo zumba y no gira, es la alimentación. Si no zumba nada, es el cable
de señal o un pin que no puede sacar PWM. Si gira al revés, está montado al
otro lado del eje: se intercambian `ANGULO_CERRADO` y `ANGULO_ABIERTO` en
`barrera.py`.

## 3. Flashear MicroPython

Sin probar en la placa. Los comandos son los de la documentación oficial; hay
que sustituir el puerto y el nombre del binario por los reales.

**Antes de borrar nada, copia la flash entera.** Son cuatro minutos y es lo
único que devuelve la placa a como estaba:

```bash
python3 -m esptool --port /dev/ttyUSB0 --baud 460800 \
    read-flash 0x0 0x400000 flash-original-$(date +%Y%m%d).bin
sha256sum flash-original-*.bin          # apúntalo
```

En el portátil de clase quedó en
`Maquinas/_work/sprint3-placa/flash-original-20261211.bin`, con sha256
`be31618e904b8c292849088f28bb1d83e84f1e9c812ec243ba0b0a369fabf8db`
(ESP32-D0WD-V3, 4 MB). Para restaurarla:

```bash
python3 -m esptool --port /dev/ttyUSB0 --baud 460800 \
    write-flash 0x0 flash-original-20261211.bin
```

Y después, MicroPython. La versión probada en la placa es **1.26.1**
(`ESP32_GENERIC-20250911-v1.26.1.bin`, descargada de micropython.org):

```bash
python3 -m pip install --user --break-system-packages esptool mpremote
python3 -m esptool --port /dev/ttyUSB0 --baud 460800 erase-flash
python3 -m esptool --port /dev/ttyUSB0 --baud 460800 write-flash 0x1000 \
    ESP32_GENERIC-20250911-v1.26.1.bin
```

Después de flashear, el REPL tiene que responder esto (en la placa medida,
exactamente esto):

```
MicroPython v1.26.1 on 2025-09-11
```

> **11/12/2026, noche:** la placa ya no lleva 1.26.1. Después de borrar la
> flash se grabó `ESP32_GENERIC-20260824-v1.29.0.bin`. El procedimiento es el
> mismo cambiando el binario; la comprobación de que 1.29.0 se comporta igual
> con el TLS y el servo está pendiente (ver
> `../docs/CANVI-FIRMWARE-20261211.md` §8).

En el portátil de clase, `python3 -m esptool` y `mpremote` ya están instalados
para el usuario; el puerto es `/dev/ttyUSB0` (chip CH340) y el usuario está en
el grupo `dialout`, así que no hace falta sudo.

## 4. Copiar los ficheros

En la placa van nueve ficheros, todos en la raíz:

| Fichero | De dónde sale |
|---|---|
| `barrera.py` | `esp32/barrera.py`, tal cual |
| `mqtt_min.py` | `mqtt/mqtt_min.py`, tal cual |
| `cliente_barrera.py` | `esp32/cliente_barrera.py`, tal cual |
| `config.py` | copia de `esp32/config_ejemplo.py`, rellenada |
| `ca.crt` | `mqtt/mosquitto/certs/ca.crt`, la que genera `crea-credencials.sh` |
| `boot.py` | `esp32/boot.py`: diagnóstico de arranque, no bloquea |
| `main.py` | `esp32/main.py`: solo arranca si `AUTARRANQUE = True` |
| `prueba_led.py` | `esp32/prueba_led.py`: la prueba del LED del enunciado |
| `prueba_servo.py` | `esp32/prueba_servo.py`: la prueba del servo (0° → 90° → 0° en GPIO13) |

El paquete listo para Viper IDE, con estos nueve ficheros y la guía de clase,
está en `esp32/viper/`. La tabla de arriba y los comandos de `mpremote` de
abajo siguen sirviendo como plan B.

Primero se crea `config.py` a partir de la plantilla y se rellena:

```bash
cd Projecte/projecte1-26-27/sprint3-IOT
cp esp32/config_ejemplo.py esp32/config.py
${EDITOR:-nano} esp32/config.py
```

La forma que fija el plan (T05) es **Viper IDE**: se abre la placa por USB, se
elige el puerto y se suben los ficheros desde el panel de ficheros del IDE. Si
no está disponible, `mpremote` hace lo mismo desde la terminal:

Con `mpremote` (es lo que se usó el 11/12/2026, y funciona):

```bash
cd Projecte/projecte1-26-27/sprint3-IOT
mpremote connect /dev/ttyUSB0 fs cp esp32/barrera.py :barrera.py
mpremote connect /dev/ttyUSB0 fs cp mqtt/mqtt_min.py :mqtt_min.py
mpremote connect /dev/ttyUSB0 fs cp esp32/cliente_barrera.py :cliente_barrera.py
mpremote connect /dev/ttyUSB0 fs cp esp32/config.py :config.py
mpremote connect /dev/ttyUSB0 fs cp mqtt/mosquitto/certs/ca.crt :ca.crt
mpremote connect /dev/ttyUSB0 fs cp esp32/boot.py :boot.py
mpremote connect /dev/ttyUSB0 fs cp esp32/prueba_led.py :prueba_led.py
mpremote connect /dev/ttyUSB0 fs cp esp32/prueba_servo.py :prueba_servo.py
mpremote connect /dev/ttyUSB0 fs cp esp32/main.py :main.py
mpremote connect /dev/ttyUSB0 fs ls        # comprobación
```

El `ca.crt` del portátil está en `mqtt/mosquitto/certs/ca.crt` (copiado de la
VM). **No lo regeneres en el portátil**: la clave de la CA vive en la VM, y
una CA distinta hace que la placa rechace el certificado del broker.

`config.py` no se sube al repositorio: lleva la contraseña del WiFi y la del
broker. El `.gitignore` de `sprint3-iot/` lo excluye.

Las redes WiFi van en `config.py` como una lista, en orden de preferencia:

```python
WIFI_REDES = [
    ("pedro", "CLAVE-DE-PEDRO"),
    ("dlink", "CLAVE-DE-DLINK"),
]
```

`cliente_barrera.py` escanea las redes que hay y prueba primero las que están a
la vista; si la primera no conecta, pasa a la siguiente. Así una red caída (por
ejemplo `pedro`) no gasta la espera antes de probar `dlink`. El formato antiguo
de una sola red (`WIFI_SSID` y `WIFI_PASS`) sigue funcionando.

El broker se busca por **nombre**, no por IP: la IP del portátil cambia con la
red y el nombre no.

```python
HOST = "tarraco-mqtt.local"                     # nombre fijo del broker (mDNS)
HOSTS = ["tarraco-mqtt.local", "192.168.98.16"]  # en orden; la IP de respaldo
```

El firmware resuelve el nombre por mDNS (consulta a `224.0.0.251:5353`, con el
bit QU para que la respuesta vaya por unicast), conecta a la IP que recibe y
verifica el certificado contra el nombre (`server_hostname`). El nombre lo
contesta el respondedor del portátil, `tools/descubre_broker.py` (avahi no
contesta a estas consultas; el respondedor también atiende `a204-102.local`,
el nombre del portátil). Por eso el SAN de `server.crt` tiene que llevar
`DNS:tarraco-mqtt.local` (y `DNS:a204-102.local`); el 18/12/2026 se re-firmó el
certificado del servidor con la CA de siempre para añadirlos. El SAN lo pone
`crea-credencials.sh` (`tarraco-mqtt.local` siempre; `MQTT_BROKER_DNS`, por
defecto `a204-102.local`, como nombre extra).

## 5. Primera prueba, por orden

1. **LED.** Ejecutar `esp32/prueba_led.py` desde el REPL (`import prueba_led;
   prueba_led.main()`) o abrirlo en Viper IDE y pulsar Run. Tiene que parpadear
   tres veces. **No lo copies como `main.py`**: el bucle dejaría el REPL
   ocupado. Si se queda encendido y `off()` lo apaga, el LED de esa placa es
   activo en bajo: invertir los niveles.
2. **Servo.** Con el servo ya cableado, ejecutar en el REPL:

   ```python
   import barrera
   s = barrera.Servo(13)    # el GPIO de PIN_SERVO en config.py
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

## 5.c Cuando algo no va en la mesa

| Síntoma | Causa casi segura | Qué hacer |
|---|---|---|
| El ESP32 se reinicia cada vez que el servo se mueve | el servo cuelga del 5 V de la placa o la fuente es débil | fuente externa de 5 V y GND común |
| El servo zumba y no gira | falta el GND común, o el pulso llega a un pin que no es PWM | repasar el cable marrón y el `PIN_SERVO` de `config.py` |
| Gira al revés (abre cuando debería cerrar) | está montado del otro lado del eje | intercambiar `ANGULO_CERRADO` y `ANGULO_ABIERTO` en `barrera.py` |
| `[RELOJ] ERROR: el RTC marca 2000` | el AP no deja salir NTP (UDP 123) | `rtc.datetime((2026, 12, 11, 10, 0, 0, 0, 0))` antes de conectar |
| `OSError: -2` o `ENOENT` al conectar | `ca.crt` no está en la placa o el nombre no coincide | volver a copiarlo; el nombre es exacto, `ca.crt` |
| `-9984` / `MBEDTLS_ERR_X509_CERT_VERIFY_FAILED` | el certificado del broker no lleva la IP a la que te conectas | regenerar el certificado del servidor con esa IP (abajo) |
| Conecta al WiFi y no al broker | el AP aísla a los clientes entre sí | desactivar el aislamiento, o usar el AP con el portátil como cliente |

Cuando la IP del portátil cambia (por ejemplo, al pasar del cable del aula al
AP), el certificado deja de valer aunque la CA sea la misma. Se rehace **solo
el del servidor**, sin tocar la CA ni las contraseñas. Se hace **dentro de la
VM**, que es donde viven los certificados y el broker que los usa:

```bash
ssh -p 2222 pere@127.0.0.1      # o la sesión normal en la VM
cd /opt/tarraco-parkings/sprint3-iot/mqtt
rm -f mosquitto/certs/server.crt mosquitto/certs/server.key
./crea-credencials.sh 192.168.43.15    # ← la IP del portátil en el AP
sudo docker compose -f docker-compose.mqtt.yml up -d --force-recreate mosquitto
```

Borrar antes `server.crt` y `server.key` es lo que hace que el guion regenere
**solo** el certificado del servidor. Si se le pasa `--force`, rehace además el
`passwd` con contraseñas nuevas y hay que volver a apuntarlas.

No se ejecuta en el portátil: allí no hay los ficheros del broker y generaría
una CA distinta, con lo que la placa dejaría de validar. La CA (`ca.crt`) no
cambia al rehacer el servidor, así que la que ya está en la placa sigue
sirviendo. Si se toca, hay que volver a copiarla a la placa.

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

## 7. Lo que ya está probado en la placa (11/12/2026)

Medido con el ESP32 D0WD-V3 del aula, el SG90 en GPIO13 y MicroPython 1.26.1:

| Qué | Resultado |
|---|---|
| MicroPython flasheado | **v1.26.1**, REPL responde |
| WiFi al AP `pedro` | **192.168.98.65**, RSSI −62 |
| Reloj por NTP | sincroniza y el TLS deja de rechazar el certificado |
| TLS contra Mosquitto (`192.168.98.16:8883`) | **verificado con la CA**, TLS 1.2 |
| Suscripción a `tarraco/barrera/1/obre` | **SUBACK QoS 1** |
| Estado retenido | publica `cerrada` al arrancar y en cada cambio |
| Orden manual con `mosquitto_pub` | abre, publica `abierta`, cierra a los 5 s |
| Entrada autorizada desde la web | la orden llega y la barrera abre |
| Salida autorizada desde la web | idem |
| Matrícula registrada sin reserva | **no publica nada** |
| Matrícula desconocida | **no publica nada** |
| El servo gira | **sí**: 0° → 90° → 0°, confirmado a ojo tres veces seguidas |
| El LED de GPIO2 se enciende | **sí**: patrón confirmado a ojo (3 destellos lentos + 1 encendido largo de 5 s) |

### Lo que sigue sin probarse

- La cámara en vivo y la letra escrita a mano.

Todo lo demás está medido con la placa delante. La prueba visual conjunta
(`prueba_visual.py`) encendió el LED y movió el servo en la misma pasada, que
es la comprobación de las fases 1 y 2 del enunciado.

## 7.b Las cinco trampas de la placa que no salen en el PC

Todas aparecieron el 11/12/2026, en la primera sesión con hardware. Están
corregidas en `mqtt_min.py` y `cliente_barrera.py`, y cada una tiene su
comentario en el código.

1. **`ntptime.sntp_sync` no existe** en MicroPython 1.26.1. El firmware lo
   llamaba y el reloj se quedaba en 2000, así que mbedtls rechazaba el
   certificado por «the certificate validity starts in the future». Ahora se
   usa `ntptime.settime()`, que existe en todas las versiones, y se comprueba
   que el año quedó por encima de 2020.
2. **`time.time()` no sirve para medir plazos en el ESP32.** Es la hora del
   RTC: al sincronizar por NTP pega un salto. Un `fin = time.time() + 10`
   calculado antes del salto queda en el pasado y el bucle de espera termina
   sin leer nada — así se perdía el CONNACK y el SUBACK. Ahora los plazos usan
   `time.ticks_ms()` y `time.ticks_diff()`, que son monótonos.
3. **`ETIMEDOUT` es 116 en el ESP32**, y mbedtls lo devuelve como −116. No
   estaba en la lista de «todavía no hay datos», así que un timeout normal se
   interpretaba como conexión perdida y el cliente reconectaba en bucle. Ahora
   está el 116 y el −116.
4. **`recv()` devuelve `None` al expirar**, no `b""`. El código trataba
   cualquier valor falsy como «el broker cerró» y cortaba la conexión. Ahora
   `None` es «no hay nada todavía» y `b""` sigue siendo «cerrado».
5. **Un timeout de lectura deja el socket TLS sin poder escribir.** Con
   `settimeout(0.2)` y un `recv` que expira, el siguiente `write` falla con
   −116. Se probaron los tres modos: timeout (rompe), no bloqueante (va) y
   `poll` sin leer (va). Por eso el cliente ahora **espera con `poll` y lee sin
   bloquear**, nunca con timeout.

La regla que se saca de aquí: en el SSLSocket de MicroPython no se pone
timeout. Se espera con `poll` y se lee con el socket en modo no bloqueante.

## 7.d Arrancar sola: `main.py` y `AUTARRANQUE`

Desde el 11/12/2026 (noche), `main.py` **no arranca la barrera por defecto**.
Lee `AUTARRANQUE` de `config.py`:

- `AUTARRANQUE = False` (valor del paquete): el REPL y el explorador de Viper
  IDE quedan libres. Es el modo para revisar el proyecto en clase.
- `AUTARRANQUE = True`: arranca sola al dar corriente, como antes. Es el modo
  para la demo y el vídeo.

```bash
mpremote connect /dev/ttyUSB0 fs cp esp32/main.py :main.py
mpremote connect /dev/ttyUSB0 exec "import machine; machine.reset()"
```

Con `AUTARRANQUE = True`, lo que se ve en el arranque, en orden: parpadeo del
LED tres veces, WiFi, reloj, servo a cerrado, conexión MQTT, suscripción y
estado `cerrada`.

Si algo falla (WiFi que no está, broker caído), `main.py` lo cuenta y devuelve
el REPL; ya no se queda reintentando en bucle. Para volver a intentarlo, reset.

**Para pararlo y volver al REPL**, Ctrl-C en la consola serie. Con
`AUTARRANQUE = True` el bucle del firmware atiende la interrupción y `main.py`
la convierte en «REPL libre». Con `AUTARRANQUE = False` no hay nada que parar.

## 7.e El LED de estado

`cliente_barrera.py` enciende el LED mientras la barrera está abierta y lo
apaga al cerrar, además de parpadear tres veces al arrancar. Se configura en
`config.py`:

```python
PIN_LED = 2            # GPIO2, el LED azul de la DevKit; 0 = sin LED
LED_ACTIVO_BAJO = False
```

**Confirmado el 11/12/2026:** en esta placa el LED de GPIO2 se enciende y se
apaga por software. La prueba que lo zanjó fue `prueba_led_patron.py` (3
destellos lentos, pausa, 3 rápidos, pausa y un encendido largo de 5 s): se
vieron **las tres luces y la luz larga**, que es imposible en un LED de
alimentación. No hay que poner un LED externo, aunque si se quiere uno más
grande para el vídeo vale cualquier LED de 3 o 5 mm con una resistencia de
330 Ω a GND (pata larga al GPIO2).

## 7.f Si la placa se reinicia en bucle

Síntoma: el monitor serie escupe `POWERON_RESET` una y otra vez y la placa no
llega a conectar. Visto una vez el 11/12/2026. La causa más probable es una
caída de tensión: el SG90 parado contra un tope consume mucho más que en
movimiento libre (hasta 700 mA), y el `5V` del USB no siempre los da.

Qué hacer, por orden:

1. **Soltar el tope**: que la barrera pueda llegar a 0° sin forzar.
2. **Condensador de 470 µF** entre `5V` y `GND`, pegado al servo.
3. **Fuente aparte de 5 V / 2 A** para el servo, con el GND unido al del ESP32.
   Es la solución definitiva.

Medido el 11/12/2026: en 30 s con tres aperturas y cierres, **0 reinicios**. El
bucle apareció en un momento puntual, no es constante.

## 7.g La prueba visual conjunta: `prueba_visual.py`

Para comprobar las fases 1 y 2 del enunciado de una sola vez, sin broker y sin
WiFi. Hace falta quitar antes el `main.py`, porque si no el REPL no queda
libre:

```bash
mpremote connect /dev/ttyUSB0 exec "import os; os.remove('main.py')"
mpremote connect /dev/ttyUSB0 run esp32/prueba_visual.py
mpremote connect /dev/ttyUSB0 fs cp esp32/main.py :main.py   # devolverlo
```

Dura unos 60 segundos y hace tres fases, cada una anunciada por consola:

1. **LED**: seis parpadeos de 1,5 s encendido y 1,5 s apagado.
2. **Servo**: tres veces 0° → 90° (3 s) → 0° (3 s).
3. **LED**: otros seis parpadeos.

Al final deja el servo sin pulso, para que no zumba ni se caliente.

Es la prueba que se hizo el 11/12/2026: **el LED lució y el servo accionó**, así
que las dos fases quedaron verificadas a ojo. Para el LED solo, con un patrón
más fácil de reconocer, está `prueba_led_patron.py`: tres destellos lentos,
tres rápidos y uno largo de cinco segundos.

## 7.h La prueba rápida del LED desde el PC

```bash
mpremote connect /dev/ttyUSB0 fs cp esp32/prueba_led.py :prueba_led.py
mpremote connect /dev/ttyUSB0 exec "
import prueba_led, time
from machine import Pin
prueba_led.parpadea(Pin(2, Pin.OUT), 5, 0.3)
"
```

En la placa del aula (DevKit de 30 pines) el LED está en **GPIO2** y se
enciende con nivel alto. Si en la placa concreta se queda encendido al arrancar
y `off()` lo apaga, es activo en bajo y hay que invertir los niveles.
