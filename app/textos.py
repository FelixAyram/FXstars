"""Limpieza y comparación de títulos."""
import re
import unicodedata

_JUNK = re.compile(
    r"[\(\[\{【][^\)\]\}】]*(official|oficial|video|v[ií]deo|audio|lyric|letra|hd|4k|hq|remaster|visuali[sz]er|clip|mv|m/v|"
    r"\btake \d+|out-?take|alternate|movie master|\bmono\b|karaoke|instrumental|live|en vivo|sub|explicit|prod|color coded|ao vivo|cover art|full album|20\d\d|19\d\d)[^\)\]\}】]*[\)\]\}】]", re.I)
_TAIL = re.compile(r"\s*[-|]?\s*\b(official|oficial)\s*(music|lyric|hd|4k)?\s*(video|audio|clip|visuali[sz]er)?.*$|"
                   r"\s+\b(video ?clip|lyrics?|letra|con letra|audio|hd|hq|4k|remastered)\b.*$", re.I)


def norm(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c))     # deja otros alfabetos
    s = s.lower().replace("&", " and ")
    return re.sub(r"[^\w]+", " ", s).strip()


def clean_title(t):
    t = _JUNK.sub("", t or "")
    t = re.sub(r"[\(\[]\s*(feat|ft|featuring|con)\b[^\)\]]*[\)\]]", "", t, flags=re.I)
    t = re.sub(r"[\"“”]", "", t)
    t2 = _TAIL.sub("", t)
    t = t2 if len(t2.strip()) > 1 else t
    return re.sub(r"\s+", " ", t).strip(" -|·")


def split_artist(title, channel=""):
    """«Soda Stereo - De Música Ligera (Official Video)» -> (artista, tema)"""
    ch = re.sub(r"\s*(- Topic|VEVO|Official|Oficial|Channel|TV)\s*$", "", channel or "", flags=re.I).strip()
    t = clean_title(title)
    for sep in (" - ", " – ", " — ", " | ", ": "):
        if sep in t:
            a, b = [x.strip() for x in t.split(sep, 1)]
            if ch and similar(b, ch) > .85 and similar(a, ch) < .6:
                a, b = b, a
            return a, re.split(r"\s[|–—]\s", b)[0].strip()
    return ch, t


def _latino(s):
    """Si está escrito con nuestro alfabeto (con o sin acentos)."""
    return all(ord(c) < 0x250 or not c.isalpha() for c in s)


def otros_nombres(video, canal, artista, tema):
    """Otras maneras de leer el título de un video, para cuando con la primera no aparece nada: «Tema - Artista» al revés,
    「tema」 a la japonesa, y nombres escritos en dos alfabetos. [(artista, tema)] sin repetir la que ya se probó."""
    r = []
    v = video or ""
    m = re.search(r"[「『《](.+?)[」』》]", v)
    if m:
        a = re.sub(r"[/／|].*$", "", v[:m.start()]).strip(" -–—・:【】") or artista
        t = m.group(1).strip()
        p = re.search(r"[\(（]([^)）]+)[)）]", t)
        solo = re.sub(r"[\(（][^)）]*[)）]", "", t).strip()
        r += [(a, solo or t)] + ([(a, p.group(1).strip())] if p else [])
    m = re.search(r"[\"“](.{3,}?)[\"”]", v)
    if m:                                            # «Fulana "Tema" en vivo»
        r.append((re.sub(r"[\(（][^)）]*[)）]|\blive\b|;", "", v[:m.start()], flags=re.I).strip(" -–—:") or artista, m.group(1).strip()))
    t = re.sub(r"\s*\bwith\b\s*(?=$|[▶►★•])", " ", clean_title(re.sub(r"\b(with )?(lyrics?|letra)\b", "", v, flags=re.I)), flags=re.I)
    for sep in (" - ", " – ", " — ", " | ", " / ", "／", "▶", "►", "★", " • "):
        if sep in t:
            p = [x.strip() for x in t.split(sep) if x.strip()]
            if len(p) > 1:
                r += [(p[1], p[0]), (p[0], p[1])]
            break
    for a, t in list(r) + [(artista, tema)]:         # «山下達郎 Tatsuro Yamashita»: cada alfabeto por separado
        w = (a or "").split()
        x, y = " ".join(k for k in w if _latino(k)), " ".join(k for k in w if not _latino(k))
        if x and y:
            r += [(y, t), (x, t)]
    for a, t in list(r):                             # «Tema con media letra en el título»: alcanza con el comienzo
        if len(t.split()) > 5:
            r.append((a, " ".join(t.split()[:3])))
    vistos, o = {(norm(artista), norm(tema))}, []
    for a, t in r:
        k = norm(a), norm(t)
        if a and t and k[1] and k not in vistos:
            vistos.add(k)
            o.append((a, t))
    return o[:6]


def main_artist(a):
    return re.split(r"\s*(?:,|&|;|\bfeat\.?|\bft\.?|\bcon\b|\bx\b|\band\b|\by\b)\s*", a or "", flags=re.I)[0].strip() or a


def similar(a, b):
    """Parecido 0..1 por palabras y por bigramas."""
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    A, Bb = set(a.split()), set(b.split())
    w = 2 * len(A & Bb) / (len(A) + len(Bb))
    x, y = a.replace(" ", ""), b.replace(" ", "")
    g = lambda s: [s[i:i + 2] for i in range(len(s) - 1)]
    p, q = g(x), g(y)
    if not p or not q:
        return w
    left = list(q)
    k = 0
    for i in p:
        if i in left:
            left.remove(i)
            k += 1
    return max(w, 2 * k / (len(p) + len(q)))


_VACIAS = set("el la los las lo un una de del y a the an and of en in".split())


def cubre(a, b):
    """Qué parte de las palabras de «a» aparece en «b» (0..1)."""
    b = norm(b)
    ws = [w for w in norm(a).split() if w not in _VACIAS] or norm(a).split()
    B = set(b.split())
    junto = b.replace(" ", "")                      # japonés, chino…: no separan con espacios
    return sum(w in B or not w.isascii() and w in junto for w in ws) / len(ws) if ws else 0.0


def strip_feat(t):
    return re.sub(r"\s*[\(\[]?\s*\b(feat|ft|con)\b\.?.*$", "", t or "", flags=re.I).strip() or t
