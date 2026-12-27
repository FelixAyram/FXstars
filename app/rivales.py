"""Rivales del torneo: cantantes inventados, con nombres en chiste. No son personas reales ni sus puntajes salen de
ningún lado: la app los calcula con el nivel de cada personaje y el tema (siempre da lo mismo para el mismo tema)."""
import hashlib

ESC = ["El patio de casa", "La peña del barrio", "El bondi 39", "El under", "La radio", "La gira", "El estadio", "El Olimpo pop", "Jefe final"]
BASE = [700, 1600, 2600, 3700, 4800, 5900, 7000, 8100, 9300]
# id: (nombre, escalón, quién es, qué dice si te gana, qué dice si le ganás)
R = {
    "ducha": ("El Vecino de la Ducha", 0, "Canta todos los días a las 7. Todos los días.", "Y eso que tengo champú en los ojos.", "Se me acabó el agua caliente, no vale."),
    "tiamarta": ("Tía Marta", 0, "Se adueña del karaoke en todos los cumpleaños.", "¡Traé la torta, nene!", "Estás más flaco, comé algo."),
    "carpi": ("Carpincho Cebador", 0, "Le da todo igual. Ceba amargos.", "Tranqui. ¿Un mate?", "Tranqui. ¿Un mate?"),
    "firu": ("Firulais MC", 1, "Freestyle de plaza, collar de campeón.", "Guau. O sea: guau.", "Me distrajo una paloma."),
    "abu": ("La Abuela Beatbox", 1, "Teje, amasa y hace bases.", "Abrigate, que te enfrié.", "Ay, corazón, qué lindo cantaste."),
    "chofer": ("El Chofer del 39", 2, "Frena de golpe en cada estribillo.", "Correte al fondo, que hay lugar.", "No tengo cambio… ni excusas."),
    "patapim": ("Brr Brr Patapim", 1, "Mitad bosque, mitad pies. Perdió el sombrero.", "Brr brr. Tiembla el bosque.", "Se me enredaron los pies, y son enormes."),
    "tuntun": ("Tung Tung Tung Sahur", 2, "Un tronco con bate. Si no cantás, te golpea la puerta.", "Tung, tung, tung: tres golpes, tres puntos.", "Me voy al sobre. Digo, a la leña."),
    "tiburon": ("Tralalero Tralalá", 3, "Tiburón de tres zapatillas. Corre más que el tempo.", "Tralalá para vos, tralalero para mí.", "Se me desató un cordón. El tercero."),
    "bombardiro": ("Bombardiro Crocodilo", 4, "Mitad cocodrilo, mitad avión, cero oído.", "Aterricé arriba de tu puntaje.", "Pérdida de altura. Y de afinación."),
    "balerina": ("Ballerina Cappuccina", 5, "Baila en puntas con una taza por cabeza.", "Mi mi mi mi. Con canela.", "Me quedé fría y sin espuma."),
    "poseid": ("Neko Desafinado", 2, "Se saltó veinte episodios de relleno para llegar acá.", "Esta ni siquiera es mi forma final.", "¡Nani?!"),
    "charly": ("Charly Garfield", 3, "Bigote bicolor, odia los lunes, ama el piano.", "Say no more. Y traé lasaña.", "Me tiré a la pileta y no había agua."),
    "fideo": ("Fito Fideos", 3, "Dos por cuatro y al dente.", "El amor después del ñoqui.", "Me pasé de cocción."),
    "monada": ("La Monada Jiménez", 3, "Cuartetazo y rulos con vida propia.", "¡Quién se ha tomado todo el puntaje!", "Me la jugué toda, compadre."),
    "tostada": ("Tini Tostada", 4, "Pop crocante, corazón de manteca.", "Miénteme y decime que ganaste.", "Me quemé los bordes."),
    "duko": ("Dúkolo", 4, "Autotune hasta para pedir pizza.", "She don't give a FA… sol, la, si.", "Se me cortó el autotune, bro."),
    "conejo": ("Bad Conejito", 4, "Orejas grandes, bajos más grandes.", "Yo ranqueo sola.", "Tití me preguntó y no supe qué decir."),
    "shaki": ("Shakirra", 5, "Sus caderas no mienten; el afinador tampoco.", "Los puntos no lloran: los puntos facturan.", "Me mordí la loba."),
    "martes": ("Bruno Martes", 5, "Canta de martes a martes.", "Don't believe me, just watch… el marcador.", "Hoy era miércoles."),
    "shirin": ("Ed Shirín", 5, "Una guitarra, un pedal y mucho pelo.", "Perfecto. Yo, digo.", "Se me desenchufó el loop."),
    "aislante": ("Billie Aislante", 5, "Canta tan bajito que el micrófono se acerca solo.", "Duh.", "…"),
    "lupa": ("Dua Lupa", 6, "Mira cada nota con aumento.", "Regla nueva: gano yo.", "No lo vi venir. Y eso que tengo lupa."),
    "suave": ("Taylor Suave", 6, "Ya está escribiendo un tema sobre vos.", "Esto va a ser la pista 5.", "Esperá mi versión del puntaje."),
    "riana": ("Riananá", 6, "Trae paraguas aunque haya sol.", "Work, work, work, work, work.", "Se me voló el paraguas, eh, eh, eh."),
    "gargara": ("Lady Gárgara", 7, "Calienta la voz tres horas y se viste cuatro.", "Ra-ra-ah-ah-ah. Traducido: gané.", "Leíste mi cara de póker."),
    "jamon": ("Maikel Jamón", 7, "Camina para atrás hasta para ir a comprar pan.", "Hee-hee.", "Resbalé en la feta."),
    "mercurio": ("Freddie Mercurio", 7, "Medio micrófono, voz de planeta entero.", "Eeeeeh-oh. Repetí… ¿no te sale?", "Darling, el show sigue."),
    "boceto": ("Andrea Boceto", 8, "Tenor. Rompe copas a tres cuadras.", "Con te vinceró.", "Bravo. Bravissimo. Bis."),
    "hatsu": ("Mikuela 01", 8, "Holograma. No respira. No perdona.", "Afinación: 100,0 %. Humanidad: 0 %.", "Error 39: rival demasiado humano."),
    "leyenda": ("Vos, pero en la Ducha", 8, "Tu versión imbatible: sin público y con eco.", "Acá adentro siempre ganamos.", "Entonces… ¿ya no necesitamos la ducha?"),
}


def puntos(rid, sid, nivel="normal"):
    """Puntaje de ese personaje en ese tema: su nivel más cuánto le va el tema (±9 %)."""
    b = BASE[R[rid][1]]
    h = int(hashlib.md5(f"{rid}|{sid}".encode()).hexdigest()[:6], 16) / 0xffffff
    f = {"calentar": 1.06, "facil": 1.03, "normal": 1, "dificil": .93, "experto": .86}.get(nivel, 1)
    return int(max(150, min(9890, b * (.91 + .18 * h) * f)))


def ficha(rid):
    n, e, q, g, p = R[rid]
    return dict(id=rid, n=n, e=e, q=q, gana=g, pierde=p)


def abierto(e, vencidos):
    """Un escalón se abre venciendo a dos del anterior (o a todos, si hay menos)."""
    if e == 0:
        return True
    a = [k for k, v in R.items() if v[1] == e - 1]
    return sum(k in vencidos for k in a) >= min(2, len(a))


def torre(vencidos):
    return [dict(n=ESC[e], e=e, abierto=abierto(e, vencidos), l=[dict(ficha(k), ok=k in vencidos) for k, v in R.items() if v[1] == e]) for e in range(len(ESC))]


def tabla(sid, nivel, propios, mundial=()):
    """Todos los que se pueden superar en un tema, de menor a mayor: personajes, perfiles de la compu y puntajes reales del mundo."""
    l = [dict(ficha(k), t="r", s=puntos(k, sid, nivel)) for k in R]
    l += [dict(id=x["id"], n=x["n"], t="p", s=x["s"]) for x in propios]
    l += [dict(id=f"{x['quien']}", n=x["apodo"], t="m", s=x["puntos"]) for x in mundial if x["id"] == sid and x["nivel"] == nivel]
    return sorted(l, key=lambda x: x["s"])
