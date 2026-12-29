"""Puntaje en vivo. 10.000 puntos: 9.000 por afinación y 1.000 por versos completos.

Cada nota vale según cuán cerca estuviste: clavada suma todo, cerca suma una parte, lejos no suma.
La octava es libre (cantá una más abajo si el tema te queda alto), pero el dibujo es fiel: si
estás abajo de la nota se ve abajo."""
import numpy as np

from .huella import Silabas

RIT0, RIT1, PISO = .02, .06, .4     # rap: parecido con el disco de quien dice otra cosa y de quien lo dice bien, y cuánto vale decir otra cosa
CLARA = .35                      # claridad mínima para creerle al detector
# error (semitonos) que vale todo, error que ya no vale nada, parte de la nota que hay que cubrir, puntos para aprobar
LEVELS = {
    "calentar": (.9, 2.0, .6, 3500), "facil": (.65, 1.5, .7, 4000), "normal": (.45, 1.1, .8, 5000),
    "dificil": (.32, .8, .9, 5500), "experto": (.2, .55, .95, 6000)}
RANGOS = [(9000, "Leyenda"), (8000, "Superestrella"), (6500, "Estrella"), (5000, "Cantante de gira"),
          (3500, "Voz del barrio"), (1500, "Cantante de ducha"), (0, "Calentando la garganta")]


class Player:
    def __init__(self, i, lines, level, auto, mic=None, who=None, pid=None):
        """i: puesto; mic: micrófono que usa; who: parte que le toca (0 = todo)."""
        self.i, self.mic, self.pid = i, i if mic is None else mic, pid
        who = i + 1 if who is None else who
        self.a, self.b, self.need, self.pasa = LEVELS.get(level, LEVELS["normal"])
        if auto:                                            # notas medidas del audio: un poco menos exactas que una partitura
            self.b *= 1.2
        self.lines = [l for l in lines if l["who"] in (0, who)]
        self.notes = []
        for li, l in enumerate(self.lines):
            for n in l["notes"]:
                if n["t"] == "f":
                    continue
                w = 2.0 if n["t"] in ("g", "rg") else .5 if n.get("q") else 1.0
                # [inicio, fin, nota, peso, verso, ganado (s), dudosa, cantado (s), errores, tiempo pasado]
                self.notes.append([n["s"], n["e"], n.get("p") if n["t"] in ("n", "g") else None, w, li, 0.0, bool(n.get("q")), 0.0, [], 0.0, n.get("cv")])
        self.total = sum((n[1] - n[0]) * n[3] for n in self.notes) or 1.0
        self.lt = [0.0] * len(self.lines)
        for n in self.notes:
            self.lt[n[4]] += (n[1] - n[0]) * n[3]
        self.nl = sum(1 for t in self.lt if t > 0) or 1
        self.disco = None                                   # cómo suena la letra en el disco (solo para rap)
        con = {n[4] for n in self.notes if n[2] is not None}
        self.rapea = [i for i in range(len(self.lines)) if self.lt[i] and i not in con]
        if len(self.rapea) < 8:                             # unos gritos sueltos no son un rap
            self.rapea = []
        self.reset()

    def reset(self, t=0.0):
        for n in self.notes:
            n[5], n[7], n[8], n[9] = 0.0, 0.0, [], 0.0
        self.lg = [0.0] * len(self.lines)
        self.k = 0
        self.kn = next((i for i, n in enumerate(self.notes) if n[1] > t), len(self.notes))      # próxima nota sin calificar
        self.li = next((i for i, l in enumerate(self.lines) if l["e"] > t), len(self.lines))
        self.last = None
        self.pts = self.bonus = 0.0
        self.combo = self.best = self.gold = self.perfect = 0
        self.nc = self.nbest = 0                            # racha de notas seguidas
        self.gr = [0, 0, 0, 0, 0]                           # notas: sin cantar, errada, casi, bien, clavada
        self.near = self.voiced = self.tot = 0.0
        self.lh = (-9.0, None, 0.0, 0.0)                    # último acierto: tiempo, nota, altura, valor
        self.oct = {}                                       # en qué octava viene cantando
        self.hist = {}                                      # semitono real de la voz -> [segundos, segundos afinados]
        self.desv = []                                      # desvíos con signo, para los consejos
        self.held = self.hm = 0.0
        self.sil, self.rit = None, 1.0
        self.kr = next((i for i, k in enumerate(self.rapea) if self.lines[k]["e"] > t), len(self.rapea))
        self.ritmo = []

    def copiar(self, o):
        """Sigue con los puntos de otra partida (cambió la letra o el nivel en medio del tema)."""
        for k in ("pts", "bonus", "combo", "best", "gold", "perfect", "nc", "nbest", "gr", "near", "voiced", "tot", "oct", "hist", "desv", "sil", "rit", "ritmo"):
            setattr(self, k, getattr(o, k))

    def score(self):
        return int(round(min(9000, self.pts) + self.bonus))

    def toca(self, t):
        """¿Le toca cantar cerca de este momento? Para repartir un micrófono entre varios."""
        for j in range(max(0, self.k - 1), len(self.notes)):
            n = self.notes[j]
            if n[0] - .15 > t:
                return False
            if t < n[1] + .15:
                return True
        return False

    def _error(self, midi, p, dt):
        """Semitonos que faltan (−) o sobran (+) y altura a dibujar, en la octava en que viene cantando."""
        e = (midi - p + 6) % 12 - 6
        o = round((midi - e - p) / 12)
        for k in self.oct:
            self.oct[k] *= 1 - dt / 6
        if abs(e) <= self.b:
            self.oct[o] = self.oct.get(o, 0) + dt
            return e, p + e
        if self.oct:                                        # lejos: se muestra dónde está de verdad, no en la octava más cómoda
            r = midi - 12 * max(self.oct, key=self.oct.get) - p
            if abs(r) < 13:
                return r, p + r
        return e, p + e

    def feed(self, t, midi, clar, db, active):
        """Una medición de la voz. Devuelve (nota dibujada, valor 0..1, error o None) para la interfaz."""
        dt = 0.0107 if self.last is None else max(0.0, min(.05, t - self.last))
        self.last = t
        ns = self.notes
        while self.k < len(ns) and ns[self.k][1] <= t:
            self.k += 1
        n = ns[self.k] if self.k < len(ns) and ns[self.k][0] <= t else None
        sung = active and midi > 0
        firme = False
        if sung:                                            # solo notas sostenidas, no saltos sueltos del detector
            self.held = self.held + dt if abs(midi - self.hm) < 1 else 0.0
            self.hm += .3 * (midi - self.hm) if self.held else midi - self.hm
            firme = self.held > .12 and clar > .6 and 33 < self.hm < 90
            if firme:
                h = self.hist.setdefault(int(round(self.hm)), [0.0, 0.0])
                h[0] += dt
        if n is None:
            if not sung:
                return 0, 0, None
            o = max(self.oct, key=self.oct.get) if self.oct else 0
            return midi - 12 * o, 0, None
        self.tot += dt
        n[9] += dt
        v, show, err = 0.0, midi if sung else 0, None
        if n[2] is None:
            v = self.rit if active else 0.0
        elif sung:
            err, show = self._error(midi, n[2], dt)
            if n[10]:                                       # la nota se mueve: también vale seguir la curva que se ve en pantalla
                x = max(0.0, min(1.0, (t - n[0]) / max(.01, n[1] - n[0]))) * (len(n[10]) - 1)
                i = min(int(x), len(n[10]) - 2)
                c = n[10][i] + (n[10][i + 1] - n[10][i]) * (x - i)
                if abs(err - c) < abs(err):
                    err -= c
            if abs(err) > self.a and self.k and t - n[0] < .1 and ns[self.k - 1][2] is not None and n[0] - ns[self.k - 1][1] < .08:
                e2 = (midi - ns[self.k - 1][2] + 6) % 12 - 6            # todavía viene de la nota anterior
                if abs(e2) < abs(err):
                    err, show = e2, n[2] + e2
            v = max(0.0, min(1.0, (self.b - abs(err)) / (self.b - self.a)))
            if n[6]:                                        # la app no está segura de esta nota: no castiga
                v = max(v, .5 if abs(err) < 2.5 else .25)
            n[8].append(err)
            if v > 0:
                self.lh = (t, self.k, show, v)
            if firme and not n[6]:
                if v >= .5:
                    self.hist[int(round(self.hm))][1] += dt
                if abs(err) < 2.5:
                    self.desv.append(err)
        elif active and self.lh[1] == self.k and t - self.lh[0] < .14:
            show, v = self.lh[2], self.lh[3]                # consonante en medio de la nota: no la corta
        if sung or v:
            self.voiced += dt
            n[7] += dt
        if v:
            self.near += dt * v
            dur = n[1] - n[0]
            g = min(dt * v / self.need, dur - n[5])
            if g > 0:
                n[5] += g
                self.pts += 9000 * g * n[3] / self.total
                self.lg[n[4]] += g * n[3]
                if n[3] > 1 and n[5] >= dur * .98 > n[5] - g:           # recién completada
                    self.gold += 1
        return show, v, err

    def silaba(self, t, x):
        """Guarda cómo suena la voz en este momento, para comparar los versos de rap con el disco."""
        if self.disco is not None and self.rapea:
            self.sil = self.sil or Silabas(self.disco)
            self.sil.suma(t, x)

    def compas(self, t):
        """Versos de rap que ya se pueden comparar (hace falta oír un poco más allá del final). Ante la duda, vale todo."""
        while self.kr < len(self.rapea) and self.lines[self.rapea[self.kr]]["e"] + 1.3 < t:
            l = self.lines[self.rapea[self.kr]]
            self.kr += 1
            if self.sil:
                q = self.sil.verso(l["s"], l["e"])
                if q is not None:
                    f = max(0.0, min(1.0, (q - RIT0) / (RIT1 - RIT0)))
                    self.rit = PISO + (1 - PISO) * f
                    self.ritmo.append(f)

    def notes_done(self, t):
        """Notas que terminaron: calificación (0 a 4), desvío con signo y racha."""
        ev = []
        while self.kn < len(self.notes) and self.notes[self.kn][1] + .06 < t:
            n = self.notes[self.kn]
            r = n[5] / max(.01, n[1] - n[0])
            d = float(np.median(n[8])) if n[8] else 0.0
            g = 4 if r >= .9 else 3 if r >= .65 else 2 if r >= .3 else 1 if n[7] > .25 * (n[1] - n[0]) else 0
            self.gr[g] += 1
            self.nc = self.nc + 1 if g >= 3 else self.nc if g == 2 else 0
            self.nbest = max(self.nbest, self.nc)
            ev.append(dict(pl=self.i, k=self.kn, s=round(n[0], 3), g=g, d=round(d, 1), c=self.nc, o=n[3] > 1, q=n[6]))
            self.kn += 1
        return ev

    def lines_done(self, t):
        """Versos que terminaron desde la última vez, con su calificación."""
        self.compas(t)
        ev = []
        while self.li < len(self.lines) and self.lines[self.li]["e"] + .12 < t:
            tt = self.lt[self.li]
            if tt > 0:
                r = self.lg[self.li] / tt
                self.bonus += 1000 / self.nl * max(0.0, min(1.0, (r - .3) / .6))
                self.combo = self.combo + 1 if r >= .6 else 0
                self.best = max(self.best, self.combo)
                if r >= .92:
                    self.perfect += 1
                a, b = self.lines[self.li]["s"], self.lines[self.li]["e"]
                es = [e for n in self.notes if n[4] == self.li for e in n[8]]
                ev.append(dict(pl=self.i, r=round(r, 2), g=6 if r >= .92 else 5 if r >= .78 else 4 if r >= .6 else 3 if r >= .4 else 2 if r >= .2 else 1 if es else 0,
                               d=round(float(np.median(es)), 1) if es else 0, combo=self.combo, t=round(b - a, 1)))
            self.li += 1
        return ev

    def result(self):
        self.notes_done(1e9)
        s = self.score()
        d = np.array(self.desv) if self.desv else np.zeros(0)
        return dict(score=s, acc=round(100 * self.near / self.tot) if self.tot else 0, combo=self.best, gold=self.gold,
                    golds=sum(1 for n in self.notes if n[3] > 1), perfect=self.perfect, lines=self.nl,
                    sang=round(100 * min(1, self.voiced / self.tot)) if self.tot else 0,
                    cents=round(float(np.median(np.abs(d))) * 100) if len(d) else None,
                    sesgo=round(float(np.median(d)) * 100) if len(d) > 40 else None,
                    temblor=round(float(np.percentile(d, 75) - np.percentile(d, 25)) * 50) if len(d) > 40 else None,
                    notas=self.gr, racha=self.nbest, hist={str(k): [round(x, 2) for x in v] for k, v in sorted(self.hist.items()) if v[0] > .15},
                    ritmo=round(100 * float(np.mean(self.ritmo))) if len(self.ritmo) > 3 else None, pasa=self.pasa, ok=s >= self.pasa, stars=min(5, sum(s >= k for k in (1500, 3500, 5500, 7000, 8500))),
                    rank=next(n for k, n in RANGOS if s >= k))


def dificultad(notas):
    """0 (tranquilo) a 1 (bravo): notas por segundo, saltos y rango. notas: [inicio, fin, midi]"""
    ns = [n for n in notas if n[2] is not None]
    if len(ns) < 12:
        return .4
    p = np.array([n[2] for n in ns], float)
    ritmo = len(ns) / max(1.0, sum(n[1] - n[0] for n in ns))
    salto = np.array([abs(b[2] - a[2]) for a, b in zip(ns, ns[1:]) if b[0] - a[1] < 1] or [0])
    rango = np.percentile(p, 95) - np.percentile(p, 5)
    c = lambda x: float(min(1, max(0, x)))
    return .35 * c((ritmo - 2) / 3) + .3 * c((salto.mean() - 1.2) / 2.3) + .35 * c((rango - 7) / 11)


AYUDA = 4                             # cuánto se afloja el margen cuando el timbre es el de la persona
TOPE = 4.5                              # más que esto taparía a quien canta bajito
PASO, PASO_T = -4.0, -4.0               # medido con grabaciones reales y simuladas: sin y con el timbre aprendido
SOLO = (12.0, 8.0)                      # rap con parlante: dB bajo lo más fuerte y dB sobre el eco para creer que suena la persona
RESTO = (5.0, 11.0)                     # celular: dB sobre lo que queda de la música, con nota y sin nota, para creer que es la persona
CERCA_ARM = 7.0
UMBRAL = 0.0                            # con la medida por armónicos: desde acá es la persona y no el parlante


class Game:
    """jug: [dict(pid, mic, who)] en orden. Varios pueden compartir micrófono: cada medición va a quien le toca."""

    def __init__(self, lines, jug, level, auto, gates, bleed=True, margen=(-9, -9), adapta=False):
        self.p = [Player(i, lines, level, auto, j["mic"], j["who"], j.get("pid")) for i, j in enumerate(jug)]
        self.gate, self.bleed, self.margen = gates, bleed, list(margen)
        self.db = [-120.0, -120.0]
        self.vers = sorted((l["s"] - .5, l["e"] + .8) for l in lines)
        self.cuela = [[], []]                # cuánto pasa del parlante, por encima de lo estimado, cuando nadie canta
        self.floor = [-60.0, -60.0]          # ruido de la habitación, medido en vivo
        self.t = 0.0
        self.alto = [-120.0, -120.0]
        self.huella = [None, None]           # timbre de quien canta en cada micrófono (app/huella.py)
        self.adapta = adapta                 # compara con lo que queda después de limpiar, y no con toda la música que vuelve
        self.queda = [[[], [], None, 0] for _ in (0, 1)]       # últimas mediciones contra el eco, en total y en los armónicos; base; cuántas
        self.junta = [[0.0, 0.0, 9], [0.0, 0.0, 9]]      # evidencia de esta nota: valor, altura, mediciones sin nota

    def base(self, i, sobre, arm):
        """Cuánto queda de la música después de limpiarla, en dB contra el eco. Con el volumen alto la voz queda muy por debajo de la
        música y aun así se destaca de ese resto. Sale de los momentos más callados de los últimos 20 segundos."""
        q = self.queda[i]
        q[0].append(sobre)
        if arm is not None:
            q[1].append(arm)
        q[3] += 1
        if q[3] % 25 == 0:
            del q[0][:-1900], q[1][:-1200]
            if len(q[0]) > 250 and len(q[1]) > 40:
                a, b = (sorted(z)[len(z) // 4] for z in q[:2])
                a = min(0.0, a)
                q[2] = a, min(0.0, b, a + CERCA_ARM)        # si canta sin pausas, los armónicos medidos son casi todos suyos
        return q[2]

    def destaca(self, i, midi, sobre, arm):
        """Lo mismo que persona(), contra lo que queda de la música. Una nota nueva empieza con la duda en contra, y un golpe suelto no
        alcanza: tiene que sostenerse. Medido con grabaciones de un celular a volumen máximo."""
        d = .6 * max(-20.0, min(RESTO[0] + 6, sobre)) + .4 * max(-20.0, min(RESTO[0] + 6, arm)) - RESTO[0]
        j = self.junta[i]
        j[0] = d - 3 if abs(midi - j[1]) > 1.5 or j[2] > 6 else j[0] + .2 * (d - j[0])
        j[1], j[2] = midi, 0
        return j[0]

    def persona(self, i, midi, sobre, arm, h, x, t):
        """Cuánto se parece esta nota a alguien cantando y no al parlante. Tres pistas: cuánto supera al eco en total, cuánto lo
        supera justo en los armónicos de la nota, y el timbre. Se junta mientras la nota se sostiene."""
        c = lambda v: max(-20.0, min(25.0, v))
        d = .37 * c(sobre) + .63 * c(arm) - PASO
        if h and h.lista:
            d = .6 * c(sobre) + .4 * c(arm) + .54 * max(-25.0, min(25.0, h.voz.ver(x) - h.par.ver(x))) - PASO_T
        j = self.junta[i]
        j[0] = d if abs(midi - j[1]) > 1.5 or j[2] > 6 else j[0] + .12 * (d - j[0])
        j[1], j[2] = midi, 0
        return j[0]

    def frame(self, f):
        """f: (micrófono, tiempo, nota, claridad, nivel dB, eco estimado dB)"""
        i, t, midi, clar, db = f[:5]
        self.db[i] = db
        self.t = max(self.t, t) if t > self.t - 1 else t
        ps = [p for p in self.p if p.mic == i]
        if not ps:
            return None
        gate = min(self.gate[i], -60.0)     # la compuerta de los ajustes es para lo que se oye: acá dejaba afuera al que canta bajito
        fl = self.floor[i]
        self.floor[i] = min(gate + 3, max(-85.0, fl + (.12 * (db - fl) if db < fl else .004)))      # con tope: cantar sin pausas no es ruido
        act = db > max(gate, self.floor[i] + 9) and (clar > CLARA or db > self.floor[i] + 20)
        if len(f) > 5 and self.margen[i] > -9 and f[5] > -80:       # es la música que vuelve por el parlante, no una voz
            c = self.cuela[i]
            if not any(a < t < b for a, b in self.vers):
                if midi <= 0 or len(f) < 8 or f[7] is None or self.junta[i][0] < 0:       # si el que suena es una persona, no es lo que se cuela
                    c.append(db - f[5])
                    del c[:-400]
            m = self.margen[i]
            if len(c) > 60:                                 # aprendido en este tema: el cuarto y el volumen cambian
                m = max(m, min(TOPE, sorted(c)[int(len(c) * .9)] + 1))
            sobre = db - f[5]
            b = self.base(i, sobre, f[7] if len(f) > 7 and midi > 0 and clar > CLARA else None) if self.adapta else None
            piso = b[0] if b else 0.0
            if b:
                m = min(m, piso + RESTO[1])
            h = self.huella[i] if len(f) > 6 and f[6] is not None else None
            if h:
                x = np.asarray(f[6])
                if sobre < (min(2, piso + 3) if b else 2) and (len(f) < 8 or f[7] is None or f[7] < 0):
                    h.par.suma(x)                           # esto seguro es el parlante
                elif act and sobre > (min(13, piso + 16) if b else 13) and clar > .45:
                    h.voz.suma(x)                           # y esto, seguro la persona
                if h.lista:
                    q = h.mira(x)
                    m = m - AYUDA if q > 0 else min(TOPE + 3, m + min(3, -.6 * q))
            if len(f) > 7 and f[7] is not None and midi > 0 and clar > CLARA:
                act = act and (self.destaca(i, midi, sobre - b[0], f[7] - b[1]) if b else self.persona(i, midi, sobre, f[7], h, f[6], t)) >= UMBRAL
            else:
                self.junta[i][2] += 1
                if sobre < m:
                    act = False
        elif len(f) > 6 and f[6] is not None and self.huella[i] and act and clar > .5 and f[5] <= -80:
            self.huella[i].voz.suma(np.asarray(f[6]))       # con auriculares todo lo que entra es la persona
        if clar < CLARA:
            midi = 0.0
        # si el otro canta mucho más fuerte, lo que entra acá es su voz filtrándose
        if act and self.bleed and any(p.mic != i for p in self.p) and self.db[1 - i] - db > 14:
            act = False
        q = [p for p in ps if p.toca(t)] or ps[:1]
        for p in ps:
            if p not in q:
                p.last = t
        self.alto[i] = max(db, self.alto[i] - .12)          # lo más fuerte de hace un rato (baja 11 dB por segundo)
        if act and len(f) > 6 and f[6] is not None and db > self.alto[i] - SOLO[0] and (f[5] <= -80 or db - f[5] > min(SOLO[1], self.queda[i][2][0] + 12 if self.adapta and self.queda[i][2] else SOLO[1])):
            for p in q:                                     # en los huecos entre sílabas se cuela el disco: ahí no se compara
                p.silaba(t, f[6])
        r = [p.feed(t, midi, clar, db, act) for p in q]
        show, v, err = max(r, key=lambda x: x[1])
        return [i, round(t, 3), round(show, 2), round(v, 2), None if err is None else round(err, 1)]
