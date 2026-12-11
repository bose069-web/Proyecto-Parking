# main.py · qué arranca al dar corriente · Sprint 3 (IOT)
#
# LA REGLA
# Por defecto NO arranca la barrera. La placa se queda en el REPL y el
# explorador de ficheros de Viper IDE no se queda peleando con un bucle
# infinito. Es una de las causas posibles de que el panel saliera vacío el
# 11/12/2026; no está demostrado que fuera la única.
#
# Para la demo o el vídeo, en config.py:
#     AUTARRANQUE = True
# y al reiniciar la placa arranca sola, como antes.
#
# También se puede arrancar a mano desde el REPL de Viper IDE:
#     import cliente_barrera
#     cliente_barrera.main(cliente_barrera.config_de_argv([]))
#
# Ctrl-C durante el arranque automático devuelve el REPL: el bucle de la
# barrera no captura KeyboardInterrupt.
#
# ASIX2 0379 · Sprint 3 (IOT) · Grupo 6

import sys


def _autostart():
    """Lee AUTARRANQUE de config.py. Si no existe o no se puede leer, no arranca.

    Se atrapa cualquier excepción y no solo ImportError: si `config.py` se ha
    pegado a mano y tiene un error de sintaxis, importar lanza SyntaxError. En
    ese caso lo que hace falta es el REPL libre y un aviso, no un traceback que
    tape el diagnóstico.
    """
    try:
        import config
    except ImportError:
        return False
    except Exception as exc:
        print("[MAIN] config.py ilegible (%s); no arranco la barrera." % exc)
        return False
    return bool(getattr(config, "AUTARRANQUE", False))


def _traza_error(exc):
    try:
        sys.print_exception(exc)
    except AttributeError:
        print("[MAIN] error: %s" % exc)


def arranca():
    auto = _autostart()
    print("[MAIN] MicroPython listo. AUTARRANQUE = %s" % auto)

    if not auto:
        print("[MAIN] no arranco la barrera: el REPL queda libre.")
        print("[MAIN] para arrancarla a mano:")
        print("[MAIN]   import cliente_barrera")
        print("[MAIN]   cliente_barrera.main(cliente_barrera.config_de_argv([]))")
        return 0

    print("[MAIN] arrancando la barrera; Ctrl-C para parar y volver al REPL.")
    try:
        import cliente_barrera
        codigo = cliente_barrera.main(cliente_barrera.config_de_argv([]))
        print("[MAIN] la barrera ha terminado con código %s" % codigo)
        return codigo
    except KeyboardInterrupt:
        print("[MAIN] interrumpido; REPL libre.")
        return 130
    except Exception as exc:
        _traza_error(exc)
        print("[MAIN] REPL libre; corrige el fallo y vuelve a intentarlo.")
        return 1


if __name__ == "__main__":
    arranca()
