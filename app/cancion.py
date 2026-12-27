"""Arma la partitura final (versos con notas) a partir de un UltraStar o de letra + melodía medida."""
import numpy as np

from .analysis import DT


def from_lyrics(lines, mel, off=0.0):
    """Cada palabra toma la nota que el cantante canta en ese momento en la grabación."""
    P, V = mel["pitch"], mel["voiced"]
    nf = len(P)
    out = []
    for ln in lines:
        notes = []
        ws = ln["words"]
        for w in ws:
            s, e, x = w[0] + off, w[1] + off, w[2]
            if e <= 0:
                continue
            a, b = max(0, int(round(s / DT))), min(nf, int(round(e / DT)))
            segs = segment(P[a:b], V[a:b]) if b - a >= 3 else []
            if not segs:
                notes.append(dict(s=round(s, 3), e=round(e, 3), p=None, t="r", x=x))
                continue
            for k, (i, j, p) in enumerate(segs):
                ns = s if k == 0 else (a + i) * DT
                ne = (a + segs[k + 1][0]) * DT if k + 1 < len(segs) else max((a + j) * DT, min(e, (a + j) * DT + .06))
                notes.append(dict(s=round(ns, 3), e=round(max(ne, ns + .06), 3), p=round(float(p), 2), t="n",
                                  x=x if len(segs) == 1 else (x.rstrip() if k == 0 else ("~ " if k == len(segs) - 1 and x.endswith(" ") else "~"))))
        if notes:
            for i in range(1, len(notes)):
                notes[i - 1]["e"] = min(notes[i - 1]["e"], max(notes[i]["s"], notes[i - 1]["s"] + .05))
            out.append(dict(s=notes[0]["s"], e=notes[-1]["e"], who=ln["who"], notes=notes, **({"sec": ln["sec"]} if ln.get("sec") else {})))
    fold_octaves(out)
    afinar(out, mel)
    unir(out)
    recortar(out, mel)
    out = sin_voz(out, mel)
    dudosas(out, mel)
    golden(out)
    return out


def sin_voz(lines, mel, verso=.35, cola=.5):
    """Saca lo que nadie canta en este video: versos enteros sin voz (finales cortados, partes instrumentales)
    y colas de palabra donde la voz ya se fue y la medición siguió a un instrumento."""
    v = np.clip(mel["vocal"], 0, 1) * (.35 + .65 * mel["voiced"])
    med = lambda s, e: float(v[int(max(0, s) / DT):max(int(max(0, s) / DT) + 1, int(e / DT))].mean()) if s / DT < len(v) - 1 else 0.0
    if len(lines) < 4:
        return lines
    niv = np.array([np.average([med(n["s"], n["e"]) for n in l["notes"]], weights=[n["e"] - n["s"] for n in l["notes"]]) for l in lines])
    ref = float(np.median(niv))
    mudo = niv < verso * ref
    out, i, fuera, bajo = [], 0, set(), set()
    while i < len(lines):                                # un verso suelto entre versos cantados está cantado bajito o a coro: se queda
        k = i
        while k < len(lines) and mudo[k]:
            k += 1
        if k > i:
            (fuera if not i or k == len(lines) or k - i > 2 else bajo).update(range(i, k))
        i = max(k, i + 1)
    for i, l in enumerate(lines):
        if i in fuera:
            continue
        if i in bajo:                                    # se muestra la letra, sin pedir una nota que no se pudo medir
            t = []
            for n in l["notes"]:
                if t and n["x"].strip() == "~":
                    t[-1]["e"] = n["e"]
                    t[-1]["x"] += " " if n["x"].endswith(" ") and not t[-1]["x"].endswith(" ") else ""
                else:
                    t.append(dict(n, p=None, t="r"))
            out.append(dict(l, notes=t))
            continue
        r = []
        for n in l["notes"]:
            if r and n["x"].strip() == "~" and med(n["s"], n["e"]) < cola * min(ref, med(r[-1]["s"], r[-1]["e"])):
                if n["x"].endswith(" ") and not r[-1]["x"].endswith(" "):
                    r[-1]["x"] += " "
                continue
            r.append(n)
        out.append(dict(l, notes=r, e=r[-1]["e"]))
    return out


ESCALAS = [np.isin(np.arange(12), x) for x in ([0, 2, 4, 5, 7, 9, 11], [0, 2, 3, 5, 7, 8, 10, 11])]
CORTA = .13


def afinar(lines, mel):
    """Una nota de la escala por sílaba, como en una partitura: el camino que mejor junta lo que
    se midió, la tonalidad del tema y saltos cantables. Conserva cada subida y bajada."""
    ns = [n for l in lines for n in l["notes"] if n["p"] is not None]
    if not ns:
        return
    P, V, Q = mel["pitch"], mel["voiced"], mel["chroma"]
    p, w = np.array([n["p"] for n in ns]), np.array([n["e"] - n["s"] for n in ns])
    tun = float(np.angle((w * np.exp(2j * np.pi * p)).sum()) / 2 / np.pi)
    h = np.zeros(12)
    np.add.at(h, np.round(p - tun).astype(int) % 12, w)
    c = Q.sum(0)
    h = h / h.max() + .3 * c / (c.max() + 1e-9)
    _, k, j = max(((h * np.roll(E, k)).sum(), k, j) for j, E in enumerate(ESCALAS) for k in range(12))
    esc = np.roll(ESCALAS[j], k)
    C, K = [], []
    for n in ns:
        a = min(int(n["s"] / DT), len(P) - 1)
        b = max(a + 1, int(n["e"] / DT))
        r = int(round(n["p"] - tun))
        q = P[a:b] - tun
        q = np.where(np.abs(q - r) > 7, r + (q - r + 6) % 12 - 6, q)
        ks, v = r + np.arange(-4, 5), V[a:b] + .02
        d = np.minimum(np.abs(q[None] - ks[:, None]), 3)
        C.append((d * v).sum(1) / v.sum() - .3 * Q[a:b].mean(0)[ks % 12] + .35 * ~esc[ks % 12])
        K.append(ks)
    best, back = C[0], []
    for i in range(1, len(ns)):
        sal = .08 * np.maximum(0, np.abs(K[i][:, None] - K[i - 1][None]) - 4)
        t = best[None] + sal * (1 if ns[i]["s"] - ns[i - 1]["e"] < .5 else .3)
        back.append(t.argmin(1))
        best = t.min(1) + C[i]
    i = [int(best.argmin())]
    for b in reversed(back):
        i.append(int(b[i[-1]]))
    for n, x, ks in zip(ns, i[::-1], K):
        n["p"] = round(float(ks[x]) + tun, 2)


def unir(lines):
    """Dentro de una palabra: junta pedazos con la misma nota y los adornos demasiado cortos para verse."""
    for l in lines:
        r = l["notes"]
        while True:
            c = []
            for k in range(1, len(r)):
                a, b = r[k - 1], r[k]
                if b["x"].strip() == "~" and a["p"] is not None and b["p"] is not None and b["s"] - a["e"] < .12:
                    d = min(a["e"] - a["s"], b["e"] - b["s"])
                    if a["p"] == b["p"] or d < CORTA:
                        c.append((0 if a["p"] == b["p"] else d, k))
            if not c:
                break
            k = min(c)[1]
            a, b = r[k - 1], r[k]
            if b["e"] - b["s"] > a["e"] - a["s"]:
                a["p"] = b["p"]
            a["e"] = b["e"]
            if b["x"].endswith(" ") and not a["x"].endswith(" "):
                a["x"] += " "
            r.pop(k)


def recortar(lines, mel):
    """La nota termina donde la voz deja de oírse, no donde empieza la palabra siguiente."""
    v = np.convolve(np.clip(mel["vocal"], 0, 1) * (.35 + .65 * mel["voiced"]), np.ones(5) / 5, "same")
    for l in lines:
        for n in l["notes"]:
            a, b = int(n["s"] / DT), int(n["e"] / DT)
            x = v[a:b]
            if len(x) >= 10:
                k = np.flatnonzero(x > .4 * np.percentile(x, 85))
                if len(k):
                    n["e"] = round(min(n["e"], max((a + k[-1] + 3) * DT, n["s"] + .12)), 3)


PESOS = np.array([.27, .15, .35, -.13, .2, .05, .38, .87])     # regresión contra 11 partituras humanas
MEDIA = np.array([.667, .835, .142, .766, -1.021, -.678, .329])
DESVIO = np.array([.223, .189, .16, .107, 1.451, .864, .279])


def dudosas(lines, mel):
    """Marca con "q" las notas que la medición no puede asegurar: se muestran aparte y puntúan menos."""
    ns = [n for l in lines for n in l["notes"] if n["p"] is not None]
    for i, n in enumerate(ns):
        a = min(int(n["s"] / DT), len(mel["pitch"]) - 1)
        b = max(a + 2, int(n["e"] / DT))
        p, c = mel["pitch"][a:b], mel["chroma"][a:b].mean(0)
        k = int(round(n["p"])) % 12
        otra = np.delete(c, [k, (k + 1) % 12, (k - 1) % 12]).max()
        sal = min([abs(n["p"] - ns[j]["p"]) for j in (i - 1, i + 1) if 0 <= j < len(ns)] or [0])
        x = np.array([mel["voiced"][a:b].mean(), (np.abs((p - n["p"] + 6) % 12 - 6) < .8).mean(), c[k] - otra, c[k], -sal, -p.std(), n["e"] - n["s"]])
        if 1 / (1 + np.exp(-(np.append((x - MEDIA) / DESVIO, 1) @ PESOS))) < .57:
            n["q"] = 1


def curvas(lines, mel):
    """La forma real de cada nota en la voz del disco: subidas, caídas y adornos que el escalón esconde.
    Va en "cv": desvíos en semitonos cada 50 ms, solo en las notas que de verdad se mueven."""
    P, V = mel["pitch"], mel["voiced"]
    for l in lines:
        for n in l["notes"]:
            n.pop("cv", None)
            a, b = max(0, int(round(n["s"] / DT))), min(len(P), int(round(n["e"] / DT)))
            if n.get("p") is None or b - a < 10:
                continue
            ok = V[a:b] > .22
            if ok.mean() < .6:
                continue
            i = np.flatnonzero(ok)
            d = np.interp(np.arange(b - a), i, (P[a:b][i] - n["p"] + 6) % 12 - 6)
            d = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(d, 3, mode="edge"), 7), axis=1)      # sin vibrato ni saltos sueltos
            d = np.convolve(np.pad(d, 3, mode="edge"), np.ones(7) / 7, "valid")
            if np.percentile(np.abs(d), 95) > 3.5:         # eso no es un adorno: la medición siguió a otra cosa
                continue
            lejos = np.abs(d) > .7
            if lejos.sum() * DT < .09 or (np.abs(d) < .7).mean() < .3:
                continue
            m = max(3, int(round((b - a) * DT / .05)) + 1)
            n["cv"] = np.interp(np.linspace(0, len(d) - 1, m), np.arange(len(d)), d).round(1).tolist()


def estabilidad(l, mel):
    """Qué parte del verso se queda quieta en una nota: cantando rápido, alta; rapeando, baja, porque la voz resbala."""
    r = w = 0.0
    for n in l["notes"]:
        a = int(n["s"] / DT)
        b = max(a + 3, int(n["e"] / DT))
        p, k = mel["pitch"][a:b], mel["voiced"][a:b] > .22
        w += b - a
        if k.sum() > 2:
            q = p[k]
            r += (b - a) * np.mean(np.abs(q - np.median(q)) < .6) * k.mean()
    return r / w if w else 0.0


def habladas(lines, mel, medida):
    """Versos de rap, hablados o gritados: ahí no hay una nota que afinar, así que cuentan solo el ritmo y la voz."""
    den, ver = [], []
    for l in lines:
        ns = [n for n in l["notes"] if n.get("p") is not None and "~" not in (n.get("x") or "")]
        den.append(len(ns) / max(.4, ns[-1]["e"] - ns[0]["s"]) if len(ns) >= 5 else 0.0)
        ver.append(ns)
    d = np.array([x for x in den if x])
    rap = medida and len(d) > 12 and np.median(d) > 4.3 and np.median([estabilidad(l, mel) for l, k in zip(lines, den) if k]) < .69
    out = []
    for l, k, ns in zip(lines, den, ver):
        h = False
        if k and medida:
            h = rap and k > 3.5
        elif k:
            r = max(n["p"] for n in ns) - min(n["p"] for n in ns)
            h = (r <= 2 or k > 4.2 and r <= 5) and agreement([(n["s"], n["e"], n["p"]) for n in ns], mel, 1.2) < .4
        out.append(dict(l, notes=[dict(n, p=None, t="r", h=1) if n.get("p") is not None else n for n in l["notes"]]) if h else l)
    return out


MINSTEP, MINLEN = 1.0, 8     # una nota nueva dentro de una palabra: 1 semitono y 160 ms como mínimo


def segment(p, v):
    """Divide la curva de afinación de una palabra en notas estables."""
    ok = v > .22
    if ok.sum() < max(3, .28 * len(p)):
        return []
    q = p.astype(float).copy()
    idx = np.flatnonzero(ok)
    d = np.abs(np.diff(q[idx]))
    if len(d) and (d > 1.2).mean() > .35:           # salta sin parar: no hay una nota clara
        return []
    q = np.interp(np.arange(len(p)), idx, q[idx])
    if len(q) >= 7:                                 # mediana de 140 ms: quita vibrato y saltos
        pad = np.pad(q, 3, mode="edge")
        q = np.median(np.lib.stride_tricks.sliding_window_view(pad, 7), axis=1)
    segs = []
    i = int(idx[0])
    end = int(idx[-1]) + 1
    st = i
    ref = q[i]
    for k in range(i + 1, end):
        cur = np.median(q[st:k])
        if abs(q[k] - cur) > MINSTEP and np.all(np.abs(q[k:k + 6] - cur) > MINSTEP - .1) and k - st >= MINLEN and end - k >= MINLEN:
            segs.append([st, k])
            st = k
    segs.append([st, end])
    del ref
    r = []
    for a, b in segs:
        c = q[a:b]
        m = np.median(c[len(c) // 5:max(len(c) // 5 + 1, len(c) - len(c) // 8)])
        if r and abs(m - r[-1][2]) < .5:
            r[-1][1] = b
        else:
            r.append([a, b, m])
    return r


def fold_octaves(lines):
    """Una nota suelta y corta que salta una octava y vuelve es un error de medición. Los saltos que duran son del
    cantante y se muestran: contra partituras hechas a mano, acercar todo a las vecinas borraba saltos reales."""
    ns = [n for l in lines for n in l["notes"] if n["p"] is not None]
    for a, n, b in zip(ns, ns[1:], ns[2:]):
        if n["e"] - n["s"] >= .3 or n["s"] - a["e"] > .6 or b["s"] - n["e"] > .6 or abs(a["p"] - b["p"]) > 5:
            continue
        m = (a["p"] + b["p"]) / 2
        while n["p"] - m > 9:
            n["p"] = round(n["p"] - 12, 2)
        while m - n["p"] > 9:
            n["p"] = round(n["p"] + 12, 2)


def golden(lines, share=.07):
    c = sorted((n for l in lines for n in l["notes"] if n["p"] is not None and not n.get("q") and n["e"] - n["s"] > .35),
               key=lambda n: n["s"] - n["e"])
    tot = sum(n["e"] - n["s"] for l in lines for n in l["notes"]) or 1
    got = 0
    for n in c:
        if got > tot * share * 2:
            break
        n["t"] = "g"
        got += n["e"] - n["s"]


def shift(lines, off):
    return [dict(l, s=l["s"] + off, e=l["e"] + off, notes=[dict(n, s=round(n["s"] + off, 3), e=round(n["e"] + off, 3)) for n in l["notes"]])
            for l in lines]


def pitch_notes(lines):
    return [(n["s"], n["e"], n["p"]) for l in lines for n in l["notes"] if n["t"] in "ng" and n["p"] is not None]


def agreement(notes, mel, tol=1.0):
    """% del tiempo de las notas en que la melodía medida coincide (sin contar octava)."""
    ok = tot = 0
    for s, e, p in notes:
        a, b = int(s / DT), int(e / DT) + 1
        x, v = mel["pitch"][a:b], mel["voiced"][a:b]
        x = x[v > .22]
        if len(x):
            d = np.abs((x - p + 6) % 12 - 6)
            ok += (d <= tol).sum()
            tot += len(d)
    return ok / tot if tot else 0.0


def song_key(mel):
    """Tonalidad (0-11, modo 0 mayor / 1 menor) con perfiles de Krumhansl."""
    c = mel["chroma"].sum(0)
    maj = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
    mi = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
    b = max(((np.corrcoef(np.roll(pr, k), c)[0, 1], k, m) for m, pr in enumerate((maj, mi)) for k in range(12)))
    return b[1], b[2]


def split_duet(lines, n, partes=True):
    """Reparte los versos entre n personas (who = 1..n; 0 = todos). Con dos, respeta las partes del dueto si vienen marcadas."""
    if n < 2:
        return [dict(l, who=0) for l in lines]
    if n == 2 and partes and len({l["who"] for l in lines} & {1, 2}) == 2:
        return lines
    if len({l.get("np") for l in lines}) >= 3:       # por estrofas enteras; el estribillo, todos juntos
        trozos = []
        for l in lines:
            if not trozos or trozos[-1][0].get("np") != l.get("np") or len(trozos[-1]) >= 4 and l["s"] - trozos[-1][-1]["e"] > 2.5:
                trozos.append([])
            trozos[-1].append(l)
        out, w, coro = [], 0, sum(len(t) for t in trozos if t[0].get("pt") == "estribillo")
        for t in trozos:
            junto = t[0].get("pt") == "estribillo" and coro < .6 * len(lines)
            m = [t] if junto or len(t) < 6 else [t[:len(t) // 2], t[len(t) // 2:]]
            for q in m:
                out += [dict(l, who=0 if junto else w + 1) for l in q]
                w = w if junto else (w + 1) % n
        if len({l["who"] for l in out} - {0}) == n:
            return out
    out, w, last, k = [], 0, None, 0
    for l in lines:                                 # sin partes marcadas: alterna cada 4 versos o en las pausas
        if last is not None and (k >= 4 or l["s"] - last > 4):
            w, k = (w + 1) % n, 0
        out.append(dict(l, who=w + 1))
        k += 1
        last = l["e"]
    return out


def word_spans(lyrics, dur):
    """Tramos cantados según la mejor letra cuya duración coincide con el video (None si ninguna)."""
    for l in lyrics:
        if l["source"] != "yt" and l.get("dur") and abs(l["dur"] - dur) <= 1.2:
            return [(w[0], w[1]) for ln in l["lines"] for w in ln["words"]]
    return None
