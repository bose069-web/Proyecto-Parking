#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# arranca_ocr.sh · levanta el servicio de lectura de matrículas en la VM
#
# La página de la cámara (app/public/camara.php) manda el recorte de la webcam
# a /ocr.php, y PHP lo reenvía a este servicio. Sin él, la cámara se ve pero
# la matrícula no se lee: la aplicación responde «El servicio de lectura no
# responde» y el control de acceso manual sigue funcionando igual.
#
# USO (en la VM, sprint2-ubuntu)
#   bash tools/arranca_ocr.sh arranca
#   bash tools/arranca_ocr.sh estat
#   bash tools/arranca_ocr.sh atura
#
# Necesita en la VM: tesseract-ocr y python3-pil (Pillow).
#   sudo apt-get install -y tesseract-ocr python3-pil
#
# El token compartido con la aplicación sale de OCR_TOKEN (variable de
# entorno) o de mqtt/credencials-laboratori.txt. En el .env de la aplicación
# va el mismo valor en OCR_TOKEN.
# ---------------------------------------------------------------------------
set -uo pipefail

ARREL="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CRED="$ARREL/mqtt/credencials-laboratori.txt"
PYTHON="${OCR_PYTHON:-/usr/bin/python3}"
LOG="$ARREL/logs/ocr.log"
PUERTO="${OCR_PORT:-8098}"
PATRON='ocr/servidor_ocr.py'

# shellcheck disable=SC1090
[ -f "$CRED" ] && . "$CRED"

estat() {
    if pgrep -f "$PATRON" >/dev/null 2>&1; then
        printf 'ocr       : corriendo (pid %s)\n' "$(pgrep -f "$PATRON" | head -1)"
    else
        printf 'ocr       : PARADO\n'
    fi
    printf 'salud     : %s\n' "$(curl -s --max-time 3 "http://127.0.0.1:${PUERTO}/salud" 2>/dev/null || echo sin-respuesta)"
    if [ -f "$LOG" ]; then
        printf 'ultima    : %s\n' "$(tail -1 "$LOG")"
    fi
}

atura() {
    pkill -f "$PATRON" 2>/dev/null && echo 'ocr parado' || echo 'el ocr ya estaba parado'
}

arranca() {
    if pgrep -f "$PATRON" >/dev/null 2>&1; then
        echo 'el ocr ya estaba corriendo'
        estat
        return 0
    fi

    if [ ! -x "$PYTHON" ]; then
        echo "ERROR: no existe el intérprete $PYTHON." >&2
        return 2
    fi
    if ! "$PYTHON" -c 'import PIL' 2>/dev/null; then
        echo 'ERROR: falta Pillow. En la VM: sudo apt-get install -y python3-pil tesseract-ocr' >&2
        return 2
    fi
    if ! command -v tesseract >/dev/null 2>&1; then
        echo 'ERROR: falta tesseract. En la VM: sudo apt-get install -y tesseract-ocr python3-pil' >&2
        return 2
    fi

    if [ -z "${OCR_TOKEN:-}" ]; then
        echo 'AVISO: OCR_TOKEN vacío. La aplicación manda el token; si no coincide, dará 401.' >&2
    fi

    mkdir -p "$ARREL/logs"
    export OCR_TOKEN="${OCR_TOKEN:-}"
    nohup setsid "$PYTHON" "$ARREL/ocr/servidor_ocr.py" \
        --http-host 0.0.0.0 --http-port "$PUERTO" >> "$LOG" 2>&1 &
    sleep 2

    if pgrep -f "$PATRON" >/dev/null 2>&1; then
        echo 'ocr arrancado'
        estat
    else
        echo 'ERROR: no ha arrancado; mira las últimas líneas del log:' >&2
        tail -5 "$LOG" >&2
        return 1
    fi
}

case "${1:-arranca}" in
    estat)   estat ;;
    atura)   atura ;;
    arranca) arranca ;;
    *) echo "uso: $0 [arranca|estat|atura]" >&2; exit 2 ;;
esac
