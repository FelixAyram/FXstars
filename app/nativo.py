"""Motor en C++ del celular (android/app/src/main/cpp): reemplaza a numba, a sounddevice y a ffmpeg."""
import ctypes as C
import os

import numpy as np

L = C.CDLL(os.environ.get("KARAOKE_MOTOR", "libmotor.so"))
D, F, I = C.POINTER(C.c_double), C.POINTER(C.c_float), C.POINTER(C.c_int64)
d = lambda a: a.ctypes.data_as(D)
f = lambda a: a.ctypes.data_as(F)
U8, I32 = C.POINTER(C.c_uint8), C.POINTER(C.c_int32)
L.k_estira.restype = C.c_double
for n, *a in (("k_abrir", C.c_int, C.c_int, C.c_int, C.c_int, C.c_char_p), ("k_entrada", C.c_int, C.c_int, C.c_char_p), ("k_mic", D), ("k_cerrar",), ("k_voz", D), ("k_mezcla", D), ("k_retardos", C.c_double, C.c_double),
              ("k_cancion", F, F, C.c_int64, C.c_double, C.c_int), ("k_notas", D, C.c_int64), ("k_play", C.c_int), ("k_ir", C.c_double),
              ("k_demo", C.c_int), ("k_aec0",), ("k_grabar", C.c_char_p), ("k_mezclar", C.c_char_p, C.c_char_p, D, C.c_char_p),
              ("k_armar", C.c_char_p, C.c_char_p, D, D, C.c_int, C.c_int, C.c_char_p),
              ("k_prueba", D, C.c_int64, F), ("k_probando",), ("k_tramo", F, F, C.c_int), ("k_estado", D, D, C.c_int), ("k_yin", D, C.c_double, D, D),
              ("k_saliencia", D, C.c_int, C.c_int, C.c_double, D), ("k_viterbi", D, C.c_int, C.c_int, C.c_double, I),
              ("k_tono", F, C.c_int64, C.c_double, F), ("k_decodificar", C.c_char_p, C.c_char_p, C.c_char_p, C.c_char_p),
              ("k_melodia", F, C.c_int64, U8, C.c_int, I32, C.c_int, F, F, F), ("k_eses", F, C.c_int64, C.c_int, D, D), ("k_instrumental", F, C.c_int64, F, C.c_int),
              ("k_alinea", I, I, D, D, C.c_int, C.c_int, I), ("k_silabas", D, I32, D, D, D, U8, C.c_int, C.c_int, C.c_int, *[C.c_double] * 5),
              ("k_estira", D, D, C.POINTER(C.c_int8), F, D, C.c_int, C.c_int, *[C.c_double] * 8, I32), ("k_repetir", D, D, C.c_int64, D)):
    getattr(L, n).argtypes = a


def yin(h, thr):
    a, b = C.c_double(), C.c_double()
    h = np.ascontiguousarray(h, np.float64)
    L.k_yin(d(h), thr, C.byref(a), C.byref(b))
    return a.value, b.value


def saliencia(mag, out, hz):
    mag = np.ascontiguousarray(mag, np.float64)
    L.k_saliencia(d(mag), *mag.shape, hz, d(out))


def viterbi(S, jump):
    S = np.ascontiguousarray(S, np.float64)
    p = np.zeros(len(S), np.int64)
    L.k_viterbi(d(S), *S.shape, jump, p.ctypes.data_as(I))
    return p


def melodia(x16, mask, EB):
    """(S, vocal, BA) de analysis.melody()"""
    x = np.ascontiguousarray(x16, np.float32)
    nf = max(1, len(x) // 320)
    S, v, BA = np.zeros((nf, 240), np.float32), np.zeros(nf, np.float32), np.zeros((nf, len(EB) - 1), np.float32)
    m = None if mask is None else np.ascontiguousarray(mask, np.uint8)
    EB = np.ascontiguousarray(EB, np.int32)
    L.k_melodia(f(x), len(x), None if m is None else m.ctypes.data_as(U8), int(m is not None and (m == 0).sum() > 300), EB.ctypes.data_as(I32), len(EB), f(S), f(v), f(BA))
    return S, v, BA


def eses(a48, n):
    x, c, m = np.ascontiguousarray(a48, np.float32), np.zeros(n), np.zeros((n + 9) // 10)
    L.k_eses(f(x), len(x), n, d(c), d(m))
    return c, m


def instrumental(x, out, hilos=3):
    L.k_instrumental(f(x), len(x), f(out), hilos)


def alinea(a, b, ta, tb):
    r = np.zeros((min(len(a), len(b)) + 1, 2), np.int64)
    n = L.k_alinea(a.ctypes.data_as(I), b.ctypes.data_as(I), d(ta), d(tb), len(a), len(b), r.ctypes.data_as(I))
    return r[:n].tolist()


def silabas(D_, B, gan, cv, dur, ispal, h, d0, w_gap, w_voz, w_pal):
    gan, cv, dur, ispal = *(np.ascontiguousarray(v, np.float64) for v in (gan, cv, dur)), np.ascontiguousarray(ispal, np.uint8)
    L.k_silabas(d(D_), B.ctypes.data_as(I32), d(gan), d(cv), d(dur), ispal.ctypes.data_as(U8), D_.shape[0], D_.shape[1] - 1, len(dur), h, d0, w_gap, w_voz, w_pal)


def estira(g, sung, nl, on, cv, h, *o):
    g, sung, cv = (np.ascontiguousarray(v, np.float64) for v in (g, sung, cv))
    r = np.zeros(len(g), np.int32)
    b = L.k_estira(d(g), d(sung), nl.ctypes.data_as(C.POINTER(C.c_int8)), f(on), d(cv), len(g), len(on), h, *o, r.ctypes.data_as(I32))
    return b, r


def repetir(p, x, B):
    """Por cada bloque: (midió, nivel, nota, claridad)."""
    x, n = np.ascontiguousarray(x, np.float64), max(0, -(-(len(x) - B) // B))
    o = np.zeros((n, 4))
    L.k_repetir(d(np.ascontiguousarray(p, np.float64)), d(x), n, d(o))
    return o


def tono(x, semis):
    x = np.ascontiguousarray(x, np.float32)
    y = np.zeros_like(x)
    L.k_tono(f(x), len(x), semis, f(y))
    return y


def decodificar(src, dst48, dst16):
    m = C.create_string_buffer(200)
    if not L.k_decodificar(os.fsencode(src), os.fsencode(dst48), os.fsencode(dst16) if dst16 else None, m):
        for x in (dst48, dst16):
            if x and os.path.exists(x):
                os.remove(x)
        raise RuntimeError("No pude leer el audio: " + m.value.decode("utf8", "replace"))
