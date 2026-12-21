# Guia de classe · ESP32 amb Viper IDE i MicroPython 1.29.0

**Sprint 3 (IOT) · ASIX2 0379 · Grup 6.** Aquesta carpeta és el paquet que
s'enganxa a [viper-ide.org](https://viper-ide.org/) el dia de classe, quan la
placa ja porta el firmware nou. L'he escrit l'11/12/2026 des de casa, sense
placa i sense poder obrir Viper IDE; el que sí que he provat al PC és el codi
i la lògica d'arrencada (vegeu §8).

> **La idea en una línia:** la placa porta `boot.py` i `main.py`, però
> `main.py` **no arranca la barrera** per defecte. Així el REPL no queda ocupat
> per un bucle, que és una de les causes possibles de que Viper IDE no ensenyi
> els fitxers. Per a la demo, es canvia `AUTARRANQUE = True` o s'executa la
> barrera a mà.

## 0. Què ha passat, en curt

- Fins a l'11/12/2026 la placa anava amb MicroPython **1.26.1** i els fitxers
  copiats amb `mpremote`. El circuit sencer va funcionar: LED, servo, TLS i una
  ordre des de la web.

- Al final de la classe el professor va connectar la placa a Viper IDE, no hi
  va veure els fitxers i va fer esborrar la flash i tornar a gravar el firmware
  **1.29.0** (`ESP32_GENERIC-20260824-v1.29.0.bin`).

- L'esborrat va buidar el sistema de fitxers de la placa. El codi no s'ha
  perdut: és al repositori i al disc. El detall, a
  `../../docs/CANVI-FIRMWARE-20261211.md`.

- Aquesta carpeta és la versió que es torna a enganxar a classe, amb un
  `main.py` que no bloqueja el REPL.

## 1. Abans de tocar res

- **Navegador:** Chrome o Edge d'escriptori. Viper IDE fa servir WebSerial, que
  Firefox i Safari no porten. Si el navegador no ofereix el port sèrie, no és
  la placa: és el navegador.

- **Cable USB de dades**, no un cable de càrrega. La placa ha d'aparèixer com a
  port (`COM3`, `COM4`, `/dev/ttyUSB0`...).

- **Firmware:** 1.29.0. Es comprova al REPL amb:
  ```python
  import sys
  print(sys.implementation.version)
  ```
  Ha de dir `(1, 29, 0)`. Si diu una altra cosa, apunta-ho: el paquet hauria de
  funcionar igual, però les proves d'aquesta guia es van escriure per a 1.29.0.

- **El `config.py` d'aquesta carpeta** ja porta els valors de l'última classe
  (xarxes `pedro` i `dlink` a `WIFI_REDES`, broker pel nom `tarraco-mqtt.local`
  amb la IP de respatller a `HOSTS`, usuari `barrera-sim`). Si la xarxa o el
  portàtil canvien, es toquen aquestes línies abans d'enganxar-lo. Si
  `config.py` no hi és (per exemple, perquè has clonat el repositori i el
  `.gitignore` l'ha deixat fora), copia `config_ejemplo.py` a `config.py` i
  omple les línies de §5.1.

- **No cal esborrar res** per començar. Els fitxers que hi hagi a la placa es
  poden sobreescriure; `boot.py` i `main.py` són els que manen.

## 2. Els fitxers, en l'ordre d'enganxar

A la placa van nou fitxers, tots a l'arrel (`/`). L'ordre no és arbitrari: el
`main.py` va **l'últim**, perquè és el que decideix si arranca la barrera.

| Ordre | Fitxer | Què és | D'on surt |
|---|---|---|---|
| 1 | `config.py` | WiFi, broker, contrasenyes, pin i `AUTARRANQUE` | còpia de `../config.py`; **no es puja al repositori** |
| 2 | `barrera.py` | servo, angles i màquina d'estats | còpia de `../barrera.py` |
| 3 | `mqtt_min.py` | client MQTT 3.1.1 escrit a mà | còpia de `../../mqtt/mqtt_min.py` |
| 4 | `cliente_barrera.py` | programa principal: WiFi, MQTT, ordres, estat | còpia de `../cliente_barrera.py` |
| 5 | `ca.crt` | CA del broker, per verificar el TLS | còpia de `../../mqtt/mosquitto/certs/ca.crt` |
| 6 | `prueba_led.py` | la prova del LED del manual del Moodle | còpia de `../prueba_led.py` |
| 7 | `prueba_servo.py` | la prova del servo: 0° → 90° → 0° en GPIO13 | còpia de `../prueba_servo.py` |
| 8 | `boot.py` | diagnòstic d'arrencada; no bloqueja mai | `../boot.py` |
| 9 | `main.py` | decideix si arranca la barrera; per defecte no | `../main.py` |

Les còpies són **idèntiques** als originals. Es comprova amb
`prueba_pack_en_pc.py` (apartat 8). Els altres dos fitxers Python de la
carpeta, `config_ejemplo.py` i `prueba_pack_en_pc.py`, **no** es copien a la
placa: el primer és la plantilla sense secrets i el segon és la prova del PC.

## 3. Pas a pas a viper-ide.org

1. Obre `https://viper-ide.org/` en Chrome o Edge.

2. Connecta la placa per USB i prem el botó de **connectar** de Viper IDE. Tria
   el port de la placa. Si en surten dos, prova el que no és Bluetooth.

3. Quan connecti, busca **l'arbre de fitxers del dispositiu** (el de la placa),
   no el *workspace* del navegador. Si només veus el workspace, canvia de
   pestanya o de panell: els fitxers de la placa han de sortir amb `/` com a
   arrel.

4. Si la placa encara està executant alguna cosa, prem **Stop** o envia
   `Ctrl-C` al terminal. Amb aquest paquet no hauria de caldre, perquè
   `AUTARRANQUE = False`, però si ve d'una versió anterior, sí.

5. Per a cada fitxer de la taula de §2:
   - crea un fitxer nou amb el nom **exacte** (minúscules, guió baix, sense
     espais);
   - enganxa-hi tot el contingut;
   - desa'l **a la placa**, no només al workspace del navegador. Si el botó de
     desar ofereix dues destinacions, tria el dispositiu.

6. Deixa `main.py` per al final. Quan el desis, la placa encara no arrancarà
   res: `AUTARRANQUE` val `False`.

7. Reinicia la placa (botó **Reset** de Viper IDE, `Ctrl-D` al terminal o el
   botó EN de la placa). Al terminal hi has de veure:
   ```
   [BOOT] MicroPython 1.29.0
   [BOOT] reinicio: ...
   [BOOT] ficheros en /: boot.py, main.py, config.py, ...
   [MAIN] MicroPython listo. AUTARRANQUE = False
   [MAIN] no arranco la barrera: el REPL queda libre.
   ```
   Aquesta llista surt de `os.listdir()` i diu que el sistema de fitxers de la
   placa té contingut. Si el panell del dispositiu segueix buit, el problema és
   del panell o de la connexió, i ho mira l'apartat 6.

> **Si els noms dels botons no coincideixen** amb els d'aquesta guia, no passa
> res: l'objectiu és crear el fitxer, enganxar-hi el contingut i desar-lo **a la
> placa**. Els noms de la interfície poden canviar; el que no canvia és que hi
> ha d'haver nou fitxers a `/`.

## 4. La prova del LED (la que demana el manual del Moodle)

El manual de MicroPython del Moodle demana un programa que encengui i apagui un
LED. Aquest ja hi és: és `prueba_led.py`, i fa servir GPIO2, el LED blau de la
DevKit.

1. Obre `prueba_led.py` a Viper IDE.
2. Prem **Run** (o executa'l al terminal: `import prueba_led; prueba_led.main()`).
3. El LED de GPIO2 ha de fer tres parpades llargues i repetir.
4. Per parar-lo, **Stop** o `Ctrl-C`. No captura la interrupció: torna al REPL.

Si el LED no s'encén, prova GPIO2 amb el programa mínim del manual:

```python
import machine
import time

led = machine.Pin(2, machine.Pin.OUT)
while True:
    led.value(1)
    time.sleep(1)
    led.value(0)
    time.sleep(1)
```

Si així sí que va, el problema és el fitxer o el pin; si tampoc, mira el
cablejat o prova una altra placa.

## 4.b. La prova del servo

`prueba_servo.py` fa el mateix per al servo SG90 de GPIO13: el deixa a 0°,
obre a 90° i tanca a 0°, en bucle, amb el mateix càlcul de pols que el
firmware (50 Hz, 0,5 a 2,5 ms).

1. Comprova el cablejat abans de res: **marró → GND, vermell → V5 (5V),
groc/naranja → IO13**. El vermell és alimentació i el groc és senyal; si estan
canviats, el servo no es mou.
2. Al terminal de Viper IDE:
   ```python
   import prueba_servo; prueba_servo.main()
   ```
3. Has de veure el braç anar de 0° a 90° i tornar a 0°, cada segon. Per
   parar-lo, **Stop** o `Ctrl+C`: suelta el PWM i el servo deixa de brunzir.

Si no es mou o només brunz: revisa els cables (amb la placa desconnectada) i
prova `prueba_servo.barrido(prueba_servo.crea_pwm(), veces=1)`, que fa una
sola passada. Si en moure el servo la placa es reinicia, l'alimentació del
USB no aguanta el pic de corrent: posa el servo a una font de 5V externa amb
el GND comú.

## 5. La prova de la barrera

### 5.1 Comprovar el `config.py`

Abans d'executar res, mira que aquestes línies siguin les de la xarxa de classe:

```python
WIFI_REDES = [
    ("pedro", "la-clave"),
    ("dlink", "la-clave"),
]
HOST = "tarraco-mqtt.local"     # el nom fix del broker (mDNS), no la IP
HOSTS = ["tarraco-mqtt.local", "192.168.98.16"]   # en ordre; la IP només de respatller
PUERTO = 8883
USUARIO = "barrera-sim"
TLS = True
CA = "ca.crt"
PIN_SERVO = 13
AUTARRANQUE = False
```

Amb `WIFI_REDES` la placa prova totes les xarxes de la llista, en aquest ordre:
al arrancar escaneja les que es veuen i es queda amb la primera que connecta;
si una està caiguda (per exemple `pedro`) no gasta l'espera i passa a la
següent (`dlink`). El `config.py` antic, amb `WIFI_SSID` i `WIFI_PASS`,
segueix valent per a una sola xarxa.

Amb `HOST` i `HOSTS` el broker es busca pel **nom**
(`tarraco-mqtt.local`, el nom fix que contesta el respondedor mDNS del portàtil,
`tools/descubre_broker.py`; avahi no contesta a aquestes consultes), no per la
IP que el router dóna avui i que canvia quan canvia la xarxa (`pedro`, `dlink`,
una altra...). El firmware resol el nom per mDNS, connecta a la IP que rep i
verifica el certificat contra el nom (`server_hostname`): el SAN de
`server.crt` ha de portar `DNS:tarraco-mqtt.local` (i `DNS:a204-102.local`, el
nom del portàtil; el SAN el posa `crea-credencials.sh` amb `MQTT_BROKER_DNS`).
Si el mDNS no respon, passa al següent de `HOSTS` (la IP de respatller).

Les contrasenyes (`WIFI_REDES` i la del broker) ja hi són; no es copien a
aquesta guia ni es pugen al repositori.

### 5.2 Arrancar-la a mà (el mode normal de classe)

Al terminal de Viper IDE:

```python
import cliente_barrera
cliente_barrera.main(cliente_barrera.config_de_argv([]))
```

Ha de sortir, en aquest ordre:

```
[ARRANQUE] parking=1 pin=13 segundos=5.0
[WIFI] conectando a dlink (1 de 2)...
[WIFI] conectado: 192.168.98.xx
[RELOJ] sincronizado: ...
[SERVO] en posicion cerrada
[LED] en GPIO2, parpadeo de arranque hecho
[MQTT] conectado a tarraco-mqtt.local (192.168.98.16):8883 como barrera-sim
[MQTT] suscrito a tarraco/barrera/1/obre
[MQTT] estado publicado: cerrada
```

Amb `pedro` caiguda, l'escàner no la veu i la primera que es prova és `dlink`.
Si `pedro` torna a estar a la vista, surt primer `[WIFI] conectando a pedro
(1 de 2)...`; si no respon en 15 s, passa a `[WIFI] conectando a dlink
(2 de 2)...`.

A partir d'aquí, la placa escolta. Per aturar-la, `Ctrl-C`.

### 5.3 Arrancar-la sola (demo i vídeo)

1. Canvia `AUTARRANQUE = True` a `config.py` i desa'l a la placa.
2. Reinicia. La placa arranca la barrera sola, com abans.
3. Per tornar al mode de classe, posa `AUTARRANQUE = False` i reinicia.

### 5.4 Si falla el TLS

Per ordre:

1. **El rellotge.** La placa arrenca l'any 2000 i el certificat és del 2026;
   sense NTP, mbedtls el declara «not yet valid». Comprova que la xarxa deixa
   sortir UDP 123. Si no, posa l'hora a mà abans de connectar:
   ```python
   import machine
   machine.RTC().datetime((2026, 12, 15, 10, 0, 0, 0, 0))
   ```

2. **El nom del certificat.** El certificat del broker ha de portar al SAN el
   nom amb el qual es connecta la placa (`DNS:tarraco-mqtt.local`, el nom fix
   del broker, i `DNS:a204-102.local`, el del portàtil; i el `tarraco-mqtt` de
   sempre). Si el portàtil canvia de
   nom, s'ha de regenerar **només el certificat del servidor**, no la CA:
   s'edita `server.ext` a la carpeta de certificats de la VM, es crea una CSR
   nova amb `server.key` i es torna a signar amb `ca.crt`/`ca.key`
   (`openssl x509 -req ... -extfile server.ext`). No es fa servir `--force`
   de `crea-credencials.sh`: regeneraria la CA i la placa rebutjaria el broker.

3. **El `ca.crt`.** Ha de ser exactament el de
   `../../mqtt/mosquitto/certs/ca.crt`. Una CA diferent fa que la placa rebutgi
   el broker.

## 6. Si Viper IDE no ensenya els fitxers

És exactament el que va passar a classe. Prova-ho en aquest ordre i apunta què
passa:

1. **Stop / `Ctrl-C`.** Si la placa està executant un bucle, el REPL no
   respon. Amb aquest paquet no hauria de passar, però si ve d'abans, sí.

2. **Reconnecta.** Tanca la connexió i torna a connectar; el port sèrie de
   vegades es queda penjat.

3. **Comprova des del terminal de Viper IDE:**
   ```python
   import os
   print(os.listdir())
   ```
   - Si surten els fitxers: el sistema de fitxers va bé i el problema és el
     panell (estàs mirant el workspace del navegador, no el dispositiu).
   - Si surt `[]`: els fitxers no s'han desat a la placa. Torna a l'apartat 3 i
     desa'ls al dispositiu.
   - Si dona `OSError`: el sistema de fitxers pot estar corrupte; només llavors
     té sentit tornar a gravar el firmware.

4. **Reinicia amb el botó EN, no amb BOOT.** Si mates el GPIO0 en arrencar, la
   placa entra en mode de descàrrega i MicroPython no arrenca.

5. **Prova un altre cable i un altre port USB.** Els cables de càrrega no
   porten dades.

6. **Si res de l'anterior funciona**, `mpremote` des de la terminal és el pla B
   (ja està documentat a `../LEEME-PLACA.md` §4). No és la plataforma del
   professor, però serveix per no quedar-se sense demo.

## 7. Què no s'ha de fer

- **No esborrar la flash** sense haver copiat abans el que hi hagi. La còpia
  `flash-original-20261211.bin` és del firmware original de la placa, **no**
  dels fitxers del projecte.

- **No posar `AUTARRANQUE = True`** mentre el professor està mirant els
  fitxers. És la manera més fàcil de tornar a tenir un REPL ocupat.

- **No pujar `config.py`** al repositori, a Moodle ni a cap xat: porta la
  contrasenya del WiFi i la del broker. Tampoc no comprimeixis aquesta carpeta
  sencera en un ZIP per lliurar-la: dins hi ha `config.py`. Per lliurar, comprova
  abans que el ZIP no el porta, o esborra'l del ZIP.

- **No substituir `ca.crt`** per una CA generada al portàtil. La CA viu a la VM
  i és la que valida el broker.

- **No fer servir el `main.py` vell** (el que tenia el `while True` sense
  `AUTARRANQUE`): és el que va deixar el REPL ocupat.

## 8. Què està provat i què no

He provat això al PC l'11/12/2026, sense placa:

- `boot.py` i `main.py` amb un `machine` i un `cliente_barrera` falsos:
  `prueba_pack_en_pc.py`. Inclou els casos de `config.py` absent, `config.py`
  amb un error de sintaxi, `AUTARRANQUE` verdadero, Ctrl-C i un fallo del
  firmware.
- Les còpies del paquet són idèntiques als originals (sha256).
- El firmware de la barrera i el client MQTT segueixen passant les proves que ja
  passaven: 23/23 del servo, 2/2 del LED, 24/24 del broker i 44/44 de la
  integració (TCP en MicroPython i en CPython, TLS verificat i CA aliena). La
  tria de xarxa WiFi (diverses xarxes a `WIFI_REDES`, una de caiguda i una
  altra a la vista) és `prueba_wifi_en_pc.py`, 49/49; els reintents de broker i
  la reconnexió són `prueba_reconexion_en_pc.py`, 14/14 (21/12/2026).

**No he pogut provar això** (necessita placa, navegador i xarxa de classe):

- Que Viper IDE llisti els fitxers i els desi a la placa.
- Que MicroPython 1.29.0 es comporti igual que 1.26.1 amb el TLS d'aquesta
  placa.
- El LED i el servo físics.
- El certificat amb la IP de la xarxa de classe.

La primera sessió de classe ha de començar per aquí. Els resultats s'apunten a
`../../ESTAT.md`, a l'apartat del 15/12/2026.

> **Actualització del 14 i el 18/12/2026.** El 14/12 es va pujar aquest paquet
> amb Viper IDE i es van veure el LED i el servo amb MicroPython 1.29.0. El
> 18/12 es va mesurar el TLS amb 1.29.0 i el certificat amb els noms nous
> (`tarraco-mqtt.local` i `a204-102.local`). El 21/12 s'han afegit els reintents
> de WiFi, relleu i broker (`tools/plug_and_play.sh` ho subeix tot sol quan la
> placa apareix a `/dev/ttyUSB0`). Detall a `../../ESTAT.md`.

## 9. On és cada cosa

- **Aquesta carpeta:** el paquet que s'enganxa a Viper IDE.
- `../LEEME-PLACA.md`: cablejat, pins, gravació del firmware i les cinc trampes
  del hardware.
- `../../docs/CANVI-FIRMWARE-20261211.md`: què funcionava abans, què va passar
  amb l'esborrat i com queda el nou funcionament.
- `../../ESTAT.md`: estat del sprint, tasca per tasca.
- `../../docs/DOCUMENTACION-TECNICA.md` §6.7: el mateix canvi, resumit per a la
  documentació tècnica.
