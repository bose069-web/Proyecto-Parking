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
HOY = date(2026, 12, 14)   # fecha del último seguimiento

# código, tarea, inicio, fin, responsable, horas, depende_de, fase, hardware, estado a HOY
TAREAS = [
    ("T01", "Planificación, reparto y Gantt", "2026-12-09", "2026-12-10", "Dhruva Mehta", 3, "", "Plan", "No", "Hecha"),
    ("T02", "Broker Mosquitto en la VM sprint2-ubuntu", "2026-12-10", "2026-12-11", "Pere Brau", 3, "T01", "4", "No", "Hecha"),
    ("T03", "TLS: CA y certificado del broker con la IP real", "2026-12-11", "2026-12-11", "Pere Brau", 2, "T02", "5", "No", "Hecha"),
    ("T04", "Usuarios, ACL y pruebas de seguridad MQTT", "2026-12-14", "2026-12-14", "Pere Brau", 3, "T03", "5", "No", "Hecha"),
    ("T05", "Flashear MicroPython en el ESP32 y prueba del LED", "2026-12-10", "2026-12-11", "Dhruva Mehta", 3, "T01", "1", "Sí", "Hecha"),
    ("T06", "Lector de matrículas (fotos del móvil) conectado a la app real", "2026-12-10", "2026-12-16", "Boubacar Seck", 8, "T01", "3", "Cámara", "Parcial"),
    ("T07", "Simulador y puente: circuito completo con curl", "2026-12-15", "2026-12-15", "Boubacar Seck", 3, "T04", "4", "No", "Hecha"),
    ("T08", "Gancho en AccessControl: entrada autorizada publica la orden", "2026-12-15", "2026-12-16", "Pere Brau", 5, "T04", "3", "No", "Hecha"),
    ("T09", "ESP32: servo de la barrera y cliente MQTT con TLS", "2026-12-14", "2026-12-16", "Dhruva Mehta", 7, "T04;T05", "2", "Sí", "Parcial"),
    ("T10", "Integración extremo a extremo con varias matrículas", "2026-12-17", "2026-12-18", "Todos", 6, "T06;T07;T08;T09", "3", "Sí", "Parcial"),
    ("T11", "Vídeo del funcionamiento con la barrera física", "2026-12-18", "2026-12-21", "Dhruva Mehta", 3, "T10", "Cierre", "Sí", "Pendiente"),
    ("T12", "Documentación técnica: tecnologías, código y pruebas", "2026-12-14", "2027-01-04", "Pere Brau", 8, "T04", "6", "No", "En curso"),
    ("T13", "Presentación y documento de presentación en APA", "2026-12-21", "2027-01-04", "Boubacar Seck", 6, "T10", "Cierre", "No", "Pendiente"),
    ("T14", "Gantt final, bibliografía y revisión APA", "2027-01-05", "2027-01-06", "Dhruva Mehta", 3, "T12;T13", "Cierre", "No", "Pendiente"),
    ("T15", "Ensayo de la exposición y entrega en Moodle", "2027-01-08", "2027-01-08", "Todos", 2, "T11;T14", "Cierre", "No", "Pendiente"),
]

# Trabajo hecho que no estaba en el plan del 9/12. Se dibuja aparte, en gris, para
# que el Gantt enseñe lo que de verdad se ha hecho sin mezclarlo con lo planificado.
# código, tarea, inicio, fin, responsable
EXTRAS = [
    ("X1", "Seguridad web (CSP, HSTS, fuerza bruta) y SIEM Wazuh", "2026-12-10", "2026-12-10", "Pere Brau"),
    ("X2", "Flujo reserva → entrada → salida arreglado", "2026-12-14", "2026-12-14", "Pere Brau"),
    ("X3", "Horario semanal de los parkings", "2026-12-14", "2026-12-14", "Pere Brau"),
    ("X4", "Roles intermedios y ámbito por parking", "2026-12-14", "2026-12-14", "Pere Brau"),
    ("X5", "Revisión de seguridad y defensas anti inyección", "2026-12-14", "2026-12-14", "Pere Brau"),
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
        if _resto[5] not in ("Hecha", "Parcial", "En curso", "Pendiente"):
            errores.append(f"{cod}: estado desconocido {_resto[5]}")
        if _resto[5] == "Pendiente" and d(fin) < HOY:
            errores.append(f"{cod}: tenía que acabar el {fin} y sigue pendiente: replanificar")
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
                    "Horas", "Depende_de", "Fase_enunciado", "Necesita_hardware", f"Estado_{HOY.isoformat()}"])
        for cod, nom, ini, fin, resp, horas, deps, fase, hw, estado in TAREAS:
            w.writerow([cod, nom, ini, fin, (d(fin) - d(ini)).days + 1, resp, horas, deps, fase, hw, estado])
        for cod, nom, ini, fin, resp in EXTRAS:
            w.writerow([cod, nom + " (fuera del plan)", ini, fin, (d(fin) - d(ini)).days + 1, resp,
                        "", "", "Mejora", "No", "Hecha"])


def dibuja_png():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib.patches import Patch

    inicio, fin = date(2026, 12, 8), date(2027, 1, 10)
    fig, ax = plt.subplots(figsize=(14, 9), dpi=150)
    filas = list(TAREAS) + [None] + list(EXTRAS)   # None = fila separadora
    n = len(filas)

    # Fines de semana y vacaciones de fondo
    dia = inicio
    while dia <= fin:
        if dia.weekday() >= 5:
            ax.axvspan(dia, dia + timedelta(days=1), color="#f0f0f0", zorder=0, lw=0)
        dia += timedelta(days=1)
    ax.axvspan(NADAL[0], NADAL[1] + timedelta(days=1), color="#fde8e8", zorder=0, lw=0)
    ax.text(NADAL[0] + timedelta(days=8), -0.9, "Vacaciones de Navidad (22/12 – 7/1)\nsolo documentación, sin taller",
            ha="center", va="center", fontsize=8.5, color="#b03030")

    MARCA = {"Hecha": "✓ hecha", "Parcial": "◐ parcial", "En curso": "► en curso", "Pendiente": "pendiente"}
    for i, fila in enumerate(filas):
        if fila is None:
            continue
        if len(fila) == 5:   # trabajo fuera del plan
            cod, nom, ini, f, resp = fila
            a, b = d(ini), d(f) + timedelta(days=1)
            ax.barh(i, (b - a).days, left=a, height=0.62, color="#9a9a9a", zorder=2,
                    edgecolor="white", linewidth=0.6)
            ax.text(b + timedelta(hours=6), i, f"✓ {resp.split()[0]}", va="center", fontsize=7.5, color="#444")
            continue
        cod, nom, ini, f, resp, horas, deps, fase, hw, estado = fila
        a, b = d(ini), d(f) + timedelta(days=1)
        hecha = estado == "Hecha"
        ax.barh(i, (b - a).days, left=a, height=0.62, color=COLORES[resp], zorder=2,
                edgecolor="white", linewidth=0.6, alpha=0.45 if hecha else 1.0,
                hatch="////" if estado in ("Parcial", "En curso") else None)
        etiqueta = f"{horas} h" + (" ⚙" if hw != "No" else "") + f"  {MARCA[estado]}"
        ax.text(b + timedelta(hours=6), i, etiqueta, va="center", fontsize=7.5,
                color="#2e7d32" if hecha else "#444")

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
        ax.text(x, -0.75, txt.split()[0], ha="center", va="center", fontsize=7.5, color="#555",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"))
    pie = "   ·   ".join(f"{t.split()[0]} {dia.strftime('%d/%m')}: {t.split(' ', 1)[1]}" for dia, t in hitos)
    fig.text(0.01, 0.01, "Hitos — " + pie, fontsize=8, color="#555")

    hoy = HOY + timedelta(hours=12)
    ax.axvline(hoy, color="#1f6feb", lw=1.6, zorder=3)
    ax.text(hoy, -1.4, f"hoy {HOY.strftime('%d/%m')}", ha="center", fontsize=8, color="#1f6feb", fontweight="bold")

    ax.set_yticks([i for i, f in enumerate(filas) if f is not None])
    ax.set_yticklabels([f"{f[0]}  {f[1]}" for f in filas if f is not None], fontsize=8.5)
    sep = len(TAREAS)
    ax.text(inicio + timedelta(hours=6), sep, "Hecho fuera del plan (mejoras para la presentación)",
            va="center", fontsize=8, color="#666", style="italic")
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

    ax.legend(handles=[Patch(color=c, label=r) for r, c in COLORES.items()]
              + [Patch(color="#9a9a9a", label="Fuera del plan")],
              loc="lower right", fontsize=8, frameon=False, ncol=5)
    ax.set_title(f"Sprint 3 (IOT) · Tarraco Parkings · Grupo 6 · del 9/12/2026 al 8/1/2027   (⚙ = necesita ESP32, servo o cámara · estado a {HOY.strftime('%d/%m')})",
                 fontsize=10.5, loc="left", pad=10)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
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
