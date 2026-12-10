#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# despliega_siem.sh · pone el SIEM de Tarraco en el gestor Wazuh
#
# Copia los decoders y las reglas del repositorio al gestor y lo reinicia. Es
# idempotente: se puede lanzar tantas veces como haga falta.
#
#   bash despliega_siem.sh              # al gestor por defecto (10.10.8.10)
#   SIEM_HOST=otro bash despliega_siem.sh
#
# ANTES DE LANZARLO
#   1. El gestor Wazuh tiene que estar encendido y accesible por SSH.
#   2. El agente de la aplicación (sprint2-ubuntu) tiene que estar dado de
#      alta en el gestor: es el que manda los eventos.
#   3. La aplicación tiene que escribir en /opt/tarraco-parkings/logs/
#      seguridad.log; eso lo hace el código del Sprint 3.
#
# QUÉ DEJA HECHO
#   /var/ossec/etc/decoders/tarraco_decoders.xml
#   /var/ossec/etc/rules/tarraco_rules.xml
#
# Y comprueba con wazuh-logtest que una línea de ejemplo se decodifica y
# dispara la regla que toca.
# ---------------------------------------------------------------------------
set -uo pipefail

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIEM_HOST="${SIEM_HOST:-10.10.8.10}"
SIEM_USER="${SIEM_USER:-pere}"
CLAVE="${SIEM_SSH_KEY:-$HOME/.ssh/id_ed25519_lab_ssd}"

SSH=(ssh -q -i "$CLAVE" -o IdentitiesOnly=yes -o StrictHostKeyChecking=no
     -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10 -o BatchMode=yes
     "$SIEM_USER@$SIEM_HOST")

morir() { echo "ERROR: $*" >&2; exit 1; }

[ -r "$CLAVE" ] || morir "no se puede leer la clave $CLAVE"
[ -r "$AQUI/decoders/tarraco_decoders.xml" ] || morir "falta decoders/tarraco_decoders.xml"
[ -r "$AQUI/rules/tarraco_rules.xml" ] || morir "falta rules/tarraco_rules.xml"

echo "== Gestor: $SIEM_HOST =="

"${SSH[@]}" 'sudo mkdir -p /var/ossec/etc/decoders /var/ossec/etc/rules' \
    || morir "no se puede entrar en el gestor"

"${SSH[@]}" 'sudo tee /var/ossec/etc/decoders/tarraco_decoders.xml >/dev/null' \
    < "$AQUI/decoders/tarraco_decoders.xml" || morir "no se pudo copiar el decoder"
echo "   decoder copiado"

"${SSH[@]}" 'sudo tee /var/ossec/etc/rules/tarraco_rules.xml >/dev/null' \
    < "$AQUI/rules/tarraco_rules.xml" || morir "no se pudo copiar las reglas"
echo "   reglas copiadas"

echo "   reiniciando el gestor (tarda unos 15 s)"
"${SSH[@]}" 'sudo /var/ossec/bin/wazuh-control restart >/dev/null 2>&1; sleep 15'

# Los errores de configuración de Wazuh son silenciosos: el servicio arranca
# igual y las reglas nuevas simplemente no existen. Por eso se miran.
errores="$("${SSH[@]}" 'sudo grep -iE "ERROR|CRITICAL" /var/ossec/logs/ossec.log | tail -3')"
if [ -n "$errores" ]; then
    echo "   AVISO: el log del gestor tiene errores recientes:" >&2
    echo "$errores" | sed 's/^/     /' >&2
fi

echo "   comprobando la decodificación con una línea de ejemplo"
resultado="$("${SSH[@]}" 'sudo bash -c "printf \"%s\n\" \"TARRACO-SEC evento=login_fallido email=admin@tarraco.local ip=10.10.8.20 ruta=/login.php motivo=contrasena\" | /var/ossec/bin/wazuh-logtest" 2>&1')"

if echo "$resultado" | grep -q "id: '100101'"; then
    echo "   OK: la línea se decodifica y dispara la regla 100101"
else
    echo "$resultado" | tail -20 | sed 's/^/     /' >&2
    morir "la línea de ejemplo no dispara la regla 100101"
fi

echo
echo "Listo. Para ver las alertas en el gestor:"
echo "  sudo grep 'Tarraco:' /var/ossec/logs/alerts/alerts.log | tail"
