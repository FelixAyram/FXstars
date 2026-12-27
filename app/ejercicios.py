"""Calentar motores: ejercicios cortos con piano, hechos en la PC. No necesitan internet."""
import os

import numpy as np

FS = 48000
# nombre, descripción, sílabas, notas de cada vuelta (semitonos desde la base), segundos por nota
LISTA = {
    "ej_zumbido": ("Zumbido", "Notas largas con la boca cerrada: «mmm». Despierta la voz sin forzarla.", ["Mmm"], [0, 2, 4, 2, 0], 1.6),
    "ej_escalera": ("Escalera", "Cinco notas que suben y bajan. Cada vuelta arranca un poquito más arriba.", ["Do", "Re", "Mi", "Fa", "Sol", "Fa", "Mi", "Re", "Do"], [0, 2, 4, 5, 7, 5, 4, 2, 0], .62),
    "ej_largas": ("Notas largas", "Sostené cada nota pareja, sin que tiemble.", ["Aaa"], [0, 4, 7, 4], 3.0),
    "ej_saltos": ("Saltos", "De la nota base a otra más lejos, y volver. Afina el oído.", ["Na"], [0, 4, 0, 5, 0, 7, 0], .85),
    "ej_trabalenguas": ("Boca suelta", "Rapidito y claro: suelta la lengua y los labios.", ["Bri", "ri", "bro", "ro", "bri", "ri", "bro"], [0, 2, 4, 2, 4, 2, 0], .36)}
VUELTAS = 6


def _piano(m, d, brillo=1.0):
    t = np.arange(int(FS * (d + .5))) / FS
    f = 440 * 2 ** ((m - 69) / 12)
    y = sum(np.sin(2 * np.pi * f * h * t) * np.exp(-t * (1.2 + .7 * h)) * a for h, a in ((1, 1), (2, .5 * brillo), (3, .28 * brillo), (4, .14 * brillo), (5, .07 * brillo)))
    return y * np.minimum(1, t / .004) * np.minimum(1, (t[-1] - t) / .1)


def armar(k, base, carpeta):
    """Escribe a.f32 (con la melodía guía) e i.f32 (solo acordes). Devuelve (título, versos, duración)."""
    nom, _, sil, ns, paso = LISTA[k]
    vuelta = len(ns) * paso
    descanso = max(1.6, paso * 2)
    dur = 3 + VUELTAS * (vuelta + descanso) + 1
    n = int(FS * dur)
    guia, fondo = np.zeros(n), np.zeros(n)

    def pon(y, t, x, g):
        a = int(t * FS)
        x = x[:max(0, n - a)]
        y[a:a + len(x)] += x * g
    lineas, t = [], 3.0
    for v in range(VUELTAS):
        b = base + (v if v < 4 else 6 - v)
        for i in (0, 4, 7):                                 # acorde de entrada, da el tono
            pon(fondo, t - 1.2, _piano(b + i - 12, 1.0, .6), .13)
        pon(guia, t - 1.2, _piano(b, .6), .16)
        notas = []
        for j, x in enumerate(ns):
            s = t + j * paso
            if j % 4 == 0:
                for i in (0, 7, 12):
                    pon(fondo, s, _piano(b + i - 12, paso * 2, .5), .09)
            pon(guia, s, _piano(b + x, paso), .2)
            notas.append(dict(s=round(s, 3), e=round(s + paso * .9, 3), p=float(b + x), t="n", x=sil[j % len(sil)] + " "))
        lineas.append(dict(s=notas[0]["s"], e=notas[-1]["e"], who=0, notes=notas))
        t += vuelta + descanso
    for f, y in (("a.f32", fondo + guia), ("i.f32", fondo)):
        np.repeat(np.tanh(y)[:, None], 2, 1).astype(np.float32).tofile(os.path.join(carpeta, f))
    return nom, lineas, dur
