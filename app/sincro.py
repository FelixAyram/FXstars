"""Ubica la letra sobre la voz de la grabación, sin IA. Primero por tramos: cuánto hay que correr cada verso, porque la letra
de internet suele ser de otra edición del tema. Después, si la fuente solo dice cuándo empieza el verso, busca entre todos
los repartos posibles el que mejor hace caer las sílabas en los ataques de la voz. Valores elegidos contra partituras humanas."""
import difflib
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from numba import njit

from . import MOVIL
from .analysis import DT
from .letras import spread, syllables
from .textos import norm

PASO = 2                                            # tramas por casilla
H = DT * PASO
OPC = dict(w_on=.6, w_voz=.5, sig=.8, w_dur=.55, sig_ini=.08, w_gap=.9, w_pal=0)
SALTO = 40.0                                         # lo que cuesta suponer que el video tiene un corte o un agregado
CLARO = 1.0                                         # cuánto mejor tiene que caer sobre la voz para mover un tramo
HUECO = 2.0                                         # lo que cuesta cada segundo cantado que un salto deja sin letra
DENSO = .28                                         # segundos por sílaba: más apretado que esto (rap), va parejo


def senales(mel):
    """Ataques y presencia de voz, en casillas de H segundos."""
    v = np.clip(mel["vocal"], 0, 1) * (.35 + .65 * mel["voiced"])
    v = np.convolve(v, np.ones(5) / 5, "same")
    lo, hi = np.percentile(v, 15), np.percentile(v, 75)
    v = np.clip((v - lo) / (hi - lo + 1e-9), 0, 1)
    o = np.clip(mel["onset"], 0, 1.6)
    n = len(v) // PASO
    f = np.maximum(np.maximum(o, np.roll(o, 1) * .8), np.roll(o, -1) * .8)
    return f[:n * PASO].reshape(n, PASO).max(1), v[:n * PASO].reshape(n, PASO).mean(1)


def _silabas_np(D, B, gan, cv, dur, ispal, d0, w_gap, w_voz, w_pal):
    """Lo mismo que _silabas, para donde no hay compilador (Android)."""
    N, T = D.shape[0], D.shape[1] - 1
    t, tau = np.arange(T + 1), np.arange(1, len(dur) + 1)
    for i in range(1, N):
        best = np.full(T + 1, -1e9)
        arg = np.zeros(T + 1, np.int32)
        for j, q in enumerate(tau):
            if q > T:
                break
            s = t[:T + 1 - q]                       # comienzo de la sílaba anterior
            voz = (cv[s + q] - cv[s]) / q
            p = dur[j]
            if ispal[i] and q * H > 2 * d0:         # entre palabras puede haber una pausa
                p = np.maximum(p, -w_gap - 1.2 * np.maximum(0, voz - .35) * q * H)
            c = D[i - 1][s] + p + w_voz * np.minimum(voz, 1) * (1 if q * H < 3 * d0 else .6)
            u = best[q:]
            m = c > u
            u[m] = c[m]
            arg[q:][m] = q
        D[i] = best + gan * (1 + (w_pal if ispal[i] else 0))
        B[i] = arg


@njit(cache=True, nogil=True)
def _silabas(D, B, gan, cv, dur, ispal, d0, w_gap, w_voz, w_pal):
    """Mejor comienzo de cada sílaba: D guarda el puntaje y B el largo de la anterior."""
    N, T = D.shape[0], D.shape[1] - 1
    for i in range(1, N):
        for x in range(T + 1):
            D[i, x] = -1e9
        for j in range(len(dur)):
            q = j + 1
            if q > T:
                break
            pausa, k = ispal[i] and q * H > 2 * d0, 1.0 if q * H < 3 * d0 else .6
            for s in range(T + 1 - q):
                voz = (cv[s + q] - cv[s]) / q
                p = dur[j]
                if pausa:                           # entre palabras puede haber una pausa
                    p = max(p, -w_gap - 1.2 * max(0.0, voz - .35) * q * H)
                c = D[i - 1, s] + p + w_voz * min(voz, 1.0) * k
                if c > D[i, s + q]:
                    D[i, s + q] = c
                    B[i, s + q] = q
        g = 1 + (w_pal if ispal[i] else 0.0)
        for x in range(T + 1):
            D[i, x] += gan[x] * g


def verso(silabas, ini, fin, O, V, prev=None, libre=.45, o=OPC):
    """silabas: cuántas tiene cada palabra. ini/fin: comienzo del verso y tope. Devuelve [(s, e)] por palabra, o None."""
    first, k = [], 0
    for c in silabas:
        first.append(k)
        k += c
    N = k
    a0 = max(0, int((max(ini - libre, prev if prev is not None else 0)) / H))
    b0 = min(len(O) - 1, int(fin / H))
    T = b0 - a0
    if N < 1 or T < N + 2:
        return None
    on, vo = O[a0:b0 + 1], V[a0:b0 + 1]
    cv = np.concatenate([[0], np.cumsum(vo)])
    # ritmo del verso: lo cantado repartido entre las sílabas
    activo = float((vo[max(0, int((ini - a0 * H) / H)):] > .3).sum()) * H
    d0 = float(np.clip(activo / N, .11, .45))
    L = min(T, int(2.6 / H))
    tau = np.arange(1, L + 1)
    dur = -o["w_dur"] * (np.log(tau * H / d0) / o["sig"]) ** 2
    ispal = np.zeros(N, bool)
    ispal[first] = True
    t = np.arange(T + 1)
    D = np.full((N, T + 1), -1e9)
    B = np.zeros((N, T + 1), np.int32)
    gan = o["w_on"] * on
    D[0] = -.5 * ((a0 + t) * H - ini) ** 2 / o["sig_ini"] ** 2 + 1.5 * gan + o["w_voz"] * (vo - .5)
    # costo de un tramo de largo tau que termina en t: voz al principio, y si es largo sin voz cuenta como respiro
    (_silabas_np if MOVIL else _silabas)(D, B, gan, cv, dur, ispal, d0, o["w_gap"], o["w_voz"], o["w_pal"])
    # la última sílaba necesita lugar y voz
    q = max(1, int(d0 / H))
    fv = np.array([(cv[min(T + 1, x + q)] - cv[x]) / q for x in range(T + 1)])
    x = int((D[N - 1] + o["w_voz"] * fv).argmax())
    if D[N - 1][x] < -1e8:
        return None
    st = [x]
    for i in range(N - 1, 0, -1):
        x -= B[i][x]
        st.append(x)
    st = np.array(st[::-1])
    out = []
    for w, c in enumerate(silabas):
        s = st[first[w]]
        e = st[first[w + 1]] if w + 1 < len(silabas) else min(T, st[-1] + int(2.2 / H))
        # termina cuando se calla la voz
        m = np.flatnonzero(vo[s + 2:e] < .12)
        ult = st[first[w] + c - 1] + max(2, int(.6 * d0 / H))
        m = m[m + s + 2 >= ult]
        e2 = min(e, s + 2 + m[0] + 1) if len(m) else e
        out.append(((a0 + s) * H, (a0 + max(e2, s + 2)) * H))
    return out

SUAVE = np.hanning(11)[1:-1] / np.hanning(11).sum()


def _z(x):
    return (x - x.mean()) / (x.std() + 1e-9)


def tramos(L, mel, palabra, R=45.0):
    """Corrimiento (s) de cada verso. Casi siempre es uno solo para todo el tema; salta cuando el video tiene un corte o un agregado."""
    J, A, wv = (SALTO, 6, 1.2) if palabra else (60, 6, 3)
    n = len(mel["onset"]) // PASO
    f = lambda x, k: np.convolve(x, k, "same")[:n * PASO].reshape(n, PASO)
    O = _z(f(np.clip(mel["onset"], 0, 1.5), [.25, .5, .25]).max(1))
    V = _z(f(np.clip(mel["vocal"], 0, 1) * (.4 + .6 * mel["voiced"]), np.ones(9) / 9).mean(1))
    M = int(R / H)
    P = M + 60
    O, V = np.pad(O, P, constant_values=-.5), np.pad(V, P, constant_values=-1.0)
    cv = np.concatenate([[0], np.cumsum(V)])
    cp = np.cumsum(np.pad(senales(mel)[1][:n], P)) * H * HUECO
    D = np.arange(-M, M + 1)
    ix = lambda t: np.clip(int(round(t / H)) + P, P - 55, n + P) + D
    S = np.zeros((len(L), len(D)))
    for k, l in enumerate(L):
        ws = [w[0] for w in l["words"]]
        o = [O[np.clip(ix(x), 0, len(O) - 1)] for x in ws]
        # sin tiempos por palabra solo es seguro el comienzo: el resto pesa menos
        c = sum(o) / np.sqrt(len(ws)) if palabra else o[0] + (.7 * sum(o[1:]) / np.sqrt(len(ws) - 1) if len(ws) > 1 else 0)
        fin = max(l["e"], l["s"] + .3) if palabra else min(l["e"], l["words"][-1][1])
        a, b = np.clip(ix(l["s"]), 0, len(cv) - 1), np.clip(ix(fin), 0, len(cv) - 1)
        c = c + wv * (cv[b] - cv[a]) / np.maximum(1, b - a) * np.sqrt((b - a).clip(1, 60) / 12)
        g = l["s"] - ((L[k - 1]["e"] if palabra else L[k - 1]["words"][-1][1]) if k else l["s"] - 1)
        if g > .4:                                  # justo antes del verso no tendría que haber voz
            q = np.clip(a - int(min(g, 1.2) * .8 / H), 0, None)
            c = c - wv * .8 * (cv[a] - cv[q]) / np.maximum(1, a - q)
        if not palabra:                             # el comienzo escrito a mano baila un par de centésimas
            c = np.convolve(c, SUAVE, "same")
        x = ix(l["s"])
        S[k] = c - .05 * np.abs(D) * H - 8 * ((x < P) | (x > n + P - 10))       # un verso fuera de la grabación no se canta
    a, I = A * H / .1, np.arange(len(D))
    T, back = S[0].copy(), []
    for k in range(1, len(L)):
        x = T + a * I
        m = np.maximum.accumulate(x)
        f1, p1 = m - a * I, np.maximum.accumulate(np.where(x >= m, I, 0))
        y = (T - a * I)[::-1]
        m = np.maximum.accumulate(y)
        f2, p2 = m[::-1] + a * I, (len(D) - 1 - np.maximum.accumulate(np.where(y >= m, I, 0)))[::-1]
        f, p = np.where(f1 >= f2, f1, f2), np.where(f1 >= f2, p1, p2)
        c = J * (.6 if L[k]["s"] - L[k - 1]["e"] > 4 else 1)
        q = cp[np.clip(ix(L[k]["s"]), 0, len(cp) - 1)]  # saltar hacia adelante deja un hueco: si ahí cantan, el salto es falso
        x = T + q
        m = np.maximum.accumulate(x)
        s1, b1 = m - q - c, np.maximum.accumulate(np.where(x >= m, I, 0))
        y = T[::-1]
        m = np.maximum.accumulate(y)
        s2, b2 = m[::-1] - c, (len(D) - 1 - np.maximum.accumulate(np.where(y >= m, I, 0)))[::-1]
        s, b = np.where(s1 >= s2, s1, s2), np.where(s1 >= s2, b1, b2)
        back.append(np.where(f >= s, p, b))
        T = np.maximum(f, s) + S[k]
    i = int(T.argmax())
    if T[i] - S[:, M].sum() < 4:                    # no hay motivo para moverla
        return np.zeros(len(L))
    r = [i]
    for p in reversed(back):
        i = int(p[i])
        r.append(i)
    r = np.array(r[::-1])
    d = (r - M) * H
    ini, fin = np.array([l["s"] for l in L]), np.array([l["e"] for l in L])
    k = 1
    while k < len(L):
        if d[k - 1] - d[k] < 1 or ini[k] + d[k] > fin[k - 1] + d[k - 1] - .3:
            k += 1
            continue
        # el video saltea una parte: hay versos que no se cantan. Se elige cuáles mirando dónde cae mejor el resto
        a, b, mejor = max(0, k - 14), min(len(L), k + 14), None
        while b > k and abs(r[b - 1] - r[k]) > 25:
            b -= 1
        while a < k and abs(r[a] - r[k - 1]) > 25:
            a += 1
        X, Y = S[np.arange(a, b), r[k - 1]], S[np.arange(a, b), r[k]]
        for i in range(a, b + 1):
            j = i
            while j < b and i and ini[j] + d[k] < fin[i - 1] + d[k - 1] - .3:
                j += 1
            v = X[:i - a].sum() + Y[j - a:].sum()
            if mejor is None or v > mejor[0]:
                mejor = v, i, j
        _, i, j = mejor
        d1, d2 = d[k - 1], d[k]
        d[a:i], d[i:j], d[j:b] = d1, np.nan, d2
        k = max(k, j) + 1
    u = None
    for k in range(len(L)):                         # los versos no cambian de orden
        if np.isnan(d[k]):
            continue
        if u is not None and ini[k] + d[k] < ini[u] + d[u] + min(.3, ini[k] - ini[u]):
            d[k] = d[u]
        u = k
    return d


@njit(cache=True, nogil=True)
def _estira(g, sung, nl, on, cv, esc, sig, wo, wv, wh, J, hueco):
    """g[i]: distancia original a la palabra anterior (casillas); sung[i]: parte de esa distancia que se canta; nl[i]: 1 si empieza verso."""
    N, T = len(g), len(on)
    D = np.full((N, T), -1e9, np.float32); B = np.full((N, T), -1, np.int32); C = np.full((N, T), -1, np.int32)
    G = np.full(T, -1e9, np.float32); Gi = np.full(T, -1, np.int32); Gt = np.full(T, -1, np.int32)   # mejor verso ya terminado
    for i in range(N):
        if nl[i]:
            for t in range(T):
                # voz de sobra que queda sin letra antes de esta entrada
                pre = cv[t] - cv[max(0, t - 20)]
                ini = -hueco * cv[t] * H + wo * on[t] - wh * pre / 20
                if i == 0 or ini - J > D[i, t]:
                    D[i, t] = ini - (J if i else 0); B[i, t] = -1; C[i, t] = -1
                if i and G[t] - J + wo * on[t] - wh * pre / 20 - hueco * cv[t] * H > D[i, t]:
                    D[i, t] = G[t] - J + wo * on[t] - wh * pre / 20 - hueco * cv[t] * H; B[i, t] = Gt[t]; C[i, t] = Gi[t]
        if i:
            e = max(2., g[i] * esc); lo = max(2, int(e * .5)); hi = int(e * 2) + 2
            for q in range(lo, hi + 1):
                p = -.5 * (np.log(q / e) / sig) ** 2
                k = max(1, int(round(q * sung[i])))
                for t in range(q, T):
                    s = t - q; d = D[i - 1, s]
                    if d < -1e8: continue
                    v = (cv[s + k] - cv[s]) 
                    r = cv[t] - cv[s + k]
                    c = d + p + wo * on[t] + wv * (v / k - .5) * min(1.5, .5 + k / 40)
                    if q - k > 8: c -= wh * (r / (q - k)) * min(3., (q - k) / 25)
                    if c > D[i, t]: D[i, t] = c; B[i, t] = s; C[i, t] = i - 1
        if i + 1 == N or nl[i + 1]:                       # terminó un verso: desde acá se puede saltar
            m = -1e9; mt = -1
            dl = 10
            for t in range(dl, T):
                x = D[i, t - dl] + hueco * cv[t] * H
                if x > m: m = x; mt = t - dl
                if m > G[t]: G[t] = m; Gt[t] = mt; Gi[t] = i
    # final: lo que quede cantado después también cuenta como hueco
    b = -1e9; bi = 0; bt = 0
    for i in range(N):
        if i + 1 == N or nl[i + 1]:
            for t in range(T):
                x = D[i, t] - hueco * max(0., cv[T] - cv[min(T, t + 60)]) * H - (J if i + 1 < N else 0)
                if x > b: b = x; bi = i; bt = t
    r = np.full(N, -1, np.int32); i, t = bi, bt
    while i >= 0 and t >= 0:
        r[i] = t; a, c = B[i, t], C[i, t]; i, t = c, a
    return b, r


def elastica(L, mel, sig=.16, J=9.0):
    """Para tomas cantadas a otra velocidad (en vivo, ensayos, otra versión): sigue la voz palabra por palabra, estirando o
    apretando la letra, y saltea los versos que en esta grabación no se cantan."""
    O, V = senales(mel)
    O, cv = O.astype(np.float32), np.concatenate([[0], np.cumsum(V)]).astype(np.float64)
    W = [(w[0], w[1], j == 0) for l in L for j, w in enumerate(l["words"])]
    s, e = np.array([w[0] for w in W]), np.array([w[1] for w in W])
    g = np.maximum(np.diff(s, prepend=s[0]) / H, 2)
    canta = np.ones(len(W))
    canta[1:] = np.clip((e[:-1] - s[:-1]) / np.maximum(.04, np.diff(s)), .15, 1)
    nl = np.array([w[2] for w in W]).astype(np.int8)

    def una(x):
        b, r = _estira(g, canta, nl, O, cv, x, sig, 1.0, 1.0, 1.0, J, HUECO)
        return b - .15 * len(W) * abs(np.log(x)), x, r
    with ThreadPoolExecutor(3) as ex:
        _, x, r = max(ex.map(una, (.75, .85, .93, 1, 1.07, 1.17, 1.33)), key=lambda z: z[0])
    t = r * H
    for i in np.flatnonzero(nl):                    # la entrada del verso es donde arranca la voz, no donde ya suena fuerte
        a = int(r[i])
        k = a
        while k > max(1, a - int(.3 / H)) and V[k - 1] > .15 and V[k - 1] <= V[k] + .05:
            k -= 1
        if a > 0 and V[max(0, k - 2)] < .15:
            t[i] = k * H
    N, k = [], 0
    for l in L:
        ws, n = l["words"], len(l["words"])
        q, ok = t[k:k + n], (r[k:k + n] >= 0).all()
        k += n
        if not ok:
            continue
        P = []
        for j, w in enumerate(ws):
            z = (q[j + 1] - q[j]) / max(.04, ws[j + 1][0] - w[0]) if j + 1 < n else x
            f = q[j] + max(.06, (w[1] - w[0]) * z)
            P.append([round(float(q[j]), 3), round(float(min(f, q[j + 1]) if j + 1 < n else f), 3), w[2]])
        N.append(dict(l, s=P[0][0], e=P[-1][1], words=P, el=1))
    suena = lambda l: np.mean([V[int(w[0] / H):int(w[0] / H) + 8].max(initial=0) > .3 for w in l["words"]])
    while len(N) > 4 and suena(N[-1]) < .6:         # un verso colgado del final, donde ya no canta nadie
        N.pop()
    for p, q in zip(N, N[1:]):
        if p["e"] > q["s"]:
            p["e"] = q["s"]
            p["words"][-1][1] = max(p["words"][-1][0] + .05, q["s"])
    return N


def _comunes(a, b):
    """Versos con el mismo texto en dos letras: [(i, j)]."""
    x, y = ([norm("".join(w[2] for w in l["words"])) for l in L] for L in (a, b))
    return [(i + k, j + k) for i, j, n in difflib.SequenceMatcher(None, x, y, autojunk=False).get_matching_blocks() for k in range(n) if x[i + k]]


def consenso(cands, mel):
    """Corrimientos de varias letras a la vez: {id: [s por verso]}. La que queda sola se acomoda a lo que dicen las demás."""
    D, vistos = {}, []
    for c in cands:
        if len(c["lines"]) < 4:
            D[c["id"]] = np.zeros(len(c["lines"]))
            continue
        D[c["id"]] = tramos(c["lines"], mel, c["sync"] == "word")
        vistos.append(c)
    difs = {}
    for i, a in enumerate(vistos):
        for b in vistos[i + 1:]:
            q = _comunes(a["lines"], b["lines"])
            if len(q) >= 5:
                x = np.array([b["lines"][j]["s"] + D[b["id"]][j] - a["lines"][k]["s"] - D[a["id"]][k] for k, j in q])
                x = x[np.isfinite(x)]
                if len(x) < 5:
                    continue
                m = float(np.median(x))
                difs[a["id"], b["id"]] = m, float(np.mean(np.abs(x - m) < .5))
                difs[b["id"], a["id"]] = -m, difs[a["id"], b["id"]][1]
    peso = {c["id"]: 3.0 if c["sync"] == "word" else 1.0 for c in vistos}
    voto = {k: peso[k] + sum(peso[j] for j in peso if (k, j) in difs and abs(difs[k, j][0]) < .35 and difs[k, j][1] > .6) for k in peso}
    if voto:
        g = max(voto, key=lambda k: voto[k])
        for k in peso:
            if (k, g) in difs and voto[g] >= voto[k] + 1 and difs[k, g][1] > .6 and abs(difs[k, g][0]) >= .35:
                D[k] = D[k] + difs[k, g][0]
    return D


def acuerdo(cands, D):
    """Cuánto coincide cada letra, ya ubicada, con las demás: {id: 0..1}. Las copias de una misma letra cuentan una sola vez."""
    F, copia = {}, {}
    for i, a in enumerate(cands):
        for b in cands[i + 1:]:
            q = _comunes(a["lines"], b["lines"])
            if len(q) < 8:
                continue
            x = np.array([b["lines"][j]["s"] + D[b["id"]][j] - a["lines"][k]["s"] - D[a["id"]][k] for k, j in q])
            y = np.array([b["lines"][j]["s"] - a["lines"][k]["s"] for k, j in q])
            x = np.nan_to_num(x, nan=9.0)
            if np.mean(np.abs(y - np.median(y)) < .02) > .9:
                copia[b["id"]] = copia.get(a["id"], a["id"])
            F[a["id"], b["id"]] = F[b["id"], a["id"]] = float(np.mean(np.abs(x) < .35))
    r = {}
    for c in cands:
        k, g = c["id"], {}
        for d in cands:
            j = d["id"]
            if (k, j) in F and copia.get(j, j) != copia.get(k, k):
                g[copia.get(j, j)] = F[k, j]
        if len(g) >= 2:                             # con una sola opinión en contra no se sabe quién tiene razón
            r[k] = sum(g.values()) / len(g)
    return r


def orden(cands, U, mel, q):
    """De mejor a peor. Lo que más dice es cuánto caen las palabras justo sobre los ataques de la voz: contra partituras
    humanas, la fuente con mejor ataque fue siempre la mejor o empató. U: versos ya ubicados; q: acuerdo entre fuentes."""
    O, V = senales(mel)

    def cubre(c):                                   # parte de la voz que tiene letra encima
        k = np.zeros(len(V), bool)
        for l in U[c["id"]]:
            k[int(max(0, l["s"] - .3) / H):int((l["e"] + .5) / H)] = True
        return float(V[k].sum() / (V.sum() + 1e-9))

    cb = {c["id"]: cubre(c) for c in cands}
    tope = max(cb.values(), default=0) - .12

    def nota(c):
        ts = np.array([w[0] for l in U[c["id"]] for w in l["words"]] or [0.0])
        a = float(O[np.clip((ts / H).round().astype(int), 0, len(O) - 1)].mean())
        falta = 200 if cb[c["id"]] < tope else 0     # le falta una parte entera (el rap invitado, el final)
        # las que solo traen el verso ya fueron acomodadas sobre los ataques: su número está inflado
        return 300 * (a - (0 if c["sync"] == "word" else .25)) + .5 * c.get("score", 0) + 40 * q.get(c["id"], np.mean(list(q.values())) if q else 0) - falta + 150 * cb[c["id"]]
    return sorted(cands, key=nota, reverse=True)


def _palabras(L):
    """[(palabra, segundo, verso)] de una letra o de una partitura."""
    r = []
    for k, l in enumerate(L):
        if "words" in l:
            r += [(norm(w[2]), w[0], k) for w in l["words"]]
        else:                                       # sílabas de una partitura: se juntan hasta el espacio
            x, s = "", None
            for n in l["notes"]:
                s = n["s"] if s is None else s
                x += n["x"].replace("~", "")
                if n["x"].endswith(" ") or n is l["notes"][-1]:
                    r.append((norm(x), s, k))
                    x, s = "", None
    return [w for w in r if w[0]]


@njit(cache=True, nogil=True)
def _alinea(a, b, ta, tb):
    """Empareja palabras en orden: vale más seguir la frase anterior, y menos cuanto más lejos esté en el tiempo."""
    n, m = len(a), len(b)
    M = np.full((n + 1, m + 1), -1e9)               # termina emparejando
    F = np.zeros((n + 1, m + 1))                    # lo mejor hasta acá
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if a[i - 1] == b[j - 1]:
                M[i, j] = max(F[i - 1, j - 1], M[i - 1, j - 1] + .6) + .5 - .004 * min(100.0, abs(ta[i - 1] - tb[j - 1]))
            F[i, j] = max(F[i - 1, j], F[i, j - 1], M[i, j])
    r = []
    i, j, en = n, m, False
    while i > 0 and j > 0:
        if en or (F[i, j] == M[i, j] and M[i, j] > 0):
            r.append((i - 1, j - 1))
            en = M[i - 1, j - 1] + .6 > F[i - 1, j - 1]
            i, j = i - 1, j - 1
        elif F[i, j] == F[i - 1, j]:
            i -= 1
        else:
            j -= 1
    return r[::-1]


def pares(A, B):
    """Palabras en común de dos listas de _palabras(): [(i, j)]."""
    ids = {}
    x = [np.array([ids.setdefault(w[0], len(ids)) for w in L], np.int64) for L in (A, B)]
    if not len(A) or not len(B):
        return []
    return _alinea(*x, *(np.array([w[1] for w in L], np.float64) for L in (A, B)))


def _calce(ts, o, O, V):
    """Qué tan bien caen estos comienzos de palabra sobre la voz si se corren o segundos."""
    i = np.clip(((np.asarray(ts) + o) / H).round().astype(int), 0, len(O) - 1)
    return float(np.mean(O[i] + 1.5 * V[np.minimum(i + 2, len(V) - 1)] - 1.2 * V[np.maximum(i - 3, 0)] * (O[i] < .2)))


def arbitra(L, otras, mel):
    """Corrimiento de cada verso de una letra o partitura comparada con otras letras ya ubicadas. Las partituras suelen estar hechas
    para el disco, y el video agrega o saca partes: en cada tramo donde no coinciden, decide la voz de la grabación."""
    d = np.zeros(len(L))
    O, V = senales(mel)
    A = _palabras(L)
    for M in otras:
        B = _palabras(M)
        if len(B) < 20:
            continue
        v = {}
        for i, j in pares([(w, s + d[k], k) for w, s, k in A], B):
            v.setdefault(A[i][2], []).append(B[j][1] - A[i][1] - d[A[i][2]])
        ks = sorted(k for k in v if len(v[k]) > 1)
        if len(ks) < max(5, .4 * len(L)):
            continue
        m = np.array([np.median(v[k]) for k in ks])
        m = np.array([np.median(m[max(0, i - 1):i + 2]) for i in range(len(m))])        # un verso solo no convence a nadie
        cortes = [0] + [i for i in range(1, len(m)) if abs(m[i] - m[i - 1]) > .4] + [len(m)]
        for a, b in zip(cortes, cortes[1:]):
            o = float(np.median(m[a:b]))
            if b - a < 3 or abs(o) < .4 or abs(o) > 60:
                continue
            k0, k1 = ks[a] if a else 0, ks[b] if b < len(ks) else len(L)
            if k0 and L[k0]["s"] + d[k0] + o < L[k0 - 1]["s"] + d[k0 - 1] + .3 or k1 < len(L) and L[k1 - 1]["s"] + d[k1 - 1] + o > L[k1]["s"] + d[k1] - .3:
                continue                            # pasaría por encima de otro verso
            ts = [w[1] + d[w[2]] for w in A if k0 <= w[2] < k1]
            if (_calce(ts, o, O, V) - _calce(ts, 0, O, V)) * np.sqrt(len(ts)) > CLARO:
                d[k0:k1] += o
    return d


def engancha(L, mel):
    """Cuánto mejor cae esta letra sobre la voz que corrida al azar. Medido en 28 temas: 0,16 o más si es la de esta grabación,
    y cerca de 0 si el video es otra edición del tema."""
    O, V = senales(mel)
    t = [w[0] for l in L for w in l["words"]]
    if len(t) < 40:
        return 1.0
    return max(_calce(t, o, O, V) for o in (0, .08, .16, .24)) - float(np.mean([_calce(t, s * k, O, V) for k in np.arange(3, 9, .37) for s in (-1, 1)]))


def acomoda(L, mel, guia=None, salto=1.6, deriva=.12, letra=.5, lim=12.0):
    """Corrimiento de cada verso de una partitura para que sus notas caigan donde se cantan de verdad. Busca el camino que más
    coincide con la melodía medida: quedarse igual es gratis, irse corriendo de a poco cuesta apenas y pegar un salto cuesta
    caro, así que hace falta que varias notas lo pidan. guia: la misma letra ya ubicada, que suma como segunda opinión."""
    paso = .05
    S = np.arange(-int(lim / paso), int(lim / paso) + 1) * paso
    alt, voz = np.asarray(mel["pitch"], float), np.asarray(mel["voiced"], float) > .5
    nf, K = len(alt), len(L)
    if K < 4:
        return np.zeros(K)
    acum = {}

    def suma(p):                                     # segundos cantados en esa nota, acumulados
        p = round(float(p)) % 12
        if p not in acum:
            acum[p] = np.concatenate([[0], np.cumsum(voz & (np.abs((alt - p + 6) % 12 - 6) < .8))]) * DT
        return acum[p]
    E = np.zeros((K, len(S)))
    for k, l in enumerate(L):
        for n in l["notes"]:
            if n.get("p") is not None and n["t"] in "ng":
                c = suma(n["p"])
                i, j = (np.clip(np.rint((n[q] + S) / DT).astype(int), 0, nf) for q in "se")
                E[k] += c[j] - c[i]
        E[k] -= E[k].mean()
    if guia:
        A, B, v = _palabras(L), _palabras(guia), {}
        for i, j in pares(A, B):
            v.setdefault(A[i][2], []).append(B[j][1] - A[i][1])
        for k, x in v.items():
            if len(x) > 1:
                E[k] += letra * min(len(x), 6) / 3 * np.clip(1 - np.abs(S - np.median(x)) / .3, 0, 1)
    V = E[0] - salto * (np.abs(S) > .2)
    atras = np.zeros((K, len(S)), int)
    for k in range(1, K):
        m = np.maximum.accumulate(V)
        d = np.concatenate([[0], np.flatnonzero(np.diff(m) > 0) + 1])
        cual = d[np.searchsorted(d, np.arange(len(S)), "right") - 1]                    # de dónde sale ese máximo
        tope = np.arange(len(S)) + int((L[k]["s"] - L[k - 1]["s"] - .3) / paso)         # sin pasar por encima del verso anterior
        tope = np.clip(tope, 0, len(S) - 1)
        mejor, de = m[tope] - salto, cual[tope]
        for q in (0, -1, 1, -2, 2):
            r = np.roll(V, q) - deriva * abs(q)
            if q > 0:
                r[:q] = -1e9
            elif q < 0:
                r[q:] = -1e9
            g = r > mejor
            mejor, de = np.where(g, r, mejor), np.where(g, np.arange(len(S)) - q, de)
        V, atras[k] = mejor + E[k], de
    i, o = int(V.argmax()), np.zeros(K)
    for k in range(K - 1, -1, -1):
        o[k] = S[i]
        i = atras[k, i]
    o[np.abs(o) < .075] = 0                          # menos que eso no se nota y es ruido de la medición
    return o


SILBA = re.compile(r"^(s|z|sh|ch|c[eiy]|ts|[さしすせそシスサセソ]|[сшщчцз])")
ESES = np.arange(-60, 61)                            # corrimientos que se prueban, de a 10 ms


def eses(a48):
    """Dónde arranca cada soplido agudo («s», «sh», «ch») de la voz, cada 10 ms. La guitarra, el piano y el bajo no soplan así,
    por eso sirve de prueba independiente de dónde empieza de verdad una palabra. a48: (n,2) a 48 kHz."""
    n = max(20, len(a48) // 480 - 2)
    w, fr = np.hanning(1024).astype(np.float32), np.fft.rfftfreq(1024, 1 / 48000)
    k = (fr > 4500) & (fr < 11000)
    E = np.zeros((2, n))
    for a in range(0, n, 2000):
        b = min(n, a + 2000)
        s = np.pad(np.asarray(a48[a * 480:b * 480 + 1024], np.float32), ((0, 1024), (0, 0)))
        for q, y in enumerate((s.mean(1), (s[:, 0] - s[:, 1]) / 2)):
            v = np.lib.stride_tricks.sliding_window_view(y, 1024)[::480][:b - a]
            E[q, a:b] = (np.abs(np.fft.rfft(v * w, axis=1)[:, k]) ** 2).sum(1)
    c = np.log(np.maximum(E[0] - E[1], .03 * E[0]) + 1e-7 * E[0].max() + 1e-12)          # la voz va al centro de la mezcla
    m = np.array([np.median(c[max(0, i - 60):i + 61]) for i in range(0, n, 10)])
    c = np.clip(c - np.interp(np.arange(n), np.arange(len(m)) * 10, m), 0, 4)
    t, i = np.concatenate([[0], np.cumsum(c)]), np.arange(n)
    f = lambda a, b: (t[np.clip(i + b, 0, n)] - t[np.clip(i + a, 0, n)]) / 9
    return np.maximum(0, f(0, 9) - f(-9, 0)).astype(np.float32)


def _sopla(w):
    w = "".join(c for c in unicodedata.normalize("NFKD", w.lower()) if not unicodedata.combining(c))
    return bool(SILBA.match(re.sub(r"^[^\w]+", "", w)))


def _por_eses(ts, F):
    """(corrimiento en segundos, qué tan nítido es)"""
    if len(ts) < 3:
        return 0.0, 0.0
    c = np.mean([F[np.clip(int(t * 100) + 4 + ESES, 0, len(F) - 1)] for t in ts], 0)
    c = np.convolve(np.pad(c, 3, "edge"), np.ones(7) / 7, "valid")
    i = int(c.argmax())
    x = c[np.abs(ESES - ESES[i]) > 15]
    return ESES[i] / 100, float((c[i] - x.mean()) / (x.std() + 1e-6))


NOTA = -.12                                          # la nota arranca en la vocal: la «s» de antes suena este rato antes


def soplidos(ts, F):
    """Cuánto antes (−) o después (+) de estos comienzos suena la «s» de verdad, en segundos. None si no está claro."""
    if F is None or len(ts) < 5:
        return None
    (d, z), (d1, z1), (d2, z2) = _por_eses(ts, F), _por_eses(ts[::2], F), _por_eses(ts[1::2], F)
    firme = z >= 6 or z >= 3.5 and min(z1, z2) > 2 and abs(d1 - d2) <= .07 and abs(d - d1) <= .07
    return d if firme and abs(d) <= .45 else None


def afina(L, F):
    """Corrimiento (s) para una letra que quedó enganchada a un instrumento y no a la voz. Si está bien, 0."""
    d = soplidos([w[0] for l in L for w in l["words"] if _sopla(w[2])], F)
    return d - NOTA if d is not None and abs(d - NOTA) > .06 else 0.0


def adelanto(lines, F):
    """Cuánto antes que la nota hay que pintar la palabra, para que se pinte cuando empieza a sonar y no cuando llega la vocal."""
    ts, p = [], " "
    for l in lines:
        for n in l["notes"]:
            x = n.get("x") or ""
            if (p.endswith(" ") or x.startswith(" ") or n is l["notes"][0]) and "~" not in x and _sopla(x.strip()):
                ts.append(n["s"])
            p = x
    d = soplidos(ts, F)
    return .08 if d is None else float(np.clip(-d - .04, 0, .25))


def sin_cola(L, orig, dur_letra, dur, mel):
    """Si el video es una toma más corta que la letra, puede quedar un verso suelto al final sobre la música de cierre: la letra
    seguía, había lugar para seguirla, y sin embargo nadie canta lo que viene."""
    if not dur_letra or dur > .9 * dur_letra or len(L) < 8 or len(orig) - len(L) < 3:
        return L
    O, V = senales(mel)
    c = [_calce([w[0] for w in l["words"]], 0, O, V) for l in L]
    tx = lambda l: "".join(w[2] for w in l["words"]).strip()
    while len(L) > 6 and dur - L[-1]["e"] > 3 and c[len(L) - 1] < .8 * np.median(c):
        k = max((i for i, l in enumerate(orig) if tx(l) == tx(L[-1])), default=len(orig))
        if k + 1 >= len(orig) or orig[k + 1]["s"] - orig[k]["e"] > 1.5:
            break
        L = L[:-1]
    return L


def corre(L, d):
    """Los versos de una letra o partitura, cada uno con su corrimiento."""
    N = []
    for l, o in zip(L, d):
        l = dict(l, s=l["s"] + o, e=l["e"] + o)
        if "words" in l:
            l["words"] = [[w[0] + o, w[1] + o, w[2]] for w in l["words"]]
        if "notes" in l:
            l["notes"] = [dict(n, s=n["s"] + o, e=n["e"] + o) for n in l["notes"]]
        N.append(l)
    return sorted(N, key=lambda l: l["s"])


def ubica(L, mel, palabra, d=None):
    """Letra lista para cantar: versos corridos a su lugar y palabras sobre la voz. Devuelve (versos, corrimiento típico)."""
    if len(L) < 4:
        return L, 0.0
    if d is None:
        d = tramos(L, mel, palabra)
    N = [dict(l, s=l["s"] + o, e=l["e"] + o, words=[[w[0] + o, w[1] + o, w[2]] for w in l["words"]]) for l, o in zip(L, d) if np.isfinite(o)]
    if not palabra:
        O, V = senales(mel)
        for i, l in enumerate(N):
            ws = l["words"]
            tope = min(N[i + 1]["s"] if i + 1 < len(N) else l["e"], l["s"] + 14)
            c = [syllables(w[2]) for w in ws]
            if len(ws) < 2 or (tope - l["s"]) / sum(c) < DENSO:
                continue
            q = verso(c, l["s"], tope, O, V, N[i - 1]["words"][-1][0] + .1 if i else None)
            if q:
                l["words"] = [[round(s, 3), round(e, 3), w[2]] for (s, e), w in zip(q, ws)]
                l["s"], l["e"] = l["words"][0][0], l["words"][-1][1]
    N.sort(key=lambda l: l["s"])
    for x, y in zip(N, N[1:]):                      # un verso no pisa al siguiente
        if x["e"] > y["s"] > x["s"]:
            x["e"] = y["s"]
            for w in x["words"]:
                w[0] = min(w[0], y["s"] - .05)
                w[1] = max(w[0] + .04, min(w[1], y["s"]))
    return N, float(np.nanmedian(d))


def marcada(M, mel, dur):
    """Letra marcada a mano: M = [[segundo, texto]]. Quien marca aprieta un poquito tarde y con pulso irregular, así que cada
    comienzo se corre a la entrada de la voz más cercana, y las palabras se reparten sobre lo que se canta."""
    O, V = senales(mel)
    M = sorted((float(s), str(x).strip()) for s, x in M if str(x).strip())
    if not M:
        return []
    q = np.arange(-int(.42 / H), int(.18 / H) + 1)                  # lo normal es apretar tarde, no temprano
    n = len(O)
    p = np.zeros((len(M), len(q)))
    for k, (s, _) in enumerate(M):
        i = int(round(s / H)) + q
        g = lambda j: V[np.clip(i + j, 0, n - 1)]
        p[k] = O[np.clip(i, 0, n - 1)] + 1.2 * (g(1) + g(2) + g(3)) / 3 - 1.2 * (g(-1) + g(-2) + g(-3)) / 3
    comun = p.mean(0)                                               # la demora de esta persona en este tema
    c = float(q[(comun - .8 * np.abs(q * H + .1)).argmax()] * H)
    L = []
    for k, (s, x) in enumerate(M):
        s = s + float(q[(p[k] - ((q * H - c) / .1) ** 2 / 2).argmax()] * H)
        s = max(.05, s, L[-1]["s"] + .2 if L else 0)
        sig = M[k + 1][0] + c if k + 1 < len(M) else dur
        ws = spread(x, s, max(s + .4, min(sig - .05, s + 14)))
        L.append(dict(s=s, e=ws[-1][1], who=0, words=[list(w) for w in ws]))
    for x, y in zip(L, L[1:]):
        if x["e"] > y["s"]:
            x["e"] = max(x["s"] + .1, y["s"])
    return ubica(L, mel, False, np.zeros(len(L)))[0]


def ubica_todas(cands, mel, dur):
    """Todas las letras puestas sobre la voz y ordenadas de mejor a peor: ([cand], {id: (versos, corrimiento)})."""
    corr = consenso(cands, mel)
    S = {c["id"]: ubica(c["lines"], mel, c["sync"] == "word", corr.get(c["id"])) for c in cands}
    O, V = senales(mel)
    cae = lambda L: _calce([w[0] for l in L for w in l["words"]], 0, O, V) if L else 0.0
    pal = [c for c in cands if c["sync"] == "word" and len(c["lines"]) >= 6]
    if pal and max(cae(S[c["id"]][0]) for c in pal) < 1.38 and not any(c["sync"] != "word" and c.get("dur") and abs(c["dur"] - dur) < .03 * dur for c in cands):
        # ninguna calza: esta toma se canta a otra velocidad que el disco. Manda el texto en el que coinciden más fuentes
        T = {c["id"]: [w[0] for w in _palabras(c["lines"])] for c in cands}
        apoyo = lambda c: max([sum(m.size for m in difflib.SequenceMatcher(None, T[c["id"]], T[o["id"]], autojunk=False).get_matching_blocks() if m.size > 1) / max(1, len(T[c["id"]]))
                               for o in cands if o is not c] or [1.0])
        mejor = None
        for c in sorted(pal, key=lambda c: -apoyo(c))[:3]:
            E = elastica(c["lines"], mel)
            v = cae(E) + 3 * min(1.0, apoyo(c)) - .4 * (1 - len(E) / len(c["lines"]))
            if len(E) >= 4 and cae(E) > cae(S[c["id"]][0]) + .45 and (mejor is None or v > mejor[0]):
                mejor = v, c, E
        if mejor:
            _, c, E = mejor
            S[c["id"]] = E, S[c["id"]][1]
            return [c] + [o for o in cands if o is not c], S
    U = {k: u[0] for k, u in S.items()}
    R = orden(cands, U, mel, acuerdo(cands, corr))
    n = {c["id"]: sum(len(w[2].split()) for l in c["lines"] for w in l["words"]) for c in cands}
    if len(R) > 2 and n[R[0]["id"]] < .985 * np.median(list(n.values())):   # le faltan palabras que las demás tienen: gana una completa que calce igual de bien
        a = R[0]
        o = next((o for o in R[1:] if o["sync"] == a["sync"] and n[o["id"]] >= .985 * np.median(list(n.values())) and cae(U[o["id"]]) > cae(U[a["id"]]) - .15), None)
        if o:
            R.remove(o)
            R.insert(0, o)
    return R, S


def lista(mel):
    """Compila lo pesado con una letra inventada, para que la primera canción no espere."""
    L = [dict(s=1.0 + 2 * k, e=2.6 + 2 * k, words=[[1.0 + 2 * k + .4 * j, 1.3 + 2 * k + .4 * j, "la "] for j in range(4)]) for k in range(4)]
    ubica(L, mel, False)
    elastica(L, mel)
    pares(_palabras(L), _palabras(L))
