# Broker MQTT con TLS · Sprint 3 (IOT)

Mosquitto 2 en un contenedor, con usuario, contraseña, ACL y TLS. Se engancha a
la red del Sprint 2 (`tarraco-parkings_tarraco`), así que la aplicación la
alcanza como `mosquitto:8883` sin publicar nada más que lo necesario.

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
