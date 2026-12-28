"""La pista que queda en las grabaciones: la misma música, sin el cantante. Señal clásica, sin IA.
instrumental() ya sacó lo que está en el centro; acá se borra lo que quedó (coros, ecos, voces abiertas):
cada instante se compara con los más parecidos del mismo tema y lo que sobra, si cae en los armónicos de la
nota que canta el disco, se baja hasta el nivel de la música que se repite."""
import numpy as np
from concurrent.futures import ThreadPoolExecutor

FS, NF, H = 48000, 4096, 1024
PISO = .06


def tramas(x, a, b):
    i = np.arange(a, b)[:, None] * H + np.arange(NF)[None]
    return x[i]


def sin_cantante(x, pos, mel, fuerza=1.0):
    """x: (n,2) a 48 kHz, la pista como sonó. pos(t en muestras de x) -> muestra del tema (o -1). mel: melodía medida."""
    n = len(x)
    if n < FS * 3:
        return x
    P = np.concatenate([np.zeros((NF, 2), np.float32), x.astype(np.float32), np.zeros((NF * 2, 2), np.float32)])
    nf = (len(P) - NF) // H
    win = np.sqrt(np.hanning(NF + 1)[:-1]).astype(np.float32)
    fr = np.arange(NF // 2 + 1) * FS / NF
    k0, k1 = int(150 * NF / FS), int(11000 * NF / FS)
    # qué canta el disco en cada trama
    sp = pos(np.clip(np.arange(nf) * H + NF // 2 - NF, 0, n - 1))
    j = np.clip((sp / FS / .02).astype(int), 0, len(mel["pitch"]) - 1)
    f0 = 440 * 2 ** ((mel["pitch"][j] - 69) / 12)
    v = np.clip(mel["vocal"], 0, 1) * (.3 + .7 * mel["voiced"])
    v = np.convolve(v, np.ones(9) / 9, "same")
    v = np.max(np.stack([np.roll(v, q) for q in range(-6, 13, 3)]), 0)      # un poco antes y la cola del eco después
    hay = np.clip((v[j] - .08) / .22, 0, 1) * (sp >= 0)
    if hay.max() <= 0:
        return x
    # huellas para buscar momentos parecidos: graves y costados
    eb = np.unique(np.r_[2:14:2, 14:44:4, 44:130:10, 130:480:35, 480:930:110])
    M = np.empty((nf, k1), np.float32)
    X = np.empty((nf, 2 * len(eb)), np.float32)

    def mide(a):
        b = min(nf, a + 256)
        q = tramas(P, a, b)
        L, R = (np.abs(np.fft.rfft(q[..., c] * win, axis=1)[:, :k1]) for c in (0, 1))
        D = np.abs(np.fft.rfft((q[..., 0] - q[..., 1]) * win, axis=1)[:, :k1])
        M[a:b] = L + R
        X[a:b] = np.concatenate([np.add.reduceat(D, eb, 1), np.add.reduceat((L + R) * (fr[:k1] < 170), eb, 1) * 2], 1)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(mide, range(0, nf, 256)))
        X = np.log1p(X * 20 / (X.mean(0) * 8 + 1e-9))
        X -= X.mean(1, keepdims=True)
        X = np.concatenate([np.roll(X, q, 0) for q in (-5, 0, 5)], 1)
        X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-9
        pen = (.25 * hay).astype(np.float32)
        y = np.zeros_like(P)

        def limpia(a):
            b = min(nf, a + 128)
            if hay[a:b].max() <= 0:
                G = None
            else:
                C = X[a:b:2] @ X.T - pen
                for r, q in enumerate(range(a, b, 2)):
                    C[r, max(0, q - 18):q + 19] = -9
                k = min(15, nf // 3)
                ix = np.argpartition(-C, k, 1)[:, :k]
                BG = np.repeat(np.partition(M[ix], k // 2 - 1, 1)[:, k // 2 - 1], 2, 0)[:b - a]
                m = M[a:b]
                g = np.minimum(1, BG / (m + 1e-9)) ** 1.3
                f = f0[a:b, None]
                nh = np.maximum(1, np.round(fr[None, :k1] / f))
                d = np.abs(fr[None, :k1] - nh * f)
                an = np.maximum(17.0, nh * f * .022)
                pe = np.clip(1.6 - d / an, 0, 1)
                pe = np.where(fr[:k1] > 5000, .75, .35 + .65 * pe)
                w = np.clip((fr[:k1] - 140) / 60, 0, 1) * np.clip((11000 - fr[:k1]) / 1500, 0, 1)
                g = 1 - fuerza * hay[a:b, None] * pe * w * (1 - np.maximum(g, PISO))
                g[:, 1:-1] = (g[:, :-2] + 2 * g[:, 1:-1] + g[:, 2:]) / 4      # sin tonitos sueltos
                G = np.ones((b - a, NF // 2 + 1), np.float32)
                G[:, :k1] = g
                G[1:-1] = (G[:-2] + 2 * G[1:-1] + G[2:]) / 4
            q = tramas(P, a, b)
            o = np.zeros(((b - a) * H + NF, 2), np.float32)
            for c in (0, 1):
                Y = np.fft.rfft(q[..., c] * win, axis=1)
                z = np.fft.irfft(Y if G is None else Y * G, axis=1).astype(np.float32) * win * .5
                for r in range(b - a):
                    o[r * H:r * H + NF, c] += z[r]
            return a, o
        for a, o in ex.map(limpia, range(0, nf, 128)):
            y[a * H:a * H + len(o)] += o
    return y[NF:NF + n]


def arma(crudo, path, mel, k, comprime):
    """En su propio proceso, y termina aunque se cierre la app: limpia la pista, mezcla las voces y guarda."""
    import ctypes
    import os
    import sys
    import traceback
    import wave
    from . import engine, youtube
    if sys.platform == "win32":                  # sin apuro: lo primero es que el tema siguiente no se trabe
        try:
            w = ctypes.windll.kernel32
            w.SetPriorityClass(ctypes.c_void_p(w.GetCurrentProcess()), 0x4000)
        except Exception:
            pass
    with np.load(crudo, allow_pickle=True) as z:
        r = z["r"].item()
        r["m"], V = z["m"], z["v"]
    r["v"] = V
    os.remove(crudo)
    try:
        if mel and os.path.exists(mel):
            m = dict(np.load(mel))
            m["pitch"] = m["pitch"] + k
            p = np.asarray(r["pos"], np.float64)
            r["m"] = sin_cantante(r["m"], lambda t: np.where(p[(t // engine.B).astype(int)] < 0, -1, p[(t // engine.B).astype(int)] + t % engine.B), m)
    except Exception:
        traceback.print_exc()                    # queda la pista común, que ya viene sin la voz del centro
    y = (np.clip(engine.mix_rec(r, r["g"]), -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes(y.tobytes())
    if comprime:
        youtube.comprimir(path)
