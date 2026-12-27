"use strict";
/* Inicio, carpetas, filtros, turnos, análisis de voz, asistente, recorrido y resultados. */
const KAO = ["❦", "❧", "✦", "❀"];
const espera = () => uno(["Buscando en el cajón de los discos…", "Afinando la búsqueda…", "Preguntándole al DJ…"]) + " " + uno(KAO);
const EMG = { nacional: "🎸", pop: "🫧", balada: "💔", cumbia: "🪇", latino: "🌴", rock: "🤘", popen: "🌟", disney: "🏰", ochenta: "📼", folclore: "🧉", gritar: "🌋", duetos: "👯", calentar: "🔥" };

/* ---------- fondo ---------- */
$("#logo").innerHTML = LOGO; $$("#tabs i").forEach(i => i.append(KW(i.dataset.k))); const nota = () => { $("#nota").className = S && S.musica > 0 ? "on" : ""; $("#nota").textContent = "♫" }; nota(); $("#nota").onclick = () => { if (S.musica > 0) { nota.v = S.musica; set({ musica: 0 }) } else set({ musica: nota.v || .35 }); nota() }; $("#hada").append(hada(), h("b", {}, "?"));
{
  const f = $("#fondo"); if (LUZ.gl) f.append(LUZ.cv); else f.append(...Array.from({ length: 14 }, (_, i) => h("u", { style: `left:${(i * 41 + 7) % 100}%;top:${34 + (i * 23) % 50}%;animation-delay:-${i * .7}s` })), ...Array.from({ length: 13 }, (_, i) => h("i", { style: `left:${(i * 37 + 5) % 100}%;font-size:${15 + (i * 13) % 16}px;animation-duration:${15 + (i * 7) % 16}s;animation-delay:-${(i * 11) % 30}s` }, ["🍃", "🍂"][i % 2])));
}

/* ---------- filtros de búsqueda ---------- */
const plano = s => (s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^\w\s]/g, " ").replace(/\s+/g, " ").trim();
const FIL = {
  pide: () => ({ ...(["", "album", "vivo", "cover"].includes(FIL.tipo) ? {} : { disco: 0 }), ...(FIL.chart ? { usdb: 1 } : {}) }),
  tipo: "", dur: "", chart: false, exacta: false, mas: () => ({ vivo: " en vivo", cover: " cover", karaoke: " karaoke", letra: " letra", oficial: " video oficial" }[FIL.tipo] || ""),
  pasa(v, q) {
    const t = plano(v.title), d = v.dur || 0, vivo = /\b(live|en vivo|vivo|concierto|unplugged|session|sesion|ao vivo)\b/.test(t), cov = /\b(cover|version de|tributo)\b/.test(t), kar = /\b(karaoke|instrumental|pista)\b/.test(t);
    if (FIL.tipo === "vivo" && !vivo || FIL.tipo === "cover" && !cov || FIL.tipo === "karaoke" && !kar || FIL.tipo === "letra" && !/\b(letra|lyric|lyrics|lyric video)\b/.test(t) || FIL.tipo === "oficial" && (vivo || cov || kar || /\b(reaction|reaccion|tutorial|remix|sped up|slowed|nightcore|8d|bass boosted)\b/.test(t))) return false;
    if (FIL.dur && d && (FIL.dur === "c" && d > 180 || FIL.dur === "m" && (d < 180 || d > 330) || FIL.dur === "l" && d < 330)) return false; if (FIL.chart && !v.chart) return false;
    if (FIL.exacta) { const x = " " + plano(v.title + " " + (v.artist || "") + " " + (v.channel || "")) + " "; if (!plano(q).split(" ").every(w => x.includes(" " + w + " "))) return false } return true;
  },
  dibuja() {
    const c = (k, v, t) => h("button", { type: "button", c: FIL[k] === v ? "on" : "", onclick: () => { FIL[k] = typeof v === "boolean" ? !FIL[k] : v; FIL.dibuja(); search() } }, t);
    $("#fil").replaceChildren(h("div", { c: "chips" }, [["", "Todo"], ["album", "💿 Álbum"], ["oficial", "🎬 Original"], ["letra", "📝 Con letra"], ["vivo", "🎪 En vivo"], ["cover", "🎭 Covers"], ["karaoke", "🎙️ Pistas"]].map(([v, t]) => c("tipo", v, t)), c("chart", FIL.chart ? true : false, "★ Solo con formato USDB")), h("div", { c: "chips" }, [["", "Cualquier duración"], ["c", "Menos de 3 min"], ["m", "3 a 5 min"], ["l", "Más de 5 min"]].map(([v, t]) => c("dur", v, t)), c("exacta", FIL.exacta ? true : false, "🎯 Coincidencia exacta")));
    const l = $$("#fil .chips:last-child button"); l[4].className = FIL.exacta ? "on" : ""; [...$$("#fil .chips:first-child button")].pop().className = "usdb" + (FIL.chart ? " on" : "");
  }
};
FIL.dibuja();

/* ---------- portada ---------- */
const irA = t => $(`#tabs [data-t=${t}]`).click(), modo = m => { set({ modo: m }); irA(m === "cantar" ? "buscar" : "tocar") };
$("#logo").parentNode.onclick = () => irA("portada");
function portada() {
  document.body.classList.add("enportada"); $("#home").scrollTop = 0; const p = yo(), mia = CHIBI.de(p), op = (k, g, an, t, d, fn, c = "") => h("button", { c: "puerta " + c, onclick: fn }, CHIBI.el(k, g, an, 118), h("b", {}, t), h("small", {}, d)), ch = (ic, t, fn) => h("button", { c: "senda", onclick: fn }, KW(ic), h("b", {}, t)), lg = h("div", { c: "plogo" }); lg.innerHTML = LOGO;
  $("#portada").replaceChildren(h("div", { c: "ptitulo" }, lg, h("h1", {}, "FXstars"), h("p", {}, uno([`¡Hola, ${p.name}! ¿Qué hacemos hoy?`, `${p.name}, el bosque te estaba esperando`, `Volviste, ${p.name}. Afinemos los grillos`]))),
    h("div", { c: "puertas" }, op(mia, "canta", "baila", "Cantar", "Karaoke con puntaje", () => modo("cantar"), "rosa"), op("rana", "feliz", "salta", "Tocar", "Ukelele o guitarra con acordes", () => modo("tocar"), "verde"), op("gorra", "canta", "baila", "Cantar y tocar", "Las dos cosas a la vez", () => modo("ambas"), "lila")),
    h("div", { c: "line soy" }, h("button", { onclick: () => quienSos() }, AVA.cara(p), h("b", {}, p.id ? `Soy ${p.name}` : "Sin perfil"), h("small", {}, "Cambiar"))),
    h("details", { c: "mas" }, h("summary", {}, "Más cosas para hacer"), h("div", { c: "sendas" }, ch("libro", "Aprender música", () => { TOC.v = "aprender"; irA("tocar") }), ch("diana", "Afinar el instrumento", () => { TOC.v = "afinar"; irA("tocar") }), ch("lira", "Afinar la voz", () => irA("afinar")), ch("cesta", "Mis carpetas", () => irA("carpetas")), ch("corona", "Ranking", () => irA("ranking")), ch("caracola", "Mis grabaciones", () => irA("grabaciones")), ch("conejo", "Perfiles", () => irA("perfiles")), ch("hongo", "Ajustes", () => irA("ajustes")))),
    h("div", { c: "ronda", "aria-hidden": "true" }, CHIBI.lista.map((k, i) => { const e = CHIBI.el(k, "normal", "baila", 84); e.style.animationDelay = `${-i * .17}s`; return e })));
}

/* ---------- inicio y carpetas ---------- */
const niveles = () => { const el = h("div", { c: "niv" }), dib = () => el.replaceChildren(...Object.entries(S.niveles).map(([k, n]) => h("button", { type: "button", c: S.level === k ? "on" : "", title: n.texto, onclick: () => { set({ level: k }); dib() } }, h("i", {}, KWN[k] ? KW(KWN[k]) : n.icono), h("b", {}, n.nombre), h("small", {}, { calentar: "con acercarte alcanza", facil: "perdona bastante", normal: "hay que afinar", dificil: "casi sin margen", experto: "solo clavadas" }[k])))); dib(); return el };
const DIF = ["", "Fácil", "Medio", "Bravo"];
/* tapas del catálogo: se piden recién cuando la tarjeta está por verse */
const TAPAS = new IntersectionObserver(l => l.forEach(x => { if (!x.isIntersecting) return; TAPAS.unobserve(x.target); const e = x.target, t = e.tema; api("tapa", { a: t.artist, t: t.title }).then(d => { if (!d.thumb) return; e.tapa = d; const i = new Image(); i.onload = () => { const m = e.querySelector(".im"); m.style.backgroundImage = `url("${encodeURI(d.thumb)}")`; m.classList.remove("sin"); m.classList.add("vino") }; i.src = d.thumb }).catch(() => 0) }), { rootMargin: "300px" });
const temaC = t => { const e = h("button", { c: "card tapa", onclick: () => { chat(false); e.tapa && e.tapa.id ? start({ id: e.tapa.id, title: t.title, song: t.title, artist: t.artist, thumb: e.tapa.thumb }) : cantar(t.artist, t.title) } }, h("div", { c: "im disco sin", style: `--s:url("${CHIBI.url(CHIBI.lista[[...t.title].reduce((a, c) => a + c.charCodeAt(0), 0) % 12], "canta")}")` }, h("em", {}, DIF[t.dif])), h("strong", {}, t.title), h("span", {}, t.artist)); e.tema = t; TAPAS.observe(e); return h("div", { c: "wrap" }, e) };
const cantar = (a, t) => { chat(false); startChart({ artist: a, title: t, path: null }) };
const ejC = e => h("button", { c: "poster ej", onclick: () => start({ id: e.id, title: e.title, artist: "Calentar motores" }) }, h("i", {}, KW("brote")), h("strong", {}, e.title), h("span", {}, e.texto));
const carpC = (ic, t, n, fn) => h("button", { c: "carp", onclick: fn }, h("i", {}, ic), h("b", {}, t), h("small", {}, n));
async function inicio(r) {
  const n = inicio.n = (inicio.n || 0) + 1;
  r.append(h("div", { c: "hero" }, AVA.el(yo(), "canta", "baila", 150), h("div", {}, h("h2", {}, uno(["Había una vez una voz…", "El bosque te escucha", "¿Quién canta primero?", "Que florezca esa voz"])), elegirModo(), elegirJuego(), elegirRival(), h("p", {}, "Elegí el nivel y un tema. " + uno(KAO)), niveles()), CHIBI.el(uno(CHIBI.lista), "feliz", "salta", 120)));
  const p = prof(S.mics[0].on ? 0 : 1).id, d = await api("temas", { p: p || "" }).catch(() => null); if (n !== inicio.n || r.dataset.q) return;
  const fv = favDe(); if (fv.length) r.append(h("h3", {}, KW("corazon"), `Favoritas de ${yo().name}`), h("div", { c: "grid" }, fv.slice(0, 12).map(card)));
  if (recent.length) r.append(h("h3", {}, KW("reloj"), "Cantadas hace poco"), h("div", { c: "grid" }, recent.slice(0, 8).map(x => card({ ...x, song: x.title }))));
  if (d) r.append(h("h3", {}, KW("diana"), d.voz ? `Para tu voz de ${d.voz.tipo.toLowerCase()}` : "Para arrancar", h("small", {}, d.voz ? "según lo que cantaste" : "cuando cantes un poco, esta lista se acomoda a tu voz")), h("div", { c: "grid discos" }, d.temas.map(temaC)));
  r.append(h("h3", {}, KW("cesta"), "Por género"), h("div", { c: "carps" }, Object.entries(S.generos).map(([k, x]) => carpC(KW(KWG[k]), x.name, `${x.n} temas`, () => { carp = k; $("#tabs [data-t=carpetas]").click() }))));
}
const vacio = (k, t) => h("div", { c: "vacio" }, CHIBI.el(k, "susto", "respira", 130), h("p", {}, t));
let carp = null;
async function carpetas() {
  const v = $("#carpetas"), n = carpetas.n = (carpetas.n || 0) + 1, volver = h("button", { onclick: () => { carp = null; carpetas() } }, "← Todas las carpetas"); $("#home").scrollTop = 0;
  if (carp && S.generos[carp]) { const x = S.generos[carp], l = await api("temas", { g: carp }).catch(() => []), ej = carp === "calentar" ? await api("ejercicios").catch(() => []) : []; if (n !== carpetas.n) return; return v.replaceChildren(volver, h("h3", {}, KW(KWG[carp]), x.name, h("small", {}, carp === "duetos" ? "Se reparten la letra con dos micrófonos, o con uno solo en «Turnos»." : "")), ...ej.length ? [h("h4", {}, "Ejercicios"), h("div", { c: "posters" }, ej.map(ejC)), h("h4", {}, "Temas fáciles")] : [], h("div", { c: "grid discos" }, l.map(temaC))) }
  const c = S.carpetas.find(x => x.id === carp);
  if (c) {
    const nom = h("input", { type: "text", value: c.name, maxLength: 32, "aria-label": "Nombre de la carpeta", onchange: e => send({ c: "carpeta", id: c.id, name: e.target.value }) }), ic = h("input", { type: "text", value: c.icon, "aria-label": "Ícono de la carpeta", style: "width:64px;text-align:center", onchange: e => { const x = primera(e.target.value); x && send({ c: "carpeta", id: c.id, icon: x }) } });
    return v.replaceChildren(volver, h("div", { c: "line tcarp" }, ic, nom, c.songs.length ? h("button", { c: "go", onclick: () => { queue.push(...c.songs); drawQueue(); next() } }, "Cantar todas") : null, h("button", { c: "quiet", onclick: e => { if (!e.target.dataset.s) { e.target.dataset.s = 1; e.target.textContent = "¿Seguro? Tocá otra vez"; return } send({ c: "carpeta", id: c.id, a: "borrar" }); carp = null } }, "Borrar carpeta")),
      c.songs.length ? h("div", { c: "grid" }, c.songs.map(x => { const w = card(x); w.append(h("button", { c: "sacar", title: "Sacar de la carpeta", "aria-label": "Sacar de la carpeta", onclick: () => send({ c: "carpeta", id: c.id, a: "quitar", v: x }) }, "×")); return w })) : vacio("perrito", "Está vacía. Buscá un tema y tocá 📁 en su tarjeta."));
  }
  const fav = favDe(), quienes = () => h("div", { c: "cant" }, S.profiles.map(x => h("button", { c: x.id === yo().id ? "on" : "", style: `--c:${x.color}`, onclick: () => { canta(S.mics[0].on ? 0 : 1, x.id); carpetas() } }, AVA.el(x, "normal", "", 46), h("span", {}, h("b", {}, x.name), h("small", {}, `${S.carpetas.filter(k => k.p === x.id).length} carpetas · ${S.favs.filter(k => k.p === x.id).length} favoritas`)))));
  if (carp === "favs") return v.replaceChildren(volver, h("h3", {}, KW("corazon"), `Favoritas de ${yo().name}`), fav.length ? h("div", { c: "grid" }, fav.map(card)) : vacio("michi", "Todavía no hay favoritas. Tocá ♡ en una canción."));
  carp = null; v.replaceChildren(h("h3", {}, "¿De quién?", h("small", {}, "cada perfil tiene lo suyo")), quienes(), h("h3", {}, `Carpetas de ${yo().name}`), h("div", { c: "carps" }, carpC(KW("corazon"), "Favoritas", `${fav.length} ${fav.length === 1 ? "tema" : "temas"}`, () => { carp = "favs"; carpetas() }), carpDe().map(x => carpC(x.icon, x.name, `${x.songs.length} ${x.songs.length === 1 ? "tema" : "temas"}`, () => { carp = x.id; carpetas() })), carpC(KW("cesta"), "Nueva carpeta", "Con el nombre que quieras", () => { carpetas.abre = true; send({ c: "carpeta", a: "nueva", p: yo().id }) })),
    h("h3", {}, "Por género y ocasión"), h("div", { c: "carps" }, Object.entries(S.generos).map(([k, x]) => carpC(KW(KWG[k]), x.name, `${x.n} temas`, () => { carp = k; carpetas() }))));
}
{ const f = H.settings; H.settings = m => { f(m); if ($("#carpetas").classList.contains("on") && (m.carpeta !== undefined || carp)) { if (carpetas.abre && m.carpeta) { carpetas.abre = false; carp = m.carpeta } if (!/INPUT/.test(document.activeElement.tagName) || m.carpeta) carpetas() } } }
function guardar(v) {
  const x = { ...v, title: v.song || v.title }, c = () => $("#cal").remove(), nom = h("input", { type: "text", placeholder: "Nombre de la carpeta nueva", maxLength: 32, style: "flex:1" });
  modal(`Guardar en una carpeta de ${yo().name}`, carpDe().length ? h("div", { c: "cant alto" }, carpDe().map(k => { const ya = k.songs.some(s => s.id === v.id); return h("button", { c: ya ? "on" : "", onclick: () => { send({ c: "carpeta", id: k.id, a: ya ? "quitar" : "agregar", v: x }); c(); toast(ya ? `Quitada de ${k.name}` : `Guardada en ${k.name}`) } }, h("i", {}, k.icon), h("span", {}, h("b", {}, k.name), h("small", {}, ya ? "Ya está: tocá para quitarla" : `${k.songs.length} temas`))) })) : null,
    h("div", { c: "line" }, nom, h("button", { c: "go", onclick: () => { send({ c: "carpeta", a: "nueva", p: yo().id, name: nom.value || "Mi carpeta", v: x }); c(); toast("Carpeta creada") } }, "Crear")), h("div", { c: "line" }, h("button", { c: "quiet", onclick: c }, "Cerrar")));
}

/* ---------- varios con un micrófono ---------- */
function turnos() {
  let el = S.grupo.filter(x => S.profiles.some(p => p.id === x)); const li = h("div", { c: "cant alto" }), ok = h("button", { c: "go", onclick: () => { set({ grupo: el, turnos: true }); $("#cal").remove(); dock(); toast(`¡A cantar por turnos! ${el.length} cantantes`); tabAj() } }, ""), tabAj = () => $("#ajustes").classList.contains("on") && settings();
  const dib = () => { li.replaceChildren(...S.profiles.map(p => { const k = el.indexOf(p.id); return h("button", { c: k >= 0 ? "on" : "", style: `--c:${p.color}`, onclick: () => { el = k >= 0 ? el.filter(x => x !== p.id) : el.length < 6 ? [...el, p.id] : el; dib() } }, h("i", {}, AVA.cara(p)), h("span", {}, h("b", {}, p.name), h("small", {}, k >= 0 ? `Turno ${k + 1}` : "Tocá para que juegue"))) }), h("button", { onclick: () => { el = [...el, nuevo()]; dib(); toast("Creado. El nombre se cambia en Perfiles.") } }, h("i", {}, "+"), h("span", {}, h("b", {}, "Agregar a alguien")))); ok.disabled = el.length < 2; ok.textContent = el.length < 2 ? "Elegí al menos dos" : `Jugar entre ${el.length}` };
  modal("Turnos con un micrófono", h("p", {}, "La letra se reparte y cada uno tiene su color. Se pasan el micrófono y cada persona suma lo suyo."), li, h("div", { c: "line" }, ok, S.turnos ? h("button", { onclick: () => { set({ turnos: false }); $("#cal").remove(); dock(); tabAj() } }, "Volver a uno solo") : null, h("button", { c: "quiet", onclick: () => $("#cal").remove() }, "Cerrar"))); dib();
}

/* ---------- análisis ---------- */
const GR = [["Sin cantar", "#dcd3c0"], ["Lejos", "#eda3b0"], ["Cerca", "#f6c98d"], ["Bien", "#d3e2b0"], ["Clavadas", "#9ccf92"]];
const notasB = n => { const t = n.reduce((a, b) => a + b, 0); return t ? h("div", { c: "nb" }, h("div", {}, n.map((x, i) => x ? h("i", { style: `flex:${x};background:${GR[i][1]}`, title: `${GR[i][0]}: ${x}` }) : null)), h("p", {}, n.map((x, i) => h("span", {}, h("u", { style: `background:${GR[i][1]}` }), `${GR[i][0]} ${num(x)}`)))) : null };
function vozPanel(v, p) {
  if (!v) return h("div", { c: "panel" }, h("h3", {}, " Tu voz"), h("p", {}, "Con una o dos canciones enteras te digo qué tipo de voz tenés, en qué notas afinás mejor y qué temas te quedan."));
  const ks = Object.keys(v.hist).map(Number), a = Math.min(...ks, v.lo), b = Math.max(...ks, v.hi), mx = Math.max(...Object.values(v.hist).map(x => x[0]));
  return h("div", { c: "panel" }, h("h3", {}, " ", v.sub ? v.sub[0] : v.tipo, v.cerca && !v.sub ? h("small", {}, ` cerca de ${v.cerca.toLowerCase()}`) : null), h("p", {}, v.sub ? v.sub[1] + " " : "", v.texto + (v.seguro < 70 ? " Es una primera idea: se afina con cada tema que cantás." : "")),
    h("div", { c: "hist" }, Array.from({ length: b - a + 1 }, (_, i) => { const x = v.hist[a + i] || [0, 0], m = v.mejor && a + i >= v.mejor.n && a + i < v.mejor.n + 5; return h("div", { c: m ? "m" : "", title: `${nota8(a + i)}: ${Math.round(x[0])} s, ${x[0] ? Math.round(100 * x[1] / x[0]) : 0} % afinado` }, h("i", { style: `height:${x[0] / mx * 100}%` }, h("u", { style: `height:${x[0] ? x[1] / x[0] * 100 : 0}%` })), h("small", {}, (a + i) % 12 === 0 || i === 0 ? nota8(a + i) : "")) })),
    h("p", {}, "Alto: cuánto cantaste cada nota. Verde: la parte afinada."),
    h("dl", {}, [["Tu rango", `${v.grave} a ${v.aguda}`], v.mejor ? ["Donde mejor afinás", `${v.mejor.a} a ${v.mejor.b} (${v.mejor.pct} %)`] : null, v.peor ? ["Donde más te cuesta", `${v.peor.a} a ${v.peor.b} (${v.peor.pct} %)`] : null].filter(Boolean).map(([a, b]) => [h("dt", {}, a), h("dd", {}, b)])), v.tabla ? vozMas(v) : null);
}
/* comparación con cada tipo de voz y palabras que usan los profes y los coros */
const VOCAB = [["Extensión", "Todas las notas que te salen, aunque alguna salga fea."], ["Tesitura", "Las notas donde cantás cómodo. Pesa más que la nota más aguda para saber qué voz sos."], ["Timbre o color", "Lo que hace que tu voz sea tuya: clara u oscura, brillante o aterciopelada."], ["Timbrada", "Con brillo o «mordiente»: se escucha aunque no grites. Lo contrario es destimbrada, con aire."], ["Voz de pecho", "La de hablar: llena y fuerte, en los graves y medios."], ["Voz de cabeza", "Más liviana, para los agudos. Vibra arriba."], ["Voz mixta", "Mezcla de pecho y cabeza, para subir sin que se note el cambio."], ["Pasaje", "Las notas donde la voz cambia de pecho a cabeza y a veces se quiebra."], ["Falsete", "Muy liviano y con aire, por encima de tu voz normal."], ["Contratenor", "Hombre que canta en la zona de las contraltos o mezzos, con cabeza o falsete."], ["Cuerda", "Cada grupo del coro: sopranos, contraltos, tenores y bajos."]];
function vozMas(v) {
  const A = 36, B = 88, px = m => `${clamp((m - A) / (B - A), 0, 1) * 100}%`, barra = (a, b, c) => h("i", { c, style: `left:${px(a)};width:calc(${px(b)} - ${px(a)})` });
  return h("div", { c: "vmas" }, h("h4", {}, "Vos y cada tipo de voz"),
    h("div", { c: "vtab" }, [...v.tabla].reverse().map(x => h("div", { c: x.n === v.tipo ? "yo" : "" }, h("b", {}, x.n), h("div", {}, barra(x.a, x.b, "ref"), barra(v.lo, v.hi, "mia")), h("small", {}, `${x.na} a ${x.nb}`)))),
    h("p", { c: "min" }, "Claro: lo típico de esa voz. Rosa: lo que cantaste vos. Do4 es el do central; algunos libros lo llaman Do3."),
    h("p", {}, `Cubrís ${String(v.octavas).replace(".", ",")} octavas. En un coro irías con ${v.cuerda === "sopranos" || v.cuerda === "contraltos" ? "las" : "los"} ${v.cuerda}. Cantás ${v.zonas[0]} % en tu zona grave, ${v.zonas[1]} % en la media y ${v.zonas[2]} % en la aguda.`),
    h("p", { c: "min" }, "Sale solo de las notas que cantaste. Para clasificar de verdad una voz, un profe escucha también el timbre y el pasaje. En pop, rock o folklore estas etiquetas son una guía, no una regla."),
    h("details", {}, h("summary", {}, "Diccionario de la voz"), h("dl", { c: "vdic" }, VOCAB.flatMap(([a, b]) => [h("dt", {}, a), h("dd", {}, b)]))));
}
const filaTema = x => { const t = x.notas.reduce((a, b) => a + b, 0); return h("button", { c: "tema", title: "Cantarla", onclick: () => start({ id: x.song, title: x.title, song: x.title, artist: x.artist, thumb: x.thumb }) }, h("span", {}, h("b", {}, x.title), h("small", {}, `${x.artist} · ${x.n} ${x.n === 1 ? "vez" : "veces"}` + (t ? ` · ${Math.round(100 * (x.notas[3] + x.notas[4]) / t)} % de notas bien · racha ${x.racha}` : ""))), h("em", {}, x.best ? num(x.best) : "–")) };

/* ---------- asistente ---------- */
function accion(a) {
  const ir = t => { if (view === "sing") quit(); $(`#tabs [data-t=${t}]`).click() };
  if (a[0] === "?") return preguntar(a.slice(1)); const [k, v] = [a.split(":")[0], a.slice(a.indexOf(":") + 1)]; if (k === "cantar") { const [x, y] = v.split("|"); return cantar(x, y) } chat(false);
  if (k === "tab") ir(v); if (k === "aj") { stab = v; ir("ajustes") } if (k === "carpeta") { carp = v; ir("carpetas") } if (k === "calentar") { carp = "calentar"; ir("carpetas") } if (k === "turnos") turnos(); if (k === "tour") { ir("buscar"); setTimeout(tour, 80) } if (k === "calibrar") { if (view === "sing") quit(); calib(S.mics[0].on ? 0 : 1) }
}
function chat(ver) {
  const c = $("#chat"); c.hidden = !ver; document.body.classList.toggle("conchat", !!ver); if (!ver) return;
  if (!c.firstChild) { const q = h("input", { type: "text", id: "cq", placeholder: "Preguntame lo que quieras", "aria-label": "Tu pregunta", autocomplete: "off" }); c.append(h("header", {}, hada("baila"), h("div", {}, h("b", {}, "Melisa"), h("small", {}, "El hada que te ayuda")), h("button", { c: "quiet", "aria-label": "Cerrar", onclick: () => chat(false) }, "×")), h("div", { id: "clog" }), h("form", { onsubmit: e => { e.preventDefault(); const x = q.value.trim(); q.value = ""; x && preguntar(x) } }, q, h("button", { c: "go" }, "Enviar"))); dice({ t: "¡Hola! " + KAO[0] + " Preguntame cómo se usa la app, tus puntajes, tu voz, o pedime un cambio, como «poné nivel difícil».", b: [["Empezar el recorrido", "tour"], ["¿Qué voz tengo?", "?¿Qué tipo de voz tengo?"], ["¿Cómo vengo?", "?¿Cómo vengo?"], ["¿Qué canto?", "?Recomendame canciones"]] }) }
  if (!MOV) $("#cq").focus();
}
const dice = (a, yo) => { const l = $("#clog"); l.append(h("div", { c: yo ? "yo" : "el" }, h("p", {}, a.t), (a.b || []).length ? h("div", { c: "chips" }, a.b.map(([t, k]) => h("button", { type: "button", onclick: () => accion(k) }, t))) : null)); l.scrollTop = l.scrollHeight };
async function preguntar(q) { HUEVO.texto(q); dice({ t: q }, 1); try { dice(await api("ayuda", { q, p: prof(S.mics[0].on ? 0 : 1).id || "" })) } catch (e) { dice({ t: "Se me cortó el cable (×_×). Probá de nuevo." }) } }
$("#hada").onclick = () => HUEVO.hada() || chat($("#chat").hidden);
const PASOS = [["#q", "Buscá un tema", "Escribí el tema o el artista, o pegá un link de YouTube. Después lo tocás y arranca solo."], [".niv", "Elegí tu nivel", "Cada nivel pide más exactitud. La meta para aprobar se calcula con tus últimas canciones y lo difícil del tema. Si recién empezás: «Calentar motores»."], ["#dock .mic", "Quién canta", "Tocá el ícono para elegir a la persona. La barrita se mueve cuando te escucha."], ["#bTur", "¿Son varios?", "Con «Turnos» se pasan un solo micrófono: la letra se reparte y cada uno suma lo suyo."], ["#tabs [data-t=carpetas]", "Carpetas", "Temas por género, duetos, ejercicios para calentar y tus propias carpetas."], ["#tabs [data-t=afinar]", "Afinar", "Un afinador para tu voz, instrumentos, acordes y un examen que te dice qué notas tenés más fuertes."], ["#tabs [data-t=perfiles]", "Tu voz y tus récords", "Ahí ves qué voz tenés, dónde afinás mejor y cada canción que cantaste."], ["#hada", "Y yo estoy acá", "Preguntame lo que quieras, cuando quieras."]];
function tour(i = 0) {
  const v = $("#tour"); if (v) v.remove(); const p = PASOS[i]; if (!p) return calibYa(); const e = $(p[0]); if (!e) return tour(i + 1); e.scrollIntoView({ block: "nearest" }); const r = e.getBoundingClientRect(), ab = r.top < innerHeight / 2;
  document.body.append(h("div", { id: "tour" }, h("div", { c: "luz", style: `left:${r.left - 8}px;top:${r.top - 8}px;width:${r.width + 16}px;height:${r.height + 16}px` }), h("div", { c: "globo", style: `left:${clamp(r.left, 12, Math.max(12, innerWidth - 372))}px;` + (ab ? `top:${r.bottom + 22}px` : `bottom:${innerHeight - r.top + 22}px`) }, hada("baila"), h("div", {}, h("b", {}, p[1]), h("p", {}, p[2]), h("div", { c: "line" }, h("button", { c: "go", onclick: () => tour(i + 1) }, i < PASOS.length - 1 ? `Seguir (${i + 1}/${PASOS.length})` : "¡Listo!"), h("button", { c: "quiet", onclick: () => $("#tour").remove() }, "Cerrar"))))));
}
const calibYa = () => (S.calib || []).some(x => x) || toast("Último consejo: calibrá el micrófono en Ajustes.");

/* ---------- resultados ---------- */
const GANA = [["¡APROBADO!", "ヽ(★ω★)ノ"], ["¡ESTRELLA DE ROCK!", "🤘"], ["¡LA GENTE DELIRA!", "🏟️"], ["¡OTRA, OTRA!", "👏"]], PIERDE = [["UY…", "(╥﹏╥)"], ["SILENCIO INCÓMODO", "🦗"], ["EL PÚBLICO SE FUE", "🚪"], ["MEJOR EN LA DUCHA", "🚿"]];
function result(m) {
  S = m.settings; recent = [{ id: m.song.id, title: m.song.title, artist: m.song.artist, thumb: m.song.thumb, best: Math.max(0, ...m.res.map(r => r.score)) }, ...recent.filter(x => x.id !== m.song.id && !String(m.song.id).startsWith("ej_"))]; if (String(m.song.id).startsWith("ej_")) recent.shift();
  const R = $("#res"), n = m.res.length, mx = Math.max(...m.res.map(r => r.score)), gs = m.res.filter(r => r.score === mx), ok = m.res.some(r => r.ok), est = Math.max(...m.res.map(r => r.stars)), nv = S.niveles[m.nivel], pf = r => S.profiles.find(p => p.id === r.pid) || { name: "Invitado", icon: "🎤", color: S.colors[r.mic] }, [tt, kk] = uno(ok ? GANA : PIERDE);
  R.hidden = false; R.scrollTop = 0; $("#pause").hidden = true; $("#mix").hidden = true; $("#skip").hidden = true; R.className = ok ? "gana" : "pierde"; SND.redoble(1.6); clearTimeout(result.t); result.t = setTimeout(() => { if (R.hidden) return; R.classList.add("ya"); const lo = m.res.find(r => r.liga && liga(r.liga.p).k > liga(r.liga.antes).k), rec = m.res.find(r => r.record && r.prev != null && r.ok), gr = m.res.find(r => r.ok && r.stars >= 4), q = lo || rec || gr; if (q) festejo(pf(q), lo ? `¡Subiste a ${liga(lo.liga.p).n}!` : rec ? `Récord nuevo: ${num(rec.score)}` : `${num(gr.score)} puntos. ¡Qué voz!`); else SND.fin(ok, est) }, 1750); HUEVO.final(m, ok);
  R.replaceChildren(h("div", { c: "conf", "aria-hidden": "true" }, Array.from({ length: ok ? 46 : 14 }, (_, i) => h("i", { style: `left:${(i * 53) % 100}%;animation-delay:${(i * 137 % 2600) / 1000}s;--g:${i % 2 ? 1 : -1};`  }, KW(uno(ok ? ["sakura", "estrella", "corazon", "corona"] : ["nube", "hongo", "nube"]))))),
    h("div", { c: "cab" }, AVA.el(pf(gs[0]), ok ? "amor" : "llora", ok ? "salta" : "tiembla", 170), h("div", {}, h("div", { c: "bum" }, h("b", {}, n > 1 ? (gs.length > 1 ? "¡EMPATE!" : `¡GANA ${pf(gs[0]).name.toUpperCase()}!`) : tt), h("span", {}, uno(STICK[ok ? 6 : 2])[2])), h("p", {}, `${m.song.title} · ${m.song.artist}`), h("p", { c: "min" }, nv.nombre + (n < 2 ? ` · tu meta era ${num(m.res[0].pasa)}. ${m.res[0].meta.texto}` : " · cada uno con su meta")))),
    h("div", { c: "foot" }, queue.length ? h("button", { c: "go", onclick: next }, `Siguiente: ${queue[0].song || queue[0].title}`) : null, h("button", { c: queue.length ? "" : "go", onclick: () => start(last) }, "Cantarla otra vez"), h("button", { onclick: quit }, "Elegir otra"), h("button", { onclick: () => { quit(); irA("portada") } }, "Inicio"), m.graba ? h("div", { id: "grab", "data-id": m.song.id, role: "status" }, "Guardando tu grabación…") : null),
    h("div", { c: "who" }, m.res.map(r => { const p = pf(r), el = h("div", { c: "n" }, "0"), t0 = performance.now(), f = () => { const a = Math.min(1, (performance.now() - t0) / 1700); el.textContent = num(r.score * (1 - Math.pow(1 - a, 3))); if (a < 1) requestAnimationFrame(f) }; f();
      return h("div", { c: "sc", style: `--c:${p.color}` }, h("div", { c: "sello " + (r.ok ? "si" : "no") }, r.ok ? "APROBADO" : "NO PASÓ"), h("b", { c: "quien" }, AVA.con(p) ? h("span", { c: "ic mini" }, AVA.cara(p)) : p.icon, " ", p.name), el, h("div", { c: "stars", title: r.stars + " de 5" }, "★".repeat(r.stars), h("s", {}, "★".repeat(5 - r.stars))), h("div", { c: "rk" }, r.rank, " ", r.record && r.score ? h("span", { c: "new" }, r.prev == null ? "Primer puntaje" : "Récord nuevo") : null, r.ok ? null : h("small", {}, ` Te faltaron ${num(r.pasa - r.score)}`)), ligaRes(r), dueloRes(r), notasB(r.notas),
        h("dl", {}, [["Afinación", r.acc + " %"], ["Tu meta", num(r.pasa)], ["Cantaste", r.sang + " % de las notas que sonaron"], ["Mejor racha", `${r.racha} notas · ${r.combo} ${r.combo === 1 ? "verso" : "versos"}`], ["Versos perfectos", `${r.perfect} de ${r.lines}`], ["Notas doradas", `${r.gold} de ${r.golds}`], r.xp ? ["Experiencia", "+" + r.xp] : null].filter(Boolean).map(([a, b]) => [h("dt", {}, a), h("dd", {}, b)])),
        h("h4", {}, "Consejos"), h("ul", { c: "cons" }, r.consejos.map(c => h("li", {}, h("i", {}, c.i), c.t)))) }), ),
    h("div", { c: "cols" }, m.res.map(r => vozPanel(r.voz, pf(r)))), ...m.res.filter(r => r.temas.length).slice(0, 2).map(r => h("div", {}, h("h3", {}, `🎯 Para la voz de ${pf(r).name}`), h("div", { c: "grid discos" }, r.temas.map(temaC)))),
    ...m.rank.length ? [h("h3", {}, "🏆 Mejores en este tema"), h("table", {}, m.rank.filter(x => x.v > 1).map((x, i) => { const p = S.profiles.find(q => q.id === x.profile); return h("tr", {}, h("td", {}, i + 1), h("td", {}, p ? p.icon + " " + p.name : "Perfil borrado"), h("td", {}, h("b", {}, num(x.score))), h("td", {}, nivI(x.level)), h("td", { c: "fecha" }, cuando(x.t))) }))] : []);
}

