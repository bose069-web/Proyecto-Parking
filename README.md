# Proyecto 1 · Tarraco Parkings · ASIX2 0379 · Grupo 6

Repositorio del proyecto de administración de sistemas informáticos en red.
Cada sprint tiene su carpeta y su documentación. Todo lo que hay aquí se ha
entregado o se está trabajando; lo que falta está dicho en el apartado
«Qué no hay» del final.

## Estructura

| Carpeta | Qué es | Estado |
|---|---|---|
| `sprint1/` | Análisis: esquema funcional, modelo ER, planificación y documento de presentación, con los generadores HTML | entregado, 78,0 |
| `tarraco-parkings/` | **El código del Sprint 2**: aplicación PHP, base de datos, Docker, monitorización, manuales y documentos | entregado, 7,9 |
| `sprint2/` | Los papeles del Sprint 2: enunciado, instrucciones del profesor y notas de la entrega | entregado |
| `sprint3-iot/` | **Sprint 3 (IOT)**: broker MQTT, puente, firmware del servo, lector de matrículas, documentación y planificación | en curso |
| `enunciats-moodle/` | Los enunciados del campus, tal como los publicó el profesor | referencia |

### Por qué el código del Sprint 2 está en la raíz

`tarraco-parkings/` ya existía en la raíz cuando se creó este repositorio y es la
ruta que usa el profesor para corregir. Se ha dejado donde estaba para no romper
ninguna referencia; los papeles del sprint van aparte, en `sprint2/`.

## Sprint 3 (IOT), en una línea

Una barrera que se abre cuando la aplicación decide que el vehículo puede pasar.
La decisión vive en `tarraco-parkings/`; el campo, en `sprint3-iot/`. Se comunican
por un contrato fijo (HTTP para las órdenes, MQTT para el estado), y por eso el
nodo de campo se puede sustituir por un simulador sin tocar la lógica.

Lo que ya funciona sin hardware: broker Mosquitto con TLS, usuarios y ACL; puente
HTTP a MQTT; simulador de barrera; firmware del servo probado con un PWM falso
(21 comprobaciones); lector de matrículas con Pillow y Tesseract (6 de 6 en la
prueba). Lo que falta: ver girar el servo, la cámara, la letra a mano y arrancar
el broker en la VM. Está detallado en `sprint3-iot/ALCANCE-SOLO-PC.md` y
`sprint3-iot/ESTAT.md`.

## Qué no hay, y por qué

- **`links.txt`**, con las direcciones y las credenciales de demostración del
  entorno local: no se publica en un repositorio público.
- **Los ZIP de entrega del Sprint 2**: son una copia comprimida de lo que ya está
  en `tarraco-parkings/`, y el repositorio no necesita comprimirse a sí mismo.
- **`sprint1/treball/node_modules`** y las imágenes intermedias de `out-png`: son
  dependencias y artefactos de compilación, no fuente. Los generadores `.mjs` sí
  están, y con ellos se reconstruye el documento.

## Credenciales

Las cuentas que aparecen en los manuales (`admin@tarraco.local` y similares) son
datos de demostración del entorno local, creados por `db/init.sql`. No dan acceso
a nada fuera de la máquina donde se levante el Docker del proyecto.
