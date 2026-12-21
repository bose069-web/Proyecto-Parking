#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# plug_and_play.sh · deja el Sprint 3 listo y sube la placa cuando aparece
#
# En el portátil, con el ESP32 y el servo conectados por USB:
#
#   1. Arranca la VM sprint2-ubuntu si está apagada y levanta el stack
#      (app, db, mqtt), el puente (8099) y el OCR (8098). Para el simulador.
#   2. Arranca el respondedor mDNS (tarraco-mqtt.local -> IP del portátil).
#   3. Espera a que aparezca /dev/ttyUSB0 (la placa).
#   4. Sube el paquete de la placa con mpremote y la reinicia.
#   5. Lee la consola hasta ver "[MQTT] estado publicado: cerrada" y
#      comprueba que el estado retenido dice "barrera": "esp32".
#   6. Lanza tools/prueba_cliente.py --comproba-barrera (entrada y salida,
#      dos órdenes al servo).
#
# USO (desde sprint3-IOT):
#   bash tools/plug_and_play.sh               # todo
#   bash tools/plug_and_play.sh --solo-prueba # no sube nada; estado + prueba
#   bash tools/plug_and_play.sh --sin-prueba  # todo menos la prueba cliente
#   bash tools/plug_and_play.sh --estado      # solo dice cómo está cada pieza
#
# OPCIONES
#   --puerto RUTA        /dev/ttyUSB0
#   --espera SEGUNDOS    espera máxima a que aparezca la placa (600)
#   --escucha SEGUNDOS   lectura máxima de la consola tras el reset (120)
#   --paquete DIR        paquete de la placa
#                        (por defecto Maquinas/_work/sprint3-placa/actualizacion-20261221)
# ---------------------------------------------------------------------------
set -uo pipefail

ARREL="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOT="$(cd "$ARREL/../../.." && pwd)"
MAQUINAS="$ROOT/Maquinas"
VM="sprint2-ubuntu"
PUERTO="${PUERTO:-/dev/ttyUSB0}"
ESPERA="${ESPERA:-600}"
ESCUCHA="${ESCUCHA:-120}"
PAQUETE="${PAQUETE:-$MAQUINAS/_work/sprint3-placa/actualizacion-20261221}"
LLAVE="$HOME/.ssh/id_ed25519_lab_ssd"
FICHEROS="barrera.py boot.py ca.crt cliente_barrera.py config.py mqtt_min.py prueba_led.py prueba_servo.py main.py"

modo="todo"
while [ $# -gt 0 ]; do
    case "$1" in
        --solo-prueba) modo="prueba" ;;
        --sin-prueba)  modo="sin-prueba" ;;
        --estado)      modo="estado" ;;
        --puerto)      PUERTO="${2:-}"; shift ;;
        --espera)      ESPERA="${2:-}"; shift ;;
        --escucha)     ESCUCHA="${2:-}"; shift ;;
        --paquete)     PAQUETE="${2:-}"; shift ;;
        -h|--help)     sed -n '2,29p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Opción no conocida: $1 (usa --help)" >&2; exit 2 ;;
    esac
    shift
done

paso()  { printf '\n== %s ==\n' "$*"; }
aviso() { printf '   %s\n' "$*"; }
fallo() { printf '   ERROR: %s\n' "$*" >&2; }

# ---------------------------------------------------------------------------
# La VM está en modo puente (misma LAN que el portátil y la placa): tiene su
# propia IP 192.168.98.x y se entra por el puerto 22, sin NAT. La IP se toma de
# la variable VM_IP, del fichero Maquinas/_work/sprint3-placa/vm-ip.txt o de la
# tabla ARP del portátil (por la MAC de la VM).
MAC_VM="08:00:27:37:dc:80"
VM_IP="${VM_IP:-}"

detecta_vm_ip() {
    [ -n "$VM_IP" ] && return 0
    local f="$MAQUINAS/_work/sprint3-placa/vm-ip.txt"
    [ -r "$f" ] && VM_IP="$(tr -d ' \r\n' < "$f")"
    if [ -z "$VM_IP" ] && command -v ip >/dev/null 2>&1; then
        VM_IP="$(ip neigh 2>/dev/null | grep -i "$MAC_VM" | awk '{print $1}' | head -1)"
    fi
    [ -n "$VM_IP" ]
}

ssh_vm() {
    ssh -q -o IdentitiesOnly=yes -o StrictHostKeyChecking=no \
        -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 \
        -i "$LLAVE" -p 22 "pere@$VM_IP" "$@"
}

vm_encendida() {
    VBoxManage list runningvms 2>/dev/null | grep -q "\"$VM\""
}

espera_ssh() {
    local i
    for i in $(seq 1 90); do
        (echo > /dev/tcp/"$VM_IP"/22) 2>/dev/null && return 0
        sleep 2
    done
    return 1
}

prepara_llave() {
    if [ ! -r "$LLAVE" ] && [ -r "$MAQUINAS/_keys/id_ed25519_lab" ]; then
        mkdir -p "$HOME/.ssh"
        cp "$MAQUINAS/_keys/id_ed25519_lab" "$LLAVE"
        chmod 600 "$LLAVE"
        aviso "copia de la clave en $LLAVE"
    fi
}

servicios() {
    paso "1. VM y servicios del Sprint 3"
    prepara_llave
    if ! vm_encendida; then
        aviso "$VM está apagada; se arranca"
        if ! systemd-run --user --unit="vbox-sprint2-$(date +%H%M%S)" --collect --quiet \
                -p KillMode=process -p RemainAfterExit=yes \
                VBoxManage startvm "$VM" --type headless >/dev/null 2>&1; then
            VBoxManage startvm "$VM" --type headless >/dev/null 2>&1 || true
        fi
    else
        aviso "$VM ya estaba encendida"
    fi
    if ! detecta_vm_ip; then
        fallo "no se encuentra la IP de la VM en la LAN (modo puente). Ponla en Maquinas/_work/sprint3-placa/vm-ip.txt o en la variable VM_IP."
        return 1
    fi
    aviso "VM en puente: $VM_IP (SSH puerto 22)"
    if ! espera_ssh; then
        fallo "el SSH de $VM ($VM_IP:22) no responde; ¿arrancó la VM?"
        return 1
    fi
    ssh_vm 'cd /opt/tarraco-parkings && sudo docker compose up -d >/dev/null 2>&1; cd sprint3-iot/mqtt && sudo docker compose -f docker-compose.mqtt.yml up -d >/dev/null 2>&1' || true
    ssh_vm 'cd /opt/tarraco-parkings/sprint3-iot && bash tools/arranca_simulador.sh atura >/dev/null 2>&1; bash tools/arranca_puente.sh arranca 2>&1 | tail -4; echo; bash tools/arranca_ocr.sh arranca 2>&1 | tail -3'
    local salud
    salud="$(ssh_vm 'cd /opt/tarraco-parkings/sprint3-iot && bash tools/arranca_puente.sh estat' 2>&1)"
    echo "$salud" | sed 's/^/   /'
    if ! echo "$salud" | grep -q 'conectado'; then
        fallo "el puente no está conectado al broker"
        return 1
    fi
    if ! curl -sk -o /dev/null -w '%{http_code}' "https://$VM_IP/login.php" 2>/dev/null | grep -q '200'; then
        fallo "la aplicación no responde en https://$VM_IP"
        return 1
    fi
    aviso "web https://$VM_IP: 200"
    return 0
}

mdns() {
    paso "2. Respondedor mDNS del broker (tarraco-mqtt.local -> $VM_IP)"
    detecta_vm_ip || { fallo "sin IP de la VM no se puede contestar el mDNS"; return 1; }
    local ip
    ip="$(cd "$ARREL" && python3 tools/descubre_broker.py --probar 2>&1)"
    if ! echo "$ip" | grep -q "$VM_IP"; then
        # O no está corriendo, o contesta otra IP (la del portátil, de cuando
        # había NAT). Se para y se arranca apuntando a la VM en puente.
        pkill -f 'tools/descubre_broker.py' 2>/dev/null && sleep 0.5
        local log="$MAQUINAS/_work/sprint3-placa/descubre_broker.log"
        mkdir -p "$(dirname "$log")"
        (cd "$ARREL" && setsid nohup python3 -u tools/descubre_broker.py --ip "$VM_IP" >> "$log" 2>&1 &)
        sleep 1.2
        ip="$(cd "$ARREL" && python3 tools/descubre_broker.py --probar 2>&1)"
        aviso "arrancado con --ip $VM_IP (log: $log)"
    else
        aviso "ya estaba corriendo y contesta $VM_IP"
    fi
    echo "   $ip"
    if ! echo "$ip" | grep -q "$VM_IP"; then
        fallo "el respondedor mDNS no contesta con la IP de la VM ($VM_IP)"
        return 1
    fi
    return 0
}

ntp() {
    paso "2b. Hora para la placa (servidor NTP en el portátil, UDP 123)"
    # Sin hora la placa se queda en el año 2000 y el handshake TLS con el
    # broker no termina: el certificado es de 2026. En `dlink` no hay otro
    # NTP al que llegar, así que la hora la da este portátil. El firmware
    # pregunta primero a la IP del broker (servidores_ntp en cliente_barrera).
    if ! pgrep -f 'tools/servidor_ntp.py' >/dev/null 2>&1; then
        local log="$MAQUINAS/_work/sprint3-placa/servidor_ntp.log"
        mkdir -p "$(dirname "$log")"
        if ! sudo -n true 2>/dev/null; then
            aviso "sin sudo no se puede abrir el puerto 123; la placa usará NTP_HOSTS (pool.ntp.org)"
            return 0
        fi
        if command -v ufw >/dev/null 2>&1 && sudo -n ufw status 2>/dev/null | grep -q 'Status: active'; then
            sudo -n ufw allow 123/udp >/dev/null 2>&1 && aviso "ufw: 123/udp abierto"
        fi
        (cd "$ARREL" && sudo -n setsid nohup python3 -u tools/servidor_ntp.py >> "$log" 2>&1 &)
        sleep 1
        aviso "arrancado (log: $log)"
    else
        aviso "ya estaba corriendo"
    fi
    local hora
    hora="$(python3 - <<'PY'
import socket, struct, time
q = bytearray(48); q[0] = 0x1B
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(2)
try:
    s.sendto(q, ("127.0.0.1", 123)); m = s.recv(48)
    print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(struct.unpack("!I", m[40:44])[0] - 2208988800)))
except OSError as exc:
    print("sin respuesta:", exc)
PY
)"
    echo "   $hora"
    if ! echo "$hora" | grep -q '^20[2-9][0-9]-'; then
        fallo "el servidor NTP no contesta (¿otro programa en el puerto 123?)"
        return 1
    fi
    return 0
}

estado_broker() {
    ssh_vm 'cd /opt/tarraco-parkings/sprint3-iot && . mqtt/credencials-laboratori.txt && sudo docker exec tarraco-mqtt mosquitto_sub -h localhost -p 8883 --cafile /mosquitto/config/certs/ca.crt -u admin-lab -P "$MQTT_PASS_ADMIN" -t tarraco/barrera/1/estado -C 1 -W 6 2>/dev/null' 2>/dev/null
}

estado() {
    paso "Estado"
    vm_encendida && aviso "VM $VM: encendida" || aviso "VM $VM: apagada"
    detecta_vm_ip && aviso "IP de la VM (puente): $VM_IP" || aviso "IP de la VM: sin detectar (¿vm-ip.txt?)"
    if vm_encendida && espera_ssh; then
        ssh_vm 'cd /opt/tarraco-parkings/sprint3-iot && bash tools/arranca_puente.sh estat' 2>&1 | sed 's/^/   /'
        ssh_vm 'cd /opt/tarraco-parkings/sprint3-iot && bash tools/arranca_ocr.sh estat' 2>&1 | sed 's/^/   /'
        aviso "estado retenido: $(estado_broker)"
    fi
    pgrep -f 'tools/descubre_broker.py' >/dev/null 2>&1 && aviso "mDNS: corriendo" || aviso "mDNS: PARADO"
    pgrep -f 'tools/servidor_ntp.py' >/dev/null 2>&1 && aviso "NTP: corriendo" || aviso "NTP: PARADO (la placa no tendrá hora)"
    if [ -e "$PUERTO" ]; then aviso "placa: $PUERTO presente"; else aviso "placa: $PUERTO NO está"; fi
}

espera_placa() {
    paso "3. Esperando la placa en $PUERTO"
    aviso "Enchufa el ESP32 con el servo y pulsa su botón (EN/RST)."
    local fin=$(( $(date +%s) + ESPERA )) avisado=0
    while [ ! -e "$PUERTO" ]; do
        if [ "$(date +%s)" -ge "$fin" ]; then
            fallo "no ha aparecido $PUERTO en $ESPERA s"
            return 1
        fi
        if [ $(( $(date +%s) % 10 )) -lt 1 ] && [ "$avisado" -ne "$(date +%s)" ]; then
            avisado=$(date +%s)
            aviso "$(date +%H:%M:%S) ... esperando"
        fi
        sleep 1
    done
    aviso "placa encontrada: $PUERTO"
    sleep 1
    if command -v lsusb >/dev/null 2>&1; then
        lsusb 2>/dev/null | grep -iE 'ch340|cp210|1a86|10c4|silicon' | sed 's/^/   /' || true
    fi
    return 0
}

sube_placa() {
    paso "4. Subiendo el firmware a la placa"
    if ! command -v mpremote >/dev/null 2>&1; then
        fallo "no se encuentra mpremote en el PATH"
        return 1
    fi
    if [ ! -d "$PAQUETE" ]; then
        fallo "no existe el paquete $PAQUETE"
        return 1
    fi
    aviso "paquete (config.py y ca.crt): $PAQUETE"
    aviso "código: $ARREL/esp32/viper (el del repositorio)"
    # El código sale del repositorio y no de la copia del paquete: si no, un
    # arreglo del firmware subido a GitHub no llegaba nunca a la placa. Del
    # paquete solo salen los dos ficheros que no están en el repo: config.py
    # (WiFi y contraseña) y ca.crt.
    origen() {
        case "$1" in
            config.py|ca.crt) echo "$PAQUETE/$1" ;;
            *) if [ -f "$ARREL/esp32/viper/$1" ]; then echo "$ARREL/esp32/viper/$1"; else echo "$PAQUETE/$1"; fi ;;
        esac
    }
    local f
    for f in $FICHEROS; do
        if [ ! -f "$(origen "$f")" ]; then
            fallo "falta $(origen "$f")"
            return 1
        fi
    done
    # Los tres módulos grandes se suben compilados (.mpy). Compilar un .py en
    # la placa al importarlo necesita mucha RAM de golpe; el montículo de
    # MicroPython crece para conseguirla y no la devuelve, y se la quita al
    # montículo de ESP-IDF, que es de donde mbedtls saca sus ~35 KB para el
    # handshake. Resultado: MBEDTLS_ERR_MD_ALLOC_FAILED, ENOMEM o un
    # wrap_socket colgado aunque gc.mem_free() diga 100 KB (issue #7).
    # Medido en MicroPython de PC: importar los .py pide > 96 KB de montículo;
    # los .mpy, menos de 40 KB.
    local tmp_mpy="" version_placa version_mpy
    if python3 -c 'import mpy_cross' >/dev/null 2>&1; then
        version_placa="$(mpremote connect "$PUERTO" exec 'import sys; print("%d.%d.%d" % sys.implementation.version[:3])' 2>/dev/null | tr -d '\r' | tail -1)"
        version_mpy="$(python3 -m mpy_cross --version 2>/dev/null | grep -o 'v[0-9]*\.[0-9]*\.[0-9]*' | head -1 | tr -d v)"
        if [ -n "$version_placa" ] && [ "$version_placa" = "$version_mpy" ]; then
            tmp_mpy="$(mktemp -d)"
            local m
            for m in cliente_barrera mqtt_min barrera; do
                if ! python3 -m mpy_cross -o "$tmp_mpy/$m.mpy" "$ARREL/esp32/viper/$m.py"; then
                    fallo "mpy-cross no compila $m.py"
                    return 1
                fi
            done
            aviso "compilados a .mpy con mpy-cross $version_mpy (placa $version_placa)"
        else
            aviso "AVISO: mpy-cross $version_mpy no coincide con la placa ($version_placa): se suben los .py"
        fi
    else
        aviso "AVISO: sin mpy-cross se suben los .py y el TLS puede quedarse sin memoria."
        aviso "       Instálalo con: pip install 'mpy-cross==1.29.0.post2' (misma versión que la placa)"
    fi

    local f intento ok src dst
    for f in $FICHEROS; do
        src="$(origen "$f")"
        dst="$f"
        if [ -n "$tmp_mpy" ] && [ -f "$tmp_mpy/${f%.py}.mpy" ]; then
            src="$tmp_mpy/${f%.py}.mpy"
            dst="${f%.py}.mpy"
        fi
        ok=0
        # El primer intento puede fallar si udev/ModemManager acaba de abrir
        # el puerto: se reintenta un par de veces antes de rendirse.
        for intento in 1 2 3 4 5; do
            if mpremote connect "$PUERTO" fs cp "$src" ":$dst" >/dev/null 2>&1; then
                ok=1
                break
            fi
            sleep 2
        done
        if [ "$ok" -eq 1 ]; then
            printf '   subido  %s\n' "$dst"
        else
            fallo "no se ha podido subir $dst (¿otro programa tiene el puerto?)"
            return 1
        fi
        if [ "$dst" != "$f" ]; then
            # MicroPython importa el .py antes que el .mpy: si se queda el .py
            # viejo en la placa, el .mpy no se usa.
            mpremote connect "$PUERTO" fs rm ":$f" >/dev/null 2>&1 || true
        else
            # Y al revés: si se sube el .py, fuera un .mpy de otra subida (el
            # .py ya gana al importar, pero así no queda código viejo).
            case "$f" in
                cliente_barrera.py|mqtt_min.py|barrera.py)
                    mpremote connect "$PUERTO" fs rm ":${f%.py}.mpy" >/dev/null 2>&1 || true ;;
            esac
        fi
    done
    [ -n "$tmp_mpy" ] && rm -rf "$tmp_mpy"
    return 0
}

# Momento del reinicio (UTC, epoch). comprueba_estado lo usa para no dar por
# buena una placa que no se ha conectado: el estado es retenido y el de una
# sesión anterior sigue en el broker aunque la placa esté sin conexión.
INICIO_RESET=""

reinicia_y_escucha() {
    paso "5. Reiniciando y leyendo la consola (máx. $ESCUCHA s)"
    INICIO_RESET="$(date -u +%s)"
    python3 - "$PUERTO" "$ESCUCHA" <<'PY'
import sys
import time

import serial

puerto, segundos = sys.argv[1], float(sys.argv[2])
p = serial.Serial(puerto, 115200, timeout=0.2)
# Pulso de reset por RTS (EN), el mismo que serial_boot.py.
p.dtr = False
p.rts = True
time.sleep(0.15)
p.rts = False
time.sleep(0.1)
linea = b""
t0 = time.time()
ok = False
while time.time() - t0 < segundos:
    b = p.read(1)
    if not b:
        continue
    if b == b"\n":
        s = linea.decode("utf-8", "replace").rstrip("\r")
        print("   " + s, flush=True)
        linea = b""
        if "[MQTT] estado publicado: cerrada" in s:
            ok = True
            break
    else:
        linea += b
p.close()
sys.exit(0 if ok else 1)
PY
}

comprueba_estado() {
    paso "6. Estado retenido en el broker"
    local est i
    for i in $(seq 1 10); do
        est="$(estado_broker)"
        if echo "$est" | grep -q '"barrera": "esp32"'; then
            if [ -n "$INICIO_RESET" ] && ! estado_reciente "$est" "$INICIO_RESET"; then
                # Retenido de antes del reinicio: la placa de ahora no ha
                # publicado. Antes esto pasaba como bueno y la prueba
                # automática salía en verde con la placa desconectada.
                sleep 3
                continue
            fi
            echo "   $est"
            aviso "la placa es la barrera (esp32) y ha publicado después del reinicio"
            return 0
        fi
        sleep 3
    done
    echo "   $est"
    if echo "$est" | grep -q '"barrera": "esp32"' && [ -n "$INICIO_RESET" ]; then
        fallo "el estado retenido es de ANTES del reinicio: la placa no se ha conectado ahora (mira en la consola [RELOJ] y [MQTT])"
    else
        fallo "el estado retenido no dice esp32 (¿queda el simulador o la placa no publicó?)"
    fi
    return 1
}

# ¿El "ts" del estado es posterior al reinicio? La placa lo escribe con su
# reloj en UTC (NTP); si sigue en 2000, tampoco cuenta.
estado_reciente() {
    python3 - "$1" "$2" <<'PY'
import calendar, json, sys, time
try:
    ts = json.loads(sys.argv[1]).get("ts") or ""
    t = calendar.timegm(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S"))
except (ValueError, TypeError, AttributeError):
    sys.exit(1)
sys.exit(0 if t >= int(sys.argv[2]) - 120 else 1)
PY
}

prueba_cliente() {
    paso "7. Prueba de cliente: entrada y salida (dos órdenes al servo)"
    detecta_vm_ip || true
    (cd "$ARREL" && TARRACO_URL="https://${VM_IP:-127.0.0.1:9443}" python3 tools/prueba_cliente.py --minutos 10 --espera autoriza --comproba-barrera)
    local rc=$?
    if [ $rc -eq 0 ]; then
        aviso "prueba_cliente: 15 correctas, 0 fallos"
    else
        fallo "prueba_cliente ha fallado (código $rc)"
    fi
    return $rc
}

# ---------------------------------------------------------------------------
case "$modo" in
    estado)
        estado
        exit 0
        ;;
    prueba)
        comprueba_estado || exit 1
        prueba_cliente
        exit $?
        ;;
    sin-prueba)
        servicios || exit 1
        mdns || exit 1
        ntp || exit 1
        espera_placa || exit 1
        sube_placa || exit 1
        reinicia_y_escucha || aviso "sin '[MQTT] estado publicado: cerrada' en consola (se mira el broker)"
        comprueba_estado
        exit $?
        ;;
    todo)
        servicios || exit 1
        mdns || exit 1
        ntp || exit 1
        espera_placa || exit 1
        sube_placa || exit 1
        reinicia_y_escucha || aviso "sin '[MQTT] estado publicado: cerrada' en consola (se mira el broker)"
        comprueba_estado || exit 1
        prueba_cliente
        exit $?
        ;;
esac
