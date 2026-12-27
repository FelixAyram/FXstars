"""Huella de voz: aprende el timbre de cada persona y el de lo que vuelve por el parlante, y dice a cuál se parece lo que
entra por el micrófono. Estadística clásica sobre la forma del espectro (cepstrum), sin redes neuronales."""
import numpy as np

N, NC, NB = 1024, 13, 22
_e = 700 * (np.exp(np.linspace(np.log(1 + 120 / 700), np.log(1 + 7000 / 700), NB + 2)) - 1)
_f = np.arange(N // 2 + 1) * 16000 / N
BANCO = np.array([np.interp(_f, _e[i:i + 3], [0, 1, 0], 0, 0) for i in range(NB)])
BANCO /= BANCO.sum(1, keepdims=True)
COS = np.cos(np.pi * np.arange(1, NC + 1)[:, None] * (np.arange(NB) + .5) / NB) * np.sqrt(2 / NB)
VENT = np.hanning(N)


def timbre(y16):
    """Últimos 64 ms a 16 kHz -> 13 números que describen el timbre, sin importar el volumen."""
    return COS @ np.log(BANCO @ np.abs(np.fft.rfft(y16[-N:] * VENT)) ** 2 + 1e-9)


class Armonicos:
    """Cuánto supera la voz al eco del parlante, en dB, mirando solo los armónicos de la nota detectada. La banda puede sonar
    más fuerte en total y aun así la voz se destaca ahí. El eco se recuerda un ratito, por la reverberación de la pieza."""

    def __init__(self, n, fs):
        self.n, self.fs, self.w, self.eco = n, fs, np.hanning(n), np.zeros(n // 2 + 1)

    def mide(self, voz, eco, midi):
        self.eco = np.maximum(np.abs(np.fft.rfft(eco * self.w)) ** 2, .9 * self.eco)
        if midi <= 0:
            return None
        f = 440 * 2 ** ((midi - 69) / 12)
        c = np.rint(np.arange(1, int(min(14, 4500 / f)) + 1) * f * self.n / self.fs).astype(int)
        i = np.concatenate([c - 1, c, c + 1])
        v = np.abs(np.fft.rfft(voz * self.w)) ** 2
        return round(float(10 * np.log10((v[i].sum() + 1e-7) / (self.eco[i].sum() + 1e-7))), 1)


class Modelo:
    """Media y dispersión, con olvido lento."""

    def __init__(self, d=None, tope=3000):
        self.n, self.tope = 0, tope
        self.m, self.v = np.zeros(NC), np.ones(NC)
        try:
            if d and len(d["m"]) == len(d["v"]) == NC:
                self.n, self.m, self.v = min(int(d["n"]), tope), np.array(d["m"], float), np.maximum(np.array(d["v"], float), .02)
        except (KeyError, TypeError, ValueError):
            pass

    def suma(self, x):
        self.n = min(self.n + 1, self.tope)
        k = 1 / self.n
        d = x - self.m
        self.m = self.m + k * d
        self.v = (1 - k) * (self.v + k * d * d) if self.n > 1 else np.ones(NC)

    def ver(self, x):
        v = self.v + .05
        return float(-.5 * ((x - self.m) ** 2 / v + np.log(v)).sum())

    def dict(self):
        return dict(n=self.n, m=[round(float(x), 3) for x in self.m], v=[round(float(x), 3) for x in self.v])


class Huella:
    LISTA = 250                              # mediciones para confiar: unos segundos de voz

    def __init__(self, voz=None, parlante=None):
        self.voz, self.par = Modelo(voz), Modelo(parlante and dict(parlante, n=min(parlante.get("n", 0), 400)), 1500)
        self.l = 0.0

    @property
    def lista(self):
        return self.voz.n >= self.LISTA and self.par.n >= self.LISTA

    def mira(self, x):
        """> 0 si se parece más a la persona que al parlante (suavizado, unas 9 mediciones)."""
        self.l += .2 * (max(-25.0, min(25.0, self.voz.ver(x) - self.par.ver(x))) - self.l)
        return self.l


PASOS = np.arange(-60, 61, 2)                # corrimientos que se prueban, de a 20 ms: hasta 1,2 s para cada lado
CERCA, LEJOS = abs(PASOS) <= 6, abs(PASOS) >= 16


def silabas_disco(orig, inst):
    """Cómo suena la voz del disco cada 20 ms (6 números de timbre, sin la media) y dónde hay voz. orig, inst: (n,2) a 48 kHz."""
    nf, w, out = len(orig) // 960, np.hanning(3 * N), []
    for a in range(0, nf, 500):
        b = min(nf, a + 500)
        i0, i1 = max(0, a * 960 - 1536), min(len(orig), b * 960 + 1536)
        v = (np.asarray(orig[i0:i1], np.float32) - np.asarray(inst[i0:i1], np.float32)).mean(1)
        v = np.pad(v, (max(0, 1536 - a * 960), 4000))
        v = np.lib.stride_tricks.sliding_window_view(v, 3 * N)[::960][:b - a]
        out.append(np.log((np.abs(np.fft.rfft(v * w, axis=1)[:, :N // 2 + 1]) ** 2) @ BANCO.T + 1e-9))
    e = np.concatenate(out)
    n = np.log(np.exp(e).sum(1))
    on = n > np.percentile(n, 99.5) - 8
    c = (e @ COS.T)[:, :6]
    if on.sum() > 50:
        c = (c - c[on].mean(0)) / (c[on].std(0) + 1e-6)
    return c.astype(np.float32), on.astype(np.float32)


class Silabas:
    """Rap: ¿dice la misma letra que el disco, a tiempo? No reconoce palabras: compara la forma del sonido, y exige que se parezca
    más en su momento que corrida. Un verso solo no alcanza para saberlo; con varios sí."""
    MIN = 5                                  # versos antes de opinar

    def __init__(self, disco):
        self.B, self.wb = disco
        self.A, self.k = np.zeros((len(self.B), 6)), np.zeros(len(self.B))
        self.c, self.p, self.n = np.zeros(len(PASOS)), 0.0, 0

    def suma(self, t, x):
        i = int(t / .02 + .5)
        if 0 <= i < len(self.k):
            self.A[i] += np.asarray(x[:6])
            self.k[i] += 1

    def verso(self, a, b):
        """Terminó un verso: devuelve el parecido acumulado, o None si todavía no se puede saber."""
        i = np.arange(max(0, int(a / .02)), min(int(b / .02), len(self.k) - 1))
        on = self.k > 0
        if len(i) < 40 or on[i].mean() < .3 or on.sum() < 100:
            return self.valor()
        q = self.A[on] / self.k[on][:, None]
        m, d = q.mean(0), q.std(0) + 1e-6
        S = []
        for k in PASOS:
            j = np.clip(i + k, 0, len(self.k) - 1)
            w = on[j] * self.wb[i]
            x, y = (self.A[j] / np.maximum(1, self.k[j])[:, None] - m) / d, self.B[i]
            S.append((w * (x * y).sum(1)).sum() / (np.sqrt((w * (x * x).sum(1)).sum() * (w * (y * y).sum(1)).sum()) + 1e-6))
        r = np.sqrt(len(i)) / 9
        self.c, self.p, self.n = .9 * self.c + r * np.array(S), .9 * self.p + 1, self.n + 1
        return self.valor()

    def valor(self):
        if self.n < self.MIN:
            return None
        c = self.c / self.p
        return float(c[CERCA].max() - c[LEJOS].mean())
