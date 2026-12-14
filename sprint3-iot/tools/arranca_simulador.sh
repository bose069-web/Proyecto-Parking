#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# arranca_simulador.sh · hace de ESP32 mientras no hay placa
#
# Sustituye a la placa en el circuito web -> aplicación -> puente -> broker ->
# barrera. Se suscribe a tarraco/barrera/<parking>/obre, mueve el servo
# simulado (0° -> 90° -> 0°), enciende el LED simulado y publica estado y
# evento. Para la demostración sin placa del 14/12/2026.
#
# USO (en la VM, sprint2-ubuntu)
#   bash tools/arranca_simulador.sh arranca
#   bash tools/arranca_simulador.sh estat
#   bash tools/arranca_simulador.sh atura
#
# Variables opcionales:
#   PARKING=1        número de parking que atiende
#   SEGUNDOS=5       tiempo que queda abierta la barrera
#   MQTT_HOST=127.0.0.1  MQTT_PORT=8883
# ---------------------------------------------------------------------------
set -uo pipefail

ARREL="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CRED="$ARREL/mqtt/credencials-laboratori.txt"
VENV="$ARREL/pont/.venv/bin/python"
LOG="$ARREL/logs/simulador.log"
PARKING="${PARKING:-1}"
SEGUNDOS="${SEGUNDOS:-5}"

if [ ! -f "$CRED" ]; then
    echo "ERROR: falta $CRED (lo genera crea-credencials.sh / el despliegue)." >&2
    exit 2
fi
if [ ! -x "$VENV" ]; then
    echo "ERROR: falta el entorno de Python del simulador ($VENV)." >&2
    exit 2
fi

estat() {
    if pgrep -f simulador_barrera.py >/dev/null 2>&1; then
        printf 'simulador : corriendo (pid %s, parking %s)\n' \
            "$(pgrep -f simulador_barrera.py | head -1)" "$PARKING"
    else
        printf 'simulador : PARADO\n'
    fi
    if [ -f "$LOG" ]; then
        printf 'ultima    : %s\n' "$(tail -1 "$LOG")"
    fi
}

atura() {
    pkill -f simulador_barrera.py 2>/dev/null \
        && echo 'simulador parado' || echo 'el simulador ya estaba parado'
}

arranca() {
    if pgrep -f simulador_barrera.py >/dev/null 2>&1; then
        echo 'el simulador ya estaba corriendo'
        estat
        return 0
    fi
    # Credenciales de laboratorio: no se escriben en ningún fichero nuevo.
    # shellcheck disable=SC1090
    . "$CRED"
    mkdir -p "$ARREL/logs"
    export MQTT_HOST="${MQTT_HOST:-127.0.0.1}"
    export MQTT_PORT="${MQTT_PORT:-8883}"
    export MQTT_CA="${MQTT_CA:-$ARREL/mqtt/mosquitto/certs/ca.crt}"
    export MQTT_USER="${MQTT_USER:-barrera-sim}"
    export MQTT_PASS="${MQTT_PASS:-$MQTT_PASS_BARRERA}"

    if [ -z "$MQTT_PASS" ]; then
        echo "ERROR: no hay contraseña para barrera-sim (MQTT_PASS_BARRERA en el fichero de credenciales)." >&2
        return 2
    fi

    nohup setsid "$VENV" "$ARREL/pont/simulador_barrera.py" \
        --parking "$PARKING" --temps-obert "$SEGUNDOS" >> "$LOG" 2>&1 &
    sleep 2
    if pgrep -f simulador_barrera.py >/dev/null 2>&1; then
        echo 'simulador arrancado'
        estat
    else
        echo 'ERROR: no ha arrancado; mira las últimas líneas del log:' >&2
        tail -8 "$LOG" >&2
        return 1
    fi
}

case "${1:-arranca}" in
    estat)   estat ;;
    atura)   atura ;;
    arranca) arranca ;;
    *) echo "uso: $0 [arranca|estat|atura]" >&2; exit 2 ;;
esac
