"""Calibración automática del micrófono: mide el ruido del cuarto, cuánto se mete el parlante,
el retardo y cómo es tu voz, y de ahí saca todos los ajustes. Sin IA: niveles y espectros."""
import numpy as np

from . import MOVIL

if MOVIL:
    from .nativo import repetir
from .dsp import B, DEC, DEFAULTS, FS, NYIN, VoiceState, yin

NW = 2048
FR = np.fft.rfftfreq(NW, 1 / FS)
T_RUIDO, T_PITIDOS, T_CANTO, T_VOZ = 2.5, 5.6, 7.0, 14.0
BANDAS = [(100, 300), (300, 1000), (1000, 3000), (3000, 6000), (6000, 10000), (10000, 16000)]
# balance típico de una voz cantada bien captada, en dB contra la banda 300-1000 Hz
IDEAL = np.array([-3.0, 0.0, -8.0, -17.0, -23.0, -33.0])


def db(p):
    return 10 * np.log10(np.maximum(p, 1e-14))


def trozo(m):
    """Unos segundos cantados de una canción que ya está en la PC, al volumen de siempre."""
    x = np.memmap(m["f"], np.float32, "r").reshape(-1, 2)
    n, a = int(FS * T_CANTO), int(m["t"] * FS)
    y = np.array(x[a:a + n], np.float64).mean(1) * m["vol"]
    y = np.pad(y, (0, n - len(y)))
    t = np.arange(n) / FS
    return y * np.clip(np.minimum(t, (n - 1) / FS - t) / .05, 0, 1)


def senal(full, muestra=None):
    """Lo que suena en la prueba: (señal, dónde está cada pitido, el pitido, segundos de canción)."""
    n = int(.06 * FS)
    t = np.arange(n) / FS
    ch = np.sin(2 * np.pi * (700 * t + (5000 - 700) / (2 * .06) * t * t)) * np.hanning(n) * .35
    t0, tc = (T_RUIDO if full else 0.0), (T_CANTO if full and muestra else 0.0)
    sig = np.zeros(int(FS * (t0 + T_PITIDOS + tc + (T_VOZ if full else 0))))
    at = [int(FS * (t0 + .3 + .95 * k)) for k in range(5)]
    for a in at:
        sig[a:a + n] += ch
    if tc:
        a = int(FS * (T_RUIDO + T_PITIDOS))
        sig[a:a + int(FS * tc)] = trozo(muestra)
    return sig, at, ch, tc


def fuga(x, sig, lag, p):
    """¿El cantante del parlante pasa por tu voz? Repite la grabación por la misma cadena del juego.
    Devuelve (% del tiempo que engaña, margen contra el eco con el que deja de engañar)."""
    v = VoiceState()
    v.set({**DEFAULTS, **p, "aec": 1, "agc": 0, "monitor": 0})
    k = int(max(0, lag - 700))
    ref = np.concatenate([np.zeros(k), sig])[:len(x)]
    d = []
    for vuelta in (0, 1):                                  # la primera es para que el anti-eco aprenda el cuarto
        for i in range(0, len(x) - B, B):
            r = ref[i:i + B]
            if v.run(x[i:i + B].copy(), np.stack([r, r])) and vuelta:
                d.append((v.st[1], 10 * np.log10(v.st[19] + 1e-12), v.st[4], v.st[5]))
    d = np.array(d)
    suena = (d[:, 0] > p["gate_db"]) & (d[:, 2] > 0) & (d[:, 3] > .35)
    f = lambda m: float((suena & (d[:, 0] > d[:, 1] + m)).mean() * 100)
    for m in (-9., -7., -5., -3., -1., 0.):
        if f(m) < 2:
            break
    return f(m), m


def sellar(r, x, sig):
    """Sube el anti-eco lo justo para que el parlante no puntúe, y avisa si no alcanza."""
    med, p = r["med"], r["p"]
    if med["lag"] is None or not r["ok"]:
        return r
    mejor = None
    for s in [p["aec_supp"]] + [s for s in (.55, .7, .85, .95) if s > p["aec_supp"]]:
        f, m = fuga(x, sig, med["lag"], {**p, "aec_supp": s})
        if mejor is None or (f >= 2, m) < (mejor[0] >= 2, mejor[1]):
            mejor = f, m, s
        if f < 2 and m <= -9:
            break
    f, m, p["aec_supp"] = mejor
    med["fuga"], med["margen"] = round(f, 1), m
    r["avisos"].insert(0, "Todavía se cuela la voz del cantante por los parlantes: bajá un poco el volumen, alejá el micrófono del parlante o usá auriculares, y repetí la prueba."
                       if f >= 2 else "Hice sonar tu última canción sin que cantes y no la confundí con tu voz.")
    return r


def lectura(ruido, voz, p):
    """Repite la grabación por la misma cadena del juego. Devuelve (% del canto que la app lee, % del ruido que confunde con voz)."""
    v = VoiceState()
    v.set({**DEFAULTS, **p, "aec": 0, "agc": 0, "monitor": 0})
    nada, r = np.zeros((2, B)), []
    for x in (ruido, voz):
        if MOVIL:                                          # en Python tardaría minutos
            o = repetir(v.p, x, B)
            r.append(np.column_stack([np.arange(len(o)) * B / FS, o[:, 1:]])[o[:, 0] > 0])
            continue
        d = []
        for i in range(0, len(x) - B, B):
            if v.run(x[i:i + B].copy(), nada):
                d.append((i / FS, v.st[1], v.st[4], v.st[5]))
        r.append(np.array(d).reshape(-1, 4))
    pasa = [(d[:, 1] > p["gate_db"]) & (d[:, 2] > 0) & (d[:, 3] > .35) for d in r]
    # lo que tendría que leer: donde la grabación sin procesar tiene una nota clara y volumen de canto
    q, nv = notas(pasa_altos(voz)), niveles(pasa_altos(voz))
    tq = (NYIN + 320 * np.arange(len(q))) * 3 / FS
    fuerte = np.percentile(nv, 90) - 18
    debe = ~np.isnan(np.interp(r[1][:, 0], tq, q)) & (np.interp(r[1][:, 0], np.arange(len(nv)) * .02, nv) > fuerte) if len(q) else np.zeros(len(r[1]), bool)
    return (float(pasa[1][debe].mean() * 100) if debe.sum() > 20 else 0.0), (float(pasa[0].mean() * 100) if len(pasa[0]) else 0.0)


def comprobar(r, ruido, voz):
    """Prueba los ajustes con lo que se acaba de cantar y corrige la puerta y la limpieza hasta que lea todo sin tomar el ruido."""
    p, med = r["p"], r["med"]
    if not r["ok"]:
        return r
    ganados, lee, falso = None, 0.0, 0.0
    for _ in range(9):
        lee, falso = lectura(ruido, voz, p)
        pt = lee - 4 * falso
        if ganados is None or pt > ganados[0] + .3:
            ganados = pt, dict(p), lee, falso
        if lee >= 98 and falso < 1:
            break
        if falso >= 1 and p["gate_db"] < -25:
            p["gate_db"] += 3.0
        elif p["gate_db"] > -72:
            p["gate_db"] -= 3.0
        elif p["denoise"] > .15:
            p["denoise"] = round(p["denoise"] * .6, 2)
        else:
            break
    _, mejor, lee, falso = ganados
    p.update(mejor)
    med["lee"], med["falso"] = round(lee, 1), round(falso, 1)
    r["avisos"].insert(0, f"Repetí tu canto por la misma cadena del juego: te leo el {lee:.0f} % de lo que cantaste." if lee >= 90
                       else f"Leo solo el {lee:.0f} % de lo que cantaste. Acercate al micrófono, cantá un poco más fuerte y repetí la prueba.")
    if lee < 90:
        r["nota"] = min(r["nota"], int(lee * .7))
    return r


def pasa_altos(x, fc=70.0):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / FS)
    return np.fft.irfft(X * (f / fc) ** 2 / (1 + (f / fc) ** 2), len(x))


def espectros(x):
    n = (len(x) - NW) // (NW // 2)
    i = np.arange(max(0, n))[:, None] * (NW // 2) + np.arange(NW)
    return np.abs(np.fft.rfft(x[i] * np.hanning(NW), axis=1)) ** 2


def niveles(x, b=960):
    n = len(x) // b
    return db((x[:n * b].reshape(n, b) ** 2).mean(1))


def pitidos(x, ch, at):
    """Retardo de ida y vuelta (muestras o None) y cuánto del parlante vuelve al micrófono (dB)."""
    n = 1 << int(np.ceil(np.log2(len(x) + len(ch))))
    r = np.abs(np.fft.irfft(np.fft.rfft(x, n) * np.conj(np.fft.rfft(ch, n)), n))[:len(x)] / (ch ** 2).sum()
    lags, pk = [], []
    for a in at:
        s = r[a:a + int(0.9 * FS)]
        if len(s) > 1000 and s.max() > 9 * np.median(s) + 1e-7:
            lags.append(int(s.argmax()))
            pk.append(s.max())
    if len(lags) >= 3:
        lags, pk = np.array(lags), np.array(pk)
        ok = np.abs(lags - np.median(lags)) < 400          # el wifi puede variar unos ms
        if ok.sum() >= 3:
            return float(np.median(lags[ok])), float(20 * np.log10(np.median(pk[ok]) + 1e-9))
    return None, -120.0


def notas(x):
    q = np.convolve(x, DEC, "same")[::3]
    q = np.ascontiguousarray(q)
    r = []
    for i in range(NYIN, len(q), 320):
        f, c = yin(q[i - NYIN:i].copy(), 0.15)
        r.append((69 + 12 * np.log2(f / 440)) if f > 0 and c > .7 else np.nan)
    return np.array(r)


def analizar(ruido, eco, voz, ch, at):
    """Mide las tres partes de la prueba. Todo en dBFS a la entrada, sin ganancia."""
    r = {}
    ru, vo = pasa_altos(ruido), pasa_altos(voz)
    r["ruido"] = float(np.percentile(niveles(ru), 60))
    R = np.median(espectros(ruido), 0) + 1e-14
    zum = [(FR > f - 26) & (FR < f + 26) for f in (50, 60, 100, 120)]
    lado = R[(FR > 250) & (FR < 500)].mean()
    r["zumbido"] = float(max(db(R[z].max()) for z in zum) - db(lado))
    r["mudo"] = bool(np.abs(np.concatenate([ruido, voz])).max() < 1e-5)
    r["lag"], r["parlante"] = pitidos(eco, ch, at)
    nv = niveles(vo)
    corte = max(r["ruido"] + 8, np.percentile(nv, 95) - 22)
    act = nv > corte
    r["segundos"] = float(act.sum() * .02)
    if r["segundos"] < 1.2 or r["mudo"]:
        r["voz"] = None
        return r
    r["voz"] = float(np.median(nv[act]))
    r["fuerte"] = float(np.percentile(nv[act], 95))
    r["pico"] = float(20 * np.log10(np.abs(voz).max() + 1e-9))
    top = np.abs(voz).max()
    pegadas = np.abs(voz) > .985 * top                     # varias muestras seguidas clavadas en el tope
    seg = pegadas[:-2] & pegadas[1:-1] & pegadas[2:]
    r["recorte"] = float(seg.mean() * 100) if top > .5 else 0.0
    r["snr"] = r["voz"] - r["ruido"]
    if r["snr"] > 85:                                      # ningún cuarto es tan callado: el micrófono todavía dormía
        r["ruido"] = r["voz"] - 40
        r["snr"] = 40.0
        r["dormido"] = True
    E = espectros(voz)
    e = db(E[:, (FR > 100) & (FR < 8000)].mean(1))
    P = np.maximum(E[e > np.percentile(e, 60)].mean(0) - R, 1e-14)
    b = np.array([db(P[(FR >= lo) & (FR < hi)].sum()) for lo, hi in BANDAS])
    r["balance"] = (b - b[1] - IDEAL).round(1).tolist()
    # hasta dónde llega el micrófono: última franja de 500 Hz con señal real por encima del ruido
    ref = db(P[(FR > 300) & (FR < 3000)].mean())
    alto = 1000
    for lo in range(1000, 20000, 500):
        m = (FR >= lo) & (FR < lo + 500)
        if db(P[m].mean()) > max(db(R[m].mean()) - 1, ref - 62):
            alto = lo + 500
        elif lo > alto + 1500:
            break
    r["agudos"] = alto
    m = notas(vo)
    ok = m[~np.isnan(m)]
    r["grave"], r["aguda"] = (float(np.percentile(ok, 4)), float(np.percentile(ok, 96))) if len(ok) > 25 else (None, None)
    d = np.abs(np.diff(m))
    d = d[~np.isnan(d)]
    r["firme"] = float((d < 1).mean() * 100) if len(d) else 0.0
    return r


def ajustar(r):
    """Medidas -> ajustes del micrófono, modo de escucha, nota de calidad y consejos."""
    p, av = {}, []
    oye = r["lag"] is not None
    # la música suena cerca de -20 dBFS: lo que vuelve al micrófono es eso más el acople medido
    eco = -20 + r["parlante"] if oye else -120
    modo = "parlantes" if oye and eco > r["ruido"] + 3 else "auriculares"
    if r["voz"] is None:
        av.append("El micrófono no manda nada: revisá que no esté silenciado y que la app tenga permiso para usarlo." if r["mudo"]
                  else "Casi no te escuché cantar. Acercate y repetí la prueba.")
        return dict(ok=False, p={}, modo=modo, nota=0, avisos=av, med=r)
    g = np.clip(-22 - r["voz"], -20, 30)
    g = min(g, -1.5 - r["pico"] + 6)                       # deja lugar para los gritos
    p["gain"] = float(round(g))
    ru, vo = r["ruido"] + p["gain"], r["voz"] + p["gain"]
    p["gate_db"] = float(np.clip(round(min(ru + max(6, .35 * (vo - ru)), vo - 14)), -75, -25))
    s = r["snr"]
    p["denoise"] = float(np.interp(s, [12, 20, 30, 40, 50], [.75, .6, .4, .2, .1]).round(2))
    baja = 440 * 2 ** ((r["grave"] - 69) / 12) if r["grave"] else 130
    p["hpf"] = float(round(np.clip(.75 * baja, 70, 180 if r["zumbido"] > 15 else 120) / 5) * 5)
    b = np.array(r["balance"])
    c = lambda x: float(np.clip(round(-.5 * x), -6, 6))
    p["eq_low"], p["eq_mid"] = c(b[0]), c(b[2]) + 1
    p["eq_high"] = min(c((b[3] + b[4]) / 2) + 1, 2.0 if s < 25 or r["agudos"] < 7000 else 6.0)
    p["deess"] = float(np.clip(.3 + .03 * b[4], .1, .8).round(2))
    din = r["fuerte"] - r["voz"]
    p["comp_ratio"] = float(np.clip(round(2 + din / 5, 1), 2, 5))
    p["agc"] = .8
    dif = eco - r["voz"]                                   # eco contra tu voz
    p["aec_supp"] = float(np.interp(dif, [-35, -20, -8, 3], [.35, .55, .75, .95]).round(2))
    # nota: señal limpia, sin saturar, con agudos y con el tono bien legible
    q = np.interp(s, [8, 20, 35, 48], [0, 15, 32, 40]) + np.interp(r["agudos"], [3000, 7000, 12000], [4, 14, 25]) \
        + np.interp(r["recorte"], [0, .02, .5], [15, 9, 0]) + np.interp(r["firme"], [50, 80, 93], [0, 12, 20])
    q = min(q, np.interp(r["recorte"], [.02, .3], [100, 40]), np.interp(s, [8, 25], [30, 100]))
    if r["recorte"] > .02:
        av.append("Tu voz satura el micrófono: " + ("" if MOVIL else "bajá su volumen en Windows (o la perilla) o ") + "alejate un poco, y repetí la prueba. Lo que satura en el micrófono no se arregla después.")
    if s < 20:
        av.append("Hay mucho ruido comparado con tu voz: acercate al micrófono o apagá ventiladores.")
    if r["zumbido"] > 25:
        av.append("Hay un zumbido eléctrico. Lo filtro, pero probá otro puerto USB u otro cable.")
    if r["agudos"] < 7000 and not MOVIL:
        av.append("Este micrófono no transmite los agudos (típico de celular o Bluetooth): suena apagado, pero la nota se mide igual.")
    if modo == "parlantes" and dif > -6:
        av.append("El parlante entra casi tan fuerte como tu voz: bajá el volumen o acercate al micrófono.")
    if oye and r["lag"] / FS > .25:
        av.append(f"Este micrófono llega {r['lag'] / 48:.0f} ms tarde. El puntaje ya lo compensa, pero escucharte por los auriculares va a molestar: conviene ponerlo en 0.")
        p["monitor"] = 0.0
    if not oye:
        av.append("No escuché los pitidos: es lo normal con auriculares. El retardo queda estimado.")
    return dict(ok=True, p=p, modo=modo, nota=int(round(q)), avisos=av, med=r)
