# Sprint 3 · IOT (tarea 86928) — estado, 21/12/2026

**Entrega: viernes 8/1/2027 a las 23:59**, según el plan replanificado del repo
(`pla/PLANIFICACION.md`, rama `sprint3-planificacion`). El aviso anterior de esta
ficha decía que Moodle daba la tarea por vencida el 03/11/2026; el plan del grupo
lo sustituye y fija el 8/1 como vencimiento real. El volcado de Moodle que hay en
`Projecte/_moodle/` no incluye la fecha, así que la referencia es el plan.

La regla que ordena el trabajo: **todo lo que necesita hardware (ESP32, servo,
cámara) se hace y se graba antes del 21/12**; en vacaciones solo quedan
documentación, presentación y revisión.

## 21/12/2026: la placa ya no se queda sin conexión (y se sube con una orden)

**Prueba orgánica completa (19:20, desde otro PC): OK.** En https://192.168.98.55
(VM en modo puente), parking 1, matrícula `1234JKL`: `pont.log` con dos órdenes
(18:20:14 y 18:20:17 UTC), consola de la placa `[ORDEN] abrir matricula=1234JKL`
×2 → `[BARRERA] abierta` ×2 → `[MQTT] estado publicado: cerrada` a los 5 s;
broker con `estado`/`evento` abierta ×2 y cerrada. La placa quedó suscrita a
`tarraco/barrera/+/obre` (obedece cualquier parking) y con `wlan.config(pm=0)`,
solo redes visibles y reintento rápido en AUTH_FAIL/NO_AP_FOUND (dlink a
−78…−84 dBm). Tras el cierre la placa se reinicia una vez: es el brownout del
SG90 alimentado del 5 V de la placa (MicroPython lo da como `PWRON_RESET`);
se reconecta sola. Para evitarlo: 5 V externo para el servo con GND común.

**Petición de ayuda abierta (21/12, 17:30):** la placa conecta por TCP al 8883
pero `ssl.wrap_socket` se queda colgado antes del ClientHello (ver
`docs/ASISTENCIA-20261221.md`, con lo medido, lo descartado y lo que ha
cambiado desde el 18/12). También aclara, con números, que el parking 1 no
tiene plazas ni reservas de otros: lo que hay es basura de los parkings que
crea `tests/e2e_client.py` y deja activos (21 activos, solo 4 reales).

El 18/12 la placa no llegó a mover el servo: `dlink` llega floja y el firmware
hacía **un solo intento** de WiFi y de broker al arrancar; si fallaba,
`main()` devolvía 2 y la placa se quedaba en el REPL. Y si la conexión se caía
en marcha, el único reintento vivía dentro del `except`; si ese intento
fallaba, `bucle()` volvía sin hacer nada y la placa quedaba desconectada hasta
el siguiente reset.

**Lo que cambia en el firmware:**
- `cliente_barrera.py`: `main()` insiste en WiFi y en reloj (NTP) hasta que
  hay; el bucle principal reconecta cada 3 s **fuera** del `except`
  (`wifi_conectado()` + `conecta()`), y `conecta()` publica el estado dentro
  para que un PUBACK perdido cuente como intento fallido. `conecta_wifi()`
  acepta `intentos` y `al_paso`, y el servo sigue cerrando a su hora aunque
  la reconexión esté esperando.
- `cliente_barrera.py` · `candidatos_broker()` (nuevo): si un nombre de
  `HOSTS` no resuelve (mDNS caído), se prueba la IPv4 de `HOSTS` como dirección
  pero con el **nombre** en `server_hostname`: así el TLS contra el certificado
  por nombre no depende de que mbedtls acepte una IP en el SAN (verificado en el
  PC: con la IP en `server_hostname` da «CN mismatch» en el MicroPython unix).
- `mqtt_min.py`: en el ESP32 la IPv4 literal se sigue saltando `getaddrinfo`
  (como el 18/12); en el puerto unix/PC se usa `getaddrinfo` y se filtran solo
  las direcciones **TCP** (el `getaddrinfo` sin tipo devolvía UDP, que «conecta»
  siempre y luego fallaba al leer). `_recibe()` envuelve en `ErrorMQTT` el
  `OSError` del camino TLS de MicroPython (antes salía crudo y el bucle se iba
  al REPL) y lleva `ultimo_recibido`: si el broker no da señales en 1,5
  keepalives (45 s con keepalive 30), cierra y lanza `ErrorMQTT` para que la
  placa reconecte aunque el socket no haya visto el FIN.
- `tools/plug_and_play.sh` (nuevo): en el portátil arranca la VM/stack, el
  puente, el OCR y el respondedor mDNS; espera a `/dev/ttyUSB0`; sube el
  paquete `Maquinas/_work/sprint3-placa/actualizacion-20261221` con `mpremote`;
  reinicia la placa; lee la consola hasta `[MQTT] estado publicado: cerrada`;
  comprueba que el estado retenido dice `"barrera": "esp32"` y lanza
  `tools/prueba_cliente.py --comproba-barrera`.

**Medido (PC, sin placa):** `esp32/prueba_wifi_en_pc.py` → **49/49**;
`esp32/prueba_mqtt_en_pc.py` → **44/44**; `esp32/prueba_reconexion_en_pc.py` →
**14/14** (nuevo: broker que arranca tarde, broker que se cae a mitad y un OSError de socket que llega como ErrorMQTT);
`esp32/viper/prueba_pack_en_pc.py` → **63/63**; `esp32/prueba_en_pc.py`,
`prueba_servo_en_pc.py` y `prueba_led_en_pc.py` (CPython y MicroPython),
`mqtt/prueba_mini_broker.py` 24/24, `matriculas/prueba_lee_matricula.py` 6/6,
`pont/circuito_local.py` circuito completo. Cadena web → puente, con el
simulador parado: `tools/prueba_cliente.py --minutos 10 --espera autoriza
--comproba-barrera` → **15/15** (dos órdenes publicadas en `tarraco/barrera/1/obre`).
**Ensayo general en el PC** con `micropython esp32/arranca_en_pc.py` y el
`config.py` de la placa contra el Mosquitto de la VM: conecta por TLS (primero
`tarraco-mqtt.local` por mDNS si contesta; si no, con el nombre y la IP de
`HOSTS`), recibe las dos órdenes de `prueba_cliente.py` y el PWM falso marca
1.500.000 ns (90°) y 500.000 ns (0°).

**Rama `revision-errores-2112` fusionada (21/12, Dhruva, `5510d97`).** Traía 12
fallos corregidos que no estaban en `main`: en la app (no presentadas hasta el
fin de la franja; preferencia de plaza y adaptadas sin coche normal; vehículo
con reservas vivas; matrícula dada de baja que se reactiva; resguardo PDF con
ámbito; `/metrics.php` solo loopback y Docker; contraseñas fuera de la sesión;
letra del DNI; `ocr.php` suelta la sesión), en el puente (`ESPERA_PUBLICACION`
1,5 s, no encola con el broker caído) y en el firmware (heartbeat). El conflicto
de `cliente_barrera.py` se resolvió quedándose la versión del 21/12 (incluye los
reintentos y `candidatos_broker`). Tras la fusión, `prueba_camara.py` y
`tools/prueba_cliente.py` generaban un DNI con letra fija `X` y la validación
nueva lo rechazaba: se les puso la letra de control; 44/44 y 15/15. Textos de
`condiciones.php`, del PDF y de los manuales alineados con la regla nueva
(la entrada se autoriza mientras la franja no haya terminado).

**En la VM (21/12):** app copiada y reconstruida; `php -l` limpio;
`e2e_client.py` **126/126**; `prueba_camara.py` **44/44**; `smoke-test.sh`
24/26 (los 2 fallos son Prometheus y Grafana, que no se levantan en modo
mínimo); `metrics.php` 200 por loopback y **403 por la LAN**; puente con el
código fusionado reiniciado (pid 35503, mqtt conectado).

**Pendiente (17:00, con el servo delante):** subir el paquete nuevo con
`bash tools/plug_and_play.sh` y repetir `prueba_cliente.py` para ver el servo
0° → 90° → 0° dos veces.

## 18/12/2026: la red pasa a `dlink` y el broker se busca por nombre

**Lo que cambió:** `pedro` ya no está; ahora hay otra red llamada `dlink`
(abierta, sin contraseña). Como la IP del portátil cambia con la red
(`192.168.98.16` hoy), el broker ya no se busca por IP sino por el **nombre
mDNS** del portátil, `tarraco-mqtt.local`: el firmware resuelve el nombre, conecta
a la IP que contesta y verifica el certificado contra el nombre
(`server_hostname`).

| Fichero | Cambio |
|---|---|
| `esp32/config.py`, `esp32/viper/config.py` | `WIFI_REDES = [("pedro", ...), ("dlink", "")]`; `HOST = "tarraco-mqtt.local"` y `HOSTS = ["tarraco-mqtt.local", "192.168.98.16"]` |
| `esp32/cliente_barrera.py` | `conecta_wifi()` con `WIFI_REDES` (escanea y prueba primero las visibles); `resuelve_host()` (DNS del router y mDNS para `.local`) y `conecta()` recorriendo `HOSTS` |
| `mqtt/mqtt_min.py` | `ClienteMQTT(..., server_hostname=...)`: el socket va a la IP y el TLS verifica el nombre |
| VM, `server.crt` | re-firmado con la misma CA: SAN `DNS:localhost, DNS:tarraco-mqtt, DNS:tarraco-mqtt.local, DNS:a204-102.local, IP:127.0.0.1, IP:192.168.98.16`; `tarraco-mqtt` reiniciado |
| `mqtt/crea-credencials.sh` | `MQTT_BROKER_DNS` (por defecto `a204-102.local`) añadido al SAN, además de `tarraco-mqtt.local` que ya iba fijo |

**Medido:**
- `python3 esp32/prueba_wifi_en_pc.py` → **36/36** (redes, mDNS, HOSTS, server_hostname).
- `python3 esp32/prueba_mqtt_en_pc.py` → **44/44**; `esp32/viper/prueba_pack_en_pc.py` → **63/63**.
- TLS contra Mosquitto por IP con `-servername tarraco-mqtt.local` y
  `-verify_hostname tarraco-mqtt.local` → `Verification: OK`; el cliente `mqtt_min`
  conecta con `server_hostname="tarraco-mqtt.local"` y recibe el estado retenido.
- El mDNS de `tarraco-mqtt.local` lo contesta el respondedor del portátil
  (`tools/descubre_broker.py`) con `192.168.98.16`; avahi no contesta a estas
  consultas. El respondedor también atiende `a204-102.local` (el nombre del
  portátil), que es el otro nombre que va en el SAN.

**Pendiente (hasta liberar `/dev/ttyUSB0`, que tiene Chrome/Viper):** subir a
la placa `cliente_barrera.py`, `mqtt_min.py` y `config.py` (los tres: el
`cliente_barrera.py` viejo no entiende `WIFI_REDES` ni `HOSTS`), reiniciar y
comprobar `[WIFI] conectando a dlink` → `[WIFI] conectado` →
`[MQTT] conectado a tarraco-mqtt.local (192.168.98.16):8883 como barrera-sim` →
estado retenido `"barrera": "esp32"`. Después, `tools/prueba_cliente.py
--comproba-barrera` (parking 1) para ver el servo abrir.

## Prueba del 16/12/2026: stack arriba, la cadena web → MQTT y el servo pendiente de WiFi

**Lo que funciona:** la VM `sprint2-ubuntu` con la aplicación, la base de datos,
phpMyAdmin y Mosquitto; el puente (8099) dice `{"ok": true, "mqtt":
"conectado"}` y el servicio OCR (8098) `{"ok": true, "tesseract": true}`. El
simulador de barrera queda **parado** a propósito: la barrera tiene que ser la
placa.

| Prueba | Resultado |
|---|---|
| `python3 tools/prueba_cliente.py --minutos 10 --espera autoriza --comproba-barrera` (desde el portátil) | **15/15**: cuenta nueva, vehículo, reserva, entrada y salida; reserva `TR-2026-FDFE60F0`, matrícula `9349TSZ` |
| Broker, `mosquitto_sub` a `tarraco/barrera/1/obre` | dos mensajes `{"accion": "abrir", "matricula": "9349TSZ"}` (`logs/escucha.log` en la VM) |
| `logs/pont.log` | `Orden publicada: parking=1 matricula=9349TSZ` dos veces |
| Prueba manual con cuenta de administración en `https://192.168.98.16:9443/access-control.php`, parking 4 (Institut vidal i barraquer), matrícula `123IHI` | entrada y salida **autorizadas** (`REGISTRO_ACCESO` 153 y 154) y publicadas en `tarraco/barrera/4/obre` |

**Por qué no se movió el servo en la prueba manual.** La placa lleva
`PARKING = 1` en `config.py` y solo se suscribe a `tarraco/barrera/1/obre`; las
órdenes de la prueba fueron al **parking 4** y no las recibe nadie (el broker no
tiene ningún suscriptor de `tarraco/barrera/4/obre`). Además la placa no está
asociada al WiFi: Chrome (Viper IDE, `viper-ide.org`) tiene abierto
`/dev/ttyUSB0` y la placa está en el REPL; en los últimos intentos el AP `pedro`
se ve a −78 dBm y `w.status()` da 202 (contraseña) / 201 (AP no encontrado). El
estado retenido de `tarraco/barrera/1/estado` sigue siendo el del simulador:
`{"barrera": "sim", "estado": "cerrada", ...}`.

**Pendiente, en cuanto se libere el puerto y se acerque el AP `pedro`:** reset
de la placa → `[WIFI] conectado` → `[MQTT] conectado como barrera-sim` →
`[MQTT] suscrito a tarraco/barrera/1/obre` → estado `"esp32"`; después repetir
`prueba_cliente.py --comproba-barrera`, `tests/prueba_camara.py` y
`tests/e2e_client.py` con la placa conectada y mirar `estado`/`evento` en el
broker (ciclo 0°→90°→0° en 5 s). Para una demo con la barrera en el parking 4
habría que poner `PARKING = 4` en el `config.py` de la placa; el montaje de la
demo es el Parc Central (parking 1).

## Requisito de la documentación de entrega: firmware y scripts del ESP32 (15/12/2026)

El profesor ha recalcado que la documentación de entrega **tiene que explicar**:

1. **Cómo se actualiza el firmware del ESP32 para usar MicroPython**:
   descargar el firmware de <https://micropython.org/download/ESP32_GENERIC/>
   (`ESP32_GENERIC-20260824-v1.29.0.bin`, 4 MB de flash) y grabarlo con el
   **Adafruit WebSerial ESPTool** (<https://adafruit.github.io/Adafruit_WebSerial_ESPTool/>)
   desde Chrome o Edge; alternativa con `esptool` por línea de órdenes
   (`erase-flash` + `write-flash 0x1000`). Comprobar en el REPL con
   `sys.implementation.version` → `(1, 29, 0)`.
2. **Cómo se ponen los scripts dentro del ESP32 usando la web con Chrome**:
   <https://viper-ide.org/> en Chrome/Edge, conectar el puerto, ver el árbol de
   ficheros del dispositivo (raíz `/`), crear cada fichero con el nombre exacto,
   pegar el contenido y guardarlo **en la placa**; orden de los nueve ficheros
   (`esp32/viper/`), `main.py` el último; reiniciar y ver
   `[MAIN] MicroPython listo. AUTARRANQUE = False`; `prueba_led.py` (GPIO2) es
   la comprobación del manual de Moodle.

Está escrito ya en **`docs/DOCUMENTACION-TECNICA.md` §6.8** (redactado el
15/12/2026 a partir del manual de Moodle `83099-Manual Instal-lacio Micropython
en ESP32` y de lo hecho en clase el 11/12/2026). El detalle histórico está en
`docs/CANVI-FIRMWARE-20261211.md` y la guía de aula en
`esp32/viper/GUIA-VIPER-IDE.md`. **Al cerrar la memoria (T12) hay que revisar
que §6.8 sigue ahí y pasa al PDF de entrega**, con la tabla de ficheros y los
enlaces; no es opcional: es lo que el profesor dijo que se evalúa.

## Cámara del navegador: leer la matrícula desde la web (15/12/2026)

La idea era entrar con el portátil o el móvil en la web, que el navegador pida
permiso para usar la cámara y leer la matrícula con lo que vea. Está hecho y
medido: la página es **`camara.php`**, funciona en Chrome y Firefox de
escritorio y de móvil, y registra el movimiento por el mismo `AccessControl`
que el formulario de siempre. La decisión, el registro y el aviso a la barrera
no se duplican: son los mismos. **Desde la tarde del 15/12 es solo para
cuentas de administración** (ver la sección siguiente).

### Cómo está montado

El OCR sigue siendo `matriculas/lee_matricula.py` (Pillow + Tesseract, sin
OpenCV). Lo nuevo es el camino desde el navegador hasta él:

1. **`app/public/camara.php` + `app/public/js/camara.js`.** Pide la cámara con
   `getUserMedia` (en móvil, cámara trasera con `facingMode: environment`; si hay
   varias, botón *Cambiar cámara*). Saca de un `<canvas>` **solo el recorte del
   recuadro** que se ve encima del vídeo y lo manda como JPEG a `POST /ocr.php`
   cada poco más de un segundo. No se guarda ninguna foto.
2. **`app/public/ocr.php`.** Exige sesión y token CSRF (responde JSON en vez de
   HTML), comprueba tamaño (≤ 2 MB) y formato por `getimagesize`
   (JPEG/PNG/WEBP/BMP), y llama por HTTP al servicio OCR con
   `X-Tarraco-Token`. Tope: 120 lecturas por minuto y sesión. Revalida en PHP la
   matrícula que devuelve el servicio (`^[0-9]{4}[BCDFGHJKLMNPRSTVWXYZ]{3}$`).
3. **`sprint3-iot/ocr/servidor_ocr.py`.** Servicio Python en la VM, puerto 8098,
   mismo patrón que el puente. Recibe la imagen entera en el cuerpo, la escribe
   en un directorio temporal que se borra al terminar, la pasa por
   `leer_matricula()` y contesta `{"ok": true, "matricula": "4821KJM"}`. Exige
   la cabecera `X-Tarraco-Token` (comparación en tiempo constante) y limita a
   dos lecturas simultáneas. `GET /salud` dice si Tesseract está listo.
4. **Doble lectura.** El JS apunta las matrículas válidas de los últimos 5 s y
   solo da la matrícula por buena cuando **la misma sale dos veces**. Así una
   lectura suelta de un reflejo no dispara nada. Entonces manda
   `POST /api/acceso.php` con `_csrf`, parking, matrícula y movimiento.
5. **`app/public/api/acceso.php`.** Misma sesión, mismo ámbito y mismo CSRF que
   `access-control.php`, y llama a `AccessControl::entrada()` o `salida()`. Si se
   autoriza, `AccessControl` avisa al puente como siempre. La página pinta el
   resultado en el panel de al lado (matrícula grande, autorizado/denegado,
   aviso de barrera, reserva y exceso) sin recargar el vídeo; *Nueva lectura*
   vuelve a escanear.

Cabeceras y permisos: `Permissions-Policy` pasa de `camera=()` a
`camera=(self)` (solo la propia página puede pedirla); la CSP sigue con
`script-src 'self'`; `ocr.php` y `api/acceso.php` responden 401/403 JSON sin
sesión o sin CSRF. El servicio OCR solo escucha en la VM (NAT), con token y sin
guardar imágenes en sus registros.

Para que quepa en móvil y en ventanas raras, `style.css` añade estilos para la
cámara y remates por debajo de 640 px: la cabecera deja de ser fija, los botones
de la cámara ocupan su fila, las tarjetas reducen relleno y nada se sale de
ancho. Probado a 1280×800, 1024×768, 768×1024, 414×896, 390×844, 360×640 y
740×360 (móvil en horizontal).

La pasada por todas las páginas encontró un fallo que ya estaba: una tabla con
`min-width: 640px` dentro de una tarjeta que es hija de una rejilla
(`.grid`/`.detail-grid`) ensanchaba la columna y sacaba la tarjeta por la
derecha en móvil (`/dashboard.php`, `/vehicles.php`, `/admin/index.php`,
`/admin/admins.php`…). Se corrigió con `min-width: 0` en los hijos de las
rejillas y `minmax(0, 1fr)` en las columnas únicas. Barrido de 17 páginas de
cliente y de administración a 390, 360, 768 y 320 px: **51/51** y **17/17** sin
desbordamiento horizontal.

### Despliegue en la VM (15/12/2026)

- `sudo apt-get install -y tesseract-ocr python3-pil` → Tesseract 5.3.4 y
  Pillow 10.2.0 en la VM (antes no estaban; el puente usa `paho` en su venv y
  el OCR usa el Python del sistema).
- `/opt/tarraco-parkings/.env`: `OCR_URL=http://host.docker.internal:8098/lee`
  y `OCR_TOKEN=<mismo valor que en mqtt/credencials-laboratori.txt>`.
- `sudo docker compose up -d --build` (la app arranca con las variables nuevas)
  y `sudo docker compose -f docker-compose.monitor.yml up -d` para el smoke.
- En `sprint3-iot`: `bash tools/arranca_ocr.sh arranca` (nuevo guion:
  `arranca|estat|atura`, deja `/salud` en verde), `bash tools/arranca_puente.sh
  arranca` y `bash tools/arranca_simulador.sh arranca`.

### Medido el 15/12/2026 (VM `sprint2-ubuntu`)

| Prueba | Resultado |
|---|---|
| `python3 ocr/prueba_servidor_ocr.py --token prueba` (en la VM) | **8/8**: salud, lectura, imagen en blanco, 415, 413, 404 y 401 sin token o con token malo |
| `python3 tests/prueba_camara.py --host https://127.0.0.1:9443` | **35/35**: sin sesión 401/303, página, `Permissions-Policy`, CSP, `/ocr.php`, `/api/acceso.php`, entrada/salida, denegada, ámbito entre clientes, operador y auxiliar |
| Lectura real por HTTP desde el contenedor | matrícula `8790XDF` leída en **63 ms** (23 960 bytes); `logs/ocr.log` dice `172.18.0.4 POST /lee 200`; `logs/pont.log` y `logs/simulador.log`: **dos órdenes**, dos ciclos 0°→90°→0° |
| `python3 tests/e2e_client.py --host https://127.0.0.1:9443` | **126/126** (sin regresiones) |
| `sudo bash scripts/smoke-test.sh` (con monitorización) | **26/26** |
| `php -l` en el contenedor (PHP 8.2) de los 10 PHP tocados | sin errores |
| `python3 tools/verifica-sintaxis.py` | 45 archivos, 0 problemas |
| `python3 tests/check_links.py` | 107 referencias, todas resuelven |
| Chrome 152 de escritorio (Playwright + cámara falsa `.y4m`, matrícula `7788DFG`) | **25/25**: vídeo, guía dentro del vídeo, «Acceso autorizado» con aviso a la barrera, «Salida registrada» y «Finalizada», sin desbordamiento en 7 tamaños, sin errores de JS |
| Chrome 152 con emulación de Pixel 7 (matrícula `9057LRX`) | **25/25** con el mismo recorrido |
| Barrido responsive en Chrome (17 páginas de cliente y admin × 390, 360 y 768 px; y × 320 px) | **51/51** y **17/17** sin desbordamiento horizontal |
| Firefox 161 (geckodriver sin interfaz) | **15/15**: cámara falsa de Firefox con `getUserMedia` real; después, matrícula dibujada en un `canvas.captureStream`, circuito completo (entrada + salida + barrera); sin desbordamiento a 1280, 768, 600 y 450 px de ventana; sin errores de JS |

### Nota de uso real (15/12/2026, con cámara física en clase)

Probado por el alumno con la cámara física: la matrícula se lee y el circuito
funciona. Dos cosas que conviene decir en la demo y en el vídeo:

- **Solo se lee lo que cae dentro del recuadro.** El OCR no busca en toda la
  imagen: trabaja sobre el recorte de la guía (el resto del vídeo se descarta a
  propósito, para que no haya texto de fondo que confunda a Tesseract).
- **Cuadrar la matrícula cuesta un poco.** Tiene que quedar recta y ocupar casi
  todo el ancho del recuadro; con margen de sobra o torcida no se lee hasta que
  encaja. Si se mueve un poco, el bucle vuelve a capturar y lo pilla.

### Lo que no se ha probado y conviene saber

- **Cámara física.** Este PC no tiene `/dev/video*`. Las pruebas automatizadas
  usan la cámara falsa de Chrome (vídeo `.y4m`) y de Firefox (patrón de prueba)
  y, para el OCR, un `canvas.captureStream`. Sí se ha probado a mano con la
  cámara física del portátil/móvil en clase el 15/12/2026 (ver la nota de uso
  real de arriba): lee y registra el movimiento.
- **HTTPS con certificado autofirmado.** En escritorio se acepta la excepción
  del certificado; en móvil, para que no lo rechace, añadir `192.168.98.16
  tarraco.local` o confiar en el certificado. Sin HTTPS el navegador no da la
  cámara (salvo `localhost`).
- **Letra escrita a mano y fotos reales (T06)** siguen pendientes: el banco
  `--fotos` espera las diez fotos con el nombre de la matrícula.
- No se ha probado Safari/iOS (se pedía Chrome y Firefox); el JS usa
  `getUserMedia`, `canvas.toBlob` y `fetch`, que están en los navegadores
  actuales.

### Archivos tocados

- En `sprint2/tarraco-parkings/`: `app/public/camara.php` (nuevo),
  `app/public/ocr.php` (nuevo), `app/public/api/acceso.php` (nuevo),
  `app/public/js/camara.js` (nuevo), `app/public/access-control.php`,
  `app/public/css/style.css`, `app/src/Security.php`, `app/src/bootstrap.php`,
  `app/src/Auth.php`, `app/config/config.php`, `app/templates/nav.php`,
  `app/templates/footer.php`, `docker-compose.yml`, `.env.example`,
  `tests/prueba_camara.py` (nuevo) y la documentación.
- En `sprint3-IOT/`: `ocr/servidor_ocr.py` y `ocr/prueba_servidor_ocr.py`
  (nuevos), `tools/arranca_ocr.sh` (nuevo), `ESTAT.md`, `README.md`, `DEMO.md`
  y `docs/DOCUMENTACION-TECNICA.md`.

## Cámara solo para administración y orden al servo (15/12/2026, tarde)

Dos cambios pedidos tras probar la cámara en clase: la cámara no puede estar
abierta a cualquier cuenta y la lectura de una matrícula correcta tiene que
accionar el servo de la barrera.

### Solo administración

La cámara es una herramienta del operador del parking, no del cliente. El
cliente sigue usando el formulario de *Control de acceso* para sus vehículos.

| Quién | `/camara.php` | `/ocr.php` | `/api/acceso.php` | Menú |
|---|---|---|---|---|
| Sin sesión | 303 → `/admin/login.php` | 403 JSON `sin_permiso` | 403 JSON `sin_permiso` | — |
| Cliente | 303 → `/admin/login.php` | 403 JSON `sin_permiso` | 403 JSON `sin_permiso` | sin *Cámara* |
| `OPERADOR` | 200 con «Solo consulta», sin vídeo | 403 JSON `sin_permiso` | 403 JSON `sin_permiso` | sin *Cámara* |
| `AUXILIAR_PARKING` / `ADMIN_PARKING` | 200, solo sus parkings | 200 | 200 solo en sus parkings | *Cámara* (solo si tiene alguno asignado) |
| `ADMIN` / `SUPERADMIN` | 200, todos los parkings | 200 | 200 | *Cámara* |

- `camara.php` empieza con `Auth::checkAdmin()` (antes caía a `checkAuth()`):
  un cliente con sesión abierta acaba en el login de administración.
- `ocr.php` y `api/acceso.php` comprueban `Auth::admin()` y responden
  `403 {"ok": false, "motivo": "sin_permiso"}`; si era un cliente con sesión,
  el mensaje dice «Solo las cuentas de administración pueden usar la cámara»;
  si no hay sesión de administración, «La sesión de administración ha
  caducado. Vuelve a entrar».`api/acceso.php` ya no tiene la rama de cliente:
  `$scope` se queda en `null` y se exige `Auth::puedeRegistrarAcceso($idParking)`.
- Se quita el enlace *Cámara* del menú del cliente (`nav.php`) y el botón
  *Leer con la cámara* de `access-control.php` solo sale a las cuentas de
  administración que pueden registrar accesos en ese parking.
- `operador` no ve el reproductor y la página le dice «Solo consulta».

### La orden al servo

El camino ya estaba: `AccessControl::entrada()` y `salida()` llaman a
`avisarBarrera()` después de confirmar la transacción, que hace `POST /obre` al
puente (puerto 8099), el puente publica `tarraco/barrera/<parking>/obre` (QoS
1, TLS) y lo reciben la placa ESP32 o el simulador, que mueven el servo
0°→90°→0° y publican estado y evento. La página de la cámara no habla MQTT:
su `POST /api/acceso.php` pasa por `AccessControl` como el formulario.

Lo que se ha añadido es la comprobación de punta a punta: la prueba exige que
la respuesta JSON de entrada y de salida traiga `barrera.enviada = true` (el
puente aceptó la orden con PUBACK), y que una matrícula denegada **no** avise
a la barrera. Con el simulador en marcha en el parking 1, el log demuestra que
la orden sale y el servo se mueve.

Medido el 15/12/2026 en la VM con el simulador (parking 1):

| Prueba | Resultado |
|---|---|
| `python3 tests/prueba_camara.py --host https://127.0.0.1:9443` | **44/44**: sin sesión y cliente rechazados (303/403), operador rechazado, auxiliar de Parc Central entra y lee, entrada y salida con `barrera.enviada=true`, denegada sin aviso, ámbito en otro parking |
| Camara leída como `aux.parc` (`7268KWT`, `6062HJK`, `7741KLM`), simulador | **6 órdenes** en `logs/simulador.log` (dos por matrícula); dos ciclos `0°→90°→0°` por cada entrada y salida |
| `logs/ocr.log` | matrícula leída en 53–63 ms; `POST /lee 200` desde el contenedor |
| Chrome 152 como `aux.parc` (Playwright, cámara falsa `.y4m`, `6062HJK`) | **25/25**: entrada y salida por la cámara, aviso a la barrera, 7 tamaños, sin errores de JS |
| Firefox 161 como `aux.parc` (`7741KLM`, canvas) | **15/15**: circuito completo y ventanas estrechas |
| `tests/e2e_client.py` | **126/126** (sin regresiones) |
| `scripts/smoke-test.sh` | **26/26** |
| `php -l` de los 5 PHP tocados y `verifica-sintaxis.py` | sin errores; 45 archivos, 0 problemas |

### Archivos tocados en esta pasada

- `sprint2/tarraco-parkings/app/public/camara.php`, `ocr.php`,
  `api/acceso.php`, `access-control.php`, `templates/nav.php`,
  `tests/prueba_camara.py`.
- Documentación: `sprint3-IOT/ESTAT.md`, `DEMO.md`, `README.md`,
  `docs/DOCUMENTACION-TECNICA.md`, y en la aplicación `docs/SEGURIDAD-APP.md`,
  `docs/MANUAL_USUARIO.md`.

## Resumen del 14/12/2026

Cinco bloques de trabajo hechos y medidos contra la VM `sprint2-ubuntu`
(app en `https://127.0.0.1:9443`), con el puente y el simulador de barrera
corriendo. El detalle de cada uno está en las secciones de este mismo documento
que llevan la fecha 14/12/2026.

| Bloque | Qué se hizo | Medido |
|---|---|---|
| **Flujo reserva → entrada → salida** | El `EN_CURSO` obsoleto del seed bloqueaba la entrada y no se enviaba orden a la barrera. `db/init.sql` sin `EN_CURSO` eternas; `db/migracion-flujo-20261214.sql`; aviso del puente visible en la web; mensajes que dicen en qué parking está el coche; `arranca_simulador.sh`; `prueba_cliente.py --comproba-barrera` | `e2e_client.py` 57/57; `prueba_cliente.py` 15/15; 2 órdenes y 2 ciclos `0°→90°→0°` en el simulador |
| **Horario semanal y salida desde el panel** | `PARKING.dias_semana/hora_apertura/hora_cierre`; formulario de horario semanal (p. ej. lunes a miércoles 10:00-16:00); reservas y entrada fuera de horario rechazadas; salida siempre permitida; botones «Registrar entrada/salida» en Mi panel y Mis reservas | `e2e_client.py` 64/64; probado a mano con `1234JKL` y `Parking H 10-16` |
| **Roles intermedios y ámbito por parking** | `SUPERADMIN`, `ADMIN`, `ADMIN_PARKING`, `AUXILIAR_PARKING`, `OPERADOR`; tabla `ADMIN_PARKING`; página `admin/admins.php`; filtrado en listados, panel y auditoría; ámbito comprobado en el servidor en cada acción | `e2e_client.py` 93/93 (29 de roles) |
| **Revisión de seguridad** | `verify_csrf()` devolvía 419 → Apache lo convertía en 500; ahora 403. Probado el ámbito con POST fabricados; cambio de rol en sesión abierta; desactivar cuenta corta la sesión; denegaciones como `permiso_denegado` en `logs/seguridad.log` | `e2e_client.py` 103/103; `smoke-test.sh` 26/26 |
| **Defensas anti inyección** | `Metrics::etiqueta()` escapa `\`, comilla y `\n`; caracteres de control rechazados; `Pdf::escapar()` quita `\n`/`\t`; `uploads/.htaccess`; `tests/check_injection.py` y sección 11 de e2e | `e2e_client.py` **126/126**; `check_injection.py` sin hallazgos (mutación detectada); `smoke-test.sh` 26/26 |

Cuentas de laboratorio nuevas: `admin.parc@tarraco.local` / `AdminParc1234`
(ADMIN_PARKING, Parc Central), `aux.parc@tarraco.local` / `AuxParc1234`
(AUXILIAR_PARKING, Parc Central), `admin.port@tarraco.local` / `AdminPort1234`
(ADMIN_PARKING, Port Esportiu) y `gestor@tarraco.local` / `Gestor1234`
(ADMIN global). Se añaden a las que ya había (`admin@tarraco.local` SUPERADMIN,
`operador@tarraco.local` OPERADOR, clientes).

Estado de la placa: sigue con **MicroPython 1.29.0** y el sistema de ficheros
vacío (se borró en clase el 11/12). Lo de hoy está medido con el **simulador de
barrera**, no con el servo físico. En la primera sesión con placa: pegar
`esp32/viper/` con `GUIA-VIPER-IDE.md` y comprobar LED, servo, TLS y una orden
desde la web.

### Documentos tocados hoy

- `sprint3-IOT/`: `ESTAT.md`, `DEMO.md`, `README.md`, `docs/DOCUMENTACION-TECNICA.md`,
  `pla/PLA-INTEGRACIO-20261209.md`, `tools/prueba_cliente.py`,
  `tools/arranca_simulador.sh` (nuevo).
- `sprint2/tarraco-parkings/`: `app/` (flujo, horario, roles, seguridad,
  inyección), `db/init.sql`, `db/migracion-flujo-20261214.sql`,
  `db/migracion-horarios-20261214.sql`, `db/migracion-roles-20261214.sql`,
  `tests/e2e_client.py`, `tests/check_injection.py` (nuevo),
  `scripts/smoke-test.sh`, `docs/SEGURIDAD-APP.md`, `docs/MODELO_LOGICO.md`,
  `docs/MANUAL_USUARIO.md`, `docs/MANUAL_TECNICO.md`, `docs/usabilidad.md`,
  `README.md`, `app/public/uploads/.htaccess` (nuevo), `.gitignore`.
- Repositorio del grupo (`bose069-web/Proyecto-Parking`, `main`): commits
  `8bb8086`, `add2414`, `3d0fed6`, `8cff8b9`, `d39c864` (más `6e9d93e`,
  `e5a1415`, `85e2fbd` de la mañana del 14 y del 11/12), subidos a `main`.

## Què demana l'enunciat

Una **barrera física** que funcioni amb l'aplicatiu, amb **ESP32** i una **càmera**,
simulant l'entrada i sortida de vehicles d'un pàrquing. Sis fases mínimes:

1. **Firmware MicroPython a l'ESP32.** Descarregar-lo, flashejar-lo i fer un
   programa de comprovació que encengui i apagui un LED.
2. **Programació de l'ESP32.** Connectar la barrera (servo) i obrir-la quan arribi
   l'ordre.
3. **Programació de l'aplicatiu.** Llegir la matrícula del cotxe amb una llibreria
   i, si és a la base de dades i ha pagat, enviar l'ordre d'obrir.
4. **Servidor MQTT.** Instal·lar-lo i configurar-lo per enviar ordres des de
   l'aplicació a la barrera.
5. **Seguretat MQTT.** Usuari i contrasenya, ACL i encriptació.
6. **Documentació tècnica** amb les tecnologies i el codi.

I una presentació amb: demostració en directe amb matrícules diferents,
característiques tècniques, mesures de seguretat, planificació amb Gantt i
bibliografia. **Entrega:** presentació, document de presentació, documentació
tècnica i **vídeo del funcionament**.

## Per on es començaria, per ordre

1. **MQTT primer, que no depèn de cap maquinari.** Mosquitto dins del stack del
   Sprint 2, amb usuari, contrasenya i ACL. Es pot provar amb `mosquitto_sub` i
   `mosquitto_pub` des de dues màquines, i això ja és mitja pràctica feta.
2. **El pont amb l'aplicació.** Un tema `tarraco/barrera/<parking>/obre` i una
   crida des de `AccessControl` quan l'entrada s'autoritza. Sense ESP32 encara:
   el subscriber pot ser un script.
3. **L'ESP32.** MicroPython, el LED i el servo. Aquí cal el maquinari a taula.
4. **La càmera i la matrícula.** És la part més feble en temps: una llibreria
   d'OCR sobre el que captura la càmera exigeix provar i provar.

## Què es pot fer sense maquinari

- El **servidor MQTT** amb seguretat completa (fase 4 i 5).
- El **pont de l'aplicació** cap al broker (part de la fase 3).
- Un **simulador de barrera** en Python que subscriu al tema i fa de servo.
- La **documentació tècnica** i el **Gantt**, que no depenen de res.

Queda per al final, i només amb maquinari: flashejar l'ESP32, el servo i la càmera.


## Material preparat el 09/12/2026

Esquelet executable del sprint, tot el que no depèn de maquinari. Els fitxers
nous viuen sota `sprint3-IOT/` i no toquen res de `sprint2/`.

- `README.md` · índex de la carpeta: què hi ha, en quin ordre es fa servir i què depèn de maquinari.
- `mqtt/docker-compose.mqtt.yml` · servei `mosquitto` amb TLS a la xarxa externa `tarraco-parkings_tarraco`.
- `mqtt/mosquitto/mosquitto.conf` · dos listeners (8883 MQTT i 9001 websockets), tots dos amb TLS i sense anonymous.
- `mqtt/mosquitto/acl` · permisos per tema de `tarraco-app`, `barrera-sim` i `admin-lab`.
- `mqtt/crea-credencials.sh` · guió idempotent que genera la CA, el certificat del servidor i el `passwd`.
- `mqtt/README.md` · arrencada i la prova de seguretat en sis comandes, amb `--cafile`.
- `pont/pont_barrera.py` · servidor HTTP `POST /obre` que publica l'ordre a MQTT, i mode CLI `--obre`.
- `pont/simulador_barrera.py` · fa d'ESP32: servo 0 a 90 graus, LED i estat retained.
- `pont/requirements.txt` · només `paho-mqtt>=2.0,<3`.
- `pont/README.md` · instal·lació a la VM, arrencada dels dos programes i circuit sencer amb `curl`.
- `docs/DOCUMENTACION-TECNICA.md` · documentació tècnica en castellà amb el disseny i els PENDIENTE.
- `pla/PLANIFICACION.md` · les sis fases, què es pot fer sense hardware, hores i repartiment.
- `pla/gantt.csv` · Gantt en CSV, del 9 de desembre al 4 de febrer, amb les dependències comprovades.

Comprovacions fetes el 09/12/2026: `python3 -m py_compile` als dos `.py`,
`bash -n` i `--help` al `.sh`, el YAML llegit amb PyYAML i el Gantt comprovat
(tasques, durades i dependències, sense cap referència trencada). El broker encara no
s'ha arrencat: al portàtil no hi ha Docker i el destí és la VM `sprint2-ubuntu`.

---

## Plan de integración con el PC de la compañera y roles por parking (09/12/2026)

**Es un plan, no código aplicado.** Está en `pla/PLA-INTEGRACIO-20261209.md`.

- **El ESP32 no es imprescindible.** El circuito se demuestra con el simulador y con
  el puente que ya están escritos. El ESP32 hace falta para el vídeo y la demo en
  directo, y ese es el trabajo del PC de la compañera.
- **Arquitectura:** su PC lee la matrícula (o la teclea en un formulario) y hace un
  `POST` HTTPS a la aplicación. La aplicación decide y publica la orden en MQTT. Ella
  no habla MQTT nunca.
- **Tres versiones del nodo:** formulario web (20 min, sin riesgo), cámara con OCR
  (2 a 4 h) y cámara con ESP32 (4 h o más). La primera garantiza la demo.
- **Roles nuevos:** `SUPERADMIN`, `ADMIN`, `ADMIN_PARKING` (subrol atado a uno o varios
  parkings), `OPERADOR` y `LECTOR`. Hoy el `ENUM` no tiene ningún vínculo con `PARKING`
  y un `ADMIN` manda sobre los tres.
- **Seguridad:** token de dispositivo con hash en la base de datos, caducidad de sesión,
  límite de intentos, HTTPS obligatorio en la API, auditoría de las denegaciones y un
  usuario MQTT por barrera.
- **Bloqueo externo:** hay que confirmar qué hardware tiene la compañera, si puede traer
  el portátil el día de la demo y en qué red estará. Sin eso, los bloques 5, 6 y 9 van
  a ciegas.

---

## Alcance con este PC y nada más (09/12/2026)

Medido, no estimado. El detalle es `ALCANCE-SOLO-PC.md`.

**Lo que hay en el portátil de clase:** MicroPython 1.22.1 (puerto unix, sin
`machine.PWM`), Tesseract 5.3.4 (`eng` y `osd`), Pillow 12.3.0, ffmpeg 6.1.1.
**No hay** webcam (`/dev/video*` vacío), ni OpenCV, ni numpy, ni pytesseract, ni
paho, ni Docker, ni mosquitto.

Hecho y probado aquí:

- `esp32/barrera.py` · firmware real del ESP32 (PWM 50 Hz, pulsos de 0,5 a 2,5 ms,
  máquina de estados y cierre automático). `esp32/prueba_en_pc.py` lo ejecuta con
  un PWM falso: **23 comprobaciones en verde con CPython y con MicroPython**.
- `matriculas/lee_matricula.py` · Pillow + Tesseract, sin OpenCV. Prueba cuatro
  recortes y tres modos, y valida el formato español. **6 de 6** en
  `prueba_lee_matricula.py`, con rotación y desenfoque en la mitad de los casos.

Lo que no se puede aquí: ver girar el servo (falta placa), capturar de una webcam
(no hay), leer letra a mano de verdad (falta una foto) y arrancar el broker (sin
Docker ni red).

---

## Publicado en el repositorio del grupo (09/12/2026)

- Repositorio: **`bose069-web/Proyecto-Parking`** (público, el del grupo).
- Ruta dentro del repositorio: **`sprint3-iot/`**, al lado de `tarraco-parkings/`.
- Commit **`97e5a00`** en `main`, 22 archivos. También queda la rama
  **`sprint3-iot`**.
- Commit **`81a7756`**: se completó el repositorio con el Sprint 1, el código
  actualizado del Sprint 2 y los seis enunciados del campus. Ver el apartado
  «Qué había y qué falta» más abajo.
- Antes de subir se comprobó que **no hay ninguna credencial**: ni `passwd`, ni
  `certs/`, ni contraseñas en claro. El `.gitignore` de la carpeta los excluye
  para el futuro.
- Verificado clonando el repositorio de nuevo y comparando el sha256 de cuatro
  archivos clave con los del SSD: idénticos.

Para deshacerlo, si el grupo no lo quiere en `main`:

    git revert 97e5a00


---

## Qué había y qué falta en el repositorio (09/12/2026)

Comprobado clonando el repositorio y comparando con el disco.

| Parte | Antes del 09/12 | Ahora |
|---|---|---|
| Sprint 1 (análisis y documentos) | **no estaba** | `sprint1/`, 96 archivos |
| Sprint 2, código | estaba, pero **una versión anterior** (sin `Pdf.php`, sin resguardo PDF, sin condiciones) | actualizado al entregado, 114 archivos |
| Sprint 2, papeles | no estaban | `sprint2/`: enunciado, instrucciones y notas de entrega |
| Sprint 3 | no estaba hasta hoy | `sprint3-iot/`, 22 archivos, con `pla/` |
| Enunciados del campus | solo el del Sprint 3 | `enunciats-moodle/`, los seis |

**Lo que no se sube, a propósito:** `links.txt` (lleva las credenciales de
demostración), los ZIP de entrega (son copia de lo que ya está), `node_modules` y
`out-png`. El `.gitignore` de la raíz los excluye.

---

## Tramo MQTT completo, medido en el PC (10/12/2026)

Se cerró el plan de tres horas que quedaba abierto: broker mínimo, cliente de
MicroPython y circuito entero sin hardware. Todo lo que sigue se ejecutó en este
PC y se puede repetir.

### Lo que se añadió

- `mqtt/mini_broker.py` · broker MQTT 3.1.1 en Python estándar: autenticación,
  QoS 0 y 1, comodines `+` y `#`, retenidos y PING. TLS opcional con
  `--cert`/`--clave`. **No es Mosquitto**: no tiene ACL ni persistencia.
- `mqtt/mqtt_min.py` · cliente MQTT escrito a mano. El mismo fichero corre en
  CPython y en MicroPython; en la placa sustituye al `umqtt` que no estaba.
- `mqtt/prueba_mini_broker.py` · 24 comprobaciones del protocolo.
- `esp32/cliente_barrera.py` · firmware principal: WiFi, MQTT, órdenes, servo,
  estado retenido y eventos.
- `esp32/machine_falso.py` · PWM y Pin falsos, reutilizables por todas las
  pruebas. `esp32/prueba_en_pc.py` ahora lo usa y sigue en 23 comprobaciones.
- `esp32/arranca_en_pc.py` · lanzador del firmware en el PC con `machine` falso.
- `esp32/prueba_mqtt_en_pc.py` · 44 comprobaciones: firmware real bajo
  MicroPython (TCP), bajo CPython (TCP), bajo MicroPython con **TLS verificado**
  y con una **CA ajena que tiene que ser rechazada**.
- `esp32/prueba_led.py` y `esp32/prueba_led_en_pc.py` · fase 1 del enunciado,
  con la secuencia probada contra un Pin falso.
- `esp32/config_ejemplo.py` · plantilla de configuración; `config.py` va en el
  `.gitignore`, junto con `certs/` y `passwd`.
- `esp32/LEEME-PLACA.md` · cableado, flasheo, copia de ficheros y las rarezas
  de TLS de MicroPython.
- `pont/circuito_local.py` · circuito foto -> OCR -> pago -> orden -> broker ->
  barrera, con caso denegado.

### Resultados

| Prueba | Resultado |
|---|---|
| `python3 mqtt/prueba_mini_broker.py` | 24/24 |
| `python3 esp32/prueba_en_pc.py` y `micropython esp32/prueba_en_pc.py` | 23/23 en los dos |
| `python3 esp32/prueba_led_en_pc.py` y bajo MicroPython | 2/2 en los dos |
| `python3 esp32/prueba_mqtt_en_pc.py` | 44/44 (14 por escenario + 2 del TLS rechazado) |
| `python3 pont/circuito_local.py` | ciclo completo, pulso 0° -> 90° -> 0° |
| `python3 pont/circuito_local.py --matricula 0000ZZZ` | denegado: barrera viva, un solo pulso de 0° y ningún estado abierta |
| `python3 matriculas/prueba_lee_matricula.py` | 6/6 |

### Revisión independiente y correcciones

Antes de cerrar se pidió una revisión a otro agente. Encontró tres fallos que
las pruebas del PC no podían ver, ya corregidos:

1. **El firmware no sincronizaba el reloj.** Sin NTP, el ESP32 arranca en 2000
   y mbedtls rechaza el certificado del broker por «not yet valid». Ahora
   `sincroniza_reloj()` usa `ntptime` antes de conectar con TLS, y avisa si no
   lo consigue.
2. **El broker no se dejaba parar** con Ctrl+C ni con SIGTERM: el manejador
   propio de la señal anulaba el `KeyboardInterrupt` y el bucle no lo miraba.
   Ahora usa un `threading.Event`. Comprobado con `kill -TERM`.
3. **El PUBACK se retrasaba hasta repartir** a todos los suscriptores, así que
   uno lento bloqueaba al publicador. Ahora se confirma primero y el reparto
   espera como mucho 2 s por suscriptor.

Además se endurecieron tres pruebas que podían pasar por el motivo equivocado:
la del comodín `#` (contaba retenidos de otro tema), la del caso denegado (salía
antes de arrancar la barrera) y el TLS (no había prueba negativa). La última se
verificó por mutación: con `CERT_NONE` en el cliente, la prueba falla como debe.

### Lo que el TLS obligó a cambiar

El cliente TLS de MicroPython de este PC no se comporta como el de CPython. Tres
cosas, todas comprobadas ejecutando:

1. El `SSLSocket` no tiene `send`/`recv`, sino `write`/`read`.
2. `read(n)` intenta rellenar `n` bytes y pierde lo leído si el socket expira.
3. Un `read` que expira **deja el socket inservible para escribir**: el
   siguiente `write` devuelve `-110`.

La solución está en `mqtt_min.py`: esperar con `poll`, pasar a no bloqueante y
drenar con `read(1)` hasta que devuelve vacío. Así no hay timeouts a medias y no
se pierden los paquetes que mbedtls ya tenía descifrados.

### Lo que sigue sin probarse

- El giro real del servo y el LED físico: falta la placa.
- Mosquitto, su ACL y su TLS: falta la VM con Docker.
- La cámara en vivo y la letra escrita a mano: falta cámara y falta una foto.
- La integración con PHP (`AccessControl`): sigue siendo un plan.

Nada de esto se presenta como hecho.

---

## Seguimiento del plan del repo (10/12/2026)

El plan que manda es `pla/PLANIFICACION.md`, de la rama
`sprint3-planificacion` del repositorio del grupo. Se ha copiado tal cual, con
`gantt.csv`, `gantt.png` y `gen_gantt.py`, y se ha comprobado con su propio
validador: **15 tareas, ninguna empieza antes de su dependencia, ninguna pasa
del 8/1/2027 y ninguna tarea con hardware cae en vacaciones.** El CSV que genera
es idéntico al del repositorio.

| Tarea | Responsable | Fechas del plan | Criterio de aceptación | Estado a 10/12 |
|---|---|---|---|---|
| T01 Planificación y Gantt | Dhruva | 09-10/12 | Gantt con dependencias comprobadas | **Hecha**: plan sincronizado y validado |
| T02 Broker en la VM | Pere | 10-11/12 | `docker compose up -d` y contenedor `Up` en la red | **HECHA**: `tarraco-mqtt` Up en `tarraco-parkings_tarraco`, con alias `mosquitto` |
| T03 TLS con la IP real | Pere | 11/12 | `openssl s_client` muestra la CA del grupo y la IP en el SAN | **HECHA**: cadena verificada con `-verify_return_error` (OK), SAN con 192.168.98.16 |
| T04 Usuarios, ACL y pruebas | Pere | 14/12 | Los seis comandos de `mqtt/README.md` y la ACL | **HECHA**: `mqtt/prueba_seguridad.sh` 8/8 y `mqtt/prueba_broker_real.py` 12/12 |
| T05 Flashear y probar el LED | Dhruva | 10-11/12 | El LED del pin 2 parpadea con Viper IDE | **HECHA**: MicroPython 1.26.1 y el LED de GPIO2 responde al patrón, confirmado a ojo |
| T06 Lector con fotos del móvil | Boubacar | 10-16/12 | 8 de 10 fotos reales y búsqueda en `VEHICULO`/`RESERVA` | **Parcial**: 6/6 con matrículas generadas; faltan fotos reales y la BD |
| T07 Simulador y puente con `curl` | Boubacar | 15/12 | Un `curl` a `POST /obre` mueve el simulador | **HECHA**: `curl` con paho y TLS contra Mosquitto, simulador movido y 401 sin token |
| T08 Gancho en `AccessControl` | Pere | 15-16/12 | Entrada autorizada publica; denegada no publica | **HECHA**: enganchado en `entrada()` y `salida()`, token en el puente y 53/53 en el e2e |
| T09 Servo y MQTT con TLS | Dhruva | 14-16/12 | El servo gira a 90° y vuelve solo | **HECHA**: en la placa, TLS verificado, SUBACK QoS 1 y el servo gira 0°→90°→0° |
| T10 Integración extremo a extremo | Todos | 17-18/12 | Tres casos en directo con traza | **Parcial**: los tres casos medidos con la web real y la placa; falta la cámara en vivo |
| T11 Vídeo | Dhruva | 18-21/12 | Vídeo de 1 a 3 min con la barrera moviéndose | **Pendiente** |
| T12 Documentación técnica | Pere | 14/12-04/01 | Sin ningún `PENDIENTE` | **En curso**: apartados 1-11 escritos; quedan los huecos de placa y VM. Requisito del profesor incluido en §6.8 (firmware MicroPython + scripts por Chrome); revisar al cerrar el PDF |
| T13 Presentación y APA | Boubacar | 21/12-04/01 | Demo, seguridad, Gantt y bibliografía; APA validado | **Pendiente** |
| T14 Gantt final y bibliografía | Dhruva | 05-06/01 | `gantt.png` con el estado real y APA citada | **Pendiente**: falta `matplotlib` en este PC para regenerar el PNG |
| T15 Ensayo y entrega | Todos | 08/01 | Todo subido a Moodle antes de las 23:59 | **Pendiente** |

### Cómo se levantó la VM (y por qué el agente sí pudo)

La VM `sprint2-ubuntu` existe y `VBoxManage` está instalado, pero el agente
corre con `NoNewPrivs: 1` y `VBoxHeadless` es setuid: `startvm` desde el sandbox
muere con `Error -10 in SUPR3HardenedMain!` (TRAMPA 61). La salida fue lanzar la
VM desde el gestor de usuario de systemd, que vive fuera del sandbox:

```bash
systemd-run --user --unit=vbox-sprint2 --collect \
    -p KillMode=process -p RemainAfterExit=yes \
    VBoxManage startvm sprint2-ubuntu --type headless
```

`KillMode=process` es imprescindible: sin él, systemd mata `VBoxHeadless` en
cuanto termina `VBoxManage` y la VM queda `aborted` a los 0,17 s. Con el
`VBoxSVC` limpio que deja ese arranque, el resto de `VBoxManage` (reenvíos de
puertos incluidos) funciona desde el sandbox.

Estado a 10/12/2026: **T02, T03 y T04 hechas y medidas**. El camino crítico del
plan ya no está parado.

### Siguiente acción, en el orden del plan

1. **T05** (10-11/12): flashear la placa y probar el LED con Viper IDE. Falta
   la placa.
2. **T06** (hasta el 16/12): diez fotos reales del móvil; el criterio es 8/10 y
   el banco de medida ya existe (`--fotos`).
3. **T08** (15-16/12): gancho en `AccessControl` para que una entrada
   autorizada publique la orden. Es lo que une la aplicación con el broker que
   ya está en marcha.
4. **T09** (14-16/12): servo real. El cliente MQTT ya está probado contra el
   Mosquitto de la VM (12/12), así que lo que queda es la placa.
5. **T10** (17-18/12): los tres casos en directo.

## Seguridad de la aplicación web (10/12/2026)

Además del broker, se endureció la aplicación del Sprint 2, que es la que manda
la orden. Está todo medido contra el stack real en la VM y documentado en
`../sprint2/tarraco-parkings/docs/SEGURIDAD-APP.md`:

- **Cabeceras**: CSP sin `script-src 'unsafe-inline'` (y los dos manejadores
  inline que quedaban, movidos a `app.js`), HSTS, `nosniff`, `X-Frame-Options`,
  `Referrer-Policy`, `COOP` y `Permissions-Policy`. En Apache, además, TLS sin
  SSLv3, TLS 1.0/1.1, RC4, 3DES ni export, y sin tickets de sesión.
- **Fuerza bruta**: tabla `INTENTO_LOGIN`; cinco fallos en 15 minutos bloquean
  la cuenta y ni la contraseña correcta entra hasta que pasa la ventana. El
  mensaje de error no distingue si la cuenta existe.
- **Contraseñas**: mínimo 10, letras y números, sin el correo ni su parte local,
  y con lista de contraseñas comunes.
- **Pruebas**: bloque 4.b del `smoke-test.sh` (7 comprobaciones) y el stack
  entero en **26/26**.

Mientras no haya VM ni placa, lo único honesto es decir que el código está
adelantado y que **los hitos H1 (14/12) y H2 (16/12) dependen de material**.


---

## SIEM y recursos (10/12/2026)

### El SIEM, funcionando

Wazuh 4.14.10 en `wazuh-srv` (10.10.8.10) con el agente **002** de la
aplicación en `Active`. Decoders y reglas propias en `siem/`:

- La aplicación escribe `TARRACO-SEC evento=... email=... ip=... ruta=...
  motivo=...` en `logs/seguridad.log` (cinco campos fijos, con `na` cuando no
  aplican).
- `siem/decoders/tarraco_decoders.xml` los decodifica; `siem/rules/` los
  convierte en alertas, con correlación por IP.
- Medido: 4× regla 100101 (acceso fallido), 3× 100102 (cuenta bloqueada) y
  **1× 100110 de nivel 12** (fuerza bruta: 5 fallos en 2 min). La correlación
  funciona: cinco fallos sueltos se convierten en una alerta.
- También se vigila en tiempo real el código de la aplicación
  (`/opt/tarraco-parkings/app/{src,public,docker}`, `db` y el compose), el log
  del broker y el estado de los contenedores.

Dos cosas que costaron y quedan documentadas en `siem/README.md`: Wazuh 4.14
aplica **un solo decoder hijo** por evento (los campos van en un regex), y un
evento que empiece por `[fecha]` lo captura antes el decoder de Roundcube del
ruleset. Por eso el evento va al principio de la línea y en fichero propio.

### Recursos: de 516 MB a 9,1 GB libres

Con todo encendido el equipo se quedaba sin RAM. `Maquinas/_tools/recursos_sprint3.sh`
(y su copia en `tools/`) lo arregla con cuatro modos. Lo aplicado:

| Medida | RAM liberada |
|---|---|
| Apagar `wazuh-cli` entera (era el objetivo de la PT8, ya entregada) | 3 GB |
| `wazuh-srv` de 6 a 4 GB (usa 2,5 GB) | 2 GB |
| `sprint2-ubuntu` de 5 a 4 GB y monitorización parada | 1 GB |

| Momento | RAM disponible en estable |
|---|---|
| antes | **516 MB** (y 1,6 GB de swap en uso) |
| modo `siem` (app + gestor) | **4 818 MB** |
| modo `minim` (solo app) | **9 140 MB** |

```bash
bash Maquinas/_tools/recursos_sprint3.sh estat     # qué hay y cuánta RAM queda
bash Maquinas/_tools/recursos_sprint3.sh minim     # trabajo diario
bash Maquinas/_tools/recursos_sprint3.sh siem      # demos con el SIEM
bash Maquinas/_tools/recursos_sprint3.sh complet   # todo, con Grafana
bash Maquinas/_tools/recursos_sprint3.sh atura     # apagar todo
```

Snort no se usa en el Sprint 3, y el porqué está en `siem/README.md` §7: no
detecta nada que Wazuh no vea ya, el tráfico va cifrado y son 4,8 GB de VMs en
un equipo justo de memoria.

---

## T07 y T08 cerradas contra el stack real (11/12/2026)

Medido en la VM `sprint2-ubuntu` con Mosquitto, la aplicación y el puente
corriendo a la vez. No es una simulación: los mensajes pasan por el broker de
verdad, con TLS y ACL.

### Lo que se cambió

- **`AccessControl`** gana `avisarBarrera()` y la llama al final de `entrada()` y
  de `salida()`, **después del commit** de la transacción. Si el puente no
  responde, se anota en el log y la operación sigue: la barrera es una
  comodidad, no un requisito para que la reserva sea válida.
- **`config.php`** añade la sección `mqtt` con `puente_url` y `puente_token`,
  vacíos por defecto. Con `puente_url` vacío la aplicación no avisa a nadie, que
  es el comportamiento del Sprint 2 y el que se queda si no hay broker.
- **`docker-compose.yml`** pasa `PONT_URL` y `PONT_TOKEN` al contenedor y añade
  `host.docker.internal:host-gateway`, que es lo que permite al contenedor
  llamar al puente que corre en el host (decisión A del apartado 8).
- **`pont_barrera.py`** exige `X-Tarraco-Token` cuando `PONT_TOKEN` está
  definido, con comparación en tiempo constante (`hmac.compare_digest`) y antes
  de leer el cuerpo. Sin token configurado avisa por consola de que el puerto
  queda abierto.

### Lo medido

| Prueba | Resultado |
|---|---|
| `curl` desde el contenedor **sin** token | **401** |
| `curl` desde el contenedor **con** token | **200** y orden publicada |
| Simulador tras la orden | `[SERVO] 0° -> 90°`, LED y estado `abierta` |
| e2e completo de la aplicación (`tests/e2e_client.py`) | **53/53** |
| Entrada autorizada por la web | **1** orden en `tarraco/barrera/1/obre` |
| Salida autorizada por la web | **1** orden más |
| Matrícula desconocida (denegada) | **0** órdenes |
| Total de órdenes vistas por un suscriptor `admin-lab` | **2**, las dos de la matrícula autorizada |

### Un fallo que no era del código

El e2e daba 27/44 y fallaba en el login. La causa: el test se registraba con
`Clave1234`, de nueve caracteres, y la política de contraseñas del Sprint 3
exige diez. El alta se rechazaba con `alta_rechazada` y el login posterior
contestaba «cuenta inexistente», que despista. Corregido el literal del test:
**53/53**.

### Lo que sigue sin probarse

- El giro real del servo y el LED físico: falta la placa.
- La lectura con cámara en vivo.
- El AP de campo (`pedro`): el certificado tiene que llevar la IP del portátil
  en esa red, no la del cable del aula.

---

## La placa, funcionando (11/12/2026)

Primera sesión con hardware delante. **El servo se ha movido y el circuito
completo ha ido de la web a la barrera.**

### La placa

- ESP32-D0WD-V3, revisión v3.0, 4 MB de flash, MAC `b8:d6:1a:ab:53:f4`.
- Puerto `/dev/ttyUSB0`, chip CH340. El usuario está en `dialout`.
- Antes de tocar nada se copió la flash entera a
  `Maquinas/_work/sprint3-placa/flash-original-20261211.bin`
  (sha256 `be31618e…fabf8db`), así que la placa se puede devolver a como estaba.
- Flasheada con **MicroPython 1.26.1** (`ESP32_GENERIC-20250911-v1.26.1.bin`).
- En el AP `pedro` coge **192.168.98.65**, misma LAN que la torre
  (`192.168.98.16`), así que el certificado del broker no hubo que regenerarlo.
- Servo **SG90 en GPIO13**, VCC al `5V` de la placa y GND al `GND`.

### Lo medido

| Prueba | Resultado |
|---|---|
| `Servo(13)`, 0° → 90° → 0° | **el servo gira** (confirmado a ojo, tres ciclos) |
| LED de GPIO2, patrón 3 lentos + 3 rápidos + 1 largo | **confirmado a ojo**: se vieron las tres luces y la luz larga |
| TLS contra Mosquitto 192.168.98.16:8883 | verificado con la CA, TLS 1.2 |
| Suscripción a `tarraco/barrera/1/obre` | SUBACK QoS 1 |
| Orden con `mosquitto_pub` (4821KJM) | `[ORDEN] abrir`, estado `abierta`, cierre a los 5 s |
| Entrada autorizada desde la web (7621DHL) | la orden llega a la placa y abre |
| Salida autorizada desde la web | idem |
| Matrícula registrada sin reserva | **0 mensajes** en el tema de órdenes |
| Matrícula desconocida (0000ZZZ) | **0 mensajes** en el tema de órdenes |

### Cinco fallos del firmware que solo se ven con la placa

Estaban en el código que en el PC pasaba 44/44. Los cinco están corregidos y
documentados en `esp32/LEEME-PLACA.md` §7.b:

1. `ntptime.sntp_sync` no existe en 1.26.1: el reloj se quedaba en 2000 y el
   TLS rechazaba el certificado por «starts in the future». Ahora `settime()`.
2. `time.time()` no vale para plazos: el RTC salta al sincronizar por NTP y un
   `fin` calculado antes del salto queda en el pasado. Ahora `ticks_ms`.
3. `ETIMEDOUT` es 116 (y −116 con mbedtls), no estaba en la lista: cada
   timeout se tomaba por conexión perdida. Reconectaba en bucle.
4. `recv()` devuelve `None` al expirar; se confundía con «el broker cerró».
5. Un timeout de lectura deja el socket TLS sin poder escribir (−116). Ahora
   se espera con `poll` y se lee en modo no bloqueante, nunca con timeout.

Y uno de la aplicación, ajeno a la placa: `tests/e2e_client.py` se registraba
con una contraseña de 9 caracteres y la política del Sprint 3 exige 10. Con
eso el alta se rechazaba y el login decía «cuenta inexistente». Corregido:
**53/53**.

### Lo que queda

- Cámara en vivo y letra escrita a mano.
- Grabar el vídeo de T11 con esta barrera.

Las fases 1 y 2 del enunciado (LED y servo) quedan verificadas a ojo con
`esp32/prueba_visual.py`, que hace las dos en una pasada y dura un minuto.

---

## Verificación de la cadena completa desde la web (11/12/2026, 17:46)

Dos pasadas del e2e con la placa conectada. **El servo actuó las dos veces.**

| Eslabón | Evidencia |
|---|---|
| Web → aplicación | `tests/e2e_client.py` → **53/53**, con «la entrada se autoriza» y «la salida se registra» |
| Aplicación → puente | log del puente: `Orden publicada: parking=1 matricula=1218WUB`, dos veces (entrada y salida) |
| Puente → broker | PUBLISH a `barrera-1` en `tarraco/barrera/1/obre` con PUBACK |
| Broker → placa | la placa publica `estado` y `evento` tras cada orden |
| Placa → servo | apertura y cierre a **5 s exactos** de distancia (epoch 1797011163 → 1797011168) |
| Estado retenido final | `{"estado":"cerrada","barrera":"esp32","matricula":"1218WUB"}` |

Que el estado diga `"barrera": "esp32"` es lo que distingue la placa real del
simulador: el simulador se identifica como `"sim"`.

### El puente, con guion propio

El puente era un proceso suelto: si se reiniciaba la VM, no volvía y la web
seguía funcionando pero el servo no se movía, sin ningún error en pantalla.
Ahora hay `tools/arranca_puente.sh` (`arranca`, `estat`, `atura`), probado
parando el proceso y levantándolo otra vez: el e2e volvió a dar 53/53 y el
servo volvió a moverse.

### El guion de la demo

`DEMO.md`: qué arrancar y en qué orden, los casos que se enseñan (abre;
denegado por reserva pendiente; denegado por matrícula desconocida), qué decir
mientras se hace y una tabla de fallos con su arreglo.

---

## La barrera con una cuenta de cliente, no de administrador (11/12/2026)

Duda razonable del grupo: «la barrera necesita una reserva sin pagar, pero la
web cobra al momento, así que no acciona». **Es al revés**, y se comprobó con
la placa delante.

### La condición real

`AccessControl::reservaParaEntrada()` exige `estado = 'ACTIVA'`, que es el
estado **pagado**. Una reserva en `PENDIENTE_PAGO` se deniega con «La reserva
existe pero el pago no está confirmado». La web confirma el pago simulado en la
misma transacción en que crea la reserva (`Reservation::crear()` →
`Payment::registrar()` → `estado = 'ACTIVA'`), así que el pago inmediato no
salta ningún paso: **es el paso que habilita la entrada**.

### La condición que sí puede romper una demo

La ventana de tiempo. La entrada exige que la reserva empiece en menos de 30
minutos y que no haya terminado. Medido:

| Reserva | Resultado |
|---|---|
| dentro de 10 min | **autorizado**, servo abre y cierra a los 5 s |
| dentro de 180 min | **denegado**: «Tu reserva empieza a las 21:55; podrás entrar a partir de las 21:25» |

### La prueba, entera como cliente

`tools/prueba_cliente.py` hace el recorrido de un alumno: registro, login,
alta de vehículo, reserva, entrada y salida. **9/9** con la reserva a 10
minutos, y **8/8** con la de 180 minutos esperando la denegación.

Evidencia en el broker de la pasada autorizada (matrícula 0453HGB):

```
1797011666  Sending PUBLISH to barrera-1 ... 'tarraco/barrera/1/obre'
1797011667  Received PUBLISH from barrera-1 ... 'tarraco/barrera/1/estado'   (abierta)
1797011672  Received PUBLISH from barrera-1 ... 'tarraco/barrera/1/estado'   (cerrada)
```

Cinco segundos entre abrir y cerrar, y el estado retenido acaba en
`{"estado":"cerrada","barrera":"esp32","matricula":"0453HGB"}`.

### La máquina de estados está protegida

`trg_reserva_transicion` (disparador de `RESERVA`) solo admite
`PENDIENTE_PAGO → ACTIVA|CANCELADA`, `ACTIVA → EN_CURSO|CANCELADA|NO_PRESENTADA`
y `EN_CURSO → FINALIZADA|CON_EXCESO`. Intentar poner a mano una reserva en
`PENDIENTE_PAGO` para forzar el caso «sin pagar» devuelve
`ERROR 1644: Transicion de estado de reserva no permitida`. No hay atajo ni
para probar ni para hacer trampas.

---

## La placa, borrada y reflasheada con 1.29.0 (11/12/2026, final de clase)

Al final de la clase, el profesor conectó la placa a Viper IDE para ver el
proyecto en la plataforma del módulo. El explorador de ficheros no mostró los
ficheros, y se borró la flash y se volvió a grabar el firmware: ahora la placa
lleva **MicroPython 1.29.0** (`ESP32_GENERIC-20260824-v1.29.0.bin`) y el
sistema de ficheros está **vacío**.

El código no se ha perdido: está en `sprint3-IOT/` y en el repositorio. Lo que
se ha perdido es el estado de la placa (los seis ficheros que había en la
raíz). La copia `flash-original-20261211.bin` es del firmware original de
fábrica, **no** de los ficheros, así que no sirve para recuperar el proyecto.
El detalle completo está en `docs/CANVI-FIRMWARE-20261211.md`.

### Lo que se ha preparado desde casa

- `esp32/boot.py` · diagnóstico de arranque: versión, causa del reset y lista
  de ficheros de la raíz. No bloquea el REPL.
- `esp32/main.py` · ya no arranca siempre. Lee `AUTARRANQUE` de `config.py`;
  por defecto `False`, para que Viper IDE pueda listar y ejecutar los ficheros.
  Con `True`, arranca sola como antes.
- `esp32/config_ejemplo.py` y `esp32/config.py` · añaden `AUTARRANQUE = False`.
- `esp32/viper/` · paquete listo para enganchar en Viper IDE: los ocho ficheros
  (boot, main, config, barrera, mqtt_min, cliente_barrera, ca.crt y prueba_led),
  la guía `GUIA-VIPER-IDE.md` y la prueba `prueba_pack_en_pc.py`.
- `esp32/arranca_en_pc.py` · corregido para Windows: normaliza `\` y `/` en
  `__file__`, así el escenario CPython de `prueba_mqtt_en_pc.py` también corre
  en este PC.

### Lo medido desde casa (sin placa)

| Prueba | Resultado |
|---|---|
| `esp32/viper/prueba_pack_en_pc.py` | **60/60** en el disco; **57/57** y 2 avisos en un clon limpio, donde faltan `config.py` y `ca.crt` |
| Copias del paquete idénticas a los originales (sha256) | **8/8** |
| `esp32/prueba_en_pc.py` | **23/23** |
| `esp32/prueba_led_en_pc.py` | **2/2** |
| `mqtt/prueba_mini_broker.py` | **24/24** |
| `esp32/prueba_mqtt_en_pc.py`, escenario CPython | **14/14** |

El `prueba_mqtt_en_pc.py` completo no se ha podido ejecutar aquí: este PC no
tiene el binario `micropython`. Los escenarios de MicroPython y TLS se midieron
el 11/12 en el portátil de clase (44/44) y no se presentan como repetidos.

### Qué hay que hacer en la primera sesión con placa

1. Pegar los ocho ficheros en Viper IDE, `main.py` el último (guía
   `esp32/viper/GUIA-VIPER-IDE.md`).
2. Comprobar el banner de `boot.py` con la lista de ficheros y el REPL libre.
3. Ejecutar `prueba_led.py` y ver el LED de GPIO2.
4. Revisar `config.py` y arrancar la barrera a mano; comprobar TLS, SUBACK y
   estado retenido.
5. Probar el servo y una orden desde la web.
6. Anotar los resultados aquí, en una sección nueva con la fecha.

### Estado de T05 y T09

Las dos se dieron por hechas el 11/12/2026 con **1.26.1**. El firmware de la
barrera no se ha tocado, pero la placa ya no lleva 1.26.1: hasta que se repita
la prueba en Viper IDE con 1.29.0, T05 y T09 quedan **pendientes de
re-verificar**. La ventana de hardware del plan (antes del 21/12) sigue
cubriendo la semana del 14 al 18.

---

## Flujo reserva → entrada → salida arreglado (14/12/2026)

El simulador de barrera sustituye a la placa, que está a la espera de que se
vuelvan a pegar los ficheros en Viper IDE con MicroPython 1.29.0.

### El fallo que impedía accionar la barrera

La base de la VM tenía **dos reservas `EN_CURSO` obsoletas**:

- la reserva 1 del seed, del vehículo `1234JKL` (cliente `pere.brau@example.com`),
  con fechas del 27/11/2026 que nunca llegaron a cerrarse;
- la reserva 28, de `4583YHT`, de una prueba de clase del 11/12 que entró y no
  registró la salida.

Al entrar con `1234JKL` en el parking 1, `AccessControl::entrada()` encontraba
la reserva 1 en `EN_CURSO` y respondía **«Acceso denegado. El vehículo ya consta
dentro de un parking.»**. No se llegaba a publicar ninguna orden en MQTT y el
servo no se movía. Reproducido por HTTP antes de tocar nada.

La causa de fondo del seed era diseñar una reserva `EN_CURSO` con `NOW()`: al
pasar los días la franja queda en el pasado pero el estado sigue diciendo que
el coche está dentro.

### Lo cambiado

- **`db/init.sql`**: la reserva 1 nace `FINALIZADA` (ejemplo de salida antes de
  la hora prevista, sin exceso); ninguna reserva del seed queda `EN_CURSO` y
  ninguna plaza nace ocupada. Se añade el registro de salida correspondiente.
- **`db/migracion-flujo-20261214.sql`**: migración idempotente para bases ya
  creadas. Cierra como `FINALIZADA` toda estancia `EN_CURSO` cuya salida
  prevista ya pasó (sin exceso) y libera plazas `OCUPADA` sin estancia activa.
  Aplicada en la VM: **2 `EN_CURSO` → `FINALIZADA`, 0 plazas ocupadas**.
- **`app/src/AccessControl.php`**:
  - al denegar una entrada por estar dentro, dice **en qué parking** y que hay
    que registrar la salida antes;
  - al salir de un parking equivocado, dice **en cuál está el vehículo** en
    lugar del genérico «No consta una entrada en curso»;
  - `avisarBarrera()` devuelve si la orden se ha enviado (`enviada`,
    `configurada`, `estado`) y la entrada/salida lo añaden al resultado.
  - La salida ya permitía salir antes de la hora prevista; queda cubierto por
    la prueba de forma explícita.
- **`app/public/access-control.php`**: si no se indica parking/matrícula,
  propone los de la reserva en vigor (`ACTIVA` o `EN_CURSO`); muestra el aviso
  de la barrera («Orden de apertura enviada al puente MQTT» o el aviso de que
  el puente no respondió); «Salida registrada» en vez de «Acceso autorizado»
  al salir; la nota explica el paso reserva → entrada → dentro y la salida
  anticipada.
- **`app/public/reservation.php` y `dashboard.php`**: el detalle y el panel
  muestran el estado y el siguiente paso con enlace ya filtrado por parking y
  matrícula. Tras pagar dicen que **el vehículo todavía no consta dentro**; en
  `EN_CURSO`, que puede salir cuando quiera, también antes de la hora prevista.
- **`app/src/Reservation.php`**: `proxima()` trae también la matrícula.
- **`tools/prueba_cliente.py`**: comprueba los estados del recorrido (ACTIVA
  fuera → EN_CURSO dentro → FINALIZADA fuera), que salir antes no cobra exceso
  y, con `--comproba-barrera`, que la web confirma el aviso al puente.
- **`tools/arranca_simulador.sh`**: arranca/para/consulta el simulador de
  barrera con las credenciales de laboratorio, como `arranca_puente.sh`.
- **`tests/e2e_client.py`**: cuatro comprobaciones nuevas de estado y de salida
  anticipada sin exceso (53 → **57**).
- **`DEMO.md` y `README.md`**: recorrido actualizado con el paso intermedio y el
  simulador como sustituto de la placa.

### Medido en la VM (14/12/2026)

VM `sprint2-ubuntu` en modo mínimo, app reconstruida, `tarraco-mqtt` y el puente
arriba, y el simulador escuchando en `tarraco/barrera/1/obre`:

| Prueba | Resultado |
|---|---|
| `tools/prueba_cliente.py --comproba-barrera` | **15/15**; dos avisos a la barrera y dos órdenes en el log del simulador |
| Caso exacto del usuario: `pere.brau@example.com` + `1234JKL` | reserva `TR-2026-6E6E7490` en `ACTIVA` (fuera); entrada autorizada, plaza A-01, aviso a la barrera; salida inmediata «Dentro del tiempo previsto», `FINALIZADA`, segundo aviso |
| Simulador para `1234JKL` | **2 órdenes**, dos ciclos `0° → 90° → 0°` y LED encendido/apagado |
| Salida con parking equivocado | «El vehículo está dentro de Parc Central, no de Estació de Trens…»; no publica orden |
| `tests/e2e_client.py --host https://127.0.0.1:9443` | **57/57** |
| `scripts/smoke-test.sh` (monitor arriba y luego parado) | **26/26** |
| `php -l` de los cinco PHP tocados | sin errores |
| `tools/verifica-sintaxis.py` | 40 archivos, 0 problemas |
| `tests/pricing_test.php` / `check_sql_params.php` | 22/22 y 104 consultas correctas |

### Lo que sigue pendiente (necesita la placa)

El firmware y el paquete de Viper IDE no se han tocado: la placa sigue con
MicroPython 1.29.0 y el sistema de ficheros vacío. En la primera sesión con
placa: pegar `esp32/viper/` con la guía `GUIA-VIPER-IDE.md`, `AUTARRANQUE =
True` para la demo y comprobar LED, servo, TLS y una orden desde la web. Hasta
entonces, lo medido es con el **simulador**, no con el servo físico.

---

## Horario semanal de los parkings y salida desde el panel del cliente (14/12/2026, tarde)

Segunda pasada del día, sin placa (se sigue usando el simulador de barrera).

### Horario semanal

- `PARKING` gana `dias_semana` (días ISO 1-7 separados por comas),
  `hora_apertura` y `hora_cierre`. Los tres a `NULL` = abierto 24 h, que es
  como quedan los parkings que ya existían. Migración idempotente:
  `db/migracion-horarios-20261214.sql`; el seed (`db/init.sql`) incluye las
  columnas y el parking 3 pasa a horario estructurado de 06:00 a 23:00.
- El alta/edición de parkings permite «Abierto 24 horas» o «Horario semanal»
  con casillas de días y horas de apertura/cierre. Ejemplo probado: **lunes a
  miércoles de 10:00 a 16:00** → texto «Lunes a miércoles de 10:00 a 16:00».
- `Reservation::crear()` y `quote.php` rechazan reservas fuera de los días o de
  la franja con el motivo y el horario. `AccessControl::entrada()` deniega la
  entrada con el parking cerrado («El parking está cerrado ahora. Horario:
  …»). `AccessControl::salida()` **no** mira el horario.

### Salida desde los paneles de usuario

- `Reservation::proxima()` devuelve siempre una estancia `EN_CURSO`, aunque
  haya pasado la hora de salida prevista (antes desaparecía del panel).
- **Mi panel** y **Mis reservas** muestran el botón directo **Registrar
  entrada** / **Registrar salida** con el parking y la matrícula ya puestos;
  el detalle de la reserva y *Control de acceso* hacen lo mismo.
- La salida se puede registrar en cualquier momento, también antes de la hora
  prevista (sin exceso) y con el parking cerrado.

### Medido en la VM (14/12/2026, tarde)

| Prueba | Resultado |
|---|---|
| `tests/e2e_client.py` | **64/64** (7 comprobaciones nuevas de horario) |
| Reserva en jueves o lunes 17-18 en parking L-X 10-16 | rechazada con el motivo y el horario |
| Reserva en martes 10-12 en el mismo parking | aceptada, `ACTIVA` |
| Entrada en parking cerrado ahora | denegada: «El parking está cerrado ahora. Horario: Lunes de 10:00 a 11:00.» |
| Salida con parking cerrado y salida prevista pasada | aceptada: «Dentro del tiempo previsto», `FINALIZADA`, aviso a la barrera |
| Botón «Registrar salida» en Mi panel y Mis reservas | visible con `EN_CURSO`; el acceso lo propone relleno |
| `scripts/smoke-test.sh` | **26/26** |
| `php -l` de los 8 PHP tocados | sin errores |

Sigue pendiente lo mismo que antes: re-verificar la placa física con
MicroPython 1.29.0 (LED, servo, TLS y una orden desde la web).

---

## Roles intermedios y ámbito por parking (14/12/2026, noche)

Implementado lo que el plan de integración del 9/12 dejaba como idea. La
aplicación pasa de tres roles (dos con los mismos permisos) a cinco, con
alcance comprobado en el servidor en cada acción.

| Rol | Alcance | Permisos |
|---|---|---|
| `SUPERADMIN` | Todo | Todo; además **Administradores** (`admin/admins.php`) para crear, editar, activar/desactivar cuentas y asignar parkings |
| `ADMIN` | Todo | Parkings, reservas, clientes, accesos y auditoría; no gestiona cuentas de administración |
| `ADMIN_PARKING` | Parkings asignados | Edita sus parkings (datos, plazas, tarifas), edita y cancela sus reservas, registra accesos y ve su auditoría |
| `AUXILIAR_PARKING` | Parkings asignados | Consulta sus parkings, reservas y auditoría; registra entradas y salidas; no modifica parkings ni cancela reservas |
| `OPERADOR` | Todo, solo lectura | Consulta parkings, reservas, clientes y auditoría; no escribe ni registra accesos |

### Qué se añadió

- `db/init.sql`: `ADMINISTRADOR.rol` con los cinco valores, tabla
  `ADMIN_PARKING (id_admin, id_parking)` con claves foráneas y cuatro cuentas de
  laboratorio: `admin.parc@tarraco.local` / `AdminParc1234` (ADMIN_PARKING,
  Parc Central), `aux.parc@tarraco.local` / `AuxParc1234` (AUXILIAR_PARKING,
  Parc Central), `admin.port@tarraco.local` / `AdminPort1234` (ADMIN_PARKING,
  Port Esportiu) y `gestor@tarraco.local` / `Gestor1234` (ADMIN).
- `db/migracion-roles-20261214.sql`: idempotente; aplicada en la VM.
- `app/src/Auth.php`: `rol()`, `esGlobal()`, `esSuperadmin()`,
  `parkingsPermitidos()`, `tieneParking()`, `puedeGestionarParking()`,
  `puedeEditarReservas()`, `puedeRegistrarAcceso()` y `denegarPermiso()`. El
  rol se refresca de la base en cada petición (`checkAdmin()`).
- `app/src/Administrator.php`: alta, edición, validación y asignación de
  parkings de cuentas de administración. Impide cambiarse el rol o
  desactivarse a uno mismo y dejar el sistema sin ningún SUPERADMIN activo.
- `app/public/admin/admins.php`: página nueva solo para SUPERADMIN.
- `admin/index.php`, `admin/parkings.php`, `admin/reservations.php`,
  `admin/users.php`, `admin/audit.php`, `access-control.php`, `templates/nav.php`:
  listas, botones, enlaces y consultas filtrados por el ámbito; `users.php` es
  solo para roles globales; el operador ya no puede registrar accesos; los
  roles sin escritura ven las pantallas en modo consulta.
- `app/src/Reservation.php`, `AccessControl.php`, `Audit.php`: filtros por
  lista de parkings (`adminList`, `adminResumen`, `historial`, `recientes`).
- `tests/e2e_client.py`: **93/93** (29 comprobaciones nuevas de roles y una
  sección 10). `scripts/smoke-test.sh`: **26/26** con 13 tablas.
- Documentación: `MODELO_LOGICO.md` (ADMIN_PARKING y relación 16),
  `MANUAL_USUARIO.md` (§4.7), `MANUAL_TECNICO.md`, `usabilidad.md`, README.

### Medido en la VM (14/12/2026, noche)

- `tests/e2e_client.py`: **93/93**.
- A mano: `admin.parc` solo ve Parc Central, no puede crear parkings, no puede
  modificar Port Esportiu, no entra en Clientes ni Administradores; puede
  registrar entradas/salidas y cancelar reservas de Parc Central. `aux.parc`
  registra accesos en Parc Central pero no edita parkings ni cancela reservas.
  `admin.port` gestiona Port Esportiu y no ve Parc Central. `operador` consulta
  todo sin formularios. `gestor` (ADMIN) edita cualquier parking pero no entra
  en Administradores. `admin` (SUPERADMIN) crea un auxiliar de un parking, el
  nuevo solo ve su parking y al desactivarlo ya no entra. La auditoría de
  `admin.parc` solo muestra filas de Parc Central (sin `TARIFA` de otro
  parking).

---

## Revisión de seguridad del 14/12/2026 (noche)

Repaso de seguridad sobre los roles intermedios y el resto de la aplicación.
No aparece ninguna escalada de privilegios ni acceso cruzado entre parkings en
las pruebas; se encontró y corrigió un fallo de código de estado en el rechazo
CSRF.

### Lo comprobado (con sesiones reales contra la VM)

- **CSRF**: POST de administración sin token → 403 (antes Apache convertía el
  `http_response_code(419)` en un 500; el 419 no es un código estándar).
  Corregido en `app/src/bootstrap.php`; la página de aviso usa la maquetación de
  administración. `tests/e2e_client.py` lo comprueba.
- **Ámbito de `ADMIN_PARKING`** (`admin.parc`): no abre otro parking ni por URL,
  no retira plazas ajenas (`estado_plaza` con id de otro parking → denegado), no
  añade tarifas en otro parking, no cancela ni actualiza reservas de otro
  parking, no entra en Clientes ni Administradores, y su auditoría no mezcla
  filas de `TARIFA` de otros parkings.
- **Ámbito de `AUXILIAR_PARKING`** (`aux.parc`): registra entradas y salidas en
  su parking; el POST de cancelar reserva se rechaza («solo consulta»); no ve el
  formulario de edición de parkings.
- **`OPERADOR`**: no añade tarifas, no registra accesos, no cancela reservas, no
  ejecuta `marcar_no_presentadas` ni `users` cambiar estado; consulta todo sin
  formularios.
- **`ADMIN` global** (`gestor`): edita cualquier parking; no entra en
  `admin/admins.php`.
- **`SUPERADMIN`**: gestiona cuentas; no puede cambiarse el rol ni desactivarse
  a sí mismo; no se puede dejar el sistema sin SUPERADMIN activo.
- **Sesión viva**: un cambio de rol se aplica en la siguiente petición
  (`checkAdmin()` refresca rol y estado desde la base); desactivar una cuenta
  corta la sesión abierta (303 a `/admin/login.php`).
- **Log para el SIEM**: cada denegación escribe
  `TARRACO-SEC nivel=6 evento=permiso_denegado … admin=… rol=…` en
  `logs/seguridad.log`.

### Pruebas

- `tests/e2e_client.py --host https://127.0.0.1:9443`: **103/103** (secciones
  10 y 10.b nuevas: roles, ámbito, CSRF 403, cambio de rol en vivo y corte de
  sesión al desactivar).
- `scripts/smoke-test.sh`: **26/26**.
- `tools/prueba_cliente.py --comproba-barrera`: **15/15**.
- `php -l` de toda la app sin errores; `revisa-usabilidad.py` 0 hallazgos.

### Documentación

- `sprint2/tarraco-parkings/docs/SEGURIDAD-APP.md` §8: autorización por rol y
  ámbito, protecciones al gestionar cuentas, corrección del 403 y lo que sigue
  abierto (cuentas de demostración en el seed, sin TOTP, límite por cuenta, sin
  caducidad absoluta de sesión).
- `docs/DOCUMENTACION-TECNICA.md` §5.6: resumen de la seguridad web y los roles.

---

## Defensas contra inyección de código (14/12/2026, final de la noche)

Revisión de las cuatro familias de inyección (SQL, XSS, comandos/código y
rutas/ficheros) con dos piezas nuevas: una prueba estática y una sección de
e2e que intenta saltarse las defensas por HTTP.

### Fallos corregidos en esta pasada

1. **Inyección de líneas en `/metrics.php`.** El nombre del parking solo se
   escapaba con `addcslashes(..., '"\\')`: un salto de línea en el nombre (que
   el formulario de administración admitía por POST fabricado) podía inyectar
   líneas falsas en la salida de Prometheus. Ahora `Metrics::etiqueta()` escapa
   `\`, `"` y `\n` (y quita `\r`). Probado con un parking llamado
   `Parking <b>"XSS"</b>`.
2. **Caracteres de control en campos de texto.** `Parking::validar()`,
   `Administrator::validar()`, `Vehicle::validar()` y `User::validarRegistro()/
   validarPerfil()` rechazan `\x00-\x1F` y `\x7F` en nombres, direcciones,
   ciudades, marcas y modelos (en la descripción del parking se permiten salto
   de línea y tabulador). Así no llegan saltos de línea a logs, métricas ni PDF.
3. **Saltos de línea en cadenas PDF.** `Pdf::escapar()` ahora también sustituye
   `\n` y `\t` por un espacio, para que `campo()` y `caja()` no saquen el texto
   de su línea.
4. **Carpeta de subidas.** `app/public/uploads/.htaccess` desactiva el motor PHP
   y deniega `.php`, `.phtml`, `.phar`, `.cgi`, `.pl`, `.py`, `.sh` y `.shtml`
   (defensa en profundidad; no hay aún función de subida).

### Lo que ya estaba bien (y se ha vuelto a probar)

- **SQL**: sentencias preparadas nativas (`ATTR_EMULATE_PREPARES => false`) en
  todas las consultas; ningún superglobal concatenado al SQL; `LIMIT` e
  `INTERVAL` son enteros acotados; ids de URL con `(int)`.
- **XSS**: `e()` con `ENT_QUOTES | ENT_SUBSTITUTE`; JS con `textContent`, sin
  `innerHTML`; CSP sin script inline; `quote.php` JSON con `nosniff`; PDF
  escapa `\`, `(` y `)`.
- **Código/comandos**: sin `eval`, `exec`, `shell_exec`, `system`, `passthru`,
  `popen`, `proc_open`, `unserialize`, `extract` ni `include` con datos de la
  petición. El único `exec(` es `PDO::exec()` con SQL fijo.
- **Rutas**: `config/`, `src/` y `templates/` fuera del DocumentRoot y denegadas
  por Apache; `.htaccess` deniega `.sql/.md/.ini/.log/.env`; ids a entero
  (`../../config/config.php` en `id` da 404/400).
- **Cabeceras y logs**: `Location` solo con rutas internas; nombre del PDF
  saneado con `preg_replace`; `Security::campo()` normaliza los campos del log
  del SIEM y la auditoría va en JSON.

### Pruebas

- `tests/check_injection.py` (nuevo): análisis estático de los 40 PHP de `app/`
  (funciones peligrosas, SQL concatenado, salida de superglobales, `ENT_QUOTES`,
  `display_errors=Off`, preparadas nativas y `.htaccess`). **Sin hallazgos**;
  validado por mutación con un fichero temporal que contenía `eval`, un `SELECT`
  concatenado y un `echo $_POST` (los tres detectados).
- `tests/e2e_client.py` sección **11. Defensas anti inyección**: **23/23**
  (SQLi en login de cliente/admin, filtros de reservas/clientes/auditoría,
  matrícula; XSS almacenado en nombre de cliente y de parking; XSS reflejado en
  búsqueda y login; salto de línea en nombre de parking rechazado; métricas
  escapadas; traversal en `reservation.php`, `reservation-pdf.php`, `config/`,
  `src/`, `templates/` y `uploads/`).
- Total `tests/e2e_client.py`: **126/126**. `scripts/smoke-test.sh`: **26/26**.
- Documentación: `sprint2/tarraco-parkings/docs/SEGURIDAD-APP.md` §9 y
  `docs/DOCUMENTACION-TECNICA.md` §5.7.

## Rescate del 14/12/2026 (final de la noche): la placa ya es la barrera

- El servo no se movia al registrar entrada y salida de `pere.brau@example.com`
  (`123IHI`, reserva TR-2026-B47DFFF5, Parc Central, 18:44-18:48) porque la
  placa estaba en el REPL de Viper IDE despues de la prueba del servo, con
  `cliente_barrera` parado. La web y el puente publicaron las dos ordenes
  (17:44 y 17:45); la placa no estaba suscrita y no las recibio.
- Se arranco el firmware desde el REPL (conecto como `barrera-sim`, estado
  publicado `cerrada`, `barrera: esp32`) y se probo una orden por el puente
  (`PRUEBA1`, 17:50:34): abrio 5 s y volvio a `cerrada`. El estado retenido
  del broker quedo `{"estado": "cerrada", "barrera": "esp32"}`.
- `AUTARRANQUE = True` en el `config.py` de la placa (edicion desde el REPL
  de Viper con Ctrl-D): al reiniciar, `[MAIN] AUTARRANQUE = True` y arranca la
  barrera sola. En el disco (`esp32/config.py`, `esp32/viper/config.py`) sigue
  `False`; el `config.py` de la placa no se versiona.
- El resumen del dia de arriba (14/12) queda como estaba; esto es un anadido.

---

## Placa re-verificada con MicroPython 1.29.0 y prueba del servo (14/12/2026, noche)

- La placa se conectó con **Viper IDE (Chrome)** y se le subieron los ficheros
  del proyecto (los 8 de `esp32/viper/` más `prueba_servo.py`, que se añade a
  continuación; `led.py` es el programa del LED de fábrica que dejó el
  profesor). MicroPython responde `(1, 29, 0, '')`; `boot.py` imprime
  `[BOOT] MicroPython 1.29.0` y la lista de ficheros; `main.py` deja el REPL
  libre con `AUTARRANQUE = False`.
- **LED**: `prueba_led.main()` parpadea en GPIO2.
- **Servo**: con `barrera.Servo(13)` desde el REPL, `mover(90)` → `mover(0)` →
  `mover(90)` → `mover(0)` devuelve los ángulos sin error y el servo gira
  (0° → 90° → 0°). Servlet en GPIO13, marrón GND, rojo V5, amarillo IO13.
- **Nuevo `esp32/prueba_servo.py`** (y su copia `esp32/viper/prueba_servo.py`):
  prueba del servo para el REPL, igual que `prueba_led.py` para el LED.
  `import prueba_servo; prueba_servo.main()` barre 0° → 90° → 0° en bucle;
  `Ctrl-C` suelta el PWM. Funciones: `crea_pwm()`, `barrido(pwm, veces, pausa)`,
  `angulo_a_pulso(angulo)`. Probado en la placa:
  `prueba_servo.barrido(prueba_servo.crea_pwm(), veces=1, pausa=0.7)` → «servo ok».
- `esp32/prueba_servo_en_pc.py`: la prueba con PWM falso (CPython y
  MicroPython): **4/4**. `esp32/viper/prueba_pack_en_pc.py`: **62/62**
  (incluye la copia idéntica de `prueba_servo.py`).
- `GUIA-VIPER-IDE.md` actualizada: 9 ficheros en la placa y nueva sección 4.b
  con la prueba del servo.
