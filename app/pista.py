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


CAPAS = ("instrumental", "voz", "cantante")
VOL = dict(musica=1.0, instrumental=1.0, cantante=0.0, voz=1.0)      # como sale la grabación si nadie toca nada


def escribe(path, y):
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())


def guarda_capas(d, partes):
    """Cada parte en su archivo, a la mitad de volumen para que no se recorte, así después se puede cambiar la mezcla."""
    import json
    import os
    from . import youtube
    os.makedirs(d, exist_ok=True)

    def una(x):
        f = os.path.join(d, x[0] + ".wav")
        escribe(f, x[1] * .5)
        youtube.comprimir(f)
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(una, [(n, y) for n, y in zip(CAPAS, partes) if y is not None]))
    with open(os.path.join(d, "mezcla.json"), "w", encoding="utf8") as h:
        json.dump(VOL, h)


def capa(d, n):
    import os
    return next((f for f in (os.path.join(d, n + x) for x in (".m4a", ".wav")) if os.path.exists(f)), None)


def remezcla(d, path, vol):
    """Vuelve a armar la grabación con otros volúmenes. Recién reemplaza la anterior cuando la nueva está completa."""
    import json
    import os
    import subprocess
    import time
    from .dsp import limitar
    from .youtube import NOWIN, comprimir, ffmpeg
    v = {k: max(0.0, min(2.0, float(vol.get(k, VOL[k])))) for k in VOL}
    y = None
    for n in CAPAS:
        g = v[n] * (1 if n == "voz" else v["musica"]) * 2
        f = capa(d, n)
        if not f or g <= 0:
            continue
        r = subprocess.run([ffmpeg(), "-v", "error", "-i", f, "-ac", "2", "-ar", str(FS), "-f", "f32le", "-"], capture_output=True, creationflags=NOWIN)
        if r.returncode:
            raise RuntimeError(r.stderr.decode("utf8", "replace")[-300:])
        x = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64) * g
        if y is None:
            y = x
        else:
            m = min(len(x), len(y))
            y = y[:m] + x[:m]
    if y is None:                                # todo en cero: silencio, del mismo largo
        raise ValueError("Subí al menos un volumen")
    tmp = os.path.join(d, "nueva.wav")
    escribe(tmp, limitar(y))
    lista = comprimir(tmp) if path.lower().endswith(".m4a") else tmp
    if os.path.splitext(lista)[1] != os.path.splitext(path)[1]:
        raise RuntimeError("no se pudo comprimir la mezcla")
    for i in range(20):
        try:
            os.replace(lista, path)
            break
        except PermissionError:                  # el reproductor todavía la tiene abierta
            if i == 19:
                raise
            time.sleep(.25)
    with open(os.path.join(d, "mezcla.json"), "w", encoding="utf8") as h:
        json.dump(v, h)


def arma(crudo, path, mel, k, comprime, capas=None):
    """En su propio proceso, y termina aunque se cierre la app: limpia la pista, mezcla las voces y guarda."""
    import ctypes
    import os
    import sys
    import traceback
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
        r["o"] = z["o"] if "o" in z else None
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
    ins, voz, can = engine.capas(r, r["g"])
    escribe(path, engine.limitar(ins + voz))
    if comprime:
        youtube.comprimir(path)
    if capas:
        try:
            guarda_capas(capas, (ins, voz, can))
        except Exception:
            traceback.print_exc()                # la grabación ya está: solo no se va a poder cambiar la mezcla
