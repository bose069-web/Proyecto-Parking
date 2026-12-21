# Sprint 3 · IOT · Tarraco Parkings

**ASIX2 0379 · Grupo 6.** Material del Sprint 3. Incluye lo que ya funciona sin
maquinaria —broker, cliente MQTT, firmware del servo con PWM falso, lector de
matrículas y circuito completo—, la cámara del navegador para leer la matrícula
desde la web y lo que sigue dependiendo de la placa o de la VM.

**Entrega: viernes 8/1/2027 a las 23:59**, según `pla/PLANIFICACION.md` (rama
`sprint3-planificacion` del repositorio del grupo). La regla del plan: todo lo
que necesita ESP32, servo o cámara se hace y se graba **antes del 21/12**; en
vacaciones solo quedan documentación, presentación y revisión.

## Qué hay

| Carpeta | Qué contiene | Depende de hardware |
|---|---|---|
| `mqtt/` | Mosquitto 2 con TLS, usuario y ACL; broker mínimo de laboratorio y cliente MQTT escrito a mano | No |
| `pont/` | Puente HTTP a MQTT, simulador de barrera y circuito completo con OCR | No |
| `esp32/` | Firmware del servo, cliente MQTT del ESP32, comprobación del LED, lanzador para el PC y paquete para Viper IDE en `esp32/viper/` | **Probado en placa el 11/12/2026 con 1.26.1**; la placa se reflasheó a 1.29.0 al final de la clase y hay que re-verificarla |
| `matriculas/` | Lector de matrículas con Pillow y Tesseract, sin OpenCV, y su prueba | No |
| `ocr/` | Servicio HTTP que lee las imágenes que le manda la aplicación (puerto 8098) y su prueba | No (necesita Tesseract y Pillow en la VM) |
| `docs/` | Documentación técnica, en español, con los huecos marcados | No |
| `pla/` | Planificación del sprint, Gantt en CSV y PNG, y el generador que los valida | No |
| `siem/` | Wazuh: decoders, reglas, despliegue y lo que se vigila | No |
| `tools/` | `recursos_sprint3.sh` (qué encender para no quedarse sin RAM), `arranca_puente.sh` (el puente HTTP→MQTT), `arranca_simulador.sh` (hace de ESP32 sin placa), `arranca_ocr.sh` (el servicio de lectura), `descubre_broker.py` (respondedor mDNS para `tarraco-mqtt.local`), `plug_and_play.sh` (deja los servicios, sube la placa y lanza la prueba) y las pruebas de cliente | No |
| `enunciat/` | El enunciado original del Sprint 3 | No |
| Placa ESP32 + servo SG90 | Fases 1 y 2 | **Hecho el 11/12/2026**: LED en GPIO2 y servo en GPIO13, los dos confirmados a ojo |
| Cámara | La captura de la fase 3: `camara.php` usa la webcam del dispositivo que abre la web (Chrome y Firefox, PC y móvil) | **Hecho el 15/12/2026** con cámara falsa en Chrome y Firefox; falta probarlo con una cámara física |

## Lo que se puede ejecutar hoy en este PC

Todo se lanza desde esta carpeta. No hace falta Docker, ni red, ni placas.

```bash
# 1. El broker mínimo y el cliente MQTT, por protocolo (24 comprobaciones)
python3 mqtt/prueba_mini_broker.py

# 2. El firmware del servo con PWM falso (23 comprobaciones)
python3 esp32/prueba_en_pc.py
micropython esp32/prueba_en_pc.py       # el mismo firmware, bajo MicroPython

# 3. La comprobación del LED con un Pin falso
python3 esp32/prueba_led_en_pc.py

# 4. El firmware real contra el broker: TCP, TLS y TLS rechazado (44 comprobaciones)
python3 esp32/prueba_mqtt_en_pc.py

# 5. El circuito entero: foto -> OCR -> pago -> orden -> barrera
python3 pont/circuito_local.py
python3 pont/circuito_local.py --matricula 0000ZZZ    # caso denegado

# 6. El lector de matrículas (6 de 6 con matrículas generadas)
python3 matriculas/prueba_lee_matricula.py

# 7. El servidor OCR por HTTP (6/6 sin token, 8/8 con token)
python3 ocr/prueba_servidor_ocr.py --token prueba

# 8. El mismo lector con las fotos reales del móvil (criterio de T06: 8 de 10)
python3 matriculas/prueba_lee_matricula.py --fotos /ruta/a/las/fotos

# 8.b WiFi con varias redes y broker por nombre (mDNS): 49 comprobaciones
python3 esp32/prueba_wifi_en_pc.py

# 8.c Reintentos: broker que arranca tarde y que se cae a mitad: 14 comprobaciones
python3 esp32/prueba_reconexion_en_pc.py
```

Con la VM encendida y el broker levantado, dos pruebas más:

```bash
# 9. La seguridad del broker de verdad (T04): 8 comprobaciones
cd mqtt && ./prueba_seguridad.sh

# 10. El cliente del ESP32 contra Mosquitto por TLS: 13 comprobaciones
MQTT_HOST=192.168.98.16 MQTT_CA=/ruta/a/ca.crt \
  MQTT_PASS_APP=... MQTT_PASS_BARRERA=... \
  python3 mqtt/prueba_broker_real.py
```

En el modo `--fotos`, el nombre de cada fichero es la matrícula que debería
leerse: `4821KJM.jpg`, `1234BBB.png`. Así el resultado es un número, no una
impresión.

Los resultados medidos el 10/12/2026 están en `ALCANCE-SOLO-PC.md` y en el
apartado 9 de `docs/DOCUMENTACION-TECNICA.md`.

## La demo, paso a paso

`DEMO.md` tiene el guion completo: qué arrancar en qué orden, los tres casos que
se enseñan (abre, denegado con reserva pendiente, denegado por desconocida) y
qué decir mientras se hace. Resumen:

```bash
bash Maquinas/_tools/recursos_sprint3.sh minim        # la VM
# dentro de la VM:
cd /opt/tarraco-parkings/sprint3-iot
bash tools/arranca_puente.sh arranca                  # el eslabón que más se olvida
bash tools/arranca_ocr.sh arranca                     # lectura de matrícula (cámara)
bash tools/arranca_simulador.sh arranca               # sin placa: hace de ESP32
```

La página de la cámara está en `https://<servidor>:9443/camara.php`, en el menú
*Cámara* de las cuentas de administración que pueden registrar accesos (los
clientes no la tienen: usan el formulario de *Control de acceso*). Cuando la
matrícula leída se autoriza, `AccessControl` avisa al puente y la orden llega
por MQTT al servo (placa o simulador). El lector corre en la VM con Tesseract y Pillow
(`sudo apt-get install -y tesseract-ocr python3-pil`) y se arranca con
`bash tools/arranca_ocr.sh arranca`; la aplicación lo llama por
`OCR_URL=http://host.docker.internal:8098/lee` con el token `OCR_TOKEN` que
también está en `mqtt/credencials-laboratori.txt`.

Sin placa, el flujo completo se prueba con el simulador: reserva pagada (coche
fuera) → *Registrar entrada* (pasa a EN_CURSO y envía la orden) → *Registrar
salida* (finaliza, también antes de la hora prevista, y envía la segunda orden).
El detalle está en `DEMO.md`; en una base ya creada antes del 14/12/2026 se
aplica una vez `db/migracion-flujo-20261214.sql` para cerrar las estancias
obsoletas que bloqueaban la entrada.

La placa arranca sola al darle corriente **solo si `AUTARRANQUE = True`** en
`config.py`. Por defecto viene en `False`, para que Viper IDE pueda listar los
ficheros; para la demo se pone `True`.

## En qué orden se usa con la VM y la placa

1. **Leer** `pla/PLANIFICACION.md` (el plan que manda, con las 15 tareas y sus
   criterios) y `ESTAT.md` (el estado tarea por tarea a día de hoy).
2. **Levantar el broker de verdad**: `mqtt/crea-credencials.sh` y luego
   `docker compose -f mqtt/docker-compose.mqtt.yml up -d`. Está en
   `mqtt/README.md`.
3. **Probar el simulador** con `pont/simulador_barrera.py`, que hace de ESP32.
4. **Probar el puente** con `pont/pont_barrera.py` y un `curl` al puerto 8099.
5. **Copiar a la placa** `barrera.py`, `mqtt_min.py`, `cliente_barrera.py`,
   `config.py` (a partir de `config_ejemplo.py`) y `ca.crt`. El orden y el
   cableado están en `esp32/LEEME-PLACA.md`.
6. **Abrir la placa en Viper IDE** (T05) y comprobar el LED con
   `esp32/prueba_led.py`. El paquete y la guía están en `esp32/viper/`; la
   placa lleva MicroPython 1.29.0 desde el 11/12/2026.
7. **Con cámara**: con una cuenta de administración que pueda registrar
   accesos, entrar en `https://<servidor>:9443/camara.php` desde Chrome o
   Firefox (PC o móvil), aceptar el permiso de la cámara y poner la matrícula
   dentro del recuadro. La página lee la matrícula, la comprueba, registra la
   entrada o la salida igual que el formulario y envía la orden al servo.
   Detalle en `DEMO.md`.

## El SIEM y la memoria

```bash
# Wazuh: decoders y reglas al gestor, y comprobación de que decodifica
bash siem/despliega_siem.sh

# Qué hay encendido y cuánta RAM queda; y cómo bajarlo
bash tools/recursos_sprint3.sh estat
bash tools/recursos_sprint3.sh minim     # solo la app: 9,1 GB libres
bash tools/recursos_sprint3.sh siem      # app + Wazuh: 4,8 GB libres
```

Detalle en `siem/README.md`: qué se vigila, las once reglas, las dos trampas de
Wazuh que costaron encontrarlas, y por qué no se usa Snort aquí.

## Lo que ya funciona sin hardware

- El contrato MQTT: autenticación, QoS 1, comodines, retenidos y PING.
- El cliente MQTT del ESP32, el mismo fichero en CPython y en MicroPython, con
  TLS y verificación del certificado.
- El firmware que obedece órdenes y mueve el servo (pulsos calculados).
- El lector de matrículas sobre imagen fija, con rotación y desenfoque.
- El circuito completo, incluido el caso de una matrícula que no ha pagado.

## Lo que queda

- **Repetir la pasada con la placa** tras los arreglos de reintentos del
  21/12/2026: `bash tools/plug_and_play.sh` (sube el paquete, reinicia, lee la
  consola y lanza `tools/prueba_cliente.py`). El LED y el servo ya se vieron con
  1.29.0 el 14/12; falta la orden desde la web con este firmware.
- **Cámara**: capturar en vivo y leer letra escrita a mano.
- **Vídeo** de la barrera moviéndose (T11).

La placa arranca sola **con `AUTARRANQUE = True`**: `main.py` está copiado y,
al dar corriente, parpadea el LED, conecta por TLS y queda escuchando órdenes.
Con `False` (el valor por defecto desde el 11/12/2026) se queda en el REPL y
la barrera se arranca a mano desde Viper IDE. Para la prueba de las fases 1 y 2
sin broker, `esp32/prueba_visual.py` hace LED y servo en un minuto.

**Medido con 1.29.0:** LED y servo el 14/12/2026; TLS y resolución mDNS el
18/12/2026. Lo medido con 1.26.1 está en `ESTAT.md`; el cambio de firmware y
el nuevo despliegue, en `docs/CANVI-FIRMWARE-20261211.md`.

El estado completo, con lo medido el 11/12/2026 en la placa, está en `ESTAT.md`.
La guía de la placa, con el cableado y las cinco trampas que salieron al
conectarla, en `esp32/LEEME-PLACA.md`.

## Aviso de formato

El módulo 0379 va en formato APA desde el 3/12/2026. Los documentos de `docs/`
son la fuente en Markdown: el PDF se genera con `Maquinas/_tools/entrega.py`
usando `entrega.apa(doc)` y se valida con `python3 Maquinas/_tools/valida_apa.py`.
Sin eso, el PDF no cumple (TRAMPA 66 de `AGENTS.md`).
