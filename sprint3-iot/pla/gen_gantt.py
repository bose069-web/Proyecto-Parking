#!/usr/bin/env python3
"""Genera el Gantt del Sprint 3 (IOT) a partir de una sola lista de tareas.

Salidas, en la misma carpeta que este script:
  gantt.csv  -> para abrir en una hoja de cálculo o importar en Trello/GanttProject
  gantt.png  -> imagen para la presentación y el documento de presentación

Además comprueba que ninguna tarea empieza antes de que acabe aquella de la
que depende y que todo termina antes de la fecha límite de Moodle.

Uso: python3 pla/gen_gantt.py
"""
import csv
import sys
from datetime import date, timedelta
from pathlib import Path

AQUI = Path(__file__).resolve().parent
LIMITE = date(2027, 1, 8)            # Moodle: divendres 8/1/2027 23:59
NADAL = (date(2026, 12, 22), date(2027, 1, 7))   # vacaciones, ambos incluidos
HOY = date(2026, 12, 9)

# código, tarea, inicio, fin, responsable, horas, depende_de, fase, hardware
TAREAS = [
    ("T01", "Planificación, reparto y Gantt", "2026-12-09", "2026-12-10", "Dhruva Mehta", 3, "", "Plan", "No"),
    ("T02", "Broker Mosquitto en la VM sprint2-ubuntu", "2026-12-10", "2026-12-11", "Pere Brau", 3, "T01", "4", "No"),
    ("T03", "TLS: CA y certificado del broker con la IP real", "2026-12-11", "2026-12-11", "Pere Brau", 2, "T02", "5", "No"),
    ("T04", "Usuarios, ACL y pruebas de seguridad MQTT", "2026-12-14", "2026-12-14", "Pere Brau", 3, "T03", "5", "No"),
    ("T05", "Flashear MicroPython en el ESP32 y prueba del LED", "2026-12-10", "2026-12-11", "Dhruva Mehta", 3, "T01", "1", "Sí"),
    ("T06", "Lector de matrículas con fotos del móvil y comprobación en BD", "2026-12-10", "2026-12-16", "Boubacar Seck", 8, "T01", "3", "Cámara"),
    ("T07", "Simulador y puente: circuito completo con curl", "2026-12-15", "2026-12-15", "Boubacar Seck", 3, "T04", "4", "No"),
    ("T08", "Gancho en AccessControl: entrada autorizada publica la orden", "2026-12-15", "2026-12-16", "Pere Brau", 5, "T04", "3", "No"),
    ("T09", "ESP32: servo de la barrera y cliente MQTT con TLS", "2026-12-14", "2026-12-16", "Dhruva Mehta", 7, "T04;T05", "2", "Sí"),
    ("T10", "Integración extremo a extremo con varias matrículas", "2026-12-17", "2026-12-18", "Todos", 6, "T06;T07;T08;T09", "3", "Sí"),
    ("T11", "Vídeo del funcionamiento con la barrera física", "2026-12-18", "2026-12-21", "Dhruva Mehta", 3, "T10", "Cierre", "Sí"),
    ("T12", "Documentación técnica: tecnologías, código y pruebas", "2026-12-14", "2027-01-04", "Pere Brau", 8, "T04", "6", "No"),
    ("T13", "Presentación y documento de presentación en APA", "2026-12-21", "2027-01-04", "Boubacar Seck", 6, "T10", "Cierre", "No"),
    ("T14", "Gantt final, bibliografía y revisión APA", "2027-01-05", "2027-01-06", "Dhruva Mehta", 3, "T12;T13", "Cierre", "No"),
    ("T15", "Ensayo de la exposición y entrega en Moodle", "2027-01-08", "2027-01-08", "Todos", 2, "T11;T14", "Cierre", "No"),
]

COLORES = {  # los mismos que en los Gantt del Sprint 1 y 2
    "Pere Brau": "#3b6fd4",
    "Dhruva Mehta": "#8e5bd0",
    "Boubacar Seck": "#2e9e5b",
    "Todos": "#e08a2c",
}


def d(s):
    return date.fromisoformat(s)


def comprueba():
    errores = []
    por_codigo = {t[0]: t for t in TAREAS}
    for cod, nom, ini, fin, *_resto in TAREAS:
        deps = _resto[2]
        if d(fin) < d(ini):
            errores.append(f"{cod}: acaba antes de empezar")
        if d(fin) > LIMITE:
            errores.append(f"{cod}: acaba después del límite {LIMITE}")
        for dep in filter(None, deps.split(";")):
            if dep not in por_codigo:
                errores.append(f"{cod}: depende de {dep}, que no existe")
            elif d(por_codigo[dep][3]) > d(ini):
                errores.append(f"{cod}: empieza {ini} pero {dep} acaba {por_codigo[dep][3]}")
        # Las tareas con hardware tienen que acabar antes de Navidad: el material
        # está en el aula y en vacaciones no hay taller.
        hw = _resto[4]
        if hw != "No" and d(fin) >= NADAL[0]:
            errores.append(f"{cod}: necesita hardware y acaba en vacaciones")
    return errores


def escribe_csv():
    with open(AQUI / "gantt.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Codigo", "Tarea", "Inicio", "Fin", "Duracion_dias", "Responsable",
                    "Horas", "Depende_de", "Fase_enunciado", "Necesita_hardware"])
        for cod, nom, ini, fin, resp, horas, deps, fase, hw in TAREAS:
            w.writerow([cod, nom, ini, fin, (d(fin) - d(ini)).days + 1, resp, horas, deps, fase, hw])


def dibuja_png():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib.patches import Patch

    inicio, fin = date(2026, 12, 8), date(2027, 1, 10)
    fig, ax = plt.subplots(figsize=(14, 7.2), dpi=150)
    n = len(TAREAS)

    # Fines de semana y vacaciones de fondo
    dia = inicio
    while dia <= fin:
        if dia.weekday() >= 5:
            ax.axvspan(dia, dia + timedelta(days=1), color="#f0f0f0", zorder=0, lw=0)
        dia += timedelta(days=1)
    ax.axvspan(NADAL[0], NADAL[1] + timedelta(days=1), color="#fde8e8", zorder=0, lw=0)
    ax.text(NADAL[0] + timedelta(days=8), -0.9, "Vacaciones de Navidad (22/12 – 7/1)\nsolo documentación, sin taller",
            ha="center", va="center", fontsize=8.5, color="#b03030")

    for i, (cod, nom, ini, f, resp, horas, deps, fase, hw) in enumerate(TAREAS):
        a, b = d(ini), d(f) + timedelta(days=1)
        ax.barh(i, (b - a).days, left=a, height=0.62, color=COLORES[resp], zorder=2,
                edgecolor="white", linewidth=0.6)
        etiqueta = f"{horas} h" + ("  ⚙" if hw != "No" else "")
        ax.text(b + timedelta(hours=6), i, etiqueta, va="center", fontsize=7.5, color="#444")

    hitos = [
        (date(2026, 12, 14), "H1 broker seguro"),
        (date(2026, 12, 16), "H2 barrera obedece"),
        (date(2026, 12, 18), "H3 circuito completo"),
        (date(2026, 12, 21), "H4 vídeo grabado"),
        (LIMITE, "H5 entrega 23:59"),
    ]
    for dia, txt in hitos:
        x = dia + timedelta(hours=18)
        ax.axvline(x, color="#c0392b" if dia == LIMITE else "#888", lw=0.9, ls="--", zorder=1)
        ax.text(x, n - 0.2, txt, rotation=90, va="bottom", ha="right", fontsize=7.5, color="#555")

    ax.set_yticks(range(n))
    ax.set_yticklabels([f"{t[0]}  {t[1]}" for t in TAREAS], fontsize=8.5)
    ax.invert_yaxis()
    ax.set_ylim(n + 1.3, -1.6)
    ax.set_xlim(inicio, fin)
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.xaxis.set_minor_locator(mdates.DayLocator())
    ax.tick_params(axis="x", labelsize=8.5)
    ax.grid(axis="x", which="major", color="#ddd", lw=0.6)
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)

    ax.legend(handles=[Patch(color=c, label=r) for r, c in COLORES.items()],
              loc="lower right", fontsize=8, frameon=False, ncol=4)
    ax.set_title("Sprint 3 (IOT) · Tarraco Parkings · Grupo 6 · del 9/12/2026 al 8/1/2027   (⚙ = necesita ESP32, servo o cámara)",
                 fontsize=10.5, loc="left", pad=10)
    fig.tight_layout()
    fig.savefig(AQUI / "gantt.png")


def horas_por_persona():
    total = {}
    for t in TAREAS:
        resp, h = t[4], t[5]
        if resp == "Todos":
            for p in ("Pere Brau", "Dhruva Mehta", "Boubacar Seck"):
                total[p] = total.get(p, 0) + h
        else:
            total[resp] = total.get(resp, 0) + h
    return total


if __name__ == "__main__":
    errores = comprueba()
    if errores:
        print("\n".join(errores))
        sys.exit(1)
    escribe_csv()
    try:
        dibuja_png()
    except ImportError:
        # matplotlib no está en todos los portátiles. El CSV, que es la fuente
        # para la hoja de cálculo, ya está escrito; el PNG se regenera donde
        # esté instalado o se queda el que ya hay en el repositorio.
        print("AVISO: falta matplotlib; gantt.csv actualizado, gantt.png no.")
    print("OK:", len(TAREAS), "tareas, dependencias y fechas correctas")
    print("Horas por persona:", horas_por_persona())
