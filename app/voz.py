"""Qué voz tenés y cómo cantás, a partir de lo que cantaste. Son cuentas sobre las notas medidas, sin IA."""
NOTAS = ["Do", "Do♯", "Re", "Re♯", "Mi", "Fa", "Fa♯", "Sol", "Sol♯", "La", "La♯", "Si"]
# nombre, hasta qué nota media (midi), qué voces del catálogo le quedan cómodas, descripción
TIPOS = [("Bajo", 46.5, "gm", "Voz muy grave y profunda, de las menos comunes."),
         ("Barítono", 52, "gm", "Voz grave y cálida, la más común entre voces graves."),
         ("Tenor", 56.5, "mg", "Voz media con brillo: llegás a los agudos del pop y el rock."),
         ("Contralto", 60.5, "mg", "La más grave de las voces agudas: oscura, con mucho cuerpo. Es poco común."),
         ("Mezzosoprano", 64.5, "am", "Entre la contralto y la soprano: cálida abajo y flexible arriba."),
         ("Soprano", 200, "am", "Voz aguda y brillante, para baladas y finales altos.")]

# extensión de referencia de cada voz (midi; Do4 = do central) y a qué cuerda del coro va
EXT = [("Bajo", 40, 64, "bajos"), ("Barítono", 43, 67, "bajos"), ("Tenor", 48, 72, "tenores"),
       ("Contralto", 53, 77, "contraltos"), ("Mezzosoprano", 57, 81, "contraltos"), ("Soprano", 60, 84, "sopranos")]


def detalle(i, lo, hi, med, h):
    """Lo que se puede decir de más sin inventar: voz vecina, variante por altura, cuerda de coro y en qué zona canta."""
    d = dict(tabla=[dict(n=n, a=a, b=b, na=nota(a), nb=nota(b)) for n, a, b, _ in EXT], cuerda=EXT[i][3])
    for j, borde in ((i - 1, TIPOS[i - 1][1] if i else None), (i + 1, TIPOS[i][1])):
        if borde is not None and 0 <= j < len(TIPOS) and abs(med - borde) <= 1.5:
            d["cerca"] = TIPOS[j][0]
    n = TIPOS[i][0]
    if {n, d.get("cerca")} == {"Bajo", "Barítono"}:
        d["sub"] = ("Bajo-barítono", "Está a mitad de camino: tiene graves de bajo y se mueve como un barítono.")
    elif n == "Barítono" and hi >= 67:
        d["sub"] = ("Barítono brillante", "Un barítono que sube hasta la zona del tenor. Así clasifican a Gardel en el Centro de Estudios Gardelianos.")
    elif n == "Tenor" and hi >= 71:
        d["sub"] = ("Tenor ligero", "Un tenor cómodo bien arriba.")
    elif n == "Soprano" and hi >= 83:
        d["sub"] = ("Soprano ligera", "Una soprano cómoda en lo más agudo.")
    a, b = EXT[i][1], EXT[i][2]
    tot = sum(v[0] for v in h.values())
    z = [0.0, 0.0, 0.0]
    for k, v in h.items():
        z[0 if k < a + 8 else 1 if k <= b - 8 else 2] += v[0]
    d["zonas"] = [round(100 * x / tot) for x in z]
    d["octavas"] = round((hi - lo) / 12, 1)
    return d


def nota(m):
    m = int(round(m))
    return f"{NOTAS[m % 12]}{m // 12 - 1}"


def sumar(hs):
    r = {}
    for h in hs:
        for k, (a, b) in (h or {}).items():
            x = r.setdefault(int(k), [0.0, 0.0])
            x[0] += a
            x[1] += b
    return r


def _pct(h, q):
    tot, ac = sum(v[0] for v in h.values()), 0.0
    for k in sorted(h):
        ac += h[k][0]
        if ac >= q * tot:
            return k
    return max(h)


def analizar(h):
    """h: {semitono: [segundos, segundos afinados]}. None si todavía cantó poco."""
    h = {int(k): v for k, v in h.items()}
    tot = sum(v[0] for v in h.values())
    if tot < 20:
        return None
    lo, hi, med = _pct(h, .04), _pct(h, .96), _pct(h, .5)
    i = next(i for i, t in enumerate(TIPOS) if med < t[1])
    # la zona cómoda: cinco semitonos seguidos donde más acierta, con tiempo suficiente para creerle
    z = []
    for a in range(lo, max(lo, hi - 4) + 1):
        s, b = (sum(h.get(k, (0, 0))[j] for k in range(a, a + 5)) for j in (0, 1))
        if s > max(6, .1 * tot):
            z.append((b / s, a, s))
    mejor = max(z, default=None)
    peor = min(z, default=None)
    d = dict(tipo=TIPOS[i][0], texto=TIPOS[i][3], voces=TIPOS[i][2], lo=lo, hi=hi, med=med, grave=nota(lo), aguda=nota(hi), seg=round(tot),
             seguro=min(100, round(100 * tot / 240)), hist={str(k): [round(x, 1) for x in v] for k, v in sorted(h.items())})
    d.update(detalle(i, lo, hi, med, h))
    if mejor:
        d["mejor"] = dict(a=nota(mejor[1]), b=nota(mejor[1] + 4), n=mejor[1], pct=round(mejor[0] * 100))
        if peor[1] != mejor[1] and mejor[0] - peor[0] > .12:
            d["peor"] = dict(a=nota(peor[1]), b=nota(peor[1] + 4), n=peor[1], pct=round(peor[0] * 100))
    return d


def tono_ideal(notas, v):
    """Cuántos semitonos conviene mover el tema para que caiga en la zona cómoda (sin contar la octava)."""
    if not notas or not v or not v.get("mejor"):
        return 0
    tot = sum(b - a for a, b, _ in notas)
    c = sum((b - a) * p for a, b, p in notas) / tot
    d = (v["mejor"]["n"] + 2 - c + 6) % 12 - 6
    return int(round(d)) if 1.5 < abs(d) <= 5 else 0


def consejos(r, v, notas=()):
    """De a uno por problema, del más importante al menos. r: resultado de la canción; v: análisis de la voz."""
    c = []
    s, t = r.get("sesgo"), r.get("temblor")
    if r["sang"] >= 60 and r.get("ritmo") is not None and r["ritmo"] < 50:
        c.append(("🎤", "En el rap, lo que dijiste no coincidió con el disco: puede ser la letra o que ibas corrido. Practicalo con la voz original más alta."))
    if r["sang"] < 60:
        c.append(("🙊", f"Cantaste el {r['sang']} % de las notas. Animate a cantar todo, aunque salga feo: el que no canta no suma."))
    if s is not None and s <= -15:
        c.append(("🪂", f"Cantás un poquito por debajo de la nota ({-s} centésimas). Truco: sonreí al cantar, tomá más aire y pensá la nota desde arriba."))
    elif s is not None and s >= 15:
        c.append(("🚀", f"Cantás un poquito por arriba de la nota ({s} centésimas). Aflojá la garganta y bajá la fuerza: no hace falta empujar."))
    if t is not None and t > 45:
        c.append(("🌊", "La voz se te mueve mucho en cada nota. Practicá «Notas largas» en Calentar motores: aire parejo, como soplando una vela sin apagarla."))
    elif t is not None and t < 25 and r["acc"] > 55 and r["score"] > 4000:
        c.append(("🗿", "Sostenés las notas muy firmes. Eso es lo más difícil de aprender y ya lo tenés."))
    k = tono_ideal(notas, v)
    if k:
        c.append(("🎚️", f"Este tema te quedaría más cómodo {abs(k)} semitonos más {'agudo' if k > 0 else 'grave'}: ponelo en {k:+d} en Controles > Tono."))
    if v and v.get("peor"):
        c.append(("🧗", f"Te cuesta más entre {v['peor']['a']} y {v['peor']['b']} (acertás el {v['peor']['pct']} %). Calentá con la «Escalera» antes de esos temas."))
    g = r["notas"]
    if g[1] > .35 * max(1, sum(g)) and r["sang"] > 60:
        c.append(("👂", "Muchas notas quedaron lejos. Subí un poco la voz original del cantante en Controles y copiala; después la bajás."))
    if not c:
        c.append(("🏆", "No encontré nada para corregirte. Subí el nivel de dificultad.") if r["score"] > 7500 else
                 ("🎯", "Vas por buen camino: ahora lo que más suma es cantar el tema entero y sostener las notas largas hasta el final."))
    return [dict(i=a, t=b) for a, b in c[:4]]
