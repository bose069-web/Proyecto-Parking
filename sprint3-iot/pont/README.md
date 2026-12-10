# Puente y simulador de barrera · Sprint 3 (IOT)

Dos programas de Python 3 que sustituyen a la aplicación, al ESP32 o a los dos,
según lo que falte:

- `pont_barrera.py`: recibe una orden por HTTP y la publica en MQTT. Es lo que
  llamará `AccessControl::entrada()` cuando la entrada esté autorizada.
- `simulador_barrera.py`: se suscribe a las órdenes y hace de barrera, con
  secuencia de servo y LED en la consola. Hace el papel del ESP32.

Los dos hablan con el broker del apartado `../mqtt`, con TLS y credenciales.
Solo necesitan `paho-mqtt`; el resto es biblioteca estándar.

## Instalación en la VM

Se instala en la VM Ubuntu, no en el portátil:

```bash
cd Projecte/projecte1-26-27/sprint3-IOT/pont
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

A partir de ahí, el intérprete es `.venv/bin/python3`. Si se prefiere no crear
un entorno virtual, `pip install --user -r requirements.txt` también vale.

## Variables de entorno

Las dos órdenes leen la misma configuración:

| Variable | Por defecto | Para qué |
|---|---|---|
| `MQTT_HOST` | `localhost` | host del broker |
| `MQTT_PORT` | `8883` | MQTT sobre TLS |
| `MQTT_CA` | `../mqtt/mosquitto/certs/ca.crt` | CA para verificar el servidor |
| `MQTT_USER` | `tarraco-app` en el puente, `barrera-sim` en el simulador | usuario |
| `MQTT_PASS` | vacío | contraseña, obligatoria |

Se pueden exportar en la sesión o pasar delante de la orden. No se escriben en
ningún fichero:

```bash
export MQTT_HOST=localhost
export MQTT_PASS='la que apuntaste al crear el broker'
```

## Arrancar el simulador

Tiene que estar levantado antes de lanzar órdenes. Escucha el parking 1 y deja
la barrera abierta 5 segundos:

```bash
python3 simulador_barrera.py --parking 1 --temps-obert 5
```

Salida esperada al recibir una orden:

```
2026-12-09T17:20:11+00:00 Conectado a localhost:8883 como barrera-sim
2026-12-09T17:20:11+00:00 Escuchando en tarraco/barrera/1/obre
2026-12-09T17:20:31+00:00 Orden recibida para el parking 1: matrícula 1234ABC
2026-12-09T17:20:31+00:00 [SERVO] 0° -> 90°  (abriendo)
2026-12-09T17:20:31+00:00 [LED]   encendido
2026-12-09T17:20:32+00:00 [ESTADO] abierta durante 5 s
2026-12-09T17:20:38+00:00 [SERVO] 90° -> 0°  (cerrando)
2026-12-09T17:20:38+00:00 [LED]   apagado
```

Sin `--parking` se suscribe a `tarraco/barrera/+/obre` y atiende todos los
parkings, sacando el número del tema que llega.

## Arrancar el puente

En otras dos terminales, con el simulador ya escuchando:

```bash
# terminal 2: el puente
python3 pont_barrera.py
# Servidor HTTP escuchando en http://127.0.0.1:8099
```

```bash
# terminal 3: el circuito entero, con curl
curl -s -X POST http://127.0.0.1:8099/obre \
  -H 'Content-Type: application/json' \
  -d '{"parking": 1, "matricula": "1234ABC"}'
```

La respuesta es un 200 con la orden publicada:

```json
{
  "ok": true,
  "publicado": {
    "ok": true,
    "tema": "tarraco/barrera/1/obre",
    "qos": 1,
    "orden": {
      "accion": "abrir",
      "matricula": "1234ABC",
      "ts": "2026-12-09T17:20:31+00:00"
    }
  }
}
```

Y en la terminal del simulador aparece la secuencia del servo.

Sin el servidor HTTP, el modo CLI hace lo mismo en un paso:

```bash
python3 pont_barrera.py --obre 1 1234ABC
```

## Pruebas de error

| Petición | Respuesta esperada |
|---|---|
| `curl -X POST .../obre -d '{"parking":1}'` | 400, falta `matricula` |
| `curl -X POST .../obre -d '{"matricula":"1234ABC"}'` | 400, falta `parking` |
| `curl -X POST .../obre -d 'no es json'` | 400, JSON no válido |
| `curl -X POST .../obre -d '{"parking":0,"matricula":"X"}'` | 400, parking no positivo |
| `curl .../salud` con el broker caído | 200 con `{"ok": false, "mqtt": "desconectado"}` |
| `curl -X POST .../obre` con el broker caído | 503 y el motivo en el cuerpo |

```bash
curl -s -X POST http://127.0.0.1:8099/obre -d '{"parking":1}' -w '\n%{http_code}\n'
curl -s http://127.0.0.1:8099/salud -w '\n%{http_code}\n'
```

## Lo que falta para que lo llame la aplicación

El puente escucha en `127.0.0.1`, así que solo lo alcanza la propia VM. Para
que lo llame el contenedor `tarraco-app` hay dos caminos, y ninguno está
decidido todavía:

1. Publicar el puerto del host y llamar desde PHP a
   `http://host.docker.internal:8099/obre` (en Linux exige
   `extra_hosts: ["host.docker.internal:host-gateway"]`).
2. Meter el puente dentro de la red `tarraco-parkings_tarraco` y llamarlo por
   su nombre de contenedor.

El apartado 8 de `../docs/DOCUMENTACION-TECNICA.md` deja el gancho de PHP
preparado, y la decisión marcada como pendiente.

---

# Circuito completo sin hardware: `circuito_local.py`

Hace el recorrido de la demostración entera en este PC:

```
foto -> OCR -> ¿ha pagado? -> orden MQTT QoS 1 -> broker
     -> firmware del ESP32 bajo MicroPython -> servo 90° (PWM falso)
     -> estado "abierta" -> cierre automático -> estado "cerrada"
```

No sustituye al puente ni al simulador: es la forma de enseñar el circuito
cuando no hay VM, ni Docker, ni placas. La comprobación de pago es una lista en
memoria; en el despliegue la hace `AccessControl` contra MariaDB, y publica
`pont_barrera.py` con paho y TLS. El tema y el JSON son los mismos.

```bash
python3 circuito_local.py
python3 circuito_local.py --imagen /ruta/foto.jpg
python3 circuito_local.py --matricula 1234BBB     # sin OCR
python3 circuito_local.py --matricula 0000ZZZ     # caso denegado
```

Salida del caso bueno (medida el 10/12/2026):

```
[  0.1 s] OCR: 4821KJM
[  0.1 s] PAGO: SÍ. La aplicación autoriza la apertura.
[  0.1 s] broker MQTT en 127.0.0.1:34947 (usuario y contraseña)
[  0.2 s] estado recibido: ABIERTA (matrícula 4821KJM)
[  1.8 s] estado recibido: CERRADA (cierre automático)
RESULTADO: CIRCUITO COMPLETO.
```

Si la matrícula no está en la lista de pagadas, imprime `DENEGADO
correctamente` y no publica ninguna orden.

**Lo que no demuestra:** el giro real del servo, la captura con cámara en vivo,
Mosquitto, la ACL ni la integración con PHP. Eso está en `../ALCANCE-SOLO-PC.md`
y en la guía `../esp32/LEEME-PLACA.md`.
