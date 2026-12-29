"""Servidor local (solo 127.0.0.1): une la interfaz, YouTube, las letras y el motor de audio."""
import asyncio
import glob
import hashlib
import json
import multiprocessing as mp
import os
import re
import secrets
import shutil
import threading
import tempfile
import time
import traceback
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import aiohttp
import numpy as np
from aiohttp import WSMsgType, web

from . import actualizar, analysis as an
from . import acordes, rivales, ayuda, mundo, calibrar, cancion, catalogo, cuenta, ejercicios, engine, letras, partes, pista, sincro, textos, ultrastar, voz
from . import youtube as yt
from . import EMPAQUETADO, HERE, MOVIL, VERSION, movil
from .datos import COLORS, NIVELES, PUNTAJE, Store, celular, seal, suaviza, unseal
from .huella import Huella, Modelo, silabas_disco
from .juego import Game, dificultad

DATA = os.path.join(HERE, "datos")
CACHE = os.path.join(DATA, "cache")
OTRA_VERSION = re.compile(r"\b(live|en vivo|ao vivo|ac[uú]stic\w*|acoustic|unplugged|cover|remix|karaoke|instrumental|take \d+|demo|piano|slowed|sped up|nightcore|balada|bossa|versi[oó]n (?:lenta|cumbia|rock))\b", re.I)      # la eligieron a propósito
MALOS = re.compile(r"karaoke|instrumental|\bcover|\breact|reacci[oó]n|reaccion|\b8d\b|slowed|sped up|nightcore|tutorial|challenge|\breto\b|parod|animati[co]|\bbut\b.*\bonly\b|world record|mal animado|an[aá]lisis|explained|1 hour|1 hora|\bloop\b", re.I)


def otro_idioma(lines, lyr):
    """La misma melodía con otra letra (versión en otro idioma): sus palabras casi no están en las letras encontradas."""
    pal = lambda t: set(re.findall(r"[a-z]{3,}", textos.norm(t)))
    a = pal(" ".join("".join(n["x"] for n in l["notes"]).replace("~", "") for l in lines))
    b = set().union(*(pal(" ".join(w[2] for l in c["lines"] for w in l["words"])) for c in lyr)) if lyr else set()
    return len(a) > 25 and len(b) > 25 and len(a & b) < .3 * len(a)


def orden(i, v, q):
    """Puesto en la búsqueda: baja lo que no es la canción (reacciones, retos, parodias) y lo que apenas se parece a lo pedido."""
    n = i + (0 if not MALOS.search(v["title"]) or MALOS.search(q) else 12)
    return n + (30 if textos.cubre(q, f"{v['title']} {v.get('artist') or ''} {v['channel']}") < .6 else 0)
REC = os.path.join(HERE, "grabaciones")
SPEAKER = dict(aec=1, monitor=0, antifb=1)
HEAD = dict(aec=1, aec_supp=.35)   # también en auriculares: suelen filtrar música al micrófono


class App:
    def __init__(self):
        os.makedirs(CACHE, exist_ok=True)
        os.makedirs(os.path.join(DATA, "ultrastar"), exist_ok=True)
        os.makedirs(REC, exist_ok=True)
        self.st = Store(DATA)
        self.ix = ultrastar.Index(DATA, lambda: self.st.s)
        self.token = secrets.token_urlsafe(18)
        self.ws = set()
        self.job = None
        self.song = None
        self.game = None
        self.infos = {}
        self.busq = {}                   # búsquedas abiertas, para seguir cargando al bajar
        self.entrar = None               # abre la ventana de Google (la pone karaoke.py)
        self.entrando = False
        cuenta.poner(unseal(self.st.s["yt"]), False)
        cuenta.guardar = self.guardar_cuenta
        self.vistos = {}                 # id -> (artista, tema) de las búsquedas
        self.nueva = None                # versión nueva de la app, si hay: dict(v, url, sha, n)
        self.lista = None                # ya bajada, para instalar
        self.bajando = None
        self.salir = None                # cierra la ventana (la pone karaoke.py)
        self.reabrir = self.fondo = False
        self.pend = {}
        self.pool = ThreadPoolExecutor(6)
        self.devices = None
        self.pos, self.play = 0.0, False
        self.events = {}
        self.separa = asyncio.Lock()                # las partes de una grabación, de a un pedido por vez
        self.recpath = None
        self.port = 0
        self.key = 0
        self.t0 = time.time()

    # ---- motor ----------------------------------------------------------
    def start_engine(self):
        if MOVIL:
            from . import motor_movil
            self.pipe, child = movil.cables()
            threading.Thread(target=motor_movil.main, args=(child,), daemon=True).start()
            threading.Thread(target=self.reader, daemon=True).start()
            return
        ctx = mp.get_context("spawn")
        self.pipe, child = ctx.Pipe()
        self.proc = ctx.Process(target=engine.main, args=(child,), daemon=True)
        self.proc.start()
        child.close()
        threading.Thread(target=self.reader, daemon=True).start()

    def eng(self, c, **k):
        try:
            self.pipe.send(dict(k, c=c))
        except (OSError, ValueError):
            pass

    def reader(self):
        while True:
            try:
                m = self.pipe.recv()
            except (EOFError, OSError):
                self.loop.call_soon_threadsafe(self.cast, dict(ev="toast", bad=True, msg="El motor de audio se cerró. Reiniciá la app."))
                return
            self.loop.call_soon_threadsafe(self.on_engine, m)

    escucho = None

    def aprende_voz(self, fr):
        """La persona habla o canta sola unos segundos: queda guardado cómo suena su voz en su micrófono."""
        e = self.escucho
        piso = min(-60.0, self.voice(e["mic"])["gate_db"])
        for f in fr:
            if f[0] == e["mic"] and len(f) > 6:
                e["piso"] = min(e["piso"], f[4]) + .01
                if f[2] > 0 and f[3] > .45 and f[4] > max(piso, e["piso"] + 14):
                    e["m"].suma(np.array(f[6]))
        n = e["m"].n
        if n >= 500 or time.time() - e["t"] > 30:
            self.escucho = None
            p = self.st.profile(e["p"])
            if p and n >= 250:
                p["timbre"] = e["m"].dict()
                self.st.save()
                self.cast(dict(ev="settings", s=self.pub()))
            self.cast(dict(ev="tuvoz", ok=n >= 250, a=1))
        elif time.time() - e["u"] > .2:
            e["u"] = time.time()
            self.cast(dict(ev="tuvoz", a=round(n / 500, 2)))

    def silabas(self, s):
        """Rap: prepara cómo suena la letra en el disco, para saber si se la dice bien y a tiempo."""
        if MOVIL or not self.game or not any(p.rapea for p in self.game.p):
            return
        if "disco" in s:
            for p in self.game.p:
                p.disco = s["disco"]
            return
        s["disco"] = None

        async def prepara():
            try:
                while s.get("ktask") is None and not os.path.exists(s["ins"] + ".ok"):
                    await asyncio.sleep(.5)
                    if self.song is not s:
                        return
                if s.get("ktask"):
                    await s["ktask"]
                f = lambda: silabas_disco(*(np.memmap(s[k], np.float32, "r").reshape(-1, 2) for k in ("a48", "ins")))
                s["disco"] = await self.loop.run_in_executor(self.pool, f)
                if self.song is s and self.game:
                    for p in self.game.p:
                        p.disco = s["disco"]
            except Exception:                    # sin esto el rap puntúa como siempre
                traceback.print_exc()
        asyncio.ensure_future(prepara())

    def huellas(self, guarda=False):
        """Pone en la partida el timbre de quien canta y el del parlante, o guarda lo que se aprendió cantando."""
        s, g = self.st.s, self.game
        if not g:
            return
        for i in (0, 1):
            ps = [p for p in g.p if p.mic == i]
            f = self.st.profile(ps[0].pid) if len(ps) == 1 else None      # por turnos la voz cambia: ahí manda el nivel
            h = g.huella[i]
            if guarda:
                if f and h and h.voz.n >= 250:
                    f["timbre"] = h.voz.dict()
                if h and h.par.n >= 250:
                    s["parlante"][i] = h.par.dict()
            elif f and s["vozmia"]:
                g.huella[i] = Huella(f.get("timbre"), s["parlante"][i])
        guarda and self.st.save()

    def on_engine(self, m):
        ev = m["ev"]
        if ev == "t":
            self.pos, self.play = m["pos"], m["play"]
            if self.escucho and not m["play"]:
                self.aprende_voz(m["fr"])
            m["fr"] = [f for f in m["fr"] if abs(f[1] - m["pos"]) < 1.5]      # lo que quedó en el camino de antes de saltar no cuenta
            out = dict(ev="t", p=round(m["pos"], 3), on=m["play"], lv=[[round(x, 3) for x in l] for l in m["lv"]],
                       pk=round(m["pk"], 3), lat=m["lat"], xr=m["xr"], load=round(m["load"], 2), tp=m.get("tp"))
            for k in ("cr", "at", "li"):
                if k in m:
                    out[k] = m[k]
            if m["play"] and self.st.s["mode"] != "parlantes" and not MOVIL:
                for i, x in enumerate(m.get("fu", ())):
                    if x > .3 and self.st.s["mics"][i]["on"]:
                        if self.game and self.game.margen[i] < -3:        # el juego ya no acepta como canto lo que sale del parlante
                            self.game.margen[i] = -3
                        if not self.avisada:                  # se pasa solo a parlantes; si no era, un botón lo vuelve atrás
                            self.avisada = True
                            self.st.s["mode"] = "parlantes"
                            self.st.save()
                            self.apply_voice()
                            self.cast(dict(ev="settings", s=self.pub()))
                            self.cast(dict(ev="fuga", m=i))
                out["fu"] = m.get("fu")
            if os.environ.get("KARAOKE_REGISTRO"):        # solo en pruebas
                out["fr"] = [[*f[:6], f[7]] for f in m["fr"] if len(f) > 7]
            g = self.game
            if g and m["play"]:
                out["tr"] = [r for r in (g.frame(f) for f in m["fr"]) if r]
                ln = [e for p in g.p for e in p.lines_done(g.t)]
                nt = [e for p in g.p for e in p.notes_done(g.t)]
                if ln:
                    out["ln"] = ln
                if nt:
                    out["nt"] = nt
                out["sc"] = [p.score() for p in g.p]
                fin = self.song and self.song.get("fin")     # terminó la letra: el puntaje ya, la música sigue de fondo
                if fin and self.st.s["corte"] and self.st.s["modo"] != "tocar" and g.t > fin and self.pos > fin and not m.get("end"):
                    self.cast(out)
                    asyncio.ensure_future(self.finish())
                    return
            if m.get("err"):
                print("MOTOR:", m["err"], flush=True)
            self.cast(out)
            if m.get("end"):
                asyncio.ensure_future(self.finish())
            return
        if ev == "ready":
            self.apply_audio()
        elif ev == "devices":
            self.devices = m
            if MOVIL:                            # el celular sabe si hay auriculares: el modo y el retardo van solos
                s = self.st.s
                if s.get("ruta") != m["ruta"]:       # escucharse por el aire se pide cada vez: puede chiflar
                    s["ruta"], s["spkvoz"] = m["ruta"], False
                s["mode"] = "parlantes" if m["ruta"] == "parlante" else "auriculares"
                s["rt"] = [s.setdefault("rtr", {}).get(m["ruta"], 0), 0]
                s["mics"][0]["on"], s["mics"][1]["on"] = True, False
                self.eng("rt", ms=s["rt"])
                self.apply_voice()
                self.cast(dict(ev="settings", s=self.pub()))
            self.cast(dict(m, ev="devices"))
        elif ev == "linea":                      # otro programa soltó la entrada de la guitarra
            if self.devices:
                self.devices.update(linea=m["linea"], ocupada=False)
            self.cast(m)
        elif ev == "cal":
            if m["ok"]:
                s, i = self.st.s, m["m"]
                if m["base"]:
                    s["rt"][i] = m["base"]
                    if MOVIL:
                        s.setdefault("rtr", {})[self.devices["ruta"]] = m["base"]
                if m.get("full"):                # la prueba completa deja todo configurado
                    s["voice"][i] = {**s["voice"][i], **(suaviza(m["p"]) if celular(s["mics"][i]["dev"]) else m["p"])}
                    if not MOVIL:
                        s["mode"] = m["modo"]
                    s["margen"][i] = m["med"].get("margen", -9)
                    s["calib"][i] = dict(fuga=m["med"].get("fuga"), nota=m["nota"], t=int(time.time()), snr=round(m["med"]["snr"]), lo=m["med"]["grave"], hi=m["med"]["aguda"])
                    self.apply_voice()
                self.st.save()
                self.cast(dict(ev="settings", s=self.pub()))
            self.cast(m)
        elif ev == "rt":                         # el motor midió el retardo real con la música
            self.st.s["rt"][m["m"]] = round(m["ms"], 1)
            if m.get("ruta"):
                self.st.s.setdefault("rtr", {})[m["ruta"]] = round(m["ms"], 1)
            self.st.save()
        elif ev in ("calt", "dormido"):
            self.cast(m)
        elif ev == "mudo":
            self.cast(dict(ev="aviso", mal=m["fin"], msg=m["msg"] if m.get("msg") else "La entrada de la guitarra no manda señal. Revisá el cable y que no la use otro programa." if m["m"] == [2] else "El micrófono no manda sonido. Desenchufalo y volvé a enchufarlo, o fijate que no lo esté usando otro programa."
                           if m["fin"] else "El micrófono está despertando: puede tardar unos segundos."))
        elif ev == "error":
            print("MOTOR:", m["msg"], flush=True)
        e = self.events.pop(ev, None)
        if e and not e.done():
            e.set_result(m)

    def wait(self, ev):
        f = self.loop.create_future()
        self.events[ev] = f
        return f

    def cast(self, m):
        if not self.ws:
            return
        t = json.dumps(m, ensure_ascii=False)
        for q in list(self.ws):
            if q.qsize() < 200:
                q.put_nowait(t)

    def mics(self):
        s = self.st.s
        return [m if m.get("on") else None for m in s["mics"]]

    def apply_audio(self, rescan=False):
        s = self.st.s
        self.apply_voice()
        self.eng("mix", p=s["mix"])
        self.eng("rt", ms=s["rt"])
        for i in (0, 1):
            self.eng("offs", m=i, ms=s["offs"][i])
        self.eng("open", cfg=dict(out=s["out"], mics=self.mics(), margin=s["margin"], exclusive=s["exclusive"], rescan=rescan,
                                  oido=s["sal"].get("auriculares") if s["guia"].get("on") else None,
                                  linea=s["linea"] if s["linea"].get("on") else None))
        self.guiar()

    def guiar(self):
        if not MOVIL:
            self.eng("guia", p={k: v for k, v in self.st.s["guia"].items() if k != "on"})
            self.eng("linea", vol=self.st.s["linea"].get("vol") or 0)

    def voice(self, i):
        s = self.st.s
        if MOVIL and (self.devices or {}).get("ruta") == "bt" and not s["spkvoz"]:      # Bluetooth atrasa: escucharse solo si lo pide
            return {**engine.DEFAULTS, **s["voice"][i], **HEAD, "monitor": 0}
        return {**engine.DEFAULTS, **s["voice"][i], **(HEAD if s["mode"] != "parlantes" else dict(aec=1, antifb=1) if s["spkvoz"] else SPEAKER)}

    def apply_voice(self):
        for i in (0, 1):
            v = self.voice(i)
            if self.song and v["tune_mode"] == 0 and self.song.get("nopitch"):
                v["tune_mode"], v["tune_key"], v["tune_scale"] = 1, *self.song["key"]
            if self.st.s["modo"] == "tocar" if self.song else getattr(self, "oyendo", False):      # la limpieza de voz se come las cuerdas
                v["denoise"] = 0.0
            self.eng("voice", m=i, p=v)
            if self.game:
                self.game.gate[i] = v["gate_db"]
        self.eng("oir", on=getattr(self, "oyendo", False), directo=self.st.s["mode"] != "parlantes")

    # ---- preparación de canciones ----------------------------------------
    async def get_info(self, vid):
        c = self.infos.get(vid)
        if c and time.time() - c[0] < 3 * 3600:
            return c[1]
        if vid not in self.pend:
            async def go():
                try:
                    i = await self.loop.run_in_executor(self.pool, yt.info, vid)
                    self.infos[vid] = (time.time(), i)
                    return i
                finally:
                    self.pend.pop(vid, None)
            self.pend[vid] = asyncio.ensure_future(go())
        return await asyncio.shield(self.pend[vid])

    def paso(self, txt):
        print(f"[{time.time() - self.t0:.1f}] {txt}", flush=True)

    def step(self, key, txt, done=False, bad=False):
        if "%" not in txt:
            self.paso(txt)
        self.cast(dict(ev="prep", k=key, txt=txt, done=done, bad=bad))

    async def prepare(self, req):
        """Todo en paralelo: audio, video, letras, partitura; el video puede llegar tarde."""
        t0 = self.t0 = time.time()
        run = lambda f, *a: self.loop.run_in_executor(self.pool, f, *a)
        sid = req["id"]
        loc = next((i for i in self.ix.local if i.get("id") == sid), None)
        if sid not in ejercicios.LISTA and not loc and not re.fullmatch(r"[\w-]{11}", sid):
            raise ValueError("Video no válido")
        self.eng("stop")
        self.eng("mix", p=self.st.s["mix"])
        self.game = None
        self.marcando = False
        if sid in ejercicios.LISTA:
            return await self.ejercicio(sid)
        d = os.path.join(CACHE, sid)
        os.makedirs(d, exist_ok=True)
        os.utime(d)
        if await self.de_nuevo(sid, req, d, t0):
            return
        self.step("audio", "Buscando el audio…")
        if loc:
            inf = None
            artist, title, thumb = loc["artist"], loc["title"], f"/cover/{sid}" if loc.get("cover") else None
            dur = 0
            src = loc["audio"]
        else:
            try:
                inf = await self.get_info(sid)
            except Exception as e:
                inf = self.guardado(d)            # ya la cantaste: no hace falta YouTube
                if not inf:
                    sid, inf = await self.otro_video(sid, req, e)
                    d = os.path.join(CACHE, sid)
                    os.makedirs(d, exist_ok=True)
            artist, title = textos.split_artist(inf.get("title") or "", inf.get("channel") or "")
            if inf.get("track") and inf.get("artist"):
                artist, title = inf["artist"].split(",")[0], textos.clean_title(inf["track"]) or inf["track"]
            elif not req.get("title"):
                try:
                    r = await asyncio.wait_for(letras.catalogo(self.http, inf.get("title") or "", inf.get("channel") or "", inf["duration"] or 0), 2)
                    artist, title = r or (artist, title)
                except Exception as e:
                    print("sin catálogo:", repr(e), flush=True)
            artist, title = req.get("artist") or artist, req.get("title") or title
            thumb = f"https://i.ytimg.com/vi/{sid}/mqdefault.jpg"
            dur = inf["duration"] or 0
        saved = self.st.offset(sid)
        song = dict(id=sid, artist=artist, title=title, thumb=thumb, dur=dur, local=bool(loc))
        self.cast(dict(ev="song", song=song))
        # letras y partitura arrancan ya, sin esperar el audio
        q = dict(id=sid, title=title, artist=artist, dur=dur, video=(inf or {}).get("title"), canal=(inf or {}).get("channel"), subs=(inf or {}).get("subtitles"), lang=(inf or {}).get("language"))

        async def buscar():
            q["cuts"] = song["cuts"] = await letras.sponsorblock(self.http, sid)
            return await letras.search_all(self.http, q)
        song["cuts"] = []
        t_lyr = asyncio.ensure_future(buscar()) if not loc else None
        t_us = asyncio.ensure_future(self.find_charts(artist, title, sid, loc, req.get("chart")))
        self.step("letra", "Consultando 10 fuentes de letra…")
        self.step("notas", "Buscando partitura UltraStar…")
        if not loc:
            last = [0]

            def hook(a, b):
                if b and time.time() - last[0] > .2:
                    last[0] = time.time()
                    self.loop.call_soon_threadsafe(self.step, "audio", f"Bajando el audio {100 * a // b} %")
            try:
                src = await run(yt.fetch, inf, d, "audio", 720, hook)
            except Exception:
                inf = await run(yt.info, sid, True)
                self.infos[sid] = (time.time(), inf)
                src = await run(yt.fetch, inf, d, "audio", 720, hook)
            with open(os.path.join(d, "info.json"), "w", encoding="utf8") as h:
                json.dump({k: inf.get(k) for k in ("id", "title", "channel", "artist", "track", "duration", "language")}, h, ensure_ascii=False)
        vtask = asyncio.ensure_future(self.get_video(sid, inf, d, loc))
        self.step("audio", "Decodificando…")
        a48, a16, ins = os.path.join(d, "a.f32"), os.path.join(d, "a16.f32"), os.path.join(d, "i.f32")
        meta = os.path.join(d, f"melodia{an.VER}.npz")
        rotos = [f.path for f in os.scandir(d) if f.is_file() and not f.name.endswith(".ok") and f.stat().st_size == 0 and time.time() - f.stat().st_mtime > 60]
        if rotos:                                          # se apagó de golpe mientras se guardaba: lo que quedó no sirve
            for f in rotos + [ins, ins + ".ok"]:
                try:
                    os.remove(f)
                except OSError:
                    pass
        need = not os.path.exists(meta)
        if not os.path.exists(a48) or need:
            await run(yt.decode, src, a48, a16 if need else None)
        song["dur"] = os.path.getsize(a48) / 8 / 48000
        self.step("audio", "Audio listo", True)
        self.step("voz", "Midiendo la melodía del cantante…")
        t_vol = run(lambda: an.loudness_gain(np.memmap(a48, np.float32, "r").reshape(-1, 2)))      # mientras llega la letra
        t_ese = run(lambda: sincro.eses(np.memmap(a48, np.float32, "r").reshape(-1, 2)))

        lyr, log = await t_lyr if t_lyr else ([], {})      # la letra guía la medición de la melodía
        self.paso("llegó la letra")
        ws = cancion.word_spans(lyr, song["dur"])

        def measure():
            if need:
                x = np.fromfile(a16, np.float32).reshape(-1, 2)
                m = an.melody(x, ws)
                m["width"] = np.float32(an.stereo_width(x))
                np.savez(meta, **m)
                os.remove(a16)
            else:
                m = dict(np.load(meta))
            return m

        def karaoke():
            try:
                an.instrumental(a48, ins)
                open(ins + ".ok", "w").close()
            except Exception:
                traceback.print_exc()
        gain, song["eses"] = await t_vol, await t_ese
        self.paso("volumen medido")
        mel = await run(measure)
        ktask = None
        if not os.path.exists(ins + ".ok") or not os.path.exists(ins):
            if not os.path.exists(ins) or os.path.getsize(ins) != os.path.getsize(a48):      # si ya está, puede estar en uso: volvieron al tema enseguida
                with open(ins, "wb") as fh:
                    fh.truncate(os.path.getsize(a48))
            ktask = True
        song["key"] = cancion.song_key(mel)
        song["mono"] = float(mel["width"]) < .004
        self.step("voz", "Melodía medida", True)
        charts = await t_us
        self.paso("llegó la partitura")
        for i, c in enumerate(lyr):
            c["id"] = f"{c['source']}{i}"
        lyr = self.marcada(sid, mel, song["dur"]) + lyr
        song.update(lyrics=lyr, log=log, mel=mel, charts=[], ms=saved["ms"] or 0, a48=a48, ins=ins, gain=gain)
        otro = None
        for sc, it in charts[:6]:
            if len(song["charts"]) == 3:
                break
            try:
                p = ultrastar.parse(await self.ix.text(self.http, it))
                if otro_idioma(p["lines"], lyr):
                    print("partitura en otro idioma:", it.get("title"), flush=True)
                    continue
                pn = cancion.pitch_notes(p["lines"])
                off, z, tr = await run(an.align_notes, pn, mel)
                if loc:
                    off = 0.0 if z < 4.5 else off
                ok = z > 5.2 or bool(loc) or sid in (p["video"], p["yt"]) and z > 3.5
                if not ok and p["yt"] and p["yt"] != sid:
                    otro = otro or p["yt"]
                if ok:
                    song["charts"].append(dict(id=f"us{len(song['charts'])}", lines=cancion.shift(p["lines"], off), z=round(z, 1), off=round(off, 2),
                                               usdb=it["src"] == "usdb" or os.sep + "usdb" + os.sep in it.get("path", ""), name={"repo": "UltraStar (público)", "local": "UltraStar (tu carpeta)", "usdb": "USDB"}[it["src"]]))
            except Exception as e:
                print("partitura descartada:", it.get("path"), repr(e), flush=True)
        song["charts"].sort(key=lambda c: -c["z"])
        # hay partitura pero es de otra edición: se canta con el video para el que la hicieron, que calza justo
        if otro and not song["charts"] and not req.get("de") and not OTRA_VERSION.search((inf or {}).get("title") or ""):
            try:
                await self.get_info(otro)
            except Exception:
                otro = None
            if otro:
                self.cast(dict(ev="toast", msg="La partitura de USDB es de otra edición: uso el video para el que la hicieron, así calza justo."))
                return await self.prepare(dict(req, id=otro, title=title, artist=artist, de=sid))
        self.step("notas", "Partitura UltraStar encontrada y alineada" if song["charts"] else "Sin partitura: uso las notas medidas", True)
        n = len({c["source"] for c in lyr})
        self.step("letra", f"Letra en {n} fuente{'s' if n != 1 else ''}" if n else "Sin letra sincronizada", True, not n and not song["charts"])
        if lyr:
            try:
                await run(lambda: (self.ubicada(song, lyr[0]), self.ubicada(song, song["lyrics"][0]),
                                   [self.partitura(song, c) for c in song["charts"]]))
            except Exception:
                traceback.print_exc()
        elif song["charts"]:
            await run(lambda: [self.partitura(song, c) for c in song["charts"]])
        if len(song["charts"]) > 1:                      # la que mejor coincide con lo que se canta, de a pasos para no cambiar por nada
            song["charts"].sort(key=lambda c: (-round(cancion.agreement(cancion.pitch_notes(self.partitura(song, c)), mel) / .08), not c["usdb"]))
        if lyr and not loc:                          # para repetirla sin esperar
            self.ya.pop(sid, None)
            self.ya[sid] = dict(song)
            while len(self.ya) > 3:
                self.ya.pop(next(iter(self.ya)))
        self.song = song
        self.key = 0
        self.choose(saved["lyr"][3:] if (saved["lyr"] or "").startswith("v2:") else None)
        w = self.wait("loaded")
        self.paso("letra ubicada")
        # recién ahora: antes le sacaba procesador a la letra. Va 40 veces más rápido que la canción, así que llega primero
        song["ktask"] = asyncio.ensure_future(run(karaoke)) if ktask else None
        self.eng("load", orig=a48, inst=ins, gain=gain)
        await asyncio.wait_for(w, 90)            # la primera vez después de actualizar el motor se está preparando
        self.apply_voice()
        self.cast(self.song_msg())
        pk = next((c for c in song["lyrics"] if c["id"] == song.get("sel")), None)
        if pk and pk["id"] != "propia" and sincro.engancha(self.ubicada(song, pk)[0], mel) < .08:
            self.cast(dict(ev="toast", bad=True, msg="Esta letra no engancha bien con el video: parece otra edición del tema. Probá con otro video o marcá la letra a mano, en Controles."))
        print(f"listo en {time.time() - t0:.1f}s: {artist} - {title} | {song['src']} | letras {log}", flush=True)
        self.prune(sid)
        del vtask

    avisada = None                                       # ya se preguntó si está con parlantes
    marcando = False                                     # alguien está marcando la letra a mano
    ya = {}                                              # últimas canciones preparadas: {id: canción}

    async def de_nuevo(self, sid, req, d, t0):
        """Un tema recién cantado arranca al toque: ya están la letra, la melodía y el audio."""
        s = self.ya.get(sid)
        if not s or req.get("chart") or any(req.get(k) and req[k] != s[k] for k in ("title", "artist")):
            return False
        if not (os.path.exists(s["a48"]) and os.path.exists(s["ins"]) and os.path.exists(s["ins"] + ".ok")):
            return False
        inf = (self.infos.get(sid) or (0, None))[1] or self.guardado(d)
        if not inf:
            return False
        saved = self.st.offset(sid)
        s = dict(s, ms=saved["ms"] or 0)
        self.cast(dict(ev="song", song={k: s[k] for k in ("id", "artist", "title", "thumb", "dur", "local")}))
        self.step("audio", "Ya la tenía lista", True)
        asyncio.ensure_future(self.get_video(sid, inf, d, None))
        self.song = s
        self.key = 0
        self.choose(saved["lyr"][3:] if (saved["lyr"] or "").startswith("v2:") else None)
        w = self.wait("loaded")
        self.eng("load", orig=s["a48"], inst=s["ins"], gain=s["gain"])
        await asyncio.wait_for(w, 90)
        self.apply_voice()
        self.cast(self.song_msg())
        print(f"listo de nuevo en {time.time() - t0:.1f}s: {s['artist']} - {s['title']} | {s['src']}", flush=True)
        return True

    async def ejercicio(self, sid):
        """Calentar motores: arma el audio en la PC, a la altura de la voz de quien canta."""
        self.step("audio", "Afinando el piano…")
        d = os.path.join(CACHE, sid)
        os.makedirs(d, exist_ok=True)
        v = (self.st.stats(self.jugadores()[0]["pid"]) if self.jugadores()[0]["pid"] else {}).get("voz")
        base = max(43, min(64, v["med"] - 3)) if v else 53
        nom, lines, dur = await self.loop.run_in_executor(self.pool, ejercicios.armar, sid, base, d)
        a, b = os.path.join(d, "a.f32"), os.path.join(d, "i.f32")
        self.song = dict(id=sid, title=nom, artist="Calentar motores", thumb=None, dur=dur, local=True, cuts=[], ktask=None, key=(base % 12, 0), mono=False, lyrics=[], log={}, charts=[], ms=0,
                         a48=a, ins=b, gain=1.0, lines=lines, src="Ejercicio", sel=None, auto=False, auto_off=0, nopitch=False)
        self.key = 0
        self.cast(dict(ev="song", song=dict(id=sid, title=nom, artist="Calentar motores", thumb=None)))
        self.build()
        w = self.wait("loaded")
        self.eng("load", orig=a, inst=b, gain=1.0)
        await asyncio.wait_for(w, 90)            # la primera vez después de actualizar el motor se está preparando
        self.apply_voice()
        self.cast(self.song_msg())

    @staticmethod
    def guardado(d):
        """Datos de una canción cuyo audio ya está en la PC."""
        try:
            if any(not f.endswith((".part", ".ytdl")) for f in glob.glob(os.path.join(glob.escape(d), "audio.*"))):
                return json.load(open(os.path.join(d, "info.json"), encoding="utf8"))
        except (OSError, ValueError):
            pass

    async def otro_video(self, sid, req, err):
        """El video elegido no se puede usar (edad, país, privado): busca otro del mismo tema."""
        if cuenta.ROBOT.search(str(err)):         # no es el video, es la conexión: con otro pasaría lo mismo
            raise err
        if not re.search(r"confirm your age|not available|unavailable|private video|removed|blocked", str(err), re.I):
            raise err
        a, t = req.get("artist"), req.get("title")
        if not t:
            a, t = self.vistos.get(sid) or (None, None)
        if not t:
            raise err
        self.step("audio", "Ese video no se puede usar. Busco otro del mismo tema…")
        n = 0
        for v in await self.loop.run_in_executor(self.pool, yt.search, f"{a} {t}", 12):
            if v["id"] == sid or textos.cubre(f"{a} {t}", f"{v['title']} {v['channel']}") < .8 or MALOS.search(v["title"]):
                continue
            try:
                return v["id"], await self.get_info(v["id"])
            except Exception:
                n += 1
                if n == 3:
                    break
        raise err

    async def find_charts(self, artist, title, sid, loc, chart):
        if loc:
            return [(2, loc)]
        r = []
        if chart:
            it = next((i for i in self.ix.local + self.ix.items if i.get("path") == chart), None)
            if it:
                r.append((3, it))
        r += self.ix.find(artist, title, sid)
        try:
            r += [(s + .5, i) for s, i in await asyncio.wait_for(self.ix.usdb_find(self.http, artist, title), 14)]      # USDB manda: ahí están revisadas
        except Exception as e:
            print("USDB no contestó:", repr(e), flush=True)
        seen, out = set(), []
        for s, i in sorted(r, key=lambda x: -x[0]):
            k = i.get("path") or i.get("sid")
            if k not in seen:
                seen.add(k)
                out.append((s, i))
        return out

    async def get_video(self, sid, inf, d, loc):
        try:
            if loc:
                p = loc.get("vfile")
            else:
                self.step("video", "Bajando el video…")
                run = lambda f, *a: self.loop.run_in_executor(self.pool, f, *a)
                try:
                    p = await run(yt.fetch, inf, d, "video", self.st.s["quality"], None)
                except Exception:                 # YouTube a veces rechaza el primer enlace
                    p = await run(yt.fetch, await run(yt.info, sid, True), d, "video", self.st.s["quality"], None)
            if p:
                self.vfile = (sid, p)
                self.step("video", "Video listo", True)
                self.cast(dict(ev="video", id=sid, url=f"/video/{sid}?k={self.token}"))
            else:
                self.step("video", "Sin video", True)
        except Exception as e:
            print("video:", repr(e), flush=True)
            self.step("video", "No se pudo bajar el video (se canta igual)", True, True)

    vfile = (None, None)
    ktask = None
    kwant = 0

    @staticmethod
    def ubicada(s, pick):
        """La letra puesta sobre la voz de este video. Se calcula una vez por canción y por letra."""
        if pick["id"] == "propia":
            return pick["lines"], 0.0                    # ya se acomodó a la voz al marcarla
        if "sinc" not in s:
            mia = [c for c in s["lyrics"] if c["id"] == "propia"]
            top = [c for c in s["lyrics"] if c.get("lines") and c["id"] != "propia"][:8]
            top, s["sinc"] = sincro.ubica_todas(top, s["mel"], s["dur"])
            s["lyrics"] = mia + top + [c for c in s["lyrics"] if c["id"] not in s["sinc"] and c["id"] != "propia"]
            s["arb"] = {}
        k = pick["id"]
        if k not in s["arb"]:                           # donde no coincide con las otras fuentes decide la voz grabada
            L, off = s["sinc"].get(k) or sincro.ubica(pick["lines"], s["mel"], pick["sync"] == "word", None)
            otras = [s["sinc"][c["id"]][0] for c in s["lyrics"] if c["id"] != k and c["id"] in s["sinc"]]
            if not (L and L[0].get("el")):
                L = sincro.corre(L, sincro.arbitra(L, otras, s["mel"]))
            L = sincro.sin_cola(L, pick["lines"], pick.get("dur"), s["dur"], s["mel"])
            s["arb"][k] = (sincro.corre(L, np.full(len(L), sincro.afina(L, s.get("eses")))), off)
        return s["arb"][k]

    def marcada(self, sid, mel, dur):
        """La letra que alguien marcó a mano para este tema, si hay: [candidata] o []."""
        try:
            with open(self.propia(sid), encoding="utf8") as h:
                L = sincro.marcada(json.load(h), mel, dur)
            return [dict(id="propia", source="propia", name=letras.NAMES["propia"], sync="line", lines=L, dur=None, match=1.0, score=200)] if L else []
        except FileNotFoundError:
            return []
        except Exception:
            traceback.print_exc()
            return []

    def propia(self, sid):
        return os.path.join(DATA, "letras_propias", re.sub(r"[^\w-]", "_", str(sid)) + ".json")

    def marcar(self, m):
        """Guarda (o saca, si viene vacía) la letra marcada a mano y pasa a usarla."""
        s, f = self.song, self.propia(self.song["id"])
        M = [[round(float(t), 3), str(x)[:300]] for t, x in m[:600] if str(x).strip()]
        if M:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f + ".tmp", "w", encoding="utf8") as h:
                json.dump(M, h, ensure_ascii=False)
            os.replace(f + ".tmp", f)
        elif os.path.exists(f):
            os.replace(f, f + ".antes")              # sacada, pero recuperable
        s["lyrics"] = self.marcada(s["id"], s["mel"], s["dur"]) + [c for c in s["lyrics"] if c["id"] != "propia"]
        for c in s["charts"]:
            c.pop("arb", None)
        if M:
            s["ms"] = 0
        self.st.offset(s["id"], ms=s["ms"], lyr="v2:propia" if M else "v2:")
        self.ya.pop(s["id"], None)
        self.choose("propia" if M else None)
        self.cast(self.song_msg())
        self.cast(dict(ev="marcada", n=len(M)))

    def partitura(self, s, c):
        """Una partitura hecha para el disco, acomodada a este video si agrega o saca partes."""
        if "arb" not in c:
            L = c["lines"]
            buenas = [x for x in s["lyrics"] if x.get("lines")]
            try:
                guia = None
                if buenas:
                    self.ubicada(s, buenas[0])           # esto también las ordena
                    guia = self.ubicada(s, s["lyrics"][0])[0]
                    L = sincro.corre(L, sincro.arbitra(L, [guia], s["mel"]))
                L = sincro.corre(L, sincro.acomoda(L, s["mel"], guia))
            except Exception:
                traceback.print_exc()                    # sin corregir también se puede cantar
            c["arb"] = L
        return c["arb"]

    def choose(self, want=None):
        """Elige partitura/letra. Prioridad: UltraStar > palabra por palabra > por verso."""
        s = self.song
        opts = [(c["id"], c) for c in s["charts"]] + [(c["id"], c) for c in s["lyrics"]]
        pick = next((c for i, c in opts if i == want or (want and c.get("source") == want)), opts[0][1] if opts else None)
        s["auto"] = True
        s["nopitch"] = False
        if pick is None:
            s.update(lines=[], src="sin letra", sel=None)
        elif "source" in pick:
            base, off = self.ubicada(s, pick)
            lines = cancion.from_lyrics(base, s["mel"])
            s.update(lines=lines, src=f"{pick['name']} · {'por palabra' if pick['sync'] == 'word' else 'por verso'} · notas medidas", sel=pick["id"], auto_off=round(off, 2))
        else:
            s.update(lines=self.partitura(s, pick), src=pick["name"], sel=pick["id"], auto=False, auto_off=pick["off"])
        if s["lines"]:
            s["lines"] = cancion.habladas(s["lines"], s["mel"], s["auto"])
        s["nopitch"] = not any(n.get("p") is not None for l in s["lines"] for n in l["notes"])
        s["lines"] = partes.dividir(s["lines"], s.get("lyrics") or ())
        cancion.curvas(s["lines"], s["mel"])
        s["av"] = 0 if str(s["id"]).startswith("ej_") or s["sel"] == "propia" else round(sincro.adelanto(s["lines"], s.get("eses")), 3)
        self.build()

    def jugadores(self):
        """Quién canta: [dict(pid, mic, who)]. who = parte que le toca (0 = todo el tema)."""
        c = self.st.s
        on = [i for i in (0, 1) if c["mics"][i]["on"]] or [0]
        g = [p for p in c["grupo"] if self.st.profile(p)]
        if c["turnos"] and len(g) > 1:
            return [dict(pid=p, mic=on[0], who=k + 1) for k, p in enumerate(g)]
        parte = len(on) > 1 and c["duet"] == "dueto"
        return [dict(pid=c["players"][i], mic=i, who=i + 1 if parte else 0) for i in on]

    def build(self):
        s, c = self.song, self.st.s
        jug = self.jugadores()
        lines = [l for l in cancion.shift(s["lines"], s["ms"] / 1000) if l["e"] > .1 and l["s"] < s["dur"]]
        s["partes"] = len({l["who"] for l in lines} & {1, 2}) == 2
        lines = cancion.split_duet(lines, len(jug) if jug[-1]["who"] else 1)
        s["fin"] = max((l["e"] for l in lines), default=0) + 1.4 if lines else 0
        k = self.key
        if k:
            lines = [dict(l, notes=[dict(n, p=n["p"] + k) if n.get("p") is not None else n for n in l["notes"]]) for l in lines]
        s["final"] = lines
        if "competi" not in s:                       # se decide al empezar: no se puede cambiar a mitad del tema
            s["competi"] = bool(c["competi"] and c["modo"] == "cantar" and not s["nopitch"] and not str(s["id"]).startswith("ej_"))
        s["nivel"] = "normal" if s["competi"] else c["level"]
        self.game = Game(lines, jug, s["nivel"], s["auto"], [self.voice(i)["gate_db"] for i in (0, 1)], c["bleed"], [max(-3, x) for x in c["margen"]] if c["mode"] == "parlantes" else (-9, -9), adapta=MOVIL)
        self.huellas()
        self.silabas(s)
        s["rival"] = self.rival(s)
        s["metas"] = []
        for p in self.game.p:                        # la meta es de cada persona y de este tema
            m = self.st.meta(p.pid, s["nivel"], dificultad(p.notes))
            p.pasa = m["pasa"]
            s["metas"].append(m)
        n = int(s["dur"] * 100) + 2
        ts = []
        for i in (0, 1):
            t = np.full(n, -1.0)
            for l in lines:
                if l["who"] in {0} | {j["who"] for j in jug if j["mic"] == i}:
                    for x in l["notes"]:
                        if x.get("p") is not None and x["t"] in "ng":
                            t[max(0, int(x["s"] * 100) - 4):int(x["e"] * 100) + 5] = x["p"]
            ts.append(t)
        self.eng("targets", t=ts)

    def tabla(self, sid, nivel):
        """A quién se le puede ganar en este tema."""
        ps = {p["id"]: p["name"] for p in self.st.s["profiles"]}
        pr = [dict(id=x["profile"], n=ps[x["profile"]], s=x["score"]) for x in self.st.ranking(sid) if x["profile"] in ps and x["v"] == PUNTAJE]
        return rivales.tabla(sid, nivel, pr, (mundo._cache[1] or {}).get("filas", ()))

    def rival(self, s):
        """El rival elegido, con su puntaje en este tema. Un perfil compite con su récord."""
        k, x = str(self.st.s["rival"] or ""), None
        if self.st.s["modo"] == "tocar" or str(s["id"]).startswith("ej_"):
            return None
        if k.startswith("p:"):
            if any(p.pid == k[2:] for p in self.game.p) if self.game else False:
                return None
            x = next((x for x in self.tabla(s["id"], s["nivel"]) if x["t"] == "p" and x["id"] == k[2:]), None)
        elif k in rivales.R:
            x = dict(rivales.ficha(k), t="r", s=rivales.puntos(k, s["id"], s["nivel"]))
        return x

    def duelo(self, r, s):
        """Después de cantar: a quiénes superó, quién sigue y cómo salió el duelo."""
        t = self.tabla(s["id"], s["nivel"])
        t = [x for x in t if not (x["t"] == "p" and x["id"] == r["pid"])]
        o = dict(menos=[x for x in t if x["s"] < r["score"]], mas=[x for x in t if x["s"] >= r["score"]][:3])
        o["n"], o["de"], o["menos"] = len(o["menos"]), len(t), o["menos"][-4:]
        v, p = s.get("rival"), self.st.profile(r["pid"]) if r["pid"] else None
        if v:
            o["rival"], o["gano"] = v, r["score"] > v["s"]
            if v["t"] == "r" and p and o["gano"]:
                ve = p.setdefault("torre", [])
                if v["id"] not in ve and rivales.abierto(v["e"], ve):
                    a = [rivales.abierto(e, ve) for e in range(len(rivales.ESC))]
                    ve.append(v["id"])
                    o["nuevo"] = True
                    o["abre"] = next((rivales.ESC[e] for e in range(len(a)) if not a[e] and rivales.abierto(e, ve)), None)
                    self.st.save()
        return o

    def song_msg(self):
        s = self.song
        return dict(ev="ready", song={k: s[k] for k in ("id", "title", "artist", "thumb", "dur", "src", "sel", "auto", "ms", "mono", "nopitch", "cuts", "partes")}, jug=self.jugadores(), metas=s["metas"], competi=s["competi"], rival=s.get("rival"),
                    auto_off=s.get("auto_off", 0), av=s.get("av", 0), key=self.key, songkey=s["key"], log=s["log"], lines=s["final"],
                    options=[dict(id=c["id"], name=c["name"], sync="notas") for c in s["charts"]] +
                            [dict(id=c["id"], name=c["name"], sync=c["sync"], n=len(c["lines"])) for c in s["lyrics"]],
                    video=f"/video/{s['id']}?k={self.token}" if self.vfile[0] == s["id"] else None)

    def prune(self, keep):
        ds = sorted((e for e in os.scandir(CACHE) if e.is_dir()), key=lambda e: -e.stat().st_mtime)
        tot = 0
        for i, e in enumerate(ds):
            fs = glob.glob(os.path.join(glob.escape(e.path), "*"))
            if e.name != keep and i >= 3:             # los crudos pesan mucho: solo los últimos
                for f in list(fs):
                    if f.endswith((".f32", ".tmp", ".ok")):
                        try:
                            os.remove(f)
                            fs.remove(f)
                        except OSError:
                            pass
            tot += sum(os.path.getsize(f) for f in fs if os.path.exists(f))
            if tot > self.st.s["cache_gb"] * 1e9 and e.name != keep and i >= 3:
                shutil.rmtree(e.path, ignore_errors=True)

    async def finish(self):
        g, s = self.game, self.song
        if not g or not s:
            return
        self.huellas(True)
        self.game = None
        res = []
        c = self.st.s
        if c["modo"] == "tocar":                     # solo instrumento: la cuenta la lleva la pantalla, no hay puntaje de canto
            self.eng("pause")
            return self.cast(dict(ev="tocado"))
        if self.pos < s["dur"] - 3:                  # sigue de fondo, más baja y con el cantante
            self.eng("mix", p={**c["mix"], "song": c["mix"]["song"] * .5, "vocal": max(.7, c["mix"]["vocal"])})
        else:
            self.eng("pause")
        modo = "turnos" if c["turnos"] and len(g.p) > 1 else c["duet"] if len(g.p) > 1 else "solo"
        for p, meta in zip(g.p, s["metas"]):
            p.lines_done(1e9)
            r = p.result()
            r["meta"], r["dif"] = meta, meta["dif"]
            r["pid"], r["mic"] = p.pid, p.mic
            if p.pid and self.st.profile(p.pid) and r["score"] > 0:
                r.update(self.st.add_play(s, p.pid, r, s["nivel"], modo, s["src"]))
            if s["competi"] and p.pid and not s.get("anotada"):
                r["liga"] = self.st.liga(p.pid, r["score"], meta["dif"], r["ok"])
            if not str(s["id"]).startswith("ej_"):
                r["duelo"] = self.duelo(r, s)
            v = self.st.stats(p.pid)["voz"] if p.pid and self.st.profile(p.pid) else None
            r["voz"] = v or voz.analizar(r["hist"])
            r["consejos"] = voz.consejos(r, r["voz"], [(n[0], n[1], n[2]) for n in p.notes if n[2] is not None and not n[6]])
            ya = [x["title"] for x in self.st.stats(p.pid)["canciones"]] if p.pid else []
            r["temas"] = catalogo.para(r["voz"]["voces"], ya + [s["title"]], 4, int(time.time() // 86400) + len(ya)) if r["voz"] else []
            res.append(r)
        s["anotada"] = True
        self.recpath = None
        self.cast(dict(ev="result", res=res, song={k: s[k] for k in ("id", "title", "artist", "thumb", "src", "auto")}, nivel=s["nivel"],
                       rank=self.st.ranking(s["id"])[:6], graba=bool(c["record"]), settings=self.pub()))
        if c["record"]:                              # los puntos no esperan a que se arme la grabación
            asyncio.ensure_future(self.grabacion(s))

    def abandona(self):
        """Dejar una competitiva ya empezada cuenta como perdida: si no, alcanzaría con salir cuando viene mal."""
        s = self.song
        if self.game and s and s.get("competi") and not s.get("anotada") and self.pos > max(25, .3 * s.get("fin", 0)):
            s["anotada"] = True
            for p in self.game.p:
                if p.pid:
                    self.st.liga(p.pid, 0, .5, deja=True)
            self.cast(dict(ev="toast", bad=True, msg="Dejaste una competitiva por la mitad: −20 puntos de rango"))
            self.cast(dict(ev="settings", s=self.pub()))

    async def grabacion(self, s):
        path = None
        try:
            fn = re.sub(r'[<>:"/\\|?*]', "", f"{s['artist']} - {s['title']} {time.strftime('%Y-%m-%d %H.%M')}.{'m4a' if MOVIL else 'wav'}")
            path = os.path.join(REC, fn)
            w = self.wait("saved")
            crudo = path if MOVIL else os.path.join(tempfile.gettempdir(), f"fxstars-{os.getpid()}-{int(time.time() * 1000)}.npz")
            meta = os.path.join(os.path.dirname(s["a48"]), f"melodia{an.VER}.npz") if s.get("a48") else None
            k, mus = self.kwant, self.st.s["recmus"]
            capas = self.capas_de(fn)
            if MOVIL:
                os.makedirs(capas, exist_ok=True)
            self.eng("save", path=crudo, mus=mus, capas=capas)
            r = await asyncio.wait_for(w, 600 if MOVIL else 90)
            if r["ok"] and MOVIL:
                with open(os.path.join(capas, "mezcla.json"), "w", encoding="utf8") as h:
                    json.dump(pista.VOL, h)
                self.podar_capas()
            if r["ok"] and not MOVIL:                # sin el cantante, mezclada y comprimida, en otro proceso
                p = mp.get_context("spawn").Process(target=pista.arma, args=(crudo, path, meta, k, True, capas))
                p.start()
                await self.loop.run_in_executor(self.pool, p.join, 240)
                path = next((x for x in (path[:-4] + ".m4a", path) if os.path.exists(x)), None) if not p.is_alive() else None
                self.podar_capas()
            self.recpath = path if r["ok"] else None
        except Exception:
            traceback.print_exc()
        self.cast(dict(ev="grab", id=s["id"], rec=os.path.basename(path) if self.recpath and path else None, mz=self.vols(os.path.basename(path)) if self.recpath and path else None,
                       recurl=f"/grabacion?k={self.token}&t={int(time.time())}" if self.recpath else None))

    # ---- mezcla después de cantar --------------------------------------------
    def capas_de(self, f):
        return os.path.join(DATA, "mezclas", os.path.splitext(f)[0])

    def vols(self, f):
        """Volúmenes de una grabación, o None si no se guardaron sus partes (las de antes)."""
        try:
            with open(os.path.join(self.capas_de(f), "mezcla.json"), encoding="utf8") as h:
                return json.load(h)
        except (OSError, ValueError):
            return None

    def podar_capas(self):
        """Las partes ocupan unos 15 MB por tema (en el celular, más): quedan solo las de las últimas grabaciones."""
        try:
            ds = sorted((e for e in os.scandir(os.path.join(DATA, "mezclas")) if e.is_dir()), key=lambda e: -e.stat().st_mtime)
        except OSError:
            return
        for e in ds[2 if MOVIL else 40:]:
            shutil.rmtree(e.path, ignore_errors=True)

    async def mezclar(self, f, vol):
        d, path = self.capas_de(f), os.path.join(REC, f)
        try:
            if self.vols(f) is None:
                raise RuntimeError("sin partes")
            vol = {k: max(0.0, min(2.0, float(vol.get(k, pista.VOL[k])))) for k in pista.VOL}
            if MOVIL:
                async with self.separa:
                    w = self.wait("mezclada")
                    self.eng("mezcla", partes=os.path.join(d, "partes.pcm"), path=path, vol=vol)
                    if not (await asyncio.wait_for(w, 180))["ok"]:
                        raise RuntimeError("no se pudo mezclar")
                with open(os.path.join(d, "mezcla.json"), "w", encoding="utf8") as h:
                    json.dump(vol, h)
            else:
                await self.loop.run_in_executor(self.pool, pista.remezcla, d, path, vol)
            self.cast(dict(ev="mezcla", f=f, ok=True, vol=vol))
        except Exception:
            traceback.print_exc()
            self.cast(dict(ev="mezcla", f=f, ok=False))

    async def transpose(self, k):
        s = self.song
        k = int(max(-7, min(7, k)))
        self.kwant = k
        a, b = s["a48"], s["ins"]
        if k:
            if s.get("ktask"):
                await s["ktask"]
            d = os.path.dirname(a)
            na, nb = os.path.join(d, f"a{k}.f32"), os.path.join(d, f"i{k}.f32")
            if not os.path.exists(nb + ".ok"):
                ev, job = s.setdefault("kjobs", {}).get(k, (None, None))
                if job is None or job.done() and job.exception():
                    self.cast(dict(ev="toast", msg=f"Cambiando el tono {k:+d}…"))
                    ev = asyncio.Event()

                    def work():
                        yt.transpose([(a0, na), (b0, nb)], k, max(0, self.pos + 2), lambda: self.loop.call_soon_threadsafe(ev.set))
                        open(nb + ".ok", "w").close()
                    a0, b0 = a, b
                    job = self.loop.run_in_executor(self.pool, work)
                    s["kjobs"][k] = ev, job
                w = asyncio.ensure_future(ev.wait())
                await asyncio.wait([w, job], return_when=asyncio.FIRST_COMPLETED)
                w.cancel()
                if job.done():
                    job.result()
            a, b = na, nb
        if self.song is not s or self.kwant != k:          # cambió de tema o pidió otro tono mientras tanto
            return
        self.key = k
        self.eng("load", orig=a, inst=b, gain=s["gain"], keep=True)
        self.rebuild()

    def rebuild(self):
        """Rehace notas en medio de la canción sin perder los puntos ganados."""
        old = self.game
        self.build()
        if old:
            for a, b in zip(old.p, self.game.p):
                if a.pid == b.pid:
                    b.reset(self.pos)
                    b.copiar(a)
        self.cast(self.song_msg())

    # ---- mensajes de la interfaz -------------------------------------------
    def pub(self):
        s = {k: v for k, v in self.st.s.items() if k not in ("parlante", "buscado")}
        s["usdb_pw"] = bool(s["usdb_pw"])
        s["yt"] = cuenta.activa()
        s["yt_exige"] = cuenta.exige()
        s["usdb_state"] = self.ix.usdb_state
        s["defaults"] = engine.DEFAULTS
        s["movil"] = MOVIL
        s["niveles"] = NIVELES
        s["festejo"] = {k: v and int(os.path.getmtime(v)) for k, v in self.festejo().items()}
        s["generos"] = {k: dict(icon=a, name=b, n=sum(k in t["g"] for t in catalogo.TEMAS)) for k, (a, b) in catalogo.GENEROS.items()}
        s["version"] = VERSION
        s["actualiza"] = MOVIL or EMPAQUETADO
        s["colors"] = COLORS
        s["nlocal"] = len(self.ix.local)
        s["nindex"] = len(self.ix.items)
        return s

    async def on_ws(self, m):
        c = m.get("c")
        s = self.st.s
        if c in ("start", "cancel"):
            self.abandona()
        if c == "start":
            if self.job and not self.job.done():
                self.job.cancel()

            async def go():
                try:
                    await self.prepare(m)
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    traceback.print_exc()
                    self.cast(dict(ev="fail", msg=friendly(e), cuenta=isinstance(e, cuenta.Pide) and (2 if e.vencida else 1)))
            self.job = asyncio.ensure_future(go())
        elif c == "cancel":
            if self.job:
                self.job.cancel()
            self.eng("stop")
            self.game = self.song = None
        elif c == "prefetch":
            # si YouTube exige cuenta, adelantar pedidos solo empeora las cosas
            if re.fullmatch(r"[\w-]{11}", m["id"]) and len(self.pend) < 3 and not cuenta.exige():
                asyncio.ensure_future(self.get_info(m["id"])).add_done_callback(lambda f: f.cancelled() or f.exception())
        elif c == "play":
            if s["record"] and self.pos < 1 and not self.marcando:
                self.eng("rec", on=True, en=REC, mono=bool((self.song or {}).get("mono")))
            self.eng("play")
        elif c == "pause":
            self.eng("pause")
        elif c == "restart":
            self.abandona()
            for x in ("anotada", "competi"):
                self.song and self.song.pop(x, None)
            if m.get("quieto"):                         # primero la cuenta regresiva: la música la larga la pantalla
                self.eng("pause")
            self.eng("seek", t=0)
            self.build()
            self.eng("rec", on=False, en=REC)
            if not m.get("quieto"):
                self.eng("rec", on=bool(s["record"]), en=REC, mono=bool((self.song or {}).get("mono")))
                self.eng("play")
        elif c == "seek":
            self.eng("seek", t=float(m["t"]))
            if self.game:
                self.game.t = float(m["t"])
                for p in self.game.p:
                    p.k = 0
                    p.last = None
                    p.li = next((i for i, l in enumerate(p.lines) if l["e"] > m["t"]), len(p.lines))
                    p.kn = next((i for i, n in enumerate(p.notes) if n[1] > m["t"]), len(p.notes))
        elif c == "finish":
            await self.finish()
        elif c == "lyric" and self.song:
            self.choose(m["id"])
            src = next((x.get("source", x["id"]) for x in self.song["lyrics"] + self.song["charts"] if x["id"] == m["id"]), None)
            self.st.offset(self.song["id"], lyr=f"v2:{src}")
            self.cast(self.song_msg())
        elif c == "marca" and self.song:                  # mientras se marca la letra no hay puntaje
            self.marcando = bool(m["on"])
            self.abandona()
            self.game = None
            if not m["on"]:
                self.build()
        elif c == "marcada" and self.song:
            self.marcar(m["m"])
        elif c == "plana" and self.song:
            inf = (self.infos.get(self.song["id"]) or (0, None))[1] or {}
            try:
                t = await asyncio.wait_for(letras.plana(self.http, dict(title=self.song["title"], artist=self.song["artist"], video=inf.get("title"))), 8)
            except Exception as e:
                t = print("sin letra plana:", repr(e), flush=True)
            self.cast(dict(ev="plana", id=self.song["id"], txt=t))
        elif c == "ms" and self.song:
            self.song["ms"] = max(-20000, min(20000, float(m["ms"])))
            self.st.offset(self.song["id"], ms=self.song["ms"])
            self.rebuild()
        elif c == "key" and self.song:
            async def tr():
                try:
                    await self.transpose(m["k"])
                except Exception as e:
                    self.cast(dict(ev="toast", bad=True, msg=friendly(e)))
            self.ktask = asyncio.ensure_future(tr())       # en segundo plano: no frena otros comandos
        elif c == "set":
            oye = lambda: json.dumps([s["out"], s["mics"], s["margin"], s["exclusive"], s["guia"].get("on"), s["guia"].get("on") and s["sal"].get("auriculares"), [s["linea"].get(k) for k in ("on", "dev", "chan")]])
            old = oye()
            for k, v in m["s"].items():
                if k in s and k not in ("usdb_pw", "yt", "profiles", "carpetas", "parlante", "buscado"):
                    s[k] = v
            self.st.save()
            if oye() != old:
                self.apply_audio()
            else:
                self.apply_voice()
                self.guiar()
                self.eng("mix", p=s["mix"])
                self.eng("rt", ms=s["rt"])
                for i in (0, 1):
                    self.eng("offs", m=i, ms=s["offs"][i])
            if self.song and {"level", "duet", "mics", "bleed", "turnos", "grupo", "players"} & set(m["s"]):
                self.rebuild() if self.game else self.build()
            if "folders" in m["s"]:
                await asyncio.to_thread(self.ix.scan_local)
            self.cast(dict(ev="settings", s=self.pub()))
        elif c in ("perfil", "perfilx"):
            self.st.edit_profile(m) if c == "perfil" else self.st.del_profile(m["id"])
            self.cast(dict(ev="settings", s=self.pub()))
        elif c == "examen":
            self.st.examen(m["id"], m["notas"])
            self.cast(dict(ev="settings", s=self.pub()))
        elif c == "carpeta":
            x = self.st.carpeta(m)
            self.cast(dict(ev="settings", s=self.pub(), carpeta=x and x["id"]))
        elif c == "tuvoz":
            self.escucho = None if m.get("no") or not self.st.profile(m.get("p")) else dict(p=m["p"], mic=1 if s["players"][1] == m["p"] and s["mics"][1]["on"] else 0, m=Modelo(), piso=0.0, t=time.time(), u=0)
        elif c == "tuvozx" and self.st.profile(m.get("p")):
            self.st.profile(m["p"]).pop("timbre", None)
            self.st.save()
            self.cast(dict(ev="settings", s=self.pub()))
        elif c == "oir":
            self.oyendo = bool(m["on"])
            self.apply_voice()
        elif c == "vel" and self.song:
            v = min(1.0, max(.4, float(m["v"]))) if s["modo"] != "cantar" else 1.0
            self.eng("vel", v=v)
            self.cast(dict(ev="vel", v=v))
        elif c == "buscado":                                  # lo que busca cada perfil, para sugerirle mejor
            q, p = str(m.get("q", "")).strip()[:80], str(m.get("p") or "")
            if len(q) > 1 and "http" not in q and self.st.profile(p):
                d = s["buscado"].setdefault(p, {})
                n = d.pop(q.lower(), [0, 0])[0]
                d[q.lower()] = [n + 1, int(time.time())]
                while len(d) > 150:
                    d.pop(min(d, key=lambda k: (d[k][0], d[k][1])))
                self.st.save()
        elif c == "bip" and not MOVIL:
            self.eng("bip", a=m.get("a"))
        elif c == "graba":                                    # el ukelele de la casa, para aprender cómo suena
            if m.get("on"):
                self.eng("graba", m=int(m.get("m", 0)))
            else:
                d = os.path.join(REC, "instrumento")
                os.makedirs(d, exist_ok=True)
                self.eng("graba", path=os.path.join(d, f"{'guitarra' if m.get('i') == 'guitarra' else 'ukelele'} {time.strftime('%Y-%m-%d %H.%M.%S')}.wav"))
        elif c == "tocado":
            self.st.tocado(m)
            self.cast(dict(ev="settings", s=self.pub()))
        elif c == "abre":                                 # páginas de acordes, siempre por el buscador
            if str(m.get("u", "")).startswith("https://www.google.com/search?q=site%3A"):
                webbrowser.open(m["u"])
        elif c in ("pega", "pegax") and self.song:
            await self.pega(m)
        elif c == "yt":
            asyncio.ensure_future(self.iniciar_sesion())
        elif c == "ytx":
            cuenta.poner("")
            self.infos.clear()
            self.cast(dict(ev="settings", s=self.pub()))
        elif c == "rescan":
            self.apply_audio(True)
        elif c == "cal":
            mu = await asyncio.to_thread(self.muestra) if m.get("full") and not MOVIL else None
            if MOVIL:
                self.cast(dict(ev="calt", tc=0))
            self.eng("cal", m=int(m["m"]), full=bool(m.get("full")), muestra=mu)
        elif c == "calx":
            self.eng("calx")
        elif c == "recdel" and m["f"] in os.listdir(REC):
            await asyncio.to_thread(os.remove if MOVIL else papelera, os.path.join(REC, m["f"]))
            await asyncio.to_thread(shutil.rmtree, self.capas_de(m["f"]), True)
        elif c == "mezcla" and m["f"] in os.listdir(REC):
            asyncio.ensure_future(self.mezclar(m["f"], m.get("vol") or {}))
        elif c == "recsh" and m["f"] in os.listdir(REC):
            movil.compartir(os.path.join(REC, m["f"]))
        elif c == "mundial":
            p = self.st.profile(m.get("p"))
            x = next((x for x in self.st.ranking(str(m.get("id"))) if p and x["profile"] == p["id"] and x["v"] > 1), None)
            if x:
                webbrowser.open(mundo.enlace(x, p["name"], (p.get("liga") or {}).get("p", 0)))
        elif c == "festdir" and not MOVIL:
            d = os.path.join(DATA, "festejo")
            os.makedirs(d, exist_ok=True)
            os.startfile(d)
        elif c == "recdir" and not MOVIL:
            os.startfile(REC)
        elif c == "nueva" and self.nueva:
            asyncio.ensure_future(self.actualizar_ya())
        elif c == "usdb":
            s["usdb_user"] = m["user"]
            if m.get("pw"):
                s["usdb_pw"] = seal(m["pw"])
            self.st.save()
            await self.usdb()
            self.cast(dict(ev="settings", s=self.pub()))

    def muestra(self):
        """Un pedazo bien cantado del último tema, para probar si el parlante se cuela en el micrófono."""
        try:
            for d in sorted((e.path for e in os.scandir(CACHE) if e.is_dir()), key=os.path.getmtime, reverse=True):
                m = os.path.join(d, f"melodia{an.VER}.npz")
                src = next((os.path.join(d, x) for x in os.listdir(d) if x.startswith("audio.") and not x.endswith((".part", ".ytdl"))), None)
                if src and os.path.exists(m):
                    f = os.path.join(CACHE, "prueba.tmp")
                    yt.decode(src, f, None)
                    v = np.load(m)["vocal"].clip(0, 1)
                    n = int(7 / an.DT)
                    a = int(np.convolve(v, np.ones(n), "valid").argmax()) if len(v) > n else 0
                    x = self.st.s["mix"]
                    y = np.fromfile(f, np.float32).reshape(-1, 2)
                    g = an.loudness_gain(y)
                    y[int(a * an.DT * 48000):][:48000 * 8].tofile(f)
                    return dict(f=f, t=0, vol=float(x["song"] * x["master"] * g))
        except Exception:
            traceback.print_exc()

    def guardar_cuenta(self, txt):
        self.st.s["yt"] = seal(txt)
        self.st.save()

    async def iniciar_sesion(self):
        """Abre la página de Google en una ventana aparte y espera a que la persona entre o la cierre."""
        if self.entrando:
            return
        f = movil.entrar if MOVIL else self.entrar
        if not f:
            return self.cast(dict(ev="cuenta", ok=False, msg="Para iniciar sesión, abrí la app en su ventana, no en el navegador."))
        self.entrando = True
        try:
            txt = await asyncio.to_thread(f, cuenta.URL)
            if MOVIL and txt:                      # Android da «nombre=valor; …» sin el resto
                txt = cuenta.netscape([(*x.strip().split("=", 1), ".youtube.com", "/", True, 0) for x in txt.split(";") if "=" in x])
            ok = bool(txt) and cuenta.sirve(txt)
            if ok:
                cuenta.poner(txt)
                self.infos.clear()
            self.cast(dict(ev="settings", s=self.pub()))
            self.cast(dict(ev="cuenta", ok=ok, msg="Sesión iniciada" if ok else "No se inició sesión."))
        except Exception as e:
            traceback.print_exc()
            self.cast(dict(ev="cuenta", ok=False, msg="No pude abrir la página de Google. " + friendly(e)))
        finally:
            self.entrando = False

    async def usdb(self):
        s = self.st.s
        pw = unseal(s["usdb_pw"])
        self.ix.usdb_entrar = self.usdb
        self.ix.vistas.clear()
        self.ya.clear()                      # lo ya preparado se vuelve a buscar, ahora con USDB
        if s["usdb_user"] and pw:
            try:
                await self.ix.usdb_login(self.http, s["usdb_user"], pw)
            except Exception:
                self.ix.usdb_state = "sin conexión con USDB"

    # ---- rutas http ---------------------------------------------------------
    async def r_ws(self, r):
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=1 << 20)
        await ws.prepare(r)
        q = asyncio.Queue()
        self.ws.add(q)
        q.put_nowait(json.dumps(dict(ev="hello", s=self.pub(), devices=self.devices, recent=self.st.recent(), nueva=self.estado())))

        async def out():
            while True:
                await ws.send_str(await q.get())
        t = asyncio.ensure_future(out())
        try:
            async for m in ws:
                if m.type == WSMsgType.TEXT:
                    try:
                        await self.on_ws(json.loads(m.data))
                    except Exception as e:
                        traceback.print_exc()
                        self.cast(dict(ev="toast", bad=True, msg=friendly(e)))
        finally:
            t.cancel()
            self.ws.discard(q)
            if not self.ws:                      # se cerró o recargó la ventana
                self.eng("stop")
                self.game = self.song = None
        return ws

    async def r_search(self, r):
        q, p = r.query.get("q", "").strip(), max(0, min(50, int(r.query.get("p", 0))))
        if not q:
            return web.json_response(dict(videos=[], charts=[], mas=False))
        mas = False
        m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", q)
        if m:
            i = await self.get_info(m[1])
            res = [dict(id=m[1], title=i["title"], channel=i.get("channel") or "", dur=i["duration"], views=i.get("view_count") or 0, thumb=f"https://i.ytimg.com/vi/{m[1]}/mqdefault.jpg")]
        else:
            b = self.busq.pop(q, None)
            if not b or not p and time.time() - b.t > 1800:
                b = yt.Busqueda(q)
            self.busq[q] = b
            while len(self.busq) > 8:
                self.busq.pop(next(iter(self.busq)))
            async def discos():
                if p or r.query.get("disco") == "0":
                    return []
                try:
                    return await asyncio.wait_for(self.loop.run_in_executor(self.pool, yt.albumes, q), 7)
                except Exception:                    # sin discos se sigue con los videos de siempre
                    return []
            disc, (res, mas) = await asyncio.gather(discos(), self.loop.run_in_executor(self.pool, b.pagina, p))
            ya = {v["id"] for v in disc}
            res = [dict(v) for v in disc] + [dict(v) for v in res if v["id"] not in ya]
        for i, v in enumerate(res):
            v["artist"], v["song"] = self.vistos[v["id"]] = (v["artist"], v["song"]) if v.get("album") is not None else textos.split_artist(v["title"], v["channel"])
            f = self.ix.find(v["artist"], v["song"], v["id"], 1, .8)
            v["chart"] = bool(f)
            v["o"] = orden(i, v, q) - (2 if v["chart"] else 0)
        if self.ix.usdb_cookie:      # con la cuenta de USDB siempre se pregunta allá
            lim = 6 if r.query.get("usdb") else 3.5
            pares = {}
            for v in res:
                if not v["chart"]:
                    pares.setdefault((textos.norm(v["artist"]), textos.norm(textos.strip_feat(v["song"]))), []).append(v)

            async def mira(vs):
                try:
                    if await asyncio.wait_for(self.ix.usdb_find(self.http, vs[0]["artist"], vs[0]["song"]), lim):
                        for v in vs:
                            v["chart"] = True
                            v["o"] -= 2
                except Exception:
                    pass
            await asyncio.gather(*(mira(x) for x in list(pares.values())[:8]))
        res.sort(key=lambda v: v["o"])
        charts = [dict(path=i["path"], artist=i["artist"], title=i["title"], id=i.get("id"), src=i["src"], cover=f"/cover/{i['id']}" if i.get("cover") and i.get("id") else None,
                       video=i.get("video")) for i in self.ix.search(q, 8)] if not p else []
        return web.json_response(dict(videos=res, charts=charts, mas=mas))

    async def r_resolve(self, r):
        """Partitura elegida en la búsqueda -> mejor video para cantarla."""
        a, t = r.query["a"], r.query["t"]
        res = await self.loop.run_in_executor(self.pool, yt.search, f"{a} {t}", 6)
        if not res:
            raise web.HTTPNotFound(text="No encontré un video para esa canción")
        def pt(v):
            x, y = textos.split_artist(v["title"], v["channel"])
            return textos.similar(y, t) + .6 * textos.similar(x, a) - (.8 if re.search("karaoke|live|en vivo|cover", v["title"], re.I) else 0)
        return web.json_response(max(res, key=pt))

    def sugiere(self, q, pid):
        """Lo suyo primero: lo que ya buscó, lo que cantó y lo que le puede gustar. Devuelve [(texto, por qué)]."""
        n = textos.norm(q)
        st = self.st.stats(pid) if pid and self.st.profile(pid) else dict(canciones=[], voz=None)
        r, ya = [], set()

        def va(t, k):
            z = textos.norm(t)
            ws = z.split()
            if not z or z in ya or n and not all(any(w.startswith(x) for w in ws) for x in n.split()):
                return
            ya.add(z)
            r.append((t, k))
        hoy = time.time()
        b = self.st.s["buscado"].get(pid) or {}
        for t in sorted(b, key=lambda k: -(b[k][0] + 3 / (1 + (hoy - b[k][1]) / 86400)))[:60]:
            va(t, "buscaste")
        st["canciones"] = [x for x in st["canciones"] if not str(x["song"]).startswith("ej_")]
        for x in st["canciones"]:
            va(re.sub(r"\s*[(\[].*$", "", f"{x['artist']} {textos.clean_title(x['title'])}"), "cantaste")
        r = r[:5 if n else 4]
        ya = {textos.norm(t) for t, _ in r}
        # sus artistas mandan: temas del catálogo de esos artistas, después los de su misma onda y los cómodos para su voz
        arts, gen = {}, {}
        for x in st["canciones"]:
            arts[textos.norm(x["artist"])] = arts.get(textos.norm(x["artist"]), 0) + x["n"]
        for f in self.st.s["favs"]:
            if f.get("p") == pid:
                arts[textos.norm(f.get("artist"))] = arts.get(textos.norm(f.get("artist")), 0) + 2
        for t in catalogo.TEMAS:
            if textos.norm(t["artist"]) in arts:
                for g in t["g"]:
                    gen[g] = gen.get(g, 0) + arts[textos.norm(t["artist"])]
        cant = {textos.norm(x["title"]) for x in st["canciones"]}
        vo = st["voz"]["voces"] if st.get("voz") else ""
        dia = int(hoy // 86400)
        c = sorted(enumerate(catalogo.TEMAS), key=lambda x: -(6 * (textos.norm(x[1]["artist"]) in arts) + sum(gen.get(g, 0) for g in x[1]["g"]) / (1 + sum(gen.values()))
                                                             * 4 + (1 if x[1]["voz"] in vo else 0) - 9 * (textos.norm(x[1]["title"]) in cant) + (x[0] * 7919 + dia * 104729) % 997 / 997))
        k = len(r)
        for _, t in c:
            va(f"{t['artist']} {t['title']}", "te puede gustar")
            if len(r) - k >= (3 if n else 6):
                break
        return r

    async def r_suggest(self, r):
        q, pid = r.query.get("q", "").strip(), r.query.get("p", "")
        try:
            mias = [dict(t=t, k=k) for t, k in self.sugiere(q, pid)]
        except Exception:
            traceback.print_exc()
            mias = []
        if q:
            try:
                async with self.http.get("https://suggestqueries.google.com/complete/search", params=dict(client="firefox", ds="yt", q=q), headers=letras.UA, timeout=aiohttp.ClientTimeout(total=2.5)) as x:
                    ya = {textos.norm(m["t"]) for m in mias}
                    mias += [dict(t=t, k="") for t in json.loads(await x.text())[1] if textos.norm(t) not in ya][:7]
            except Exception:
                pass
        return web.json_response(mias[:11])

    async def r_video(self, r):
        sid = r.match_info["id"]
        if self.vfile[0] != sid or r.query.get("k") != self.token:
            raise web.HTTPNotFound()
        return web.FileResponse(self.vfile[1], headers={"Cache-Control": "no-store"})

    async def r_cover(self, r):
        it = next((i for i in self.ix.local if i.get("id") == r.match_info["id"] and i.get("cover")), None)
        if not it or not it["cover"].lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")):
            raise web.HTTPNotFound()
        return web.FileResponse(it["cover"])

    async def r_rec(self, r):
        if not self.recpath or r.query.get("k") != self.token:
            raise web.HTTPNotFound()
        return web.FileResponse(self.recpath)

    async def r_recs(self, r):
        fs = [e for e in os.scandir(REC) if e.is_file() and e.name.lower().endswith((".m4a", ".wav"))]
        return web.json_response([dict(f=e.name, t=e.stat().st_mtime, b=e.stat().st_size, mz=self.vols(e.name)) for e in sorted(fs, key=lambda e: -e.stat().st_mtime)])

    async def r_recf(self, r):
        if r.query.get("f") not in os.listdir(REC):
            raise web.HTTPNotFound()
        return web.FileResponse(os.path.join(REC, r.query["f"]))

    async def r_capa(self, r):
        f, n = r.query.get("f"), r.query.get("c")
        x = pista.capa(self.capas_de(f), n) if n in pista.CAPAS and f in os.listdir(REC) else None
        if not x:
            raise web.HTTPNotFound()
        return web.FileResponse(x)

    async def r_partes(self, r):
        """Celular: un pedazo de las partes sin comprimir (pista, tema entero y voz), para oír los volúmenes mientras se mueven."""
        f = r.query.get("f")
        if not MOVIL or f not in os.listdir(REC) or r.query.get("k") != self.token:
            raise web.HTTPNotFound()
        p = os.path.join(self.capas_de(f), "partes.pcm")
        if not os.path.exists(p):                            # de una versión anterior: se separan ahora
            async with self.separa:
                if not os.path.exists(p):
                    w = self.wait("mezclada")
                    self.eng("mezcla", partes=p)
                    if not (await asyncio.wait_for(w, 180))["ok"]:
                        raise web.HTTPNotFound()
        a, n, t = max(0, int(r.query.get("a", 0))), min(96000, max(0, int(r.query.get("n", 0)))), os.path.getsize(p) // 12

        def lee():
            with open(p, "rb") as h:
                h.seek(a * 12)
                return h.read(n * 12)
        return web.Response(body=await asyncio.to_thread(lee), content_type="application/octet-stream", headers={"X-Cuadros": str(t), "Cache-Control": "no-store"})

    async def r_img(self, r):
        """Portadas: Google rechaza muchas cuando las pide la ventana de golpe. Se bajan de a pocas y quedan en el disco."""
        u = r.query.get("u", "")
        p = urlsplit(u)
        if p.scheme != "https" or not re.fullmatch(r"(i\d*\.ytimg\.com|(yt\d|lh\d)\.(googleusercontent|ggpht)\.com)", p.hostname or ""):
            raise web.HTTPNotFound()
        d = os.path.join(DATA, "portadas")
        f = os.path.join(d, hashlib.sha1(u.encode()).hexdigest())
        if not os.path.exists(f):
            if not hasattr(self, "imgs"):
                self.imgs, self.imgs_de = {}, asyncio.Semaphore(4)
            t = self.imgs.get(f)
            if not t:                                # dos tarjetas con la misma portada: un solo pedido
                t = self.imgs[f] = asyncio.ensure_future(self.baja_img(u, d, f))
                t.add_done_callback(lambda _: self.imgs.pop(f, None))
            if not await asyncio.shield(t):
                raise web.HTTPNotFound()
        return web.FileResponse(f, headers={"Content-Type": "image/jpeg", "Cache-Control": "private, max-age=2592000"})

    async def baja_img(self, u, d, f):
        async with self.imgs_de:
            for i in range(4):
                try:
                    async with self.http.get(u, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=False) as x:
                        if x.status == 200 and x.content_type.startswith("image/"):
                            b = await x.content.read(3_000_000)
                            while len(b) < 3_000_000 and (q := await x.content.read(3_000_000 - len(b))):
                                b += q
                            os.makedirs(d, exist_ok=True)
                            with open(f + ".tmp", "wb") as h:
                                h.write(b)
                            os.replace(f + ".tmp", f)
                            return True
                        if x.status not in (429, 500, 502, 503):
                            return False
                except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
                    pass
                await asyncio.sleep(.6 * 2 ** i)
        return False

    async def r_tapa(self, r):
        """Tapa del disco de un tema del catálogo. Se busca una vez y queda anotada."""
        q = f"{r.query.get('a', '')} {r.query.get('t', '')}".strip()[:120]
        f = os.path.join(DATA, "tapas.json")
        if not hasattr(self, "tapas"):
            try:
                self.tapas = json.load(open(f, encoding="utf8"))
            except (OSError, ValueError):
                self.tapas = {}
            self.tapas_de = asyncio.Semaphore(3)
        if q and q not in self.tapas:
            async with self.tapas_de:
                try:
                    l = await asyncio.to_thread(yt.albumes, q)
                    self.tapas[q] = dict(id=l[0]["id"], thumb=l[0]["thumb"], dur=l[0]["dur"], album=l[0]["album"]) if l else {}
                    with open(f, "w", encoding="utf8") as h:
                        json.dump(self.tapas, h, ensure_ascii=False)
                except Exception:
                    return web.json_response({})
        return web.json_response(self.tapas.get(q, {}))

    # ---- acordes ------------------------------------------------------------
    def pegados(self, d=None):
        """Versiones de acordes que pegó la persona: quedan en su compu."""
        f = os.path.join(DATA, "acordes.json")
        if d is not None:
            with open(f, "w", encoding="utf8") as h:
                json.dump(d, h, ensure_ascii=False)
            return d
        try:
            return json.load(open(f, encoding="utf8"))
        except (OSError, ValueError):
            return {}

    async def pega(self, m):
        s, d, x = self.song, self.pegados(), None
        l = d.setdefault(s["id"], [])
        if m["c"] == "pegax":
            l[:] = [v for v in l if v["id"] != m["id"]]
        else:
            x = await asyncio.to_thread(acordes.pegados, str(m.get("txt", ""))[:30000], cancion.shift(s["lines"], s["ms"] / 1000))
            if not x:
                return self.cast(dict(ev="toast", bad=True, msg="No pude calzar esos acordes con la letra. Copiá la letra con los acordes arriba de cada verso."))
            l.insert(0, dict(id=f"v{int(time.time() * 1000)}", n=" ".join(str(m.get("n") or "").split())[:28] or f"Mi versión {len(l) + 1}", acordes=x["acordes"]))
        self.pegados(d)
        self.cast(dict(ev="acordes", id=s["id"], pegados=l, elige=l[0]["id"] if x else None, versos=x and x["versos"]))

    async def r_acordes(self, r):
        s = self.song
        if not s:
            raise web.HTTPNotFound()
        if "acor" not in s:
            f = os.path.join(os.path.dirname(s["a48"]), f"acordes{acordes.VER}.json")
            if os.path.exists(f):
                s["acor"] = json.load(open(f, encoding="utf8"))
            else:
                s["acor"] = await self.loop.run_in_executor(self.pool, acordes.detectar, s["a48"])
                with open(f, "w", encoding="utf8") as h:
                    json.dump(s["acor"], h)
        return web.json_response(dict(s["acor"], pegados=self.pegados().get(s["id"], [])))

    def festejo(self):
        """El gif y el sonido que la persona haya puesto en datos/festejo para sus logros."""
        fs = sorted(glob.glob(os.path.join(glob.escape(os.path.join(DATA, "festejo")), "*")))
        b = lambda *x: next((f for f in fs if f.lower().endswith(x) and os.path.getsize(f) < 40e6), None)
        return dict(gif=b(".gif", ".webp", ".png", ".jpg", ".jpeg"), son=b(".mp3", ".ogg", ".wav", ".m4a"))

    async def r_festejo(self, r):
        f = self.festejo().get(r.query.get("f"))
        if not f:
            raise web.HTTPNotFound()
        return web.FileResponse(f)

    async def r_mundo(self, r):
        return web.json_response(await mundo.tabla(self.http))

    async def r_torre(self, r):
        p = self.st.profile(r.query.get("p")) or {}
        return web.json_response(rivales.torre(p.get("torre", [])))

    async def r_rank(self, r):
        return web.json_response(self.st.ranking())

    async def r_stats(self, r):
        return web.json_response(self.st.stats(r.query["p"]))

    async def r_temas(self, r):
        """Una carpeta del catálogo (g) o los temas para la voz de un perfil (p)."""
        if r.query.get("g"):
            return web.json_response([t for t in catalogo.TEMAS if r.query["g"] in t["g"]])
        st = self.st.stats(r.query.get("p") or "")
        v = st["voz"]
        return web.json_response(dict(voz=v, temas=catalogo.para(v["voces"] if v else "mga", [x["title"] for x in st["canciones"]], 12, int(time.time() // 86400))))

    async def r_ejer(self, r):
        return web.json_response([dict(id=k, title=v[0], texto=v[1]) for k, v in ejercicios.LISTA.items()])

    async def r_ayuda(self, r):
        a = ayuda.responder(r.query.get("q", "")[:300], self.st, r.query.get("p"), self.song)
        x = a.pop("set", None)
        if x:
            await self.on_ws(dict(c="set", s=x))
        return web.json_response(a)

    def estilo(self):
        e = re.sub("[^a-z]", "", str(self.st.s["estilo"]))
        return e if e in ("pradera", "manuscrito", "estanque", "romance", "jardin") else "pradera"

    def clase_estilo(self):
        """Las mismas clases que pone estilos.js: si la página ya nace con ellas, no se ve un fondo y después otro."""
        e, no = self.estilo(), self.st.s.get("tema") == "oscuro"
        return f"n-{e} noche e-noche " if no else f"n-{e} e-{e} "

    async def r_index(self, r):
        if MOVIL and r.query.get("k") != self.token:      # en el celular otras apps también ven este puerto
            raise web.HTTPForbidden()
        t = open(os.path.join(HERE, "web", "index.html"), encoding="utf8").read().replace("%TOKEN%", self.token).replace("%CLASE%", ("movil " if MOVIL else "") + ("" if self.st.s["intro"] else "sinintro ") + self.clase_estilo()).replace("%FONDO%", self.estilo())
        return web.Response(text=t, content_type="text/html", headers={"Cache-Control": "no-store"})

    @web.middleware
    async def guard(self, r, handler):
        # solo esta PC y solo nuestra página: evita que otra web abierta maneje el micrófono
        if r.host.split(":")[0] not in ("127.0.0.1", "localhost"):
            raise web.HTTPForbidden()
        o = r.headers.get("Origin")
        if o and o not in (f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}"):
            raise web.HTTPForbidden()
        if r.path.startswith(("/ws", "/api")) and r.query.get("k") != self.token:
            raise web.HTTPForbidden()
        x = await handler(r)
        if r.path.startswith("/web/"):
            x.headers["Cache-Control"] = "no-cache"
        return x

    async def boot(self, port=0):
        self.loop = asyncio.get_running_loop()
        self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20))
        a = web.Application(middlewares=[self.guard])
        a.add_routes([web.get("/", self.r_index), web.get("/ws", self.r_ws), web.get("/api/search", self.r_search),
                      web.get("/api/resolve", self.r_resolve), web.get("/api/suggest", self.r_suggest), web.get("/api/tapa", self.r_tapa), web.get("/api/img", self.r_img), web.get("/api/capa", self.r_capa), web.get("/api/partes", self.r_partes), web.get("/api/acordes", self.r_acordes), web.get("/api/mundo", self.r_mundo), web.get("/api/festejo", self.r_festejo), web.get("/api/rank", self.r_rank), web.get("/api/torre", self.r_torre),
                      web.get("/api/recs", self.r_recs), web.get("/api/rec", self.r_recf),
                      web.get("/api/stats", self.r_stats), web.get("/api/temas", self.r_temas), web.get("/api/ejercicios", self.r_ejer), web.get("/api/ayuda", self.r_ayuda), web.get("/video/{id}", self.r_video), web.get("/cover/{id}", self.r_cover),
                      web.get("/grabacion", self.r_rec), web.static("/web", os.path.join(HERE, "web"))])
        rn = web.AppRunner(a, access_log=None)
        await rn.setup()
        site = web.TCPSite(rn, "127.0.0.1", port)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]
        self.start_engine()

        async def bg():
            try:
                await self.ix.load(self.http)
                self.cast(dict(ev="settings", s=self.pub()))
                await self.usdb()
            except Exception:
                traceback.print_exc()
        self.bg = asyncio.ensure_future(bg())
        self.ver = asyncio.ensure_future(self.version())

        def warm():                      # deja listo lo pesado para que la primera canción arranque rápido
            import yt_dlp  # noqa: F401
            from yt_dlp.extractor import youtube  # noqa: F401
            m = an.melody(np.random.default_rng(0).standard_normal((160000, 2)).astype(np.float32) * .1)
            cancion.song_key(m)
            if not MOVIL:
                sincro.lista(m)
            if MOVIL:
                print(f"precarga lista en {time.time() - self.t0:.1f} s; JavaScript: {yt.js()}", flush=True)
            try:
                actualizar.buscar()
            except Exception as e:
                print("sin actualizar yt-dlp:", repr(e), flush=True)
        self.loop.run_in_executor(self.pool, warm)
        return self.port

    # ---- versión nueva de la app ----------------------------------------------
    def estado(self):
        return self.nueva and dict(ev="nueva", v=self.nueva["v"], lista=bool(self.lista), sola=self.st.s["auto"])

    async def version(self):
        """¿Salió una versión nueva? Se baja sola y se instala al cerrar (en Android, cuando el sistema deje)."""
        if not EMPAQUETADO and not MOVIL:
            return
        await asyncio.to_thread(actualizar.limpiar)
        while True:
            try:
                r = await asyncio.to_thread(actualizar.version_nueva)
                if r and r != self.nueva:
                    self.nueva, self.lista = r, None
                    self.cast(self.estado())
                if r and r["url"] and not self.lista and self.st.s["auto"] and not (MOVIL and movil.datos_moviles()):
                    await self.bajar_app()
            except Exception as e:
                print("sin revisar versión:", repr(e), flush=True)
            await asyncio.sleep(6 * 3600)

    async def bajar_app(self, avisar=False):
        if not self.bajando or self.bajando.done():
            self.pct = -1

            def avance(p):
                if avisar and p // 5 != self.pct // 5:
                    self.loop.call_soon_threadsafe(self.cast, dict(ev="toast", msg=f"Bajando la versión {r['v']}: {p} %"))
                self.pct = p
            r = self.nueva
            self.bajando = asyncio.ensure_future(asyncio.to_thread(actualizar.bajar, r, avance))
        self.lista = await asyncio.shield(self.bajando)
        print("actualización lista:", self.nueva["v"], flush=True)
        self.cast(self.estado())

    async def actualizar_ya(self):
        """La persona tocó el botón: instala ahora mismo."""
        try:
            if not self.nueva["url"] or not MOVIL and not self.salir:
                u = actualizar.REPO + ("latest/download/Karaoke-Fstars.apk" if MOVIL else "latest")
                return movil.abrir(u) if MOVIL else webbrowser.open(u)
            if not self.lista:
                self.cast(dict(ev="toast", msg=f"Bajando la versión {self.nueva['v']}…"))
                await self.bajar_app(True)
            if MOVIL:
                await asyncio.to_thread(movil.instalar, self.lista, False)
            else:
                self.reabrir = True
                self.salir()
        except Exception as e:
            traceback.print_exc()
            self.cast(dict(ev="toast", bad=True, msg=friendly(e)))

    def actualizar_callada(self):
        """Android, con la app fuera de la pantalla y sin nadie cantando."""
        if self.fondo and self.lista and self.st.s["auto"] and not self.song and not self.entrando and movil.callada():
            self.loop.run_in_executor(self.pool, movil.instalar, self.lista, True)

    def al_cerrar(self):
        """Último paso antes de salir, en Windows."""
        if self.lista and (self.reabrir or self.st.s["auto"]) and EMPAQUETADO:
            try:
                print("instalando", self.nueva["v"], actualizar.instalar(self.nueva, self.lista, self.reabrir), flush=True)
            except Exception:
                traceback.print_exc()

    def close(self):
        self.eng("quit")
        if MOVIL:
            return
        self.proc.join(2)
        if self.proc.is_alive():
            self.proc.terminate()


def papelera(f):
    """Borra mandando a la papelera de Windows, así se puede recuperar."""
    import ctypes
    from ctypes import wintypes as w

    class Op(ctypes.Structure):
        _fields_ = [("hwnd", w.HWND), ("func", w.UINT), ("de", w.LPCWSTR), ("a", w.LPCWSTR), ("flags", ctypes.c_ushort),
                    ("anulada", w.BOOL), ("mapa", ctypes.c_void_p), ("titulo", w.LPCWSTR)]
    o = Op(func=3, de=f + "\0", flags=0x40 | 0x10 | 0x400 | 0x4)
    if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(o)):
        raise RuntimeError("No pude borrar la grabación. Fijate que no esté abierta en otro programa.")


def friendly(e):
    t = re.sub(r"\x1b\[[\d;]*m", "", str(e))
    if isinstance(e, cuenta.Pide) and e.vencida:
        return cuenta.VENCIDA + " o no alcanza para este video."
    for k, v in (("confirm your age", "Ese video pide una cuenta de YouTube con la edad confirmada."),
                 ("Sign in to confirm", "YouTube pide iniciar sesión."),
                 ("not available in your country", "Ese video no está disponible en tu país. Probá con otro."),
                 ("Private video", "Ese video es privado."), ("Video unavailable", "Ese video ya no está disponible."),
                 ("getaddrinfo", "No hay conexión a internet."), ("HTTP Error 403", "YouTube rechazó la descarga. Probá de nuevo. Si sigue, cerrá y volvé a abrir la app: se actualiza sola.")):
        if k in t:
            return v
    return t[:220] or type(e).__name__
