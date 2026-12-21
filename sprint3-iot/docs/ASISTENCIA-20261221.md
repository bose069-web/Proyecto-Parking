# Petición de ayuda · 21/12/2026 · la placa no termina el handshake TLS

Documento para pedir asistencia a terceros sobre un problema concreto que
tenemos ahora mismo con el ESP32 del Sprint 3. Va con lo que está medido,
lo que está descartado y lo que pedimos.

## El síntoma

La placa (ESP32-D0WD-V3, MicroPython **1.29.0**, CH340 en `/dev/ttyUSB0`)
arranca con el firmware nuevo del 21/12, asocia a la WiFi `dlink`, coge IP
(`192.168.98.49`), sincroniza el reloj por NTP y resuelve el nombre del
broker por mDNS en **15 ms** (`getaddrinfo('tarraco-mqtt.local')` →
`192.168.98.16`).

Después **abre el TCP a `192.168.98.16:8883` en 36–49 ms**, y ahí se queda:
`ctx.wrap_socket(s, server_hostname='tarraco-mqtt.local')` no vuelve.

En el broker (Mosquitto 2.1.4 en la VM `sprint2-ubuntu`, puerto 8883
reenviado por VirtualBox) se ve:

```
New connection from 192.168.98.49:52400 on port 8883.
...
Client 192.168.98.49 [192.168.98.49:52400] disconnected: exceeded timeout.
```

Es decir: el TCP llega, pero **no llega ni un byte del ClientHello**. A los
30 s Mosquitto corta por timeout. No hay línea de «negotiated TLSv1.3» ni
error de TLS: nunca empieza.

## Lo que ya está descartado

- **El broker y el certificado están bien.** Desde el portátil,
  `openssl s_client -connect 192.168.98.16:8883 -servername tarraco-mqtt.local
  -CAfile ca.crt` da `Verification: OK` (`Verify return code: 0`). El mismo
  certificado lo usa el cliente Python `mqtt_min` desde el PC y conecta
  (prueba `mqtt/prueba_broker_real.py` 13/13, `prueba_mqtt_en_pc.py` 44/44).
- **No es la WiFi.** `wlan.isconnected()` es `True` (`192.168.98.49`),
  `w.isconnected()`/`status()` 1010, y el TCP connect al 8883 sale en 36 ms.
- **No es el reloj.** `ntptime.settime()` con `192.168.128.90` deja la hora
  en 2026-12-21 16:21 y el problema sigue igual.
- **No es la verificación del certificado.** Con
  `ctx.verify_mode = ssl.CERT_NONE` y **sin** `server_hostname`
  (`ctx.wrap_socket(s)`) también se cuelga.
- **No es el nombre.** El mismo cuelgue con `server_hostname` y sin él; con
  la IP literal como host ya pasaba antes (por eso se pasa por nombre).
- **No es memoria.** En el momento del cuelgue `gc.mem_free()` es ~103 000
  bytes (y ~151 000 en un REPL recién reseteado).
- **No es la pila `ssl` de MicroPython en general:** el 18/12/2026, con
  MicroPython 1.29.0 en esta misma placa, el mismo
  `SSLContext(PROTOCOL_TLS_CLIENT)` + `load_verify_locations('ca.crt')` +
  `wrap_socket(server_hostname='tarraco-mqtt.local')` tardó **unos 600 ms**
  y funcionó (está medido en `ESTAT.md`, sección del 18/12).

## Lo que ha cambiado desde el 18/12 (cuando el TLS iba)

1. `mqtt/mqtt_min.py` → `esp32/viper/mqtt_min.py`:
   - `conectar()`: en el ESP32, una IPv4 literal sigue saltándose
     `getaddrinfo`; en el puerto unix/PC se usa `getaddrinfo` y se filtran
     solo direcciones **TCP** (`d[1] == socket.SOCK_STREAM`).
   - `_recibe()`: el camino TLS de MicroPython (`_lee_tls`) envuelve
     `OSError` en `ErrorMQTT`.
   - `_latido()`: `ultimo_recibido`; si no llega nada del broker en
     1,5 × keepalive (45 s), cierra y lanza `ErrorMQTT`.
2. `esp32/cliente_barrera.py` (+ copia `viper/`):
   - `main()` insiste en WiFi y reloj; el bucle reconecta fuera del
     `except`; `wifi_conectado()`; `conecta_wifi(..., intentos, al_paso)`;
     `candidatos_broker()` (nombre por nombre → nombre sobre cada IP de
     `HOSTS` → IP tal cual); el estado se publica dentro de `conecta()`.
3. `esp32/barrera.py`: si ya estaba abierta, la matrícula pasa a la del
   segundo coche.
4. `tools/descubre_broker.py`: el respondedor mDNS devuelve el **ID de
   transacción** de la consulta (antes 0 fijo, lwIP descartaba la respuesta)
   y no contesta a paquetes de respuesta (antes se contestaba a sí mismo y
   el log llegó a 453 MB).
5. En la placa se subieron los 9 ficheros del paquete del 21/12
   (`Maquinas/_work/sprint3-placa/actualizacion-20261221/`): `barrera.py`,
   `boot.py`, `ca.crt`, `cliente_barrera.py`, `config.py` (con
   `AUTARRANQUE = True`), `main.py`, `mqtt_min.py`, `prueba_led.py`,
   `prueba_servo.py`. Los hashes de la placa coinciden con el paquete.

## Cómo reproducirlo en la placa

Por el REPL (Ctrl-C para parar la barrera si está corriendo):

```python
import gc, socket, ssl, time
gc.collect(); print(gc.mem_free())          # ~103 000
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(8)
s.connect(('192.168.98.16', 8883))          # devuelve en 36-49 ms
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
ctx.verify_mode = ssl.CERT_REQUIRED
ctx.load_verify_locations('ca.crt')
ss = ctx.wrap_socket(s, server_hostname='tarraco-mqtt.local')   # <-- se cuelga aquí
```

Y en el broker (en la VM):

```bash
sudo docker logs -f tarraco-mqtt | grep -E "192.168.98|negotiated"
```

## Lo que pedimos

Cualquier pista de por qué `wrap_socket` de mbedtls en MicroPython 1.29.0
(ESP32) puede quedarse bloqueado **antes** de escribir el ClientHello cuando
el TCP está abierto, o de qué cambio de los de arriba puede haberlo
disparado. En particular:

- ¿Alguien ha visto que `SSLContext.load_verify_locations()` o
  `wrap_socket()` se queden colgados en el ESP32 por fragmentación de
  memoria (aunque haya 100 KB libres)?
- ¿`socket.settimeout(8)` antes de `connect()` deja el socket en un estado
  que mbedtls no espera (p. ej. no bloqueante con plazo) en 1.29.0?
- ¿Algún problema conocido de MicroPython 1.29.0 ESP32 con `ssl` y el
  heap después de usar `network` + `ntptime`?

Se responde en un comentario aquí o en el grupo. Gracias.

---

## Aclaración sobre «parking 1 se ha apoderado de todos los demás»

Lo hemos mirado en la base de datos de la VM (`tarraco_parkings`) y **no es
cierto que el parking 1 tenga plazas ni reservas de otros**. Los números:

- **Plazas del parking 1 (Parc Central)**: 12 en total → 8 `ESTANDAR`,
  2 `ADAPTADA`, 1 `ELECTRICA`, 1 `MOTO`. Exactamente el mismo reparto que
  el 2 (Port Esportiu) y el 3 (Estació de Trens); el 4 tiene 12 `ESTANDAR`.
  Las 12 están `LIBRE` y no hay ninguna reserva `ACTIVA` ni `EN_CURSO` en el
  parking 1.
- **Reservas**: el parking 1 tiene 70 reservas en total, pero todas menos
  una son **históricas o de las pruebas** (`FINALIZADA`, `NO_PRESENTADA`,
  `CANCELADA`): `tools/prueba_cliente.py` reserva siempre en
  `id_parking = 1` y se habrá ejecutado decenas de veces hoy y los días
  anteriores. Las reservas activas de hoy están en parkings de prueba
  (36, 39, 42, 45, 48, 51), ninguna en el 1.
- **Lo que sí hay y explica la impresión**: `PARKING` tiene **21 filas con
  `activo = 1`**, pero solo 4 son de verdad (1–4); las otras 17 son
  parkings que crea la prueba `tests/e2e_client.py` (`Parking E2E …`,
  `Parking Horario …`, `Parking <b>"XSS"</b> …`) y que **la prueba deja
  activos**. En el desplegable de reserva y en `/metrics.php` salen todos,
  y desde fuera parece que «hay muchísimos parkings». No es el parking 1:
  es basura de las pruebas. Limpieza pendiente: que el e2e desactive o
  borre los parkings que crea (o un `UPDATE PARKING SET activo = 0 WHERE
  id_parking > 4 AND nombre LIKE 'Parking %'` a mano en la VM).
- **El menú de reserva** ordena por nombre (`Parking::allActive()`), así
  que la primera opción es «Estació de Trens» (id 3), no el 1. No hay
  ningún sitio que fuerce `id_parking = 1` salvo la configuración del
  simulador, de la placa y de `tools/prueba_cliente.py` (que elige el 1 a
  propósito: es el de la demo).

## Medidas de memoria añadidas (17:35)

Tras el reset limpio (REPL, sin la barrera): `gc.mem_free()` **151 904**.
Con WiFi asociada: **125 008**. Tras importar `json`, `config`, `mqtt_min`,
`barrera` y `cliente_barrera`: **103 984**; tras `config_de_argv`: 104 384;
tras `resuelve_host`: 112 272 (baja al recolectar). Un `bytearray(32768)`
cabe sin problema en un REPL recién reseteado.

En las pruebas por el REPL, con la WiFi ya asociada y ~103 000–105 000 bytes
libres, `ctx.wrap_socket(s, server_hostname='tarraco-mqtt.local')` ha dado,
según la pasada:

```
OSError: (-20864, 'MBEDTLS_ERR_MD_ALLOC_FAILED')     # mbedtls no consigue el buffer del MD
OSError: [Errno 12] ENOMEM                          # creando SSLContext después de abrir el socket
```

y otras veces simplemente se queda bloqueado (Ctrl-C lo corta). Es decir, el
cuadro es **memoria/fragmentación del heap del ESP32**, no el broker ni el
certificado: con ~100 KB «libres» mbedtls no encuentra un bloque contiguo
para el handshake. También hemos visto `getaddrinfo('tarraco-mqtt.local')`
devolver `-259` inmediatamente después de que la WiFi asocie (a los pocos
segundos vuelve a resolver en 15 ms): parece que el grupo multicast aún no
está listo.

Cambios que probaríamos nosotros (por si a alguien le suena):

- `gc.collect()` justo antes de `SSLContext(...)` y antes de `wrap_socket()`,
  y `import esp; esp.osdebug(None)`.
- reducir las estructuras vivas antes del TLS (borrar listas de config,
  `del` de lo que no haga falta, no guardar `scan()`).
- ¿`gc.threshold()` o reservar un bloque contiguo para el handshake?
