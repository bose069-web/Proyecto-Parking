#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# prueba_seguridad.sh · criterio de aceptación de la tarea T04 del plan
#
# Comprueba, contra el broker de verdad (Mosquitto con TLS, usuarios y ACL),
# las cinco cosas que pide la fase 5 del enunciado. No dice "parece que va":
# cada prueba tiene que dar el resultado esperado y el guion termina con el
# número de fallos.
#
#   1. Sin credenciales no se entra.
#   2. Con contraseña mala tampoco.
#   3. Sin la CA no se valida el servidor y la conexión falla.
#   4. Con credenciales y CA, un mensaje va y vuelve (QoS 1).
#   5. La ACL hace su trabajo: `barrera-sim` no puede publicar órdenes y
#      `tarraco-app` no puede inventarse estados.
#
# USO (en la VM, desde la carpeta mqtt/):
#   export MQTT_PASS_APP=... MQTT_PASS_BARRERA=... MQTT_PASS_ADMIN=...
#   ./prueba_seguridad.sh
#
# Sale con 0 si todo se comporta como debe y con 1 si algo falla.
# ---------------------------------------------------------------------------
set -uo pipefail

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE=(docker compose -f "$AQUI/docker-compose.mqtt.yml")
SERVICIO=mosquitto
CA=/mosquitto/config/certs/ca.crt

fallos=0
pruebas=0

rojo()  { printf '\033[31m%s\033[0m\n' "$*"; }
verde() { printf '\033[32m%s\033[0m\n' "$*"; }

# mosquitto_sub y mosquitto_pub no usan 0/1: devuelven el codigo de error de
# libmosquitto (5 credenciales, 14 error de sistema, 27 tiempo agotado...).
# Por eso se comprueba el significado, no el numero: cero = fue bien, distinto
# de cero = fallo o tiempo agotado.
espera_exito() {
    local nombre="$1" codigo="$2"
    pruebas=$((pruebas + 1))
    if [ "$codigo" -eq 0 ]; then
        verde "  ok     $nombre (codigo 0)"
    else
        rojo   "  FALLO  $nombre (se esperaba exito y salio $codigo)"
        fallos=$((fallos + 1))
    fi
}

espera_fallo() {
    local nombre="$1" codigo="$2"
    pruebas=$((pruebas + 1))
    if [ "$codigo" -ne 0 ]; then
        verde "  ok     $nombre (rechazado, codigo $codigo)"
    else
        rojo   "  FALLO  $nombre (se esperaba rechazo y salio 0)"
        fallos=$((fallos + 1))
    fi
}

# Envuelve las herramientas del broker dentro del contenedor.
pub() {
    "${COMPOSE[@]}" exec -T "$SERVICIO" mosquitto_pub "$@" >/dev/null 2>&1
    echo $?
}

sub() {
    "${COMPOSE[@]}" exec -T "$SERVICIO" mosquitto_sub "$@" >/dev/null 2>&1
    echo $?
}

# Escucha un tema con admin-lab durante N segundos y devuelve 0 si recibió algo.
escucha_y_dime() {
    local tema="$1" segundos="$2"
    "${COMPOSE[@]}" exec -T "$SERVICIO" \
        mosquitto_sub -h localhost -p 8883 --cafile "$CA" \
        -u admin-lab -P "${MQTT_PASS_ADMIN:?falta MQTT_PASS_ADMIN}" \
        -t "$tema" -C 1 -W "$segundos" >/dev/null 2>&1
    echo $?
}

: "${MQTT_PASS_APP:?falta MQTT_PASS_APP}"
: "${MQTT_PASS_BARRERA:?falta MQTT_PASS_BARRERA}"
: "${MQTT_PASS_ADMIN:?falta MQTT_PASS_ADMIN}"

echo "== 1. Sin credenciales =="
espera_fallo "sin usuario no se entra" \
    "$(sub -h localhost -p 8883 --cafile "$CA" -t 'tarraco/barrera/+/estado' -C 1 -W 5)"

echo "== 2. Contraseña incorrecta =="
espera_fallo "con contraseña mala no se entra" \
    "$(sub -h localhost -p 8883 --cafile "$CA" -u tarraco-app -P 'no-es-la-buena' \
        -t 'tarraco/barrera/+/estado' -C 1 -W 5)"

echo "== 3. Sin la CA no se valida el servidor =="
espera_fallo "sin --cafile el TLS falla" \
    "$(sub -h localhost -p 8883 -u admin-lab -P "$MQTT_PASS_ADMIN" \
        -t 'tarraco/barrera/+/estado' -C 1 -W 5)"

echo "== 4. Con credenciales y CA, el mensaje va y vuelve =="
# Quien publica el estado es barrera-sim y quien lo lee es tarraco-app: es lo
# que dice la ACL. Al revés el broker lo deniega, y eso se prueba en el 5.
( "${COMPOSE[@]}" exec -T "$SERVICIO" \
    mosquitto_sub -h localhost -p 8883 --cafile "$CA" \
      -u tarraco-app -P "$MQTT_PASS_APP" \
      -t 'tarraco/barrera/1/estado' -C 1 -W 12 >/dev/null 2>&1; echo $? > "/tmp/sub4.$$" ) &
hilo=$!
sleep 3
espera_exito "barrera-sim publica el estado" \
    "$(pub -h localhost -p 8883 --cafile "$CA" -u barrera-sim -P "$MQTT_PASS_BARRERA" \
        -q 1 -t 'tarraco/barrera/1/estado' -m '{"estado":"cerrada"}')"
wait "$hilo"
espera_exito "tarraco-app lo recibe" "$(cat "/tmp/sub4.$$" 2>/dev/null || echo 1)"
rm -f "/tmp/sub4.$$"

echo "== 5. La ACL =="
# barrera-sim NO puede publicar órdenes: el broker lo rechaza y el mensaje no
# llega a quien escucha.
( escucha_y_dime 'tarraco/barrera/1/obre' 6 > "/tmp/acl1.$$" ) &
hilo=$!
sleep 3
pub -h localhost -p 8883 --cafile "$CA" -u barrera-sim -P "$MQTT_PASS_BARRERA" \
    -q 1 -t 'tarraco/barrera/1/obre' -m '{"accion":"abrir","matricula":"9999ZZZ"}' >/dev/null
wait "$hilo"
espera_fallo "barrera-sim no puede publicar órdenes" "$(cat "/tmp/acl1.$$")"
rm -f "/tmp/acl1.$$"

# tarraco-app NO puede inventarse el estado de una barrera.
( escucha_y_dime 'tarraco/barrera/9/estado' 6 > "/tmp/acl2.$$" ) &
hilo=$!
sleep 3
pub -h localhost -p 8883 --cafile "$CA" -u tarraco-app -P "$MQTT_PASS_APP" \
    -q 1 -t 'tarraco/barrera/9/estado' -m '{"estado":"abierta"}' >/dev/null
wait "$hilo"
espera_fallo "tarraco-app no puede publicar estado" "$(cat "/tmp/acl2.$$")"
rm -f "/tmp/acl2.$$"

# Y la orden que sí manda tarraco-app tiene que llegar.
( escucha_y_dime 'tarraco/barrera/1/obre' 10 > "/tmp/acl3.$$" ) &
hilo=$!
sleep 3
pub -h localhost -p 8883 --cafile "$CA" -u tarraco-app -P "$MQTT_PASS_APP" \
    -q 1 -t 'tarraco/barrera/1/obre' -m '{"accion":"abrir","matricula":"4821KJM"}' >/dev/null
wait "$hilo"
espera_exito "tarraco-app sí puede publicar órdenes" "$(cat "/tmp/acl3.$$")"
rm -f "/tmp/acl3.$$"

echo
if [ "$fallos" -eq 0 ]; then
    verde "Todas las pruebas de seguridad han pasado ($pruebas/$pruebas)."
    exit 0
fi
rojo "$fallos de $pruebas pruebas han fallado."
exit 1
