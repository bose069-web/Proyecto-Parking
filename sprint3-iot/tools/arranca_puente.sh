#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# arranca_puente.sh · levanta el puente HTTP -> MQTT en la VM
#
# El puente es el que convierte una entrada autorizada en una orden MQTT. Si no
# está corriendo, la web sigue funcionando y el servo no se mueve: la
# aplicación lo anota en su log y sigue (la barrera es una comodidad, no un
# requisito para que la reserva sea válida).
#
# Por eso conviene arrancarlo ANTES de la demo y comprobarlo con `estat`.
#
# USO
#   bash arranca_puente.sh          # arranca si no está, y dice cómo va
#   bash arranca_puente.sh estat    # solo comprueba
#   bash arranca_puente.sh atura    # lo para
#
# Se ejecuta EN LA VM (sprint2-ubuntu), no en el portátil.
# ---------------------------------------------------------------------------
set -uo pipefail

ARREL="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CRED="$ARREL/mqtt/credencials-laboratori.txt"
VENV="$ARREL/pont/.venv/bin/python"
LOG="$ARREL/logs/pont.log"
PUERTO="${HTTP_PORT:-8099}"

if [ ! -f "$CRED" ]; then
    echo "ERROR: falta $CRED (lo genera crea-credencials.sh / el despliegue)." >&2
    exit 2
fi
if [ ! -x "$VENV" ]; then
    echo "ERROR: falta el entorno de Python del puente ($VENV)." >&2
    echo "       Créalo con: cd $ARREL/pont && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
    exit 2
fi

# shellcheck disable=SC1090
. "$CRED"

estat() {
    if pgrep -f pont_barrera.py >/dev/null 2>&1; then
        printf 'puente   : corriendo (pid %s)\n' "$(pgrep -f pont_barrera.py | head -1)"
    else
        printf 'puente   : PARADO\n'
    fi
    printf 'web      : %s\n' "$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PUERTO}/salud" 2>/dev/null)"
    printf 'broker   : %s\n' "$(curl -s "http://127.0.0.1:${PUERTO}/salud" 2>/dev/null || echo sin-respuesta)"
    if [ -f "$LOG" ]; then
        printf 'ultima   : %s\n' "$(tail -1 "$LOG")"
    fi
}

atura() {
    pkill -f pont_barrera.py 2>/dev/null && echo 'puente parado' || echo 'el puente ya estaba parado'
}

arranca() {
    if pgrep -f pont_barrera.py >/dev/null 2>&1; then
        echo 'el puente ya estaba corriendo'
        return 0
    fi
    mkdir -p "$ARREL/logs"
    export MQTT_HOST="${MQTT_HOST:-127.0.0.1}"
    export MQTT_PORT="${MQTT_PORT:-8883}"
    export MQTT_CA="${MQTT_CA:-$ARREL/mqtt/mosquitto/certs/ca.crt}"
    export MQTT_USER="${MQTT_USER:-tarraco-app}"
    export MQTT_PASS="${MQTT_PASS:-$MQTT_PASS_APP}"
    export PONT_TOKEN="${PONT_TOKEN:-}"

    if [ -z "$MQTT_PASS" ]; then
        echo 'ERROR: no hay contraseña para tarraco-app (MQTT_PASS_APP en el fichero de credenciales).' >&2
        return 2
    fi
    if [ -z "$PONT_TOKEN" ]; then
        echo 'AVISO: PONT_TOKEN vacío. La aplicación manda el token; si no coincide, dará 401.' >&2
    fi

    nohup setsid "$VENV" "$ARREL/pont/pont_barrera.py" \
        --http-host 0.0.0.0 --http-port "$PUERTO" >> "$LOG" 2>&1 &
    sleep 3

    if pgrep -f pont_barrera.py >/dev/null 2>&1; then
        echo 'puente arrancado'
        estat
    else
        echo 'ERROR: no ha arrancado; mira las últimas líneas del log:' >&2
        tail -5 "$LOG" >&2
        return 1
    fi
}

case "${1:-arranca}" in
    estat)  estat ;;
    atura)  atura ;;
    arranca) arranca ;;
    *) echo "uso: $0 [arranca|estat|atura]" >&2; exit 2 ;;
esac
