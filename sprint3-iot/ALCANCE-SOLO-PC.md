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

- **21 comprobaciones, todas en verde**, con **CPython y con MicroPython**.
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
| Firmware del servo (lógica, ángulos, tiempos) | **Sí, entero** | hecho y probado, 21 comprobaciones |
| Firmware del servo (giro real) | **No** | falta placa, servo y fuente |
| Lector de matrículas sobre imagen | **Sí, entero** | hecho y probado, 6 de 6 |
| Lector con cámara en vivo | **No** | no hay webcam |
| Lector con letra a mano | **No del todo** | falta una foto real de papel |
| Captura con móvil y `ffmpeg` | **Sí** | instalado, sin probar todavía |
| Puente HTTP y simulador | **Sí, el código** | escrito, sin broker para probarlo |
| Broker MQTT real con TLS | **No** | sin Docker ni red |
| MQTT mínimo en local para probar el formato | **Sí** | pendiente, es media hora |
| Aplicación, base de datos y roles | **No** | necesita la VM |

## 4. Lo que yo haría en la próxima sesión, por orden

1. **Media hora:** un broker MQTT mínimo en Python y un cliente mínimo, para probar
   que los mensajes van y vienen. Sin TLS, pero demuestra el contrato.
2. **Una hora:** el cliente MQTT en MicroPython, escrito a mano, con el mismo
   contrato. Se prueba contra el broker mínimo, en el PC.
3. **Una hora:** cerrar el circuito completo en el PC: matrícula leída de una foto
   → puente → broker → firmware con PWM falso → "barrera abierta" impreso.
   **Eso es una demo entera sin una sola pieza de hardware.**
4. **Cuando haya cámara o placa:** cambiar solo la captura y el PWM. Todo lo demás
   ya está probado.

**Lo que hay que decir en la memoria, sin adornos:** el servo está programado y su
lógica probada, pero no se ha visto girar; la matrícula se lee de una imagen fija
con 6 de 6 en tipografía legible, pero no se ha probado con letra a mano ni con
cámara; y el broker no se ha arrancado. Son tres limitaciones reales y ninguna se
puede presentar como resuelta.
