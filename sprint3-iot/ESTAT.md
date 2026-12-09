# Sprint 3 · IOT (tasca 86928) — estat, 23/11/2026

**Vençut.** El Moodle el dona per vençut fa 20 dies (03/11/2026 a les 00:00) i no té
cap tramesa. Això vol dir que no compta per nota, però el Sprint 3 és el que
tanca el projecte: la barrera física amb ESP32 i el MQTT.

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
  un PWM falso: **21 comprobaciones en verde con CPython y con MicroPython**.
- `matriculas/lee_matricula.py` · Pillow + Tesseract, sin OpenCV. Prueba cuatro
  recortes y tres modos, y valida el formato español. **6 de 6** en
  `prueba_lee_matricula.py`, con rotación y desenfoque en la mitad de los casos.

Lo que no se puede aquí: ver girar el servo (falta placa), capturar de una webcam
(no hay), leer letra a mano de verdad (falta una foto) y arrancar el broker (sin
Docker ni red).
