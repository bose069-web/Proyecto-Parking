#!/usr/bin/env python3
"""Prueba del paquete de Viper IDE, sin placa y sin navegador.

Comprueba tres cosas que sí se pueden medir en el PC:

1. Que las copias de `barrera.py`, `mqtt_min.py`, `cliente_barrera.py`,
   `prueba_led.py`, `ca.crt`, `boot.py`, `main.py` y `config_ejemplo.py` son
   idénticas a sus originales (sha256). Así el paquete no se queda atrás
   cuando se toca el firmware.
2. Que `boot.py` arranca, imprime la versión, la causa del reinicio y la lista
   de ficheros, y no se queda bloqueado.
3. Que `main.py` decide bien: con `AUTARRANQUE = False` no importa siquiera
   `cliente_barrera`; con `True` lo llama una vez; con `KeyboardInterrupt`
   devuelve el REPL; con un error lo cuenta y no entra en bucle.

No demuestra que Viper IDE vea los ficheros, ni que el servo gire: eso necesita
la placa y el navegador.

USO
    py -3 prueba_pack_en_pc.py
"""

from __future__ import annotations

import hashlib
import importlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

BASE = Path(__file__).resolve().parent
SPRINT = BASE.parent.parent

fallos: list[str] = []
comprobaciones = 0
avisos: list[str] = []


def comprueba(nombre: str, condicion: bool, detalle: str = "") -> None:
    global comprobaciones
    comprobaciones += 1
    if condicion:
        print(f"  ok     {nombre}")
    else:
        fallos.append(f"{nombre}: {detalle}" if detalle else nombre)
        print(f"  FALLO  {nombre}  {detalle}".rstrip())


def sha256(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def comprueba_copia(nombre: str, origen: Path, destino: Path, opcional: bool = False) -> None:
    """Compara origen y destino por sha256.

    Con `opcional=True`, si el fichero no está en ninguno de los dos sitios se
    anota un aviso y no un fallo. Es el caso de `ca.crt` y `config.py`: viven
    fuera del repositorio a propósito (PKI y contraseñas), así que en un clon
    limpio no están y eso no es un error del paquete.
    """
    if not destino.exists() and not origen.exists() and opcional:
        avisos.append(f"falta {nombre} (normal en un clon limpio: no se versiona)")
        return
    if not origen.exists():
        comprueba(f"existe el original de {nombre}", False, str(origen))
        return
    if not destino.exists():
        comprueba(f"existe la copia de {nombre}", False, str(destino))
        return
    comprueba(
        f"copia idéntica: {nombre}",
        sha256(origen) == sha256(destino),
        f"{origen} != {destino}",
    )


def ejecuta(script: Path, cwd: Path, entorno: dict[str, str] | None = None):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    if entorno:
        env.update(entorno)
    return subprocess.run(
        [sys.executable, "-u", str(script)],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
        env=env,
    )


def prepara_escenario(config: str | None, fake: bool) -> Path:
    """Crea un directorio con main.py, un config.py y un cliente_barrera falso."""
    tmp = Path(tempfile.mkdtemp(prefix="viper-main-"))
    shutil.copy2(BASE / "main.py", tmp / "main.py")
    if config is not None:
        (tmp / "config.py").write_text(config, encoding="utf-8")
    if fake:
        (tmp / "cliente_barrera.py").write_text(
            "import os\n"
            "print('[FAKE] importado')\n"
            "def config_de_argv(argv=None):\n"
            "    return {}\n"
            "def main(cfg=None):\n"
            "    print('[FAKE] main llamado')\n"
            "    modo = os.environ.get('MODO_FAKE', 'ok')\n"
            "    if modo == 'interrumpe':\n"
            "        raise KeyboardInterrupt()\n"
            "    if modo == 'falla':\n"
            "        raise RuntimeError('fallo simulado')\n"
            "    return 0\n",
            encoding="utf-8",
        )
    return tmp


def ejecuta_main(config: str | None, fake: bool = True, modo: str = "ok"):
    """Importa main.py desde un directorio temporal y llama a arranca().

    Se hace en el mismo proceso (y no con subprocess) para poder mirar el
    valor que devuelve `arranca()`. En la placa ese valor no existe como
    código de salida; lo que importa es que el REPL quede libre.
    """
    tmp = prepara_escenario(config, fake)
    sys.path.insert(0, str(tmp))
    for nombre in ("main", "config", "cliente_barrera"):
        sys.modules.pop(nombre, None)

    anterior = os.environ.get("MODO_FAKE")
    os.environ["MODO_FAKE"] = modo
    salida = io.StringIO()
    try:
        with redirect_stdout(salida):
            modulo = importlib.import_module("main")
            codigo = modulo.arranca()
    finally:
        if anterior is None:
            os.environ.pop("MODO_FAKE", None)
        else:
            os.environ["MODO_FAKE"] = anterior
        sys.path.remove(str(tmp))
        for nombre in ("main", "config", "cliente_barrera"):
            sys.modules.pop(nombre, None)
    return codigo, salida.getvalue()


def main() -> int:
    print("== 1. Copias del paquete ==")
    comprueba_copia("boot.py", BASE.parent / "boot.py", BASE / "boot.py")
    comprueba_copia("main.py", BASE.parent / "main.py", BASE / "main.py")
    comprueba_copia("barrera.py", BASE.parent / "barrera.py", BASE / "barrera.py")
    comprueba_copia("cliente_barrera.py", BASE.parent / "cliente_barrera.py",
                    BASE / "cliente_barrera.py")
    comprueba_copia("prueba_led.py", BASE.parent / "prueba_led.py", BASE / "prueba_led.py")
    comprueba_copia("prueba_servo.py", BASE.parent / "prueba_servo.py", BASE / "prueba_servo.py")
    comprueba_copia("config_ejemplo.py", BASE.parent / "config_ejemplo.py",
                    BASE / "config_ejemplo.py")
    comprueba_copia("mqtt_min.py", SPRINT / "mqtt" / "mqtt_min.py", BASE / "mqtt_min.py")
    comprueba_copia("ca.crt", SPRINT / "mqtt" / "mosquitto" / "certs" / "ca.crt",
                    BASE / "ca.crt", opcional=True)

    # `config.py` no se sube al repositorio (lleva contraseñas), así que en un
    # clon limpio no está y eso no es un fallo. Lo que sí se comprueba siempre
    # es la plantilla, que sí está versionada.
    plantilla = BASE / "config_ejemplo.py"
    texto = plantilla.read_text(encoding="utf-8") if plantilla.exists() else ""
    comprueba("existe config_ejemplo.py en el paquete", plantilla.exists())
    comprueba("config_ejemplo.py declara AUTARRANQUE", "AUTARRANQUE" in texto)
    for clave in ("WIFI_REDES", "HOST", "HOSTS", "PUERTO", "USUARIO",
                  "CONTRASENA", "TLS", "CA", "PARKING", "PIN_SERVO",
                  "SEGUNDOS_ABIERTA", "PIN_LED", "TIEMPO_LIMITE"):
        comprueba(f"config_ejemplo.py declara {clave}", clave in texto)

    config = BASE / "config.py"
    if config.exists():
        real = config.read_text(encoding="utf-8")
        comprueba("config.py declara AUTARRANQUE", "AUTARRANQUE" in real)
        comprueba("config.py declara las redes WiFi",
                  "WIFI_REDES" in real or "WIFI_SSID" in real)
    else:
        avisos.append(
            "no hay config.py en la carpeta: en un clon limpio es normal "
            "(está en .gitignore). Para clase, cópialo de config_ejemplo.py."
        )

    print("\n== 2. Sintaxis de todos los .py del paquete ==")
    for ruta in sorted(BASE.glob("*.py")):
        try:
            compile(ruta.read_text(encoding="utf-8"), str(ruta), "exec")
            comprueba(f"compila: {ruta.name}", True)
        except SyntaxError as exc:
            comprueba(f"compila: {ruta.name}", False, str(exc))

    print("\n== 3. boot.py ==")
    tmp_boot = Path(tempfile.mkdtemp(prefix="viper-boot-"))
    shutil.copy2(BASE / "boot.py", tmp_boot / "boot.py")
    (tmp_boot / "machine.py").write_text(
        "PWRON_RESET = 1\n"
        "HARD_RESET = 2\n"
        "WDT_RESET = 3\n"
        "DEEPSLEEP_RESET = 4\n"
        "SOFT_RESET = 5\n"
        "BROWN_OUT_RESET = 6\n"
        "def reset_cause():\n"
        "    return 1\n",
        encoding="utf-8",
    )
    (tmp_boot / "barrera.py").write_text("# marcador\n", encoding="utf-8")
    (tmp_boot / "mqtt_min.py").write_text("# marcador\n", encoding="utf-8")
    resultado = ejecuta(tmp_boot / "boot.py", tmp_boot)
    salida = resultado.stdout + resultado.stderr
    comprueba("boot.py termina con código 0", resultado.returncode == 0,
              f"código={resultado.returncode}: {salida}")
    comprueba("boot.py imprime la versión", "MicroPython" in salida, salida)
    comprueba("boot.py imprime la causa del reinicio", "PWRON_RESET" in salida, salida)
    comprueba("boot.py lista la raíz", "barrera.py" in salida and "mqtt_min.py" in salida,
              salida)
    comprueba("boot.py no se queda en bucle", "while True" not in
              (BASE / "boot.py").read_text(encoding="utf-8"))

    print("\n== 4. main.py sin AUTARRANQUE (modo clase) ==")
    codigo, salida = ejecuta_main("AUTARRANQUE = False\n")
    comprueba("no arranca y devuelve 0", codigo == 0, f"código={codigo}: {salida}")
    comprueba("dice que el REPL queda libre", "REPL queda libre" in salida, salida)
    comprueba("NO importa cliente_barrera", "[FAKE] importado" not in salida, salida)
    comprueba("NO llama a cliente_barrera", "[FAKE] main llamado" not in salida, salida)
    comprueba("no se queda en bucle", "while True" not in
              (BASE / "main.py").read_text(encoding="utf-8"))

    print("\n== 5. main.py con AUTARRANQUE = True ==")
    codigo, salida = ejecuta_main("AUTARRANQUE = True\n")
    comprueba("arranca y devuelve 0", codigo == 0, f"código={codigo}: {salida}")
    comprueba("importa cliente_barrera", "[FAKE] importado" in salida, salida)
    comprueba("llama a main una vez", salida.count("[FAKE] main llamado") == 1, salida)
    comprueba("cuenta el código de salida", "código 0" in salida, salida)

    print("\n== 6. main.py con Ctrl-C (KeyboardInterrupt) ==")
    codigo, salida = ejecuta_main("AUTARRANQUE = True\n", modo="interrumpe")
    comprueba("devuelve 130", codigo == 130, f"código={codigo}: {salida}")
    comprueba("avisa de que el REPL queda libre", "REPL libre" in salida, salida)

    print("\n== 7. main.py con un error del firmware ==")
    codigo, salida = ejecuta_main("AUTARRANQUE = True\n", modo="falla")
    comprueba("devuelve 1", codigo == 1, f"código={codigo}: {salida}")
    comprueba("cuenta el error", "fallo simulado" in salida, salida)
    comprueba("vuelve al REPL, no reintenta", "REPL libre" in salida, salida)
    comprueba("no hay bucle de reintentos", "reintentando" not in salida, salida)

    print("\n== 8. main.py sin config.py ==")
    codigo, salida = ejecuta_main(None)
    comprueba("arranca sin config.py y no falla", codigo == 0,
              f"código={codigo}: {salida}")
    comprueba("por defecto no arranca la barrera", "AUTARRANQUE = False" in salida, salida)
    comprueba("NO importa cliente_barrera", "[FAKE] importado" not in salida, salida)

    print("\n== 9. main.py con un config.py roto (error de sintaxis) ==")
    codigo, salida = ejecuta_main("AUTARRANQUE = True\nesto no es python\n")
    comprueba("no revienta con traceback", codigo == 0, f"código={codigo}: {salida}")
    comprueba("avisa de que config.py está ilegible", "config.py ilegible" in salida,
              salida)
    comprueba("deja el REPL libre", "REPL queda libre" in salida, salida)
    comprueba("NO arranca la barrera", "[FAKE] importado" not in salida, salida)

    print("\n== Resumen ==")
    for aviso in avisos:
        print("  aviso  " + aviso)
    if fallos:
        print(f"{comprobaciones} comprobaciones, {len(fallos)} fallos:")
        for fallo in fallos:
            print("  -", fallo)
        return 1
    print(f"{comprobaciones} comprobaciones, todas en verde.")
    print("Cubre el paquete y la lógica de arranque; NO cubre Viper IDE, la placa")
    print("ni el giro real del servo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
