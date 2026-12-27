"""Divide la letra en estrofas, estribillo y puentes, para no mezclar nunca dos partes en la misma pantalla.
Si alguna fuente trae las partes marcadas (Apple), se usan. Si no: lo que se repite es estribillo."""
import re
import unicodedata

import numpy as np

NOMBRE = {"verse": "estrofa", "chorus": "estribillo", "hook": "estribillo", "refrain": "estribillo", "prechorus": "pre", "postchorus": "estribillo",
          "bridge": "puente", "intro": "intro", "outro": "final"}


def _pal(x):
    x = unicodedata.normalize("NFD", x.lower())
    x = unicodedata.normalize("NFC", "".join(c for c in x if not "\u0300" <= c <= "\u036f")).replace("'", "").replace("’", "")
    return re.findall(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]|[^\W\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]+", x)


def _texto(l):
    ws = l.get("words")
    return _pal("".join(w[2] for w in ws) if ws else "".join(n["x"] or "" for n in l["notes"]).replace("~", ""))


def _igual(a, b):
    """Parecido entre dos versos: palabras en común sobre el total, de 0 a 1."""
    if not a or not b:
        return 0.0
    c = dict()
    for w in a:
        c[w] = c.get(w, 0) + 1
    k = 0
    for w in b:
        if c.get(w, 0) > 0:
            c[w] -= 1
            k += 1
    return 2 * k / (len(a) + len(b))


def detecta(tx, s, e, corte=None):
    """tx: palabras de cada verso; corte: índices donde la fuente separa estrofas (si se sabe).
    Devuelve [(tipo, primer verso, último + 1)]."""
    n = len(tx)
    if n < 4:
        return [("estrofa", 0, n)] if n else []
    M = np.array([[_igual(a, b) for b in tx] for a in tx]) > .7
    # rachas: el mismo grupo de versos cantado en otro lugar del tema
    usos = {}
    for d in range(2, n):
        i = 0
        while i + d < n:
            k = i
            falla = 0
            fin = i
            while k + d < n and (M[k, k + d] or (falla < 1 and k > i and k + d + 1 < n and M[k + 1, k + d + 1])):
                if M[k, k + d]:
                    fin = k + 1
                else:
                    falla += 1
                k += 1
            if fin - i >= 2 and M[i, i + d] and d >= fin - i:
                usos.setdefault((i, fin - i), set()).update((i, i + d))
            i = max(fin, i + 1) if M[i, i + d] else i + 1
    rep = np.zeros(n)
    for (i, L), donde in usos.items():
        if sum(len(tx[q]) for q in range(i, i + L)) < 6:
            continue
        for a in donde:
            rep[a:a + L] += 1
    es = rep > 0
    # una línea suelta en el medio de un estribillo también es estribillo
    for i in range(1, n - 1):
        if es[i - 1] and es[i + 1] and not es[i] and s[i + 1] - e[i - 1] < 9:
            es[i] = True
    if es.mean() > .8:                                     # casi todo se repite: el estribillo es lo que más
        m = np.median(rep)
        es2 = rep > m
        es = es2 if .15 < es2.mean() < .8 else es
    pausa = np.array([0] + [s[i] - e[i - 1] for i in range(1, n)])
    tip = np.median(np.maximum(pausa[1:], .05))
    b = [0]
    for i in range(1, n):
        largo = i - b[-1]
        if es[i] != es[i - 1] or (corte and i in corte) or (not corte and largo >= 3 and pausa[i] > max(1.6, 3 * tip)) or pausa[i] > 7:
            b.append(i)
        elif es[i] and largo >= 4 and n - i >= 4 and M[i, b[-1]] and M[min(i + 1, n - 1), min(b[-1] + 1, n - 1)]:
            b.append(i)                                    # el estribillo vuelve a empezar pegado al anterior
    b.append(n)
    P = [["estribillo" if es[a:z].mean() >= .5 else "estrofa", a, z] for a, z in zip(b, b[1:])]
    i = 0                                                  # un verso suelto no es una parte: va con el vecino más cercano
    while i < len(P) and len(P) > 1:
        t, a, z = P[i]
        if z - a > 1:
            i += 1
            continue
        izq, der = pausa[a] if i else 99, pausa[z] if z < n else 99
        if i and i + 1 < len(P) and (P[i - 1][0] == t) != (P[i + 1][0] == t) and max(izq, der) < 7:
            izq, der = (0, 1) if P[i - 1][0] == t else (1, 0)
        if izq <= der:
            P[i - 1][2] = z
        else:
            P[i + 1][1] = a
        P.pop(i)
        i = max(0, i - 1)
    est = [i for i, p in enumerate(P) if p[0] == "estribillo"]
    if len(est) >= 2:
        for i, p in enumerate(P):
            if p[0] == "estrofa" and i > est[-1]:
                p[0] = "final"
        # puente: lo que no se repite, entre los últimos dos estribillos, si antes ya hubo otra estrofa entre estribillos
        medio = [[i for i in range(a + 1, z) if P[i][0] == "estrofa"] for a, z in zip(est, est[1:])]
        medio = [x for x in medio if x]
        antes = any(P[i][0] == "estrofa" for i in range(est[0]))
        if medio and len(medio) >= (2 if antes else 3):
            for i in medio[-1]:
                P[i][0] = "puente"
    return [tuple(p) for p in P]


def nombra(pars):
    """Párrafos sin nombre -> qué es cada uno. El que más se repite es el estribillo; el que siempre lo antecede, el pre;
    lo que aparece una sola vez antes del último estribillo, el puente."""
    n = len(pars)
    M = np.array([[_igual(a, b) for b in pars] for a in pars]) > .6
    g = [-1] * n
    for i in range(n):
        g[i] = next((g[j] for j in range(i) if M[i, j]), i)
    veces = {k: [i for i in range(n) if g[i] == k] for k in set(g)}
    rep = {k: v for k, v in veces.items() if len(v) > 1}
    if not rep:
        return ["estrofa"] * n
    est = max(rep, key=lambda k: (len(rep[k]) * min(len(pars[k]), 40), k))
    r = ["estrofa"] * n
    for k, v in rep.items():
        pega = np.mean([any(0 <= i + d < n and g[i + d] == est for d in (-1, 1)) for i in v])
        antes = all(i + 1 < n and g[i + 1] == est for i in v)
        for i in v:
            r[i] = "estribillo" if k == est else "pre" if antes else "estribillo" if pega >= .5 else "estrofa"
    c = [i for i in range(n) if r[i] == "estribillo"]
    solo = lambda i: r[i] == "estrofa" and len(veces[g[i]]) == 1
    for i in range(c[-1] + 1, n):
        if solo(i):
            r[i] = "final"
    tandas = [i for i in c if i == 0 or r[i - 1] != "estribillo"]
    if len(tandas) >= 3:
        for i in range(tandas[-2] + 1, tandas[-1]):
            if solo(i):
                r[i] = "puente"
    return r


def fuentes(lyrics):
    """Las maneras en que las fuentes separan esta letra, de la más confiable a la menos: [[(tipo, palabras)]]."""
    con, sin = [], []
    for l in lyrics:
        p = l.get("partes")
        if not p:
            p = []
            for x in l.get("lines") or []:
                q = x.get("sec")
                if not q:
                    p = []
                    break
                if not p or p[-1][2] != q[0]:
                    p.append([q[1], [], q[0]])
                p[-1][1].extend(_texto(x))
        p = [(x[0], x[1] if isinstance(x[1], list) else _pal(x[1])) for x in p]
        p = [x for x in p if x[1]]
        if len(p) < 3:
            continue
        nom = [NOMBRE.get(re.sub(r"[^a-z]", "", (a or "").lower())) for a, _ in p]
        if sum(x is not None for x in nom) > .8 * len(p) and "estribillo" in nom:
            con.append([(a or "estrofa", w) for a, (_, w) in zip(nom, p)])
        elif len(p) > 3 and np.median([len(w) for _, w in p]) < 70:
            sin.append(list(zip(nombra([w for _, w in p]), [w for _, w in p])))
    return con + sorted(sin, key=lambda p: -len(p))


def alinea(tx, p):
    """Para cada palabra de la letra, a qué parte pertenece (o -1). Compara palabra por palabra y en orden."""
    a = [w for l in tx for w in l]
    b = [(w, k) for k, (_, ws) in enumerate(p) for w in ws]
    if not a or not b:
        return []
    ix = {}
    A = np.array([ix.setdefault(w, len(ix)) for w in a])
    B = np.array([ix.setdefault(w, len(ix)) for w, _ in b])
    E = (A[:, None] == B[None]).astype(float)
    S = E.copy()
    S[1:, 1:] += .3 * E[1:, 1:] * E[:-1, :-1]              # mejor si la palabra de al lado también coincide
    S[:-1, :-1] += .3 * E[:-1, :-1] * E[1:, 1:]
    D = np.zeros((len(a) + 1, len(b) + 1))
    for i in range(len(a)):
        D[i + 1, 1:] = np.maximum.accumulate(np.maximum(D[i, 1:], np.where(E[i] > 0, D[i, :-1] + S[i], 0)))
    r, i, j = [-1] * len(a), len(a), len(b)
    while i and j:
        if D[i, j] == D[i, j - 1]:
            j -= 1
        elif D[i, j] == D[i - 1, j]:
            i -= 1
        else:
            r[i - 1] = b[j - 1][1]
            i, j = i - 1, j - 1
    return r


def _corta(l, k):
    """Un renglón que agarra el final de una parte y el comienzo de otra se separa en dos."""
    a, b = l["notes"][:k], l["notes"][k:]
    return dict(l, notes=a, e=a[-1]["e"]), dict(l, notes=b, s=b[0]["s"])


def dividir(lines, lyrics=()):
    """Devuelve los versos con `pt` (qué parte es) y `np` (número de parte)."""
    tx = [_texto(l) for l in lines]
    for p in fuentes(lyrics):
        w = alinea(tx, p)
        if not w or np.mean([x >= 0 for x in w]) < .6:
            continue
        out, sec, i = [], [], 0
        for l, x in zip(lines, tx):
            q = [k for k in w[i:i + len(x)] if k >= 0]
            i += len(x)
            if q and q[0] != q[-1] and q == sorted(q) and min(q.count(q[0]), q.count(q[-1])) >= 3 and len(set(q)) == 2:
                c, n = 0, 0
                while n < len(l["notes"]) and c < len(x) - q.count(q[-1]):
                    c = len(_pal("".join(m["x"] or "" for m in l["notes"][:n + 1]).replace("~", "")))
                    n += 1
                while n < len(l["notes"]) and not re.search(r"\s$", l["notes"][n - 1]["x"] or ""):
                    n += 1
                if 0 < n < len(l["notes"]):
                    out += _corta(l, n)
                    sec += [q[0], q[-1]]
                    continue
            out.append(l)
            sec.append(max(set(q), key=q.count) if q and len(q) >= .34 * len(x) else None)
        n = len(out)
        for i in range(n):                                 # lo que no coincide va con el vecino más cercano en el tiempo
            if sec[i] is None:
                j = next((j for j in range(i + 1, n) if sec[j] is not None), None)
                a = out[i]["s"] - out[i - 1]["e"] if i else 1e9
                b = out[j]["s"] - out[j - 1]["e"] if j is not None else 1e9
                sec[i] = sec[i - 1] if i and a <= b else sec[j] if j is not None else 0
        for i in range(1, n):
            sec[i] = max(sec[i], sec[i - 1])
        for l, k in zip(out, sec):
            l["pt"], l["np"] = p[k][0], k
        return out
    s, e = [l["s"] for l in lines], [l["e"] for l in lines]
    for k, (t, a, z) in enumerate(detecta(tx, s, e)):
        for l in lines[a:z]:
            l["pt"], l["np"] = t, k
    return lines
