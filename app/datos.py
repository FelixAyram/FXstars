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


CELULAR = ("wo mic", "droidcam", "iriun", "ivcam", "audiorelay")      # el celular como micrófono: manda por wifi y pierde pedacitos
VOZ_CELU = dict(denoise=.1, gate_db=-52.0, eq_low=0.0, eq_mid=1.0, eq_high=1.5, deess=.3, comp_ratio=2.5, hpf=90.0, agc=.8, aec_supp=.7)


def celular(nombre):
    return any(x in (nombre or "").lower() for x in CELULAR)


def suaviza(p):
    """El teléfono ya limpia y comprime la voz: hacerlo otra vez la deja metálica y se come sílabas."""
    p = dict(p)
    p["denoise"] = min(p.get("denoise", .1), .2)
    p["gate_db"] = min(p.get("gate_db", -52.0), -46.0)
    for k, t in (("eq_low", 2), ("eq_mid", 2), ("eq_high", 2)):
        p[k] = max(-3.0, min(float(t), p.get(k, 0.0)))
    p["comp_ratio"] = min(p.get("comp_ratio", 2.5), 2.8)
    p["agc"] = min(p.get("agc", .8), .8)
    return p


def base_settings():
    return dict(profiles=[dict(id="p1", name="Jugador 1", color=COLORS[0], icon="🎤", xp=0),
                          dict(id="p2", name="Jugador 2", color=COLORS[1], icon="🎧", xp=0)],
                players=["p1", None], out=None, mics=[dict(MIC, on=True), dict(MIC, on=False)],
                mode="auriculares", exclusive=False, margin=384, rt=[0, 0], voice=[{}, {}],
                mix=dict(song=.8, master=.9, vocal=.15, rev_size=.5, rev_damp=.35, del_time=.28, del_fb=.3),
                offs=[0, 0], level="normal", duet="duelo", quality=720, dim=.3, bleed=True, folders=[],
                favs=[], usdb_user="", usdb_pw="", yt="", auto=True, cache_gb=4, record=True, recmus=.75, first=True, spkvoz=False, skip=True, calib=[None, None],
                turnos=False, grupo=[], saltar=False, corte=True, fx=.7, musica=.35, botones=.6, intro=True, estilo="pradera", pastel=True, margen=[-9, -9], carpetas=[],
                modo="cantar", inst="ukelele", texto=1.15, vozmia=True, latino=False, nombres=True, partir=False, competi=False, parlante=[None, None],
                rival="", album=[], cuarta=True, vozmeme=True, tema="claro",
                vercanto="todo", compas=True, pregunta=True, oido={}, buscado={},
                sal=dict(auriculares=None, parlantes=None), guia=dict(on=False, voz=.9, musica=.3, yo=0, ms=0),
                linea=dict(on=False, dev=None, chan=0, vol=0))      # guitarra enchufada por cable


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
            yo = next((p for p in self.s["players"] if p), self.s["profiles"][0]["id"])
            for x in self.s["favs"] + self.s["carpetas"]:        # antes eran de todos: quedan para quien venía cantando
                x.setdefault("p", yo)
            if not isinstance(self.s["rt"], list):
                self.s["rt"] = [0, 0]
            self.s["rt"] = [x if -5 < x < 1000 else 0 for x in self.s["rt"]]      # un retardo imposible corría la voz casi un segundo
            for i, m in enumerate(self.s["mics"]):               # una sola vez: el celular ya procesa la voz, no hay que hacerlo de nuevo
                if celular(m.get("dev")) and not self.s["voice"][i].get("celu"):
                    self.s["voice"][i].update(VOZ_CELU, celu=1)
            for i, c in enumerate(self.s["calib"]):  # calibrado con el micrófono dormido: midió silencio puro y abrió todo
                if c and (c.get("snr") or 0) > 85:
                    self.s["voice"][i].update(gain=3.0, gate_db=-46.0, denoise=.2, eq_low=0.0, eq_mid=1.0, eq_high=2.0, hpf=90.0, aec_supp=.4)
                    self.s["calib"][i] = None
            if MOVIL and not d.get("vozalta"):       # una sola vez: la voz del cantante casi no se oía en el parlante del celular
                if self.s["mix"]["vocal"] == .15:
                    self.s["mix"]["vocal"] = .4
                self.s["vozalta"] = True
        except FileNotFoundError:
            if MOVIL:
                self.s["mix"]["vocal"], self.s["vozalta"] = .4, True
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
            for i in range(6):                  # un antivirus puede tener el archivo tomado un instante
                try:
                    os.replace(t, self.f)
                    break
                except OSError as e:
                    if i == 5:
                        print("no pude guardar los ajustes:", repr(e), flush=True)
                    time.sleep(.05)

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
        if re.fullmatch(r"[a-z]{2,12}", str(m.get("mascota"))):
            p["mascota"] = m["mascota"]
        if isinstance(m.get("ava"), dict):               # solo letras, números y colores: después se dibuja
            p["ava"] = {k: str(v) for k, v in list(m["ava"].items())[:14] if re.fullmatch(r"[a-z]{2,10}", str(k)) and re.fullmatch(r"[a-zA-Z0-9#,]{0,80}", str(v))}
        if m.get("cara") in ("avatar", "icono"):
            p["cara"] = m["cara"]
        if "efecto" in m:
            p["efecto"] = str(m["efecto"])[:24]
        self.save()

    def tocado(self, m):
        """Un tema tocado con ukelele o guitarra: queda el mejor de cada uno y cómo sale cada acorde."""
        p, k = self.profile(m.get("p")), m.get("inst")
        if not p or k not in ("ukelele", "guitarra"):
            return
        d = p.setdefault("toca", {}).setdefault(k, dict(n=0, temas={}, ac={}))
        pc, niv = max(0, min(100, int(m.get("pc", 0)))), max(0, min(3, int(m.get("niv", 0))))
        pts = round(pc * (1, 1.3, 1.7, 2.2)[niv])
        d["n"] += 1
        s = str(m.get("id"))[:40]
        if pts >= d["temas"].get(s, {}).get("pts", -1):
            d["temas"][s] = dict(t=str(m.get("t", ""))[:80], a=str(m.get("a", ""))[:80], pc=pc, niv=niv, pts=pts, ts=int(time.time()))
        if len(d["temas"]) > 150:
            del d["temas"][min(d["temas"], key=lambda x: d["temas"][x]["pts"])]
        for a in (m.get("ac") or [])[:24]:
            q = d["ac"].setdefault(f"{int(a[0]) % 12}|{str(a[1])[:5]}", [0, 0])
            q[0], q[1] = q[0] * .8 + max(0, float(a[2])), q[1] * .8 + max(0, min(float(a[2]), float(a[3])))      # pesa más lo último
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
        for k in ("favs", "carpetas"):
            s[k] = [x for x in s[k] if x.get("p") != pid]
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

    def liga(self, pid, score, dif, ok=False, deja=False):
        """Rango competitivo: 100 puntos por escalón, 300 por liga. Se compara el puntaje con el que se espera de ese rango."""
        p = self.profile(pid)
        if not p:
            return None
        g = p.setdefault("liga", dict(p=0, max=0, n=0, g=0, h=None))
        a = g["p"]
        x = score / (1.15 - .3 * dif)                        # un tema bravo vale más
        if deja:
            d = -20
        else:
            d = max(-35, min(45, (x - 3200 - 2.4 * a) / 1000 * 22))
            if g["n"] < 5:                                   # las primeras ubican rápido
                d = d * 1.6 if d > 0 else d * .6
            d = int(round(d)) or (1 if ok else -1)
            hab = max(0, min(100, x / 90))
            g["h"] = round(hab if g["h"] is None else g["h"] + (hab - g["h"]) / min(10, g["n"] + 1), 1)
        g["p"] = max(0, a + d)
        g["max"], g["n"], g["g"] = max(g["max"], g["p"]), g["n"] + 1, g["g"] + (g["p"] > a)
        self.save()
        return dict(antes=a, p=g["p"], d=g["p"] - a if g["p"] == 0 else d, n=g["n"])

    def carpeta(self, m):
        """Carpetas de canciones, cada una de un perfil: crear, renombrar, borrar, agregar y quitar temas."""
        cs, a = self.s["carpetas"], m.get("a")
        c = next((x for x in cs if x["id"] == m.get("id")), None)
        if a == "nueva":
            c = dict(id=f"c{int(time.time() * 1000)}", name="Carpeta nueva", icon="📁", songs=[], p=m["p"] if self.profile(m.get("p")) else self.s["profiles"][0]["id"])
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

    def meta(self, pid, level, dif):
        """Puntos para aprobar, a medida: parte del nivel, mira lo difícil que es el tema y cómo viene cantando la persona."""
        aj = lambda x: 1.15 - .3 * x                         # tema tranquilo pide más, tema bravo pide menos
        base = LEVELS.get(level, LEVELS["normal"])[3]
        m, n, prom = base * aj(dif), 0, None
        if pid:
            ps = self._q("select score, extra from plays where profile=? and level=? and v=? and substr(song,1,3)<>'ej_' order by t desc limit 14", (pid, level, PUNTAJE))
            v = []
            for p in ps:
                e = json.loads(p["extra"] or "{}")
                if e.get("sang", 100) >= 40:                 # las abandonadas no cuentan
                    v.append(p["score"] * aj(dif) / aj(e.get("dif", .5)))
            v = sorted(v[:10])
            n = len(v)
            if n:
                prom = v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2
                w = min(.85, n / (n + 3))
                m = (1 - w) * m + w * prom * .96
        m = int(round(max(base * .5, min(base * 1.6, 8500, m)) / 50) * 50)
        tema = "tranquilo" if dif < .33 else "intermedio" if dif < .62 else "bravo"
        txt = f"Sale de {'tu última canción' if n == 1 else f'tus últimas {n} canciones'} en este nivel y de que el tema es {tema}." if n else f"Sale del nivel y de que el tema es {tema}. Cuando cantes más, se ajusta a vos."
        return dict(pasa=m, dif=round(dif, 2), tema=tema, n=n, prom=prom and int(prom), texto=txt)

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
