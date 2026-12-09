# Documentación técnica · Sprint 3 (IOT) · Tarraco Parkings

**ASIX2 0379 · Grupo 6 · Sprint 3 · Barrera IoT con ESP32 y MQTT**
Estado del documento: esqueleto con el diseño decidido y los huecos marcados
como PENDIENTE. Última actualización: 09/12/2026.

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

Entrega: viernes 8 de enero de 2027. El reparto de tareas, los hitos y el
Gantt están en `pla/PLANIFICACION.md`. **PENDIENTE:** fecha de la exposición en
el aula.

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

**PENDIENTE:** decidir si el puente corre en el host o dentro de la red Docker
(apartado 8), y dibujar el diagrama definitivo para el PDF.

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
| MicroPython | versión para ESP32 por confirmar | firmware del ESP32 |
| ESP32 | placa por confirmar (DevKit / WROOM-32) | hardware de la barrera |
| Servo | SG90 o similar, 0 a 90 grados | movimiento de la barrera |
| LED | el de la propia placa, GPIO2 | comprobación del firmware y estado |
| curl | el del sistema | pruebas del puente |
| OpenCV, Tesseract o EasyOCR | por decidir (apartado 7) | lectura de matrícula desde la cámara |

Las versiones de MicroPython y de la placa son las dos únicas que no se pueden
fijar sin tener el hardware delante.

**PENDIENTE:** confirmar en la VM las versiones de Docker y Compose (`docker
version`, `docker compose version`) y la versión exacta de MicroPython que se
flashea.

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
servo, y anotarlo como dato de la prueba 5 del apartado 9.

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
`subjectAltName = DNS:localhost, DNS:tarraco-mqtt, IP:127.0.0.1, IP:192.168.98.16`,
así que vale tanto por nombre como por IP.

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

## 6. Programación del ESP32 (MicroPython)

### 6.1 Firmware

Se descarga el firmware de MicroPython para ESP32 desde micropython.org
(MicroPython, s. f.), se flashea con `esptool.py` y se comprueba con el LED de
la placa. El LED de la
mayoría de placas DevKit está en GPIO2 y se enciende en bajo en algunas
variantes, así que hay que probar los dos niveles antes de dar por bueno el
montaje.

```bash
# PENDIENTE DE PROBAR: sin el ESP32 en la mesa no se ha ejecutado nada de esto.
esptool.py --chip esp32 --port /dev/ttyUSB0 erase_flash
esptool.py --chip esp32 --port /dev/ttyUSB0 write_flash -z 0x1000 esp32-20240602-v1.23.0.bin
```

### 6.2 LED y servo

El programa de referencia hace tres cosas: conecta al WiFi, conecta al broker
con TLS y usuario, y cuando llega `{"accion":"abrir"}` mueve el servo de 0 a 90
grados y lo devuelve a 0. El LED queda encendido mientras la barrera está
abierta.

```python
# PENDIENTE DE PROBAR: código de referencia, no ejecutado todavía en la placa.
import json
import time
import network
from machine import Pin, PWM
import ssl
from umqtt.simple import MQTTClient

LED = Pin(2, Pin.OUT)
servo = PWM(Pin(13), freq=50)

def angulo(grados):
    # 50 Hz: 1 ms es 0 grados y 2 ms es 90 grados, con 10 us de resolucion.
    duty = int(40 + (grados / 90) * 75)
    servo.duty(duty)

wifi = network.WLAN(network.STA_IF)
wifi.active(True)
wifi.connect("SSID", "CLAVE")
while not wifi.isconnected():
    time.sleep(0.5)

contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
contexto.load_verify_locations(cafile="ca.crt")

def al_recibir(tema, mensaje):
    orden = json.loads(mensaje)
    if orden.get("accion") == "abrir":
        LED.on()
        angulo(90)
        cliente.publish(TOPIC_ESTADO, json.dumps({"estado": "abierta"}), retain=True)
        time.sleep(5)
        angulo(0)
        LED.off()
        cliente.publish(TOPIC_ESTADO, json.dumps({"estado": "cerrada"}), retain=True)

cliente = MQTTClient("esp32-barrera-1", "192.168.98.16", port=8883,
                     user="barrera-sim", password="...", ssl=contexto)
cliente.set_callback(al_recibir)
cliente.connect()
cliente.subscribe("tarraco/barrera/1/obre")
angulo(0)
LED.off()

while True:
    cliente.wait_msg()
```

**PENDIENTE:** sustituir SSID, clave y contraseña por los valores reales fuera
del repositorio; confirmar el GPIO del servo en la placa que se compre; ajustar
el cálculo del `duty` al servo concreto; añadir reconexión si se cae el WiFi;
probar el `ca.crt` dentro del sistema de ficheros del ESP32.

## 7. Lectura de matrícula

Es la parte con más incógnitas y la única que no se puede cerrar sin la cámara
en la mesa. Hay tres caminos y ninguno está decidido:

1. **Tesseract con OpenCV.** OCR genérico (Smith, 2007). Hay que recortar la
   matrícula, pasarla a escala de grises, umbralizarla y darle la vuelta al
   contraste. Es el que menos depende de la red, pero el más frágil con poca luz
   (Bradski, 2000).
2. **EasyOCR.** Reconoce texto en escenas sin preprocesar tanto, a cambio de
   arrastrar PyTorch y de tardar bastante en CPU.
3. **Librería específica de matrículas (ALPR).** Hay proyectos abiertos que ya
   detectan la placa y leen los caracteres; ahorran trabajo, pero hay que
   revisar la licencia y el modelo que descargan.

En los tres casos el flujo sería el mismo: la cámara captura, se lee la
matrícula, se normaliza igual que en la aplicación (`Vehicle::normalizarMatricula`)
y se llama a `AccessControl::entrada()`. Si la respuesta es `ok`, se manda la
orden.

**PENDIENTE:** elegir librería, comprobar que instala en la VM sin GPU, medir
aciertos con diez matrículas de prueba y decidir si la cámara va en el portátil
o en el propio ESP32.

## 8. Integración con la aplicación

El gancho va en `AccessControl::entrada()`, justo cuando la transacción ha
terminado con `ok = true`. Se llama después de confirmar la transacción, no
dentro: publicar en la red dentro de una transacción de base de datos alarga el
bloqueo y, si el broker no responde, deja la reserva a medias.

El cambio propuesto en `app/src/AccessControl.php` es mínimo: guardar el
resultado de la transacción en una variable, avisar si ha ido bien y devolver
lo mismo que antes.

```php
// PENDIENTE: propuesto, no aplicado. El Sprint 2 no se toca.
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

Falta decidir cómo llega el contenedor `tarraco-app` al puente. El puente
escucha en `127.0.0.1:8099` del host y `127.0.0.1` dentro de un contenedor es el
propio contenedor. Las dos opciones son:

- **A.** Publicar el puente en el host y llamarlo con
  `http://host.docker.internal:8099/obre`, añadiendo
  `extra_hosts: ["host.docker.internal:host-gateway"]` al servicio `app`.
- **B.** Meter el puente en la red `tarraco-parkings_tarraco` y llamarlo por el
  nombre del contenedor, sin publicar puertos.

La opción B es más limpia y no expone el puente fuera de Docker, pero obliga a
construir una imagen pequeña para el puente.

**PENDIENTE:** elegir A o B, aplicar el cambio en una rama y probarlo con la
aplicación real. Mientras no se decida, el modo CLI
(`python3 pont_barrera.py --obre 1 1234ABC`) permite enseñar el circuito.

## 9. Pruebas realizadas

Las pruebas de esta tabla se han ejecutado el 09/12/2026 sobre el material
preparado, en el portátil. El broker y el contenedor todavía no se han
arrancado: en el portátil no hay Docker y el destino es la VM
`sprint2-ubuntu`.

| # | Prueba | Resultado |
|---|---|---|
| 1 | `python3 -m py_compile pont/pont_barrera.py pont/simulador_barrera.py` | correcto, sin errores de sintaxis |
| 2 | `bash -n mqtt/crea-credencials.sh` | correcto |
| 3 | `./mqtt/crea-credencials.sh --help` | imprime la ayuda y sale con 0 |
| 4 | Lectura del YAML con PyYAML (`yaml.safe_load`) | correcto, 3 servicios, red externa |
| 5 | `argparse` del puente y del simulador con `--help` | textos y valores por defecto correctos |
| 6 | Arranque del broker en la VM | **PENDIENTE**, no hay Docker en el portátil |
| 7 | Circuito `curl` a `POST /obre` con el simulador escuchando | **PENDIENTE**, depende de la 6 |
| 8 | Medida de latencia de la orden y del movimiento del servo | **PENDIENTE**, depende del hardware |

Las pruebas 1 a 5 están hechas y repetidas al escribir este documento. Las
pruebas de seguridad (sin credenciales, credenciales malas, certificado
correcto) están escritas en `mqtt/README.md` con los seis comandos y hay que
ejecutarlas en la VM para poder marcarlas.

**PENDIENTE:** rellenar la tabla con las pruebas 6 a 8 en cuanto haya VM y
ESP32, y guardar captura de las tres de seguridad.

## 10. Mejoras y limitaciones

### Limitaciones conocidas

- El certificado de cliente está desactivado: el ESP32 se autentica con usuario
  y contraseña, no con certificado propio.
- La contraseña del ESP32 vive en el código del dispositivo. En un despliegue
  real iría en almacenamiento seguro y se rotaría.
- El puente no tiene autenticación propia porque escucha solo en local. Si se
  publica en red, necesita un token.
- La lectura de matrícula es la parte más frágil y aún no está elegida.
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
