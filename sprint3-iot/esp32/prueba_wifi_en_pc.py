#!/usr/bin/env python3
"""Prueba de la conexión WiFi con varias redes, sin placa.

QUÉ COMPRUEBA
1. Que `conecta_wifi` prueba las redes de `WIFI_REDES` en orden y se queda
   con la primera que conecta: si `pedro` está caída y `dlink` está a la
   vista, la placa se conecta a `dlink`.
2. Que si el escáner no ve ninguna red de la lista, se prueban igualmente
   todas, en el orden de config.py.
3. Que si ninguna conecta, devuelve False y termina (no se queda en bucle).
4. Que `config_de_argv` usa WIFI_REDES y que el formato antiguo
   (WIFI_SSID + WIFI_PASS) sigue valiendo como una única red.

Se mete un módulo `network` falso en sys.modules y se llama al
`cliente_barrera.py` de verdad: no se toca una línea del firmware.

Lo que NO demuestra: que el ESP32 se asocie al AP (eso necesita la placa y
el AP encendido).

USO
    python3 esp32/prueba_wifi_en_pc.py

ASIX2 0379 · Sprint 3 (IOT) · Grupo 6
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
import types
from contextlib import redirect_stdout
from pathlib import Path

BASE = Path(__file__).resolve().parent
SPRINT = BASE.parent
for _ruta in (str(BASE), str(SPRINT / "mqtt")):
    if _ruta not in sys.path:
        sys.path.insert(0, _ruta)

fallos: list[str] = []
comprobaciones = 0


def comprueba(nombre: str, condicion: bool, detalle: str = "") -> None:
    global comprobaciones
    comprobaciones += 1
    if condicion:
        print(f"  ok     {nombre}")
    else:
        fallos.append(f"{nombre}: {detalle}" if detalle else nombre)
        print(f"  FALLO  {nombre}  {detalle}".rstrip())


class WLANFalso:
    """Lo que el firmware espera de `network.WLAN(STA_IF)`."""

    def __init__(self, visibles, claves, escaneo=True):
        self.visibles = list(visibles)
        self.claves = dict(claves)
        self.escaneo = escaneo
        self.activa = False
        self.conectado = False
        self.actual = None
        self.llamadas = []

    def active(self, valor=None):
        if valor is not None:
            self.activa = bool(valor)
        return self.activa

    def scan(self):
        if not self.escaneo:
            raise OSError("escáner no disponible")
        return [(nombre, b"\x00" * 6, 1, -60, 3, 0) for nombre in self.visibles]

    def isconnected(self):
        return self.conectado

    def connect(self, ssid, clave=None):
        self.llamadas.append((ssid, clave or ""))
        esperada = self.claves.get(ssid)
        self.conectado = esperada is not None and esperada == (clave or "")
        self.actual = ssid if self.conectado else None

    def disconnect(self):
        self.conectado = False

    def ifconfig(self):
        return ("192.168.98.65", "255.255.255.0", "192.168.98.1", "192.168.98.1")


def ejecuta(redes, wlan, clave=None, espera=1, intentos=3, al_paso=None):
    """Llama a conecta_wifi con el módulo network falso puesto."""
    modulo = types.ModuleType("network")
    modulo.STA_IF = 0
    modulo.AP_IF = 1
    modulo.WLAN = lambda _modo: wlan
    sys.modules["network"] = modulo
    try:
        import cliente_barrera
        salida = io.StringIO()
        with redirect_stdout(salida):
            resultado = cliente_barrera.conecta_wifi(
                redes, clave, espera=espera, intentos=intentos, al_paso=al_paso)
        return resultado, salida.getvalue()
    finally:
        sys.modules.pop("network", None)


def config_de_prueba(texto: str, argv=None) -> dict:
    """Pasa un config.py de mentira por config_de_argv y devuelve el dict."""
    tmp = tempfile.mkdtemp(prefix="wifi-config-")
    with open(os.path.join(tmp, "config.py"), "w", encoding="utf-8") as fichero:
        fichero.write(texto)
    sys.path.insert(0, tmp)
    sys.modules.pop("config", None)
    try:
        import cliente_barrera
        return cliente_barrera.config_de_argv(argv or [])
    finally:
        sys.path.remove(tmp)
        sys.modules.pop("config", None)


def respuesta_dns(nombre: str, ip: str) -> bytes:
    """Respuesta DNS de mentira con un registro A, con nombre comprimido."""
    cabecera = b"\x00\x00\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00"
    pregunta = b"".join(bytes((len(p),)) + p.encode() for p in nombre.split("."))
    pregunta += b"\x00" + b"\x00\x01\x00\x01"
    # 0xC00C apunta a la pregunta: el nombre del registro A va comprimido.
    registro = b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04"
    registro += bytes(int(x) for x in ip.split("."))
    return cabecera + pregunta + registro


def main() -> int:
    print("== 1. pedro caída: el escáner solo ve dlink ==")
    wlan = WLANFalso(visibles=["dlink"], claves={"pedro": "hola1234", "dlink": "clave-dlink"})
    resultado, salida = ejecuta([("pedro", "hola1234"), ("dlink", "clave-dlink")], wlan)
    comprueba("devuelve True", resultado is True, repr(resultado))
    comprueba("se conecta a dlink", wlan.llamadas == [("dlink", "clave-dlink")], str(wlan.llamadas))
    comprueba("no gasta la espera en pedro", "pedro" not in salida, salida)
    comprueba("dice a quién conecta", "[WIFI] conectando a dlink (1 de 2" in salida, salida)
    comprueba("dice la IP", "[WIFI] conectado: 192.168.98.65" in salida, salida)

    print("\n== 2. Las dos a la vista: manda el orden de WIFI_REDES ==")
    wlan = WLANFalso(visibles=["dlink", "pedro"],
                     claves={"pedro": "hola1234", "dlink": "clave-dlink"})
    resultado, salida = ejecuta([("pedro", "hola1234"), ("dlink", "clave-dlink")], wlan)
    comprueba("devuelve True", resultado is True, repr(resultado))
    comprueba("se conecta a pedro (la primera de la lista)",
              wlan.llamadas == [("pedro", "hola1234")], str(wlan.llamadas))

    print("\n== 3. Ninguna de la lista a la vista: se prueban todas ==")
    wlan = WLANFalso(visibles=["OTRA-RED"], claves={"dlink": "clave-dlink"})
    resultado, salida = ejecuta([("pedro", "hola1234"), ("dlink", "clave-dlink")], wlan)
    comprueba("devuelve True", resultado is True, repr(resultado))
    comprueba("prueba pedro y luego dlink",
              ["pedro", "dlink"] == [c[0] for c in wlan.llamadas][:1] + [c[0] for c in wlan.llamadas][-1:],
              str(wlan.llamadas))
    comprueba("reintenta pedro 3 veces", salida.count("[WIFI] conectando a pedro") == 3, salida)
    comprueba("avisa de que pedro no responde", "[WIFI] pedro no responde en 1 s" in salida,
              salida)
    comprueba("acaba conectado a dlink", wlan.actual == "dlink", str(wlan.actual))

    print("\n== 3.b El escáner falla: se prueban todas igualmente ==")
    wlan = WLANFalso(visibles=["dlink"], claves={"dlink": "clave-dlink"}, escaneo=False)
    resultado, salida = ejecuta([("pedro", "hola1234"), ("dlink", "clave-dlink")], wlan)
    comprueba("devuelve True", resultado is True, repr(resultado))
    comprueba("prueba pedro y luego dlink",
              wlan.llamadas[0][0] == "pedro" and wlan.llamadas[-1][0] == "dlink",
              str(wlan.llamadas))
    comprueba("cuenta que el escáner no responde", "el escáner no responde" in salida, salida)

    print("\n== 4. El SSID llega como bytes desde el escáner ==")
    wlan = WLANFalso(visibles=[b"dlink"], claves={"dlink": "clave-dlink"})
    resultado, salida = ejecuta([("pedro", "hola1234"), ("dlink", "clave-dlink")], wlan)
    comprueba("reconoce dlink en bytes", resultado is True and wlan.actual == "dlink",
              f"{resultado!r} {wlan.actual!r}")
    comprueba("no prueba pedro", "pedro" not in [c[0] for c in wlan.llamadas],
              str(wlan.llamadas))

    print("\n== 5. Ninguna red conecta ==")
    wlan = WLANFalso(visibles=["pedro", "dlink"], claves={"pedro": "OTRA-CLAVE"})
    resultado, salida = ejecuta([("pedro", "hola1234"), ("dlink", "clave-dlink")], wlan)
    comprueba("devuelve False", resultado is False, repr(resultado))
    comprueba("las ha probado todas",
              set(c[0] for c in wlan.llamadas) == {"pedro", "dlink"}, str(wlan.llamadas))
    comprueba("lo dice al final", "ninguna de las 2 redes ha funcionado" in salida, salida)

    print("\n== 6. Una sola red, como antes ==")
    wlan = WLANFalso(visibles=["pedro"], claves={"pedro": "hola1234"})
    resultado, salida = ejecuta("pedro", wlan, clave="hola1234")
    comprueba("devuelve True", resultado is True, repr(resultado))
    comprueba("se conecta a pedro", wlan.actual == "pedro", str(wlan.actual))

    print("\n== 7. config.py: WIFI_REDES y el formato antiguo ==")
    cfg = config_de_prueba('WIFI_REDES = [("pedro", "hola1234"), ("dlink", "clave-dlink")]\n')
    comprueba("WIFI_REDES pasa a cfg['wifi_redes']",
              cfg["wifi_redes"] == [("pedro", "hola1234"), ("dlink", "clave-dlink")],
              repr(cfg["wifi_redes"]))
    cfg = config_de_prueba('WIFI_SSID = "pedro"\nWIFI_PASS = "hola1234"\n')
    comprueba("el formato antiguo da una lista de una red",
              cfg["wifi_redes"] == [("pedro", "hola1234")], repr(cfg["wifi_redes"]))

    print("\n== 8. Nombre del broker: literal o getaddrinfo (sin depender de la IP) ==")
    import cliente_barrera

    comprueba("un literal IPv4 se resuelve a si mismo",
              cliente_barrera.resuelve_host("192.168.98.16") == "192.168.98.16")
    comprueba("un nombre vacio no resuelve", cliente_barrera.resuelve_host("") is None)
    comprueba("un nombre inexistente no resuelve",
              cliente_barrera.resuelve_host("no-existe-cw-xyz.invalid") is None)
    comprueba("localhost resuelve a 127.0.0.1",
              cliente_barrera.resuelve_host("localhost") == "127.0.0.1",
              repr(cliente_barrera.resuelve_host("localhost")))

    print("\n== 9. HOSTS en config.py y --host por argumentos ==")
    cfg = config_de_prueba('HOSTS = ["tarraco-mqtt.local", "192.168.98.16"]\n')
    comprueba("HOSTS pasa a cfg['hosts']",
              cfg["hosts"] == ["tarraco-mqtt.local", "192.168.98.16"], repr(cfg["hosts"]))
    comprueba("cfg['host'] es el primero de HOSTS", cfg["host"] == "tarraco-mqtt.local", repr(cfg["host"]))
    cfg = config_de_prueba('HOST = "192.168.98.16"\n')
    comprueba("sin HOSTS se usa HOST como una lista de uno",
              cfg["hosts"] == ["192.168.98.16"], repr(cfg["hosts"]))
    cfg = config_de_prueba('HOSTS = ["tarraco-mqtt.local", "192.168.98.16"]\n',
                           argv=["--host", "10.0.0.9"])
    comprueba("un --host por argumento sustituye a HOSTS",
              cfg["hosts"] == ["10.0.0.9"], repr(cfg["hosts"]))

    print("\n== 10. server_hostname y NTP_HOSTS ==")
    from mqtt_min import ClienteMQTT
    c = ClienteMQTT("x", "192.168.98.16")
    comprueba("sin server_hostname se verifica contra host", c.server_hostname == "192.168.98.16")
    c = ClienteMQTT("x", "192.168.98.16", server_hostname="tarraco-mqtt.local")
    comprueba("con server_hostname se verifica contra el nombre",
              c.server_hostname == "tarraco-mqtt.local", c.server_hostname)
    cfg = config_de_prueba('NTP_HOSTS = ["192.168.128.90", "pool.ntp.org"]\n')
    comprueba("NTP_HOSTS pasa a cfg['ntp']",
              cfg["ntp"] == ["192.168.128.90", "pool.ntp.org"], repr(cfg["ntp"]))
    cfg = config_de_prueba('HOST = "192.168.98.16"\n')
    comprueba("sin NTP_HOSTS, cfg['ntp'] es None (se usa la lista por defecto)",
              cfg.get("ntp") is None, repr(cfg.get("ntp")))

    print("\n== 11. wifi_conectado() y modo PC sin módulo network ==")
    import cliente_barrera
    wlan = WLANFalso(visibles=["dlink"], claves={"dlink": ""})
    modulo = types.ModuleType("network")
    modulo.STA_IF = 0
    modulo.WLAN = lambda _modo: wlan
    sys.modules["network"] = modulo
    try:
        comprueba("sin asociar, wifi_conectado() es False",
                  cliente_barrera.wifi_conectado() is False,
                  repr(cliente_barrera.wifi_conectado()))
        wlan.conectado = True
        comprueba("asociada, wifi_conectado() es True",
                  cliente_barrera.wifi_conectado() is True,
                  repr(cliente_barrera.wifi_conectado()))
    finally:
        sys.modules.pop("network", None)
    comprueba("sin módulo network (modo PC) es True",
              cliente_barrera.wifi_conectado() is True)
    salida = io.StringIO()
    with redirect_stdout(salida):
        resultado = cliente_barrera.conecta_wifi([("dlink", "")])
    comprueba("sin módulo network, conecta_wifi deja seguir (True)",
              resultado is True, f"{resultado!r} {salida.getvalue()}")

    print("\n== 12. conecta_wifi: intentos y al_paso mientras espera ==")
    wlan = WLANFalso(visibles=["dlink"], claves={})
    pasos = []
    resultado, salida = ejecuta([("dlink", "mala")], wlan, espera=1, intentos=1,
                                al_paso=lambda: pasos.append(1))
    comprueba("con intentos=1 solo prueba la red una vez",
              salida.count("[WIFI] conectando a dlink") == 1, salida)
    comprueba("devuelve False si no conecta", resultado is False, repr(resultado))
    comprueba("al_paso se llama durante la espera", len(pasos) >= 2, str(len(pasos)))

    print("\n== 13. candidatos_broker: nombre sobre IP cuando el mDNS no resuelve ==")
    pares = cliente_barrera.candidatos_broker(["tarraco-mqtt.local", "192.168.98.16"])
    comprueba("primero el nombre por su nombre",
              pares[0] == ("tarraco-mqtt.local", "tarraco-mqtt.local"), str(pares))
    comprueba("luego el nombre contra la IP de HOSTS",
              ("tarraco-mqtt.local", "192.168.98.16") in pares, str(pares))
    comprueba("al final la IP tal cual",
              pares[-1] == ("192.168.98.16", "192.168.98.16"), str(pares))
    comprueba("la IP de respaldo va despues del nombre con IP",
              pares.index(("tarraco-mqtt.local", "192.168.98.16")) < pares.index(("192.168.98.16", "192.168.98.16")),
              str(pares))
    comprueba("una sola IP literal: un solo candidato",
              cliente_barrera.candidatos_broker(["127.0.0.1"]) == [("127.0.0.1", "127.0.0.1")],
              str(cliente_barrera.candidatos_broker(["127.0.0.1"])))
    comprueba("un solo nombre: un solo candidato",
              cliente_barrera.candidatos_broker(["localhost"]) == [("localhost", "localhost")],
              str(cliente_barrera.candidatos_broker(["localhost"])))

    print("\n== Resumen ==")
    if fallos:
        print(f"{comprobaciones} comprobaciones, {len(fallos)} fallos:")
        for fallo in fallos:
            print("  -", fallo)
        return 1
    print(f"{comprobaciones} comprobaciones, todas en verde.")
    print("Cubre la elección de red, la resolución del nombre del broker y el")
    print("server_hostname; NO cubre la asociación real al AP ni el mDNS desde")
    print("la placa, que necesitan la placa.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
