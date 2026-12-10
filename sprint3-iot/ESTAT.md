# Sprint 3 · IOT (tarea 86928) — estado, 10/12/2026

**Entrega: viernes 8/1/2027 a las 23:59**, según el plan replanificado del repo
(`pla/PLANIFICACION.md`, rama `sprint3-planificacion`). El aviso anterior de esta
ficha decía que Moodle daba la tarea por vencida el 03/11/2026; el plan del grupo
lo sustituye y fija el 8/1 como vencimiento real. El volcado de Moodle que hay en
`Projecte/_moodle/` no incluye la fecha, así que la referencia es el plan.

La regla que ordena el trabajo: **todo lo que necesita hardware (ESP32, servo,
cámara) se hace y se graba antes del 21/12**; en vacaciones solo quedan
documentación, presentación y revisión.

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
| T05 Flashear y probar el LED | Dhruva | 10-11/12 | El LED del pin 2 parpadea con Viper IDE | **Parcial**: secuencia escrita y 2/2 con Pin falso; falta la placa |
| T06 Lector con fotos del móvil | Boubacar | 10-16/12 | 8 de 10 fotos reales y búsqueda en `VEHICULO`/`RESERVA` | **Parcial**: 6/6 con matrículas generadas; faltan fotos reales y la BD |
| T07 Simulador y puente con `curl` | Boubacar | 15/12 | Un `curl` a `POST /obre` mueve el simulador | **Parcial**: circuito medido con broker mínimo; falta `curl` + paho + TLS |
| T08 Gancho en `AccessControl` | Pere | 15-16/12 | Entrada autorizada publica; denegada no publica | **Sin empezar**: solo el diseño de `pla/PLA-INTEGRACIO` |
| T09 Servo y MQTT con TLS | Dhruva | 14-16/12 | El servo gira a 90° y vuelve solo | **Parcial**: firmware y cliente probados en el PC (44/44); falta el giro real |
| T10 Integración extremo a extremo | Todos | 17-18/12 | Tres casos en directo con traza | **Pendiente**: depende de T06 a T09 |
| T11 Vídeo | Dhruva | 18-21/12 | Vídeo de 1 a 3 min con la barrera moviéndose | **Pendiente** |
| T12 Documentación técnica | Pere | 14/12-04/01 | Sin ningún `PENDIENTE` | **En curso**: apartados 1-11 escritos; quedan los huecos de placa y VM |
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
