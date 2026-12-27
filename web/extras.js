"use strict";
/* Inicio, carpetas, filtros, turnos, análisis de voz, asistente, recorrido y resultados. */
const KAO = ["ヽ(•‿•)ノ", "(づ｡◕‿‿◕｡)づ", "♪ヽ(´▽｀)/", "(☞ﾟヮﾟ)☞", "ᕕ(ᐛ)ᕗ", "(ﾉ◕ヮ◕)ﾉ", "ʕ•ᴥ•ʔ", "(•̀ᴗ•́)و"];
const espera = () => uno(["Buscando en el cajón de los discos…", "Afinando la búsqueda…", "Preguntándole al DJ…"]) + " " + uno(KAO);
const EMG = { nacional: "🎸", pop: "🫧", balada: "💔", cumbia: "🪇", latino: "🌴", rock: "🤘", popen: "🌟", disney: "🏰", ochenta: "📼", folclore: "🧉", gritar: "🌋", duetos: "👯", calentar: "🔥" };

/* ---------- Miqui, el micrófono ---------- */
const miqui = (an = "") => { const d = h("span", { c: "mq " + an }); d.innerHTML = `<svg viewBox="0 0 120 150" aria-hidden="true"><g class="cu"><path d="M43 82 L52 138 Q60 146 68 138 L77 82Z" fill="#2aa8ff" stroke="#0d0a1e" stroke-width="5" stroke-linejoin="round"/><path class="b1" d="M45 98 Q22 96 16 76" fill="none" stroke="#0d0a1e" stroke-width="7" stroke-linecap="round"/><path class="b2" d="M75 98 Q98 96 104 76" fill="none" stroke="#0d0a1e" stroke-width="7" stroke-linecap="round"/><circle cx="60" cy="48" r="38" fill="#ffe600" stroke="#0d0a1e" stroke-width="5"/><path d="M27 34 H93 M22 48 H98 M27 62 H93 M44 14 V82 M60 10 V86 M76 14 V82" stroke="#0d0a1e" stroke-opacity=".16" stroke-width="3"/><rect x="38" y="78" width="44" height="13" rx="5" fill="#ff2e74" stroke="#0d0a1e" stroke-width="5"/><g class="oj"><ellipse cx="46" cy="44" rx="8" ry="10" fill="#fff" stroke="#0d0a1e" stroke-width="3.5"/><ellipse cx="74" cy="44" rx="8" ry="10" fill="#fff" stroke="#0d0a1e" stroke-width="3.5"/><circle cx="48" cy="46" r="4" fill="#0d0a1e"/><circle cx="72" cy="46" r="4" fill="#0d0a1e"/></g><path class="bo" d="${an.includes("triste") ? "M48 69 Q60 58 72 69" : "M46 60 Q60 78 74 60 Z"}" fill="${an.includes("triste") ? "none" : "#ff2e74"}" stroke="#0d0a1e" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/></g></svg>`; return d };
$("#miqui").append(miqui(), h("b", {}, "?"));
{ const D = "🎵🎶⭐🎤🎧💥🎸🎹⚡🎺💫🥁🪩🎷"; const l = [...D]; $("#fondo").append(h("div", { c: "rayos" }), h("div", { c: "puntos" }), ...Array.from({ length: 16 }, (_, i) => h("i", { style: `left:${(i * 37 + 5) % 100}%;font-size:${22 + (i * 13) % 34}px;animation-duration:${17 + (i * 7) % 16}s;animation-delay:-${(i * 11) % 30}s` }, i % 5 === 4 ? KAO[i % KAO.length] : l[i % l.length]))) }

/* ---------- filtros de búsqueda ---------- */
const plano = s => (s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^\w\s]/g, " ").replace(/\s+/g, " ").trim();
const FIL = {
  tipo: "", dur: "", chart: false, exacta: false, mas: () => ({ vivo: " en vivo", cover: " cover", karaoke: " karaoke", letra: " letra", oficial: " video oficial" }[FIL.tipo] || ""),
  pasa(v, q) {
    const t = plano(v.title), d = v.dur || 0, vivo = /\b(live|en vivo|vivo|concierto|unplugged|session|sesion|ao vivo)\b/.test(t), cov = /\b(cover|version de|tributo)\b/.test(t), kar = /\b(karaoke|instrumental|pista)\b/.test(t);
    if (FIL.tipo === "vivo" && !vivo || FIL.tipo === "cover" && !cov || FIL.tipo === "karaoke" && !kar || FIL.tipo === "letra" && !/\b(letra|lyric|lyrics|lyric video)\b/.test(t) || FIL.tipo === "oficial" && (vivo || cov || kar || /\b(reaction|reaccion|tutorial|remix|sped up|slowed|nightcore|8d|bass boosted)\b/.test(t))) return false;
    if (FIL.dur && d && (FIL.dur === "c" && d > 180 || FIL.dur === "m" && (d < 180 || d > 330) || FIL.dur === "l" && d < 330)) return false; if (FIL.chart && !v.chart) return false;
    if (FIL.exacta) { const x = " " + plano(v.title + " " + (v.artist || "") + " " + (v.channel || "")) + " "; if (!plano(q).split(" ").every(w => x.includes(" " + w + " "))) return false } return true;
  },
  dibuja() {
    const c = (k, v, t) => h("button", { type: "button", c: FIL[k] === v ? "on" : "", onclick: () => { FIL[k] = typeof v === "boolean" ? !FIL[k] : v; FIL.dibuja(); search() } }, t);
    $("#fil").replaceChildren(h("div", { c: "chips" }, [["", "Todo"], ["oficial", "🎬 Original"], ["letra", "📝 Con letra"], ["vivo", "🎪 En vivo"], ["cover", "🎭 Covers"], ["karaoke", "🎙️ Pistas"]].map(([v, t]) => c("tipo", v, t))), h("div", { c: "chips" }, [["", "Cualquier duración"], ["c", "Menos de 3 min"], ["m", "3 a 5 min"], ["l", "Más de 5 min"]].map(([v, t]) => c("dur", v, t)), c("chart", FIL.chart ? true : false, "★ Con partitura"), c("exacta", FIL.exacta ? true : false, "🎯 Coincidencia exacta")));
    const l = $$("#fil .chips:last-child button"); l[4].className = FIL.chart ? "on" : ""; l[5].className = FIL.exacta ? "on" : "";
  }
};
FIL.dibuja();

/* ---------- inicio y carpetas ---------- */
const niveles = () => { const el = h("div", { c: "niv" }), dib = () => el.replaceChildren(...Object.entries(S.niveles).map(([k, n]) => h("button", { type: "button", c: S.level === k ? "on" : "", title: n.texto, onclick: () => { set({ level: k }); dib(); SND.pop() } }, h("i", {}, n.icono), h("b", {}, n.nombre), h("small", {}, `Aprobás con ${num(n.pasa)}`)))); dib(); return el };
const DIF = ["", "Fácil", "Medio", "Bravo"];
const temaC = t => h("button", { c: "poster k" + [...t.title].reduce((a, c) => a + c.charCodeAt(0) * 7, 0) % 6, onclick: () => cantar(t.artist, t.title) }, h("i", {}, EMG[t.g[0]] || "🎵"), h("strong", {}, t.title), h("span", {}, t.artist), h("em", {}, DIF[t.dif]));
const cantar = (a, t) => { chat(false); startChart({ artist: a, title: t, path: null }) };
const ejC = e => h("button", { c: "poster ej", onclick: () => start({ id: e.id, title: e.title, artist: "Calentar motores" }) }, h("i", {}, "🔥"), h("strong", {}, e.title), h("span", {}, e.texto));
const carpC = (ic, t, n, fn) => h("button", { c: "carp", onclick: fn }, h("i", {}, ic), h("b", {}, t), h("small", {}, n));
async function inicio(r) {
  const n = inicio.n = (inicio.n || 0) + 1;
  r.append(h("div", { c: "hero" }, miqui("baila"), h("div", {}, h("h2", {}, uno(["¡A romper la garganta!", "¿Quién canta primero?", "Hoy se canta fuerte", "¡Micrófono en mano!"])), h("p", {}, "Elegí el nivel y un tema. " + uno(KAO)), niveles())));
  const p = prof(S.mics[0].on ? 0 : 1).id, d = await api("temas", { p: p || "" }).catch(() => null); if (n !== inicio.n || r.dataset.q) return;
  if (S.favs.length) r.append(h("h3", {}, "💖 Favoritas"), h("div", { c: "grid" }, S.favs.slice(0, 12).map(card)));
  if (recent.length) r.append(h("h3", {}, "🕘 Cantadas hace poco"), h("div", { c: "grid" }, recent.slice(0, 8).map(x => card({ ...x, song: x.title }))));
  if (d) r.append(h("h3", {}, d.voz ? `🎯 Para tu voz de ${d.voz.tipo.toLowerCase()}` : "🎯 Para arrancar", h("small", {}, d.voz ? "según lo que cantaste" : "cuando cantes un poco, esta lista se acomoda a tu voz")), h("div", { c: "posters" }, d.temas.map(temaC)));
  r.append(h("h3", {}, "📁 Por género"), h("div", { c: "carps" }, Object.entries(S.generos).map(([k, x]) => carpC(x.icon, x.name, `${x.n} temas`, () => { carp = k; $("#tabs [data-t=carpetas]").click() }))));
}
let carp = null;
async function carpetas() {
  const v = $("#carpetas"), n = carpetas.n = (carpetas.n || 0) + 1, volver = h("button", { onclick: () => { carp = null; carpetas() } }, "← Todas las carpetas"); $("#home").scrollTop = 0;
  if (carp && S.generos[carp]) { const x = S.generos[carp], l = await api("temas", { g: carp }).catch(() => []), ej = carp === "calentar" ? await api("ejercicios").catch(() => []) : []; if (n !== carpetas.n) return; return v.replaceChildren(volver, h("h3", {}, `${x.icon} ${x.name}`, h("small", {}, carp === "duetos" ? "Se reparten la letra con dos micrófonos, o con uno solo en «Turnos»." : "")), ...ej.length ? [h("h4", {}, "Ejercicios"), h("div", { c: "posters" }, ej.map(ejC)), h("h4", {}, "Temas fáciles")] : [], h("div", { c: "posters" }, l.map(temaC))) }
  const c = S.carpetas.find(x => x.id === carp);
  if (c) {
    const nom = h("input", { type: "text", value: c.name, maxLength: 32, "aria-label": "Nombre de la carpeta", onchange: e => send({ c: "carpeta", id: c.id, name: e.target.value }) }), ic = h("input", { type: "text", value: c.icon, "aria-label": "Ícono de la carpeta", style: "width:64px;text-align:center", onchange: e => { const x = primera(e.target.value); x && send({ c: "carpeta", id: c.id, icon: x }) } });
    return v.replaceChildren(volver, h("div", { c: "line tcarp" }, ic, nom, c.songs.length ? h("button", { c: "go", onclick: () => { queue.push(...c.songs); drawQueue(); next() } }, "Cantar todas") : null, h("button", { c: "quiet", onclick: e => { if (!e.target.dataset.s) { e.target.dataset.s = 1; e.target.textContent = "¿Seguro? Tocá otra vez"; return } send({ c: "carpeta", id: c.id, a: "borrar" }); carp = null } }, "Borrar carpeta")),
      c.songs.length ? h("div", { c: "grid" }, c.songs.map(x => { const w = card(x); w.append(h("button", { c: "sacar", title: "Sacar de la carpeta", "aria-label": "Sacar de la carpeta", onclick: () => send({ c: "carpeta", id: c.id, a: "quitar", v: x }) }, "×")); return w })) : h("p", { c: "load" }, "(・_・) Está vacía. Buscá un tema y tocá 📁 en su tarjeta."));
  }
  carp = null; v.replaceChildren(h("h3", {}, "Mis carpetas"), h("div", { c: "carps" }, S.carpetas.map(x => carpC(x.icon, x.name, `${x.songs.length} ${x.songs.length === 1 ? "tema" : "temas"}`, () => { carp = x.id; carpetas() })), carpC("➕", "Nueva carpeta", "Con el nombre que quieras", () => { carpetas.abre = true; send({ c: "carpeta", a: "nueva" }) })),
    h("h3", {}, "Por género y ocasión"), h("div", { c: "carps" }, Object.entries(S.generos).map(([k, x]) => carpC(x.icon, x.name, `${x.n} temas`, () => { carp = k; carpetas() }))));
}
{ const f = H.settings; H.settings = m => { f(m); if ($("#carpetas").classList.contains("on") && (m.carpeta !== undefined || carp)) { if (carpetas.abre && m.carpeta) { carpetas.abre = false; carp = m.carpeta } if (!/INPUT/.test(document.activeElement.tagName) || m.carpeta) carpetas() } } }
function guardar(v) {
  const x = { ...v, title: v.song || v.title }, c = () => $("#cal").remove(), nom = h("input", { type: "text", placeholder: "Nombre de la carpeta nueva", maxLength: 32, style: "flex:1" });
  modal("Guardar en…", S.carpetas.length ? h("div", { c: "cant alto" }, S.carpetas.map(k => { const ya = k.songs.some(s => s.id === v.id); return h("button", { c: ya ? "on" : "", onclick: () => { send({ c: "carpeta", id: k.id, a: ya ? "quitar" : "agregar", v: x }); c(); toast(ya ? `Quitada de ${k.name}` : `Guardada en ${k.name}`) } }, h("i", {}, k.icon), h("span", {}, h("b", {}, k.name), h("small", {}, ya ? "Ya está: tocá para quitarla" : `${k.songs.length} temas`))) })) : null,
    h("div", { c: "line" }, nom, h("button", { c: "go", onclick: () => { send({ c: "carpeta", a: "nueva", name: nom.value || "Mi carpeta", v: x }); c(); toast("Carpeta creada") } }, "Crear")), h("div", { c: "line" }, h("button", { c: "quiet", onclick: c }, "Cerrar")));
}

/* ---------- varios con un micrófono ---------- */
function turnos() {
  let el = S.grupo.filter(x => S.profiles.some(p => p.id === x)); const li = h("div", { c: "cant alto" }), ok = h("button", { c: "go", onclick: () => { set({ grupo: el, turnos: true }); $("#cal").remove(); dock(); toast(`¡A cantar por turnos! ${el.length} cantantes`); tabAj() } }, ""), tabAj = () => $("#ajustes").classList.contains("on") && settings();
  const dib = () => { li.replaceChildren(...S.profiles.map(p => { const k = el.indexOf(p.id); return h("button", { c: k >= 0 ? "on" : "", style: `--c:${p.color}`, onclick: () => { el = k >= 0 ? el.filter(x => x !== p.id) : el.length < 6 ? [...el, p.id] : el; dib() } }, h("i", {}, p.icon), h("span", {}, h("b", {}, p.name), h("small", {}, k >= 0 ? `Turno ${k + 1}` : "Tocá para que juegue"))) }), h("button", { onclick: () => { el = [...el, nuevo()]; dib(); toast("Creado. El nombre se cambia en Perfiles.") } }, h("i", {}, "+"), h("span", {}, h("b", {}, "Agregar a alguien")))); ok.disabled = el.length < 2; ok.textContent = el.length < 2 ? "Elegí al menos dos" : `Jugar entre ${el.length}` };
  modal("Turnos con un micrófono", h("p", {}, "La letra se reparte y cada uno tiene su color. Se pasan el micrófono y cada persona suma lo suyo."), li, h("div", { c: "line" }, ok, S.turnos ? h("button", { onclick: () => { set({ turnos: false }); $("#cal").remove(); dock(); tabAj() } }, "Volver a uno solo") : null, h("button", { c: "quiet", onclick: () => $("#cal").remove() }, "Cerrar"))); dib();
}

/* ---------- análisis ---------- */
const GR = [["Sin cantar", "#6f6b93"], ["Lejos", "#ff3b57"], ["Cerca", "#ff9d1c"], ["Bien", "#9be564"], ["Clavadas", "#2fe06f"]];
const notasB = n => { const t = n.reduce((a, b) => a + b, 0); return t ? h("div", { c: "nb" }, h("div", {}, n.map((x, i) => x ? h("i", { style: `flex:${x};background:${GR[i][1]}`, title: `${GR[i][0]}: ${x}` }) : null)), h("p", {}, n.map((x, i) => h("span", {}, h("u", { style: `background:${GR[i][1]}` }), `${GR[i][0]} ${num(x)}`)))) : null };
function vozPanel(v, p) {
  if (!v) return h("div", { c: "panel" }, h("h3", {}, "🎼 Tu voz"), h("p", {}, "Con una o dos canciones enteras te digo qué tipo de voz tenés, en qué notas afinás mejor y qué temas te quedan."));
  const ks = Object.keys(v.hist).map(Number), a = Math.min(...ks, v.lo), b = Math.max(...ks, v.hi), mx = Math.max(...Object.values(v.hist).map(x => x[0]));
  return h("div", { c: "panel" }, h("h3", {}, "🎼 ", v.tipo), h("p", {}, v.texto + (v.seguro < 70 ? " Es una primera idea: se afina con cada tema que cantás." : "")),
    h("div", { c: "hist" }, Array.from({ length: b - a + 1 }, (_, i) => { const x = v.hist[a + i] || [0, 0], m = v.mejor && a + i >= v.mejor.n && a + i < v.mejor.n + 5; return h("div", { c: m ? "m" : "", title: `${nota8(a + i)}: ${Math.round(x[0])} s, ${x[0] ? Math.round(100 * x[1] / x[0]) : 0} % afinado` }, h("i", { style: `height:${x[0] / mx * 100}%` }, h("u", { style: `height:${x[0] ? x[1] / x[0] * 100 : 0}%` })), h("small", {}, (a + i) % 12 === 0 || i === 0 ? nota8(a + i) : "")) })),
    h("p", {}, "Alto: cuánto cantaste cada nota. Verde: la parte afinada."),
    h("dl", {}, [["Tu rango", `${v.grave} a ${v.aguda}`], v.mejor ? ["Donde mejor afinás", `${v.mejor.a} a ${v.mejor.b} (${v.mejor.pct} %)`] : null, v.peor ? ["Donde más te cuesta", `${v.peor.a} a ${v.peor.b} (${v.peor.pct} %)`] : null].filter(Boolean).map(([a, b]) => [h("dt", {}, a), h("dd", {}, b)])));
}
const filaTema = x => { const t = x.notas.reduce((a, b) => a + b, 0); return h("button", { c: "tema", title: "Cantarla", onclick: () => start({ id: x.song, title: x.title, song: x.title, artist: x.artist, thumb: x.thumb }) }, h("span", {}, h("b", {}, x.title), h("small", {}, `${x.artist} · ${x.n} ${x.n === 1 ? "vez" : "veces"}` + (t ? ` · ${Math.round(100 * (x.notas[3] + x.notas[4]) / t)} % de notas bien · racha ${x.racha}` : ""))), h("em", {}, x.best ? num(x.best) : "–")) };

/* ---------- asistente ---------- */
function accion(a) {
  const ir = t => { if (view === "sing") quit(); $(`#tabs [data-t=${t}]`).click() };
  if (a[0] === "?") return preguntar(a.slice(1)); const [k, v] = [a.split(":")[0], a.slice(a.indexOf(":") + 1)]; if (k === "cantar") { const [x, y] = v.split("|"); return cantar(x, y) } chat(false);
  if (k === "tab") ir(v); if (k === "aj") { stab = v; ir("ajustes") } if (k === "carpeta") { carp = v; ir("carpetas") } if (k === "calentar") { carp = "calentar"; ir("carpetas") } if (k === "turnos") turnos(); if (k === "tour") { ir("buscar"); tour() } if (k === "calibrar") { if (view === "sing") quit(); calib(S.mics[0].on ? 0 : 1) }
}
function chat(ver) {
  const c = $("#chat"); c.hidden = !ver; document.body.classList.toggle("conchat", !!ver); if (!ver) return;
  if (!c.firstChild) { const q = h("input", { type: "text", id: "cq", placeholder: "Preguntame lo que quieras", "aria-label": "Tu pregunta", autocomplete: "off" }); c.append(h("header", {}, miqui("baila"), h("div", {}, h("b", {}, "Miqui"), h("small", {}, "Tu asistente")), h("button", { c: "quiet", "aria-label": "Cerrar", onclick: () => chat(false) }, "×")), h("div", { id: "clog" }), h("form", { onsubmit: e => { e.preventDefault(); const x = q.value.trim(); q.value = ""; x && preguntar(x) } }, q, h("button", { c: "go" }, "Enviar"))); dice({ t: "¡Hola! " + KAO[0] + " Preguntame cómo se usa la app, tus puntajes, tu voz, o pedime un cambio, como «poné nivel difícil».", b: [["Empezar el recorrido", "tour"], ["¿Qué voz tengo?", "?¿Qué tipo de voz tengo?"], ["¿Cómo vengo?", "?¿Cómo vengo?"], ["¿Qué canto?", "?Recomendame canciones"]] }) }
  if (!MOV) $("#cq").focus();
}
const dice = (a, yo) => { const l = $("#clog"); l.append(h("div", { c: yo ? "yo" : "el" }, h("p", {}, a.t), (a.b || []).length ? h("div", { c: "chips" }, a.b.map(([t, k]) => h("button", { type: "button", onclick: () => accion(k) }, t))) : null)); l.scrollTop = l.scrollHeight };
async function preguntar(q) { dice({ t: q }, 1); try { dice(await api("ayuda", { q, p: prof(S.mics[0].on ? 0 : 1).id || "" })) } catch (e) { dice({ t: "Se me cortó el cable (×_×). Probá de nuevo." }) } }
$("#miqui").onclick = () => chat($("#chat").hidden);
const PASOS = [["#q", "Buscá un tema", "Escribí el tema o el artista, o pegá un link de YouTube. Después lo tocás y arranca solo."], [".niv", "Elegí tu nivel", "Cada nivel pide más exactitud y tiene un puntaje para aprobar. Si recién empezás: «Calentar motores»."], ["#dock .mic", "Quién canta", "Tocá el ícono para elegir a la persona. La barrita se mueve cuando te escucha."], ["#bTur", "¿Son varios?", "Con «Turnos» se pasan un solo micrófono: la letra se reparte y cada uno suma lo suyo."], ["#tabs [data-t=carpetas]", "Carpetas", "Temas por género, duetos, ejercicios para calentar y tus propias carpetas."], ["#tabs [data-t=perfiles]", "Tu voz y tus récords", "Ahí ves qué voz tenés, dónde afinás mejor y cada canción que cantaste."], ["#miqui", "Y yo estoy acá", "Preguntame lo que quieras, cuando quieras."]];
function tour(i = 0) {
  const v = $("#tour"); if (v) v.remove(); const p = PASOS[i]; if (!p) return calibYa(); const e = $(p[0]); if (!e) return tour(i + 1); e.scrollIntoView({ block: "nearest" }); const r = e.getBoundingClientRect(), ab = r.top < innerHeight / 2;
  document.body.append(h("div", { id: "tour" }, h("div", { c: "luz", style: `left:${r.left - 8}px;top:${r.top - 8}px;width:${r.width + 16}px;height:${r.height + 16}px` }), h("div", { c: "globo", style: `left:${clamp(r.left, 12, Math.max(12, innerWidth - 372))}px;` + (ab ? `top:${r.bottom + 22}px` : `bottom:${innerHeight - r.top + 22}px`) }, miqui("baila"), h("div", {}, h("b", {}, p[1]), h("p", {}, p[2]), h("div", { c: "line" }, h("button", { c: "go", onclick: () => tour(i + 1) }, i < PASOS.length - 1 ? `Seguir (${i + 1}/${PASOS.length})` : "¡Listo!"), h("button", { c: "quiet", onclick: () => $("#tour").remove() }, "Cerrar"))))));
}
const calibYa = () => (S.calib || []).some(x => x) || toast("Último consejo: calibrá el micrófono en Ajustes.");

/* ---------- resultados ---------- */
const GANA = [["¡APROBADO!", "ヽ(★ω★)ノ"], ["¡ESTRELLA DE ROCK!", "🤘"], ["¡LA GENTE DELIRA!", "🏟️"], ["¡OTRA, OTRA!", "👏"]], PIERDE = [["UY…", "(╥﹏╥)"], ["SILENCIO INCÓMODO", "🦗"], ["EL PÚBLICO SE FUE", "🚪"], ["MEJOR EN LA DUCHA", "🚿"]];
function result(m) {
  S = m.settings; recent = [{ id: m.song.id, title: m.song.title, artist: m.song.artist, thumb: m.song.thumb, best: Math.max(0, ...m.res.map(r => r.score)) }, ...recent.filter(x => x.id !== m.song.id && !String(m.song.id).startsWith("ej_"))]; if (String(m.song.id).startsWith("ej_")) recent.shift();
  const R = $("#res"), n = m.res.length, mx = Math.max(...m.res.map(r => r.score)), gs = m.res.filter(r => r.score === mx), ok = m.res.some(r => r.ok), est = Math.max(...m.res.map(r => r.stars)), nv = S.niveles[m.nivel], pf = r => S.profiles.find(p => p.id === r.pid) || { name: "Invitado", icon: "🎤", color: S.colors[r.mic] }, [tt, kk] = uno(ok ? GANA : PIERDE);
  R.hidden = false; R.scrollTop = 0; $("#pause").hidden = true; $("#mix").hidden = true; $("#skip").hidden = true; R.className = ok ? "gana" : "pierde"; SND.redoble(1.6); clearTimeout(result.t); result.t = setTimeout(() => { if (R.hidden) return; R.classList.add("ya"); SND.fin(ok, est) }, 1750);
  R.replaceChildren(h("div", { c: "conf", "aria-hidden": "true" }, Array.from({ length: ok ? 46 : 14 }, (_, i) => h("i", { style: `left:${(i * 53) % 100}%;animation-delay:${(i * 137 % 2600) / 1000}s;--g:${i % 2 ? 1 : -1};` + (ok ? `background:${["#ffe600", "#ff2e74", "#00d0ff", "#2fe06f", "#fff"][i % 5]}` : "") }, ok ? "" : uno(["🍅", "🦗", "💧"])))),
    h("div", { c: "cab" }, miqui(ok ? "fiesta" : "triste"), h("div", {}, h("div", { c: "bum" }, h("b", {}, n > 1 ? (gs.length > 1 ? "¡EMPATE!" : `¡GANA ${pf(gs[0]).name.toUpperCase()}!`) : tt), h("span", {}, kk)), h("p", {}, `${m.song.title} · ${m.song.artist}`), h("p", { c: "min" }, `${nv.icono} ${nv.nombre}: se aprueba con ${num(m.res[0].pasa)} puntos`))),
    h("div", { c: "foot" }, queue.length ? h("button", { c: "go", onclick: next }, `Siguiente: ${queue[0].song || queue[0].title}`) : null, h("button", { c: queue.length ? "" : "go", onclick: () => start(last) }, "Cantarla otra vez"), h("button", { onclick: quit }, "Elegir otra"), m.recurl ? h("audio", { controls: true, src: m.recurl, title: m.rec, onplay: () => { SND.parar(); send({ c: "pause" }) } }) : null),
    h("div", { c: "who" }, m.res.map(r => { const p = pf(r), el = h("div", { c: "n" }, "0"), t0 = performance.now(), f = () => { const a = Math.min(1, (performance.now() - t0) / 1700); el.textContent = num(r.score * (1 - Math.pow(1 - a, 3))); if (a < 1) requestAnimationFrame(f) }; f();
      return h("div", { c: "sc", style: `--c:${p.color}` }, h("div", { c: "sello " + (r.ok ? "si" : "no") }, r.ok ? "APROBADO" : "NO PASÓ"), h("b", {}, `${p.icon} ${p.name}`), el, h("div", { c: "stars", title: r.stars + " de 5" }, "★".repeat(r.stars), h("s", {}, "★".repeat(5 - r.stars))), h("div", { c: "rk" }, r.rank, " ", r.record && r.score ? h("span", { c: "new" }, r.prev == null ? "Primer puntaje" : "Récord nuevo") : null, r.ok ? null : h("small", {}, ` Te faltaron ${num(r.pasa - r.score)}`)), notasB(r.notas),
        h("dl", {}, [["Afinación", r.acc + " %"], ["Cantaste", r.sang + " % de las notas"], ["Mejor racha", `${r.racha} notas · ${r.combo} ${r.combo === 1 ? "verso" : "versos"}`], ["Versos perfectos", `${r.perfect} de ${r.lines}`], ["Notas doradas", `${r.gold} de ${r.golds}`], r.xp ? ["Experiencia", "+" + r.xp] : null].filter(Boolean).map(([a, b]) => [h("dt", {}, a), h("dd", {}, b)])),
        h("h4", {}, "Consejos"), h("ul", { c: "cons" }, r.consejos.map(c => h("li", {}, h("i", {}, c.i), c.t)))) }), ),
    h("div", { c: "cols" }, m.res.map(r => vozPanel(r.voz, pf(r)))), ...m.res.filter(r => r.temas.length).slice(0, 2).map(r => h("div", {}, h("h3", {}, `🎯 Para la voz de ${pf(r).name}`), h("div", { c: "posters" }, r.temas.map(temaC)))),
    ...m.rank.length ? [h("h3", {}, "🏆 Mejores en este tema"), h("table", {}, m.rank.filter(x => x.v > 1).map((x, i) => { const p = S.profiles.find(q => q.id === x.profile); return h("tr", {}, h("td", {}, i + 1), h("td", {}, p ? p.icon + " " + p.name : "Perfil borrado"), h("td", {}, h("b", {}, num(x.score))), h("td", {}, (S.niveles[x.level] || {}).nombre || "")) }))] : [], m.rec ? h("p", { c: "min" }, `Grabación: ${m.rec}`) : "");
}
connect();
