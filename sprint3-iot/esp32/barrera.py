# barrera.py · control del servo de la barrera · Sprint 3 (IOT)
# ASIX2 0379 · Grupo 6
#
# ESTE FICHERO ES FIRMWARE REAL PARA EL ESP32. No hay nada simulado dentro:
# usa machine.PWM tal como lo usa el microcontrolador.
#
# Lo que se puede hacer en el PC sin placa:
#   python3 prueba_en_pc.py
# Ese guion inyecta un machine falso y ejecuta ESTE MISMO archivo, así que la
# lógica (ángulos, tiempos, estado, órdenes) queda probada aquí. Lo único que
# no se puede probar sin placa es el pulso eléctrico: que 90 grados sean de
# verdad 90 grados y que la fuente aguante el par del servo.

import time

try:
    from machine import Pin, PWM          # en el ESP32
    EN_PLACA = True
except ImportError:                        # en el PC, para las pruebas
    EN_PLACA = False

# --- Ajustes del servo SG90 / MG90S -----------------------------------------
# Los servos de aficionado esperan un pulso de 50 Hz: 20 ms de periodo.
# 0,5 ms de pulso es un extremo y 2,5 ms el otro; el centro está en 1,5 ms.
# El rango real de cada servo varía un poco, por eso los ángulos se dan en
# porcentaje del recorrido y no como un valor absoluto.
FRECUENCIA_HZ = 50
PULSO_MIN_NS = 500_000
PULSO_MAX_NS = 2_500_000

# Reloj monótono para el cierre automático. `time.time()` es la hora del RTC
# del ESP32 y salta cuando el firmware la pone en hora por NTP: con la hora,
# el plazo de cierre se calcula contra un reloj que se mueve y la barrera se
# cerraría antes de tiempo (o no se cerraría nunca).
try:
    _ahora_ms = time.ticks_ms
    _ms_desde = time.ticks_diff
except AttributeError:                     # CPython, para las pruebas del PC
    def _ahora_ms():
        return int(time.monotonic() * 1000)

    def _ms_desde(ahora, antes):
        return ahora - antes

ANGULO_CERRADO = 0
ANGULO_ABIERTO = 90


class Servo:
    """Un servo de posición conectado a un pin con PWM."""

    def __init__(self, pin, frecuencia=FRECUENCIA_HZ):
        self.pwm = PWM(Pin(pin), freq=frecuencia)
        self._angulo = None
        self.mover(ANGULO_CERRADO)

    def mover(self, angulo):
        """Lleva el servo a un ángulo entre 0 y 180 grados."""
        angulo = max(0, min(180, int(angulo)))
        # Regla de tres: 0 grados es el pulso mínimo y 180 el máximo.
        pulso = PULSO_MIN_NS + (PULSO_MAX_NS - PULSO_MIN_NS) * angulo // 180
        self.pwm.duty_ns(pulso)
        self._angulo = angulo
        return angulo

    @property
    def angulo(self):
        return self._angulo

    def suelta(self):
        """Deja de enviar pulso: el servo deja de resistir y no zumba."""
        try:
            self.pwm.deinit()
        except AttributeError:          # el PWM falso del PC no lo tiene
            pass


class Barrera:
    """La barrera: un servo y las reglas de cuándo se abre y cuándo se cierra.

    El estado se publica aparte (en el cliente MQTT); esta clase solo decide
    qué hacer y no sabe nada de la red. Así se puede probar sola.
    """

    def __init__(self, servo, parking, segundos_abierta=5):
        self.servo = servo
        self.parking = parking
        self.segundos_abierta = segundos_abierta
        self.estado = "cerrada"
        self.matricula = None
        self._cierra_en = None

    # --- órdenes que llegan del broker -------------------------------------
    def procesar_orden(self, carga):
        """Recibe el JSON de una orden y devuelve qué ha pasado.

        Formatos aceptados:
            {"accion": "abrir", "matricula": "4821KJM"}
            {"accion": "cerrar"}
        Cualquier otra cosa se rechaza y no se mueve el servo.
        """
        if not isinstance(carga, dict):
            return {"ok": False, "motivo": "la orden no es un objeto JSON"}

        accion = str(carga.get("accion", "")).lower()
        if accion == "abrir":
            matricula = str(carga.get("matricula", "")).strip().upper()
            if not matricula:
                return {"ok": False, "motivo": "falta la matrícula"}
            return self.abrir(matricula)
        if accion == "cerrar":
            return self.cerrar()
        return {"ok": False, "motivo": "acción desconocida: %r" % accion}

    def abrir(self, matricula):
        if self.estado == "abierta":
            # Volver a abrir reinicia el temporizador: si pasan dos coches
            # seguidos, la barrera no se cierra en la cara del segundo.
            self._cierra_en = _ahora_ms() + int(self.segundos_abierta * 1000)
            # La matrícula pasa a ser la del último coche que ha pedido paso:
            # si entran dos seguidos, el estado publicado lleva la del segundo.
            self.matricula = matricula
            return {"ok": True, "estado": self.estado, "matricula": matricula,
                    "nota": "ya estaba abierta"}

        self.servo.mover(ANGULO_ABIERTO)
        self.estado = "abierta"
        self.matricula = matricula
        self._cierra_en = _ahora_ms() + int(self.segundos_abierta * 1000)
        return {"ok": True, "estado": self.estado, "matricula": matricula}

    def cerrar(self):
        if self.estado == "cerrada":
            return {"ok": True, "estado": self.estado, "nota": "ya estaba cerrada"}
        self.servo.mover(ANGULO_CERRADO)
        self.estado = "cerrada"
        self.matricula = None
        self._cierra_en = None
        return {"ok": True, "estado": self.estado}

    # --- reloj ------------------------------------------------------------
    def comprobar_cierre(self):
        """Cierra la barrera si se ha cumplido el tiempo. Se llama en el bucle."""
        if self.estado == "abierta" and self._cierra_en is not None:
            if _ms_desde(_ahora_ms(), self._cierra_en) >= 0:
                return self.cerrar()
        return None

    def estado_json(self):
        return {
            "barrera": "esp32",
            "parking": self.parking,
            "estado": self.estado,
            "matricula": self.matricula,
            "angulo": self.servo.angulo,
        }


class Led:
    """Un LED conectado a un pin, para indicar el estado de la barrera.

    `activo_bajo` se pone a True si el LED de la placa se enciende con nivel
    bajo (pasa en algunas DevKit). En el ESP32 del aula el LED azul de GPIO2
    se enciende con nivel alto.
    """

    def __init__(self, pin, activo_bajo=False):
        self.pin = Pin(pin, Pin.OUT)
        self.activo_bajo = activo_bajo
        self.apagar()

    def encender(self):
        self.pin.value(0 if self.activo_bajo else 1)

    def apagar(self):
        self.pin.value(1 if self.activo_bajo else 0)

    def parpadea(self, veces=3, pausa=0.25):
        """Enciende y apaga `veces`. Sirve para confirmar el montaje al arrancar."""
        for _ in range(veces):
            self.encender()
            time.sleep(pausa)
            self.apagar()
            time.sleep(pausa)
