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
HILOS = min(4, max(2, (os.cpu_count() or 4) // 2))      # para limpiar la voz: el resto queda para la app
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
        self.e, self.fr = np.zeros(15), np.zeros((256, 19))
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
            toma, self.crudo = self.crudo, None
            threading.Thread(target=self.arma, args=(m, toma, self.receta(), np.array(self.v_p(), np.float64)), daemon=True).start()
        elif c == "mezcla":
            threading.Thread(target=self.remezcla, args=(m,), daemon=True).start()
        elif c == "calx":
            L.k_prueba(None, 0, None)
            self.cal = None
        elif c == "cal":
            self.start_cal(0, bool(m.get("full")))
        elif c == "quit":
            L.k_cerrar()

    def receta(self):
        p, g = self.p, self.g
        return [g["rev_size"], g["rev_damp"], g["del_time"], g["del_fb"], p["pan"], p["reverb"], p["delay"]]

    def v_p(self):
        return [float(self.p.get(k, DEFAULTS[k])) for k in PARAMS]

    def nativa(self, que, f, *a):
        msg = C.create_string_buffer(200)
        t = time.time()
        ok = bool(f(*a, msg))
        print(f"{que}: {'bien' if ok else 'mal'} en {time.time() - t:.1f} s", msg.value.decode("utf8", "replace"), flush=True)
        return ok

    def arma(self, m, toma, receta, pv):
        """Con la canción terminada, y sin frenar lo que sigue: limpia la voz, separa las partes y arma la grabación."""
        ok, path, d0 = False, m["path"], m["capas"]
        try:
            if toma and os.path.exists(toma):
                mia, partes = os.path.join(d0, "toma.tmp"), os.path.join(d0, "partes.pcm")
                os.replace(toma, mia)                        # la próxima canción graba en su propio archivo
                ok = self.nativa("PARTES", L.k_armar, os.fsencode(mia), os.fsencode(partes), d(np.array(receta, np.float64)), d(pv), 0, HILOS)
                os.remove(mia)
                ok = ok and self.nativa("GRABACIÓN", L.k_mezclar, os.fsencode(partes), os.fsencode(path), d(np.array([1., 1., 0., 1.])))
                if not ok:
                    for x in (partes, path):
                        if os.path.exists(x):
                            os.remove(x)
        except Exception:
            ok = False
            traceback.print_exc()
        self.tell(ev="saved", path=path, ok=ok)

    def remezcla(self, m):
        """La misma grabación con otros volúmenes, desde las partes que quedaron guardadas. Sin «path», solo las deja listas."""
        ok, v = False, m.get("vol")
        try:
            partes = m["partes"]
            ok = os.path.exists(partes)
            crudo = os.path.join(os.path.dirname(partes), "crudo.tmp")
            if not ok and os.path.exists(crudo):             # grabada con una versión anterior
                with open(os.path.join(os.path.dirname(partes), "receta.json")) as h:
                    g = json.load(h)
                ok = self.nativa("PARTES", L.k_armar, os.fsencode(crudo), os.fsencode(partes + ".x"), d(np.array(g, np.float64)), d(np.array(self.v_p(), np.float64)), 1, HILOS)
                if ok:
                    os.replace(partes + ".x", partes)
                    os.remove(crudo)
            if ok and m.get("path"):
                tmp = m["path"] + ".tmp"
                ok = self.nativa("MEZCLA", L.k_mezclar, os.fsencode(partes), os.fsencode(tmp), d(np.array([v["musica"], v["instrumental"], v["cantante"], v["voz"]], np.float64)))
                if ok:
                    os.replace(tmp, m["path"])
                elif os.path.exists(tmp):
                    os.remove(tmp)
        except Exception:
            ok = False
            traceback.print_exc()
        self.tell(ev="mezclada", ok=ok)

    def vigilar(self):
        """Cada celular tarda distinto en devolver el sonido y lo que informa Android no alcanza: se mide con la música que está
        sonando. Sin esto el puntaje llega corrido y el anti-eco pierde tiempo buscando."""
        n, C, u, hasta = 1 << 17, None, None, 0
        R, X, h = np.zeros(n, np.float32), np.zeros(n, np.float32), np.hanning(n)
        while True:
            time.sleep(1)
            try:
                if not (self.e[1] and self.e[13]) or self.cal or self.p.get("aec", 0) <= 0 or os.environ.get("KARAOKE_DEMO"):
                    C, u, hasta = None, None, time.time() + 3            # hace falta un tramo entero de música seguida
                    continue
                if time.time() < hasta or not L.k_tramo(f(R), f(X), n):
                    continue
                if (R * R).mean() < 1e-7 or (X * X).mean() < 1e-11:
                    continue
                C, q = self.demora(R * h, X * h, C)
                if q is not None and u is not None and abs(q - u) < 40 and abs(q - self.e[9]) > 480 and 0 < q - self.e[14] < FS * .6:
                    self.rt = float(q - self.e[14])
                    L.k_retardos(self.offs, self.rt)
                    self.tell(ev="rt", m=0, ms=self.rt / FS * 1000, ruta=self.ruta)
                    print(f"RETARDO: {q / FS * 1000:.0f} ms medidos con la música", flush=True)
                    C, u, hasta = None, None, time.time() + 6
                    continue
                u = q
            except Exception:
                traceback.print_exc()

    def graba(self, d):
        """Solo en pruebas: con el archivo «pide» en la carpeta, guarda lo que sale y lo que entra."""
        n, fin, g = 1 << 17, 0, None
        R, X, Z = (np.zeros(n, np.float32) for _ in range(3))
        while True:
            time.sleep(1)
            if not os.path.exists(os.path.join(d, "pide")):
                g, fin = g and g.close(), 0
                continue
            print(f"COLCHON {self.e[14]:.0f} faltantes {self.e[10]:.0f} cortes {self.e[7]:.0f} retardo {self.e[9]:.0f} rt {self.rt:.0f}", flush=True)
            a = L.k_tramo(f(R), f(X), n)
            if a:
                k = max(0, fin - a) if fin else 0
                g = g or open(os.path.join(d, "eco.f32"), "wb")
                L.k_canal(f(Z), C.c_int64(a), n)
                g.write(np.stack([R[k:] - Z[k:], Z[k:], X[k:]], 1).tobytes())
                g.flush()
                fin = a + n

    def telemetry(self):
        roto = 0
        while True:
            time.sleep(.016 if self.e[1] or self.cal else .045)          # en los menús alcanza con 20 por segundo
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
                self.tell(ev="t", pos=float(e[0]), play=bool(e[1]), fr=[(0, *map(float, x[:5]), [round(float(y), 3) for y in x[6:]], None if x[5] > 900 else round(float(x[5]), 1)) for x in self.fr[:n]],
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
    threading.Thread(target=e.vigilar, daemon=True).start()
    if os.environ.get("KARAOKE_REGISTRO"):
        threading.Thread(target=e.graba, args=(os.environ["KARAOKE_REGISTRO"],), daemon=True).start()
    while True:
        try:
            e.cmd(pipe.recv())
        except Exception:
            e.tell(ev="error", msg=traceback.format_exc())
