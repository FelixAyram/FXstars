"""Perfiles, puntajes, favoritos y ajustes (JSON + SQLite, todo local)."""
import base64
import ctypes
import json
import os
import re
import sqlite3
import sys
import threading
import time

from . import MOVIL, movil, voz
from .juego import LEVELS

_N = dict(calentar=("🔥", "Calentar motores", "Para principiantes: con acercarte alcanza"), facil=("🙂", "Fácil", "Perdona, pero no regala"), normal=("🎤", "Normal", "Hay que afinar"),
          dificil=("🌶️", "Difícil", "Casi sin margen"), experto=("💀", "Experto", "Solo notas clavadas"))
NIVELES = {k: dict(icono=a, nombre=b, texto=c, pasa=LEVELS[k][3]) for k, (a, b, c) in _N.items()}
XP = dict(calentar=.6, facil=.8, normal=1, dificil=1.3, experto=1.6)
PUNTAJE = 2                                 # versión de las reglas: los récords no se mezclan con los de reglas viejas

COLORS = ["#a9c58f", "#f2b8c6", "#f3d58a", "#a9cfe8", "#c9b8e6", "#f4bfa0", "#e8d7b5", "#9fd3c3",
          "#8fb58a", "#c7d99a", "#dbe8b8", "#7fa98f", "#e79db3", "#f7d3da", "#d98fa6", "#e6b3d2",
          "#f8e6a8", "#e9c46f", "#f0a98c", "#d9a98a", "#c6a488", "#8fb9dc", "#b9d9e6", "#a99ad6",
          "#d8cdf0", "#b7c4e8", "#8fc7c9", "#c9e4d6", "#f6e3cf", "#b8ad96"]
VIEJOS = {"#ffb020": "#f3d58a", "#26c6f9": "#a9cfe8", "#ff5d73": "#f2b8c6", "#5be38b": "#a9c58f",      # la paleta fuerte de antes
          "#c79bff": "#c9b8e6", "#ff8a3d": "#f4bfa0", "#f4f1de": "#e8d7b5", "#38e0c8": "#9fd3c3"}
MIC = {"dev": None, "chan": 0}
GUSTOS = dict(gorro=("antenas", "flores", "hongo", "corona", "monio", "orejas", "nada"), cuerpo=("lunares", "rayas", "liso"),
              letra=("chica", "normal", "grande"), nivel=("", *NIVELES))


def base_settings():
    return dict(profiles=[dict(id="p1", name="Jugador 1", color=COLORS[0], icon="🎤", xp=0),
                          dict(id="p2", name="Jugador 2", color=COLORS[1], icon="🎧", xp=0)],
                players=["p1", None], out=None, mics=[dict(MIC, on=True), dict(MIC, on=False)],
                mode="auriculares", exclusive=False, margin=384, rt=[0, 0], voice=[{}, {}],
                mix=dict(song=.8, master=.9, vocal=.15, rev_size=.5, rev_damp=.35, del_time=.28, del_fb=.3),
                offs=[0, 0], level="normal", duet="duelo", quality=720, dim=.3, bleed=True, folders=[],
                favs=[], usdb_user="", usdb_pw="", yt="", auto=True, cache_gb=4, record=True, first=True, spkvoz=False, skip=True, calib=[None, None],
                turnos=False, grupo=[], saltar=False, corte=True, fx=.7, musica=.35, botones=.6, intro=True, estilo="pradera", pastel=True, margen=[-9, -9], carpetas=[])


class Store:
    def __init__(self, folder):
        self.f = os.path.join(folder, "ajustes.json")
        self.lock = threading.Lock()
        self.s = base_settings()
        try:
            d = json.load(open(self.f, encoding="utf8"))
            for k, v in d.items():
                if isinstance(self.s.get(k), dict) and isinstance(v, dict):
                    self.s[k].update(v)
                else:
                    self.s[k] = v
            if not d.get("pastel"):                  # una sola vez: el estilo nuevo y los colores suaves
                self.s["estilo"] = "pradera"
                for p in self.s["profiles"]:
                    p["color"] = VIEJOS.get(p["color"], p["color"])
            if not isinstance(self.s["rt"], list):
                self.s["rt"] = [0, 0]
            for i, c in enumerate(self.s["calib"]):  # calibrado con el micrófono dormido: midió silencio puro y abrió todo
                if c and (c.get("snr") or 0) > 85:
                    self.s["voice"][i].update(gain=3.0, gate_db=-46.0, denoise=.2, eq_low=0.0, eq_mid=1.0, eq_high=2.0, hpf=90.0, aec_supp=.4)
                    self.s["calib"][i] = None
        except FileNotFoundError:
            pass
        except ValueError:                       # archivo dañado: se guarda aparte
            os.replace(self.f, self.f + ".roto")
        self.db = sqlite3.connect(os.path.join(folder, "puntajes.db"), check_same_thread=False)
        self.db.executescript("""
          create table if not exists plays(id integer primary key, t real, song text, title text, artist text, thumb text,
            profile text, score int, acc int, level text, mode text, src text, extra text);
          create index if not exists i1 on plays(song); create index if not exists i2 on plays(profile);
          create table if not exists offs(song text primary key, ms real, lyr text);""")
        if "v" not in [r[1] for r in self.db.execute("pragma table_info(plays)")]:
            self.db.execute("alter table plays add column v integer default 1")
            self.db.commit()

    def save(self):
        with self.lock:
            t = self.f + ".tmp"
            with open(t, "w", encoding="utf8") as h:
                json.dump(self.s, h, ensure_ascii=False, indent=1)
            os.replace(t, self.f)

    def profile(self, pid):
        return next((p for p in self.s["profiles"] if p["id"] == pid), None)

    def edit_profile(self, m):
        """Crea o cambia un perfil. Solo nombre, ícono y color: la experiencia y el rango los lleva la app."""
        ps = self.s["profiles"]
        p = self.profile(m["id"])
        if not p:
            if not re.fullmatch(r"p\d{1,16}", m["id"]):
                raise ValueError("Perfil no válido")
            n = len(ps)
            p = dict(id=m["id"], name=f"Cantante {n + 1}", color=next((c for c in COLORS if c not in [x["color"] for x in ps]), COLORS[n % len(COLORS)]), icon="🎤", xp=0)
            ps.append(p)
        if "name" in m:
            p["name"] = " ".join(str(m["name"]).split())[:24] or "Sin nombre"
        if str(m.get("icon") or "").strip():
            p["icon"] = str(m["icon"]).strip()[:16]
        if re.fullmatch(r"#[0-9a-fA-F]{6}", str(m.get("color"))):
            p["color"] = m["color"]
        for k, v in GUSTOS.items():
            if m.get(k) in v:
                p[k] = m[k]
        if "lema" in m:
            p["lema"] = " ".join(str(m["lema"]).split())[:60]
        if "efecto" in m:
            p["efecto"] = str(m["efecto"])[:24]
        self.save()

    def examen(self, pid, notas):
        """Último examen de voz: nota, % dentro de la nota, desvío y temblor en centésimas."""
        p = self.profile(pid)
        if p and notas:
            p["examen"] = dict(t=int(time.time()), notas=[[int(max(-1200, min(1200, x))) for x in n[:4]] for n in notas[:40]])
            self.save()

    def del_profile(self, pid):
        s = self.s
        if len(s["profiles"]) < 2 or not self.profile(pid):
            return
        s["profiles"] = [p for p in s["profiles"] if p["id"] != pid]
        s["players"] = [None if x == pid else x for x in s["players"]]
        s["grupo"] = [x for x in s["grupo"] if x != pid]
        s["turnos"] = s["turnos"] and len(s["grupo"]) > 1
        if not s["players"][0]:                   # el primer micrófono siempre canta con un perfil
            s["players"][0] = next((p["id"] for p in s["profiles"] if p["id"] != s["players"][1]), None)
        self.save()

    def _q(self, q, a=()):
        with self.lock:
            c = self.db.execute(q, a)
            cols = [d[0] for d in c.description or []]
            r = [dict(zip(cols, x)) for x in c.fetchall()]
            self.db.commit()
            return r

    def add_play(self, song, pid, res, level, mode, src):
        best = self._q("select max(score) m from plays where song=? and profile=? and v=?", (song["id"], pid, PUNTAJE))[0]["m"]
        self._q("insert into plays(t,song,title,artist,thumb,profile,score,acc,level,mode,src,extra,v) values(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (time.time(), song["id"], song["title"], song["artist"], song.get("thumb"), pid, res["score"], res["acc"], level, mode, src, json.dumps(res), PUNTAJE))
        p = self.profile(pid)
        gain = int(res["score"] // 20 * XP.get(level, 1)) + (50 if best is None else 0) + (100 if best is not None and res["score"] > best else 0)
        if p:
            p["xp"] = p.get("xp", 0) + gain
            self.save()
        return dict(record=best is None or res["score"] > best, prev=best, xp=gain)

    def carpeta(self, m):
        """Carpetas de canciones de la persona: crear, renombrar, borrar, agregar y quitar temas."""
        cs, a = self.s["carpetas"], m.get("a")
        c = next((x for x in cs if x["id"] == m.get("id")), None)
        if a == "nueva":
            c = dict(id=f"c{int(time.time() * 1000)}", name="Carpeta nueva", icon="📁", songs=[])
            cs.append(c)
        if not c:
            return None
        if m.get("name"):
            c["name"] = " ".join(str(m["name"]).split())[:32] or c["name"]
        if m.get("icon"):
            c["icon"] = str(m["icon"])[:16]
        if a == "borrar":
            cs.remove(c)
        v = m.get("v")
        if v:
            v = {k: v.get(k) for k in ("id", "title", "artist", "song", "thumb", "dur", "channel")}
            c["songs"] = [x for x in c["songs"] if x["id"] != v["id"]]
            if a != "quitar":
                c["songs"].insert(0, v)
        self.save()
        return c

    def ranking(self, song=None):
        w, a = ("where song=?", (song,)) if song else ("", ())
        return self._q(f"select profile, title, artist, thumb, song, max(score) score, acc, level, t, v from plays {w} group by profile, song, v order by v desc, score desc limit 80", a)

    def recent(self):
        return self._q("select song id, title, artist, thumb, max(t) t, max(case when v=? then score end) best, count(*) n from plays where substr(song,1,3)<>'ej_' group by song order by t desc limit 24", (PUNTAJE,))

    def stats(self, pid):
        """Todo lo de una persona. Los récords cuentan solo con las reglas de puntaje actuales."""
        ps = self._q("select title, artist, thumb, song, score, acc, level, t, v, extra from plays where profile=? order by t desc", (pid,))
        for p in ps:
            p["extra"] = json.loads(p["extra"] or "{}")
        ya = [p for p in ps if p["v"] == PUNTAJE]
        r = dict(n=len(ps), songs=len({p["song"] for p in ps}), best=max([p["score"] for p in ya], default=0),
                 avg=sum(p["score"] for p in ya) / len(ya) if ya else 0, acc=sum(p["acc"] for p in ya) / len(ya) if ya else 0, viejas=len(ps) - len(ya))
        can = {}
        for p in ps:
            x, e = can.setdefault(p["song"], dict(song=p["song"], title=p["title"], artist=p["artist"], thumb=p["thumb"], n=0, best=0, acc=0, racha=0, t=p["t"], notas=[0] * 5)), p["extra"]
            x["n"] += 1
            if p["v"] == PUNTAJE:
                x["best"], x["acc"], x["racha"] = max(x["best"], p["score"]), max(x["acc"], p["acc"]), max(x["racha"], e.get("racha", 0))
                x["notas"] = [a + b for a, b in zip(x["notas"], e.get("notas") or [0] * 5)]
        r["canciones"] = list(can.values())
        ar = {}
        for p in ps:
            if p["artist"]:
                ar[p["artist"]] = ar.get(p["artist"], 0) + 1
        r["artist"] = max(ar, key=ar.get) if ar else None
        r["records"] = self._q("""select count(*) n from (select song, max(score) m from plays where profile=? and v=? group by song) a
            where m > 0 and m >= (select max(score) from plays b where b.song=a.song and b.v=?)""", (pid, PUNTAJE, PUNTAJE))[0]["n"]
        ex = [p["extra"] for p in ya]
        r["perfect"], r["gold"] = (sum(x.get(k) or 0 for x in ex) for k in ("perfect", "gold"))
        r["combo"], r["racha"] = (max([x.get(k) or 0 for x in ex], default=0) for k in ("combo", "racha"))
        r["notas"] = [sum((x.get("notas") or [0] * 5)[i] for x in ex) for i in range(5)]
        r["niveles"] = {k: dict(n=sum(p["level"] == k for p in ya), ok=sum(p["level"] == k and bool(p["extra"].get("ok")) for p in ya)) for k in NIVELES}
        r["voz"] = voz.analizar(voz.sumar(x.get("hist") for x in ex[:40]))
        r["ultima"] = ex[0] if ex else None
        return r

    def offset(self, song, ms=None, lyr=None):
        r = self._q("select ms, lyr from offs where song=?", (song,))
        cur = r[0] if r else dict(ms=0, lyr=None)
        if ms is not None or lyr is not None:
            cur = dict(ms=cur["ms"] if ms is None else ms, lyr=cur["lyr"] if lyr is None else lyr)
            self._q("insert or replace into offs values(?,?,?)", (song, cur["ms"], cur["lyr"]))
        return cur


# ---- contraseña de USDB cifrada con la cuenta de Windows (DPAPI) -----------
class _Blob(ctypes.Structure):
    _fields_ = [("n", ctypes.c_uint32), ("p", ctypes.POINTER(ctypes.c_char))]


def _dp(data, enc):
    a = _Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    b = _Blob()
    f = ctypes.windll.crypt32.CryptProtectData if enc else ctypes.windll.crypt32.CryptUnprotectData
    if not f(ctypes.byref(a), None, None, None, None, 0, ctypes.byref(b)):
        raise OSError("DPAPI")
    r = ctypes.string_at(b.p, b.n)
    ctypes.windll.kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    ctypes.windll.kernel32.LocalFree(b.p)
    return r


def seal(t):
    if MOVIL:                              # Android: clave guardada en el almacén seguro del sistema
        return movil.guardar(t) if t else ""
    return base64.b64encode(_dp(t.encode(), True)).decode() if t and sys.platform == "win32" else ""


def unseal(t):
    try:
        if MOVIL:
            return movil.leer(t) if t else ""
        return _dp(base64.b64decode(t), False).decode() if t else ""
    except Exception:
        return ""
