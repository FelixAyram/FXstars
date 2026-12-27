"""Acordes, pulso y versiones para tocar. Se miden del audio con señal clásica, sin IA:
espectro -> doce notas y bajo -> plantillas de acordes -> camino más probable sobre el pulso."""
import re

import numpy as np

from .textos import norm

SR = 16000
N, HOP = 8192, 1024                      # 64 ms por cuadro
DT = HOP / SR
TIPOS = [("", (0, 4, 7)), ("m", (0, 3, 7)), ("7", (0, 4, 7, 10)), ("m7", (0, 3, 7, 10)), ("maj7", (0, 4, 7, 11)), ("sus4", (0, 5, 7)), ("dim", (0, 3, 6))]
CUESTA = [0, 0, .085, .07, .095, .10, .11]      # los raros tienen que ganar con ventaja
CIF = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
VER = 3


def _mono(path):
    """f32 estéreo a 48 kHz -> mono a 16 kHz, promediando de a tres."""
    y = np.memmap(path, np.float32, "r")
    n = len(y) // 6 * 6
    out = []
    for a in range(0, n, 6 * 480000):
        b = np.asarray(y[a:min(n, a + 6 * 480000)]).reshape(-1, 3, 2)
        out.append(b.mean((1, 2)))
    return np.concatenate(out) if out else np.zeros(0, np.float32)


def _mapa(lo, hi):
    """Casillas del espectro -> clase de nota, con peso según lo centradas que caen."""
    f = np.fft.rfftfreq(N, 1 / SR)
    M = np.zeros((36, len(f)), np.float32)
    ok = (f > lo) & (f < hi)
    m = 12 * np.log2(np.maximum(f, 1) / 440) + 69
    for k in np.nonzero(ok)[0]:
        x = (m[k] * 3) % 36
        i = int(np.floor(x))
        d = x - i
        M[i % 36, k] += 1 - d
        M[(i + 1) % 36, k] += d
    return M


def espectro(x):
    """(notas (n,12), bajo (n,12), golpes (n,)) ya afinado a la canción."""
    n = max(1, (len(x) - N) // HOP + 1)
    w = np.hanning(N).astype(np.float32)
    alto, bajo = _mapa(130, 1700), _mapa(45, 260)
    A, Bj, G = np.zeros((n, 36), np.float32), np.zeros((n, 36), np.float32), np.zeros(n, np.float32)
    f = np.fft.rfftfreq(N, 1 / SR)
    peso = np.exp(-.5 * (np.log2(np.maximum(f, 1) / 420) / 1.1) ** 2).astype(np.float32)
    ant = None
    for a in range(0, n, 256):
        i = np.arange(a, min(n, a + 256))
        m = np.abs(np.fft.rfft(x[i[:, None] * HOP + np.arange(N)[None]] * w, axis=1)).astype(np.float32)
        # solo picos: lo que sobresale de sus vecinos es una cuerda o una tecla; el resto es batería
        v = m.copy()
        v[:, 8:-8] = m[:, 8:-8] - .5 * (np.minimum(m[:, :-16], m[:, 16:]) + .5 * (m[:, 3:-13] + m[:, 13:-3]))
        v = np.sqrt(np.maximum(0, v))
        A[i], Bj[i] = (v * peso) @ alto.T, v @ bajo.T
        lg = np.log1p(m[:, ::4] * 8)
        d = np.diff(np.concatenate([lg[:1] if ant is None else ant, lg]), axis=0)
        G[i] = np.maximum(0, d).sum(1)
        ant = lg[-1:]
    s = A.sum(0).reshape(12, 3).sum(0)                    # afinación general: a cuál tercio de semitono caen
    k = int(s.argmax())
    r = {0: 0, 1: -1, 2: 1}[k]
    junta = lambda Q: np.roll(Q, r, 1)[:, ::3] + .5 * (np.roll(Q, r + 1, 1)[:, ::3] + np.roll(Q, r - 1, 1)[:, ::3])
    return junta(A), junta(Bj), G


def golpes(x):
    """Ataques cada 10 ms. La ventana es corta a propósito: con la de los acordes (medio segundo) el golpe se ve antes de sonar."""
    M, h = 1024, 160
    n = max(1, (len(x) - M) // h + 1)
    w = np.hanning(M).astype(np.float32)
    G, ant = np.zeros(n, np.float32), None
    for a in range(0, n, 2048):
        i = np.arange(a, min(n, a + 2048))
        m = np.log1p(np.abs(np.fft.rfft(x[i[:, None] * h + np.arange(M)[None]] * w, axis=1)) * 30).astype(np.float32)
        d = np.diff(np.concatenate([m[:1] if ant is None else ant, m]), axis=0)
        G[i] = np.maximum(0, d).sum(1) + 4 * np.maximum(0, d[:, 1:10]).sum(1)      # el bombo y el bajo marcan más el tiempo
        ant = m[-1:]
    return G


def pulso(G):
    """Tiempos de cada pulso (programación dinámica sobre los golpes), pulsos por minuto,
    en cuántas partes se divide cada pulso (2 o 3) y cuántos pulsos trae el compás (4 o 3)."""
    dt = .01
    g = np.maximum(0, G - np.convolve(G, np.ones(100) / 100, "same"))
    q = np.minimum(g / (g.std() + 1e-9), 4)
    q = np.convolve(q, np.hanning(9) / np.hanning(9).sum(), "same")
    c = np.fft.irfft(np.abs(np.fft.rfft(q - q.mean(), 2 * len(q))) ** 2)[:int(6 / dt)]
    c0, c = c, c[:int(1.6 / dt)]
    lag = np.arange(1, len(c))
    pr = np.exp(-.5 * (np.log2(np.maximum(lag * dt, 1e-3) / .58) / .55) ** 2)
    c2 = c[1:] * pr
    for j, L in enumerate(lag):                           # un buen pulso también se repite al doble
        if 2 * L < len(c):
            c2[j] += .5 * c[2 * L] * pr[j]
    P = int(lag[c2[int(.3 / dt):].argmax() + int(.3 / dt)])
    # ¿de a dos, de a tres (12/8) o vals? Lo dice qué múltiplos del pulso se repiten
    r = lambda k: float(c0[max(1, int(round(k * P)) - 2):int(round(k * P)) + 3].max() / (c0[0] + 1e-9)) if k * P < len(c0) - 3 else 0
    sub, comp = 2, 4
    if r(2 / 3) > r(1) + .08 and r(1 / 3) > r(.5) + .2:       # el pulso había caído cruzado
        P, sub = P * 2 if P * 2 * dt < 1.7 else P, 3
    elif r(3) > 1.3 * max(r(4), r(2)) and r(3) > .15:
        if r(1.5) > r(1) * 1.05:
            P, sub = int(round(P * 1.5)), 3
        else:
            comp = 3
    D, B = np.zeros(len(q)), np.full(len(q), -1)
    ds = np.arange(int(P * .75), int(P * 1.33) + 1)
    pen = -60 * np.log(ds / P) ** 2
    for i in range(len(q)):
        k = i - ds
        o = k >= 0
        if o.any():
            v = D[k[o]] + pen[o]
            j = int(v.argmax())
            D[i], B[i] = q[i] + v[j], k[o][j]
        else:
            D[i] = q[i]
    i = int(D[-P:].argmax()) + len(q) - P if len(q) > P else 0
    bt = []
    while i >= 0:
        bt.append(i * dt + 512 / SR + .008)
        i = B[i]
    return np.array(bt[::-1]), 60 / (P * dt), sub, comp


def _viterbi(S, cambio):
    n, k = S.shape
    d, b = S[0].copy(), np.zeros((n, k), np.int32)
    for i in range(1, n):
        j = int(d.argmax())
        sal = d[j] - cambio[i]
        q = d < sal
        b[i] = np.where(q, j, np.arange(k))
        d = np.where(q, sal, d) + S[i]
    p = [int(d.argmax())]
    for i in range(n - 1, 0, -1):
        p.append(int(b[i][p[-1]]))
    return p[::-1]


def detectar(path, tono=None):
    """{acordes: [[inicio, fin, raíz, tipo]], pulsos: [...], bpm, compas: índice del primer uno}"""
    x = _mono(path)
    if len(x) < SR * 8:
        return dict(acordes=[], pulsos=[], bpm=0, uno=0, tono=[0, 0])
    C, Bj, G = espectro(x)
    bt, bpm, sub, cm = pulso(golpes(x))
    if len(bt) < 8:
        bt = np.arange(.3, len(x) / SR, .5)
        bpm, sub, cm = 120, 2, 4
    # promedio de cada pulso, corrido un toque: el ataque todavía trae el acorde anterior
    cen = np.arange(len(C)) * DT + N / 2 / SR
    ed = np.concatenate([bt, [bt[-1] + 60 / bpm]])
    Q, R, E = np.zeros((len(bt), 12)), np.zeros((len(bt), 12)), np.zeros(len(bt))
    for i in range(len(bt)):
        a, b = np.searchsorted(cen, (ed[i], ed[i + 1]))
        b = max(b, a + 1)
        Q[i], R[i] = np.median(C[a:b], 0) if b <= len(C) else 0, Bj[a:b].mean(0) if b <= len(C) else 0
        E[i] = Q[i].sum()
    nor = lambda M: M / (np.linalg.norm(M, axis=1, keepdims=True) + 1e-6)
    q, r = nor(Q ** .8), nor(R)
    T, tab = [], []
    for ti, (nom, iv) in enumerate(TIPOS):
        for k in range(12):
            t = np.zeros(12)
            for j, a in enumerate(iv):
                t[(k + a) % 12] += (1.0, .95, .85, .6)[j]
                t[(k + a + 7) % 12] += .16                    # armónicos de cada cuerda
                t[(k + a + 4) % 12] += .07
            T.append(t / np.linalg.norm(t))
            tab.append((k, ti))
    T = np.array(T)
    S = q @ T.T
    raiz = np.array([k for k, _ in tab])
    S += .16 * r[:, raiz] - np.array([CUESTA[t] for _, t in tab])
    # tonalidad: la que mejor explica todo el tema, contando sus acordes
    esc = {0: (0, 2, 4, 5, 7, 9, 11), 1: (0, 2, 3, 5, 7, 8, 10)}
    suma = q.sum(0)
    maj, mi = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]), np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
    tn = max((np.corrcoef(np.roll(p, k), suma)[0, 1], k, m) for m, p in enumerate((maj, mi)) for k in range(12))[1:]
    dentro = {(tn[0] + e) % 12 for e in esc[tn[1]]}
    if tn[1]:
        dentro.add((tn[0] + 11) % 12)                        # la sensible del modo menor
    S += np.array([.045 * (sum((k + a) % 12 in dentro for a in TIPOS[t][1]) / len(TIPOS[t][1]) - 1) for k, t in tab])
    n = len(S)

    def camino(uno, cm):
        c = np.full(n, .13)
        c[[i for i in range(n) if (i - uno) % cm == 0]] = .055
        if cm == 4:
            c[[i for i in range(n) if (i - uno) % 4 == 2]] = .085
        if sub == 3:                                        # pulsos largos: el acorde puede cambiar en cualquiera
            c = np.minimum(c, .085)
        return c
    # el uno del compás: donde más cambian los acordes
    p0 = _viterbi(S, np.full(n, .1))
    camb = [i for i in range(1, n) if p0[i] != p0[i - 1]]
    cu = lambda m: np.bincount([i % m for i in camb], minlength=m).astype(float)
    if sub == 2 and cm == 4 and len(camb) >= 8 and (cu(3).max() - cu(4).max()) / len(camb) > .2:
        cm = 3                                              # vals: los acordes cambian cada tres
    ca = cu(cm)
    uno = int(ca.argmax())
    p = _viterbi(S, camino(uno, cm))
    fz = np.percentile(E, 90) * .07
    out = []
    for i, k in enumerate(p):
        if E[i] < fz:
            continue
        rz, t = tab[k]
        if out and out[-1][2:] == [rz, TIPOS[t][0]] and ed[i] - out[-1][1] < .1:
            out[-1][1] = float(ed[i + 1])
        else:
            out.append([float(ed[i]), float(ed[i + 1]), rz, TIPOS[t][0]])
    return dict(acordes=[[round(a, 2), round(b, 2), c, d] for a, b, c, d in out], pulsos=[round(float(b), 3) for b in bt], bpm=round(float(bpm), 1), uno=uno, sub=sub, compas=cm, tono=[int(tn[0]), int(tn[1])])


# ---- acordes pegados por la persona ------------------------------------
_R = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11, "DO": 0, "RE": 2, "MI": 4, "FA": 5, "SOL": 7, "LA": 9, "SI": 11}
_AC = re.compile(r"^(DO|RE|MI|FA|SOL|LA|SI|[A-G])([#♯b♭]?)((?:maj7?|M7|min|m|dim|°|aug|\+|sus[24]?|add|[0-9]|\(|\)|b|#|7M|-)*)(?:/(?:DO|RE|MI|FA|SOL|LA|SI|[A-G])[#♯b♭]?)?\*?,?$", re.I)


def leer(s):
    """«F#m7» o «Sol7» -> (raíz, tipo de los que la app sabe dibujar), o None."""
    m = _AC.match(s.strip())
    if not m or not s[0].isupper():
        return None
    k = (_R[m[1].upper()] + (m[2] in "#♯" and m[2] != "") - (m[2] in "b♭" and m[2] != "")) % 12
    x = m[3]
    if x.startswith(("dim", "°")):
        t = "dim"
    elif x.startswith(("aug", "+")):
        t = "aug"
    elif "sus2" in x:
        t = "sus2"
    elif "sus" in x:
        t = "sus4"
    elif re.match(r"(maj|M7|7M)", x):
        t = "maj7"
    elif re.match(r"(m(?!aj)|min|-)", x):
        t = "m7" if "7" in x else "m6" if "6" in x else "m"
    elif x.startswith("5"):
        t = "5"
    elif "add9" in x or x == "9":
        t = "add9" if "add" in x else "7"
    elif x.startswith("6"):
        t = "6"
    elif "7" in x:
        t = "7"
    else:
        t = ""
    return k, t


def pegados(txt, lines):
    """Texto con acordes arriba de la letra (o entre corchetes) -> acordes con tiempo, calzados en los versos de la app."""
    ren = txt.replace("\t", "    ").replace("\r", "").split("\n")[:900]
    ver, pend = [], None                                     # [(letra, [(columna, acorde)])]
    for l in ren:
        en = [(m.start(), leer(m[1])) for m in re.finditer(r"\[([^\]]{1,12})\]", l)]
        if any(a for _, a in en):
            q, sac, u = "", [], 0
            for m in re.finditer(r"\[([^\]]{1,12})\]", l):
                q += l[u:m.start()]
                a = leer(m[1])
                if a:
                    sac.append((len(q), a))
                u = m.end()
            ver.append((q + l[u:], sac))
            continue
        ps = [(m.start(), m[0]) for m in re.finditer(r"\S+", l)]
        ac = [(c, leer(w.strip("()|"))) for c, w in ps if w.strip("()|-,")]
        if ac and sum(a is not None for _, a in ac) >= max(1, .7 * len(ac)):
            if pend:
                ver.append(("", pend))
            pend = [(c, a) for c, a in ac if a]
        elif l.strip():
            ver.append((l, pend or []))
            pend = None
    if pend:
        ver.append(("", pend))
    if not any(a for _, a in ver):
        return None
    out, k, prev = [], 0, {}
    W = lambda s: [w for w in norm(s).split() if w]
    LW = [W("".join(n.get("x") or "" for n in l["notes"])) for l in lines]
    par = [None] * len(ver)
    for i, (t, _) in enumerate(ver):                          # cada verso pegado busca el suyo, siempre hacia adelante
        a = set(W(t))
        if not a:
            continue
        mj = max(((len(a & set(LW[j])) / max(1, len(a | set(LW[j]))) - .02 * (j - k), j) for j in range(k, min(len(lines), k + 14))), default=(0, 0))
        if mj[0] > .45:
            par[i] = mj[1]
            k = mj[1] + 1
    for i, (t, ac) in enumerate(ver):
        j = par[i]
        if j is None:
            continue
        ns = [n for n in lines[j]["notes"]]
        tot = max(1, sum(len(n.get("x") or "") for n in ns))
        base = len(t) - len(t.lstrip())
        lar = max(1, len(t.strip()))
        for c, a in ac:
            f = max(0.0, min(1.0, (c - base) / lar)) * tot
            u = 0
            for n in ns:
                u += len(n.get("x") or "")
                if u > f:
                    break
            out.append([round(n["s"], 2), 0, a[0], a[1]])
    # estrofas que se repiten sin acordes escritos: toman los del verso igual que ya los tiene
    con = {tuple(LW[par[i]]): [(x[0] - lines[par[i]]["s"], x[2], x[3]) for x in out if lines[par[i]]["s"] - .01 <= x[0] <= lines[par[i]]["e"]] for i in range(len(ver)) if par[i] is not None and ver[i][1]}
    ya = {par[i] for i in range(len(ver)) if par[i] is not None and ver[i][1]}
    for j, l in enumerate(lines):
        if j not in ya and tuple(LW[j]) in con:
            out += [[round(l["s"] + d, 2), 0, r, t] for d, r, t in con[tuple(LW[j])]]
    out.sort()
    out = [x for i, x in enumerate(out) if not i or x[2:] != out[i - 1][2:] or x[0] - out[i - 1][0] > 1]
    for a, b in zip(out, out[1:] + [[(out[-1][0] if out else 0) + 4]]):
        a[1] = b[0]
    return dict(acordes=out, versos=sum(p is not None for p in par)) if len(out) > 2 else None
