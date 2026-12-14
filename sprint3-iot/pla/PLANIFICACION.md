# Planificación del Sprint 3 (IOT) · Tarraco Parkings

**ASIX2 0379 · Grupo 6 · Responsable de la planificación: Dhruva Mehta ·
replanificado el 09/12/2026 · seguimiento del 14/12/2026**

## Conclusión primero

**La entrega es el viernes 8 de enero de 2027 a las 23:59**, que es la fecha de
vencimiento de la tarea en Moodle (abierta el 27/10/2026). El plan anterior daba
el sprint por vencido el 03/11 y acababa el 4 de febrero: eso ya no vale, y
este plan lo sustituye.

Entre hoy y la entrega están las vacaciones de Navidad (del 22/12/2026 al
7/1/2027, ambos incluidos), así que en la práctica quedan **nueve días de clase:
del 9 al 21 de diciembre**. De ahí sale la regla que ordena todo el plan:

> **Todo lo que necesita hardware (ESP32, servo, cámara) se hace y se graba en
> vídeo antes del 21 de diciembre.** En vacaciones solo queda documentación,
> presentación y revisión, que se pueden hacer desde casa.

Si el 21/12 no está grabado el vídeo con la barrera física, se graba con el
simulador (`pont/simulador_barrera.py`) y se explica en la presentación. Es el
plan B y ya funciona sin placa.

Si además no hay VM ni broker (el portátil de clase no tiene Docker),
`pont/circuito_local.py` hace el circuito entero con un broker mínimo en
localhost: foto, OCR, orden QoS 1, firmware real del ESP32 bajo MicroPython con
PWM falso, estado y cierre. Sirve para el vídeo y para la demo, y está medido:
es el plan C.

## Las seis fases del enunciado y en qué tarea se hacen

| Fase | Qué pide el enunciado | Tareas | Hardware |
|---|---|---|---|
| 1 | Firmware MicroPython en el ESP32 y programa del LED | T05 | ESP32 |
| 2 | ESP32: conectar la barrera y abrirla al recibir la orden | T09 | ESP32 y servo |
| 3 | Aplicación: leer la matrícula y, si ha pagado, ordenar abrir | T06, T08, T10 | Cámara (o fotos con el móvil) |
| 4 | Servidor MQTT para enviar las órdenes a las barreras | T02, T07 | No |
| 5 | Seguridad MQTT: usuario y contraseña, ACL y cifrado | T03, T04 | No |
| 6 | Documentación técnica con tecnologías y código | T12 | No |
| Entrega | Presentación, documento de presentación, Gantt, bibliografía y vídeo | T11, T13, T14, T15 | Solo el vídeo |

## Tareas, responsables y dependencias

El reparto mantiene lo que cada uno ya ha llevado: Pere el servidor y el MQTT
(ya preparó el broker, el puente y el simulador), Dhruva la planificación y la
placa, y Boubacar la cámara, la presentación y el documento, como en el Sprint 2.

| Cód. | Tarea | Responsable | Inicio | Fin | Horas | Depende de |
|---|---|---|---|---|---|---|
| T01 | Planificación, reparto y Gantt | Dhruva | 09/12 | 10/12 | 3 | — |
| T02 | Broker Mosquitto en la VM `sprint2-ubuntu` | Pere | 10/12 | 11/12 | 3 | T01 |
| T03 | TLS: CA y certificado del broker con la IP real | Pere | 11/12 | 11/12 | 2 | T02 |
| T04 | Usuarios, ACL y pruebas de seguridad MQTT | Pere | 14/12 | 14/12 | 3 | T03 |
| T05 | Flashear MicroPython en el ESP32 y prueba del LED | Dhruva | 10/12 | 11/12 | 3 | T01 |
| T06 | Lector de matrículas (fotos del móvil) conectado a la app real | Boubacar | 10/12 | 16/12 | 8 | T01 |
| T07 | Simulador y puente: circuito completo con `curl` | Boubacar | 15/12 | 15/12 | 3 | T04 |
| T08 | Gancho en `AccessControl`: entrada autorizada publica la orden | Pere | 15/12 | 16/12 | 5 | T04 |
| T09 | ESP32: servo de la barrera y cliente MQTT con TLS | Dhruva | 14/12 | 16/12 | 7 | T04, T05 |
| T10 | Integración extremo a extremo con varias matrículas | Todos | 17/12 | 18/12 | 6 | T06, T07, T08, T09 |
| T11 | Vídeo del funcionamiento con la barrera física | Dhruva | 18/12 | 21/12 | 3 | T10 |
| T12 | Documentación técnica: tecnologías, código y pruebas | Pere | 14/12 | 04/01 | 8 | T04 |
| T13 | Presentación y documento de presentación en APA | Boubacar | 21/12 | 04/01 | 6 | T10 |
| T14 | Gantt final, bibliografía y revisión APA | Dhruva | 05/01 | 06/01 | 3 | T12, T13 |
| T15 | Ensayo de la exposición y entrega en Moodle | Todos | 08/01 | 08/01 | 2 | T11, T14 |

**Carga por persona** (las tareas de «Todos» cuentan para los tres):
Pere 29 h · Dhruva 27 h · Boubacar 25 h. Total del grupo: 73 h.

El 7 de enero queda libre a propósito: es el margen si algo de la documentación
se retrasa en vacaciones.

## Qué tiene que salir de cada tarea

Una tarea está hecha cuando se cumple su criterio, no cuando se ha trabajado en
ella.

| Cód. | Criterio de aceptación |
|---|---|
| T02 | `docker compose -f mqtt/docker-compose.mqtt.yml up -d` arranca en la VM y el contenedor queda `Up` en la red `tarraco-parkings_tarraco` |
| T03 | `openssl s_client` contra el 8883 muestra el certificado firmado por la CA del grupo, con la IP del día en el SAN |
| T04 | Las pruebas de `mqtt/README.md`: sin credenciales falla, con contraseña mala falla, con credenciales y `--cafile` funciona, y en el apartado de la ACL `barrera-sim` no puede publicar en `.../obre` |
| T05 | El LED del pin 2 parpadea con el programa del enunciado, cargado con Viper IDE |
| T06 | `lee_matricula.py` acierta al menos 8 de 10 fotos hechas con el móvil, y la matrícula leída entra en el control de acceso **de la aplicación** (no en una lista en memoria), que es quien mira `VEHICULO` y `RESERVA` pagada |
| T07 | Un `curl` a `POST /obre` hace que el simulador imprima la secuencia de apertura |
| T08 | Una entrada autorizada en la web publica en `tarraco/barrera/<parking>/obre`; una denegada no publica nada y queda en `REGISTRO_ACCESO` |
| T09 | El ESP32 se conecta al broker por TLS con su usuario y el servo gira a 90° al recibir la orden y vuelve a 0° solo |
| T10 | Tres casos en directo: matrícula con reserva pagada abre; matrícula sin reserva no abre; matrícula desconocida no abre. Los tres dejan traza |
| T11 | Vídeo de 1 a 3 minutos con los tres casos de T10 y la barrera moviéndose |
| T12 | Los apartados del enunciado (tecnologías, código, seguridad, pruebas) sin ningún `PENDIENTE` |
| T13 | Presentación con: demo, características técnicas y mejoras, seguridad, Gantt y bibliografía; documento en APA validado |
| T14 | `gantt.png` regenerado con el estado real y bibliografía en APA 7 citada en el cuerpo |
| T15 | Presentación, documento, documentación técnica y vídeo subidos a Moodle antes de las 23:59 del 8/1 |

## Hitos

| Hito | Fecha | Qué se comprueba |
|---|---|---|
| H1 · Broker seguro | lun 14/12 | T02 a T04 hechas: TLS, usuarios y ACL probados en la VM. **Cumplido el 10/12/2026** (8/8 y 12/12 en las pruebas) |
| H2 · La barrera obedece | mié 16/12 | Una orden MQTT mueve el servo del ESP32 (o el simulador, si no hay placa). **Cumplido el 11/12 con 1.26.1**; con 1.29.0 el servo ya gira (14/12), falta repetir la orden MQTT con TLS |
| H3 · Circuito completo | vie 18/12 | Matrícula → aplicación → MQTT → barrera, con los tres casos de T10 |
| H4 · Vídeo grabado | lun 21/12 | **Último día con taller.** El vídeo existe y está en el repositorio o en el Drive del grupo |
| H5 · Entrega | vie 08/01, 23:59 | Todo subido a Moodle |

**Revisión semanal:** al final de cada clase se mira el Gantt. Si un hito no se
cumple, se decide ese mismo día si se pasa al plan B, no al día siguiente.

## Camino crítico

```
T01 → T02 → T03 → T04 ─┬→ T08 ─┐
                        ├→ T07 ─┤
T01 → T05 ──────────────┴→ T09 ─┼→ T10 → T11 (vídeo, antes del 21/12)
T01 → T06 ──────────────────────┘    └→ T13 → T14 → T15 (8/1)
```

El cuello de botella es **T04**: sin el broker con usuarios y ACL, ni el ESP32
(T09) ni el gancho de la aplicación (T08) tienen a quién conectarse. Por eso va
el lunes 14 a primera hora. Mientras tanto, la placa (T05) y la cámara (T06)
avanzan en paralelo porque no dependen del broker.

## Riesgos

| Riesgo | Prob. | Impacto | Qué se hace |
|---|---|---|---|
| La placa se vuelve a borrar o falla antes del 21/12 (ya pasó el 11/12) | Media | Alto | No se reflashea; el paquete `esp32/viper/` se vuelve a pegar en minutos. Si aun así falla, vídeo con el simulador |
| No hay ESP32 o servo en el aula antes del 16/12 | Media | Alto | La demo y el vídeo se hacen con el simulador; el firmware de `esp32/barrera.py` ya está probado con PWM falso (23 comprobaciones) y se enseña el código |
| No hay webcam | Alta | Medio | Ya medido: el portátil de clase no tiene. Se usan fotos y vídeo del móvil, y `ffmpeg` saca fotogramas. Matrículas impresas en papel, letra grande |
| El OCR falla con luz real | Media | Medio | Recorte fijo de la zona de la matrícula y prueba con diez fotos antes de la demo (criterio de T06). Si no llega a 8/10, el formulario de matrícula hace de modo manual |
| MicroPython del ESP32 no valida el certificado del broker | Media | Medio | Se prueba en T09 el primer día. Si no hay forma, TLS con cifrado pero sin validar la CA en la placa, y se dice en la documentación como límite conocido |
| La red del aula no deja que el ESP32 llegue a la VM | Media | Alto | Abrir el 8883 en UFW (ya pasó el 30/11 con el 8443) o usar el punto de acceso del móvil para placa y portátil |
| Las vacaciones paran la documentación | Media | Medio | T12 empieza el 14/12, no en enero, y el 7/1 es margen. Cada documento tiene un solo responsable |
| Alguien no está el día de la presentación | Baja | Medio | El vídeo cubre la demo y cualquiera de los tres puede explicar cualquier diapositiva tras el ensayo del 8/1 |

## Seguimiento a 14/12/2026

Revisado contra los commits de `main` del 10 al 14/12 y contra `ESTAT.md`.
**Vamos por delante del plan:** de las 15 tareas, 8 están hechas, 4 a medias y
ninguna pendiente fuera de plazo. El Gantt (`gantt.png`) ya enseña el estado de
cada barra y la línea de hoy.

| Tarea | Estado | Qué falta |
|---|---|---|
| T01 – T05, T07, T08 | Hechas | — |
| T06 Lector de matrículas | **Parcial** | Las 10 fotos reales del móvil (criterio 8/10) y **conectar el lector con la aplicación**: hoy `pont/circuito_local.py` comprueba el pago contra una lista en memoria, no contra MariaDB. Es la fase 3 del enunciado («si existe en la base de datos… enviar obrir»), así que es lo más importante que queda |
| T09 ESP32 con MQTT y TLS | **Parcial** | Se dio por hecha el 11/12 con MicroPython 1.26.1, pero la placa se borró al final de esa clase. Con 1.29.0 ya están el LED y el servo (14/12); falta repetir TLS, SUBACK y una orden desde la web |
| T10 Integración | **Parcial** | Los tres casos (pagada abre, sin reserva no abre, desconocida no abre) están medidos desde la web; falta hacerlo con la matrícula leída de una foto |
| T11 Vídeo | Pendiente | Grabar entre el 18 y el 21/12, cuando T06 y T09 estén cerradas |
| T12 Documentación técnica | En curso | Huecos de la placa con 1.29.0 y del lector conectado |
| T13 – T15 | Pendientes | En fecha |

### Trabajo hecho que no estaba en el plan

Entre el 10 y el 14/12 entraron cinco bloques que el plan no tenía (X1 a X5 en
el Gantt, en gris): seguridad web y SIEM con Wazuh, arreglo del flujo
reserva → entrada → salida, horario semanal de los parkings, roles intermedios
con ámbito por parking (lo que este plan dejaba «fuera del sprint») y una
revisión de seguridad con defensas anti inyección. Todo con pruebas:
`e2e_client.py` 126/126 y `smoke-test.sh` 26/26.

Son buenas mejoras y van a la diapositiva de «millores realitzades» que pide el
enunciado. Pero no cuentan para ninguna de las seis fases, y cada una suma
páginas a T12 y diapositivas a T13.

### Decisiones a partir del 15/12

1. **Congelar funcionalidades de la aplicación.** Desde el 15/12 solo se
   corrigen fallos. Lo que quede de tiempo va a T06, T09 y T11, que son las que
   el enunciado pide y las únicas que necesitan el aula.
2. **Prioridad del 15 y 16/12:** conectar el lector de matrículas con la
   aplicación (T06) y repetir la orden MQTT con TLS en la placa con 1.29.0 (T09).
   Con eso se cierran H2 y H3.
3. **Nadie vuelve a flashear la placa.** Si hay que enseñarla en Viper IDE, se
   usa el paquete de `esp32/viper/` tal cual, que ya está probado con 1.29.0.
4. **Las cuentas de laboratorio** (contraseñas de demo en `ESTAT.md` y en las
   pruebas) están en un repositorio público. No pasa nada mientras solo sirvan
   en la VM, pero no se reutilizan en ningún otro sitio.

## Fuera del sprint

Los roles por parking ya están hechos (X4, 14/12). Del plan de
`pla/PLA-INTEGRACIO-20261209.md` queda el **token de dispositivo** para que un
nodo con cámara llame a la aplicación sin sesión de usuario. No lo pide el
enunciado: solo si T06 lo necesita para conectar el lector; si no, se cita como
trabajo futuro.

## Pendiente de confirmar con el grupo

- Que el ESP32, el servo y la protoboard están en el aula esta semana, y quién se
  los lleva a casa si hace falta.
- La fecha de la exposición en el aula (si es el 8/1 o después).
- La IP de la VM el día de la demo, para el SAN del certificado (T03).

## Cómo se actualiza el Gantt

Las tareas viven en una sola lista, dentro de `pla/gen_gantt.py`. Se cambia allí
la fecha o el responsable y se ejecuta:

```bash
python3 pla/gen_gantt.py
```

Genera `gantt.csv` (para la hoja de cálculo o Trello) y `gantt.png` (para la
presentación), y antes comprueba que ninguna tarea empieza antes de que acabe la
anterior, que nada pasa del 8/1 y que ninguna tarea con hardware cae en
vacaciones. Si algo no cuadra, no genera nada y dice qué falla.
