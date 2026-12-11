# Guion de la demo · de la web a la barrera

**Sprint 3 (IOT) · ASIX2 0379 · Grupo 6.** Lo que hay que hacer, en orden, para
enseñar el circuito completo funcionando: matrícula en la web → decisión de la
aplicación → MQTT → servo de la placa.

Todo lo que hay aquí está medido el **11/12/2026** con la placa delante, con
MicroPython 1.26.1. Al final de esa clase la placa se reflasheó a **1.29.0** y
el arranque automático pasó a depender de `AUTARRANQUE` (por defecto `False`).
Antes de la demo, comprobar que `AUTARRANQUE = True` en `config.py`, o arrancar
la barrera a mano desde Viper IDE. Ver `esp32/viper/GUIA-VIPER-IDE.md`.

## Antes de empezar: los cuatro eslabones

| Eslabón | Dónde vive | Cómo se comprueba |
|---|---|---|
| Aplicación + broker + base de datos | VM `sprint2-ubuntu` | `docker compose ps`: cuatro contenedores `Up` |
| Puente HTTP → MQTT | VM, puerto 8099 | `bash tools/arranca_puente.sh estat` |
| Placa ESP32 | USB del portátil, WiFi `pedro` | el LED parpadea al arrancar (con `AUTARRANQUE = True`) |
| Red | portátil y placa en `pedro` | la placa debe tener IP `192.168.98.x` |

Si falla algo, casi siempre es el puente: la web sigue funcionando sin él, pero
el servo no se mueve y no da ningún error en pantalla.

## Arrancar, en orden

```bash
# 1. La VM (desde el portátil, fuera del sandbox: TRAMPA 61)
bash Maquinas/_tools/recursos_sprint3.sh minim

# 2. El puente, dentro de la VM
ssh -p 2222 pere@127.0.0.1
cd /opt/tarraco-parkings/sprint3-iot
bash tools/arranca_puente.sh arranca
bash tools/arranca_puente.sh estat        # tiene que decir "mqtt": "conectado"

# 3. La placa
#    Se alimenta por USB. Con AUTARRANQUE = True arranca sola y parpadea el LED
#    tres veces. Con AUTARRANQUE = False (el valor por defecto), en Viper IDE:
#        import cliente_barrera
#        cliente_barrera.main(cliente_barrera.config_de_argv([]))
#    En el log del broker tiene que aparecer "New client connected ... barrera-1".
```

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
es que el simulador sigue escuchando en el mismo tema: páralo.

## El guion de la demostración

### Caso 1 · Abre (el bueno)

**Se puede hacer todo como cliente, sin tocar el panel de administración.**

1. Como **cliente**: dar de alta el vehículo y hacer una reserva que empiece
   **entre ahora y 30 minutos como mucho** en el parking 1.
2. En la misma sesión de cliente, entrar en *Control de acceso*, teclear la
   matrícula y pulsar **Registrar entrada**.
3. Resultado: «Acceso autorizado», el LED de la placa se enciende, **el servo
   abre**, y a los 5 segundos cierra solo y el LED se apaga.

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
# autoriza: reserva dentro de 10 minutos
python3 tools/prueba_cliente.py --minutos 10 --espera autoriza

# deniega: reserva dentro de 3 horas
python3 tools/prueba_cliente.py --minutos 180 --espera deniega
```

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

## Lo que puede fallar en plena demo

| Síntoma | Causa | Arreglo |
|---|---|---|
| La web autoriza y el servo no se mueve | el puente no corre | `bash tools/arranca_puente.sh arranca` |
| «Acceso autorizado» pero el broker no recibe nada | `PONT_URL` vacío en el `.env` | revisarlo y `docker compose up -d app` |
| La placa no aparece en el broker | sin WiFi, o IP cambiada | ver el log serie; rehacer el certificado si cambió la IP |
| La placa se reinicia en bucle | el servo ataca un tope y tira de corriente | soltar el tope o pasar el servo a 5 V / 2 A |
| Falla el TLS con «certificate validity starts in the future» | el reloj de la placa no se sincronizó | comprobar que el AP deja salir NTP (UDP 123) |

## Después

```bash
bash tools/arranca_puente.sh atura       # en la VM
bash Maquinas/_tools/recursos_sprint3.sh atura   # en el portátil
```
