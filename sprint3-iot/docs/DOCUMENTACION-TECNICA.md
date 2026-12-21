# Documentación técnica · Sprint 3 (IOT) · Tarraco Parkings

**ASIX2 0379 · Grupo 6 · Sprint 3 · Barrera IoT con ESP32 y MQTT**
Estado del documento: diseño decidido, código escrito y pruebas medidas el
10/12/2026 en el portátil y el 11/12/2026 en la VM con el broker real. Los
huecos que dependen de la placa o de la cámara siguen marcados como PENDIENTE.
Última actualización: 15/12/2026 (cámara del navegador, §7.6; procedimiento de
firmware y carga de scripts con Chrome, §6.8).

> **Nota de formato (TRAMPA 66).** Este `.md` es la fuente del documento, no el
> documento que se entrega. El PDF del 0379 va en formato APA y no lo genera
> ningún conversor por defecto: hay que pasar el texto por
> `Maquinas/_tools/entrega.py` con `entrega.apa(doc)` y
> `entrega.capcalera_i_peu_apa(doc)` (Arial o Liberation Sans 12 pt, interlineado
> 1,5, justificado, nada por encima de 18 pt, logo en la cabecera y grupo más
> número de página en el pie) y validar el resultado con
> `python3 Maquinas/_tools/valida_apa.py documento.pdf`. La plantilla de
> `entrega.py` sin `apa()` sale en Calibri 10,5 y títulos de 30 pt, y eso es un
> suspenso. La especificación completa está en `Projecte/FORMAT-APA.md`.

---

## 1. Introducción y objetivos

El Sprint 3 cierra el proyecto de Tarraco Parkings con la pieza que faltaba:
una barrera física que obedece a la aplicación. Hasta el Sprint 2 la entrada se
simulaba con un formulario donde el vigilante tecleaba la matrícula; ahora la
barrera tiene que abrirse sola cuando el sistema decide que el vehículo puede
pasar.

El objetivo general es demostrar el circuito completo: se lee una matrícula, la
aplicación comprueba que el vehículo tiene una reserva en curso y pagada, y si
es así manda una orden por MQTT que abre la barrera. Todo el tramo de red va
cifrado y autenticado, porque el enunciado pide expresamente usuario,
contraseña, ACL y encriptación.

Los objetivos concretos son cuatro:

1. Instalar y configurar un broker MQTT dentro del despliegue Docker que ya
   existe, sin romperlo ni duplicar la red.
2. Publicar las órdenes de apertura desde la aplicación y recibirlas en la
   barrera, con un tema por parking.
3. Programar el ESP32 en MicroPython: LED de comprobación, servo de la barrera y
   cliente MQTT con TLS.
4. Documentar el diseño, las pruebas y las limitaciones, con bibliografía en
   APA 7.

**PENDIENTE:** fecha real de la demostración y reparto definitivo de tareas
entre los tres miembros (ver `pla/PLANIFICACION.md`).

## 2. Arquitectura

Tres piezas y dos saltos de red. La aplicación no habla MQTT: habla HTTP con un
puente pequeño que sí sabe MQTT. Así el PHP no necesita extensiones nuevas y el
puente se puede probar y reiniciar sin tocar el contenedor de la aplicación.

```
   +---------------------------+            +-------------------------+
   |  Aplicación PHP 8.2       |   HTTP     |  Puente (Python 3)      |
   |  tarraco-app              | ---------> |  pont_barrera.py        |
   |  AccessControl::entrada() |  :8099     |  POST /obre             |
   +---------------------------+            +------------+------------+
                                                        |
                                                        | MQTT sobre TLS
                                                        | QoS 1, usuario tarraco-app
                                                        v
                                            +-------------------------+
                                            |  Broker Mosquitto 2     |
                                            |  tarraco-mqtt:8883      |
                                            |  usuario + contraseña   |
                                            |  ACL por tema           |
                                            +------------+------------+
                                                         |
                                     tarraco/barrera/1/obre (TLS, QoS 1)
                                                         |
                                            +------------v------------+
                                            |  ESP32 con MicroPython  |
                                            |  o simulador_barrera.py |
                                            |  servo 0 a 90 grados    |
                                            |  LED de estado          |
                                            +-------------------------+
```

El retorno también existe, aunque el Sprint 3 no lo necesita para abrir: la
barrera publica `tarraco/barrera/<parking>/estado` como retained y
`tarraco/barrera/<parking>/evento` cada vez que se abre o se cierra. Con eso la
aplicación puede enseñar el estado real de la barrera sin preguntar. El
protocolo que hay en medio es MQTT, especificado por OASIS (2019).

Las tres piezas comparten la red Docker `tarraco-parkings_tarraco`, que ya crea
el stack del Sprint 2. El broker se levanta con su propio
`docker-compose.mqtt.yml` y se engancha a esa red como red externa.

El puente corre **en el host**, no en la red Docker, y la aplicación lo llama
por `host.docker.internal:8099` (decisión A del apartado 8, medida el
11/12/2026). Queda dibujar el diagrama definitivo para el PDF.

## 3. Tecnologías utilizadas

| Tecnología | Versión | Para qué |
|---|---|---|
| PHP | 8.2 sobre Apache (`php:8.2-apache`) | aplicación del Sprint 2; aloja el gancho que manda la orden |
| MariaDB | 10.11 | reservas, vehículos y registro de accesos |
| Docker Engine y Compose | Compose v2 (versión de la VM por confirmar) | despliegue de la aplicación y del broker |
| Eclipse Mosquitto | 2.x (`eclipse-mosquitto:2`) | broker MQTT con TLS, usuario y ACL |
| Eclipse Paho | `paho-mqtt` 2.x | cliente MQTT en Python del puente y del simulador |
| Python | 3.12 (3.10 o superior sirve) | puente HTTP, simulador y guion de credenciales |
| OpenSSL | 3.0 (`openssl` del sistema) | CA propia, certificado de servidor y contraseñas al azar |
| MicroPython | 1.22.1 en el PC (puerto unix); binario del ESP32 por confirmar | firmware del ESP32 |
| ESP32 | placa por confirmar (DevKit / WROOM-32) | hardware de la barrera |
| Servo | SG90 o similar, 0 a 90 grados | movimiento de la barrera |
| LED | GPIO2, el de la propia placa (o uno externo con 330 Ω) | parpadeo de arranque y encendido mientras la barrera está abierta |
| curl | el del sistema | pruebas del puente |
| Tesseract y Pillow | 5.3.4 y 12.3.0, instalados y probados; sin OpenCV | lectura de matrícula sobre imagen |

Las versiones de MicroPython y de la placa son las dos únicas que no se pueden
fijar sin tener el hardware delante.

Docker y Compose están medidos en la VM el 11/12/2026: **Docker 29.1.3** y
**Compose 2.40.3**. La versión de MicroPython que se flashee es lo único que
queda por fijar, y depende de la placa.

## 4. Servidor MQTT

### 4.1 Temas

Un tema por parking y por tipo de mensaje, para que la ACL pueda ser fina. La
forma de los temas sigue la especificación de OASIS (2014):

| Tema | Quién publica | Quién se suscribe | QoS | Retenido |
|---|---|---|---|---|
| `tarraco/barrera/<parking>/obre` | `tarraco-app` | `barrera-sim` y el ESP32 | 1 | no |
| `tarraco/barrera/<parking>/estado` | `barrera-sim` y el ESP32 | `tarraco-app` | 1 | sí |
| `tarraco/barrera/<parking>/evento` | `barrera-sim` y el ESP32 | `tarraco-app` | 1 | no |

`<parking>` es el identificador numérico de la tabla `PARKING`, el mismo que
recibe `AccessControl::entrada()`. Se usa el número y no el nombre para que el
tema no dependa de acentos ni de espacios.

El mensaje de orden es un JSON pequeño:

```json
{"accion": "abrir", "matricula": "1234ABC", "ts": "2026-12-09T17:20:31+00:00"}
```

El de estado es el que se guarda retenido:

```json
{"barrera": "sim", "estado": "abierta", "matricula": "1234ABC", "parking": 1, "ts": "2026-12-09T17:20:31+00:00"}
```

### 4.2 Por qué QoS 1 y qué se retiene

QoS 1 garantiza que el mensaje llega al menos una vez y que el broker confirma
con un PUBACK. Es el compromiso razonable para una orden de apertura: QoS 0
puede perderla y QoS 2 añade una ronda más que no cambia nada práctico, porque
abrir dos veces la misma barrera no tiene consecuencias.

Solo se retiene el estado. Así, cuando la aplicación se suscribe, recibe de
inmediato cómo está la barrera, sin esperar al siguiente evento. La orden no se
retiene a propósito: una orden retenida se volvería a entregar al reconectar la
barrera y la abriría sin que nadie lo haya pedido.

La persistencia del broker está activada (`persistence true`, en el volumen
`tarraco-mqtt-data`) para que los retained sobrevivan a un reinicio del
contenedor.

**PENDIENTE:** medir en la demo cuánto tarda la orden desde el clic hasta el
servo, y anotarlo como dato de la prueba 19 del apartado 9.

## 5. Seguridad

La seguridad es la fase 5 del enunciado y tiene tres capas. Ninguna sobra.

### 5.1 Usuario y contraseña

`allow_anonymous false` en los dos listeners. Sin usuario no se entra, y la
contraseña no se guarda en claro: `mosquitto_passwd` escribe un hash PBKDF2 en
`mosquitto/passwd`, que va con `chmod 600`. Las contraseñas se generan o se
piden al ejecutar `crea-credencials.sh` y no aparecen en ningún fichero del
repositorio.

### 5.2 ACL por tema

| Usuario | Puede escribir | Puede leer |
|---|---|---|
| `tarraco-app` | `tarraco/barrera/+/obre` | `tarraco/barrera/+/estado`, `tarraco/barrera/+/evento` |
| `barrera-sim` | `tarraco/barrera/+/estado`, `tarraco/barrera/+/evento` | `tarraco/barrera/+/obre` |
| `admin-lab` | `tarraco/#` | `tarraco/#` |

La separación importa: una barrera comprometida no puede publicar órdenes de
apertura para las demás, y la aplicación no puede inventarse estados. La cuenta
`admin-lab` existe solo para las pruebas a mano con `mosquitto_sub` y
`mosquitto_pub`, y se limita a `tarraco/#` en lugar de `#` para no dar acceso a
`$SYS` ni a temas futuros.

### 5.3 TLS

Los dos listeners (8883 y 9001) usan `cafile`, `certfile` y `keyfile` con una CA
propia, generada con las utilidades de OpenSSL Project (s. f.). El cliente
verifica el certificado del servidor siempre:
`require_certificate false` afecta al certificado del cliente, no a la
verificación de la cadena. El certificado del servidor lleva
`subjectAltName = DNS:localhost, DNS:tarraco-mqtt, DNS:tarraco-mqtt.local, DNS:a204-102.local, IP:127.0.0.1, IP:192.168.98.16`,
así que vale tanto por nombre como por IP. El 18/12/2026 se añadieron
`DNS:tarraco-mqtt.local` (el nombre fijo del broker; lo contesta el respondedor
mDNS del portátil, `tools/descubre_broker.py`) y `DNS:a204-102.local` (el
nombre del portátil) para que el ESP32 encuentre el broker por nombre sin
depender de la IP, que cambia con la red (`pedro`, `dlink`, ...); el firmware
resuelve el nombre por mDNS y verifica el certificado contra él
(`server_hostname`). Se re-firmó el mismo `server.crt` con la CA que ya había:
el `ca.crt` de la placa no cambió.

El certificado de cliente se descarta a propósito: el ESP32 tendría que llevar
una clave privada en su memoria y el proyecto no gana nada con eso. La identidad
del cliente la resuelve el par usuario y contraseña sobre un canal ya cifrado.

### 5.4 Por qué no hay 1883 en claro

Un puerto 1883 abierto anula las otras dos capas: cualquiera en la red podría
leer las órdenes, ver las contraseñas en el CONNECT y publicar lo que quisiera
suplantando a la aplicación. Como el enunciado pide encriptación, 1883 no se
abre nunca, ni siquiera para depurar. Para depurar está `mosquitto_sub` dentro
del propio contenedor y con `--cafile`.

**PENDIENTE:** decidir si el certificado del servidor se renueva a mano o desde
un cron, y anotar la fecha de caducidad (825 días desde su creación).

### 5.5 Lo que se comprobó en la VM (10/12/2026)

El broker se levantó en la VM `sprint2-ubuntu` con `eclipse-mosquitto:2`
(Mosquitto 2.1.4) y se probó con dos guiones que quedan en el repositorio:

- `mqtt/prueba_seguridad.sh` · **8/8**. Sin credenciales falla (código 5), con
  contraseña mala falla (5), sin `--cafile` falla por TLS (14), con credenciales
  y CA el mensaje va y vuelve, y la ACL hace su trabajo: `barrera-sim` no puede
  publicar órdenes y `tarraco-app` no puede inventarse estados.
- `mqtt/prueba_broker_real.py` · **13/13** (21/12/2026; 12/12 el 14/12), con el mismo cliente MQTT que va al
  ESP32 (`mqtt_min.py`): conecta por TLS con la CA del grupo, la orden llega a
  la barrera, el estado retenido llega a la aplicación, un suscriptor tardío
  recibe el retenido, una CA ajena se rechaza y sin usuario no se entra.

Dos fallos reales aparecieron al arrancar y están corregidos:

1. **El broker no arrancaba** (`Unable to open pwfile`). La imagen oficial
   arranca como root pero mosquitto se baja al usuario `mosquitto` (uid 1883), y
   el `passwd` lo creaba el contenedor como `root:600`. Ahora
   `crea-credencials.sh` cede el `passwd`, la clave del servidor y la ACL a
   uid 1883 con el modo mínimo, y el broker arranca limpio, sin avisos.
2. **`per_listener_settings true` estaba obsoleto** y obligaba a repetir
   `password_file`, `acl_file` y `allow_anonymous` en cada listener. Como los
   dos piden lo mismo, la configuración pasa a ser global: menos líneas, ninguna
   forma de dejar un listener sin reglas y sin el aviso de obsolescencia.

El criterio de T03 se verificó con `openssl s_client -verify_return_error`:
`Verification: OK`, con `IP Address:192.168.98.16` en el `subjectAltName`.

### 5.6 Seguridad de la aplicación web y autorización por rol

La aplicación web tiene su propio endurecimiento, documentado con medidas y
pruebas en `../sprint2/tarraco-parkings/docs/SEGURIDAD-APP.md`: CSP sin script
inline, HSTS, cookies `HttpOnly`/`Secure`/`SameSite=Lax`, CSRF con token y
`hash_equals` en todos los POST, contraseñas bcrypt coste 12 con política de
10+ caracteres, límite de 5 fallos en 15 minutos por cuenta y eventos
`TARRACO-SEC` para el SIEM.

Desde el **14/12/2026** el panel tiene cinco roles con ámbito comprobado en el
servidor en cada acción (`Auth::parkingsPermitidos()`, `tieneParking()`,
`puedeGestionarParking()`, `puedeEditarReservas()`, `puedeRegistrarAcceso()`):
`SUPERADMIN` (todo, también cuentas de administración), `ADMIN` (global, sin
cuentas), `ADMIN_PARKING` (solo parkings asignados), `AUXILIAR_PARKING`
(consulta y registra accesos en sus parkings) y `OPERADOR` (solo consulta).
Las listas, el panel y la auditoría se filtran por los parkings asignados, y
las denegaciones quedan como `permiso_denegado` en `logs/seguridad.log`.

Medido en la VM el 14/12/2026: `tests/e2e_client.py` **126/126**, incluidas
las secciones 10 y 10.b de roles y de intentos de saltarse el ámbito y la
sección 11 de defensas anti inyección (SQLi, XSS, caracteres de control,
métricas y traversal); `scripts/smoke-test.sh` **26/26**. Un POST sin token
CSRF devuelve **403** (antes Apache convertía el 419 en un 500).

### 5.7 Defensas contra inyección de código

- **SQL**: sentencias preparadas nativas (`ATTR_EMULATE_PREPARES => false`) en
  todas las consultas; ninguna variable de la petición se concatena al SQL; los
  `LIMIT` e `INTERVAL` son enteros acotados; los ids de la URL se convierten con
  `(int)`. Probado con `' OR '1'='1' --` en login y filtros.
- **XSS**: todo el HTML sale por `e()` con `ENT_QUOTES`; el JS usa `textContent`;
  CSP sin script inline; `quote.php` es JSON con `nosniff`; el PDF escapa
  paréntesis y quita saltos de línea; `/metrics.php` escapa `\`, `"` y `\n` en
  las etiquetas (antes un salto de línea en el nombre de un parking podía
  inyectar líneas).
- **Código y comandos**: sin `eval`, `exec`, `shell_exec`, `system`, `passthru`,
  `popen`, `proc_open`, `unserialize` ni `extract`; sin `include` con datos de
  la petición; `uploads/.htaccess` impide ejecutar scripts en la carpeta de
  subidas.
- **Rutas y cabeceras**: sin operaciones de fichero con rutas del usuario;
  `config/`, `src/` y `templates/` fuera del DocumentRoot y denegadas;
  `header('Location')` solo con rutas internas; el nombre del PDF se sanea.
- **Caracteres de control** rechazados en nombres, direcciones y descripciones
  de parking, administradores, vehículos y clientes.

`tests/check_injection.py` hace el análisis estático (40 PHP, sin hallazgos; se
validó por mutación) y `tests/e2e_client.py` sección 11 lo comprueba por HTTP
(23 comprobaciones). Detalle en
`../sprint2/tarraco-parkings/docs/SEGURIDAD-APP.md` §9.

## 6. Programación del ESP32 (MicroPython)

### 6.1 Qué se copia a la placa

Nueve ficheros, todos en la raíz del sistema de ficheros:

| Fichero | Papel |
|---|---|
| `barrera.py` | servo, ángulos y máquina de estados de la barrera; no sabe nada de red |
| `mqtt_min.py` | cliente MQTT 3.1.1 escrito a mano; sustituye al `umqtt` que no está instalado |
| `cliente_barrera.py` | programa principal: WiFi, MQTT, órdenes, estado y eventos |
| `config.py` | WiFi, broker, contraseña, parking, pin y `AUTARRANQUE`; **no se sube al repositorio** |
| `ca.crt` | certificado de la CA del broker, para verificar el servidor con TLS |
| `boot.py` | diagnóstico de arranque: versión, causa del reset y lista de ficheros; no bloquea |
| `main.py` | decide si arranca la barrera según `AUTARRANQUE`; por defecto no |
| `prueba_led.py` | la prueba del LED del enunciado; se ejecuta aparte, no como `main.py` |
| `prueba_servo.py` | la prueba del servo (0° → 90° → 0° en GPIO13), aparte del firmware |

`../esp32/config_ejemplo.py` es la plantilla de `config.py`. El `.gitignore` de
`sprint3-iot/` excluye `config.py`, `certs/` y `passwd`; el paquete de Viper
IDE tiene su propio `.gitignore` para la copia de `config.py`. El cableado, el
flasheo y el orden de las pruebas están en `../esp32/LEEME-PLACA.md`. El paquete
listo para enganchar en Viper IDE y su guía están en `../esp32/viper/`.

### 6.2 Firmware del servo

`barrera.py` es firmware real: usa `machine.PWM` a 50 Hz y calcula el pulso con
una regla de tres entre 0,5 ms (0°) y 2,5 ms (180°), con 90° como apertura. La
clase `Barrera` decide cuándo abrir y cerrar, reinicia el temporizador si llega
otra orden mientras está abierta y se cierra sola al cumplirse el tiempo. No
publica nada: eso lo hace el programa principal, para poder probarla sola.

La comprobación del LED de la fase 1 está en `prueba_led.py`: enciende y apaga
GPIO2 tres veces. El firmware de la barrera usa ese mismo LED como indicador de
estado: parpadea al arrancar y queda encendido mientras la barrera está
abierta. Va aparte porque el LED es una prueba del montaje, no parte
del control de la barrera.

### 6.3 Cliente MQTT escrito a mano

En la placa no hay `umqtt.simple`, así que `mqtt_min.py` implementa lo que el
proyecto necesita de MQTT 3.1.1 (MicroPython, s. f.): CONNECT con usuario y contraseña, PUBLISH QoS 0
y 1 con PUBACK, SUBSCRIBE/SUBACK, recepción de PUBLISH con PUBACK, PING y TLS
con verificación del certificado. No implementa QoS 2, will ni sesiones
duraderas; la reconexión la decide el bucle del firmware.

El mismo fichero corre en CPython y en MicroPython. Esa compatibilidad obligó a
resolver tres diferencias del `ssl` de MicroPython, comprobadas ejecutando:

1. El `SSLSocket` no tiene `send`/`recv`, sino `write`/`read`.
2. `read(n)` intenta rellenar `n` bytes y pierde lo leído si el socket expira a
   mitad.
3. Un `read` que expira deja el socket TLS inservible para escribir: el
   siguiente `write` devuelve `-110`.

Hay una cuarta diferencia que no es del `ssl` sino del reloj: el ESP32 arranca
el 1 de enero de 2000 y el certificado del broker se emitió en 2026, así que
mbedtls lo rechaza por «not yet valid». Por eso `cliente_barrera.py` sincroniza
el RTC con `ntptime` antes de conectar cuando hay TLS. En el PC no hace falta y
el módulo no existe, así que su ausencia se trata como normal. Este fallo no se
puede ver en las pruebas del portátil: solo aparece en la placa.

La solución al `ssl` es esperar con `poll` a que haya datos, pasar el socket
crudo a no bloqueante y drenar con `read(1)` hasta que devuelve vacío. Así no se pierden
los paquetes que mbedtls ya tenía descifrados y las escrituras posteriores
siguen funcionando. En el ESP32 hay que confirmar que el binario de `ssl` se
comporta igual; si no, el cliente funciona por TCP y el TLS se prueba en el PC.

### 6.4 Temas y mensajes

El firmware se suscribe a `tarraco/barrera/<parking>/obre` y publica
`tarraco/barrera/<parking>/estado` (retenido) y
`tarraco/barrera/<parking>/evento`. La orden que acepta es la misma que manda el
puente:

```json
{"accion": "abrir", "matricula": "4821KJM", "ts": "2026-12-10T16:09:38"}
```

Si la orden no trae matrícula, o la acción no es `abrir` ni `cerrar`, no mueve
el servo y lo deja escrito en la consola. El estado que publica lleva
`barrera: "esp32"`, `parking`, `estado`, `matricula` y `ts`.

### 6.5 Lo que está probado y lo que no

En el PC, con el mismo `barrera.py` y un `machine` falso:

- **23 comprobaciones** de ángulos, pulsos, rechazo de órdenes y cierre
  automático, con CPython y con MicroPython.
- **44 comprobaciones** de integración: el firmware real bajo MicroPython (TCP),
  bajo CPython (TCP) y bajo MicroPython con TLS y certificado verificado. En los
  tres casos se comprueba el estado retenido, la orden, el pulso de 90°, el
  cierre, el pulso de 0°, los eventos y que una orden de otro parking no llega.
- **2 comprobaciones** de la secuencia del LED con un Pin falso.

**Probado en la placa el 11/12/2026.** ESP32-D0WD-V3 de 4 MB, MicroPython
1.26.1 y un SG90 en GPIO13. Resultados medidos:

| Comprobación | Resultado |
|---|---|
| Flasheo de MicroPython 1.26.1 | correcto; el REPL responde |
| WiFi al AP de campo | conecta, 192.168.98.65, RSSI −62 dBm |
| Reloj por NTP | sincroniza y el certificado deja de rechazarse |
| TLS con la CA del grupo | verificado, TLS 1.2 |
| Suscripción a `tarraco/barrera/1/obre` | SUBACK QoS 1 |
| El servo gira | 0° → 90° → 0°, con el pulso de 50 Hz del firmware |
| El LED de GPIO2 enciende y apaga | confirmado a ojo, seis parpadeos en dos tandas |
| Orden desde la web (entrada autorizada) | la barrera abre y vuelve a cerrar |

```bash
# Ejecutado el 11/12/2026 con la placa del aula.
python3 -m esptool --port /dev/ttyUSB0 --baud 460800 erase-flash
python3 -m esptool --port /dev/ttyUSB0 --baud 460800 write-flash 0x1000 \
    ESP32_GENERIC-20250911-v1.26.1.bin
```

Antes de flashear se copió la flash original entera (4 MB) y se guardó su
sha256, de modo que la placa se puede devolver a su estado anterior.

> **Estas medidas son del firmware 1.26.1.** El 11/12/2026, al final de la
> clase, la placa se borró y se reflasheó con MicroPython **1.29.0** para poder
> verla en Viper IDE. Con 1.29.0 se re-verificaron el LED y el servo el
> 14/12/2026 (ver §6.7 y `ESTAT.md`); quedan pendientes de repetir la orden
> desde la web y el TLS con el firmware de reintentos del 21/12/2026.

### 6.6 Cinco defectos que solo aparecen con hardware

El mismo firmware pasaba las 44 comprobaciones del PC y falló en la placa por
cinco motivos distintos, todos corregidos:

1. `ntptime.sntp_sync` no existe en MicroPython 1.26.1. El reloj se quedaba en
   2000 y mbedtls rechazaba el certificado por «starts in the future». Se usa
   `ntptime.settime()`, presente en todas las versiones.
2. `time.time()` no sirve para medir plazos en el ESP32: es la hora del RTC y
   salta al sincronizar por NTP, de modo que un plazo calculado antes del
   salto queda en el pasado y la espera termina sin leer. Se sustituyó por
   `time.ticks_ms()` y `time.ticks_diff()`, monótonos.
3. `ETIMEDOUT` vale 116 en el ESP32 y −116 con mbedtls; no estaba entre los
   códigos de «todavía no hay datos», así que un timeout se interpretaba como
   conexión perdida.
4. `recv()` devuelve `None` al expirar, no `b""`; el código lo trataba como
   cierre del broker.
5. Un timeout de lectura deja el socket TLS inservible para escribir (−116).
   Se midieron los tres modos y solo funcionan el no bloqueante y `poll`; el
   cliente ahora espera con `poll` y lee sin bloquear.

Estos cinco puntos son la razón de que la sección 6.5 dijera «pendiente de
probar»: sin placa no se podían ver, y ahora están medidos y documentados en
`esp32/LEEME-PLACA.md` §7.b.

### 6.7 Cambio de firmware y despliegue con Viper IDE (11/12/2026)

Al final de la clase del 11/12/2026, la placa se conectó a Viper IDE
(`https://viper-ide.org/`) para verla en la plataforma que usa el módulo. El
explorador de ficheros no mostró los ficheros y se borró la flash; después se
grabó **MicroPython 1.29.0** (`ESP32_GENERIC-20260824-v1.29.0.bin`). El
sistema de ficheros quedó vacío.

El código no se perdió: está en el repositorio y en el disco. Lo que se perdió
fue el estado de la placa. La copia `flash-original-20261211.bin` es del
firmware original de fábrica, no de los ficheros del proyecto. El registro
completo, con la hipótesis de por qué no se veían los ficheros, está en
`CANVI-FIRMWARE-20261211.md`.

El despliegue cambia de `mpremote` a **Viper IDE** y el arranque se hace
explícito:

- `boot.py` solo imprime diagnóstico (versión, causa del reset y lista de
  ficheros). No conecta WiFi ni se queda en bucle, así que el REPL queda libre.
- `main.py` lee `AUTARRANQUE` de `config.py`. Con `False` (valor por defecto)
  no importa siquiera `cliente_barrera`; con `True` arranca la barrera como
  antes y Ctrl-C devuelve el REPL.
- El paquete con los ocho ficheros y la guía de clase está en
  `../esp32/viper/`.

Esta decisión cambia el comportamiento por defecto: se pierde el «se enchufa y
funciona» y se gana que la placa sea inspeccionable. Para la demo y el vídeo se
pone `AUTARRANQUE = True`; para revisar el proyecto en clase, `False`.

La verificación sin placa del 11/12/2026 dio 60/60 en
`esp32/viper/prueba_pack_en_pc.py`, 23/23 del servo, 2/2 del LED, 24/24 del
broker mínimo y 14/14 del escenario CPython de integración. Las pruebas que
necesitan la placa (LED y servo físicos, TLS de 1.29.0 y una orden desde la
web) quedan pendientes para la primera sesión.

El **procedimiento paso a paso** para actualizar el firmware y cargar los
scripts desde Chrome (requisito de la entrega recalcado por el profesor el
15/12/2026) está en §6.8.

### 6.8 Actualizar el firmware a MicroPython y cargar los scripts con Chrome (requisito de la entrega)

El profesor ha recalcado que la documentación de entrega tiene que explicar
**cómo se actualiza el firmware del ESP32 para usar MicroPython** y **cómo se
ponen los scripts dentro del ESP32 usando la web con Chrome**. Esta sección es
la que pasa al documento final; los pasos son los del manual de Moodle
(`83099-Manual Instal-lacio Micropython en ESP32`) y los que se siguieron en
clase el 11/12/2026. El detalle de la sesión está en
`CANVI-FIRMWARE-20261211.md`; la guía de aula, en
`../esp32/viper/GUIA-VIPER-IDE.md`.

Qué hace falta: un PC con **Chrome o Edge de escritorio** (los dos usan
WebSerial; Firefox y Safari no lo traen), un **cable USB de datos** —no uno de
solo carga— y la placa ESP32 (DevKit con ESP32-D0WD-V3 y 4 MB de flash). La
placa aparece como un puerto serie (`/dev/ttyUSB0` en Linux con el chip CH340,
`COM3`/`COM4` en Windows).

#### A. Grabar el firmware de MicroPython

1. **Descargar el firmware** de <https://micropython.org/download/ESP32_GENERIC/>:
   variante genérica de ESP32 con 4 MB de flash, fichero
   `ESP32_GENERIC-20260824-v1.29.0.bin` (la versión que quedó en la placa el
   11/12/2026; antes iba la 1.26.1, `ESP32_GENERIC-20250911-v1.26.1.bin`).
2. **Grabarlo desde el navegador** con el Adafruit WebSerial ESPTool:
   <https://adafruit.github.io/Adafruit_WebSerial_ESPTool/>.
   - **Connect** y elegir el puerto de la placa (si hay dos, el que no sea
     Bluetooth).
   - **Erase** (borra la flash entera; se pierde lo que hubiera en la placa,
     por eso el código vive en el repositorio).
   - Elegir el `.bin` descargado y **Program** en la dirección `0x1000`
     (el valor que trae por defecto). Esperar a que diga que ha terminado.
3. **La alternativa por línea de órdenes** es `esptool`, la que se usó con la
   1.26.1; hace lo mismo y sirve de comprobación:

   ```bash
   python3 -m esptool --port /dev/ttyUSB0 --baud 460800 erase-flash
   python3 -m esptool --port /dev/ttyUSB0 --baud 460800 write-flash 0x1000 \
       ESP32_GENERIC-20260824-v1.29.0.bin
   ```

4. **Comprobar en el REPL** (en Viper IDE o con `mpremote`):

   ```python
   import sys
   print(sys.implementation.version)
   ```

   Tiene que decir `(1, 29, 0)`.

#### B. Poner los scripts en la placa con Chrome (Viper IDE)

1. Abrir <https://viper-ide.org/> en **Chrome o Edge** y pulsar **Connect**;
   elegir el puerto de la placa.
2. Buscar el **árbol de ficheros del dispositivo** (la raíz `/`), no el
   *workspace* del navegador. Si solo se ve el workspace, cambiar de pestaña o
   de panel.
3. Si la placa viene de una versión anterior con la barrera arrancada, pulsar
   **Stop** o enviar `Ctrl-C` en el terminal.
4. Crear cada fichero con el nombre **exacto** (minúsculas, guion bajo, sin
   espacios), pegar su contenido y **guardarlo en la placa**, no solo en el
   workspace. El paquete listo está en `../esp32/viper/` y el orden es:

   | Orden | Fichero | Papel |
   |---|---|---|
   | 1 | `config.py` | WiFi, broker, contraseña, `AUTARRANQUE` (copia de `config_ejemplo.py`; no se sube al repositorio) |
   | 2 | `barrera.py` | servo, ángulos y máquina de estados |
   | 3 | `mqtt_min.py` | cliente MQTT 3.1.1 |
   | 4 | `cliente_barrera.py` | programa principal |
   | 5 | `ca.crt` | CA del broker para el TLS |
   | 6 | `prueba_led.py` | la prueba del LED de GPIO2 del manual |
   | 7 | `prueba_servo.py` | 0° → 90° → 0° en GPIO13 |
   | 8 | `boot.py` | diagnóstico de arranque; no bloquea |
   | 9 | `main.py` | **el último**: decide si arranca la barrera |

5. **Reiniciar la placa** (botón *Reset* de Viper IDE, `Ctrl-D` en el terminal
   o el botón EN). En el terminal sale la cabecera de `boot.py` y `main.py`:
   `[BOOT] MicroPython 1.29.0`, la lista de ficheros de `/` y
   `[MAIN] MicroPython listo. AUTARRANQUE = False`. Con `AUTARRANQUE = False`
   (valor por defecto) el REPL queda libre; para la demo y el vídeo se pone
   `AUTARRANQUE = True` en `config.py` y la barrera arranca sola al darle
   corriente.
6. **Probar que funciona** con `prueba_led.py` (GPIO2, el LED azul de la
   DevKit), que es el programa que pide el manual de Moodle: se ejecuta desde
   el REPL con `import prueba_led` o pegando su contenido en la consola.

La copia también se puede hacer por línea de órdenes con `mpremote`, como
hasta el 11/12/2026:

```bash
mpremote connect /dev/ttyUSB0 fs cp esp32/barrera.py :barrera.py
# ... igual para mqtt_min.py, cliente_barrera.py, config.py, ca.crt y main.py
```

No se usó en la última clase porque la plataforma que pide el módulo es Viper
IDE; las dos formas dejan los mismos nueve ficheros en `/`.

## 7. Lectura de matrícula

### 7.1 La decisión: Pillow y Tesseract, sin OpenCV

En el portátil de clase se midió lo que hay: Tesseract 5.3.4 con los idiomas
`eng` y `osd`, Pillow 12.3.0 y **ni OpenCV, ni numpy, ni pytesseract, ni
cámara**. Con ese punto de partida, la ruta elegida es Pillow para el
preprocesado y Tesseract por subproceso (Smith, 2007); OpenCV (Bradski, 2000)
habría sido la alternativa clásica, pero no está instalado y el preprocesado
necesario cabe en Pillow. No hace falta instalar nada más y se
puede probar hoy; EasyOCR habría traído PyTorch y una descarga de modelos, y una
librería ALPR habría añadido una dependencia que no se puede instalar sin red.

### 7.2 Cómo lee una matrícula

`matriculas/lee_matricula.py` hace, por cada imagen:

1. Corrige la orientación EXIF (las fotos de móvil vienen giradas).
2. Reduce a 1200 px de ancho si la imagen es mayor: Tesseract va mejor entre
   300 y 1000 px para una línea de texto.
3. Pasa a gris y recorta. Prueba **cuatro recortes** distintos, del más ajustado
   al de la imagen entera.
4. Binariza con un umbral simple.
5. Llama a Tesseract con **tres modos** (`--psm 7`, `8` y `13`) y una lista
   blanca de cifras y consonantes: `0123456789BCDFGHJKLMNPRSTVWXYZ`. Sin vocales,
   sin Q y sin Ñ, que una matrícula española no usa.
6. Valida el resultado con la expresión `^[0-9]{4}[BCDFGHJKLMNPRSTVWXYZ]{3}$` y
   se queda con el primer recorte y modo que da una matrícula válida.

El recorte es lo que más mejora el resultado: en la prueba del 9/12, sin
recortar Tesseract leía «[4821 KjM |» y recortando leía «4821KJM». El marco de
la matrícula se confunde con una letra.

### 7.3 Resultados medidos

`matriculas/prueba_lee_matricula.py` genera seis matrículas con tipografías de
trazo grueso, mete rotación y desenfoque en la mitad y las pasa por el lector:

```
aciertos: 6/6 (mínimo exigido 5)
```

La primera versión dio **2 de 6**. La causa no era el lector: entre las 2030
tipografías del sistema había decorativas y la prueba usaba cualquiera. Al
limitar la prueba a tipografías legibles y probar cuatro recortes, subió a 6 de
6. La lección es que el recorte y la calidad de la imagen importan más que el
motor de OCR.

### 7.4 Lo que no se ha probado

- **Letra escrita a mano de verdad.** No se puede simular con una tipografía:
  hace falta una foto de un papel con rotulador.
- **Cámara física en clase.** El PC del aula no tiene webcam; desde el 15/12 la
  captura en vivo se hace con la cámara del dispositivo que abre la web (ver
  7.6) y se ha medido con cámaras falsas de Chrome y Firefox, no con una webcam
  o un móvil de verdad.
- **Poca luz, reflejos o matrícula en ángulo.** Se probarán con fotos de móvil.

Sin cámara también vale hacer la foto con el móvil, copiarla al SSD y pasarla
por el lector. Si se graba un vídeo, `ffmpeg` extrae fotogramas y se pasan uno
a uno; así se puede medir con `--fotos`.

### 7.5 Cómo entra en el circuito

`pont/circuito_local.py` usa el lector como primer paso: si no hay foto, genera
una matrícula de ejemplo con Pillow; lee la matrícula; comprueba que está en la
lista de pagadas —en la VM eso lo hace `AccessControl` contra MariaDB— y, si lo
está, publica la orden. El caso denegado también está probado: una matrícula que
no ha pagado no publica nada.

### 7.6 La cámara del navegador (15/12/2026)

La página que usa el lector en directo es `app/public/camara.php`, enlazada en
el menú de administración (*Cámara*) y desde *Control de acceso* → *Leer con la
cámara*. **Es solo para cuentas de administración que pueden registrar accesos**
(`SUPERADMIN`, `ADMIN`, y `ADMIN_PARKING`/`AUXILIAR_PARKING` en sus parkings):
un cliente con sesión abierta acaba en el login de administración, y el menú
del cliente ya no tiene *Cámara*. El cliente sigue usando el formulario de
*Control de acceso* para sus vehículos. No hace falta cámara en el servidor: la
pone el dispositivo que abre la web, sea un portátil o un móvil, con
`navigator.mediaDevices.getUserMedia`. La página solo funciona por HTTPS,
porque los navegadores no dan la cámara en una conexión en claro (salvo
`localhost`).

El camino de una matrícula es este:

```
portátil / móvil (Chrome o Firefox)
  camara.php + js/camara.js
     getUserMedia -> <video> -> recorte de la guía en <canvas> -> JPEG
                                    |
                                    | POST /ocr.php  (_csrf + foto)
                                    v
  tarraco-app (PHP 8.2)
     ocr.php -> HTTP + X-Tarraco-Token -> ocr/servidor_ocr.py :8098 (VM)
                                              -> matriculas/lee_matricula.py
                                                 (Pillow + Tesseract)
     js/camara.js <- {"ok": true, "matricula": "4821KJM"}
     2 lecturas iguales en 5 s
     POST /api/acceso.php -> AccessControl::entrada() / salida()
                              -> avisarBarrera() -> puente -> MQTT -> barrera
```

Las piezas nuevas de la aplicación:

- **`camara.php`**: selector de parking y de movimiento (entrada o salida),
  `<video>` con un recuadro guía encima y panel de resultado. Empieza con
  `Auth::checkAdmin()`: solo entra administración, y solo los parkings en los
  que ese rol puede registrar accesos. Un `OPERADOR` ve el aviso de «solo
  consulta» y no el reproductor; una cuenta sin parkings asignados, el aviso de
  «sin parkings».
- **`js/camara.js`**: pide la cámara, elige la trasera en móvil
  (`facingMode: { ideal: "environment" }`), permite cambiar de cámara si hay
  varias y traduce los errores del navegador (permiso denegado, cámara ocupada,
  ninguna cámara, página sin HTTPS). Captura cada ~1,5 s el **recorte del
  recuadro** —coordenadas calculadas sobre el rectángulo que ocupa de verdad el
  vídeo, no sobre el elemento—, lo manda a `/ocr.php` y acepta la matrícula
  cuando la misma sale **dos veces en 5 s**; entonces llama a
  `/api/acceso.php` y muestra el resultado sin recargar. Después se detiene
  hasta *Nueva lectura*; el vídeo sigue encendido hasta *Apagar cámara* o hasta
  salir de la página. No usa `innerHTML` para nada.
- **`ocr.php`**: exige sesión de administración con permiso de registrar
  accesos (si no, `403 {"ok": false, "motivo": "sin_permiso"}`, también para un
  cliente con sesión), token CSRF, archivo de hasta 2 MB y formato reconocido
  por `getimagesize` (JPEG, PNG, WEBP o BMP). Llama al servicio OCR con
  `X-Tarraco-Token`, con tiempos de espera cortos y sin proxy ni
  redirecciones, y revalida la matrícula con
  `^[0-9]{4}[BCDFGHJKLMNPRSTVWXYZ]{3}$`. Tope de 120 lecturas por minuto y
  sesión. La imagen no se escribe en disco: viaja del temporal de PHP al del
  servicio, que los borra.
- **`api/acceso.php`**: solo administración (`Auth::admin()`; si no, 403
  `sin_permiso`). Comprueba CSRF (`csrf_valido()`), exige
  `Auth::puedeRegistrarAcceso($idParking)` y llama a `AccessControl::entrada()`
  o `salida()` igual que el formulario; devuelve solo lo necesario para pintar
  el resultado: `ok`, `mensaje`, `matricula`, `barrera`, `reserva` y `exceso`.
  Si el movimiento se autoriza, `AccessControl` avisa al puente
  (`avisarBarrera()`) y la orden llega por MQTT a la placa o al simulador, que
  mueven el servo; la respuesta trae `barrera.enviada = true` cuando el puente
  aceptó la publicación.
- **`ocr/servidor_ocr.py`** (fuera de la aplicación, en la VM): `POST /lee`
  recibe los bytes de la imagen (tope 2 MB), reconoce el formato por los
  primeros bytes, la pasa por `leer_matricula()` en un directorio temporal y
  responde JSON. `GET /salud` comprueba que Tesseract está instalado. Dos
  lecturas a la vez como máximo; el token se compara con
  `hmac.compare_digest`. Se arranca con `tools/arranca_ocr.sh arranca` y
  escucha en el 8098 de la VM (el contenedor lo alcanza por
  `host.docker.internal`).

En seguridad, el cambio de cabecera es mínimo pero necesario:
`Permissions-Policy` pasa de `camera=(), microphone=()` a
`camera=(self), microphone=()` en `Security::headers()`; la CSP sigue siendo
`script-src 'self'`, y las dos rutas nuevas solo hablan JSON, con 403 si no hay
sesión de administración, si es un cliente o si el rol no puede registrar
accesos, y también si falta o no vale el CSRF.

En pantalla, la página es un `detail-grid` que se coloca en una columna por
debajo de 900 px. El recuadro guía va en porcentaje y con `aspect-ratio`, así
que sirve igual en un vídeo 16:9 de escritorio que en uno 3:4 de móvil; el
`canvas` recorta exactamente la zona de debajo de la guía. A partir de 640 px el
menú deja de estar pegado arriba, las tarjetas reducen relleno y los botones
ocupan su fila, con una altura mínima de 44 px para tocarlos con el dedo.

Al repasar todas las páginas con anchos de móvil salió un fallo anterior: una
tabla de 640 px dentro de una tarjeta hija de una rejilla (`grid` o
`detail-grid`) ensanchaba la columna y dejaba la tarjeta fuera de la pantalla.
Se arregló con `min-width: 0` en los hijos de las rejillas y
`grid-template-columns: minmax(0, 1fr)` en las columnas únicas. Resultado del
barrido en Chrome: 17 páginas de cliente y administración a 390, 360 y 768 px
(**51/51**) y a 320 px (**17/17**) sin desbordamiento horizontal.

#### Resultados medidos el 15/12/2026

| Prueba | Resultado |
|---|---|
| `python3 ocr/prueba_servidor_ocr.py --token prueba` (en la VM) | **8/8** |
| `python3 tests/prueba_camara.py --host https://127.0.0.1:9443` | **44/44** (15/12/2026, tarde): cliente y sin sesión rechazados (303/403), operador rechazado, auxiliar de Parc Central entra, lee, registra entrada y salida con `barrera.enviada = true`; denegada sin aviso; ámbito en otro parking |
| OCR → `/api/acceso.php` → puente → simulador | `7268KWT`, `6062HJK` y `7741KLM` leídas en 53–63 ms; **dos** órdenes por matrícula en `logs/simulador.log` y dos ciclos 0°→90°→0° por entrada y salida |
| Chrome 152 como `aux.parc` (Playwright con cámara falsa `.y4m`) | **25/25**: entrada y salida por la cámara, aviso a la barrera, 7 tamaños sin desbordamiento, sin errores de JS |
| Firefox 161 como `aux.parc` (geckodriver): cámara falsa y `canvas.captureStream` | **15/15**: `getUserMedia` de Firefox, circuito completo y ventanas de 1280 a 450 px |
| Barrido responsive de 17 páginas en Chrome (390, 360, 768 y 320 px) | **51/51** y **17/17** sin desbordamiento horizontal |

Lo que no cubre la prueba automática: una webcam o un móvil físicos (el PC de
clase no tiene `/dev/video*`), letra a mano y fotos reales de T06, y Safari/iOS.
Con cámara física, probado a mano en clase el 15/12/2026: lee y registra el
movimiento, aunque **solo lee lo que cae dentro del recuadro** (el OCR trabaja
sobre ese recorte, no sobre todo el vídeo) y hay que cuadrar la matrícula recta
y ocupando casi todo el ancho del recuadro. En un móvil con el certificado
autofirmado hay que confiar en el certificado o añadir `192.168.98.16
tarraco.local` en la red, igual que en un PC.

## 8. Integración con la aplicación

El gancho va en `AccessControl::entrada()`, justo cuando la transacción ha
terminado con `ok = true`. Se llama después de confirmar la transacción, no
dentro: publicar en la red dentro de una transacción de base de datos alarga el
bloqueo y, si el broker no responde, deja la reserva a medias.

El cambio propuesto en `app/src/AccessControl.php` es mínimo: guardar el
resultado de la transacción en una variable, avisar si ha ido bien y devolver
lo mismo que antes.

```php
// Aplicado el 11/12/2026. La URL y el token salen de `app_config('mqtt.*')`,
// no están escritos aquí: con `puente_url` vacío la aplicación no avisa a nadie.
public static function entrada(int $idParking, string $matricula, ?int $soloCliente = null): array
{
    // ... lo que ya hay ...

    $resultado = Database::transaction(function (PDO $pdo) use ($idParking, $placa, $vehiculo): array {
        // ... sin cambios ...
    });

    if ($resultado['ok'] === true) {
        self::avisarBarrera($idParking, $placa);
    }

    return $resultado;
}

/**
 * Avisa al puente de que la barrera del parking tiene que abrirse.
 * Si el puente no responde, se anota y la entrada sigue adelante: la barrera
 * es una comodidad, no un requisito para que la reserva sea válida.
 */
private static function avisarBarrera(int $idParking, string $matricula): void
{
    $cuerpo = json_encode(['parking' => $idParking, 'matricula' => $matricula]);
    $ch = curl_init('http://127.0.0.1:8099/obre');
    curl_setopt_array($ch, [
        CURLOPT_POST           => true,
        CURLOPT_POSTFIELDS     => $cuerpo,
        CURLOPT_HTTPHEADER     => ['Content-Type: application/json'],
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT        => 2,
    ]);
    $respuesta = curl_exec($ch);
    $codigo    = curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
    curl_close($ch);

    if ($respuesta === false || $codigo !== 200) {
        error_log(sprintf('Barrera %d: no se ha podido abrir para %s (HTTP %s)', $idParking, $matricula, $codigo));
    }
}
```

**Decisión: A, y está aplicada y medida.** El contenedor `tarraco-app` llama al
puente por `host.docker.internal:8099`, que en Linux se resuelve con
`extra_hosts: ["host.docker.internal:host-gateway"]` en el servicio `app`. La
razón para no elegir B: el puente necesita `paho-mqtt` y el certificado del
broker, y meterlo en Docker obliga a construir y mantener una imagen más para
un servicio que solo habla con el host.

El puente escucha en `0.0.0.0:8099` y **exige la cabecera `X-Tarraco-Token`**,
comparada con `hmac.compare_digest`. Sin esa cabecera responde 401 antes de leer
el cuerpo, así que un cliente sin token no llega ni a enviar una matrícula.

Medido el 11/12/2026, con el stack y el broker reales:

| Prueba | Resultado |
|---|---|
| `curl` desde el contenedor sin token | 401 |
| `curl` desde el contenedor con token | 200 y orden publicada |
| e2e de la aplicación (`tests/e2e_client.py`) | 53/53 |
| Entrada autorizada desde la web | publica en `tarraco/barrera/1/obre` |
| Matrícula desconocida | no publica nada y queda en `REGISTRO_ACCESO` |

La salida también avisa a la barrera: el vehículo tiene que poder salir sin que
nadie pulse nada. Son dos mensajes, uno por movimiento autorizado.

### 8.1 Flujo de estados y corrección del 14/12/2026

El recorrido tiene tres pasos separados y cada uno deja un estado distinto:

1. **Reservar y pagar** → `RESERVA.estado = ACTIVA`. El vehículo **no** consta
   dentro todavía y no se envía ninguna orden.
2. **Registrar entrada** en el control de acceso → `EN_CURSO`, plaza `OCUPADA`,
   hora real de entrada y orden MQTT de apertura. Aquí es donde el coche pasa a
   contar como dentro.
3. **Registrar salida** → `FINALIZADA` (o `CON_EXCESO` si se supera la salida
   prevista más 15 minutos), plaza `LIBRE` y segunda orden de apertura. Se
   puede salir en cualquier momento, también antes de la hora prevista y sin
   coste adicional.

El 14/12/2026 se corrigió el bloqueo que impedía recorrerlo: el seed antiguo
dejaba una reserva `EN_CURSO` con fechas relativas al día de creación de la
base y, al pasar los días, `AccessControl::entrada()` denegaba con «El vehículo
ya consta dentro de un parking» sin publicar orden. `db/init.sql` ya no siembra
reservas `EN_CURSO` y `db/migracion-flujo-20261214.sql` cierra las estancias
obsoletas de una base existente. La respuesta de entrada/salida incluye además
el estado del aviso a la barrera, que la web muestra en el resultado.

Medido en la VM el 14/12/2026 con el simulador de barrera: `prueba_cliente.py
--comproba-barrera` **15/15**, dos órdenes y dos ciclos de servo en el log del
simulador, y `tests/e2e_client.py` **57/57** (después **64/64** al añadir las
pruebas de horario de 8.2).

### 8.2 Horario semanal y salida del vehículo

`PARKING` guarda `dias_semana` (días ISO 1-7 separados por comas),
`hora_apertura` y `hora_cierre`; los tres a `NULL` significan abierto 24 h.
El formulario de alta/edición permite elegir «Abierto 24 horas» o «Horario
semanal» (por ejemplo, lunes a miércoles de 10:00 a 16:00).

- `Reservation::crear()` y `quote.php` rechazan una reserva que no cae entera
  en un día de apertura y dentro de la franja.
- `AccessControl::entrada()` deniega la entrada con el parking cerrado.
- `AccessControl::salida()` **no** consulta el horario: un vehículo que está
  dentro puede salir a cualquier hora, también antes de la hora prevista o con
  el parking cerrado.
- El panel del cliente (**Mi panel**, **Mis reservas**, detalle de la reserva y
  *Control de acceso*) ofrece **Registrar entrada** o **Registrar salida** y
  propone el parking y la matrícula; una estancia `EN_CURSO` sigue visible en el
  panel aunque haya pasado la hora de salida prevista.

Medido el 14/12/2026 en la VM: `tests/e2e_client.py` **64/64** (7 comprobaciones
nuevas de horario), reserva en día cerrado y fuera de franja rechazadas,
entrada en parking cerrado denegada y salida con parking cerrado y hora
prevista pasada aceptada sin exceso.

## 9. Pruebas realizadas

Todas las pruebas de esta tabla se han ejecutado en el portátil, el 9 y el 10 de
diciembre de 2026. Las que necesitan la VM o la placa están marcadas como
pendientes y no se presentan como hechas.

### 9.1 Lo que se ha ejecutado

| # | Prueba | Orden | Resultado |
|---|---|---|---|
| 1 | Sintaxis del puente y del simulador | `python3 -m py_compile pont/*.py` | correcto |
| 2 | Sintaxis y ayuda del guion de credenciales | `bash -n mqtt/crea-credencials.sh` | correcto |
| 3 | YAML del broker | `yaml.safe_load` | 3 servicios, red externa correcta |
| 4 | Protocolo MQTT: autenticación, QoS 1, comodines, retenidos, PING y basura | `python3 mqtt/prueba_mini_broker.py` | **24/24** |
| 5 | Firmware del servo con PWM falso, CPython y MicroPython | `python3 esp32/prueba_en_pc.py` y `micropython esp32/prueba_en_pc.py` | **23/23** en los dos |
| 6 | Secuencia del LED con un Pin falso | `python3 esp32/prueba_led_en_pc.py` | **2/2** |
| 7 | Integración: firmware real bajo MicroPython, TCP | `python3 esp32/prueba_mqtt_en_pc.py` | **14/14** |
| 8 | Integración: el mismo firmware bajo CPython, TCP | idem | **14/14** |
| 9 | Integración: firmware bajo MicroPython con **TLS verificado** | idem | **14/14** |
| 9.b | Integración: el mismo firmware con una **CA ajena**, que debe rechazarse | idem | **2/2** |
| 10 | Circuito completo: foto -> OCR -> pago -> orden -> barrera -> cierre | `python3 pont/circuito_local.py` | ciclo completo, pulsos 0° -> 90° -> 0° |
| 11 | Circuito denegado: matrícula que no ha pagado | `python3 pont/circuito_local.py --matricula 0000ZZZ` | denegado, sin orden |
| 12 | Lector de matrículas con rotación y desenfoque | `python3 matriculas/prueba_lee_matricula.py` | **6/6** |
| 12.b | Lector con una carpeta de 10 fotos, nombre = matrícula esperada | `python3 matriculas/prueba_lee_matricula.py --fotos CARPETA` | **10/10** con fotos generadas; con fotos reales del móvil, pendiente (T06) |
| 12.c | Servicio OCR por HTTP, con token | `python3 ocr/prueba_servidor_ocr.py --token prueba` | **8/8** en la VM (15/12/2026) |
| 12.d | Cámara solo para administración: página, `/ocr.php`, `/api/acceso.php` y ámbito | `python3 tests/prueba_camara.py --host https://127.0.0.1:9443` | **44/44** (15/12/2026, tarde) |
| 12.e | Cámara en Chrome y Firefox como administración, con cámara falsa y móvil emulado | Playwright (Chrome) y geckodriver (Firefox) | **25/25** y **15/15** (15/12/2026) |
| 13 | Broker Mosquitto en la VM: contenedor Up y en la red del Sprint 2 | `docker compose -f docker-compose.mqtt.yml ps` | **Up**, alias `mosquitto` en `tarraco-parkings_tarraco` |
| 14 | Cadena TLS del broker verificada con la CA del grupo | `openssl s_client -verify_return_error` | **Verification: OK** |
| 15 | Seguridad del broker: sin credenciales, mala contraseña, sin CA y ACL | `mqtt/prueba_seguridad.sh` | **8/8** |
| 16 | Contrato completo con el cliente del ESP32 contra Mosquitto real | `mqtt/prueba_broker_real.py` | **12/12** |
| 17 | Seguridad de la aplicación web (cabeceras, fuerza bruta, contraseñas) | `scripts/smoke-test.sh` (bloque 4.b) y el stack entero | **7/7** y **26/26** |
| 17.b | Agente Wazuh de la aplicación dado de alta en el gestor | `agent_control -l` en el gestor | **ID 002, Active** |
| 17.c | Decoders y reglas propias cargados y disparando | `siem/despliega_siem.sh` y `alerts.log` | **100101, 100102 y 100110 (nivel 12)** |
| 17.d | El laboratorio cabe en la RAM del equipo | `tools/recursos_sprint3.sh estat` | **516 MB → 4 818 MB (modo SIEM) o 9 140 MB (modo mínimo)** |

Las pruebas 7 a 9 comprueban, en cada escenario: estado retenido al suscribirse,
orden QoS 1, pulso de 90°, apertura con la matrícula, cierre automático, pulso
de 0°, estados y eventos en la aplicación, rechazo de una orden sin matrícula y
aislamiento entre parkings. La prueba 9 usa un certificado propio generado con
OpenSSL y conecta con `localhost`: si la CA no es la correcta, la conexión
falla.

**Repetido el 21/12/2026, tras los arreglos de reintentos del firmware**
(`esp32/cliente_barrera.py` y `mqtt/mqtt_min.py`): `esp32/prueba_mqtt_en_pc.py`
→ **44/44**; `esp32/prueba_wifi_en_pc.py` → **49/49**; `esp32/prueba_reconexion_en_pc.py`
(nueva: el broker arranca tarde y el broker se cae a mitad de sesión) →
**14/14**;
`esp32/viper/prueba_pack_en_pc.py` → **63/63**; `esp32/prueba_en_pc.py`,
`prueba_servo_en_pc.py` y `prueba_led_en_pc.py` en CPython y MicroPython → en verde;
`mqtt/prueba_seguridad.sh` → **8/8**; `mqtt/prueba_broker_real.py` → **13/13**
(añadida la comprobación de que el estado abierta lleva matrícula, y ya no
falla cuando el broker entrega antes un retenido de una pasada anterior).

### 9.2 Lo que sigue pendiente

| # | Prueba | Por qué no se ha hecho |
|---|---|---|
| 18 | Circuito con `curl` al puente real (`pont_barrera.py`) | falta paho en el host; el puente está escrito |
| 19 | Ver girar el servo y encender el LED físico | **hecho el 11/12/2026**: el servo acciona y el LED de GPIO2 enciende, los dos confirmados a ojo |
| 20 | Leer una matrícula con cámara en vivo y con letra a mano | **cámara en vivo hecha el 15/12/2026** con la cámara del navegador (Chrome y Firefox, también móvil emulado); falta probarla con una webcam o un móvil físicos y la letra a mano |
| 21 | Las 10 fotos reales del móvil de T06 (criterio 8/10) | faltan las fotos; el banco de medida ya está |
| 24 | Circuito completo web → aplicación → MQTT → ESP32 | **hecho el 11/12/2026**: entrada y salida autorizadas abren; sin reserva y desconocida no publican nada |
| 22 | Medir la latencia de la orden y del movimiento | falta hardware |
| 23 | Respuesta activa del SIEM (bloquear la IP de la regla 100110) | decidido no ponerlo: en una red de aula con IPs compartidas puede dejar fuera a quien no ha hecho nada |

**Lo que no se puede escribir en la memoria todavía:** que acierta con letra
escrita a mano y con fotos reales de móvil. La cámara en vivo sí está hecha
desde el 15/12/2026: la del dispositivo que abre la web, en Chrome y Firefox,
con cámara falsa en las pruebas. Todo lo demás ya está ganado con números y con
la placa delante: el broker arranca, el SIEM detecta, el TLS se verifica en el
ESP32, el servo gira y el LED enciende.

La comprobación conjunta de las fases 1 y 2 está en `esp32/prueba_visual.py`:
seis parpadeos del LED, tres ciclos del servo y otros seis parpadeos, en un
minuto y sin broker.

## 9.b. Detección: el SIEM

La aplicación se protege sola; el SIEM vigila que las defensas funcionen y
quién intenta saltárselas. Está en `siem/`, con el detalle completo.

### Qué se vigila

- **Integridad del código**, en tiempo real: `app/src`, `app/public`,
  `app/docker`, `db` y el `docker-compose.yml`. La FIM de Wazuh no es en tiempo
  real por defecto (mira cada 12 h) y un reinicio del agente con
  `scan_on_start=yes` reconstruye la línea base y se come los cambios previos:
  las dos cosas están corregidas a propósito.
- **Eventos de la aplicación**: cinco campos fijos por línea en
  `logs/seguridad.log` (`evento`, `email`, `ip`, `ruta`, `motivo`, con `na`
  cuando no aplican).
- **El broker**: conexiones rechazadas por credenciales.
- **Disponibilidad**: estado de los contenedores cada dos minutos.

### Las reglas

Once reglas en el rango 100100-100199. Las que importan:

| ID | Nivel | Qué detecta |
|---|---|---|
| 100101 | 5 | acceso fallido |
| 100102 | 10 | cuenta bloqueada por intentos |
| 100103 | 8 | CSRF inválido |
| 100110 | **12** | fuerza bruta: 5 fallos en 2 min desde la misma IP |
| 100111 | 10 | acceso correcto desde una IP con fallos previos |
| 100120 | 6 | conexión MQTT rechazada |

Con técnicas MITRE donde hay correspondencia real (T1110, T1190, T1078).

### Lo que se midió

```
4 Rule: 100101 -> acceso fallido (cuenta inexistente)
4 Rule: 100101 -> acceso fallido (contraseña)
3 Rule: 100102 -> cuenta bloqueada por demasiados intentos
1 Rule: 100110 -> posible fuerza bruta contra el login web (nivel 12)
```

La última es la que demuestra que hay correlación y no solo recolección.

### Dos trampas de Wazuh 4.14 que costaron encontrarlas

1. **Un solo decoder hijo por evento.** Repartir los campos entre varios hijos
   no funciona: solo el primero que casa deja los suyos. Por eso la aplicación
   usa cinco campos fijos y el decoder los captura en un único regex.
2. **El decoder de Roundcube del ruleset se queda las líneas que empiezan por
   `[fecha]`.** Un evento escrito con `error_log` nunca llegaba al decoder
   propio. Va a un fichero aparte y empieza por `TARRACO-SEC`.

### Recursos

Con todo encendido el equipo se quedaba en 516 MB libres. Ver §9.c.

## 9.c. Recursos del laboratorio

`tools/recursos_sprint3.sh` (y su original en `Maquinas/_tools/`) gestiona qué
está encendido:

Medido en régimen estable, con los servicios asentados:

| Modo | Máquinas | Reservado | Disponible |
|---|---|---|---|
| antes | las tres a 5/6/3 GB | 14 336 MB | 516 MB |
| `siem` | app + gestor a 4 GB | 8 192 MB | 4 818 MB |
| `minim` | solo app a 4 GB | 4 096 MB | 9 140 MB |

La máquina que sobra entera es **`wazuh-cli`**: era el objetivo de la práctica
PT8 del 0378, ya entregada, y el Sprint 3 tiene su propio agente en la máquina
de la aplicación. Apagarla no rompe nada y libera 3 GB.

Snort no se usa (ver `siem/README.md` §7): no aporta sobre lo que ya detecta
Wazuh, el tráfico va cifrado y son 4,8 GB más de VMs.

## 10. Mejoras y limitaciones

### Limitaciones conocidas

- El certificado de cliente está desactivado: el ESP32 se autentica con usuario
  y contraseña, no con certificado propio.
- La contraseña del ESP32 vive en el código del dispositivo. En un despliegue
  real iría en almacenamiento seguro y se rotaría.
- El puente admite un token compartido (`PONT_TOKEN`, cabecera
  `X-Tarraco-Token`) y el despliegue de la VM lo usa; sin token, y escuchando
  solo en local, queda abierto a quien alcance el puerto.
- La lectura de matrícula está resuelta sobre imagen fija (6 de 6 con
  tipografías legibles). La cámara en vivo se probó el 15/12/2026 en Chrome y
  Firefox (también móvil emulado, con cámara falsa); falta una webcam o un móvil
  físicos y la letra escrita a mano: es la parte más frágil del conjunto.
- El firmware está probado en el PC con PWM falso y contra el broker mínimo,
  y en la placa: LED y servo el 11/12/2026 (1.26.1) y el 14/12/2026 (1.29.0),
  con una orden desde la web el 11/12/2026. Queda repetir la pasada con el
  firmware de reintentos del 21/12/2026.
- El broker mínimo de laboratorio no tiene ACL ni persistencia; la seguridad
  del despliegue se prueba con Mosquitto en la VM (`mqtt/prueba_seguridad.sh`
  8/8 y `mqtt/prueba_broker_real.py` 13/13).
- El servidor acepta un cuerpo de hasta 4096 bytes y un JSON simple: no hay
  control de versiones del mensaje.

### Mejoras posibles

- Firmar las órdenes con HMAC y una marca de tiempo para que el broker no tenga
  que confiar solo en la ACL.
- Añadir certificado de cliente al ESP32 y `require_certificate true`.
- Suscribir la aplicación a `tarraco/barrera/+/evento` y pintar el estado real
  de cada barrera en el panel.
- Un tema de cierre `tarraco/barrera/<parking>/cierra` para la salida.
- Rotación automática del certificado de servidor antes de los 825 días.

**PENDIENTE:** decidir cuáles de estas mejoras entran en la presentación como
trabajo futuro y cuáles se quedan fuera.

## 11. Bibliografía

Formato APA 7. Todas las referencias son de documentación oficial o de
publicaciones con autor identificado; las que no tienen fecha de publicación
llevan `s. f.`.

Bradski, G. (2000). The OpenCV Library. *Dr. Dobb's Journal of Software Tools*,
*25*(11), 120-125.

Docker Inc. (s. f.). *Compose file reference*. Recuperado el 9 de diciembre de
2026, de https://docs.docker.com/compose/compose-file/

Eclipse Foundation. (s. f.). *Eclipse Mosquitto* (Versión 2) [Software].
Recuperado el 9 de diciembre de 2026, de https://mosquitto.org/

Eclipse Foundation. (s. f.). *Eclipse Paho MQTT Python client* [Software].
Recuperado el 9 de diciembre de 2026, de https://eclipse.dev/paho/

Espressif Systems. (s. f.). *ESP32 series datasheet*.
https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf

MicroPython. (s. f.). *MicroPython documentation*. Recuperado el 9 de diciembre
de 2026, de https://docs.micropython.org/

OpenSSL Project. (s. f.). *OpenSSL documentation*. Recuperado el 9 de diciembre
de 2026, de https://docs.openssl.org/

Organization for the Advancement of Structured Information Standards. (2014).
*MQTT Version 3.1.1: OASIS Standard*.
http://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html

Organization for the Advancement of Structured Information Standards. (2019).
*MQTT Version 5.0: OASIS Standard*.
https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html

Python Software Foundation. (s. f.). *http.server: HTTP servers*.
Recuperado el 9 de diciembre de 2026, de
https://docs.python.org/3/library/http.server.html

Smith, R. (2007). An overview of the Tesseract OCR engine. En *Proceedings of
the Ninth International Conference on Document Analysis and Recognition*
(pp. 629-633). IEEE. https://doi.org/10.1109/ICDAR.2007.4376991

**PENDIENTE:** comprobar que cada referencia está citada en el cuerpo del
documento antes de generar el PDF. `valida_apa.py` avisa si hay una
bibliografía sin citas o citas sin referencia.
