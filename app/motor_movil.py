"""Motor de audio del celular: las mismas órdenes que engine.py, pero el sonido lo hace la biblioteca nativa."""
import ctypes as C
import json
import os
import threading
import time
import traceback

import numpy as np

from . import HERE, calibrar, movil
from .dsp import DEFAULTS, FS, PARAMS
from .engine import B, Engine
from .nativo import L, d, f

REFUERZO = 2.2      # la canción se nivela con mucho aire; en un celular tiene que sonar como YouTube. El limitador cuida los picos
PLANES = 6           # formas de abrir el micrófono que conoce motor.cpp
NOMBRE = dict(parlante="Parlante del celular", cable="Auriculares con cable", bt="Bluetooth")


class Lector:
    fill = B


class Motor(Engine):
    demo = False

    def __init__(self, pipe):                                # sin el del padre: no hay sounddevice
        self.pipe = pipe
        self.g = dict(song=.8, master=.9, vocal=0., rev_size=.5, rev_damp=.35, del_time=.28, del_fb=.3)
        self.p = {}
        self.offs = self.rt = 0.
        self.readers = [Lector(), None]
        self.v = [self]
        self.song = self.cal = self.crudo = None
        self.cfg = dict(margin=384)
        self.e, self.fr = np.zeros(15), np.zeros((256, 5))
        self.ruta = "parlante"
        self.despierto = True
        self.playing = False
        self.lista = {"in": [], "out": []}
        self.m, self.t_mic, self.ide = np.zeros(6), 0., 0
        self.vueltas, self.oye, self.bajito = 0, False, False
        self.f_plan = os.path.join(HERE, "datos", "microfono.txt")
        try:                                                 # la forma que anduvo la última vez en este celular
            self.plan = int(open(self.f_plan).read()) % PLANES
        except (OSError, ValueError):
            self.plan = 0
        if os.environ.get("KARAOKE_DEMO"):
            L.k_demo(1)

    def reset_aec(self):
        L.k_aec0()

    def aparato(self, que, nombre):
        """El que eligieron, si está enchufado. Si no, None: decide Android."""
        return next((x for x in self.lista[que] if x["name"] == nombre), None) if nombre else None

    def abrir(self):
        msg = C.create_string_buffer(200)
        movil.abrir_mic()
        self.lista = movil.aparatos()
        mic = (self.cfg.get("mics") or [None])[0] or {}
        e, s = self.aparato("in", mic.get("dev")), self.aparato("out", self.cfg.get("out"))
        self.ruta = s["ruta"] if s else movil.ruta()
        self.ide = e["id"] if e else 0
        r = L.k_abrir(int(self.cfg.get("margin", 384)), self.ide, s["id"] if s else 0, self.plan, msg)
        self.t_mic, self.vueltas, self.oye = time.time(), 0, False
        if msg.value:
            print("AUDIO:", msg.value.decode("utf8", "replace"), flush=True)
        av = []
        if not r & 2:
            av.append("No pude abrir la salida de audio.")
        self.tell(ev="devices", devices={"in": self.lista["in"], "out": self.lista["out"], "def_in": 0, "def_out": 0}, ruta=self.ruta,
                  used=[e["name"] if e else "Micrófono del celular", None], suena=s["name"] if s else NOMBRE.get(self.ruta), msgs=av)

    def vigila(self):
        """Hay celulares donde el micrófono abre bien y entrega silencio puro: se prueba otra forma de abrirlo hasta que se oiga algo."""
        if self.cal or not self.t_mic or not self.despierto:
            return
        L.k_mic(d(self.m))
        if self.oye:
            if self.m[1] > FS * 8 and time.time() - self.t_mic > 30:      # andaba y se calló (otra app se lo llevó): se reabre igual
                self.t_mic = time.time()
                self.pipe.b.put(dict(c="mic", plan=self.plan))
            return
        n, mudo, t = self.m[0], self.m[1], time.time() - self.t_mic
        if n > FS * .3 and mudo < FS * .05:
            self.oye = True
            print(f"MICRÓFONO: anda con la forma {self.plan} (aparato {self.m[3]:.0f}, {self.m[4]:.0f} Hz, {'AAudio' if self.m[5] else 'OpenSL'}, pico {self.m[2]:.4f})", flush=True)
            try:
                with open(self.f_plan, "w") as h:
                    h.write(str(self.plan))
            except OSError:
                pass
            return
        if t < 1.6 or self.vueltas > PLANES * 2:
            return
        self.vueltas += 1
        if self.vueltas > PLANES * 2:                        # dos vueltas enteras: no es la app
            por = movil.porque()
            print("MICRÓFONO: mudo con todas las formas.", por, flush=True)
            if not os.environ.get("KARAOKE_DEMO"):
                self.tell(ev="mudo", m=[0], fin=True, msg=por or "Android le da silencio a la app. Bajá los botones rápidos del celular y fijate que «Acceso al micrófono» esté prendido. Si está, reiniciá el celular.")
            return
        print(f"MICRÓFONO: mudo con la forma {self.plan} ({n:.0f} cuadros)", flush=True)
        self.t_mic = time.time() + 1
        self.pipe.b.put(dict(c="mic"))

    def mezcla(self):
        g = {**self.g, "song": self.g["song"] * REFUERZO}
        L.k_mezcla(d(np.array(list(g.values()))))

    def start_cal(self, m, full=False):
        sig, at, ch, _ = calibrar.senal(full)
        rec = np.zeros(len(sig), np.float32)
        movil.foco(True)
        self.cal = dict(m=0, sig=sig, at=at, ch=ch, x=rec, full=full)
        L.k_prueba(d(sig), len(sig), f(rec))

    def cmd(self, m):
        c = m["c"]
        if c == "open":
            self.cfg = m["cfg"]
            if self.despierto:
                self.abrir()
        elif c == "mic":
            if self.despierto:
                self.plan = m.get("plan", (self.plan + 1) % PLANES)
                L.k_entrada(self.ide, self.plan, C.create_string_buffer(200))
                self.t_mic = time.time()
        elif c == "reabrir":
            self.despierto = True
            self.abrir()
        elif c == "dormir":
            self.despierto = False
            L.k_play(0)
            L.k_prueba(None, 0, None)
            self.cal = None
            time.sleep(.05)
            L.k_cerrar()
            movil.foco(False)
        elif c == "voice":
            if m["m"] == 0:
                self.p = {**DEFAULTS, **m["p"]}
                L.k_voz(d(np.array([float(self.p[k]) for k in PARAMS])))
        elif c == "mix":
            self.g.update({k: float(v) for k, v in m["p"].items() if k in self.g})
            self.mezcla()
        elif c == "offs":
            if m["m"] == 0:
                self.offs = float(m["ms"])
                L.k_retardos(self.offs, self.rt)
        elif c == "rt":
            self.rt = float(m["ms"][0]) * FS / 1000
            L.k_retardos(self.offs, self.rt)
        elif c == "load":
            o = np.memmap(m["orig"], np.float32, "r").reshape(-1, 2)
            i = np.memmap(m["inst"], np.float32, "r").reshape(-1, 2) if m.get("inst") else o
            n = min(len(o), len(i))
            vieja = self.song
            L.k_cancion(f(o), f(i), n, float(m.get("gain", 1)), int(bool(m.get("keep"))))
            time.sleep(.3)                                   # el audio suelta la anterior antes de cerrarla
            self.song = (o, i)
            del vieja
            self.tell(ev="loaded", dur=n / FS)
        elif c == "targets":
            t = np.ascontiguousarray(m["t"][0], np.float64)
            L.k_notas(d(t), len(t))
        elif c == "play":
            movil.foco(True)
            L.k_play(1)
            if not self.bajito and movil.volumen() < .45:
                self.bajito = True
                self.tell(ev="mudo", m=[0], fin=False, msg="El volumen del celular está bajo. Subilo con los botones del costado.")
        elif c == "pause":
            L.k_play(0)
        elif c == "seek":
            L.k_ir(float(m["t"]))
        elif c == "stop":
            L.k_play(0)
            L.k_grabar(None)
            L.k_cancion(None, None, 0, 1., 0)
            L.k_notas(d(np.full(1, -1.)), 1)
            time.sleep(.3)
            self.song = None
            movil.foco(False)
        elif c == "rec":
            self.crudo = os.path.join(os.path.dirname(m["en"]), "datos", "crudo.tmp") if m["on"] else None
            L.k_grabar(os.fsencode(self.crudo) if self.crudo else None)
        elif c == "save":
            L.k_grabar(None)
            ok, path = False, m["path"]
            if self.crudo:
                p, g, msg = self.p, self.g, C.create_string_buffer(200)
                ok = bool(L.k_mezclar(os.fsencode(self.crudo), os.fsencode(path), d(np.array(
                    [g["rev_size"], g["rev_damp"], g["del_time"], g["del_fb"], p["pan"], p["reverb"], p["delay"], 1, 1, 0, 1], np.float64)), msg))
                if msg.value:
                    print("GRABACIÓN:", msg.value.decode("utf8", "replace"), flush=True)
                if ok and m.get("capas"):                    # las partes quedan, para poder cambiar los volúmenes después
                    os.replace(self.crudo, os.path.join(m["capas"], "crudo.tmp"))
                    with open(os.path.join(m["capas"], "receta.json"), "w") as h:
                        json.dump([g["rev_size"], g["rev_damp"], g["del_time"], g["del_fb"], p["pan"], p["reverb"], p["delay"]], h)
                elif os.path.exists(self.crudo):
                    os.remove(self.crudo)
                if not ok and os.path.exists(path):
                    os.remove(path)
                self.crudo = None
            self.tell(ev="saved", path=path, ok=ok)
        elif c == "mezcla":
            threading.Thread(target=self.remezcla, args=(m,), daemon=True).start()
        elif c == "calx":
            L.k_prueba(None, 0, None)
            self.cal = None
        elif c == "cal":
            self.start_cal(0, bool(m.get("full")))
        elif c == "quit":
            L.k_cerrar()

    def remezcla(self, m):
        """La misma grabación con otros volúmenes, desde las partes que quedaron guardadas."""
        ok, tmp, v = False, m["path"] + ".tmp", m["vol"]
        try:
            with open(os.path.join(os.path.dirname(m["crudo"]), "receta.json")) as h:
                g = json.load(h)
            msg = C.create_string_buffer(200)
            ok = bool(L.k_mezclar(os.fsencode(m["crudo"]), os.fsencode(tmp), d(np.array(g + [v["musica"], v["instrumental"], v["cantante"], v["voz"]], np.float64)), msg))
            if msg.value:
                print("MEZCLA:", msg.value.decode("utf8", "replace"), flush=True)
            if ok:
                os.replace(tmp, m["path"])
        except Exception:
            ok = False
            traceback.print_exc()
        if not ok and os.path.exists(tmp):
            os.remove(tmp)
        self.tell(ev="mezclada", ok=ok)

    def telemetry(self):
        roto = 0
        while True:
            time.sleep(.016)
            try:
                n = L.k_estado(d(self.e), d(self.fr), len(self.fr))
                e = self.e
                c = self.cal
                self.vigila()
                if c and not L.k_probando():
                    self.cal = None
                    self.readers[0].fill = float(e[14])
                    c["rec"] = [c["x"].astype(np.float64)]
                    threading.Thread(target=self.cierra_cal, args=(c,), daemon=True).start()
                self.tell(ev="t", pos=float(e[0]), play=bool(e[1]), fr=[(0, *map(float, x)) for x in self.fr[:n]],
                          lv=[[float(x) for x in e[2:6]], [0, -120, 0, 0]], pk=float(e[6]), xr=int(e[7]), load=float(e[8]),
                          lat=[round(float(e[9]) / FS * 1000, 1), None], un=[int(e[10]), 0], **({"end": True} if e[11] else {}))
                if e[12] and self.despierto and time.time() - roto > 1.5:      # Android cortó el audio (cambio de auriculares)
                    roto = time.time()
                    self.pipe.b.put(dict(c="reabrir"))
            except Exception:
                traceback.print_exc()
                time.sleep(1)

    def cierra_cal(self, c):
        rt, self.rt = self.rt, [0.]                          # finish_cal() anota el retardo en una lista
        self.finish_cal(c)
        self.rt = self.rt[0] or rt
        L.k_retardos(self.offs, self.rt)


def main(pipe):
    e = Motor(pipe)
    e.tell(ev="ready", defaults=DEFAULTS)
    threading.Thread(target=e.telemetry, daemon=True).start()
    while True:
        try:
            e.cmd(pipe.recv())
        except Exception:
            e.tell(ev="error", msg=traceback.format_exc())
