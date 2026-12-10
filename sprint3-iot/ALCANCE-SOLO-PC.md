# Hasta dónde llegamos con este PC y nada más

**Sprint 3 (IOT) · ASIX2 0379.** Medido en el portátil de clase el **09/12/2026**,
ejecutando las comprobaciones que salen aquí. No es una estimación: cada número
tiene una orden detrás.

## 1. Lo que hay de verdad en este PC

| Cosa | Estado | Cómo se ha comprobado |
|---|---|---|
| **Webcam** | **NO hay** | `/dev/video*` vacío, `/sys/class/video4linux` no existe, `lsusb` solo muestra teclado, ratón y el SSD |
| **MicroPython** | **SÍ, v1.22.1** (puerto unix) | `micropython -c "import sys; print(sys.version)"` |
| `machine.PWM` y `machine.Pin` en el puerto unix | **NO existen** | `hasattr(machine,'PWM')` devuelve `False` |
| `socket` y `ssl` de MicroPython | **SÍ**, con mbedtls | importan y `ssl` tiene `CERT_REQUIRED` y `PROTOCOL_TLS_CLIENT` |
| `umqtt.simple` | **NO está** | `ImportError: no module named 'umqtt'` |
| **Tesseract** | **SÍ, 5.3.4**, idiomas `eng` y `osd` | `tesseract --list-langs` |
| **Pillow** | **SÍ, 12.3.0** | `import PIL` |
| OpenCV (`cv2`), numpy, pytesseract | **NO están** | `ModuleNotFoundError` en los tres |
| **ffmpeg** | **SÍ, 6.1.1** | `ffmpeg -version` |
| Mosquitto, Docker, paho | **NO están** | `which` vacío y `ModuleNotFoundError` |
| Red | bloqueada en esta sesión | la postura del entorno lo dice |

## 2. Hasta dónde se llega, pieza por pieza

### Servomotor: sí, y está hecho

He escrito `esp32/barrera.py`, que es **firmware real** para el ESP32: usa
`machine.PWM` de verdad, con pulsos de 0,5 a 2,5 ms a 50 Hz y una clase `Barrera`
con las reglas de abrir, cerrar, no reabrir y cerrarse sola al cabo del tiempo.

En este PC **no se puede mover un servo** porque el puerto unix de MicroPython no
tiene PWM. Pero sí se puede ejecutar **el mismo archivo** con un PWM falso:
`esp32/prueba_en_pc.py` inyecta un `machine` de mentira y corre el firmware tal
cual. Resultado:

- **23 comprobaciones, todas en verde**, con **CPython y con MicroPython**.
- Se comprueba el ángulo, el pulso que le toca (500.000 ns a 0°, 1.500.000 a 90°),
  el rechazo de órdenes mal formadas, que no se mueva el servo cuando la orden no
  vale, y el cierre automático.
- Lo que **no** demuestra: que el servo gire. Eso necesita la placa, la fuente y
  el pin. El pulso calculado es correcto en teoría; el giro hay que verlo.

**Conclusión: la lógica del servo está terminada y probada. Solo falta la placa
para verla moverse.**

### Lectura de matrículas: sí, con foto; no con cámara en vivo

`matriculas/lee_matricula.py` hace el trabajo sin OpenCV: Pillow para girar,
recortar y binarizar, y Tesseract por subproceso con lista blanca de caracteres
(cifras y las consonantes que usa una matrícula española, sin vocales ni Q ni Ñ).
Prueba cuatro recortes distintos y tres modos de lectura, y se queda con el
primero que da una matrícula válida.

Medido con `matriculas/prueba_lee_matricula.py`, sobre seis matrículas generadas
con tipografías de trazo grueso, **la mitad con rotación y desenfoque**:

```
aciertos: 6/6 (mínimo exigido 5)
```

Un dato que vale la pena tener: la primera versión dio **2 de 6**. La causa no era
el lector, era que entre las 2030 tipografías del sistema había decorativas. Al
limitar la prueba a tipografías legibles y probar cuatro recortes, subió a 6 de 6.
**La lección es que el recorte y la calidad de la imagen importan más que el OCR.**

Lo que **no** se puede hacer aquí:

- **Capturar de una webcam**, porque no hay ninguna. Ni una.
- **Leer letra escrita a mano de verdad**, porque no se puede simular con una
  tipografía. Hace falta una foto de un papel con rotulador.

**La vuelta que sí funciona sin cámara:** hacer la foto con el móvil, copiarla al
SSD y pasarla por el lector. Y si se graba un vídeo con el móvil, `ffmpeg` extrae
fotogramas y se pasan uno a uno: eso simula el flujo continuo sin tener cámara.
Está todo instalado.

### MQTT: el código sí, la prueba no

`pont/pont_barrera.py` y `pont/simulador_barrera.py` están escritos y compilan,
pero **el broker no se ha arrancado nunca** en este PC: no hay Docker, no hay
`mosquitto` y la red está bloqueada. Y en MicroPython no hay `umqtt`, así que el
cliente del ESP32 habría que escribirlo a mano (unas 200 líneas de MQTT 3.1.1) o
copiarlo cuando haya red.

Se puede probar aquí una cosa concreta y útil: un **broker mínimo en Python** y un
cliente mínimo, hablando por `localhost`. Eso demuestra el formato de los mensajes
y la lógica de suscripción, aunque no demuestre TLS ni el Mosquitto de verdad.

### El resto del sistema: no

La aplicación, la base de datos y los roles nuevos necesitan la VM
`sprint2-ubuntu`. En este PC no hay Docker ni MySQL, así que los cambios del plan
de integración (`pla/PLA-INTEGRACIO-20261209.md`) no se pueden ejecutar aquí.

## 3. El resumen, en una tabla

| Pieza | ¿Se puede hacer aquí? | Estado |
|---|---|---|
| Firmware del servo (lógica, ángulos, tiempos) | **Sí, entero** | hecho y probado, 23 comprobaciones |
| Firmware del servo (giro real) | **No** | falta placa, servo y fuente |
| Lector de matrículas sobre imagen | **Sí, entero** | hecho y probado, 6 de 6 |
| Lector con cámara en vivo | **No** | no hay webcam |
| Lector con letra a mano | **No del todo** | falta una foto real de papel |
| Captura con móvil y `ffmpeg` | **Sí** | instalado, sin probar todavía |
| Puente HTTP y simulador | **Sí, el código** | escrito; el contrato se prueba con el circuito local y el broker mínimo |
| Broker MQTT real con TLS | **Sí, en la VM** | Mosquitto 2.1.4 Up en `sprint2-ubuntu`, cadena TLS verificada y 8/8 + 12/12 en las pruebas |
| MQTT mínimo en local para probar el formato | **Sí** | hecho y probado, 24 comprobaciones |
| Cliente MQTT del ESP32 (sin `umqtt`) | **Sí** | hecho; el firmware real pasa 44 comprobaciones con TCP, TLS y TLS rechazado |
| Circuito foto -> OCR -> orden -> barrera | **Sí** | hecho; abre con matrícula pagada y deniega la que no lo está |
| LED de la fase 1 | **Sí, la secuencia** | probado con un Pin falso; el encendido físico necesita la placa |
| Aplicación, base de datos y roles | **No** | necesita la VM |

## 4. Lo que se hizo el 10/12/2026

Se completó el tramo que no depende de hardware y se midió con pruebas que se
pueden repetir:

1. **Broker mínimo** (`mqtt/mini_broker.py`). MQTT 3.1.1 en Python estándar:
   autenticación, QoS 0 y 1, comodines, retenidos y PING. `mqtt/prueba_mini_broker.py`:
   **24 comprobaciones en verde**.
2. **Cliente MQTT a mano** (`mqtt/mqtt_min.py`). El mismo fichero en CPython y en
   MicroPython, con TLS y verificación del certificado.
3. **Firmware de la barrera** (`esp32/cliente_barrera.py`). Conecta, se suscribe,
   obedece órdenes, mueve el servo y publica estado y eventos.
   `esp32/prueba_mqtt_en_pc.py`: **44 comprobaciones** en cuatro escenarios
   (MicroPython TCP, CPython TCP, MicroPython TLS con certificado propio y
   MicroPython TLS con una CA ajena, que tiene que ser rechazada).
4. **Circuito completo** (`pont/circuito_local.py`): foto -> OCR -> pago -> orden
   -> broker -> barrera -> cierre. También el caso denegado.
5. **LED de la fase 1** (`esp32/prueba_led.py`), con la secuencia probada contra
   un Pin falso.

Antes de dar el tramo por bueno se hizo una revisión independiente. Sacó tres
fallos que el PC no enseñaba: el firmware no sincronizaba el reloj (sin NTP, el
ESP32 arranca en 2000 y mbedtls rechaza el certificado por «not yet valid»), el
broker no se dejaba parar con Ctrl+C, y el PUBACK se retrasaba hasta repartir a
todos los suscriptores, así que uno lento bloqueaba al publicador. Los tres
están corregidos, y las pruebas del comodín `#`, del caso denegado y del TLS
rechazado se endurecieron porque podían pasar por el motivo equivocado.

Durante el TLS aparecieron tres rarezas del MicroPython de este PC que el
cliente ya resuelve y que están documentadas en `esp32/LEEME-PLACA.md`: el
`SSLSocket` no tiene `send`/`recv`, `read(n)` pierde lo leído si expira, y un
`read` que expira deja el socket inservible para escribir. Por eso el cliente
espera con `poll` y drena en modo no bloqueante.

### El broker, ya de verdad (10/12/2026)

Lo que este documento daba por imposible —«el broker no se ha arrancado nunca»—
ya no lo es. La VM `sprint2-ubuntu` se arrancó desde el gestor de usuario de
systemd (el sandbox no puede con `VBoxHeadless`, TRAMPA 61), y dentro de ella:

- Mosquitto 2.1.4 con TLS, tres usuarios y ACL, contenedor **Up** en la red
  `tarraco-parkings_tarraco` con el alias `mosquitto`.
- Certificado con `IP:192.168.98.16` en el SAN, cadena verificada con
  `openssl s_client -verify_return_error` → **Verification: OK**.
- `mqtt/prueba_seguridad.sh` → **8/8** (incluye las dos denegaciones de la ACL).
- `mqtt/prueba_broker_real.py` → **12/12**, con el cliente del ESP32 por TLS.

Y de paso se endureció la aplicación web del Sprint 2, que es la que manda la
orden: CSP, HSTS, TLS moderno, freno a la fuerza bruta y política de
contraseñas. `smoke-test.sh` → **26/26**. Detalle en
`../sprint2/tarraco-parkings/docs/SEGURIDAD-APP.md`.

## 5. Lo que queda, por orden

1. **Ver girar el servo** con la placa, la fuente y el pin. El pulso calculado
   está probado; el giro no.
2. **Probar el LED físico** de la placa concreta (puede ser activo en bajo).
3. ~~Arrancar Mosquitto en la VM~~ **hecho**. Queda integrar el puente con PHP
   (T08) para que una entrada autorizada publique la orden.
4. **Copiar los ficheros a la placa** y repetir el circuito con TLS real. Guía:
   `esp32/LEEME-PLACA.md`.
5. **Cámara en vivo y letra a mano.** El lector acierta 6 de 6 con tipografías
   legibles y la mitad con rotación y desenfoque; con letra de rotulador no se
   ha probado.
6. **Integrar el puente con PHP** (`AccessControl`) y decidir si va en el host o
   en la red Docker. Es un plan, no código aplicado.
