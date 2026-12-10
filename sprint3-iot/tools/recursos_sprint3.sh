#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# recursos_sprint3.sh · cuánta memoria se lleva el laboratorio y cómo bajarla
#
# EL PROBLEMA
# Con todo encendido, VirtualBox reserva 14 GB de RAM en un equipo de 16 GB y
# el escritorio se queda sin aire (swap al 90 %, el navegador se arrastra).
# La mayor parte no hace falta a la vez.
#
# LAS TRES MÁQUINAS
#   sprint2-ubuntu   la aplicación, el broker MQTT y el agente Wazuh (0002)
#   wazuh-srv        el gestor del SIEM
#   wazuh-cli        solo era el objetivo de la práctica PT8 del 0378.
#                    Esa práctica está terminada y entregada, y el Sprint 3 ya
#                    tiene su propio agente en sprint2-ubuntu: **sobra entera**.
#
# MODOS
#   bash recursos_sprint3.sh estat      # qué hay, cuánta RAM y dónde está
#   bash recursos_sprint3.sh minim      # solo la app (4 GB). Trabajo diario.
#   bash recursos_sprint3.sh siem       # app + gestor Wazuh (8 GB). Demos del SIEM.
#   bash recursos_sprint3.sh complet    # todo, con Grafana y Prometheus (12 GB)
#   bash recursos_sprint3.sh atura      # apaga las tres
#
# POR QUÉ SYSTEMD-RUN
# El sandbox del agente lleva NoNewPrivs: 1 y VBoxHeadless es setuid, así que
# `VBoxManage startvm` desde aquí muere con «Error -10 in SUPR3HardenedMain!»
# (TRAMPA 61). Lanzarlo con `systemd-run --user` lo saca del sandbox. Y
# `KillMode=process` es obligatorio: sin él systemd mata VBoxHeadless en cuanto
# termina VBoxManage y la VM queda `aborted` a los 0,17 s.
# ---------------------------------------------------------------------------
set -uo pipefail

APP="sprint2-ubuntu"
SIEM="wazuh-srv"
CLI="wazuh-cli"

# RAM de cada máquina en cada modo, en MB. Los números salen de lo que gasta
# cada invitado de verdad (medido el 10/12/2026), con margen:
#   app       1,6 GB usados con 8 contenedores; 3 GB con el stack de monitorización
#   wazuh-srv 2,7 GB usados con el indexer, el manager y el dashboard
#   wazuh-cli 0,5 GB: era un escritorio parado
RAM_APP=4096
RAM_SIEM=4096
RAM_CLI=2560

existe() { VBoxManage showvminfo "$1" >/dev/null 2>&1; }
encendida() { VBoxManage list runningvms 2>/dev/null | grep -q "\"$1\""; }

ram_config() {
    VBoxManage showvminfo "$1" --machinereadable 2>/dev/null \
        | awk -F= '/^memory=/{print $2}' | tr -d '"'
}

arranca() {
    local vm="$1"
    encendida "$vm" && { echo "   $vm ya estaba encendida"; return 0; }
    existe "$vm" || { echo "   AVISO: no existe la VM $vm"; return 1; }
    # El nombre de la unidad lleva la marca de tiempo: `RemainAfterExit=yes`
    # deja la unidad viva, y reutilizar el nombre hace que systemd-run falle
    # en silencio con «Unit already exists» (pasó el 10/12 con wazuh-srv).
    local unidad="vbox-$(echo "$vm" | tr -cd 'a-z0-9-')-$(date +%H%M%S)"
    if ! systemd-run --user --unit="$unidad" --collect --quiet \
            -p KillMode=process -p RemainAfterExit=yes \
            VBoxManage startvm "$vm" --type headless >/dev/null 2>&1; then
        echo "   AVISO: no se pudo lanzar $vm" >&2
        return 1
    fi
    echo "   $vm arrancando"
}

apaga() {
    local vm="$1"
    encendida "$vm" || { echo "   $vm ya estaba apagada"; return 0; }
    VBoxManage controlvm "$vm" acpipowerbutton >/dev/null 2>&1
    local i
    for i in $(seq 1 30); do
        encendida "$vm" || { echo "   $vm apagada"; return 0; }
        sleep 2
    done
    echo "   AVISO: $vm no se apaga sola; se fuerza"
    VBoxManage controlvm "$vm" poweroff >/dev/null 2>&1
}

# El tamaño se cambia con la máquina apagada: si está encendida, se apaga.
ajusta_ram() {
    local vm="$1" mb="$2"
    existe "$vm" || return 0
    [ "$(ram_config "$vm")" = "$mb" ] && { echo "   $vm ya tiene $mb MB"; return 0; }
    apaga "$vm" >/dev/null
    VBoxManage modifyvm "$vm" --memory "$mb" >/dev/null 2>&1 \
        && echo "   $vm: RAM a $mb MB"
}

espera_ssh() {
    local puerto="$1" nombre="$2" i
    for i in $(seq 1 60); do
        (echo > "/dev/tcp/127.0.0.1/$puerto") 2>/dev/null && return 0
        sleep 2
    done
    echo "   AVISO: SSH de $nombre (puerto $puerto) no responde" >&2
    return 1
}

# Los contenedores de monitorización son del Sprint 2 (Grafana, Prometheus,
# cadvisor y node-exporter). Con ellos, el invitado usa 3 GB; sin ellos, 1,6.
# La clave puede estar en el SSD (Maquinas/_keys) o ya copiada en ~/.ssh, que
# es lo normal cuando trabajas desde casa. Se prueban las dos.
clave_lab() {
    local candidatas=(
        "$(dirname "${BASH_SOURCE[0]}")/../_keys/id_ed25519_lab"
        "$HOME/.ssh/id_ed25519_lab_ssd"
        "$HOME/.ssh/id_ed25519_lab"
    )
    local c
    for c in "${candidatas[@]}"; do
        [ -r "$c" ] && { printf '%s' "$c"; return 0; }
    done
    return 1
}

monitor() {
    local accion="$1"
    (echo > /dev/tcp/127.0.0.1/2222) 2>/dev/null || return 0
    local origen clave="/tmp/id_ed25519_lab_$$"
    origen="$(clave_lab)" || return 0
    cp "$origen" "$clave" && chmod 600 "$clave" || return 0
    ssh -q -i "$clave" -p 2222 -o StrictHostKeyChecking=no \
        -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 -o BatchMode=yes \
        pere@127.0.0.1 \
        "cd /opt/tarraco-parkings && sudo docker compose -f docker-compose.monitor.yml $accion >/dev/null 2>&1" \
        && echo "   monitorización: $accion"
    shred -u "$clave" 2>/dev/null || rm -f "$clave"
}

estat() {
    local total libre configurado=0 vm m
    total=$(awk '/^MemTotal:/{printf "%d", $2/1024}' /proc/meminfo)
    libre=$(awk '/^MemAvailable:/{printf "%d", $2/1024}' /proc/meminfo)

    echo "Equipo: ${total} MB · disponibles ahora: ${libre} MB"
    echo
    printf '%-18s %-10s %-10s %s\n' "MÁQUINA" "ESTADO" "RAM" "PARA QUÉ"
    printf '%-18s %-10s %-10s %s\n' "------------------" "----------" "----------" "-----------------------------"
    for vm in "$APP" "$SIEM" "$CLI"; do
        existe "$vm" || continue
        m=$(ram_config "$vm")
        if encendida "$vm"; then
            configurado=$((configurado + m))
            case "$vm" in
                "$APP")  papel="aplicación, MQTT y agente Wazuh" ;;
                "$SIEM") papel="gestor del SIEM" ;;
                *)       papel="práctica PT8 (ya entregada)" ;;
            esac
            printf '%-18s %-10s %-10s %s\n' "$vm" "encendida" "${m} MB" "$papel"
        else
            printf '%-18s %-10s %-10s %s\n' "$vm" "apagada" "${m} MB" "-"
        fi
    done
    echo
    echo "Reservado por VirtualBox: ${configurado} MB"
    if [ "$configurado" -gt 0 ]; then
        echo "Queda para el escritorio: $((total - configurado)) MB (antes de contar caché)"
    fi
}

modo() {
    case "$1" in
        minim)
            echo "== Modo mínimo: solo la aplicación (${RAM_APP} MB) =="
            ajusta_ram "$SIEM" "$RAM_SIEM"
            apaga "$SIEM"
            apaga "$CLI"
            ajusta_ram "$APP" "$RAM_APP"
            arranca "$APP"
            espera_ssh 2222 "$APP" && monitor stop
            ;;
        siem)
            echo "== Modo SIEM: aplicación + gestor Wazuh ($((RAM_APP + RAM_SIEM)) MB) =="
            apaga "$CLI"
            ajusta_ram "$APP" "$RAM_APP"
            ajusta_ram "$SIEM" "$RAM_SIEM"
            arranca "$APP"
            arranca "$SIEM"
            espera_ssh 2222 "$APP" && monitor stop
            espera_ssh 2255 "$SIEM"
            ;;
        complet)
            echo "== Modo completo: todo ($((RAM_APP + RAM_SIEM + RAM_CLI)) MB) =="
            ajusta_ram "$APP" "$RAM_APP"
            ajusta_ram "$SIEM" "$RAM_SIEM"
            ajusta_ram "$CLI" "$RAM_CLI"
            arranca "$APP"
            arranca "$SIEM"
            arranca "$CLI"
            espera_ssh 2222 "$APP" && monitor up
            ;;
        atura)
            echo "== Apagando el laboratorio =="
            apaga "$CLI"
            apaga "$SIEM"
            apaga "$APP"
            ;;
        *)
            echo "Uso: $0 {estat|minim|siem|complet|atura}" >&2
            exit 64
            ;;
    esac
    echo
    estat
}

case "${1:-estat}" in
    estat)   estat ;;
    minim|siem|complet|atura) modo "$1" ;;
    *)       echo "Uso: $0 {estat|minim|siem|complet|atura}" >&2; exit 64 ;;
esac
