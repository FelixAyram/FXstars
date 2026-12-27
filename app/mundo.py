"""Ranking mundial sin servidor propio: la tabla es un archivo público del repositorio y cada persona sube su puntaje
desde su navegador, con su cuenta de GitHub. La app nunca manda nada sola."""
import json
import time
import urllib.parse

import aiohttp

REPO = "FelixAyram/Karaoke-Fstars"
TABLA = f"https://raw.githubusercontent.com/{REPO}/ranking/mundial.json"
_cache = [0, None]


async def tabla(http):
    """{ok, filas}: ok=False si no hay conexión; sin tabla todavía devuelve vacía."""
    if _cache[1] is not None and time.time() - _cache[0] < 300:
        return _cache[1]
    try:
        async with http.get(TABLA, timeout=aiohttp.ClientTimeout(total=8)) as r:
            if r.status == 404:
                d = dict(ok=True, filas=[])
            else:
                r.raise_for_status()
                f = json.loads((await r.read())[:3_000_000])
                d = dict(ok=True, filas=[limpia(x) for x in f if isinstance(x, dict)][:3000])
    except Exception:
        return dict(ok=False, filas=[])
    _cache[:] = time.time(), d
    return d


def limpia(x):
    e = lambda k, a, b: int(max(a, min(b, x.get(k) if isinstance(x.get(k), (int, float)) else a)))
    s = lambda k, n: " ".join(str(x.get(k) or "").split())[:n]
    return dict(apodo=s("apodo", 24), tema=s("tema", 90), artista=s("artista", 60), id=s("id", 16), puntos=e("puntos", 0, 10000), acc=e("acc", 0, 100),
                nivel=s("nivel", 12), liga=e("liga", 0, 9999), t=e("t", 0, 4_000_000_000), quien=s("quien", 40))


def enlace(play, apodo, liga):
    """Página de GitHub con el puntaje ya escrito: la persona lo revisa y decide si lo publica."""
    d = dict(apodo=apodo[:24], tema=play["title"][:90], artista=play["artist"][:60], id=play["song"], puntos=play["score"], acc=play["acc"], nivel=play["level"], liga=liga, t=int(play["t"]))
    cuerpo = "Mi puntaje de FXstars para el ranking mundial. Al enviarlo, este texto y mi usuario de GitHub quedan públicos.\n\n```json\n" + json.dumps(d, ensure_ascii=False, indent=1) + "\n```\n"
    return f"https://github.com/{REPO}/issues/new?" + urllib.parse.urlencode(dict(title=f"Puntaje: {play['title'][:60]}", body=cuerpo))
