# Sprint 3 · IOT · Tarraco Parkings

**ASIX2 0379 · Grupo 6.** Material del Sprint 3 preparado el 09/12/2026: broker
MQTT con TLS, puente con la aplicación, simulador de barrera, documentación y
planificación. Los ficheros que están aquí se pueden usar hoy, sin maquinaria.

## Qué hay

| Carpeta | Qué contiene | Depende de hardware |
|---|---|---|
| `mqtt/` | Mosquitto 2 con TLS, usuario y ACL, y el guion que crea certificados y contraseñas | No |
| `pont/` | Puente HTTP a MQTT y simulador de barrera, en Python 3 | No |
| `docs/` | Documentación técnica del proyecto, en español, con los huecos marcados | No |
| `pla/` | Planificación del sprint (entrega 8/1/2027) y Gantt en CSV y PNG | No |
| `enunciat/` | El enunciado original del Sprint 3 | No |
| Hardware: ESP32, servo y cámara | Fase 1, 2 y la lectura de matrícula de la fase 3 | Sí |

## En qué orden se usa

1. **Leer** `ESTAT.md` (estado del sprint y plan ya decidido) y
   `pla/PLANIFICACION.md` (fases, horas y reparto).
2. **Levantar el broker**: `mqtt/crea-credencials.sh` y luego
   `docker compose -f mqtt/docker-compose.mqtt.yml up -d`. Todo en `mqtt/README.md`.
3. **Probar el simulador** con `pont/simulador_barrera.py`, que hace de ESP32.
4. **Probar el puente** con `pont/pont_barrera.py` y un `curl` al puerto 8099.
   El circuito completo está en `pont/README.md`.
5. **Escribir** los apartados pendientes de `docs/DOCUMENTACION-TECNICA.md` a
   medida que se hagan las pruebas.
6. **Solo entonces**, con el material en la mesa, el ESP32 y la cámara: fases 1,
   2 y la lectura de matrícula.

## Lo que ya funciona sin hardware

- El broker MQTT con TLS, tres usuarios y ACL por tema.
- La prueba de seguridad: sin credenciales falla, con credenciales malas falla,
  con el certificado correcto funciona.
- El puente HTTP que publica órdenes en `tarraco/barrera/<parking>/obre`.
- El simulador que responde a esas órdenes con secuencia de servo y LED.
- El circuito entero con `curl`, sin aplicación y sin ESP32.

## Lo que queda para cuando haya maquinaria

Flashear MicroPython en el ESP32, mover el servo de verdad, leer la matrícula
con la cámara y grabar el vídeo de la demo. Todo eso va **antes del 21/12**,
último día de clase antes de Navidad: ver los hitos de `pla/PLANIFICACION.md`.

## Aviso de formato

El módulo 0379 va en formato APA desde el 3/12/2026. Los documentos de `docs/`
son la fuente en Markdown: el PDF se genera con `Maquinas/_tools/entrega.py`
usando `entrega.apa(doc)` y se valida con `python3 Maquinas/_tools/valida_apa.py`.
Sin eso, el PDF no cumple (TRAMPA 66 de `AGENTS.md`).
