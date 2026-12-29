"""Motor de audio: corre en su propio proceso para que la interfaz nunca lo corte.

Habla con el servidor por un Pipe: recibe órdenes (dict con "c") y manda telemetría
~60 veces por segundo (posición, niveles, notas cantadas)."""
import collections
import gc
import math
import os
import re
import sys
import threading
import time
import traceback
import wave

import numpy as np

from . import calibrar
from .datos import celular
from .dsp import (B, DEC, DEFAULTS, FS, NYIN, PART, Reverb, VoiceState, delay_block, empalmar, limitar, limiter, mix_guia, mix_song, empalme, SALTO, resample_read)
from .huella import Armonicos, timbre

RSZ = 1 << 16
HS = 1 << 18            # 5,4 s de memoria de lo que sonó y de lo que entró
DRY = 864               # demora propia del procesado de la voz (18 ms, medida en test_grabacion)


def mix_rec(r, g):
    m, v, _ = capas(r, g)
    return limitar(m + v)


def capas(r, g):
    """Las partes de la mezcla final por separado: (pista sin cantante, voces con sus efectos, cantante del disco). cada voz se adelanta su latencia para caer justo sobre la música que
    escuchabas al cantar, se iguala con el volumen de la música y se le ponen los efectos. Sumadas dan la mezcla."""
    M = (r["m"] if isinstance(r["m"], np.ndarray) else np.concatenate(r["m"])).astype(np.float64)
    n = len(M) // B
    M = M[:n * B]
    rms = lambda x: np.sqrt((x.reshape(n, -1) ** 2).mean(1))
    send, dels = np.zeros(n * B), np.zeros(n * B)
    base, canta = rms(M), np.zeros(n, bool)
    O = r["o"][:n * B].astype(np.float64) / 32767 * 2 - M if r.get("o") is not None else None     # lo que tiene el disco y no la pista
    M *= r.get("mus", .75)                        # la música un poco atrás: lo que importa es quien canta
    if O is not None:
        O *= r.get("mus", .75)
    W = np.zeros_like(M)
    for i in (0, 1):
        if not r["lat"][i]:
            continue
        z = np.zeros((B, 2), np.float32)
        V = (r["v"][i][:n * B] if isinstance(r["v"], np.ndarray) else np.concatenate([b[i] if b[i] is not None else z for b in r["v"][:n]])).astype(np.float64)
        k = int(max(0, np.median(r["lat"][i]) + DRY))
        V = np.concatenate([V[k:], np.zeros((min(k, len(V)), 2))])
        a = rms(V[:, 0])
        on = a > max(10 ** (-46 / 20), a.max() * .06)
        if not on.any():
            continue
        canta |= on
        mus = np.sqrt((base[on] ** 2).mean())
        voz = np.sqrt((a[on] ** 2).mean())
        V *= min(6.0, max(.2, 1.3 * max(mus, .03) / voz))
        ab = np.convolve(on, np.ones(75), "same") > 0       # entre frase y frase baja solo: ahí nada más hay parlante y ambiente
        ab = np.convolve(np.r_[np.full(18, ab[0]), ab, np.full(18, ab[-1])], np.ones(37) / 37, "valid")
        V *= np.interp(np.arange(n * B), np.arange(n) * B + B / 2, .2 + .8 * ab)[:, None]
        pan, rev, dly = r["p"][i]
        W[:, 0] += V[:, 0] * min(1.0, 1 - pan)
        W[:, 1] += V[:, 0] * min(1.0, 1 + pan)
        send += V[:, 1] * rev
        dels += V[:, 1] * dly
    L, R = W[:, 0].copy(), W[:, 1].copy()
    rv, eco = Reverb(), bool(dels.any())
    dl, dls = np.zeros((2, FS * 2)), np.array([float(FS * 2)])
    for j in range(0, n * B, B):
        q = slice(j, j + B)
        rv.run(send[q], g["rev_size"], g["rev_damp"], L[q], R[q])
        if eco:
            delay_block(dels[q], dl, dls, g["del_time"], g["del_fb"], L[q], R[q])
    W = np.stack([L, R], 1)
    if canta.any():                                # siempre a un volumen parejo, suene como suene el tema
        k = min(3.0, max(.5, .15 / (np.sqrt((rms(M + W)[canta] ** 2).mean()) + 1e-9)))
        M *= k
        W *= k
        if O is not None:
            O *= k
    return M, W, O


HAN = np.hanning(1 << 17)


PRUEBA = np.concatenate([np.sin(2 * np.pi * f * np.arange(9600) / FS) * np.exp(-np.arange(9600) / 2600) * np.minimum(1, np.arange(9600) / 200) * .22
                         for f in (523.25, 659.26, 783.99)])




class Input:
    """Un dispositivo de entrada. Varios jugadores pueden compartirlo (canal izq/der)."""

    def __init__(self, sd, dev, exclusive):
        info = sd.query_devices(dev)
        self.ch = max(1, min(2, info["max_input_channels"]))
        self.ring = np.zeros((3, RSZ))         # 0 mezcla, 1 izq, 2 der
        self.w = 0
        self.emp = np.zeros((2, 5))            # empalme de los saltos, por canal
        self.celu = celular(info["name"])
        self.techo = 0                         # bloques que llegaron ya recortados
        self.sd, self.dev, self.ex = sd, dev, exclusive
        self.abrir()

    def abrir(self):
        self.stream = self.sd.InputStream(device=self.dev, channels=self.ch, samplerate=FS, blocksize=B, dtype="float32",
                                          latency="low", callback=self.cb, extra_settings=_extra(self.sd, self.dev, self.ex))
        self.stream.start()
        self.lat = self.stream.latency

    def cb(self, data, n, t, status):
        i = self.w & (RSZ - 1)
        a, b = data[:, 0], data[:, -1]
        if np.count_nonzero(np.abs(a) > .985) > 2:
            self.techo += 1
        if self.celu:
            x, a = a.astype(np.float64), np.empty(n)
            empalmar(x, self.emp[0], a)
            if self.ch > 1:
                x, b = b.astype(np.float64), np.empty(n)
                empalmar(x, self.emp[1], b)
            else:
                b = a
        k = min(n, RSZ - i)
        for row, v in ((0, (a + b) * 0.5), (1, a), (2, b)):
            self.ring[row, i:i + k] = v[:k]
            if k < n:
                self.ring[row, :n - k] = v[k:]
        self.w += n

    def close(self):
        try:
            self.stream.abort()
            self.stream.close()
        except Exception:
            pass


CAE = .985 ** np.arange(B)


class Reader:
    """Lee un Input al ritmo de la salida, corrigiendo la deriva entre relojes.

    El colchón se elige una sola vez, mirando un segundo cuánto varía la llegada, y después el
    retardo queda quieto: si se moviera, el anti-eco tendría que perseguirlo y nunca aprendería el cuarto."""
    PRUEBA = FS // B

    def __init__(self, inp, chan, margin):
        self.i, self.chan, self.margin = inp, chan, margin
        self.r = None
        self.fill = self.meta = 0.0
        self.drift = 0.0                       # diferencia entre relojes, aprendida
        self.under = 0
        self.saltos = 0                        # veces que cambió el retardo de golpe
        self.f0 = []
        self.lleno = 0                         # bloques seguidos con demasiado guardado
        self.fin, self.corr = (0.0, 0.0), 0.0  # últimas muestras y empalme al saltar
        self.buf = np.zeros(B)

    def read(self):
        s = self.saltos
        y = self.leer()
        if self.saltos != s and self.r is not None:            # cambió de lugar: sigue la onda desde donde venía
            a, b = self.fin
            self.corr += b + .5 * (b - a) - (y[0] + self.corr)
        self.fin = float(y[-2]) + self.corr * .985 ** (B - 2), float(y[-1]) + self.corr * .985 ** (B - 1)
        if abs(self.corr) > 1e-6:
            y += self.corr * CAE
            self.corr *= .985 ** B
        return y

    def leer(self):
        w = self.i.w
        if self.r is None:
            if w < B + self.margin + 1500:
                self.buf[:] = 0
                return self.buf
            self.r = float(w - B - self.margin - 960)
            self.fill, self.f0 = w - self.r, []
        f = w - self.r
        if f < B + 4 or f > self.fill + 6000:
            if f < B + 4:
                self.under += 1
                if self.margin < 4800:         # micrófono a los saltos (wifi): más colchón, solo para él
                    self.margin += 192
            self.r = float(max(4, w - B - self.margin - 960))
            self.fill, self.f0 = w - self.r, []
            self.saltos += 1
            if self.fill < B + 4:
                self.buf[:] = 0
                return self.buf
            f = self.fill
        rate = 1.0
        if self.f0 is not None:                # un segundo de prueba: lo que menos llegó a haber deja el margen justo
            self.f0.append(f)
            if len(self.f0) >= self.PRUEBA:
                q = min(self.f0) - B - 64 - self.margin / 3
                r = min(self.r + q, w - B - 4.0)
                meta = float(np.mean(self.f0)) - (r - self.r)
                self.saltos += 1
                if meta > B + self.margin + 3840:              # justo se trabó y largó todo junto: ese segundo no sirve de medida
                    self.r = float(max(4, w - B - self.margin - 960))
                    self.fill, self.f0 = w - self.r, []
                else:
                    self.r, self.fill, self.meta, self.f0 = r, meta, meta, None
        else:
            self.fill += 0.004 * (f - self.fill)
            e = self.fill - self.meta
            self.lleno = self.lleno + 1 if e > 1440 else 0     # quedó 30 ms de más y no afloja: se pone al día de una vez
            if self.lleno > self.PRUEBA:
                self.r += e
                self.fill = self.meta
                self.lleno = 0
                self.saltos += 1
                e = 0.0
            self.drift = max(-4e-4, min(4e-4, self.drift + 6e-11 * e))
            rate += self.drift + max(-3e-4, min(3e-4, 1e-6 * e))
        self.q = (self.r, rate)
        self.r = resample_read(self.i.ring[self.chan], w, self.r, rate, self.buf)
        return self.buf


class Oido:
    """El auricular de quien canta: segunda salida, con su propio reloj. Recibe lo que arma el motor y lo lee a su ritmo."""

    def __init__(self, sd, dev, margin):
        self.ring = np.zeros((2, RSZ))
        self.w = 0
        self.lat = 0.02
        self.rd = Reader(self, 0, margin)
        self.der = np.zeros(B)
        self.resto = np.zeros((0, 2), np.float32)
        self.lim = np.ones(1)
        self.adel = None                       # cuántas muestras hay que adelantar la guía para que coincida con el parlante
        self.st = sd.OutputStream(device=dev, channels=2, samplerate=FS, blocksize=B, dtype="float32", latency="low",
                                  callback=self.cb, extra_settings=_extra(sd, dev, False))
        self.st.start()
        self.lat = self.st.latency

    def pone(self, L, R):
        limiter(L, R, self.lim)
        j = self.w & (RSZ - 1)
        self.ring[0, j:j + B] = L
        self.ring[1, j:j + B] = R
        self.w += B

    def bloque(self):
        rd = self.rd
        rd.q = None
        a = rd.read()
        if rd.q is None:
            self.der[:] = 0
        else:
            resample_read(self.ring[1], self.w, rd.q[0], rd.q[1], self.der)
        return np.stack([a, self.der], 1).astype(np.float32)

    def cb(self, out, n, t, status):
        d = t.outputBufferDacTime - t.currentTime
        if 0 < d < .8:
            self.lat += .02 * (d - self.lat)
        try:
            y = self.resto
            while len(y) < n:
                y = np.concatenate([y, self.bloque()])
            out[:, :2] = y[:n]
            self.resto = y[n:]
        except Exception:
            out[:] = 0

    def close(self):
        try:
            self.st.abort()
            self.st.close()
        except Exception:
            pass


def _extra(sd, dev, exclusive):
    api = sd.query_hostapis(sd.query_devices(dev)["hostapi"])["name"]
    if "WASAPI" in api:
        return sd.WasapiSettings(exclusive=True) if exclusive else sd.WasapiSettings(auto_convert=True)
    return None


def list_devices(sd):
    apis = sd.query_hostapis()
    wi = next((i for i, a in enumerate(apis) if "WASAPI" in a["name"]), None)
    if wi is None:
        wi = sd.default.hostapi
    ins, outs = [], []
    for i, d in enumerate(sd.query_devices()):
        if d["hostapi"] != wi:
            continue
        it = {"id": i, "name": d["name"]}
        if d["max_input_channels"]:
            ins.append(it)
        if d["max_output_channels"]:
            outs.append(it)
    a = apis[wi]
    return {"in": ins, "out": outs, "def_in": a["default_input_device"], "def_out": a["default_output_device"]}


def elige_linea(ins):
    """La entrada que parece de línea, o un cable de guitarra USB. None si no hay ninguna."""
    for p in (r"guitar|rocksmith|instrument", r"l[ií]nea|\bline\b|line.?in"):
        for d in ins:
            if re.search(p, d["name"], re.I):
                return d
    return None


class Engine:
    def __init__(self, pipe):
        import sounddevice as sd
        self.sd = sd
        self.pipe = pipe
        self.v = [VoiceState(), VoiceState()]
        self.arm = [Armonicos(3072, FS), Armonicos(3072, FS)]      # voz contra parlante, nota por nota
        self.readers = [None, None]
        self.inputs = {}
        self.out = None
        self.linea = None                      # la guitarra por cable: no pasa por los micrófonos ni por su limpieza
        self.muda = None                       # salida que no se pudo abrir: también se reintenta
        self.falta = None                      # entrada de la guitarra que tiene tomada otro programa: se reintenta sola
        self.lvol, self.lpk = 0.0, 0.0         # cuánto se la escucha por la salida, y su medidor
        self.oido = None                       # auricular aparte: guía para quien canta
        self.gu = dict(voz=.9, musica=.3, yo=0.0, ms=0.0)
        self.gL, self.gR = np.zeros(B), np.zeros(B)
        self.bip = None
        self.rev = Reverb()
        self.dl = np.zeros((2, FS * 2))
        self.dls = np.array([float(FS * 2)])
        self.lim = np.ones(1)
        self.g = dict(song=0.8, master=0.9, vocal=0.0, rev_size=0.5, rev_damp=0.35, del_time=0.28,
                      del_fb=0.3, bleed=0.6)
        self.orig = self.inst = np.zeros((1, 2), np.float32)
        self.sgain = 1.0
        self.pos = 0
        self.salto = None                       # a dónde hay que ir en cuanto se apague el pedacito que suena
        self.fade = 0.0
        self.playing = False
        self.ended = False
        self.targ = [np.full(1, -1.0), np.full(1, -1.0)]
        self.offs = [0.0, 0.0]                 # corrección manual por micrófono (ms)
        self.rt = [0.0, 0.0]                   # ida y vuelta medida de cada micrófono (muestras)
        self.L, self.R = np.zeros(B), np.zeros(B)
        self.hist = np.zeros((2, HS))               # lo que salió por los parlantes: referencia para el cancelador
        self.capt = np.zeros((2, HS))               # lo que entró por cada micrófono, al mismo compás
        self.hw = 0
        self.frames = collections.deque(maxlen=4000)
        self.oye = False                       # escuchar un instrumento: acordes y golpes
        self.vel = 1.0                        # velocidad para practicar: 1 = la del disco
        self.sigue, self.lq, self.resto = -1, 0, 0.0
        self.lo, self.li = np.zeros((SALTO, 2), np.float32), np.zeros((SALTO, 2), np.float32)
        self.fuga = [0.0, 0.0]                # cuánto se oyen los parlantes en cada micrófono: se nota solo, diga lo que diga el modo
        self.nivel = [1e-9, 1e-9]
        self.graba = None                     # el instrumento tal cual entra, para aprender cómo suena
        self.directo = True                    # con auriculares: sin limpieza de voz ni anti-eco, que se comen las cuerdas
        self.crudo = np.zeros((3, 47))         # cola del filtro que baja a 16 kHz
        self.fase = [0, 0, 0]
        self.piso = [1e-3, 1e-3, 1e-3]               # ruido de la habitación, para no pedir un volumen fijo
        self.m16 = np.zeros((3, 8192))         # último medio segundo de cada micrófono (y del cable), ya sin el eco (16 kHz)
        self.golpes = collections.deque(maxlen=200)
        self.env = np.full((3, 3), 1e-6)       # nivel rápido, nivel lento, tiempo del último golpe
        self.nc = 0
        self.xr = 0
        self.outlat = 0.02
        self.load = 0.0
        self.pk = 0.0
        self.rec = None
        self.cal = None
        self.back = [0, 0]
        self.cfg = {}
        self.err = None
        self.lock = threading.Lock()
        self.zero = np.zeros(B)
        self.zero2 = np.zeros((2, B))
        self.howl = np.ones(2)
        self.hot = [0, 0]
        self.extra = 0.0
        self.send = np.zeros(B)
        self.carry = np.zeros((0, 2), np.float32)
        self.warm()

    def warm(self):
        x = np.zeros(B)
        for v in self.v:
            v.set(dict(aec=1, tune=1, double=.1, harm=4, harm_mix=.1, radio=.1, drive=.1, robot=.1))
            v.p[7] = -200
            for _ in range(4):
                v.run(x + 1e-3 * np.sin(np.arange(B) / 9), x, 60)
            v.__init__()
        self.rev.run(x, .5, .3, self.L, self.R)
        delay_block(x, self.dl, self.dls, .2, .1, self.L, self.R)
        limiter(self.L, self.R, self.lim)
        o = np.zeros((4, 2), np.float32)
        mix_song(o, o, 0, .5, 1., 0., .1, False, self.L, self.R)
        resample_read(np.zeros(RSZ), 0, 10.0, 1.0, x.copy())

    # ---- bucle de audio -------------------------------------------------
    def lat(self, i):
        """Muestras entre lo que se está generando y lo que se está capturando."""
        r = self.readers[i]
        if self.rt[i] != 0:                     # medido: parte fija + colchón actual
            return self.rt[i] + (r.fill if r else B)
        return (self.outlat + (r.i.lat if r else 0.01)) * FS + (r.fill if r else B)

    def block(self):
        L, R = self.L, self.R
        L[:] = 0
        R[:] = 0
        g = self.g
        p0 = self.pos
        suena = self.playing and self.salto is None         # para saltar baja 20 ms, cambia de lugar y vuelve a subir
        song_on = self.playing or self.fade > 0
        oi, gL, gR, f0, lento = self.oido, self.gL, self.gR, self.fade, None
        gL[:] = 0
        gR[:] = 0
        voc = 0.0 if oi else g["vocal"]                     # la voz del cantante va solo al auricular
        if song_on:
            if self.vel < .995:
                if not self.lq:
                    self.sigue = empalme(self.orig, self.inst, int(self.pos), self.sigue, self.lo, self.li)
                    self.lq = SALTO // B
                k = SALTO - self.lq * B
                n, self.fade = mix_song(self.lo[k:k + B], self.li[k:k + B], 0, voc, g["song"] * self.sgain, self.fade, 1 / 960, suena, L, R)
                self.lq -= 1
                lento = k
                n = n * self.vel + self.resto
                self.resto = n % 1
                self.pos = min(len(self.orig), self.pos + int(n))
            else:
                self.sigue = -1
                self.lq = 0
                self.pos, self.fade = mix_song(self.orig, self.inst, self.pos, voc, g["song"] * self.sgain,
                                               self.fade, 1 / 960, suena, L, R)
            if suena and self.pos >= len(self.orig):
                self.playing = False
                self.ended = True
        if self.salto is not None and self.fade <= 0:
            self.pos, self.salto = self.salto, None
            self.sigue, self.lq = -1, 0
        if oi and song_on:
            self.guia(oi, p0, f0, lento)
        rec = self.rec if song_on else None
        if rec is not None:                         # música y voces por separado: la voz va aunque no salga por los parlantes
            y = np.zeros((2, B))                    # siempre sin el cantante, aunque por el parlante sí se lo escuche
            vr = .3 if rec.get("mono") else 0.0     # en un disco mono la pista sola queda hueca: un poco del original le devuelve cuerpo
            if lento is None:
                mix_song(self.orig, self.inst, int(p0), vr, self.sgain, f0, 1 / 960, suena, y[0], y[1])
            else:
                mix_song(self.lo[lento:lento + B], self.li[lento:lento + B], 0, vr, self.sgain, f0, 1 / 960, suena, y[0], y[1])
            rec["m"].append(y.T.astype(np.float32))
            z = np.zeros((2, B))                    # y el tema entero, para poder subir al cantante después
            if lento is None:
                mix_song(self.orig, self.inst, int(p0), 1.0, self.sgain, f0, 1 / 960, suena, z[0], z[1])
            else:
                mix_song(self.lo[lento:lento + B], self.li[lento:lento + B], 0, 1.0, self.sgain, f0, 1 / 960, suena, z[0], z[1])
            rec["o"].append((np.clip(z.T * .5, -1, 1) * 32767).astype(np.int16))
            rec["pos"].append(p0)
            nv = [None, None]
            rec["v"].append(nv)
        send = self.send
        send[:] = 0
        dels = 0.0
        for i, v in enumerate(self.v):
            rd = self.readers[i]
            if rd is None:
                continue
            x = rd.read().copy()
            if self.demo:
                x = self.fake(i, p0)
            self.nivel[i] += .15 * (float(np.mean(x * x)) - self.nivel[i])
            if self.cal is not None and self.cal["m"] == i:
                self.cal["rec"].append(x.copy())
            j = self.hw & (HS - 1)
            self.capt[i, j:j + B] = x
            back = int(max(0, self.lat(i) - 700)) if v.p[4] > 0 else 0
            if abs(back - self.back[i]) > 300:      # la referencia no se mueve por variaciones chicas
                m = round((back - self.back[i]) / B)
                if self.back[i] and abs(m) < 12:    # corrección chica: se corre lo aprendido, no se tira
                    self.back[i] += m * B
                    k = np.arange(self.hw - self.back[i] - B - (PART + 1) * B, self.hw - self.back[i] - B)
                    v.mover_aec(m, np.take(self.hist, k, axis=1, mode="wrap"))
                else:
                    self.back[i] = back
                    v.reset_aec()
            back = self.back[i]
            k = (self.hw - back - B)
            ref = np.take(self.hist, np.arange(k, k + B), axis=1, mode="wrap") if v.p[4] > 0 else self.zero2
            sp = p0 - (self.lat(i) + self.offs[i] * FS / 1000 + 0.029 * FS) * self.vel
            ti = int((sp + 0.029 * FS * self.vel) / 480)
            tt = self.targ[i]
            tgt = tt[ti] if 0 <= ti < len(tt) else -1.0
            oye = self.oye and self.linea is None           # con la guitarra por cable, el micrófono no opina
            x0 = x.copy() if oye else None
            fresh = v.run(x, ref, tgt)
            if oye:
                self.escucha(i, v, sp, x0)
            if fresh and self.playing and v.p[4] > 0 and self.hist[:, max(0, (self.hw & (HS - 1)) - B):(self.hw & (HS - 1)) + 1].std() > .004:
                eco, mic = 10 * math.log10(v.st[19] + 1e-12) - v.p[0], 10 * math.log10(self.nivel[i] + 1e-12)
                self.fuga[i] += .004 * ((eco > -57 and eco > mic - 13) - self.fuga[i])
            if fresh:
                self.frames.append((i, sp / FS, v.st[4], v.st[5], v.st[1], 10 * math.log10(v.st[19] + 1e-12), [round(float(x), 3) for x in timbre(v.yh[:NYIN])],
                                    self.arm[i].mide(v.hx, v.he, v.st[4]) if v.p[4] > 0 and hasattr(v, "hx") else None))
            if rec is not None and v.p[3] <= 0:
                nv[i] = np.stack([v.dry, v.wet], 1).astype(np.float32)
                rec["lat"][i].append(self.lat(i))
                rec["p"][i] = (v.p[2], v.p[26], v.p[27])
            if oi and v.p[3] <= 0 and self.gu["yo"] > 0:
                gL += v.dry * self.gu["yo"]
                gR += v.dry * self.gu["yo"]
            if v.p[3] > 0 or v.p[1] <= 0:
                continue
            # acople: voz fuerte y sostenida sin pausas, creciendo -> baja sola hasta que corta
            self.hot[i] = self.hot[i] + 1 if v.st[1] > -9 and v.p[1] > 0 else max(0, self.hot[i] - 3)
            self.howl[i] = max(.05, self.howl[i] * .985) if self.hot[i] > 170 else min(1.0, self.howl[i] * 1.0008)
            m = v.p[1] * self.howl[i]
            pan = v.p[2]
            a, b = min(1.0, 1 - pan) * m, min(1.0, 1 + pan) * m
            L += v.dry * a
            R += v.dry * b
            send += v.wet * (v.p[26] * m)
            if v.p[27] > 0:
                dels += v.wet * (v.p[27] * m)
        if self.linea is not None:
            self.cable(p0, L, R)
        self.rev.run(send, g["rev_size"], g["rev_damp"], L, R)
        if not isinstance(dels, float) or self.dtail > 0:
            self.dtail = FS * 3 // B if not isinstance(dels, float) else self.dtail - 1
            delay_block(self.zero if isinstance(dels, float) else dels, self.dl, self.dls,
                        g["del_time"], g["del_fb"], L, R)
        L *= g["master"]
        R *= g["master"]
        c = self.cal
        if self.bip is not None and c is None:              # «Probar»: tres notitas por la salida pedida
            a, k = self.bip
            s = PRUEBA[k:k + B]
            for y in (gL, gR) if a == "oido" and oi else (L, R):
                y[:len(s)] += s
            self.bip = (a, k + B) if k + B < len(PRUEBA) else None
        if c is not None:
            L[:] = 0
            R[:] = 0
            gL[:] = 0
            gR[:] = 0
            q = c["pos"]
            s = c["sig"][q:q + B]
            L[:len(s)] = s
            R[:len(s)] = s
            c["pos"] += B
            if q >= len(c["sig"]):
                self.cal = None
                threading.Thread(target=self.finish_cal, args=(c,), daemon=True).start()
        if oi:
            gL *= g["master"]
            gR *= g["master"]
            oi.pone(gL, gR)
        self.pk = max(self.pk * 0.9, limiter(L, R, self.lim))
        j = self.hw & (HS - 1)
        self.hist[0, j:j + B] = L
        self.hist[1, j:j + B] = R
        self.hw += B

    def cable(self, p0, L, R):
        """La guitarra enchufada a la entrada de línea: llega limpia, así que se escucha tal cual aunque suene la música."""
        rd = self.linea
        x = rd.read()
        self.lpk = max(self.lpk * .92, float(np.abs(x).max()))
        if self.oye:
            self.escucha(2, None, p0 - (self.salida() + self.llega() + .029 * FS) * self.vel, x)
        if self.lvol > 0:
            L += x * self.lvol
            R += x * self.lvol

    def llega(self):
        """Muestras que tarda la guitarra desde el cable hasta acá."""
        return self.linea.i.lat * FS + self.linea.fill

    def guia(self, oi, p0, f0, lento):
        """La guía suena adelantada lo justo para que, con el retardo de cada aparato, llegue junto con el parlante."""
        u, L, R = self.gu, self.gL, self.gR
        voz, mus = u["voz"] * self.sgain * .8, u["musica"] * self.sgain * .8
        if lento is not None:                               # más despacio: el pedacito ya está armado, no hay cómo adelantarlo
            mix_guia(self.lo[lento:lento + B], self.li[lento:lento + B], 0, voz, mus, f0, self.fade, L, R, 1.0, 1.0)
            return
        q = int((oi.lat - self.outlat) * FS + oi.rd.fill + u["ms"] * FS / 1000)
        a = oi.adel
        if a is None or oi.rd.f0 is not None:               # todavía midiendo el colchón
            a = oi.adel = q
        if abs(q - a) > 240:                                # cambió de verdad (más de 5 ms): pasa de uno a otro en un bloque
            mix_guia(self.orig, self.inst, int(p0) + a, voz, mus, f0, self.fade, L, R, 1.0, 0.0)
            mix_guia(self.orig, self.inst, int(p0) + q, voz, mus, f0, self.fade, L, R, 0.0, 1.0)
            oi.adel = q
        else:
            mix_guia(self.orig, self.inst, int(p0) + a, voz, mus, f0, self.fade, L, R, 1.0, 1.0)

    dtail = 0
    ncal = 0                                # cuántas calibraciones se pidieron o cancelaron
    demo = bool(os.environ.get("KARAOKE_DEMO"))
    fph = [0.0, 0.0]

    def fake(self, i, p0):
        """Cantante sintético para pruebas: sigue la partitura con errores."""
        t = (p0 - self.lat(i)) / FS
        k = int(t * 100)
        tg = self.targ[i][k] if 0 <= k < len(self.targ[i]) and self.playing else -1
        if tg <= 0:
            return np.random.randn(B) * 2e-4
        bad = math.sin(t * (.5 + .3 * i)) > (.75 if i == 0 else .2)
        m = tg + .25 * math.sin(2 * math.pi * 5.5 * t) + (2.6 if bad else 0) - (12 if i == 0 and tg > 62 else 0)
        f = 440 * 2 ** ((m - 69) / 12)
        ph = self.fph[i] + 2 * math.pi * f / FS * np.arange(1, B + 1)
        self.fph[i] = float(ph[-1] % (2 * math.pi))
        return sum(np.sin(h * ph) * a for h, a in ((1, .1), (2, .12), (3, .07), (4, .03)))

    def cb(self, out, n, t, status):
        a = time.perf_counter()
        if status and status.output_underflow:
            self.xr += 1
        d = t.outputBufferDacTime - t.currentTime
        if 0 < d < 0.5:
            self.outlat += 0.02 * (d - self.outlat)
        try:
            k = 0
            if len(self.carry):
                k = min(n, len(self.carry))
                out[:k, :2] = self.carry[:k]
                self.carry = self.carry[k:]
            while k < n:
                self.block()
                m = min(B, n - k)
                y = np.stack([self.L, self.R], 1)
                out[k:k + m, :2] = y[:m]
                if m < B:
                    self.carry = y[m:].astype(np.float32)
                k += m
        except Exception:
            out[:] = 0
            self.err = traceback.format_exc()
        self.load += 0.03 * ((time.perf_counter() - a) * FS / n - self.load)

    # ---- dispositivos ---------------------------------------------------
    def open(self, cfg):
        """cfg: {out, mics:[{dev, chan}|None x2], margin, exclusive}"""
        with self.lock:
            ex = bool(cfg.get("exclusive"))
            # hay micrófonos USB que tardan 10 s en despertar: el que sigue en uso no se cierra
            sigue = not cfg.get("rescan") and self.cfg is not None and ex == bool(self.cfg.get("exclusive"))
            self.cfg = cfg
            self.stop_streams(not sigue)
            self.linea, self.lpk, self.falta, self.muda = None, 0.0, None, None
            if cfg.get("rescan"):
                self.sd._terminate()
                self.sd._initialize()
            devs = list_devices(self.sd)
            msgs = []

            def find(kind, want, default):
                ls = devs[kind]
                for d in ls:
                    if want and d["name"] == want:
                        return d["id"]
                if want:
                    msgs.append(f"No encuentro «{want}», uso el dispositivo por defecto.")
                return default if default >= 0 else (ls[0]["id"] if ls else None)

            def entrada(dev):
                if dev not in self.inputs:
                    try:
                        self.inputs[dev] = Input(self.sd, dev, ex)
                    except Exception:
                        if not ex:
                            raise
                        self.inputs[dev] = Input(self.sd, dev, False)
                return self.inputs[dev]

            used = []
            for i, m in enumerate(cfg.get("mics", [None, None])):
                self.readers[i] = None
                used.append(None)
                if not m:
                    continue
                dev = find("in", m.get("dev"), devs["def_in"])
                if dev is None:
                    msgs.append("No hay ningún micrófono conectado.")
                    continue
                try:
                    self.readers[i] = Reader(entrada(dev), int(m.get("chan", 0)), int(cfg.get("margin", 384)))
                    used[i] = next(d["name"] for d in devs["in"] if d["id"] == dev)
                except Exception as e:
                    msgs.append(f"No pude abrir el micrófono {i + 1}: {e}. Revisá Configuración > Privacidad > Micrófono.")
                self.v[i].reset_aec()
            linea, m = None, cfg.get("linea")
            if m:                                   # nunca cae en el micrófono: corregiría con el sonido de la pieza sin avisar
                d = next((d for d in devs["in"] if d["name"] == m["dev"]), None) if m.get("dev") else elige_linea(devs["in"])
                if d is None:
                    msgs.append(f"No encuentro la entrada «{m['dev']}» para la guitarra." if m.get("dev") else "No encuentro una entrada de línea. Enchufá el cable y tocá «Buscar de nuevo», o elegí la entrada a mano.")
                else:
                    try:
                        self.linea = Reader(entrada(d["id"]), int(m.get("chan", 0)), int(cfg.get("margin", 384)))
                        linea = d["name"]
                    except Exception as e:
                        print("LINEA:", e, flush=True)
                        self.falta = d
                        msgs.append("Otro programa tiene tomada la entrada de la guitarra (REAPER, ASIO4ALL, un simulador de amplificador…). Cerralo y me conecto sola.")
            for d in [d for d, p in self.inputs.items() if not any(r and r.i is p for r in (*self.readers, self.linea))]:
                self.inputs.pop(d).close()
            dev = find("out", cfg.get("out"), devs["def_out"])
            outname = None
            if dev is None:
                msgs.append("No hay ninguna salida de audio.")
            else:
                for e in ([True, False] if ex else [False]):
                    try:
                        self.out = self.sd.OutputStream(device=dev, channels=2, samplerate=FS, blocksize=B,
                                                        dtype="float32", latency="low", callback=self.cb,
                                                        extra_settings=_extra(self.sd, dev, e))
                        self.out.start()
                        self.outlat = self.out.latency
                        outname = next(d["name"] for d in devs["out"] if d["id"] == dev)
                        break
                    except Exception as er:
                        last = er
                else:
                    self.muda = dev
                    print("SALIDA:", last, flush=True)
                    msgs.append(f"No pude abrir la salida de audio: {last}. Si la tiene tomada otro programa (REAPER, ASIO4ALL…), cerralo y me conecto sola.")
            oido = None
            if cfg.get("oido") and self.out:
                try:
                    k = next((d for d in devs["out"] if d["name"] == cfg["oido"]), None)
                    if k is None:
                        msgs.append(f"No encuentro el auricular «{cfg['oido']}».")
                    elif k["name"] == outname:
                        msgs.append("El auricular y el parlante son el mismo aparato: elegí otro para uno de los dos.")
                    else:
                        self.oido = Oido(self.sd, k["id"], max(480, int(cfg.get("margin", 384))))
                        oido = k["name"]
                except Exception as er:
                    msgs.append(f"No pude abrir el auricular: {er}")
            self.tell(ev="devices", devices=devs, used=used, out=outname, sale=outname, oido=oido, linea=linea, ocupada=bool(self.falta), msgs=msgs)

    def stop_streams(self, todo=True):
        o, self.oido = self.oido, None
        if o:
            o.close()
        if self.out:
            try:
                self.out.abort()
                self.out.close()
            except Exception:
                pass
            self.out = None
        if todo:
            for i in self.inputs.values():
                i.close()
            self.inputs = {}

    # ---- vigilancia: micrófonos mudos y retardo real ----------------------
    def retardo(self, i, C):
        """Cuánto tarda en volver al micrófono lo que sale por el parlante, comparando con la música
        que está sonando. C: espectro cruzado acumulado. Devuelve (C, muestras o None)."""
        n, a = 1 << 17, self.hw - B
        k = np.arange(a - n, a)
        R = np.take(self.hist, k, axis=1, mode="wrap").sum(0) * HAN
        X = np.take(self.capt[i], k, mode="wrap") * HAN
        if (R * R).mean() < 1e-7 or (X * X).mean() < 1e-11:
            return C, None
        return self.demora(R, X, C)

    @staticmethod
    def demora(R, X, C):
        n = len(R)
        R, X = np.fft.rfft(R), np.fft.rfft(X)
        c = X * np.conj(R) / (np.abs(R) * np.abs(X) + 1e-9)
        c[:int(250 * n / FS)] = 0                   # graves del cuarto y siseo no dicen nada
        c[int(7000 * n / FS):] = 0
        C = c if C is None else .75 * C + c
        z = np.abs(np.fft.irfft(C, n)[:FS // 2])
        q = int(z.argmax())
        if z[q] < 9 * np.median(z):
            return C, None
        a = max(0, q - 1500)                        # el que vale es el primero en llegar, no el rebote más fuerte
        p = a + int(np.argmax(z[a:q + 1] > .4 * z[q]))
        return C, p + int(z[p:p + 24].argmax())

    def vigilar(self):
        C, u, mem, quieto, vuelta = [None, None], [None, None], {}, {}, 0
        while True:
            time.sleep(1.0)
            try:
                vuelta += 1
                if (self.falta or self.muda is not None) and vuelta % 3 == 0:
                    self.reintenta()
                trabados = []
                with self.lock:
                    for d, p in list(self.inputs.items()):
                        w0, k = mem.get(id(p), (-1, 0))
                        k = k + 1 if w0 == p.w else 0
                        mem[id(p)] = (p.w, k)
                        if k in (4, 45):                    # hay USB que tardan 10 s en despertar: reabrirlos antes es peor
                            self.tell(ev="mudo", m=[j for j, x in enumerate((*self.readers, self.linea)) if x and x.i is p], fin=k > 4)
                        if k in (14, 30, 42):               # si otro programa tocó el audio mientras despertaba, queda trabado
                            trabados.append(p)
                for p in trabados:                          # sin el candado: puede tardar varios segundos y la app tiene que seguir
                    p.close()
                    p.abrir()
                    with self.lock:
                        if p not in self.inputs.values():
                            p.close()
                for i in (0, 1):
                    r = self.readers[i]
                    if not r or not self.playing or self.v[i].p[4] <= 0 or self.cal or self.demo or r.f0 is not None:
                        C[i] = u[i] = None
                        continue
                    s = (id(r), r.saltos)
                    if quieto.get(i, (None, 0))[0] != s:
                        quieto[i] = (s, self.hw)
                        C[i] = u[i] = None
                    if self.hw - quieto[i][1] < 1 << 17:    # hace falta un tramo entero sin saltos
                        continue
                    C[i], q = self.retardo(i, C[i])
                    if q is not None and u[i] is not None and abs(q - u[i]) < 40 and not 200 < q - self.back[i] < 1500:
                        if not -240 < q - r.fill < FS:         # menos que nada no puede ser: el colchón cambió mientras medía
                            u[i] = None
                            continue
                        self.rt[i] = q - r.fill or 1.0
                        self.tell(ev="rt", m=i, ms=self.rt[i] / FS * 1000)
                    u[i] = q
            except Exception:
                self.tell(ev="error", msg=traceback.format_exc())

    def reintenta(self):
        """¿Se liberó la entrada de la guitarra? Se conecta sin cortar la música."""
        if self.muda is not None:                   # sin salida no hay motor: cuando vuelve, se abre todo de nuevo
            with self.lock:
                try:
                    p = self.sd.OutputStream(device=self.muda, channels=2, samplerate=FS, blocksize=B, dtype="float32", latency="low",
                                             extra_settings=_extra(self.sd, self.muda, False), callback=lambda out, *a: out.fill(0))
                    try:
                        p.start()                       # hay salidas que recién dicen que están ocupadas al arrancar
                    finally:
                        p.close()
                except Exception:
                    return
            time.sleep(.5)                              # Windows tarda un momento en soltarla
            return self.open({**self.cfg, "rescan": False})
        with self.lock:
            d = self.falta
            if d is None:
                return
            try:
                p = self.inputs.get(d["id"]) or Input(self.sd, d["id"], False)
            except Exception:
                return
            self.inputs[d["id"]] = p
            self.linea = Reader(p, int(self.cfg["linea"].get("chan", 0)), int(self.cfg.get("margin", 384)))
            self.falta = None
            self.tell(ev="linea", linea=d["name"])

    # ---- calibración ----------------------------------------------------
    def start_cal(self, m, full=False, muestra=None):
        """full: silencio + pitidos + voz (prueba completa). Si no, solo el retardo."""
        if self.readers[m] is None or self.out is None:
            return self.tell(ev="cal", ok=False, m=m, full=full, msg="Primero elegí un micrófono y una salida.")
        sig, at, ch, tc = calibrar.senal(full, muestra)
        self.playing = False
        self.ncal = n = self.ncal + 1
        if full and not self.despierto(m):           # dormido manda silencio puro y arruina la medición del ruido
            self.tell(ev="dormido", m=m)
            t = time.time()
            while not self.despierto(m):
                time.sleep(.2)
                if self.ncal != n:
                    return
                if time.time() - t > 40:
                    return self.tell(ev="cal", ok=False, m=m, full=full, msg="El micrófono no manda sonido. Desenchufalo, volvé a enchufarlo y repetí la prueba.")
            time.sleep(1)
        self.tell(ev="calt", tc=tc)
        self.cal = {"m": m, "sig": sig, "at": at, "ch": ch, "pos": 0, "rec": [], "full": full, "tc": tc}

    def despierto(self, m):
        k = np.arange(self.hw - FS // 2, self.hw)
        return self.demo or float((np.abs(np.take(self.capt[m], k, mode="wrap")) > 1e-7).mean()) > .5

    def finish_cal(self, c):
        try:
            x = np.concatenate(c["rec"])
            i = c["m"]
            a, b = (int(FS * calibrar.T_RUIDO), int(FS * (calibrar.T_RUIDO + calibrar.T_PITIDOS))) if c["full"] else (0, len(x))
            at = [k - a for k in c["at"]]
            if not c["full"]:
                lag, _ = calibrar.pitidos(x, c["ch"], at)
                if lag is None:
                    return self.tell(ev="cal", ok=False, m=i, msg="No escuché los pitidos. Subí el volumen o acercá el micrófono al auricular/parlante y probá otra vez.")
                r = dict(ok=True)
            else:
                v = b + int(FS * c.get("tc", 0))
                r = calibrar.ajustar(calibrar.analizar(x[FS // 2:a], x[a:b], x[v + FS // 5:], c["ch"], at))
                r = calibrar.comprobar(r, x[FS // 2:a], x[v + FS // 5:])
                if v > b:
                    r = calibrar.sellar(r, x[b:v], c["sig"][b:v])
                lag = r["med"]["lag"]
            if lag is not None and not -240 < lag - getattr(self.readers[i], "fill", B) < FS:
                lag = None
            if lag is not None:
                fill = getattr(self.readers[i], "fill", B)
                self.rt[i] = lag - fill or 1.0
                self.v[i].reset_aec()
            self.tell(ev="cal", m=i, full=c["full"], ms=lag / FS * 1000 if lag is not None else 0,
                      base=self.rt[i] / FS * 1000 if lag is not None else 0, **r)
        except Exception as e:
            self.tell(ev="error", msg=traceback.format_exc())
            self.tell(ev="cal", ok=False, m=c["m"], full=c["full"], msg=f"La prueba falló: {e}")

    # ---- órdenes --------------------------------------------------------
    def tell(self, **k):
        try:
            self.pipe.send(k)
        except Exception:
            pass

    def cmd(self, m):
        c = m["c"]
        if c == "open":
            self.open(m["cfg"])
        elif c == "voice":
            self.v[m["m"]].set(m["p"])
        elif c == "mix":
            self.g.update({k: float(v) for k, v in m["p"].items() if k in self.g})
        elif c == "guia":
            self.gu.update({k: float(v) for k, v in m["p"].items() if k in self.gu})
        elif c == "linea":
            self.lvol = min(4.0, max(0.0, float(m["vol"])))
        elif c == "bip":
            self.bip = (m.get("a"), 0)
        elif c == "offs":
            self.offs[m["m"]] = float(m["ms"])
        elif c == "rt":
            self.rt = [float(x) * FS / 1000 if -5 < x < 1000 else 0.0 for x in m["ms"]]
        elif c == "load":
            o = np.memmap(m["orig"], np.float32, "r").reshape(-1, 2)
            i = np.memmap(m["inst"], np.float32, "r").reshape(-1, 2) if m.get("inst") else o
            n = min(len(o), len(i))
            if not m.get("keep"):
                self.playing = False
                time.sleep(0.03)
                self.pos, self.fade, self.ended, self.salto = 0, 0.0, False, None
                self.vel = 1.0
            self.orig, self.inst, self.sgain = o[:n], i[:n], float(m.get("gain", 1))
            self.tell(ev="loaded", dur=n / FS)
        elif c == "targets":
            self.targ = [np.asarray(a, np.float64) for a in m["t"]]
        elif c == "play":
            self.ended = False
            self.playing = True
        elif c == "pause":
            self.playing = False
        elif c == "seek":
            self.salto = int(max(0, min(m["t"] * FS, len(self.orig) - 1)))
        elif c == "stop":
            self.playing = False
            self.rec = None                     # otro tema o salir: la grabación termina ahí
            time.sleep(0.03)
            self.orig = self.inst = np.zeros((1, 2), np.float32)
            self.pos, self.salto = 0, None
            self.targ = [np.full(1, -1.0)] * 2
        elif c == "rec":
            self.rec = dict(m=[], o=[], v=[], pos=[], lat=[[], []], p=[None, None], mono=m.get("mono")) if m["on"] else None
        elif c == "save":
            r, self.rec = self.rec, None            # aparte: armar la grabación tarda y no tiene que trabar lo demás
            threading.Thread(target=self.guardar, args=(r, m["path"], dict(self.g), m.get("mus", .75)), daemon=True).start()
        elif c == "oir":
            self.oye = bool(m["on"])
            self.directo = bool(m.get("directo", True))
        elif c == "graba":
            if m.get("m") is not None:
                self.graba = (int(m["m"]), [])
            else:
                g, self.graba = self.graba, None
                if g and g[1] and m.get("path"):
                    y = np.concatenate(g[1])
                    with wave.open(m["path"], "wb") as w:
                        w.setnchannels(1)
                        w.setsampwidth(2)
                        w.setframerate(16000)
                        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
        elif c == "vel":
            self.vel = min(1.0, max(.4, float(m["v"])))
        elif c == "calx":
            self.cal = None
            self.ncal += 1
        elif c == "cal":
            threading.Thread(target=self.start_cal, args=(m["m"], bool(m.get("full")), m.get("muestra")), daemon=True).start()
        elif c == "quit":
            self.stop_streams()
            sys.exit(0)

    def guardar(self, r, path, g, mus):
        """Deja la música y las voces por separado; la mezcla la hace otro proceso (pista.arma)."""
        ok = bool(r and r["m"])
        try:
            if ok:
                n = min(len(r["m"]), len(r["v"]))
                V = np.zeros((2, n * B, 2), np.float32)
                for j, nv in enumerate(r["v"][:n]):
                    for i in (0, 1):
                        if nv[i] is not None:
                            V[i, j * B:j * B + B] = nv[i]
                with open(path, "wb") as h:
                    np.savez(h, m=np.concatenate(r["m"][:n]), o=np.concatenate(r["o"][:n]), v=V, r=np.array(dict(lat=r["lat"], p=r["p"], pos=r["pos"][:n], mus=mus, g=g), object))
        except Exception:
            ok = False
            self.tell(ev="error", msg=traceback.format_exc())
        self.tell(ev="saved", path=path, ok=ok)

    def limpio(self, i=0):
        """¿Se puede escuchar el micrófono tal cual? Con auriculares siempre; con parlantes, solo si no hay música sonando."""
        return i == 2 or self.directo and self.fuga[i] < .3 or not self.playing and self.fade <= 0

    def escucha(self, i, v, sp, x):
        y = np.convolve(np.concatenate([self.crudo[i], x]), DEC, "valid")[(-self.fase[i]) % 3::3]
        self.crudo[i] = x[-47:]
        self.fase[i] = (self.fase[i] + B) % 3
        if not self.limpio(i):
            y = v.r16[:((int(v.st[2]) - 1) % 3 + B - int(v.st[2])) // 3]      # 85 u 86 muestras, según cómo cae el diezmado
        n = len(y)
        if self.graba is not None and self.graba[0] == i and len(self.graba[1]) < 40000:
            self.graba[1].append(y.astype(np.float32))
        z = self.m16[i]
        z[:-n] = z[n:]
        z[-n:] = y
        e = self.env[i]
        r = float(np.std(y) + 1e-7)
        p = self.piso[i]
        f = float(np.std(z[-640:]) + 1e-7) if i == 2 else r      # el zumbido de los 50 Hz sube y baja: por cable se mide en dos vueltas enteras
        self.piso[i] = min(10 ** (-38 / 20), max(10 ** (-80 / 20), p + .03 * (f - p) if f < p else p * (1.00005 if i == 2 else 1.0002)))      # el ruido del cable casi no cambia: tocar mucho rato no tiene que taparlo
        e[0] += .5 * (r - e[0])
        t = sp / FS + .029 * self.vel
        if e[0] > 2.2 * e[1] and e[0] > max(10 ** (-60 / 20), 3.2 * self.piso[i]) and self.hw / FS - e[2] > .1:      # con el reloj de la salida: en pausa la canción no avanza
            e[2] = self.hw / FS
            self.golpes.append((i, round(t, 3)))
        e[1] += (.06 if r > e[1] else .02) * (r - e[1])

    GRAVE = 38                                       # primera nota de self.notas

    @staticmethod
    def mono(y, fondo, L=212, corte=36):
        """Una cuerda sola: (nota, claridad de 0 a 1). Mira el período, no los armónicos: a veces el tercero suena
        más que la nota misma y parecía otra. Un golpe de teclado o el ventilador dan claridad baja."""
        y = y - y.mean()
        n = len(y)
        F = np.fft.rfft(y, 8192)
        G = np.maximum(0, 1 - 2.5 * n * fondo / (np.abs(F) ** 2 + 1e-20))
        G[:corte] = 0
        y = np.fft.irfft(F * G)[:n]
        M, L = L, np.arange(L)
        e = np.concatenate([[0], np.cumsum(y * y)])
        d = 2 * np.fft.irfft(np.abs(np.fft.rfft(y, 8192)) ** 2)[:M] / (e[n - L] + e[n] - e[L] + 1e-12)
        k = 11
        while k < M - 4 and d[k] > 0:
            k += 1
        q = np.arange(k, M - 2)
        q = q[(d[q] > d[q - 1]) & (d[q] >= d[q + 1])]
        if not len(q) or d[q].max() < .1:
            return 0.0, 0.0
        j = q[np.argmax(d[q] > .9 * d[q].max())]
        a, b, c = d[j - 1:j + 2]
        return float(69 + 12 * np.log2(16000 / (j + .5 * (a - c) / (a - 2 * b + c + 1e-12)) / 440)), float(min(1, b))

    def embudo(self, m, c):
        """Seguimiento de la nota, idea del «embudo» de FelixTune: moverse poco es fácil; para saltar a otra nota hay que
        sonar muy claro o repetirse. Un cuadro confuso no borra la nota que venía."""
        p, q, veces, vacio = getattr(self, "emb", (0.0, 0.0, 0, 0))
        if c < .4:
            vacio += 1
            if p and vacio < 3:
                self.emb = (p, q, veces, vacio)
                return p, .6
            self.emb = (0.0, 0.0, 0, vacio)
            return m, c
        if p and abs(m - p) < .8:
            p += .6 * (m - p)
            self.emb = (p, 0.0, 0, 0)
            return p, max(c, .6)
        veces = veces + 1 if abs(m - q) < .6 else 1
        if c > .8 or veces > 1:
            self.emb = (m, 0.0, 0, 0)
            return m, c
        self.emb = (p, m, veces, 0)
        return m, min(c, .45)

    def croma(self, i, calma=False):
        """Cuánto suena cada una de las doce notas en el micrófono, de 0 a 99. En self.notas, cada nota en su octava."""
        if not hasattr(self, "mapa"):
            from .acordes import _mapa
            self.mapa = _mapa(75, 1500)
            self.han = np.hanning(8192)
            f = np.maximum(np.fft.rfftfreq(8192, 1 / 16000), 1)
            k = np.arange(self.GRAVE, self.GRAVE + 54)
            hz = 440 * 2 ** ((k - 69) / 12)
            self.bandas = [np.flatnonzero(abs(12 * np.log2(f / h)) <= max(.45, 13.2 * np.log2(1 + 1.95 / h))) for h in hz]
        if not hasattr(self, "fondo"):
            self.fondo = np.zeros((3, 4097))
        m = np.abs(np.fft.rfft(self.m16[i] * self.han))
        if calma:                                    # nadie toca: se aprende el ventilador, la compu, la calle
            self.fondo[i] += .08 * (np.convolve(m * m, np.ones(9) / 9, "same") / 3071.6 - self.fondo[i])
        m *= np.sqrt(np.maximum(0, 1 - 2.5 * 3071.6 * self.fondo[i] / (m * m + 1e-20)))
        self.sola = self.embudo(*self.mono(self.m16[i][-3072:], self.fondo[i], *((250, 32) if i == 2 else ())))      # por cable se oye hasta el Re grave
        pico = np.zeros(len(m))                      # solo picos: el derrame de la nota de al lado no cuenta
        q = np.flatnonzero((m[1:-1] >= m[:-2]) & (m[1:-1] > m[2:])) + 1
        pico[q] = m[q]
        n = np.sqrt([pico[b].max() for b in self.bandas])
        self.notas = [int(x) for x in n / (n.max() + 1e-9) * 99]
        s = m.copy()
        s[8:-8] = m[8:-8] - .5 * (np.minimum(m[:-16], m[16:]) + .5 * (m[3:-13] + m[13:-3]))
        c = self.mapa @ np.sqrt(np.maximum(0, s))
        c = c[::3] + .5 * (np.roll(c, 1)[::3] + np.roll(c, -1)[::3])
        return [int(x) for x in c / (c.max() + 1e-9) * 99]

    def salida(self, i=0):
        """Cuánto tarda en oírse lo que sale (muestras). Los mejoradores de sonido y el Bluetooth agregan demora que
        Windows no cuenta: si el retardo está medido por parlante, se sabe la verdad."""
        o = self.outlat * FS
        for r, rt in zip(self.readers, self.rt):
            if r and 0 < rt < .5 * FS:
                return max(o, rt - .02 * FS)         # lo que resta es la entrada del micrófono
        return o

    def telemetry(self):
        while True:
            time.sleep(0.015)
            if not (self.playing or self.fade > 0 or self.oye or self.cal is not None or self.frames or self.ended or self.err or self.linea is not None or any(self.readers)):
                time.sleep(.15)                      # en los menús, sin nada que medir, no hace falta avisar 60 veces por segundo
            fr = []
            while self.frames:
                fr.append(self.frames.popleft())
            m = dict(ev="t", pos=max(0.0, ((self.pos if self.salto is None else self.salto) - self.salida() * self.vel) / FS), play=self.playing, fr=fr,
                     lv=[[float(v.st[0]), float(v.st[1]), float(v.st[4]) if v.st[5] > .55 or v.st[1] > -48 else 0.0, float(v.st[10])] for v in self.v],
                     pk=float(self.pk), xr=self.xr, load=self.load,
                     lat=[round(self.lat(i) / FS * 1000, 1) if self.readers[i] else None for i in range(2)],
                     fu=[round(x, 2) for x in self.fuga],
                     un=[r.under if r else 0 for r in self.readers],
                     tp=[getattr(r.i, "techo", 0) if r else 0 for r in self.readers])
            li = self.linea
            if li is not None:                       # medidor, retardo y bloques recortados de la guitarra por cable
                m["li"] = [round(self.lpk, 4), round(self.llega() / FS * 1000), li.i.techo]
            if self.oye:
                self.nc += 1
                if self.nc % 5 == 0:
                    i = 2 if self.linea is not None else next((k for k in (0, 1) if self.readers[k]), 0)
                    limpio = self.limpio(i)
                    db = 20 * math.log10(float(np.std(self.m16[i][-2720:])) + 1e-7)
                    sal = db - 20 * math.log10(self.piso[i])
                    m["cr"] = [i, self.croma(i, sal < 4), round(db, 1), -120.0 if limpio else round(10 * math.log10(self.v[i].st[19] + 1e-12), 1), self.notas,
                               round(sal, 1), round(self.sola[1], 2), round(self.sola[0], 2)]
                if self.golpes:
                    m["at"] = [self.golpes.popleft() for _ in range(len(self.golpes))]
            if self.ended:
                self.ended = False
                m["end"] = True
            if self.err:
                m["err"], self.err = self.err, None
            try:
                self.pipe.send(m)
            except Exception:
                os._exit(0)


def main(pipe):
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x80)
        ctypes.windll.ole32.CoInitializeEx(None, 0)
    sys.setswitchinterval(0.001)
    e = Engine(pipe)
    gc.collect()
    gc.freeze()
    e.tell(ev="ready", defaults=DEFAULTS)
    threading.Thread(target=e.telemetry, daemon=True).start()
    threading.Thread(target=e.vigilar, daemon=True).start()
    while True:
        try:
            m = pipe.recv()
        except (EOFError, OSError):
            break
        try:
            e.cmd(m)
        except SystemExit:
            break
        except Exception:
            e.tell(ev="error", msg=traceback.format_exc())
