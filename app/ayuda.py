"""El asistente: entiende preguntas sobre la app, tus números y los ajustes, y hace cambios si se los pedís.
Corre en la PC, sin internet: compara palabras con un manual y responde con datos reales, así no inventa."""
import difflib
import math
import re

from . import catalogo, voz
from .datos import NIVELES
from .textos import norm

VACIAS = set("a al algo como con cual cuales cuando de del el en es esa ese eso esta este esto hay la las le lo los me mi mis no o para pero por porque que quiero se si sin sobre son su sus te tu tus un una uno y ya soy yo hacer hace hago puedo puede podes tengo tiene app aplicacion karaoke favor queria saber decime contame explicame".split())
SIN = dict(microfono="mic", microfonos="mic", micro="mic", micros="mic", cel="celular", telefono="celular", tema="cancion", temas="cancion", canciones="cancion", musica="cancion", puntaje="punto", puntajes="punto", puntos="punto",
           nota="nota", notas="nota", graficos="grafico", nivel="dificultad", niveles="dificultad", amigo="varios", hermana="varios", hermano="varios", pareja="varios", novia="varios", novio="varios", hijo="varios", hija="varios", mama="varios", papa="varios", turnos="varios", amigos="varios", dos="varios", dueto="dueto", duetos="dueto", duo="dueto", lag="retardo", latencia="retardo", delay="retardo", atraso="retardo", demora="retardo",
           saltear="saltar", salteo="saltar", skip="saltar", adelantar="saltar", grabado="grabacion", grabar="grabacion", grabaciones="grabacion", graba="grabacion", letras="letra", lyrics="letra", desincronizada="sincronia", sincronizar="sincronia", corrida="sincronia",
           desfasada="sincronia", afinar="afinacion", afino="afinacion", desafino="afinacion", desafinado="afinacion", perfiles="perfil", cantante="perfil", usuario="perfil", carpetas="carpeta", generos="genero", altavoz="parlante", parlantes="parlante", altavoces="parlante", eco="eco", ruidos="ruido",
           calibro="calibrar", calibracion="calibrar", recomendas="recomendar", recomendame="recomendar", recomendaciones="recomendar", recomienda="recomendar", sugerime="recomendar", consejos="consejo", mejoro="mejorar", actualizo="actualizar", actualiza="actualizar", version="actualizar", colores="color")
# claves, respuesta, botones [(texto, acción)]
FICHAS = [
 ("rival torneo desafiar competir contra personaje escalon vencer superar", "En Canciones tocá «Elegir rival». Mientras cantás, el rival va sumando a la par tuya, y al final ves a cuántos superaste en ese tema. Con dos vencidos se abre el escalón que sigue. Los personajes son inventados; también podés competir con el récord de otro perfil.", [("Ver el ranking", "tab:ranking")]),
 ("rango liga bronce plata oro platino diamante maestro leyenda competitivo subir bajar categoria", "En modo Competitivo cada tema te sube o te baja de rango, de Bronce a Leyenda. En modo Normal sumás experiencia y tu rango no se toca. Salir de una competitiva empezada resta 20 puntos.", [("Ver los rangos", "tab:ranking")]),
 ("cable electrica enchufar enchufada linea line jack plug placa interfaz amplificador directo", "En «Tocar», arriba de todo, elegí «Cable directo». La app busca sola la entrada de línea; si usás una placa USB, elegila en «Entrada». Así te corrige con la señal de la guitarra y no con el micrófono, aunque la música suene por los parlantes.", [("Ir a Tocar", "tab:tocar")]),
 ("ukelele guitarra tocar acorde rasgueo punteo tablatura cejilla", "En «Tocar» buscás un tema y ves la letra con los acordes arriba, el dibujo de cada uno, el rasgueo o el punteo. La app escucha tu instrumento por el micrófono y te dice si sonó bien. También hay afinador y lecciones.", [("Ir a Tocar", "tab:tocar")]),
 ("figurita album secreto sorpresa easter egg meme", "¿Figuritas? No sé de qué me hablás. Pero yo que vos insistiría donde no hay nada, y escribiría cosas raras en el buscador. El álbum está al final de tu perfil.", [("Ver el álbum", "tab:perfiles")]),
 ("reconocer aprender timbre", "En Perfiles está «Reconocer su voz»: hablás o cantás unos segundos sin música y la app aprende cómo suena tu voz, para distinguirla de la que sale del parlante.", [("Ir a Perfiles", "tab:perfiles")]),
 ("afinador piano guitarra instrumento acorde biblioteca examen floja fuerte oido eco metronomo flauta violin arpa tocar", "En «Afinar» tenés un afinador para tu voz, seis instrumentos para tocar y cantar encima, una biblioteca de acordes, un examen que te dice qué notas tenés fuertes y cuáles flojas, y un juego de oído.", [("Abrir Afinar", "tab:afinar")]),
 ("empezar tutorial funciona usa usar juega jugar guia primera vez aprender ensename", "Te muestro la app paso a paso, dura un minuto.\n1. Buscá un tema y tocalo.\n2. Seguí al gusanito: es tu voz. Cada rectángulo tiene su sílaba justo abajo.\n3. Verde es que llegaste, naranja que estuviste cerca y rojo que no.", [("Empezar el recorrido", "tour"), ("Calibrar el micrófono", "calibrar")]),
 ("calibrar mic configurar automatico prueba", "La calibración dura unos 25 segundos: escucha el ruido del cuarto, suelta unos pitidos, hace sonar tu última canción sin que cantes (así comprueba que el parlante no puntúe) y al final te escucha a vos.", [("Calibrar ahora", "calibrar")]),
 ("parlante cuela cantante filtra eco suma sola voz original", "Si cantás con parlantes, elegí «Parlantes» abajo y calibrá: la app resta lo que suena y comprueba que la voz del cantante no sume puntos. Si te avisa que se cuela, bajá el volumen o alejá el micrófono del parlante.", [("Calibrar ahora", "calibrar"), ("Sonido y eco", "aj:son")]),
 ("nota color verde naranja rojo grafico pentagrama significa barra leer dibujo", "Cada figura del pentagrama es una sílaba, con el nombre de la nota que hay que cantar. Más arriba es más agudo.\n🟢 Verde: llegaste.\n🟠 Naranja: estuviste cerca.\n🔴 Rojo: quedaste lejos. La flecha te dice si tenés que subir o bajar.\n⭐ Dorada: vale doble.\nCon rayitas: la app no está segura de esa nota y casi no la cuenta.", []),
 ("punto calcula suma cuenta gana perfecto calcular", "Cada nota vale según cuán cerca estuviste: clavada suma todo, cerca suma una parte y lejos nada. La octava es libre: podés cantar más grave o más agudo. Las doradas valen doble y los versos completos dan hasta 1.000 puntos extra. El máximo es 10.000.", [("Cambiar la dificultad", "aj:jue")]),
 ("dificultad facil dificil experto aprobar pasar principiante calentar motor", "Hay cinco niveles y cada uno pide más exactitud: " + "; ".join(f"{n['icono']} {n['nombre']} arranca en {n['pasa']:,}".replace(",", ".") for n in NIVELES.values()) + ". La meta para aprobar es tuya: se ajusta con tus últimas canciones y con lo difícil que es el tema.", [("Elegir nivel", "aj:jue"), ("Ejercicios para calentar", "calentar")]),
 ("ejercicio calentar precalentar practicar entrenar escala mejorar voz", "En «Calentar motores» hay ejercicios cortos con piano, acomodados a tu voz. Con 2 minutos antes de cantar ya se nota.", [("Ver los ejercicios", "calentar")]),
 ("saltar parte instrumental musica solo intro larga rapido terminar final", "Cuando hay una parte sin letra aparece el botón «Saltar»: tocalo o apretá la tecla S. En Ajustes > Juego podés hacer que salte sola. El puntaje aparece apenas termina la letra y la música sigue de fondo.", [("Ajustes de juego", "aj:jue")]),
 ("varios personas dueto dueto mismo compartir turno pareja familia grupo juntos", "Pueden cantar varios con un solo micrófono: tocá «Turnos» abajo, elegí quiénes juegan y la app reparte la letra, con un color para cada uno. Cada persona se lleva sus puntos. Con dos micrófonos también hay duelo y dueto.", [("Armar los turnos", "turnos"), ("Ver duetos", "carpeta:duetos")]),
 ("avatar personaje muñeco pelo ropa accesorio vestir", "Entrá en Perfiles y elegí al cantante: ahí le armás el avatar, con pelo, cara, ropa, accesorios y fondo. «Sorprendeme» arma uno al azar. Se guarda solo.", [("Ir a Perfiles", "tab:perfiles")]),
 ("oscuro claro noche tema fondo pantalla", "El botón de la luna o el sol, arriba a la derecha, cambia entre modo claro y oscuro. También está en los controles mientras cantás.", []),
 ("perfil crear nombre icono foto borrar persona cambiar", "En Perfiles tocás «Nuevo cantante», le ponés nombre, avatar y color. Cada perfil guarda sus récords, su racha y cómo es su voz. Para elegir quién canta, tocá el ícono de abajo.", [("Ir a Perfiles", "tab:perfiles")]),
 ("carpeta genero guardar organizar lista crear", "En Carpetas hay temas por género y podés crear las tuyas. Para guardar un tema, tocá 📁 en su tarjeta.", [("Ver carpetas", "tab:carpetas")]),
 ("filtro buscar busqueda preciso encontrar oficial vivo", "Debajo de la búsqueda hay filtros: versión oficial, con letra, en vivo o covers, por duración, solo con partitura y «coincidencia exacta». También podés pegar un link de YouTube.", [("Ir a buscar", "tab:buscar")]),
 ("sincronia letra adelantada atrasada tarde antes tiempo", "Mientras cantás, usá las flechas ← y → para mover la letra de a 50 milésimas. Queda guardado para ese tema. Si sigue mal, en Controles probá otra fuente de letra.", []),
 ("retardo escucho tarde auricular bluetooth", "Con Bluetooth siempre hay demora al escucharte. Usá auriculares con cable, o poné «Mi voz en los auriculares» en 0. El puntaje igual compensa la demora si calibraste.", [("Calibrar ahora", "calibrar"), ("Sonido y eco", "aj:son")]),
 ("youtube sesion iniciar cuenta google bloqueo robot", "A veces YouTube pide una cuenta para dejar escuchar. Entrás en la página de Google y la app no ve tu contraseña: guarda solo la sesión, cifrada.", [("Cuenta de YouTube", "aj:yt")]),
 ("autotune efecto reverb voz robot estadio coro ardilla monstruo", "En Controles, mientras cantás, tenés autotune, reverb y efectos listos como Estadio o Robot. No cambian el puntaje: se mide tu voz real.", [("Efectos del micrófono", "aj:m0")]),
 ("tono subir bajar cancion alta grave aguda semitono incomoda", "En Controles > Tono movés la canción de a un semitono, con las notas incluidas. Al terminar cada tema te digo cuál te queda mejor.", []),
 ("grabacion mezcla mezclar volumen volumenes cantante instrumental musica despues", "Al terminar un tema, o en Grabaciones con el botón Volúmenes, podés cambiar por separado tu voz, la del cantante, el instrumental y la música. Tocá Guardar mezcla para que quede así. Las grabaciones viejas no se pueden separar.", [("Ver grabaciones", "tab:grabaciones")]),
 ("grabacion grabarme escucharme guardar archivo donde compartir", "Cada actuación queda en la pestaña Grabaciones. Se puede apagar en Ajustes > Juego.", [("Ver grabaciones", "tab:grabaciones")]),
 ("partitura ultrastar usdb exacta mejor precision", "Los temas con ★ usan una partitura hecha a mano: son los más precisos. En los demás, la app mide la melodía del audio y puede equivocarse en algunas notas. Con una cuenta gratis de USDB encuentra muchas más.", [("Letras y partituras", "aj:fue")]),
 ("actualizar nueva", "La app busca versiones nuevas y las instala sola. Está en Ajustes > Juego > Versión.", [("Ver la versión", "aj:jue")]),
 ("sonido aplauso grillo efecto festejo volumen apagar", "Al terminar suenan aplausos suaves si aprobaste y grillos si no. El volumen está en Ajustes > Juego.", [("Ajustes de juego", "aj:jue")]),
 ("tecla atajo teclado pausa pantalla completa", "Espacio: pausa. S: saltar la parte sin letra. C: controles. F: pantalla completa. ← →: mover la letra. Esc: salir.", []),
 ("ia inteligencia artificial", "Soy Melisa, el hada de la app. No soy una inteligencia artificial de las que charlan de cualquier cosa: conozco el manual, tus números y los ajustes. Por eso no necesito internet y no invento.", []),
 ("mic anda escucha funciona detecta silencio", "Mirá la barrita de abajo cuando hablás. Si no se mueve: fijate que el micrófono esté encendido ahí, elegí el dispositivo correcto en Ajustes y revisá el permiso de micrófono de Windows.", [("Elegir micrófono", "aj:m0")])]


def _pal(t):
    r = []
    for w in norm(t).split():
        if w in VACIAS or len(w) < 2 and not w.isdigit():
            continue
        w = SIN.get(w, w)
        r.append(w[:-1] if len(w) > 4 and w.endswith("s") else w)
    return r


_F = [(set(_pal(k)), r, b) for k, r, b in FICHAS]
_IDF = {w: math.log(1 + len(_F) / sum(w in f[0] for f in _F)) for f in _F for w in f[0]}


def ficha(q):
    ps, mejor = _pal(q), (0, None)
    for ks, r, b in _F:
        s = 0.0
        for p in ps:
            if p in ks:
                s += _IDF[p]
            else:
                c = difflib.get_close_matches(p, ks, 1, .8) if len(p) > 3 else []
                s += .7 * _IDF[c[0]] if c else 0
        s /= 1 + .15 * len(ps)
        if s > mejor[0]:
            mejor = (s, (r, b))
    return mejor


def _n(x):
    return f"{round(x or 0):,}".replace(",", ".")


# ajustes que se pueden pedir por escrito: palabras, nombre, (dónde, clave), mínimo, máximo
PERILLAS = [(r"reverb|eco de mi voz|estadio", "la reverb", ("voice", "reverb"), 0, 1), (r"autotune", "el autotune", ("voice", "tune"), 0, 1),
            (r"voz original|voz del cantante", "la voz original", ("mix", "vocal"), 0, 1), (r"volumen general|volumen de todo", "el volumen general", ("mix", "master"), 0, 1.2),
            (r"musica de(l)? (menu|fondo|inicio)", "la música del menú", (None, "musica"), 0, 1), (r"botones", "los sonidos de los botones", (None, "botones"), 0, 1), (r"musica|cancion", "la música", ("mix", "song"), 0, 1.2), (r"mi voz|escucharme", "tu voz en los auriculares", ("voice", "monitor"), 0, 1.5),
            (r"sonidos|aplausos|grillos|efectos de sonido", "los sonidos", (None, "fx"), 0, 1)]
LLAVES = [(r"sal(tar|te|tear).*(sola?|automatic)|sola?.*salt", "saltar", "Saltar sola las partes sin letra"), (r"graba", "record", "Grabar cada actuación"), (r"actualiza", "auto", "Actualizar sola"),
          (r"terminar.*letra|cortar.*final", "corte", "Terminar cuando se acaba la letra")]


def responder(q, st, pid, song=None):
    """Devuelve dict(t=texto, b=[(texto, acción)], set=ajustes a cambiar)."""
    t, s = norm(q), st.s
    p = st.profile(pid) or s["profiles"][0]
    otro = next((x for x in s["profiles"] if len(x["name"]) > 2 and re.search(rf"\b{re.escape(norm(x['name']))}\b", t)), None)
    p = otro or p
    de = p["name"]
    R = lambda x, b=(), **k: dict(t=x, b=[list(y) for y in b], **k)
    if not t:
        return R("Preguntame lo que quieras de la app: cómo se usa, tus puntajes, tu voz o un ajuste.", [("¿Cómo se juega?", "?¿Cómo funciona la app?"), ("¿Qué voz tengo?", "?¿Qué tipo de voz tengo?")])
    if re.fullmatch(r"(hola|buenas|buen dia|hey|hello|que tal|como estas)( .{0,12})?", t):
        return R(f"¡Hola, {de}! ヽ(•‿•)ノ ¿En qué te ayudo?", [("¿Cómo se juega?", "?¿Cómo funciona la app?"), ("Mis números", "?¿Cómo vengo?"), ("¿Qué canto?", "?Recomendame canciones")])
    if re.fullmatch(r"(muchas )?gracias.*|genial|buenisimo|joya|dale", t):
        return R("¡De nada! (づ｡◕‿‿◕｡)づ")
    sube, baja = re.search(r"\b(sub[ie]\w*|aument\w*|mas fuerte|mas alt[oa])\b", t), re.search(r"\b(baj[ae]\w*|reduc\w*|menos|mas bajo|mas despacio)\b", t)
    pon, saca = re.search(r"\b(pon\w*|activ\w*|prend\w*|encend\w*|cambia\w*|quiero jugar en|pasa\w* a)\b", t), re.search(r"\b(sac[aá]\w*|apag\w*|desactiv\w*|quit[aá]\w*|silenci\w*)\b", t)
    if re.match(r"(como|que|cual|cuanto|donde|por que|para que|cuando)\b", t):
        pon = saca = sube = baja = None                     # pregunta cómo se hace: explicar, no cambiar
    if pon or re.search(r"^(nivel|modo|dificultad)\b", t):
        for k, n in NIVELES.items():
            if re.search(rf"\b{k}|{norm(n['nombre'])}\b", t):
                return R(f"Listo: nivel {n['icono']} {n['nombre']}. La meta se ajusta a vos y a cada tema.", set=dict(level=k))
    if pon or saca:
        for rx, k, nom in LLAVES:
            if re.search(rx, t):
                return R(f"{nom}: {'apagado' if saca else 'encendido'}.", set={k: not saca})
    if sube or baja or saca or pon and re.search(r"\d", t):
        for rx, nom, (d, k), a, b in PERILLAS:
            if re.search(rx, t):
                x = s[k] if d is None else s["mix"][k] if d == "mix" else s["voice"][0].get(k, dict(reverb=.22, monitor=.8).get(k, 0))
                m = re.search(r"(\d{1,3})", t)
                x = int(m[1]) / 100 if m else 0 if saca else x + (.15 if sube else -.15)
                x = round(max(a, min(b, x)), 2)
                v = {k: x} if d is None else dict(mix={**s["mix"], k: x}) if d == "mix" else dict(voice=[{**s["voice"][0], k: x}, s["voice"][1]])
                return R(f"Hecho: {nom} quedó en {round(x * 100)} %.", set=v)
    st_ = None

    def stats():
        nonlocal st_
        st_ = st_ or st.stats(p["id"])
        return st_
    if re.search(r"tipo de voz|que voz|mi voz|como canto|rango|registro|tesitura|soprano|tenor|baritono|que tono|semitono.*(mejor|comod)", t) and not re.search(r"auricular|escuch|efecto|sub|baj", t):
        v = stats()["voz"]
        if not v:
            return R(f"Todavía escuché poco a {de}. Con una o dos canciones enteras ya te lo digo.", [("Calentar motores", "calentar")])
        m = v.get("mejor")
        return R(f"{de}: voz de {v['tipo'].lower()}, entre {v['grave']} y {v['aguda']}. {v['texto']}" + (f" Donde mejor afinás es de {m['a']} a {m['b']} ({m['pct']} % de acierto)." if m else "")
                 + ("" if v["seguro"] > 70 else " Es una primera idea: con más canciones se vuelve más segura."), [("Ver el análisis", "tab:perfiles"), ("Temas para mi voz", "?Recomendame canciones")])
    if re.search(r"recom[ie]|que (canto|puedo cantar|me conviene cantar)|suger|para mi voz", t):
        v = stats()["voz"]
        l = catalogo.para(v["voces"] if v else "mga", [x["title"] for x in stats()["canciones"]], 5, len(stats()["canciones"]))
        return R(("Para tu voz de " + v["tipo"].lower() if v else "Para empezar") + " te propongo estos:", [(f"{x['title']} · {x['artist']}", f"cantar:{x['artist']}|{x['title']}") for x in l])
    if re.search(r"recor[ds]|mejor punt|cuant\w+ punt|mi punto|mejor cancion|que puntaje|cuanto saque", t):
        for x in stats()["canciones"]:
            if len(norm(x["title"])) > 3 and norm(x["title"]) in t:
                return R(f"En «{x['title']}» el récord de {de} es {_n(x['best'])}. La cantó {x['n']} {'vez' if x['n'] == 1 else 'veces'}.")
        z = [x for x in stats()["canciones"] if x["best"]]
        return R(f"Lo mejor de {de}: " + "; ".join(f"«{x['title']}» con {_n(x['best'])}" for x in sorted(z, key=lambda x: -x["best"])[:3]) + ".", [("Ver ranking", "tab:ranking")]) if z else R(f"{de} todavía no tiene récords con el puntaje nuevo.")
    if re.search(r"estadistic|como vengo|mis numeros|mis stats|\bstats\b|progreso|cuant[ao]s (veces|cancion|temas|notas)|combo|racha|en que voy", t):
        x = stats()
        if not x["n"]:
            return R(f"{de} todavía no terminó ninguna canción.", [("Buscar un tema", "tab:buscar")])
        g = x["notas"]
        return R(f"{de}: {x['n']} actuaciones en {x['songs']} temas. Mejor puntaje {_n(x['best'])}, promedio {_n(x['avg'])}."
                 + (f" Notas clavadas: {_n(g[4])}; bien: {_n(g[3])}. Mejor racha: {x['racha']} notas seguidas." if sum(g) else ""), [("Ver todo", "tab:perfiles")])
    if re.search(r"mejorar|consejo|desafin|afinar mejor|por que.*(mal|bajo|poco)", t) and stats()["ultima"]:
        return R("Por lo último que cantaste:\n" + "\n".join(f"{c['i']} {c['t']}" for c in voz.consejos(stats()["ultima"], stats()["voz"])), [("Calentar motores", "calentar")])
    if re.search(r"mism[oa] mic|(un|1) (solo )?mic|entre (varios|dos|tres)|cantar con mi|cantamos", t):
        return R(*next((r, b) for ks, r, b in _F if "un solo micrófono" in r))
    if song and re.search(r"(esta|la) cancion|que (tema|estoy cantando)|que suena", t):
        return R(f"Está cargada «{song['title']}» de {song['artist']}. Notas y letra: {song['src']}.")
    s_, f = ficha(q)
    if f and s_ > .95:
        return R(*f)
    return R("Eso no lo sé (；・∀・). Sé de la app: cómo se usa, tus puntajes, tu voz y los ajustes. Probá con otras palabras o elegí una:",
             [("¿Cómo se juega?", "?¿Cómo funciona la app?"), ("¿Cómo se calculan los puntos?", "?¿Cómo se calculan los puntos?"), ("Cantar entre varios", "?¿Cómo cantamos varios con un micrófono?"), ("Se escucha el parlante", "?Se cuela la voz del parlante")])
