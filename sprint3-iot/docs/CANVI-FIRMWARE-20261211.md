# Cambio de firmware del ESP32 y nuevo despliegue · 11/12/2026

**Sprint 3 (IOT) · ASIX2 0379 · Grupo 6.** Registro de lo que funcionaba, de lo
que se borró al final de la clase del 11/12/2026 y de cómo queda el despliegue
a partir de ahora. Está escrito para que se pueda enseñar tal cual: no culpabiliza
a nadie y separa lo medido de lo que es una hipótesis.

> **Resumen en cinco líneas.** La placa funcionaba con MicroPython 1.26.1 y los
> ficheros copiados con `mpremote`. El profesor la conectó a Viper IDE, no vio
> los ficheros y hizo borrar la flash y grabar MicroPython 1.29.0. El borrado se
> llevó el sistema de ficheros de la placa, no el código: el código está en el
> repositorio y en el disco. El despliegue pasa a Viper IDE y el `main.py` nuevo
> deja de bloquear el REPL por defecto, que es una de las causas posibles de que
> no se vieran.

## 1. Cómo funcionaba antes (hasta el 11/12/2026)

### 1.1 La placa y el firmware

| Dato | Valor medido el 11/12/2026 |
|---|---|
| Placa | ESP32-D0WD-V3, revisión v3.0, 4 MB de flash |
| MAC | `b8:d6:1a:ab:53:f4` |
| Puerto | `/dev/ttyUSB0`, chip CH340 (el usuario está en `dialout`) |
| Firmware | MicroPython **1.26.1**, `ESP32_GENERIC-20250911-v1.26.1.bin` |
| Grabación | `esptool erase-flash` + `write-flash 0x1000` |
| Servo | SG90 en GPIO13, VCC al `5V` de la placa, GND común |
| LED | GPIO2, el azul integrado de la DevKit |

Antes de grabar MicroPython se copió la flash original entera a
`Maquinas/_work/sprint3-placa/flash-original-20261211.bin` (4 MB, sha256
`be31618e…fabf8db`). **Esa copia es del firmware original de fábrica, no de los
ficheros del proyecto**: sirve para devolver la placa a como venía, no para
recuperar el trabajo.

### 1.2 Los ficheros y cómo se copiaban

En la raíz de la placa había seis ficheros:

| Fichero | Papel |
|---|---|
| `barrera.py` | servo, ángulos y máquina de estados; no sabe nada de red |
| `mqtt_min.py` | cliente MQTT 3.1.1 escrito a mano |
| `cliente_barrera.py` | programa principal: WiFi, MQTT, órdenes, estado y eventos |
| `config.py` | WiFi, broker, contraseñas, parking y pin (no se sube al repo) |
| `ca.crt` | CA del broker, para verificar el TLS |
| `main.py` | arranque automático: lanzaba `cliente_barrera.main()` en un bucle |

No había `boot.py`. La copia se hacía con `mpremote`:

```bash
mpremote connect /dev/ttyUSB0 fs cp esp32/barrera.py :barrera.py
mpremote connect /dev/ttyUSB0 fs cp mqtt/mqtt_min.py :mqtt_min.py
mpremote connect /dev/ttyUSB0 fs cp esp32/cliente_barrera.py :cliente_barrera.py
mpremote connect /dev/ttyUSB0 fs cp esp32/config.py :config.py
mpremote connect /dev/ttyUSB0 fs cp mqtt/mosquitto/certs/ca.crt :ca.crt
mpremote connect /dev/ttyUSB0 fs cp esp32/main.py :main.py
```

El método que pedía el plan (T05) era Viper IDE, pero la copia real se hizo con
`mpremote` porque estaba a mano y funcionaba.

### 1.3 Lo que estaba medido

El 11/12/2026, con la placa delante:

**En la placa:**

| Comprobación | Resultado |
|---|---|
| LED de GPIO2, patrón de 3 lentos + 3 rápidos + 1 largo | confirmado a ojo |
| Servo en GPIO13, 0° → 90° → 0° | confirmado a ojo, tres ciclos |
| WiFi al AP `pedro` | 192.168.98.65, RSSI −62 dBm |

**En la red:**

| Comprobación | Resultado |
|---|---|
| Reloj por NTP | sincroniza; el TLS deja de rechazar el certificado |
| TLS contra Mosquitto `192.168.98.16:8883` | verificado con la CA, TLS 1.2 |
| Suscripción a `tarraco/barrera/1/obre` | SUBACK QoS 1 |
| Estado retenido | publica `cerrada` al arrancar y en cada cambio |
| Orden con `mosquitto_pub` | abre, publica `abierta`, cierra a los 5 s |
| Entrada y salida autorizadas desde la web | las dos llegan y el servo se mueve |
| Matrícula sin reserva o desconocida | **no publica nada** y la barrera no se mueve |

La cadena completa se verificó a las 17:46: web → aplicación → puente → broker →
placa → servo, con 53/53 en el e2e y el estado retenido final
`{"estado":"cerrada","barrera":"esp32","matricula":"1218WUB"}`.

En el portátil de clase, sin placa, el mismo firmware pasaba 23/23 del servo,
2/2 del LED, 24/24 del broker mínimo y 44/44 de integración (incluido TLS con
CA ajena rechazada).

### 1.4 El arranque automático

`main.py` llamaba a `cliente_barrera.main()` y, si algo fallaba, esperaba cinco
segundos y volvía a intentarlo. Era cómodo para la demo: se enchufaba la placa y
funcionaba. Pero dejaba el REPL ocupado mientras el bucle estuviera vivo. Para
pararlo había que enviar Ctrl-C dos veces o borrar `main.py` con `mpremote`.

## 2. Qué pasó al final de la clase

### 2.1 El detonante: Viper IDE no mostraba los ficheros

El profesor conectó la placa a [viper-ide.org](https://viper-ide.org/) para ver
el proyecto en la plataforma que usa el módulo. El explorador de ficheros del
dispositivo no mostró los ficheros. No consta el mensaje exacto que dio Viper
IDE; lo que sí consta es el resultado: la placa se borró y se volvió a grabar.

Esto encaja con el método que pide el manual del Moodle
(`Projecte/_moodle/…/83099-Manual Instal-lacio Micropython en ESP32`):

1. descargar el firmware de micropython.org;
2. grabarlo con el Adafruit WebSerial ESPTool;
3. cargar el programa del LED con Viper IDE;
4. comprobar que funciona.

El binario que consta es `ESP32_GENERIC-20260824-v1.29.0.bin`, la versión
**1.29.0** para el ESP32 genérico de 4 MB. Es el enlace que pasó el profesor;
si al abrir el REPL la versión no es 1.29.0, hay que apuntar la real y corregir
este documento antes de darlo por bueno.

### 2.2 El borrado y el firmware nuevo

Se borró la flash entera y se grabó el firmware nuevo. El resultado es el que
tiene que ser después de un borrado completo:

- el firmware de la placa es **1.29.0**;
- el sistema de ficheros de MicroPython quedó **vacío**: no hay `barrera.py`,
  ni `config.py`, ni `ca.crt`, ni `main.py`;
- la placa arranca en el REPL, sin WiFi y sin barrera.

No se ha conservado el 1.26.1 en la placa. Se puede volver a grabar desde
micropython.org si hiciera falta, pero el objetivo es quedarse en 1.29.0, que es
lo que pide el manual.

### 2.3 Qué se perdió y qué no

| Se perdió | No se perdió |
|---|---|
| El sistema de ficheros de la placa (los seis ficheros) | El código fuente, en `sprint3-IOT/` y en el repositorio del grupo |
| La configuración concreta que tenía la placa | `esp32/config.py` en el disco, con los mismos valores |
| El firmware 1.26.1 que estaba grabado | El binario 1.26.1, que se puede volver a descargar |
| Las medidas tomadas en la placa | Las medidas, en `ESTAT.md` y en `docs/DOCUMENTACION-TECNICA.md` |
| Nada | La CA y el broker, que viven en la VM |
| Nada | La copia de la flash original (`flash-original-20261211.bin`) |

La copia de la flash **no** contiene los ficheros del proyecto: se hizo antes de
grabar MicroPython y solo tiene el firmware de fábrica. La recuperación del
proyecto se hace desde el repositorio, no desde esa copia.

## 3. Por qué no se veían los ficheros (hipótesis, no diagnóstico)

No he podido reproducirlo: hace falta la placa, el navegador y el profesor
delante. Estas son las causas compatibles con lo observado, por orden de
probabilidad. La primera es la que el diseño nuevo elimina por defecto.

1. **El `main.py` ocupaba el REPL.** Viper IDE necesita el REPL para ejecutar
   las operaciones sobre el sistema de ficheros. Si `main.py` está en un
   `while True`, el explorador no puede ejecutar `os.listdir()` y la placa
   parece vacía aunque tenga ficheros. Es lo más probable, porque el `main.py`
   anterior arrancaba la barrera sola en cada reset.

2. **El panel mostraba el workspace del navegador, no el dispositivo.** Viper
   IDE distingue el workspace del navegador del sistema de ficheros de la
   placa; si se mira el primero, sale vacío aunque la placa tenga todo.

3. **El sistema de ficheros estaba corrupto.** La placa se reinició alguna vez
   por caídas de tensión del servo (documentado en `esp32/LEEME-PLACA.md`
   §7.f). Un corte a mitad de escritura puede dejar el littlefs tocado. En ese
   caso `os.listdir()` da error o lista vacío, y el borrado sí es la solución.

4. **El puerto o el cable.** Un cable de carga no pasa datos; un puerto ocupado
   o un driver CH340 sin permisos impide conectar. Esto se descarta si Viper IDE
   llegó a conectar y a mostrar el REPL.

La forma de distinguirlas en clase, antes de borrar nada:

```python
import os
print(os.listdir())
```

- Si salen los ficheros: el sistema de ficheros está bien; el problema es el
  panel o el REPL ocupado.
- Si sale `[]`: los ficheros no están en la placa (no se guardaron en el
  dispositivo) o el sistema de ficheros está corrupto.
- Si lanza `OSError`: el sistema de ficheros está corrupto; entonces sí toca
  volver a grabar.

## 4. El nuevo funcionamiento

### 4.1 Firmware y plataforma

- **Firmware:** MicroPython 1.29.0, `ESP32_GENERIC-20260824-v1.29.0.bin`
  (confirmar con `sys.implementation.version` en el REPL).
- **Plataforma:** Viper IDE, en Chrome o Edge (WebSerial).
- **Ficheros:** ocho, todos en la raíz. He preparado el paquete en
  `esp32/viper/`, con la guía `esp32/viper/GUIA-VIPER-IDE.md`.

### 4.2 `boot.py`: diagnóstico y nada más

`boot.py` se ejecuta antes de `main.py`. No conecta WiFi, no arranca la barrera
y no se queda en bucle. Imprime:

```
[BOOT] MicroPython 1.29.0
[BOOT] reinicio: PWRON_RESET
[BOOT] ficheros en /: boot.py, main.py, config.py, ...
[BOOT] main.py decide si arranca la barrera.
```

La lista de ficheros es la misma que consulta Viper IDE para llenar el panel
del dispositivo. Si sale en el terminal, el sistema de ficheros de la placa
tiene contenido; si el panel sigue vacío, el problema está en el panel o en la
conexión, no en la placa.

### 4.3 `main.py`: no arranca por defecto

`main.py` lee `AUTARRANQUE` de `config.py`. Por defecto vale `False`:

```python
AUTARRANQUE = False
```

Con `False`, `main.py` no importa siquiera `cliente_barrera`: deja el REPL libre
y escribe las dos líneas para arrancar la barrera a mano. Con `True`, arranca
sola como antes, y Ctrl-C devuelve el REPL.

Esto es un cambio deliberado de comportamiento: se pierde el «se enchufa y
funciona» por defecto, y se gana que la placa sea inspeccionable. Para la demo y
el vídeo se pone `True`; para la revisión en clase, `False`.

### 4.4 Cómo se arranca la barrera

A mano, desde el terminal de Viper IDE:

```python
import cliente_barrera
cliente_barrera.main(cliente_barrera.config_de_argv([]))
```

O con `AUTARRANQUE = True` y un reset.

### 4.5 Los ocho ficheros

| Fichero | Papel | ¿Se sube al repo? |
|---|---|---|
| `boot.py` | diagnóstico de arranque; no bloquea | sí |
| `main.py` | decide si arranca la barrera (`AUTARRANQUE`) | sí |
| `config.py` | WiFi, broker, contraseñas, pines y `AUTARRANQUE` | **no** |
| `barrera.py` | servo y máquina de estados | sí |
| `mqtt_min.py` | cliente MQTT 3.1.1 | sí |
| `cliente_barrera.py` | programa principal | sí |
| `ca.crt` | CA del broker | sí (es un certificado público) |
| `prueba_led.py` | la prueba del LED del manual | sí |

El paquete incluye también `config_ejemplo.py` (plantilla sin secretos) y
`prueba_pack_en_pc.py` (la prueba que se puede ejecutar sin placa).

## 5. Comparación antes/después

| | Antes (11/12/2026, mañana) | Después (11/12/2026, noche) |
|---|---|---|
| Firmware | MicroPython 1.26.1 | MicroPython 1.29.0 |
| Grabación | `esptool` por línea de órdenes | Adafruit WebSerial ESPTool / Viper IDE |
| Copia de ficheros | `mpremote fs cp` | Viper IDE, árbol del dispositivo |
| `boot.py` | no existía | sí, solo diagnóstico |
| `main.py` | arrancaba siempre, en bucle | solo si `AUTARRANQUE = True` |
| REPL al conectar | ocupado por la barrera | libre por defecto |
| Recuperación | `mpremote` | Viper IDE o `mpremote` |
| Verificación en placa | 23/23 + 2/2 + 44/44 + cadena web | **pendiente** (sin placa) |

## 6. Cómo se recupera el proyecto en clase

1. Abrir `esp32/viper/GUIA-VIPER-IDE.md` y seguir el orden de la tabla.

2. Pegar los ocho ficheros en la placa con Viper IDE; `main.py`, el último.

3. Reiniciar y comprobar el banner de `boot.py` con la lista de ficheros.

4. Ejecutar `prueba_led.py` (la prueba del manual) y ver el LED de GPIO2.

5. Revisar `config.py`, arrancar la barrera a mano y comprobar el TLS.

6. Para la demo: `AUTARRANQUE = True`, reset, y la barrera arranca sola.

7. Apuntar los resultados en `ESTAT.md`.

## 7. Verificación hecha desde casa (11/12/2026, noche)

He ejecutado estas pruebas sin placa y sin navegador, en el PC de casa:

| Prueba | Resultado |
|---|---|
| `esp32/viper/prueba_pack_en_pc.py` | **60/60** en el disco; **57/57** y 2 avisos en un clon limpio, donde faltan `config.py` y `ca.crt` |
| Copias del paquete idénticas a los originales (sha256) | **8/8** |
| `esp32/prueba_en_pc.py` (servo con PWM falso) | **23/23** |
| `esp32/prueba_led_en_pc.py` (LED con Pin falso) | **2/2** |
| `mqtt/prueba_mini_broker.py` (protocolo MQTT) | **24/24** |
| `esp32/prueba_mqtt_en_pc.py`, escenario CPython | **14/14** |
| Sintaxis de los nueve `.py` del paquete | correcta |

`prueba_mqtt_en_pc.py` completo no se ha podido ejecutar aquí porque este PC no
tiene el binario `micropython`; los escenarios de MicroPython y TLS se
ejecutaron el 11/12/2026 en el portátil de clase (44/44). No se presentan como
repetidos.

También he corregido un fallo de portabilidad de `esp32/arranca_en_pc.py`: en
Windows `__file__` trae `\` y el lanzador no encontraba `machine_falso` ni
`mqtt_min`. Ahora normaliza el separador y el escenario CPython se puede
ejecutar en los dos sistemas.

## 8. Lo que queda por verificar en la placa

No he podido comprobar nada de esto: hace falta la placa delante.

- [ ] Que Viper IDE liste los ocho ficheros y los guarde en el dispositivo.

- [ ] Que `boot.py` imprima la lista y que el REPL quede libre con
      `AUTARRANQUE = False`.

- [ ] Que el LED de GPIO2 parpadee con `prueba_led.py`.

- [ ] Que el servo de GPIO13 gire con el firmware nuevo.

- [ ] Que el TLS de 1.29.0 valide el certificado del broker (el código prueba
      `ssl.SSLContext` y, si no existe, `ssl.wrap_socket`; en 1.26.1 funcionó
      por la segunda vía).

- [ ] Que el reloj sincronice por NTP en la red de clase.

- [ ] Que una orden desde la web abra la barrera y se cierre a los 5 s.

## 9. Reglas que se adoptan

- **La placa no es la única copia.** El código vive en el repositorio; la placa
  es un destino, no un backup.

- **Antes de borrar, probar `os.listdir()` y Ctrl-C.** Un borrado no es la
  primera opción; es la última, cuando el sistema de ficheros está corrupto.

- **`AUTARRANQUE = False` mientras se inspecciona.** El arranque automático se
  reserva para la demo y el vídeo.

- **La copia de la flash no es una copia de los ficheros.** Sirve para volver al
  firmware de fábrica, no para recuperar el proyecto.

- **Los secretos no se suben.** `config.py` va en `.gitignore`; la contraseña
  del WiFi y la del broker no se pegan en la documentación.

## 10. Referencias

- Manual del Moodle: `Projecte/_moodle/PROJECTE 1 - Curs 26-27/83099-Manual
  Instal-lacio Micropython en ESP32/contingut.txt`.
- Firmware: <https://micropython.org/resources/firmware/ESP32_GENERIC-20260824-v1.29.0.bin>.
- Grabador: <https://adafruit.github.io/Adafruit_WebSerial_ESPTool/>.
- IDE: <https://viper-ide.org/>.
- Guía de la placa: `esp32/LEEME-PLACA.md`.
- Guía de clase: `esp32/viper/GUIA-VIPER-IDE.md`.
- Estado del sprint: `ESTAT.md`.
