# Planificación del Sprint 3 (IOT) · Tarraco Parkings

**ASIX2 0379 · Grupo 6 · Sprint 3 · 09/12/2026**

## Conclusión primero

El sprint se puede llevar casi entero con lo que ya está en el disco. Las fases
4 y 5 (servidor MQTT y seguridad) y la 6 (documentación) no dependen de
maquinaria y están preparadas para empezar hoy. La fase 1, la 2 y la lectura de
matrícula de la fase 3 sí necesitan el ESP32, el servo y la cámara, y por eso
van a enero, cuando el material esté en el taller.

La fecha de Moodle del sprint (03/11/2026) ya pasó, así que este plan no es una
cuenta atrás de entrega sino un plan de recuperación: el trabajo se hace igual
porque la presentación y el vídeo siguen siendo la parte que se evalúa, y porque
el Sprint 3 es lo que cierra el proyecto.

## Las seis fases del enunciado

| Fase | Qué pide el enunciado | Depende de hardware | Estado |
|---|---|---|---|
| 1 | Instalar el firmware MicroPython en el ESP32 y probar el LED | Sí, el ESP32 | Preparada, sin ejecutar |
| 2 | Programar el ESP32: conectar la barrera y abrirla al recibir la orden | Sí, ESP32 y servo | Preparada, sin ejecutar |
| 3 | Programar la aplicación: leer la matrícula y abrir si ha pagado | En parte: el gancho no, la cámara sí | Gancho diseñado, cámara sin decidir |
| 4 | Instalar y configurar el servidor MQTT | No | Material listo |
| 5 | Seguridad MQTT: usuario y contraseña, ACL y encriptación | No | Material listo |
| 6 | Documentación técnica con tecnologías y código | No | Esqueleto escrito |

Además de las seis fases, el enunciado pide presentación, documento de
presentación, vídeo del funcionamiento, planificación con Gantt y bibliografía.
Todo eso se agrupa aquí como tarea de cierre.

## Qué se puede hacer sin hardware, y qué no

**Sin hardware, hoy:**

- Levantar el broker con TLS, usuarios y ACL (fases 4 y 5). Es la parte que más
  nota tiene por hora invertida, porque es la que se puede enseñar funcionando.
- El simulador de barrera: hace de ESP32 y responde a las órdenes de verdad.
- El puente HTTP y el gancho en `AccessControl::entrada()`.
- La documentación técnica, la planificación, el Gantt y la bibliografía.
- La presentación y el documento de presentación en APA.

**Solo con hardware:**

- Flashear el ESP32 y comprobar el LED (fase 1).
- Mover el servo con la orden de MQTT (fase 2). El simulador hace el papel, pero
  no sustituye a la demo con la barrera de verdad.
- La cámara y la lectura de matrícula de la fase 3.
- El vídeo del funcionamiento, que tiene que enseñar la barrera física.

## Dependencias entre fases

```
Fase 1 (firmware + LED)
        |
        v
Fase 2 (servo + orden)  <---- Fase 4 (broker) <---- Fase 5 (seguridad)
        |                            ^
        |                            |
        v                            |
Fase 3 (matrícula en la app) ---- gancho en AccessControl
        |
        v
Fase 6 (documentación) y presentación
```

Las fases 4 y 5 van primero porque no dependen de nada y porque la fase 2
necesita un broker al que conectarse. La fase 3 se parte en dos: el gancho se
puede escribir y probar con el modo CLI del puente, y la cámara espera al
hardware. La fase 6 se escribe en paralelo y se cierra al final, cuando ya hay
resultados de las pruebas.

## Estimación de horas

| Fase | Horas | Sin hardware | Con hardware |
|---|---|---|---|
| 1. Firmware MicroPython y LED | 4 | 1 (descarga y preparación) | 3 |
| 2. ESP32, servo y orden MQTT | 8 | 2 (simulador) | 6 |
| 3. Aplicación: gancho y matrícula | 18 | 8 (gancho y pruebas) | 10 |
| 4. Servidor MQTT | 4 | 4 | 0 |
| 5. Seguridad MQTT | 7 | 7 | 0 |
| 6. Documentación técnica | 13 | 13 | 0 |
| Cierre: Gantt, presentación, vídeo y APA | 12 | 5 | 7 |
| **Total** | **66** | **40** | **26** |

De las 66 horas, 40 se pueden hacer sin tocar el hardware. Es más de la mitad
del sprint, y es exactamente el material que ya está preparado en esta carpeta.

## Distribución de tareas

El grupo es de tres. Los nombres salen del pie de la presentación del Sprint 2
(`sprint2/tarraco-parkings/docs/PRESENTACION.md`, línea del pie:
«ASIX2 0379 · Grupo 6 · Pere Brau, Dhruva Mehta, Boubacar Seck»). No constan en
`ENTREGA-MOODLE.md`, así que **el reparto que sigue es una propuesta y el grupo
tiene que confirmarlo**; si alguien cambia de rol, se cambia aquí y en
`gantt.csv` y ya está.

| Código | Tarea | Horas | Responsable | Depende de |
|---|---|---|---|---|
| T01 | Análisis del enunciado y plan de recuperación | 3 | Todos | - |
| T02 | Broker Mosquitto sobre la red del Sprint 2 | 4 | Pere Brau | T01 |
| T03 | Certificados TLS: CA y certificado de servidor | 3 | Pere Brau | T02 |
| T04 | Usuarios, ACL y pruebas de seguridad | 4 | Pere Brau | T03 |
| T05 | Simulador de barrera en Python | 7 | Dhruva Mehta | T02 |
| T06 | Puente HTTP y gancho en AccessControl | 8 | Boubacar Seck | T04; T05 |
| T07 | Circuito completo con curl y registro de resultados | 3 | Boubacar Seck | T06 |
| T08 | Documentación técnica, apartados 1 a 5 | 6 | Dhruva Mehta | T04 |
| T09 | Compra del material y flasheo de MicroPython | 4 | Dhruva Mehta | T01 |
| T10 | Programa del ESP32: LED, servo y MQTT con TLS | 8 | Dhruva Mehta | T09 |
| T11 | Lectura de matrícula con cámara | 10 | Boubacar Seck | T09 |
| T12 | Integración extremo a extremo con el ESP32 | 6 | Pere Brau | T07; T10; T11 |
| T13 | Documentación técnica, apartados 6 a 11 | 7 | Pere Brau | T10; T12 |
| T14 | Presentación y documento de presentación en APA | 5 | Boubacar Seck | T13 |
| T15 | Vídeo de demostración | 4 | Dhruva Mehta | T12 |
| T16 | Revisión APA, bibliografía y entrega | 3 | Todos | T14; T15 |

Carga por persona: Pere Brau 26 h, Dhruva Mehta 31 h, Boubacar Seck 28 h. Está
desequilibrado a propósito: Dhruva coge el hardware, que es lo que más espera,
y Boubacar coge la cámara, que es lo más incierto. Si el material llega tarde,
Pere y Boubacar tienen margen para absorber parte de la documentación.

## Calendario

Dos bloques, separados por las vacaciones de Navidad:

- **Bloque 1, del 9 al 21 de diciembre.** Todo lo que no depende de hardware:
  broker, TLS, ACL, simulador y los cinco primeros apartados de la documentación.
- **Bloque 2, del 8 de enero al 4 de febrero.** Puerto con la aplicación, circuito
  con curl, hardware, cámara, integración, resto de la documentación, presentación,
  vídeo y revisión APA.

**Aviso, y es importante:** el plan con las duraciones de la tabla **no cabe en el
calendario que se había escrito antes** (bloque 2 hasta el 29 de enero). El camino
crítico del bloque 2 suma 24 días hábiles entre el puente, la integración con placa,
la documentación y la revisión, y por eso la entrega cae el **4 de febrero**. Hay dos
salidas y hay que elegir una:

1. **Aceptar el 4 de febrero.** El Sprint 3 no tiene fecha límite en el Moodle, así
   que es la opción sin riesgo y la que está dibujada en el Gantt.
2. **Recortar duraciones** (por ejemplo, escribir los apartados 6 a 11 en paralelo
   con la integración) para cerrar el 29 de enero. Eso cambia el Gantt y hay que
   confirmarlo con el grupo.

El detalle día a día está en `gantt.csv`, con las mismas tareas y los mismos
responsables. Se puede abrir tal cual en cualquier herramienta de Gantt o en una
hoja de cálculo. Las dependencias del CSV están comprobadas: ninguna tarea empieza
antes de que acabe la que tiene detrás.

## Riesgos y cómo se atajan

| Riesgo | Probabilidad | Qué se hace |
|---|---|---|
| El material no llega antes del 8 de enero | Media | El simulador cubre la demo; el vídeo se graba con el simulador y se dice en la presentación |
| La cámara no lee bien con poca luz | Alta | Se prueban tres librerías (apartado 7 del documento) y se elige la que acierte con diez matrículas |
| El broker no arranca por los certificados | Baja | `crea-credencials.sh --force` regenera todo; los errores típicos están en `mqtt/README.md` |
| Falta tiempo para el APA | Media | El documento se escribe en Markdown y el PDF se genera al final con `entrega.apa()` y `valida_apa.py` |
| Alguien no puede asistir a la demo | Media | Cada tarea tiene un suplente natural: la documentación la puede cerrar cualquiera |

## Pendiente de decidir

- **La fecha de entrega**: 4 de febrero (el plan tal como está) o recortar el bloque
  2 para cerrar el 29 de enero. Ver el apartado «Calendario».
- Confirmar el reparto de la tabla, que hoy es una propuesta: los nombres salen del
  pie de la presentación del Sprint 2, no de un acuerdo escrito del grupo.
- Fecha y formato de la presentación en el aula.
- Si la demo se hace con el ESP32, con el simulador o con los dos a la vez.
- Versión de MicroPython y modelo de placa antes de la tarea T09.
