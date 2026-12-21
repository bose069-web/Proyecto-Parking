# Guion de la demo · de la web a la barrera

**Sprint 3 (IOT) · ASIX2 0379 · Grupo 6.** Lo que hay que hacer, en orden, para
enseñar el circuito completo funcionando: matrícula en la web → decisión de la
aplicación → MQTT → servo de la placa.

Todo lo que hay aquí está medido el **11/12/2026** con la placa delante, con
MicroPython 1.26.1, el **14/12/2026** con el simulador de barrera y la
corrección del flujo de entrada y salida, y el **15/12/2026** con el lector de
la matrícula por la cámara del navegador. Al final de la clase del 11 la placa
se reflasheó a **1.29.0** y el arranque automático pasó a depender de
`AUTARRANQUE` (por defecto `False`). Antes de la demo, comprobar que
`AUTARRANQUE = True` en `config.py`, o arrancar la barrera a mano desde Viper
IDE. Ver `esp32/viper/GUIA-VIPER-IDE.md`.

## Antes de empezar: los cinco eslabones

| Eslabón | Dónde vive | Cómo se comprueba |
|---|---|---|
| Aplicación + broker + base de datos | VM `sprint2-ubuntu` | `docker compose ps`: contenedores `Up` (app, db, mqtt, phpmyadmin) |
| Puente HTTP → MQTT | VM, puerto 8099 | `bash tools/arranca_puente.sh estat` |
| Lector de matrículas (OCR) | VM, puerto 8098 | `bash tools/arranca_ocr.sh estat` → `salud: {"ok": true, "tesseract": true}` |
| Barrera: placa ESP32 **o** simulador | USB del portátil, o VM | placa: LED parpadea con `AUTARRANQUE = True`; simulador: `bash tools/arranca_simulador.sh estat` |
| Red | portátil y placa en la misma red (`dlink`) | la placa debe tener IP `192.168.98.x`; el broker se busca por el nombre `tarraco-mqtt.local` (`HOSTS`), no por la IP; lo contesta el respondedor mDNS del portátil (`tools/descubre_broker.py`) |

Sin placa a mano, el **simulador hace de ESP32**: se suscribe al mismo tema,
mueve el servo simulado (0° → 90° → 0°) y publica el estado como `"barrera":
"sim"`. El recorrido de la web es idéntico.

Si falla algo, casi siempre es el puente: la web sigue funcionando sin él, pero
el servo no se mueve y lo avisa en el resultado («Barrera. El movimiento se ha
registrado, pero el puente no ha confirmado la orden de apertura»).

## Arrancar, en orden

```bash
# 1. La VM (desde el portátil, fuera del sandbox: TRAMPA 61)
bash Maquinas/_tools/recursos_sprint3.sh minim

# 2. El puente, dentro de la VM
ssh -p 2222 pere@127.0.0.1
cd /opt/tarraco-parkings/sprint3-iot
bash tools/arranca_puente.sh arranca
bash tools/arranca_puente.sh estat        # tiene que decir "mqtt": "conectado"
bash tools/arranca_ocr.sh arranca         # lector de matrículas (puerto 8098)
bash tools/arranca_ocr.sh estat           # "ok": true y "tesseract": true"

# 3. La barrera: placa o simulador
#    Con la placa: se alimenta por USB. Con AUTARRANQUE = True arranca sola y
#    parpadea el LED tres veces. Con AUTARRANQUE = False (el valor por
#    defecto), en Viper IDE:
#        import cliente_barrera
#        cliente_barrera.main(cliente_barrera.config_de_argv([]))
#    En el log del broker tiene que aparecer "New client connected ... barrera-1".
#
#    Sin placa: el simulador hace de ESP32 (mismo tema y mismo JSON).
bash tools/arranca_simulador.sh arranca
bash tools/arranca_simulador.sh estat
```

Con la placa y el servo enchufados por USB, `bash tools/plug_and_play.sh`
hace todo lo anterior (VM, stack, puente, OCR y respondedor mDNS), espera a
`/dev/ttyUSB0`, sube el paquete de la placa con `mpremote`, la reinicia, lee la
consola hasta `[MQTT] estado publicado: cerrada`, comprueba que el estado
retenido dice `"barrera": "esp32"` y lanza `tools/prueba_cliente.py`.

Comprobación rápida de que la placa está viva, desde la VM:

```bash
. /opt/tarraco-parkings/sprint3-iot/mqtt/credencials-laboratori.txt
sudo docker exec tarraco-mqtt mosquitto_sub \
  -h localhost -p 8883 --cafile /mosquitto/config/certs/ca.crt \
  -u admin-lab -P "$MQTT_PASS_ADMIN" \
  -t 'tarraco/barrera/1/estado' -C 1 -W 5
```

Tiene que contestar algo como
`{"estado": "cerrada", "barrera": "esp32", ...}`. Si dice `"barrera": "sim"`,
es que estás usando el simulador en lugar de la placa; es lo esperado si no
hay placa. Para comprobar quién atiende ahora mismo, mira el log del simulador
(`logs/simulador.log`) o el de la placa: tras una entrada y una salida tiene que
haber **dos** órdenes para la matrícula y **dos** ciclos 0° → 90° → 0°.

## El guion de la demostración

### Caso 1 · Abre (el bueno)

**Se puede hacer todo como cliente, sin tocar el panel de administración.**

1. Como **cliente**: dar de alta el vehículo y hacer una reserva que empiece
   **entre ahora y 30 minutos como mucho** en el parking 1. Tras pagar, el
   detalle de la reserva dice **Activa** y avisa: «El vehículo todavía no consta
   dentro».
2. En la misma sesión de cliente, entrar en *Control de acceso* (el detalle de
   la reserva trae el botón **Registrar entrada** con el parking y la matrícula
   ya puestos), teclear la matrícula si hace falta y pulsar **Registrar
   entrada**. La reserva pasa a **En curso** (el coche ya cuenta como dentro),
   la plaza queda ocupada y la web muestra «Barrera. Orden de apertura enviada
   al puente MQTT».
3. Resultado: «Acceso autorizado», el LED de la placa se enciende, **el servo
   abre**, y a los 5 segundos cierra solo y el LED se apaga.
4. Para salir, pulsar **Registrar salida** con la misma matrícula y el mismo
   parking. Se puede hacer **en cualquier momento, también antes de la hora
   prevista**: si sales antes, la reserva queda **Finalizada** y el mensaje es
   «Dentro del tiempo previsto» (sin exceso); la barrera recibe la segunda
   orden y vuelve a abrir. Solo hay exceso si se sale más de 15 minutos después
   de la salida prevista.

**El paso entre reserva y coche dentro.** Pagar deja la reserva en `ACTIVA`,
pero el coche **no** está dentro hasta que se registra la entrada. Ese paso es
el que envía la orden de apertura. El fallo que impedía probarlo era una
reserva `EN_CURSO` obsoleta en la base (la del seed, con fechas de días atrás)
que bloqueaba la entrada con «El vehículo ya consta dentro de un parking» y no
llegaba a publicar nada. Ya no queda ninguna en el seed y la migración
`db/migracion-flujo-20261214.sql` cierra las que hubiera en una base ya creada.

Dos cosas que hay que tener claras, porque son las que hacen que esto
funcione o no:

- **La reserva tiene que estar pagada**, que es el estado `ACTIVA`. La web lo
  hace sola: la pasarela simulada confirma el pago en la misma transacción en
  que crea la reserva. No hay un paso de «pagar después» que saltarse; el pago
  inmediato es justo lo que habilita la entrada.
- **La entrada no se puede adelantar más de 30 minutos.** Si la reserva
  empieza dentro de tres horas, el sistema la deniega con
  «Tu reserva empieza a las 21:55; podrás entrar a partir de las 21:25». Eso no
  es un fallo: es la ventana de tolerancia del parking.

La prueba automatizada de los dos caminos está en `tools/prueba_cliente.py`:

```bash
# autoriza: reserva dentro de 10 minutos; comprueba estados y los dos avisos
python3 tools/prueba_cliente.py --minutos 10 --espera autoriza --comproba-barrera

# deniega: reserva dentro de 3 horas
python3 tools/prueba_cliente.py --minutos 180 --espera deniega
```

### Caso 1.b · La misma entrada con la cámara del navegador (15/12/2026)

**La cámara es solo de administración.** El cliente prepara la reserva como en
el caso 1 (su cuenta no tiene cámara ni le sale en el menú). Después entra una
cuenta de administración que pueda registrar accesos en ese parking:
`aux.parc@tarraco.local` / `AuxParc1234` (auxiliar de Parc Central) o
`admin@tarraco.local` / `Admin1234`, por `https://192.168.98.16:9443/admin/login.php`.
Con el servicio OCR arrancado (`bash tools/arranca_ocr.sh estat` en la VM), en
cualquier portátil o móvil que lea `https://192.168.98.16:9443`:

1. Abrir **Cámara** en el menú de administración (también está el botón
   **Leer con la cámara** en *Control de acceso*). El selector propone el
   parking del ámbito de la cuenta: `aux.parc` solo ve **Parc Central**.
2. Elegir el parking de la reserva (Parc Central, parking 1, es donde escucha
   el simulador), dejar **Entrada** marcado y pulsar **Activar cámara**. El
   navegador pide permiso la primera vez (en el móvil, pulsa el icono de la
   cámara junto a la dirección si no salta solo). En móvil se elige la cámara
   trasera; si el dispositivo tiene varias, aparece **Cambiar cámara**.
3. Poner la matrícula **dentro del recuadro** que se dibuja sobre el vídeo,
   recta y con buena luz. El estado va diciendo «Buscando una matrícula…»,
   «Posible matrícula: 4821KJM…» y, cuando la lee dos veces, «acceso
   autorizado». El panel de la derecha muestra la matrícula grande, la reserva,
   la plaza y «Barrera. Orden de apertura enviada al puente MQTT»; el servo (o
   el simulador) abre.
4. Para salir: cambiar **Movimiento** a **Salida**, pulsar **Leer otra
   matrícula** (o **Nueva lectura**) y volver a enseñar la matrícula. El
   resultado dice «Salida registrada» y la reserva queda **Finalizada**.

Qué contar mientras se hace: la cámara es una herramienta del operador, no del
cliente —un cliente que llame a la cámara o a sus endpoints recibe 403, y el
`OPERADOR` (solo consulta) tampoco la tiene—; solo sirve para capturar el
recorte del recuadro y mandarlo a la aplicación por HTTPS; el lector sigue
siendo el mismo (`matriculas/lee_matricula.py`, Pillow y Tesseract); cuando la
matrícula leída se autoriza, `AccessControl` llama al puente (`/obre`), este
publica en `tarraco/barrera/1/obre` y el servo del ESP32 —o el simulador— abre
y cierra; la matrícula se da por buena cuando sale dos veces en 5 s; no se
guarda ninguna foto. El permiso de cámara está limitado a la propia página
(`Permissions-Policy: camera=(self)`).

Notas de uso:

- **HTTPS obligatorio.** El certificado es autofirmado: en el PC se acepta la
  excepción la primera vez; en el móvil, si el navegador no deja, añadir
  `192.168.98.16 tarraco.local` o confiar en el certificado. Sin HTTPS el
  navegador no da la cámara.
- El permiso de la cámara solo se puede dar una vez que la página ha cargado;
  si se denegó por error, se vuelve a permitir desde el candado/icono junto a
  la dirección y se pulsa **Activar cámara**.
- Si el lector no está configurado o no responde, lo dice en el estado y el
  botón **Teclear la matrícula** lleva al control de acceso de siempre.
- La lectura más fiable es con letra impresa o rotulador grueso, sin sombras y
  con la matrícula ocupando el ancho del recuadro. La letra escrita a mano no
  está garantizada.
- **Solo se lee lo que cae dentro del recuadro**: el OCR trabaja sobre ese
  recorte, no sobre todo el vídeo. Hay que cuadrar la matrícula recta y que ocupe
  casi todo el ancho; cuesta un poco al principio, pero en cuanto encaja, lee.

### Caso 2 · No abre, pero el sistema está sano

Teclear la matrícula de un vehículo registrado **sin reserva activa**.

Resultado: «Acceso denegado» con el motivo, y **la barrera no se mueve**. Ese
silencio es la prueba de que la decisión se toma antes de mandar la orden, no
después.

### Caso 3 · No existe

Teclear `0000ZZZ`.

Resultado: «La matrícula no está registrada», y la barrera tampoco se mueve.

### Caso 4 (opcional) · La barrera sin la aplicación

Para enseñar que el broker es lo que manda, sin tocar la web:

```bash
sudo docker exec tarraco-mqtt mosquitto_pub \
  -h localhost -p 8883 --cafile /mosquitto/config/certs/ca.crt \
  -u admin-lab -P "$MQTT_PASS_ADMIN" -q 1 \
  -t 'tarraco/barrera/1/obre' -m '{"accion":"abrir","matricula":"1234ABC"}'
```

## Lo que hay que decir mientras se hace

- La barrera **no decide nada**: solo obedece órdenes que ya vienen autorizadas
  por la aplicación. Por eso una matrícula denegada no la mueve.
- El estado de la reserva no se puede tocar a mano: la base de datos tiene un
  disparador (`trg_reserva_transicion`) que solo admite
  `PENDIENTE_PAGO → ACTIVA`, `ACTIVA → EN_CURSO` y `EN_CURSO → FINALIZADA`.
  Ni la propia demostración puede saltarse la máquina de estados.
- La orden viaja por **TLS con certificado verificado en la placa**, y cada
  usuario del broker tiene su ACL. `barrera-sim` no puede publicar órdenes.
- Si se cae la red, la placa **reintenta cada 5 segundos** y vuelve sola.
- Si el puente no responde, la entrada **se registra igual**: la barrera es una
  comodidad, no un requisito para que la reserva sea válida.
- Un parking puede tener **horario semanal** (por ejemplo, lunes a miércoles de
  10:00 a 16:00). Las reservas y la entrada solo se admiten dentro de ese
  horario; la **salida se permite siempre**, también antes de la hora prevista,
  con el parking cerrado y desde los paneles de usuario: **Registrar salida**
  en *Mi panel*, *Mis reservas*, el detalle de la reserva o *Control de acceso*.

## Lo que puede fallar en plena demo

| Síntoma | Causa | Arreglo |
|---|---|---|
| La web autoriza y el servo no se mueve | el puente no corre | `bash tools/arranca_puente.sh arranca` |
| «Acceso autorizado» pero el broker no recibe nada | `PONT_URL` vacío en el `.env` | revisarlo y `docker compose up -d app` |
| «El vehículo ya consta dentro de X» al registrar entrada | reserva `EN_CURSO` de una prueba anterior | registrar la salida en ese parking o aplicar `db/migracion-flujo-20261214.sql` |
| «El vehículo está dentro de X, no de Y» al salir | el desplegable de parking no es el de la estancia | cambiar al parking que dice el mensaje; el enlace del detalle lo trae puesto |
| Sin placa, la barrera no responde | el simulador está parado | `bash tools/arranca_simulador.sh arranca` |
| La cámara no se activa o el navegador la deniega | falta permiso, el móvil está en otra red o la página no es HTTPS | permitir la cámara en el candado de la dirección, entrar por `https://192.168.98.16:9443` y pulsar **Activar cámara** |
| «El lector de matrículas no responde» | el servicio OCR está parado | `bash tools/arranca_ocr.sh arranca` y mirar `bash tools/arranca_ocr.sh estat` |
| «No se ha podido leer la matrícula» | letra pequeña, mal encuadrada, sombra o reflejo | acercar la matrícula, ponerla recta dentro del recuadro y mejorar la luz |
| La placa no aparece en el broker | sin WiFi, o IP cambiada | ver el log serie; rehacer el certificado si cambió la IP |
| La placa se reinicia en bucle | el servo ataca un tope y tira de corriente | soltar el tope o pasar el servo a 5 V / 2 A |
| Falla el TLS con «certificate validity starts in the future» | el reloj de la placa no se sincronizó | comprobar que el AP deja salir NTP (UDP 123) |

## Después

```bash
bash tools/arranca_simulador.sh atura     # si se usó el simulador
bash tools/arranca_ocr.sh atura          # en la VM
bash tools/arranca_puente.sh atura       # en la VM
bash Maquinas/_tools/recursos_sprint3.sh atura   # en el portátil
```
