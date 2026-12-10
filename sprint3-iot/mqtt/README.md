# Broker MQTT con TLS · Sprint 3 (IOT)

Mosquitto 2 en un contenedor, con usuario, contraseña, ACL y TLS. Se engancha a
la red del Sprint 2 (`tarraco-parkings_tarraco`), así que la aplicación la
alcanza como `mosquitto:8883` sin publicar nada más que lo necesario.

> **Este es el broker de verdad.** Al lado hay uno mínimo de laboratorio
> (`mini_broker.py`) para probar el protocolo en el portátil, sin Docker y sin
> red. No lo sustituye: no tiene ACL, ni persistencia, ni el TLS de Mosquitto.
> Sirve para comprobar que los mensajes van y vienen y que el cliente del ESP32
> habla MQTT 3.1.1 como toca. Los dos están explicados más abajo.

## Requisitos

- Docker y Compose en la VM `sprint2-ubuntu`. En el portátil no hay Docker, y
  el guion lo detecta y avisa.
- El stack del Sprint 2 levantado al menos una vez, para que exista la red. Si
  no existe: `docker network create tarraco-parkings_tarraco`.
- `openssl` en el host. `mosquitto_passwd` es opcional: si falta, se usa el que
  trae la imagen `eclipse-mosquitto:2`.

## Arranque en 3 pasos

```bash
cd Projecte/projecte1-26-27/sprint3-IOT/mqtt
./crea-credencials.sh 192.168.98.16          # certificados y usuarios
docker compose -f docker-compose.mqtt.yml up -d
docker compose -f docker-compose.mqtt.yml logs -f mosquitto
```

`crea-credencials.sh` pide tres contraseñas sin eco y no las guarda en claro.
Si se ejecuta sin terminal, las genera y las imprime **una sola vez**: hay que
apuntarlas entonces, porque no se pueden recuperar. Para no teclearlas:

```bash
MQTT_PASS_APP=... MQTT_PASS_BARRERA=... MQTT_PASS_ADMIN=... ./crea-credencials.sh
```

## Antes de arrancar: quién lee los ficheros

Mosquitto se baja al usuario `mosquitto` (uid **1883**) en cuanto lee la
configuración. Todo lo que abre tiene que poder leerlo ese usuario:

| Fichero | Dueño y modo | Por qué |
|---|---|---|
| `mosquitto/passwd` | `1883:1883`, `600` | lo abre mosquitto, no root |
| `mosquitto/certs/server.key` | `1883:1883`, `600` | la clave privada del servidor |
| `mosquitto/acl` | `1883:1883`, `600` | Mosquitto 3 rechaza ACL legible por todos |
| `mosquitto/certs/ca.key` | `pere:pere`, `640` | solo la usa el guion; el broker no la necesita |

`crea-credencials.sh` lo deja así solo (usa `sudo -n` para el `chown`). Si se
ejecuta sin sudo, avisa y deja los ficheros legibles: el broker arranca, pero
los hashes y la clave quedan visibles para el resto de usuarios del host.

Si aparece `Unable to open pwfile` o `Unable to load server key file`, es
exactamente esto. Arreglo a mano:

```bash
sudo chown 1883:1883 mosquitto/passwd mosquitto/acl mosquitto/certs/server.key
sudo chmod 600 mosquitto/passwd mosquitto/acl mosquitto/certs/server.key
```

## Qué monta

| Dentro del contenedor | Del host | Modo |
|---|---|---|
| `/mosquitto/config/mosquitto.conf` | `mosquitto/mosquitto.conf` | solo lectura |
| `/mosquitto/config/acl` | `mosquitto/acl` | solo lectura |
| `/mosquitto/config/passwd` | `mosquitto/passwd` (chmod 600) | solo lectura |
| `/mosquitto/config/certs` | `mosquitto/certs` | solo lectura |
| `/mosquitto/data` | volumen `tarraco-mqtt-data` | lectura y escritura |

Puertos publicados: **8883** (MQTT sobre TLS) y **9001** (WebSockets sobre TLS).
No hay 1883 en claro en ningún sitio.

## Los seis comandos de la práctica

Todos se ejecutan desde `mqtt/`. Los dos primeros son de arranque; los otros
cuatro son la prueba de seguridad que pide la fase 5 del enunciado.

```bash
# 1. Levantar el broker
docker compose -f docker-compose.mqtt.yml up -d

# 2. Ver que arranca sin errores de certificado ni de ACL
docker compose -f docker-compose.mqtt.yml logs --tail 20 mosquitto

# 3. Escuchar el estado de la barrera 1 con un usuario válido
docker compose -f docker-compose.mqtt.yml exec mosquitto \
  mosquitto_sub -h localhost -p 8883 --cafile /mosquitto/config/certs/ca.crt \
  -u admin-lab -P "$MQTT_PASS_ADMIN" -t 'tarraco/barrera/+/estado' -v

# 4. Publicar una orden de apertura desde otra terminal
docker compose -f docker-compose.mqtt.yml exec mosquitto \
  mosquitto_pub -h localhost -p 8883 --cafile /mosquitto/config/certs/ca.crt \
  -u tarraco-app -P "$MQTT_PASS_APP" -q 1 \
  -t 'tarraco/barrera/1/obre' -m '{"accion":"abrir","matricula":"1234ABC"}'

# 5. Sin credenciales tiene que fallar (Connection Refused: not authorised)
docker compose -f docker-compose.mqtt.yml exec mosquitto \
  mosquitto_sub -h localhost -p 8883 --cafile /mosquitto/config/certs/ca.crt \
  -t 'tarraco/barrera/+/estado' -C 1

# 6. Con credenciales malas también tiene que fallar
docker compose -f docker-compose.mqtt.yml exec mosquitto \
  mosquitto_sub -h localhost -p 8883 --cafile /mosquitto/config/certs/ca.crt \
  -u tarraco-app -P 'contrasena-incorrecta' -t 'tarraco/barrera/+/estado' -C 1
```

Resultado esperado: 2 y 3 funcionan, 4 publica y la terminal del 3 lo muestra,
5 y 6 terminan con `Connection Refused: not authorised` y código de salida
distinto de cero. La prueba del certificado va implícita: los comandos 5 y 6
usan `--cafile`, y sin él la conexión falla por verificación del servidor.

### La cuarta prueba, sin `--cafile`

```bash
docker compose -f docker-compose.mqtt.yml exec mosquitto \
  mosquitto_sub -h localhost -p 8883 -u admin-lab -P "$MQTT_PASS_ADMIN" \
  -t 'tarraco/barrera/+/estado' -C 1
```

Tiene que fallar: `Error: A TLS error occurred` o `certificate verify failed`.
Eso demuestra que el cliente comprueba el certificado del servidor y que el TLS
no es decorativo.

## Comprobar que la ACL hace su trabajo

`barrera-sim` no puede publicar órdenes. Esta orden tiene que ser rechazada (el
broker desconecta al cliente) o no llegar a nadie:

```bash
docker compose -f docker-compose.mqtt.yml exec mosquitto \
  mosquitto_pub -h localhost -p 8883 --cafile /mosquitto/config/certs/ca.crt \
  -u barrera-sim -P "$MQTT_PASS_BARRERA" \
  -t 'tarraco/barrera/1/obre' -m '{"accion":"abrir"}'
```

Y `tarraco-app` no puede leer las órdenes de otras barreras ni publicar estado.

## Desde otra máquina de la red

El certificado incluye la IP del broker en el `subjectAltName`, así que se
puede probar desde el portátil copiando solo `mosquitto/certs/ca.crt`:

```bash
mosquitto_sub -h 192.168.98.16 -p 8883 --cafile ca.crt \
  -u admin-lab -P '...' -t 'tarraco/barrera/+/estado' -v
```

Si la IP cambia, se regenera el certificado con la IP nueva:

```bash
./crea-credencials.sh 10.0.2.15 --force
docker compose -f docker-compose.mqtt.yml restart mosquitto
```

## Problemas conocidos

| Síntoma | Causa | Arreglo |
|---|---|---|
| `Error: Unable to open pwfile` | el `passwd` no existe o no se puede leer | volver a ejecutar `crea-credencials.sh`; el contenedor corre como root justo para leer un 600 |
| `Address already in use` en 8883 | otro mosquitto en el host | `sudo systemctl stop mosquitto` |
| `host not found` al usar `tarraco-mqtt` | el cliente no está en la red `tarraco` | usar la IP o entrar en la red del Sprint 2 |
| `not authorised` con credenciales buenas | ACL sin la línea del tema | revisar `mosquitto/acl` y reiniciar |

## Ficheros que no hay que subir

`mosquitto/certs/` y `mosquitto/passwd` los genera el guion y no forman parte
 del material de entrega. Si se pierden, se regeneran; lo único que no se puede
recuperar son las contraseñas, que hay que volver a poner.

Si algún día se versiona esta carpeta en git, los dos van al `.gitignore` antes
del primer `commit`, no después.

---

# Broker mínimo y cliente MQTT de laboratorio

Dos ficheros para cuando no hay Docker, ni red, ni Mosquitto:

- `mini_broker.py`: broker MQTT 3.1.1 en Python estándar. Acepta usuario y
  contraseña, PUBLISH QoS 0 y 1, comodines `+` y `#`, mensajes retenidos y
  PING. **No tiene ACL, ni persistencia, ni el TLS de Mosquitto.** Es un banco
  de pruebas, no el broker del proyecto.
- `mqtt_min.py`: cliente MQTT 3.1.1 escrito a mano. El mismo fichero corre en
  CPython y en MicroPython, y es el que va en el ESP32. Soporta TLS con
  verificación del certificado.

## Arrancarlo a mano

```bash
printf 'tarraco-app:app-lab\nbarrera-sim:barrera-lab\n' > /tmp/usuarios-mqtt.txt
python3 mini_broker.py --puerto 1883 --usuarios /tmp/usuarios-mqtt.txt --verboso
```

El fichero de usuarios es `usuario:contraseña`, en claro y solo para el
laboratorio. Sin `--usuarios` el broker permite anónimo; con él, rechaza a quien
no tenga credenciales. `--puerto 0` elige un puerto libre y lo imprime.

Con TLS, para probar el cliente del ESP32:

```bash
openssl req -x509 -newkey rsa:2048 -nodes -keyout /tmp/key.pem -out /tmp/cert.pem \
  -days 1 -subj /CN=localhost -addext subjectAltName=DNS:localhost
python3 mini_broker.py --puerto 8883 --usuarios /tmp/usuarios-mqtt.txt \
  --cert /tmp/cert.pem --clave /tmp/key.pem
```

El cliente del firmware conecta con `tls=True, ca="/tmp/cert.pem"` y el nombre
`localhost`. El certificado se verifica; con una CA que no toque, la conexión
falla. Eso demuestra la verificación del cliente, **no** el Mosquitto real.

## Las pruebas

```bash
python3 prueba_mini_broker.py     # 24 comprobaciones del protocolo
```

Cubre autenticación, entrega QoS 1 con PUBACK, comodines, aislamiento entre
parkings, retenidos, borrado de retenidos, PING y un paquete basura que no
tumba el broker. La prueba de integración del firmware, con TCP y TLS, está en
`../esp32/prueba_mqtt_en_pc.py` (44 comprobaciones).

### Contra el Mosquitto de la VM

```bash
# 1. La seguridad del broker: 8 comprobaciones (criterio de T04 del plan)
export MQTT_PASS_APP=... MQTT_PASS_BARRERA=... MQTT_PASS_ADMIN=...
./prueba_seguridad.sh

# 2. El contrato completo con el cliente del ESP32, por TLS: 12 comprobaciones
export MQTT_HOST=192.168.98.16 MQTT_CA=/ruta/a/ca.crt
python3 prueba_broker_real.py
```

`prueba_seguridad.sh` se ejecuta en la VM, porque usa `docker compose exec`
para hablar con el broker desde dentro. `prueba_broker_real.py` se ejecuta
desde el PC del aula y usa la IP del host (192.168.98.16:8883), que llega a la
VM por el reenvío de puertos de VirtualBox.

## Lo que este banco no prueba

- La ACL de Mosquitto. Se prueba en la VM con los seis comandos de arriba.
- El TLS de Mosquitto (versión, cifrados, cadena de certificados).
- Persistencia, sesiones duraderas, QoS 2 y will.
- Que el servo gire: eso es la placa.

Los detalles medidos el 10/12/2026 están en `../ALCANCE-SOLO-PC.md`.
