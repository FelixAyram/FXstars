"""Letras sincronizadas de muchas fuentes a la vez.

Formato común: {source, sync: word|line, lines: [{s, e, who, words: [[ini, fin, texto]]}], score}
who: 0 los dos, 1 jugador 1, 2 jugador 2."""
import asyncio
import base64
import difflib
import hashlib
import html
import json
import re
import xml.etree.ElementTree as ET
import zlib

import numpy as np

from .partes import _pal, _texto
from .textos import _latino, clean_title, cubre, main_artist, norm, otros_nombres, similar, strip_feat

UA = {"User-Agent": "Mozilla/5.0 karaoke-app/1.0"}
CREDIT = re.compile(r"^\s*(作词|作曲|编曲|制作人|词|曲|lyrics by|composed by|written by|produced by|作詞|编|混音|母带|录音|监制|"
                    r"发行|出品|publisher|producer|arranged by)\s*[:：]?|[\u4e00-\u9fff ]{2,8}\s*[:：]", re.I)
NAMES = {"boidu": "Better Lyrics (Apple TTML)", "lrclib": "LRCLIB", "netease": "NetEase", "kugou": "KuGou",
         "unison": "Unison (Better Lyrics)", "yt": "Subtítulos de YouTube", "lyricsplus": "YouLy+ (Apple)",
         "qq": "QQ Music", "lrcred": "LRC.RED (Apple)", "ytm": "YouTube Music (Musixmatch)", "propia": "Marcada por vos"}


async def _get(s, url, js=True, **kw):
    async with s.get(url, headers=UA, **kw) as r:
        if r.status != 200:
            return None
        return json.loads(await r.text()) if js else await r.text()


TITULO = re.compile(r"^[^-–]{2,60}\s[-–]\s[^-–]{2,60}$")


def _finish(lines):
    out = []
    for ln in lines:
        ws = [w for w in ln["words"] if w[2].strip() or w[2]]
        if not "".join(w[2] for w in ws).strip():
            continue
        for i, w in enumerate(ws):
            nx = ws[i + 1][0] if i + 1 < len(ws) else ln.get("e") or w[0] + 1.2
            if not w[1] or w[1] <= w[0]:
                w[1] = max(w[0] + 0.08, nx)
            if i + 1 < len(ws):
                w[1] = min(w[1], max(w[0] + 0.05, nx))
        out.append(dict(s=ws[0][0], e=max(ws[-1][1], ws[0][0] + .2), who=ln.get("who", 0), words=ws, **({"sec": ln["sec"]} if ln.get("sec") else {})))
    out.sort(key=lambda l: l["s"])
    # primer renglón «tema - artista» que agregan NetEase y KuGou: no se canta
    if len(out) > 3 and out[0]["s"] < 3 and TITULO.match("".join(w[2] for w in out[0]["words"]).strip()):
        out = out[1:]
    return out


def syllables(w):
    n = len(re.findall(r"[aeiouyáéíóúüàèìòùâêîôûäëïöãõæœаеёиоуыэюя]+", w.lower()))
    return max(1, n) + (len(re.findall(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]", w)))


def spread(text, s, e):
    """Reparte un verso sin tiempos por palabra según sus sílabas."""
    ws = re.findall(r"\S+\s*", text)
    if not ws:
        return []
    wt = [syllables(w) + .35 for w in ws]
    dur = min(e - s, sum(wt) * 0.42)
    t, tot, out = s, sum(wt), []
    for w, k in zip(ws, wt):
        d = dur * k / tot
        out.append([t, t + d, w])
        t += d
    return out


def parse_lrc(txt):
    rows, word = [], False
    for ln in txt.splitlines():
        st = re.findall(r"\[(\d+):(\d+(?:[.:]\d+)?)\]", ln)
        if not st:
            continue
        body = re.sub(r"\[[^\]]*\]", "", ln)
        for m, s in st:
            rows.append((int(m) * 60 + float(s.replace(":", ".")), body.strip()))
    rows.sort(key=lambda r: r[0])
    lines = []
    for i, (t, b) in enumerate(rows):
        nx = rows[i + 1][0] if i + 1 < len(rows) else t + 5
        en = re.findall(r"<(\d+):(\d+(?:\.\d+)?)>([^<]*)", b)
        if en:
            word = True
            ws = [[int(m) * 60 + float(s), 0, x] for m, s, x in en]
            if not ws[-1][2].strip():
                end = ws[-1][0]
                ws = ws[:-1]
            else:
                end = nx
            lines.append(dict(words=ws, e=min(end, nx)))
        elif b:
            lines.append(dict(words=spread(b, t, nx), e=nx))
    return _finish(lines), "word" if word else "line"


def parse_ttml(x):
    def tm(v):
        if not v:
            return 0.0
        v = v.rstrip("s")
        t = 0.0
        for p in v.split(":"):
            t = t * 60 + float(p)
        return t
    root = ET.fromstring(x)
    tag = lambda e: e.tag.rsplit("}", 1)[-1]
    att = lambda e, n: next((v for k, v in e.attrib.items() if k.rsplit("}", 1)[-1] == n), None)
    timing = att(root, "timing") or ""
    agents, lines, word = [], [], False
    parte, nd = None, 0                                    # Apple separa la letra en partes: Verse, Chorus, Bridge…
    for p in root.iter():
        if tag(p) == "div":
            parte, nd = att(p, "songPart") or att(p, "song-part"), nd + 1
        if tag(p) != "p":
            continue
        ag = att(p, "agent") or "v1"
        if ag not in agents:
            agents.append(ag)
        s, e = tm(att(p, "begin")), tm(att(p, "end"))
        ws = []

        def walk(n):
            nonlocal word
            for c in n:
                if tag(c) == "span":
                    if att(c, "role") in ("x-bg", "x-translation", "x-roman"):
                        pass
                    elif att(c, "begin") and not any(tag(g) == "span" for g in c):
                        word = True
                        ws.append([tm(att(c, "begin")), tm(att(c, "end")), "".join(c.itertext())])
                    else:
                        walk(c)
                elif tag(c) == "br" and ws:
                    ws[-1][2] += " "
                if c.tail and ws and not c.tail.strip():
                    if not ws[-1][2].endswith(" "):
                        ws[-1][2] += " "
                elif c.tail and ws:
                    ws[-1][2] += c.tail
        walk(p)
        if not ws:
            ws = spread(re.sub(r"\s+", " ", "".join(p.itertext())).strip(), s, e)
        lines.append(dict(words=ws, e=e, ag=ag, sec=(nd, parte)))
    main = [a for a in agents if a != "v1000"]
    for l in lines:
        i = main.index(l["ag"]) if l["ag"] in main else -1
        l["who"] = (i % 2) + 1 if len(main) > 1 and i >= 0 else 0
    return _finish(lines), "word" if word and timing.lower() != "line" else "line"


def parse_yrc(t):
    lines = []
    for ln in t.splitlines():
        m = re.match(r"\[(\d+),(\d+)\](.*)", ln)
        if not m:
            continue
        ws = [[int(a) / 1000, (int(a) + int(d)) / 1000, x] for a, d, x in re.findall(r"\((\d+),(\d+),\d+\)([^(\n]*(?:\((?!\d+,\d+)[^(\n]*)*)", m[3])]
        if ws and not CREDIT.match("".join(w[2] for w in ws)):
            lines.append(dict(words=ws, e=(int(m[1]) + int(m[2])) / 1000))
    return _finish(lines)


def parse_krc(b64):
    key = bytes([64, 71, 97, 119, 94, 50, 116, 71, 81, 54, 49, 45, 206, 210, 110, 105])
    raw = base64.b64decode(b64)[4:]
    t = zlib.decompress(bytes(c ^ key[i % 16] for i, c in enumerate(raw))).decode("utf8", "replace")
    lines = []
    for ln in t.splitlines():
        m = re.match(r"\[(\d+),(\d+)\](.*)", ln)
        if not m:
            continue
        b = int(m[1])
        ws = [[(b + int(a)) / 1000, (b + int(a) + int(d)) / 1000, x] for a, d, x in re.findall(r"<(\d+),(\d+),\d+>([^<]*)", m[3])]
        if ws and not CREDIT.match("".join(w[2] for w in ws)):
            lines.append(dict(words=ws, e=(b + int(m[2])) / 1000))
    if lines and " - " in "".join(w[2] for w in lines[0]["words"]) and lines[0]["words"][0][0] < 1.5:
        lines = lines[1:]
    return _finish(lines)


def parse_lyricsfile(y):
    """El YAML por palabra de LRCLIB (subconjunto fijo, se lee sin librerías)."""
    def val(v):
        v = v.strip()
        if v[:1] == "'":
            return v[1:-1].replace("''", "'")
        if v[:1] == '"':
            try:
                return json.loads(v)
            except ValueError:
                return v[1:-1]
        return v
    lines, cur, w = [], None, None
    for ln in y.splitlines():
        if ln.startswith("- text:"):
            cur = dict(words=[], e=0, text=val(ln[7:]))
            lines.append(cur)
            w = None
        elif cur is None:
            continue
        elif re.match(r"\s+- text:", ln):
            w = [0, 0, val(ln.split("text:", 1)[1])]
            cur["words"].append(w)
        elif m := re.match(r"\s+(start_ms|end_ms):\s*(\d+)", ln):
            t = int(m[2]) / 1000
            if w is not None:
                w[0 if m[1] == "start_ms" else 1] = t
            else:
                cur["s" if m[1] == "start_ms" else "e"] = t
    if not any(l["words"] for l in lines):
        return None
    for l in lines:
        if not l["words"]:
            l["words"] = spread(l["text"], l.get("s", 0), l["e"] or l.get("s", 0) + 3)
    return _finish(lines)


# ---- fuentes --------------------------------------------------------------

def _durok(a, d, tol=12):
    return not a or not d or abs(a - d) <= tol


def parrafos(txt):
    """Cómo separó la letra la persona que la cargó: [(nombre o None, texto)]."""
    r = []
    for p in re.split(r"\n\s*\n", (txt or "").replace("\r", "")):
        nom, ls = None, []
        for x in p.split("\n"):
            m = re.fullmatch(r"\s*[\[(]?\s*(verse|chorus|hook|refrain|pre-?chorus|post-?chorus|bridge|intro|outro|estribillo|coro|estrofa|verso|puente)\b[^\])]{0,12}[\])]?:?\s*", x, re.I)
            if m:
                if ls:
                    r.append((nom, "\n".join(ls)))
                    ls = []
                nom = {"estribillo": "chorus", "coro": "chorus", "estrofa": "verse", "verso": "verse", "puente": "bridge"}.get(m[1].lower(), m[1])
            elif x.strip():
                ls.append(x)
        if ls:
            r.append((nom, "\n".join(ls)))
    return r


async def lrclib(s, q):
    res = []
    tasks = [_get(s, "https://lrclib.net/api/search", params={"track_name": q["title"], "artist_name": q["artist"]}),
             _get(s, "https://lrclib.net/api/search", params={"q": f"{q['artist']} {q['title']}"})]
    seen = {}
    for r in await asyncio.gather(*tasks, return_exceptions=True):
        for it in r if isinstance(r, list) else []:
            if it.get("syncedLyrics") and it["id"] not in seen:
                m = similar(it["trackName"], q["title"]) * .6 + similar(it["artistName"], q["artist"]) * .4
                if m > .55:
                    seen[it["id"]] = (abs((it.get("duration") or 0) - q["dur"]) + (0 if it.get("hasWordSync") else 2.5) + (1 - m) * 10, it, m)
    best = sorted(seen.values(), key=lambda x: x[0])[:2]
    for _, it, m in best:
        lines, sync = parse_lrc(it["syncedLyrics"])
        if it.get("hasWordSync"):
            try:
                full = await _get(s, f"https://lrclib.net/api/get/{it['id']}")
                w = parse_lyricsfile((full or {}).get("lyricsfile") or "")
                if w:
                    lines, sync = w, "word"
            except Exception:
                pass
        if lines:
            res.append(dict(source="lrclib", sync=sync, lines=lines, dur=it.get("duration"), match=m, partes=parrafos(it.get("plainLyrics"))))
    return res


async def boidu(s, q):
    r = await _get(s, "https://lyrics-api.boidu.dev/getLyrics", params={"s": q["title"], "a": q["artist"], "d": str(int(q["dur"]))})
    if not r or not r.get("ttml"):
        return []
    lines, sync = parse_ttml(r["ttml"])
    m = re.search(r'body[^>]*dur="([\d:.]+)"', r["ttml"])
    d = 0.0
    for p in (m[1].split(":") if m else []):
        d = d * 60 + float(p)
    return [dict(source="boidu", sync=sync, lines=lines, dur=d or None, match=.95)]


async def unison(s, q):
    r = await _get(s, "https://unison.betterlyrics.org/lyrics",
                   params={"v": q["id"], "song": q["title"], "artist": q["artist"], "duration": str(int(q["dur"]))})
    d = (r or {}).get("data")
    if not d or d.get("format") not in ("ttml", "lrc"):
        return []
    lines, sync = parse_ttml(d["lyrics"]) if d["format"] == "ttml" else parse_lrc(d["lyrics"])
    return [dict(source="unison", sync=sync, lines=lines, dur=None, match=.97)]


async def netease(s, q):
    r = await _get(s, "https://music.163.com/api/search/get", params={"s": f"{q['title']} {q['artist']}", "type": "1", "limit": "8"})
    best = None
    for it in ((r or {}).get("result") or {}).get("songs") or []:
        m = similar(strip_feat(it["name"]), q["title"]) * .6 + max([similar(a["name"], q["artist"]) for a in it["artists"]] or [0]) * .4
        d = it["duration"] / 1000
        if m > .7 and _durok(d, q["dur"]):
            k = abs(d - q["dur"]) + (1 - m) * 15
            if best is None or k < best[0]:
                best = (k, it["id"], d, m)
    if not best:
        return []
    r = await _get(s, "https://music.163.com/api/song/lyric/v1",
                   params=dict(id=str(best[1]), cp="false", lv="0", kv="0", tv="0", rv="0", yv="0", ytv="0", yrv="0"))
    y = ((r or {}).get("yrc") or {}).get("lyric")
    if y:
        l = parse_yrc(y)
        if l:
            return [dict(source="netease", sync="word", lines=l, dur=best[2], match=best[3])]
    l, sy = parse_lrc("\n".join(x for x in (((r or {}).get("lrc") or {}).get("lyric") or "").splitlines()
                                if not x.startswith("{") and not CREDIT.match(re.sub(r"\[.*?\]", "", x))))
    return [dict(source="netease", sync=sy, lines=l, dur=best[2], match=best[3])] if l else []


async def kugou(s, q):
    r = await _get(s, "https://krcs.kugou.com/search", params=dict(ver="1", man="yes", client="mobi", hash="",
                   keyword=f"{q['artist']} - {q['title']}", duration=str(int(q["dur"] * 1000))))
    best = None
    for it in (r or {}).get("candidates") or []:
        m = similar(strip_feat(it["song"]), q["title"]) * .6 + similar(it["singer"], q["artist"]) * .4
        d = it["duration"] / 1000
        if m > .7 and _durok(d, q["dur"]):
            k = abs(d - q["dur"]) + (1 - m) * 15
            if best is None or k < best[0]:
                best = (k, it, d, m)
    if not best:
        return []
    r = await _get(s, "https://lyrics.kugou.com/download", params=dict(ver="1", client="pc", id=best[1]["id"],
                   accesskey=best[1]["accesskey"], fmt="krc", charset="utf8"))
    l = parse_krc(r["content"]) if r and r.get("content") else []
    return [dict(source="kugou", sync="word", lines=l, dur=best[2], match=best[3])] if l else []


async def yt_subs(s, q):
    """Subtítulos subidos por humanos (nunca los automáticos: transcriben mal lo cantado)."""
    subs = q.get("subs") or {}
    lang = next((l for l in ([q.get("lang")] if q.get("lang") else []) + list(subs) if l in subs and l != "live_chat"), None)
    if not lang:
        return []
    u = next((f["url"] for f in subs[lang] if f.get("ext") == "json3"), None)
    r = await _get(s, u) if u else None
    lines = []
    for ev in (r or {}).get("events") or []:
        t = html.unescape("".join(x.get("utf8", "") for x in ev.get("segs") or [])).replace("\n", " ")
        t = re.sub(r"[♪♫#]|\[[^\]]*\]|\([^)]*(music|música)[^)]*\)", "", t).strip()
        if t:
            a = ev["tStartMs"] / 1000
            b = a + ev.get("dDurationMs", 3000) / 1000
            lines.append(dict(words=spread(t, a, b), e=b))
    return [dict(source="yt", sync="line", lines=_finish(lines), dur=q["dur"], match=.9)] if len(lines) > 5 else []


LP = ["https://lyricsplus.binimum.org", "https://lyricsplus.prjktla.my.id"]


async def _lyricsplus(s, q, src):
    """Servidor abierto de la extensión YouLy+: junta Apple Music, QQ Music y otras, casi todo por palabra."""
    p = {"title": q["title"], "artist": q["artist"], "duration": str(int(q["dur"]))}
    if src == "qq":
        p["source"] = "qq"
    for base in LP:
        try:
            d = await _get(s, base + "/v2/lyrics/get", params=p)
        except Exception:
            continue
        if d and d.get("lyrics"):
            break
    else:
        return []
    md = d.get("metadata") or {}
    m = similar(md.get("title") or q["title"], q["title"]) * .6 + similar(md.get("artist") or q["artist"], q["artist"]) * .4
    if m < .6 or src == "qq" and "qq" not in str(md.get("source")).lower():
        return []
    if len({l.get("time") for l in d["lyrics"]}) < len(d["lyrics"]) * .6:      # texto sin tiempos
        return []
    lines, who, pts = [], [], md.get("songParts") or []
    autores = set(norm(" ".join(md.get("songWriters") or [])).split()) | set(norm(q["artist"]).split())
    for l in d["lyrics"]:
        if l["time"] < 8000 and set(norm(l["text"]).split()) <= autores:           # renglón de créditos
            continue
        a, b = l["time"] / 1000, (l["time"] + l.get("duration", 0)) / 1000
        sy = [x for x in l.get("syllabus") or [] if not x.get("isBackground")]
        ws = [[x["time"] / 1000, (x["time"] + x["duration"]) / 1000, x["text"]] for x in sy] or spread(l["text"], a, b)
        el = l.get("element") or {}
        v = el.get("singer") or "v1"
        if v not in who and v != "v1000":
            who.append(v)
        if ws and not CREDIT.match(l["text"]) and not (a < 8 and "/" in l["text"]):
            lines.append(dict(words=ws, e=b, v=v, **({"sec": (el["songPartIndex"], (pts[el["songPartIndex"]].get("name") if el["songPartIndex"] < len(pts) else None))} if isinstance(el.get("songPartIndex"), int) and el["songPartIndex"] >= 0 else {})))
    for l in lines:
        l["who"] = who.index(l["v"]) % 2 + 1 if len(who) > 1 and l["v"] in who else 0
    t = 0.0
    for x in str(md.get("totalDuration") or 0).split(":"):
        t = t * 60 + float(x)
    word = str(d.get("type")).lower() in ("word", "syllable")
    return [dict(source=src, sync="word" if word else "line", lines=_finish(lines), dur=t or None, match=m)]


async def lyricsplus(s, q):
    return await _lyricsplus(s, q, "lyricsplus")


async def qq(s, q):
    return await _lyricsplus(s, q, "qq")


async def lrcred(s, q):
    d = await _get(s, "https://lrc.red/api/v1", params={"q": f"{q['title']} {q['artist']}"})
    best = []
    for it in (d or {}).get("results") or []:
        m = similar(strip_feat(it.get("track_name") or ""), q["title"]) * .6 + similar(it.get("artist_name") or "", q["artist"]) * .4
        if m > .7 and _durok(it.get("duration"), q["dur"]) and str(it.get("lyricsUrl")).startswith("https://lrc.red/"):
            best.append((abs((it.get("duration") or 0) - q["dur"]) + (0 if it.get("timing_type") == "word" else 3), it, m))
    if not best:
        return []
    _, it, m = min(best, key=lambda x: x[0])
    lines, sync = parse_ttml(await _get(s, it["lyricsUrl"], False))
    return [dict(source="lrcred", sync=sync, lines=lines, dur=it.get("duration"), match=m)]


def _find(o, k):
    if isinstance(o, dict):
        for a, b in o.items():
            if a == k:
                yield b
            yield from _find(b, k)
    elif isinstance(o, list):
        for b in o:
            yield from _find(b, k)


async def ytm(s, q):
    """La letra que muestra YouTube Music para ESTE video, con sus tiempos (sin cuenta)."""
    async def post(path, client, ver, body):
        b = {"context": {"client": {"clientName": client, "clientVersion": ver, "hl": "es"}}, **body}
        async with s.post("https://music.youtube.com/youtubei/v1/" + path, json=b, headers={**UA, "Origin": "https://music.youtube.com"}) as r:
            return json.loads(await r.text()) if r.status == 200 else {}
    if not re.fullmatch(r"[\w-]{11}", q["id"]):
        return []
    d = await post("next", "WEB_REMIX", "1.20251201.01.00", {"videoId": q["id"], "isAudioOnly": True})
    b = next((x for x in _find(d, "browseId") if str(x).startswith("MPLYt")), None)
    if not b:
        return []
    d = await post("browse", "ANDROID_MUSIC", "7.21.50", {"browseId": b})
    lines = []
    for x in next(_find(d, "timedLyricsData"), None) or []:
        t = re.sub(r"[♪♫]", "", x.get("lyricLine") or "").strip()
        c = x.get("cueRange") or {}
        if "startTimeMilliseconds" not in c or "endTimeMilliseconds" not in c:
            continue
        a, e = int(c["startTimeMilliseconds"]) / 1000, int(c["endTimeMilliseconds"]) / 1000
        if t:
            lines.append(dict(words=spread(t, a, e), e=e))
    return [dict(source="ytm", sync="line", lines=_finish(lines), dur=q["dur"], match=.97)] if len(lines) > 3 else []


async def sponsorblock(s, vid):
    """Partes del video que no son música, avisos, etc. (base comunitaria de SponsorBlock).
    Se manda solo el comienzo de un hash, no el video."""
    h = hashlib.sha256(vid.encode()).hexdigest()[:4]
    try:
        r = await asyncio.wait_for(_get(s, f"https://sponsor.ajay.app/api/skipSegments/{h}", params={
            "categories": '["music_offtopic","sponsor","selfpromo","interaction"]'}), 3)
    except Exception:
        return []
    seg = sorted([float(x["segment"][0]), float(x["segment"][1]), x["category"]] for v in r or [] if v.get("videoID") == vid
                 for x in v["segments"] if x.get("actionType", "skip") == "skip" and x["segment"][1] - x["segment"][0] > .3 and x.get("votes", 0) >= 0)
    out = []
    for g in seg:                                   # une los que se pisan
        if out and g[0] <= out[-1][1] + .2:
            out[-1][1] = max(out[-1][1], g[1])
        else:
            out.append(g)
    return out


def con_cortes(c, cuts):
    """Letra del disco -> video: inserta las partes sin música donde van."""
    def f(t):
        for a, b, _ in cuts:
            if t + .05 < a:
                break
            t += b - a
        return t
    L = []
    for l in c["lines"]:
        d = f(l["s"]) - l["s"]                      # el verso entero se mueve junto
        L.append(dict(l, s=l["s"] + d, e=l["e"] + d, words=[[w[0] + d, w[1] + d, w[2]] for w in l["words"]]))
    return dict(c, lines=L, dur=(c.get("dur") or 0) + sum(b - a for a, b, _ in cuts), cuts=True)


SOURCES = [boidu, lyricsplus, lrcred, qq, ytm, lrclib, unison, netease, kugou, yt_subs]
NOMBRE = [boidu, lyricsplus, lrcred, qq, lrclib, netease, kugou]      # las que buscan por nombre y no por video


def con_tiempos(L):
    """Algunas fuentes mandan el texto pelado con todos los tiempos en cero."""
    return len({round(l["s"], 1) for l in L}) > .5 * len(L) and L[-1]["s"] - L[0]["s"] > 5


def rank(c, dur):
    s = 100 if c["sync"] == "word" else 55
    s += {"boidu": 14, "unison": 12, "lrclib": 8, "netease": 6, "kugou": 4, "yt": 6, "lyricsplus": 13, "lrcred": 12, "qq": 7, "ytm": 13}[c["source"]]
    if c.get("dur") and dur:
        s -= min(40, abs(c["dur"] - dur) * 3)
    else:
        s -= 5                                      # no dice de qué versión es: a igualdad, gana la que sí
    s += (c["match"] - .9) * 60
    if dur and c["lines"] and c["lines"][-1]["s"] > dur + 2:
        s -= 50
    if len(c["lines"]) < 6:
        s -= 40
    return s


async def catalogo(s, title, channel, dur=0):
    """Artista y tema reales según Deezer, para videos con el título desordenado. None si no hay seguridad."""
    ch = re.sub(r"\s*(- Topic|VEVO)\s*$", "", channel or "", flags=re.I)
    limpio = re.sub(r"[^\w']+", " ", clean_title(title)).strip()
    todo, mejor = f"{title} {ch}", None
    for t in dict.fromkeys((limpio, f"{ch} {limpio}")):
        async with s.get("https://api.deezer.com/search", params=dict(q=t, limit=10), headers=UA) as r:
            d = await r.json(content_type=None)
        for i, it in enumerate(d.get("data") or []):
            a, n = it["artist"]["name"], re.sub(r"\s*[\(\[].*$", "", it["title"]) or it["title"]
            ca, cn = cubre(a, todo), cubre(n, title)
            if ca < .99 or cn < .75:
                continue
            resto = " ".join(w for w in norm(limpio).split() if w not in norm(a).split())
            p = cn + similar(n, resto) - (.3 if dur and abs(it["duration"] - dur) > 40 else 0) - .02 * i
            if not mejor or p > mejor[0]:
                mejor = p, a, n
        if mejor:
            return mejor[1:]


async def plana(s, q):
    """La letra sola, sin tiempos, para marcarla a mano. Devuelve el texto o None."""
    async def una(a, t):
        r = await _get(s, "https://lrclib.net/api/search", params={"q": f"{main_artist(a)} {strip_feat(t)}"})
        return [(similar(i["trackName"], t) * .6 + similar(i["artistName"], a) * .4, i["plainLyrics"]) for i in r or [] if i.get("plainLyrics")]
    ns = [(q["artist"], q["title"])] + otros_nombres(q.get("video"), None, q["artist"], q["title"])[:4]
    r = [x for l in await asyncio.gather(*[una(a, t) for a, t in ns], return_exceptions=True) if isinstance(l, list) for x in l]
    m = max(r, key=lambda x: x[0], default=(0, None))
    return m[1] if m[0] > .7 else None


async def _deezer(s, video, dur):
    """El mismo tema con el nombre con el que figura en el catálogo: el artista está en el título y dura lo mismo."""
    r = []
    async with s.get("https://api.deezer.com/search", params=dict(q=re.sub(r"[^\w']+", " ", clean_title(video)), limit=10), headers=UA) as h:
        d = await h.json(content_type=None)
    for it in d.get("data") or []:
        a, n = it["artist"]["name"], re.sub(r"\s*[\(\[].*$", "", it["title"]) or it["title"]
        if cubre(a, video) > .99 and dur and abs(it["duration"] - dur) < 8 and (a, n) not in r:
            r.append((a, n))
    return r[:2]


async def search_all(s, q, timeout=7.0):
    """Consulta todas las fuentes. Si no hay nada (o solo los subtítulos), prueba con otras maneras de leer el título."""
    R, log = await _search_all(s, q, timeout)
    if any(c["source"] not in ("yt", "ytm") for c in R) or not q.get("video"):
        return R, log
    alt = otros_nombres(q["video"], q.get("canal"), q["artist"], q["title"])
    try:
        alt += [x for x in await asyncio.wait_for(_deezer(s, q["video"], q["dur"]), 2) if x not in alt]
    except Exception as e:
        print("sin catálogo:", repr(e), flush=True)
    if not alt:
        return R, log
    raro = not _latino(q["video"])
    for r in await asyncio.gather(*[_search_all(s, dict(q, artist=a, title=t), 5.0, NOMBRE) for a, t in alt[:6]], return_exceptions=True):
        if isinstance(r, Exception):
            continue
        for c in r[0]:
            if not c.get("dur") or abs(c["dur"] - q["dur"]) > 12 or c["match"] < (.7 if abs(c["dur"] - q["dur"]) < 6 else .8):
                continue                            # con otro nombre hay que estar más seguro de que es el mismo tema
            if raro and all(_latino(w[2]) for l in c["lines"] for w in l["words"]):
                continue                            # título en otro alfabeto y letra toda en inglés: es otra versión
            if not any(x["source"] == c["source"] and x["lines"][0] == c["lines"][0] for x in R):
                R.append(c)
                log[c["source"]] = f"1 · {c['sync']} (con otro nombre)"
    R.sort(key=lambda c: -c["score"])
    return R, log


def _parte(l, cortes):
    """Un renglón partido antes de cada palabra indicada."""
    w, r = l["words"], []
    for a, b in zip([0] + cortes, cortes + [len(w)]):
        r.append(dict(l, s=w[a][0], e=max(w[b - 1][1], w[a][0] + .2) if b < len(w) else l["e"], words=w[a:b]))
    return r


def renglones(out):
    """Algunas fuentes juntan media estrofa en un solo renglón, que no entra en la pantalla. Se corta donde cortan las demás
    y, si ninguna ayuda, en la pausa o la coma más cercana al medio."""
    largo = lambda c: float(np.median([len(l["words"]) for l in c["lines"]]))
    for c in out:
        guia = min((o for o in out if o is not c and len(o["lines"]) >= 1.6 * len(c["lines"]) and 3 <= largo(o)), key=lambda o: abs(len(o["lines"]) - np.median([len(x["lines"]) for x in out])), default=None)
        if guia and largo(c) > 7:
            A, B = [x for l in c["lines"] for w in l["words"] for x in _pal(w[2])], [(x, k) for k, l in enumerate(guia["lines"]) for x in _texto(l)]
            w = [-1] * len(A)
            for m in difflib.SequenceMatcher(None, A, [x for x, _ in B], False).get_matching_blocks():      # tramos seguidos: las palabras repetidas no confunden
                w[m.a:m.a + m.size] = range(m.b, m.b + m.size)
            if w and np.mean([x >= 0 for x in w]) > .7:
                N, i = [], 0
                for l in c["lines"]:
                    cor, ant, desde, ult, ub = [], None, 0, 0, None
                    for k, x in enumerate(l["words"]):
                        n = len(_pal(x[2]))
                        q = next((v for v in w[i:i + n] if v >= 0), None)
                        i += n
                        if q is None:
                            continue
                        cand = [j for j in range(ult + 1, k) if re.search(r"\s$", l["words"][j - 1][2])] + [k]
                        b, q = q, B[q][1]
                        ini, fin = b == 0 or B[b - 1][1] != q, ub is not None and (ub + 1 >= len(B) or B[ub + 1][1] != B[ub][1])
                        # palabras escritas distinto que en la guía: van con el verso al que le falta una; si no se sabe, donde no hay pausa
                        ult, ub, k = k, b, cand[0] if fin and not ini else cand[-1] if ini and not fin else max(cand, key=lambda j: l["words"][j][0] - l["words"][j - 1][0]) if k else 0
                        if ant is not None and q > ant and k - desde >= 2 and len(l["words"]) - k >= 2 and re.search(r"\s$", l["words"][k - 1][2]):
                            cor.append(k)
                            desde = k
                        ant = q if ant is None else max(q, ant)
                    N += _parte(l, cor)
                c["lines"] = N
        N, cola = [], list(c["lines"])
        while cola:
            l = cola.pop(0)
            ws, tot = l["words"], sum(len(w[2]) for w in l["words"])
            if tot <= 62 or len(ws) < 6:
                N.append(l)
                continue
            ac, mejor = 0, None
            for k in range(1, len(ws)):
                ac += len(ws[k - 1][2])
                if k < 2 or len(ws) - k < 2 or not re.search(r"\s$", ws[k - 1][2]):
                    continue
                v = 2.5 * abs(ac / tot - .5) - min(1, max(0, ws[k][0] - ws[k - 1][1])) - (.5 if re.search(r"[,.;:!?)]\s*$", ws[k - 1][2]) else 0) - (.3 if ws[k][2][:1].isupper() else 0)
                if mejor is None or v < mejor[0]:
                    mejor = v, k
            if not mejor:
                N.append(l)
                continue
            cola[:0] = _parte(l, [mejor[1]])
        c["lines"] = N
    return out


async def _search_all(s, q, timeout=7.0, cuales=None):
    """Consulta todas las fuentes en paralelo. q: id, title, artist, dur, subs, lang"""
    q = dict(q, title=strip_feat(q["title"]), artist=main_artist(q["artist"]))
    cuts = q.get("cuts") or []
    real = q["dur"]
    musica = max(30.0, real - sum(b - a for a, b, _ in cuts))      # lo que dura el tema sin los agregados del video
    qa = dict(q, dur=musica)
    ts = {asyncio.create_task(f(s, q if f in (ytm, yt_subs) else qa)): f.__name__ for f in cuales or SOURCES}
    done, pend = await asyncio.wait(ts, timeout=timeout)
    for p in pend:
        p.cancel()
    out, log = [], {}
    for t, n in ts.items():
        k = "yt" if n == "yt_subs" else n
        if t in pend:
            log[k] = "sin respuesta"
        elif t.exception():
            log[k] = f"error: {type(t.exception()).__name__}"
        else:
            r = [c for c in t.result() if c["lines"] and con_tiempos(c["lines"])]
            log[k] = f"{len(r)} · {r[0]['sync']}" if r else "nada"
            out += r
    # primer renglón que ninguna otra fuente tiene, cuando el segundo sí coincide: es un crédito
    tx = lambda l: norm("".join(w[2] for w in l["words"]))
    ini = [[tx(l) for l in c["lines"][:4]] for c in out]
    for c, t in zip(out, ini):
        ot = [set(o) for x, o in zip(out, ini) if x is not c]
        n0, n1 = sum(t[0] in o for o in ot) if t else 0, sum(t[1] in o for o in ot) if len(t) > 1 else 0
        if len(t) == 4 and len(t[0].split()) <= 5 and n1 > 2 * n0:
            c["lines"] = c["lines"][1:]
    if real - musica > .8:                          # dura como el tema solo -> va corrida por los cortes
        out = [con_cortes(c, cuts) if c["source"] not in ("ytm", "yt") and c.get("dur") and abs(c["dur"] - musica) + .3 < abs(c["dur"] - real)
               and abs(c["dur"] - musica) < 4 else c for c in out]
    try:
        renglones(out)
    except Exception as e:                               # con los renglones largos también se puede cantar
        print("renglones:", repr(e), flush=True)
    for c in out:
        c["score"] = round(rank(c, q["dur"]), 1)
        c["name"] = NAMES[c["source"]]
    out.sort(key=lambda c: -c["score"])
    return out, log
