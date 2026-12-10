# SIEM del Sprint 3 · Wazuh, Snort y lo que protege de verdad

**ASIX2 0379 · Grupo 6 · medido el 10/12/2026.**

Este directorio es la capa de detección del proyecto: lo que mira lo que pasa y
avisa cuando algo no cuadra. La aplicación se protege sola (CSP, contraseñas,
límite de intentos, ACL del broker); esto es lo que vigila que esas defensas
funcionen y quién está intentando saltárselas.

## 1. Qué hay montado, y qué no

| Pieza | Máquina | Estado |
|---|---|---|
| Gestor Wazuh 4.14.10 (indexer, manager, dashboard) | `wazuh-srv` · 10.10.8.10 | funcionando |
| Agente Wazuh de la aplicación (ID 002) | `sprint2-ubuntu` · 10.10.8.30 | **Active** |
| Decoders y reglas propias de Tarraco | `wazuh-srv` | cargados y probados |
| Eventos de seguridad de la aplicación | `sprint2-ubuntu` | escritos y enviados |
| IDS de red (Snort) | VMs `snort-ids` / `snort-cli` | **no se usa en el Sprint 3** (ver §7) |

El agente `001` (`wazuh-cli`) queda **desconectado a propósito**: era el
objetivo de la práctica PT8 del 0378, ya entregada, y el Sprint 3 tiene su
propio agente en la máquina de la aplicación. Apagar esa VM libera 3 GB (ver
§6).

## 2. Qué se vigila

### 2.1 Integridad del código (FIM en tiempo real)

Con `<directories realtime="yes">` sobre:

- `/opt/tarraco-parkings/app/src` · el código PHP de la aplicación
- `/opt/tarraco-parkings/app/public` · las páginas
- `/opt/tarraco-parkings/app/docker` · la configuración de Apache y PHP
- `/opt/tarraco-parkings/db` · el esquema y las migraciones
- `/opt/tarraco-parkings/docker-compose.yml`

La FIM de Wazuh **no es en tiempo real por defecto**: `syscheck` mira `/etc`,
`/usr/bin` y compañía cada **12 horas**. Sin `realtime="yes"` un cambio en el
código no sale hasta el escaneo siguiente. Y con `scan_on_start=yes`, reiniciar
el agente reconstruye la línea base y **se come** lo que se cambió justo antes:
si se edita un fichero y se reinicia el agente, no hay alerta. Es una lección
de la PT8 y está puesta aquí a propósito.

### 2.2 Eventos de la aplicación

La aplicación escribe una línea por evento en
`/opt/tarraco-parkings/logs/seguridad.log`, con **cinco campos fijos** en orden
constante:

```
TARRACO-SEC [nivel=N ]evento=X email=Y ip=Z ruta=R motivo=M [extras]
```

| Evento | Nivel | Qué significa |
|---|---|---|
| `login_fallido` | 5 | usuario o contraseña incorrectos |
| `login_correcto` | 3 | acceso correcto |
| `cuenta_bloqueada` | 10 | se han superado los 5 fallos en 15 min |
| `csrf_invalido` | 8 | token CSRF malo: formulario caducado o petición cruzada |
| `permiso_denegado` | 7 | un rol sin permiso intenta una acción de admin |
| `alta_rechazada` | 3 | la política de contraseñas ha cortado un alta |

El contrato es rígido por una razón técnica: **Wazuh 4.14 aplica un solo
decoder hijo por evento**. Repartir los campos entre varios hijos no funciona
(solo el primero que casa deja sus campos), así que van todos en un regex y la
aplicación rellena con `na` los que no aplican.

El evento va al principio de la línea y en un fichero propio, no en
`error_log`: si empieza por `[fecha]`, el decoder genérico de **Roundcube** del
ruleset se lo queda antes y nunca llega al nuestro. Eso pasó y está
documentado aquí para que no vuelva a pasar.

### 2.3 Broker MQTT

El broker escribe su log en fichero (`log_dest file`), y el agente lo lee. Las
conexiones rechazadas por credenciales son un evento de seguridad: significan
que alguien está probando usuarios contra la barrera.

### 2.4 Disponibilidad

`docker ps` cada dos minutos. Un contenedor caído o reiniciándose en bucle es
un incidente, aunque no sea "de seguridad" en el sentido clásico.

## 3. Las reglas

Rango **100100–100199**, reservado para reglas locales (el ruleset de Wazuh va
por debajo de 100000).

| ID | Nivel | Qué detecta |
|---|---|---|
| 100100 | 0 | marca cualquier evento `TARRACO-SEC` (no alerta sola) |
| 100101 | 5 | acceso fallido |
| 100102 | 10 | cuenta bloqueada por intentos |
| 100103 | 8 | CSRF inválido |
| 100104 | 7 | permiso denegado |
| 100105 | 3 | alta rechazada por política |
| **100110** | **12** | **fuerza bruta: 5 fallos en 2 min desde la misma IP** |
| 100111 | 10 | acceso correcto desde una IP con fallos previos |
| 100112 | 10 | 4 CSRF inválidos en 3 min desde la misma IP |
| 100120 | 6 | conexión MQTT rechazada por credenciales |
| 100121 | 10 | 5 rechazos MQTT en 2 min desde la misma IP |

La correlación usa `<same_field>ip_origen</same_field>` y no `same_source_ip`:
la IP no llega en el campo `srcip` porque no viene de un decoder de sistema, y
con `same_source_ip` la regla no casaría nunca.

Técnicas MITRE ATT&CK donde hay correspondencia real: T1110 (Brute Force),
T1190 (Exploit Public-Facing Application), T1078 (Valid Accounts). No se fuerza
una táctica cuando no la hay.

## 4. Desplegarlo

```bash
cd sprint3-IOT/siem
SIEM_SSH_KEY=~/.ssh/id_ed25519_lab_ssd bash despliega_siem.sh
```

Copia decoder y reglas al gestor, lo reinicia y comprueba con `wazuh-logtest`
que una línea de ejemplo dispara la regla 100101. Si el gestor arranca con la
configuración mal, **no lo dice**: el servicio queda activo y las reglas nuevas
simplemente no existen. Por eso el guion mira el log y falla si hay errores.

## 5. Lo que se comprobó (10/12/2026)

Con el agente `002` en `Active` y el gestor en marcha:

```
$ sudo grep -oE "Rule: 1001[0-9][0-9] \(level [0-9]+\) -> .*" \
      /var/ossec/logs/alerts/alerts.log | sort | uniq -c

  4 Rule: 100101 -> 'Tarraco: acceso fallido a la aplicación (cuenta_inexistente)'
  4 Rule: 100101 -> 'Tarraco: acceso fallido a la aplicación (contrasena)'
  3 Rule: 100102 -> 'Tarraco: cuenta bloqueada por demasiados intentos fallidos'
  1 Rule: 100110 -> 'Tarraco: posible fuerza bruta contra el login web (5 fallos en 2 min desde 172.18.0.1)'
```

La regla 100110 es la que importa: cinco fallos sueltos se convierten en **una
alerta de nivel 12** con la IP de origen. Eso es el SIEM haciendo su trabajo, no
solo guardando líneas.

Detalle de una alerta de correlación:

```
Rule: 100110 (level 12) -> 'Tarraco: posible fuerza bruta contra el login web'
mitre.id: ['T1110']
mitre.tactic: ['Credential Access']
mitre.technique: ['Brute Force']
```

## 6. Recursos: lo que costaba y lo que cuesta

Con todo encendido el equipo se quedaba sin RAM (516 MB disponibles de 15,6 GB,
y 1,6 GB de swap en uso). El desglose y el arreglo están en
`Maquinas/_tools/recursos_sprint3.sh`, con tres modos:

Medido en régimen estable (las máquinas ya arrancadas y los servicios
asentados, no justo después del `start`):

| Modo | Máquinas | RAM reservada | Disponible real |
|---|---|---|---|
| antes de tocar nada | las tres a 5/6/3 GB | 14 336 MB | **516 MB** |
| `siem` | app + gestor, 4 GB cada una | 8 192 MB | **4 818 MB** |
| `minim` | solo la app, 4 GB | 4 096 MB | **9 140 MB** |

```bash
bash Maquinas/_tools/recursos_sprint3.sh estat     # qué hay y cuánta RAM queda
bash Maquinas/_tools/recursos_sprint3.sh minim     # trabajo diario
bash Maquinas/_tools/recursos_sprint3.sh siem      # demos con el SIEM
bash Maquinas/_tools/recursos_sprint3.sh complet   # todo, con Grafana
bash Maquinas/_tools/recursos_sprint3.sh atura     # apagar todo
```

Lo que se hizo, en concreto:

1. **`wazuh-cli` se apaga entera.** Era el objetivo de la PT8, ya entregada, y
   no tiene nada que ver con el Sprint 3: su agente queda `Disconnected` y no
   afecta a nada. **3 GB menos.**
2. **`wazuh-srv` de 6 a 4 GB.** Con el indexer, el manager y el dashboard usa
   2,5 GB y le sobran 1,4. **2 GB menos.**
3. **`sprint2-ubuntu` de 5 a 4 GB**, y la pila de monitorización del Sprint 2
   (Grafana, Prometheus, cadvisor, node-exporter) se queda parada salvo en las
   demostraciones: con ella el invitado usa 3 GB; sin ella, 1,4. **1 GB menos,
   y margen dentro del invitado.**

## 7. Por qué no se usa Snort en el Sprint 3

El laboratorio tiene `snort-ids` y `snort-cli` de la práctica 9 del 0378, y se
podrían poner delante de la aplicación. No se hace por tres razones:

1. **No aporta al enunciado.** El Sprint 3 pide barrera, MQTT y seguridad del
   MQTT. Un IDS de red no detecta nada de eso que Wazuh no vea ya, y añade dos
   VMs (4,8 GB) a un equipo que va justo de RAM.
2. **El tráfico de la aplicación es HTTPS.** Sin descifrar, Snort solo vería
   volúmenes y IPs; para ver algo habría que montar un proxy con la clave, que
   es más superficie de ataque, no menos.
3. **Wazuh ya cubre la capa que importa aquí**: integridad del código, eventos
   de la aplicación y estado de los servicios, con el contexto de qué usuario y
   qué matrícula.

Si se quisiera añadir, el sitio sería un `snort-ids` en la red `wazuh-lab` con
las reglas apuntando al 443 de la aplicación; queda como trabajo futuro, no
como algo hecho.

## 8. Lo que sigue sin estar

- **Respuesta activa**: Wazuh puede bloquear una IP con `firewalld`/`iptables`
  cuando salta la regla 100110. No está puesto: automatizar un bloqueo en una
  red de aula con IPs compartidas puede dejar fuera a gente que no ha hecho
  nada. Se queda como mejora documentada, con el porqué.
- **Alertas por correo o Telegram**: el gestor puede, pero necesita salida a
  internet y unas credenciales que no están en el repositorio.
- **Snort delante de la aplicación**: ver §7.
- **Retención de logs**: por defecto Wazuh guarda y rota solo; no se ha tocado.
