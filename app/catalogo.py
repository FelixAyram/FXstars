"""Temas conocidos para proponer, por género, tipo de voz y dificultad. Cada uno se busca en YouTube al tocarlo.
Formato: artista | tema | carpetas | voz (g grave, m media, a aguda) | dificultad 1 a 3."""
GENEROS = dict(calentar=("🔥", "Para arrancar"), nacional=("🇦🇷", "Rock nacional"), pop=("🫧", "Pop en español"), balada=("💔", "Para llorar"), duetos=("👯", "Duetos"),
               cumbia=("🪇", "Cumbia y cuarteto"), latino=("🌴", "Latino y reggaetón"), rock=("🎸", "Rock en inglés"), popen=("🌟", "Pop en inglés"), disney=("🏰", "Disney y películas"),
               ochenta=("📼", "80 y 90"), folclore=("🧉", "Folclore y tango"), gritar=("🌋", "Para gritar"))
_T = """
Vicentico|Los caminos de la vida|calentar cumbia|g|1
Andrés Calamaro|Flaca|calentar nacional|g|1
Los Auténticos Decadentes|Un osito de peluche de Taiwán|calentar nacional|g|1
Soda Stereo|De música ligera|nacional gritar|m|2
Soda Stereo|Persiana americana|nacional ochenta|m|2
Soda Stereo|En la ciudad de la furia|nacional|m|3
Gustavo Cerati|Crimen|nacional balada|m|2
Charly García|Los dinosaurios|nacional|m|2
Sui Generis|Canción para mi muerte|nacional calentar|m|1
Sui Generis|Rasguña las piedras|nacional|m|2
Fito Páez|Mariposa Tecknicolor|nacional|m|2
Fito Páez|El amor después del amor|nacional|m|2
Fito Páez|Un vestido y un amor|nacional balada|m|2
Patricio Rey y sus Redonditos de Ricota|Jijiji|nacional gritar|g|2
Los Piojos|Tan solo|nacional|g|1
La Renga|El final es en donde partí|nacional|g|2
Los Fabulosos Cadillacs|Matador|nacional latino|g|2
Los Fabulosos Cadillacs|Vasos vacíos|nacional duetos|g|1
Babasónicos|Irresponsables|nacional|m|1
Miranda|Don|nacional pop duetos|m|1
Miranda|Yo te diré|nacional pop duetos|m|2
Tan Biónica|Ella|nacional pop|m|1
Airbag|Por mil noches|nacional balada|m|2
Abel Pintos|Sin principio ni final|balada folclore|m|3
León Gieco|Solo le pido a Dios|folclore|m|2
Mercedes Sosa|Gracias a la vida|folclore|g|2
Mercedes Sosa|Todo cambia|folclore calentar|g|1
Los Nocheros|Entre la tierra y el cielo|folclore balada|m|2
Carlos Gardel|Por una cabeza|folclore|g|2
Adriana Varela|Garganta con arena|folclore|g|2
Gilda|No me arrepiento de este amor|cumbia calentar|a|1
Gilda|Fuiste|cumbia|a|1
Rodrigo|Lo mejor del amor|cumbia|m|2
Rodrigo|Ocho cuarenta|cumbia|m|2
La Mona Jiménez|Beso a beso|cumbia|g|1
Ráfaga|Mentirosa|cumbia|m|1
Los Palmeras|Bombón asesino|cumbia calentar|g|1
Los Ángeles Azules|Nunca es suficiente|cumbia duetos|a|2
Natalia Lafourcade|Hasta la raíz|pop|a|2
Mon Laferte|Tu falta de querer|balada pop gritar|a|3
Mon Laferte y Juanes|Amárrame|duetos pop|a|2
Julieta Venegas|Limón y sal|pop calentar|m|1
Julieta Venegas y Marisa Monte|Ilusión|pop duetos|m|1
La Oreja de Van Gogh|Rosas|pop balada|a|2
La Oreja de Van Gogh|La playa|pop balada|a|2
La Quinta Estación|El sol no regresa|pop|m|2
Amaia Montero|Quiero ser|pop|a|2
Shakira|Antología|balada pop|m|2
Shakira|Inevitable|pop balada|m|2
Shakira|Ojos así|pop latino|m|3
Paulina Rubio|Ni una sola palabra|pop|m|1
Thalía|No me enseñaste|pop|m|2
RBD|Sálvame|balada pop|a|2
RBD|Rebelde|pop gritar|a|1
Jesse y Joy|Corre|balada pop|a|2
Jesse y Joy|Espacio sideral|pop duetos|m|1
Camila|Mientes|balada|m|3
Reik|Creo en ti|balada|m|2
Sin Bandera|Entra en mi vida|balada duetos|m|2
Sin Bandera|Kilómetros|balada duetos|m|2
Luis Miguel|La incondicional|balada ochenta|m|3
Luis Miguel|Ahora te puedes marchar|ochenta pop|m|2
Ricardo Arjona|Fuiste tú|balada duetos|g|2
Ricardo Montaner|Tan enamorados|balada|m|2
Cristian Castro|Azul|balada pop|m|2
Chayanne|Torero|pop latino|m|1
Alejandro Sanz|Corazón partío|balada pop|m|2
Franco De Vita y Alejandra Guzmán|Tan solo tú|duetos balada|m|2
Pimpinela|Olvídame y pega la vuelta|duetos ochenta|m|1
Rocío Dúrcal|Amor eterno|balada|a|2
Rocío Jurado|Como una ola|balada gritar|a|3
Ana Gabriel|Simplemente amigos|balada|g|2
Carlos Vives y Shakira|La bicicleta|latino duetos|m|1
Luis Fonsi y Daddy Yankee|Despacito|latino duetos|m|2
Karol G|Provenza|latino|m|1
Karol G y Shakira|TQG|latino duetos|m|2
Bad Bunny|Ojitos lindos|latino duetos|g|1
Tini|Miénteme|latino pop duetos|a|1
Tini|Cupido|latino pop|a|2
María Becerra|Automático|latino|a|2
Emilia|La original|latino duetos|a|2
Nicki Nicole|Wapo traketero|latino|a|1
Paulo Londra|Tal vez|latino|m|1
Rosalía|Despechá|latino|a|2
Lady Gaga y Bradley Cooper|Shallow|duetos popen balada|a|3
Lady Gaga|Bad romance|popen gritar|m|2
Adele|Someone like you|popen balada|m|2
Adele|Rolling in the deep|popen gritar|m|3
Amy Winehouse|Back to black|popen|g|2
Amy Winehouse|Valerie|popen|m|2
Sam Smith|I'm not the only one|popen balada|m|2
Ed Sheeran|Perfect|popen balada|m|1
Ed Sheeran|Thinking out loud|popen balada|m|2
Bruno Mars|When I was your man|popen balada|m|3
Bruno Mars|Just the way you are|popen|m|2
Maroon 5|Girls like you|popen duetos|m|1
Maroon 5|She will be loved|popen|m|2
Miley Cyrus|Flowers|popen calentar|g|1
Miley Cyrus|Wrecking ball|popen balada gritar|a|3
Rihanna|Stay|popen duetos balada|m|2
Billie Eilish|Birds of a feather|popen|a|2
Taylor Swift|Love story|popen|m|1
Katy Perry|Firework|popen gritar|a|3
Whitney Houston|I will always love you|balada popen ochenta gritar|a|3
Mariah Carey y Boyz II Men|One sweet day|duetos balada ochenta|a|3
Celine Dion|My heart will go on|balada disney ochenta|a|3
Cyndi Lauper|Time after time|ochenta balada|m|1
Cyndi Lauper|Girls just want to have fun|ochenta|a|2
Madonna|La isla bonita|ochenta popen|m|1
Michael Jackson|Billie Jean|ochenta popen|a|3
ABBA|Dancing queen|ochenta popen duetos|a|2
ABBA|Mamma mia|ochenta popen duetos|a|2
Gloria Gaynor|I will survive|ochenta gritar|m|2
Bonnie Tyler|Total eclipse of the heart|ochenta balada duetos gritar|g|2
Elton John y Kiki Dee|Don't go breaking my heart|ochenta duetos|m|2
Queen|Bohemian rhapsody|rock gritar|m|3
Queen|We are the champions|rock gritar|m|3
Queen|I want to break free|rock ochenta|m|2
Queen y David Bowie|Under pressure|rock duetos ochenta|m|3
Oasis|Wonderwall|rock calentar|m|1
Oasis|Don't look back in anger|rock|m|2
Radiohead|Creep|rock gritar|m|2
Nirvana|Come as you are|rock calentar|g|1
The Cranberries|Zombie|rock gritar|a|2
The Cranberries|Linger|rock ochenta|a|1
4 Non Blondes|What's up|rock gritar ochenta|a|2
Evanescence|Bring me to life|rock duetos gritar|a|3
Evanescence|My immortal|rock balada|a|2
Linkin Park|Numb|rock gritar|m|2
Linkin Park|In the end|rock duetos|m|2
Coldplay|Yellow|rock|m|2
Coldplay|Viva la vida|rock|m|2
Bon Jovi|Livin' on a prayer|rock gritar ochenta|a|3
Guns N' Roses|Sweet child o' mine|rock gritar ochenta|a|3
The Beatles|Let it be|rock calentar|m|1
The Beatles|Hey Jude|rock|m|1
Elvis Presley|Can't help falling in love|rock balada calentar|g|1
Johnny Cash|Hurt|rock balada|g|1
Leonard Cohen|Hallelujah|balada rock|g|1
Frank Sinatra|My way|balada popen|g|2
Tina Turner|The best|ochenta gritar|m|2
Paramore|Decode|rock gritar|a|2
Avril Lavigne|Complicated|rock popen|m|1
Martina Stoessel|Libre soy|disney gritar|a|3
Diego Topa y Muni Seligmann|Hola don Pepito|disney calentar duetos|m|1
Ricardo Montaner|La gloria de Dios|balada duetos|m|2
Coco|Recuérdame|disney calentar|m|1
Moana|Cuán lejos voy|disney|a|2
Encanto|No se habla de Bruno|disney duetos|m|2
Hércules|No diré que es amor|disney|m|2
El rey león|Hakuna matata|disney duetos calentar|g|1
La bella y la bestia|Bella y bestia son|disney duetos balada|m|1
Aladdin|Un mundo ideal|disney duetos|m|2
Grease|You're the one that I want|disney duetos ochenta|a|2
Grease|Summer nights|disney duetos ochenta|m|1
"""
TEMAS = []
for _l in _T.strip().split("\n"):
    _a, _t, _g, _v, _d = _l.split("|")
    TEMAS.append(dict(artist=_a, title=_t, g=_g.split(), voz=_v, dif=int(_d)))


def para(voces, hechos=(), n=12, dia=0):
    """Temas que le quedan cómodos a esa voz, los no cantados primero y variando cada día."""
    from .textos import norm
    ya = {norm(x) for x in hechos}
    r = [(voces.index(t["voz"]) if t["voz"] in voces else 3, norm(t["title"]) in ya, (i * 7919 + dia * 104729) % 1009, i) for i, t in enumerate(TEMAS)]
    return [TEMAS[x[3]] for x in sorted(r) if x[0] < 3][:n]
