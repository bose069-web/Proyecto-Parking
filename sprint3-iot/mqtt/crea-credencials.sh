#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# crea-credencials.sh · Certificados TLS y usuarios del broker MQTT
# Sprint 3 (IOT) de Tarraco Parkings · ASIX2 0379
#
# Hace tres cosas y se puede repetir sin miedo (es idempotente):
#   1. Crea mosquitto/certs con una CA propia y un certificado de servidor
#      con subjectAltName para localhost, tarraco-mqtt, 127.0.0.1 y la IP que
#      se pase como primer argumento.
#   2. Crea mosquitto/passwd con los tres usuarios del proyecto.
#   3. Deja los permisos en orden: passwd en 600 y la clave del servidor en 640.
#
# Uso:
#   ./crea-credencials.sh [IP] [--force]
#   ./crea-credencials.sh                 # IP por defecto 192.168.98.16
#   ./crea-credencials.sh 10.0.2.15       # IP de la VM, por ejemplo
#   ./crea-credencials.sh --force         # regenera certificados y passwd
#
# Contraseñas: salen de MQTT_PASS_APP, MQTT_PASS_BARRERA y MQTT_PASS_ADMIN.
# Si no estan, el guion las pide sin eco (read -s); si no hay terminal, las
# genera al azar y las imprime UNA vez. Nunca se escribe ningúna en claro en
# el disco: mosquitto_passwd guarda un hash PBKDF2.
# ---------------------------------------------------------------------------
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MOSQ_DIR="$BASE_DIR/mosquitto"
CERTS_DIR="$MOSQ_DIR/certs"
PASSWD_FILE="$MOSQ_DIR/passwd"
ACL_FILE="$MOSQ_DIR/acl"
IMAGE="eclipse-mosquitto:2"

IP_BROKER="${MQTT_BROKER_IP:-192.168.98.16}"
FORCE=0

for arg in "$@"; do
    case "$arg" in
        --force) FORCE=1 ;;
        -h|--help)
            awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' \
                "${BASH_SOURCE[0]}"
            exit 0
            ;;
        -*)
            echo "ERROR: opción desconocida: $arg" >&2
            exit 2
            ;;
        *)
            IP_BROKER="$arg"
            ;;
    esac
done

# --- Comprobaciones previas ------------------------------------------------

for cmd in openssl; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "ERROR: falta el programa '$cmd'. En Ubuntu: sudo apt install openssl" >&2
        exit 2
    fi
done

if [ ! -f "$ACL_FILE" ]; then
    echo "ERROR: no se encuentra $ACL_FILE. Tiene que estar versiónado en mqtt/mosquitto/acl" >&2
    exit 2
fi

mkdir -p "$CERTS_DIR"

echo "== Broker MQTT de Tarraco Parkings =="
echo "   directorio: $MOSQ_DIR"
echo "   IP del broker: $IP_BROKER"
echo

# --- 1. Certificados ------------------------------------------------------

CA_KEY="$CERTS_DIR/ca.key"
CA_CRT="$CERTS_DIR/ca.crt"
SRV_KEY="$CERTS_DIR/server.key"
SRV_CSR="$CERTS_DIR/server.csr"
SRV_CRT="$CERTS_DIR/server.crt"
EXT_FILE="$CERTS_DIR/server.ext"

SAN="DNS:localhost,DNS:tarraco-mqtt,IP:127.0.0.1,IP:$IP_BROKER"

if [ "$FORCE" -eq 1 ] || [ ! -s "$CA_CRT" ] || [ ! -s "$CA_KEY" ]; then
    echo "[1/3] Generando la CA propia (10 anos)..."
    openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 3650 \
        -keyout "$CA_KEY" -out "$CA_CRT" \
        -subj "/C=ES/O=Tarraco Parkings/OU=ASIX2 0379/CN=Tarraco Parkings CA" \
        >/dev/null 2>&1
    echo "      ca.crt y ca.key creados"
else
    echo "[1/3] La CA ya existe, no se toca (usa --force para regenerarla)"
fi

if [ "$FORCE" -eq 1 ] || [ ! -s "$SRV_CRT" ] || [ ! -s "$SRV_KEY" ]; then
    echo "      Generando el certificado del servidor con SAN=$SAN"
    printf 'subjectAltName=%s\n' "$SAN" > "$EXT_FILE"
    openssl req -newkey rsa:2048 -nodes -sha256 \
        -keyout "$SRV_KEY" -out "$SRV_CSR" \
        -subj "/C=ES/O=Tarraco Parkings/OU=ASIX2 0379/CN=tarraco-mqtt" \
        >/dev/null 2>&1
    openssl x509 -req -in "$SRV_CSR" -CA "$CA_CRT" -CAkey "$CA_KEY" \
        -CAcreateserial -out "$SRV_CRT" -days 825 -sha256 \
        -extfile "$EXT_FILE" >/dev/null 2>&1
    rm -f "$SRV_CSR"
    echo "      server.crt y server.key creados"
else
    echo "      El certificado del servidor ya existe, no se toca"
fi

# Permisos. La clave del servidor va en 640: la lee el broker (que corre como
# root dentro del contenedor) y nadie mas del sistema.
chmod 644 "$CA_CRT" "$SRV_CRT" "$EXT_FILE"
chmod 640 "$SRV_KEY" "$CA_KEY"

# --- 2. Usuarios del broker ----------------------------------------------

# Deja la contraseña del usuario en la variable global PASS_VALUE. El origen
# es la variable de entorno, o la terminal sin eco, o el azar. Cuando la
# genera, la apunta en PASSWORDS_NUEVAS para imprimirla al final una sola vez.
PASSWORDS_NUEVAS=()
PASS_VALUE=""

obten_contrasena() {
    local var="$1" usuario="$2"
    PASS_VALUE="${!var:-}"

    if [ -n "$PASS_VALUE" ]; then
        return 0
    fi

    if [ -t 0 ]; then
        local p1 p2
        read -r -s -p "Contraseña para $usuario: " p1
        echo >&2
        read -r -s -p "Repite la contraseña: " p2
        echo >&2
        if [ "$p1" != "$p2" ]; then
            echo "ERROR: las contraseñas de $usuario no coinciden." >&2
            exit 2
        fi
        if [ ${#p1} -lt 12 ]; then
            echo "ERROR: la contraseña de $usuario tiene que tener 12 caracteres o mas." >&2
            exit 2
        fi
        PASS_VALUE="$p1"
        return 0
    fi

    # Sin terminal: se genera y se avisa para que se apunte.
    PASS_VALUE="$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-20)"
    PASSWORDS_NUEVAS+=("$usuario=$PASS_VALUE")
}

# Ejecuta mosquitto_passwd: en el host si esta, dentro de un contenedor si no.
crea_usuario() {
    local usuario="$1" contrasena="$2" primero="$3"
    local flag=""
    [ "$primero" -eq 1 ] && flag="-c"

    if command -v mosquitto_passwd >/dev/null 2>&1; then
        printf '%s\n%s\n' "$contrasena" "$contrasena" \
            | mosquitto_passwd $flag "$PASSWD_FILE" "$usuario"
        return
    fi

    if ! command -v docker >/dev/null 2>&1; then
        echo "ERROR: ni mosquitto_passwd ni docker estan disponibles." >&2
        echo "       Instala mosquitto-clients en el host o ejecuta esto en la VM" >&2
        echo "       sprint2-ubuntu, que ya tiene Docker." >&2
        exit 2
    fi

    # -i para pasar la contraseña por stdin y que no quede en la lista de
    # procesos. -u root porque el passwd se crea con chmod 600.
    printf '%s\n%s\n' "$contrasena" "$contrasena" \
        | docker run --rm -i -u root \
            -v "$MOSQ_DIR:/mosquitto/config" \
            --entrypoint mosquitto_passwd \
            "$IMAGE" $flag /mosquitto/config/passwd "$usuario"
}

if [ "$FORCE" -eq 1 ] || [ ! -s "$PASSWD_FILE" ]; then
    echo "[2/3] Creando los usuarios del broker..."

    rm -f "$PASSWD_FILE"

    obten_contrasena MQTT_PASS_APP tarraco-app
    crea_usuario tarraco-app "$PASS_VALUE" 1

    obten_contrasena MQTT_PASS_BARRERA barrera-sim
    crea_usuario barrera-sim "$PASS_VALUE" 0

    obten_contrasena MQTT_PASS_ADMIN admin-lab
    crea_usuario admin-lab "$PASS_VALUE" 0

    PASS_VALUE=""
    echo "      passwd creado con 3 usuarios"
else
    echo "[2/3] El passwd ya existe con $(grep -c ':' "$PASSWD_FILE" || true) usuarios."
    echo "      No se toca para no invalidar las credenciales en uso."
    echo "      Para rehacerlo: ./crea-credencials.sh --force"
fi

chmod 600 "$PASSWD_FILE"

# --- 3. Resumen -----------------------------------------------------------

echo "[3/3] Permisos puestos: passwd 600, claves 640"
echo
echo "Certificado del servidor:"
openssl x509 -in "$SRV_CRT" -noout -subject -dates -ext subjectAltName | sed 's/^/   /'
echo

if [ "$FORCE" -eq 1 ] || [ ! -s "$PASSWD_FILE" ]; then
    echo "Usuarios: tarraco-app, barrera-sim, admin-lab"
fi

if [ ${#PASSWORDS_NUEVAS[@]} -gt 0 ]; then
    echo
    echo "########################################################################"
    echo "# CONTRASENAS GENERADAS. Apuntalas ahora: no se vuelven a mostrar y"
    echo "# no estan guardadas en claro en ningún fichero."
    echo "########################################################################"
    for par in "${PASSWORDS_NUEVAS[@]}"; do
        echo "   $par"
    done
    echo "########################################################################"
    echo
fi

echo "Siguiente paso:"
echo "   docker compose -f docker-compose.mqtt.yml up -d"
echo "   docker compose -f docker-compose.mqtt.yml logs -f mosquitto"
