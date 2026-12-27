"use strict";
if (!Element.prototype.replaceChildren) Element.prototype.replaceChildren = function (...n) { this.textContent = ""; this.append(...n) };   // visor web de Android 11 sin actualizar
const MOV = document.body.classList.contains("movil"), vista = v => { document.body.className = (MOV ? "movil " : "") + v; estilo() };
const K = document.body.dataset.k, $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const h = (t, a = {}, ...c) => { const e = document.createElement(t); for (const k in a) { const v = a[k]; if (v == null || v === false) continue; if (k.startsWith("on")) e[k] = v; else if (k === "c") e.className = v; else if (k === "style") e.style.cssText = v; else if (k in e && k !== "list") e[k] = v; else e.setAttribute(k, v) } e.append(...c.flat(9).filter(x => x != null && x !== false)); return e };
const api = (p, q = {}) => fetch(`/api/${p}?` + new URLSearchParams({ ...q, k: K })).then(async r => { if (!r.ok) throw Error(await r.text()); return r.json() });
const mmss = s => `${s / 60 | 0}:${String(s % 60 | 0).padStart(2, "0")}`, clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const NOTES = ["Do", "Do♯", "Re", "Re♯", "Mi", "Fa", "Fa♯", "Sol", "Sol♯", "La", "La♯", "Si"], nn = m => NOTES[((Math.round(m) % 12) + 12) % 12];
let S = null, dev = null, recent = [], ws, song = null, lv = [[0, -120, 0, 0], [0, -120, 0, 0]], lat = [null, null], queue = [], cur = null, view = "home", last = null;
const send = m => ws && ws.readyState === 1 && ws.send(JSON.stringify(m));
let tt; const toast = (m, bad) => { const t = $("#toast"); t.textContent = m; t.className = "on" + (bad ? " bad" : ""); clearTimeout(tt); tt = setTimeout(() => t.className = "", bad ? 7000 : 3000) };
const prof = i => S.profiles.find(p => p.id === S.players[i]) || { name: "Invitado", color: S.colors[i], icon: "🎤" };
const col = i => { const c = prof(i).color; return i && S.mics[0].on && c === prof(0).color ? S.colors.find(x => x !== c) : c };
const set = o => { Object.assign(S, o); clearTimeout(set.t); set.p = { ...set.p, ...o }; set.t = setTimeout(() => { send({ c: "set", s: set.p }); set.p = {} }, 60) };
const level = xp => { let l = 1, n = 400; while (xp >= n) { xp -= n; l++; n = 400 + l * 120 } return [l, xp / n] };

function connect() {
  ws = new WebSocket(`ws://${location.host}/ws?k=${K}`);
  ws.onmessage = e => { const m = JSON.parse(e.data); (H[m.ev] || (() => { }))(m) };
  ws.onclose = () => { toast("Se cortó la conexión con el motor. Reintentando…", 1); setTimeout(connect, 1500) };
}
const H = {
  hello(m) { S = m.s; estilo(); if (typeof nota === "function") nota(); dev = m.devices && { ...m.devices, ...m.devices.devices }; recent = m.recent; dock(); if (m.nueva) H.nueva(m.nueva); if (view === "home") home(); if (S.first) welcome() },
  nueva(m) { const b = $("#nueva"); b.hidden = false; b.textContent = `Actualizar a la ${m.v}`; b.onclick = () => send({ c: "nueva" });
    if (!m.lista || H.nueva.v === m.v || view !== "home") return; H.nueva.v = m.v;
    if (!MOV) return m.sola && toast(`La versión ${m.v} ya se bajó: se instala sola cuando cierres el karaoke.`);
    if ($("#cal") || !$("#prep").hidden) return; modal("Hay una versión nueva", h("p", {}, `La ${m.v} ya está lista. Android te va a pedir que confirmes. Tus perfiles, puntajes y grabaciones se conservan.`), h("div", { c: "line" }, h("button", { c: "go", onclick: () => { $("#cal").remove(); send({ c: "nueva" }) } }, "Actualizar ahora"), h("button", { onclick: () => $("#cal").remove() }, "Después"))) },
  settings(m) { const y = S && S.yt; S = m.s; estilo(); dock(); const e = document.activeElement; if ($("#perfiles").classList.contains("on") && !(e.tagName === "INPUT" && e.closest("#perfiles"))) { clearTimeout(perfiles.t); perfiles.t = setTimeout(perfiles, Math.max(0, (perfiles.quieto || 0) - Date.now())) } if (y !== S.yt && stab === "yt" && $("#ajustes").classList.contains("on")) settings() },
  aviso(m) { toast(m.msg, m.mal) },
  cuenta(m) { toast(m.msg, !m.ok); const v = entrar.v; entrar.v = null; if (m.ok && v && view === "home" && $("#prep").hidden) start(v) },
  devices(m) { dev = { ...m, ...m.devices }; (m.msgs || []).forEach(x => toast(x, 1)); dock(); if ($("#ajustes").classList.contains("on")) settings() },
  toast(m) { toast(m.msg, m.bad) },
  prep(m) { if ($("#prep").hidden) return; let li = $(`#prep li[data-k=${m.k}]`); if (!li) $("#prep ul").append(li = h("li", { "data-k": m.k })); li.textContent = m.txt; li.className = m.bad ? "ok bad" : m.done ? "ok" : "" },
  song(m) { if (cur && cur.id !== m.song.id) { cur = last = { ...cur, id: m.song.id, thumb: m.song.thumb }; $("#prep img").src = m.song.thumb || "" } $("#prep h2").textContent = m.song.title; $("#prep p").textContent = m.song.artist },
  fail(m) { const v = last; $("#prep").hidden = true; if (view === "sing") quit(); m.cuenta ? pideCuenta(m.cuenta, v) : toast(m.msg, 1) },
  video(m) { if (cur && m.id === cur.id) loadVideo(m.url) },
  ready(m) { if (!cur || cur.id !== m.song.id) return; const fresh = !song || song.id !== m.song.id || !$("#prep").hidden; song = { ...m, ...m.song }; layout(); if (fresh) begin(); else mix() },
  t: m => tick(m), result: m => result(m), cal(m) { calRes(m) }, calt(m) { calib.largo && calib.largo(m.tc) }
};

/* ---------- inicio ---------- */
$("#tabs").onclick = e => { const bt = e.target.closest("button"), t = bt && bt.dataset.t; if (!t) return; $$("#tabs button").forEach(b => b.classList.toggle("on", b === bt)); $$(".tab").forEach(s => s.classList.toggle("on", s.id === t)); if (t !== "grabaciones") callar(); if (t !== "afinar") { AF.corre++; INS.calla(); clearInterval(AF.metro); AF.metro = 0 } ({ buscar: home, carpetas, afinar, ranking, grabaciones, perfiles, ajustes: settings })[t]() };
const card = v => h("div", { c: "wrap" }, h("button", { c: "card", onclick: () => start(v), onmouseenter: () => { clearTimeout(card.t); card.t = setTimeout(() => send({ c: "prefetch", id: v.id }), 300) } },
  h("div", { c: "im" + (v.thumb ? "" : " sin"), style: v.thumb ? `background-image:url("${encodeURI(v.thumb)}")` : "" }, v.dur ? h("i", {}, mmss(v.dur)) : null, v.chart ? h("b", { title: "Tiene partitura UltraStar hecha a mano" }, "★ Con partitura") : null),
  h("strong", {}, v.song || v.title), h("span", {}, v.artist || v.channel || "", v.best ? ` · récord ${v.best}` : "")),
  h("div", { c: "acts" }, h("button", { title: "Agregar a la fila", onclick: () => { queue.push(v); drawQueue(); toast("Agregada a la fila") } }, "+ Fila"), h("button", { title: "Guardar en una carpeta", "aria-label": "Guardar en una carpeta", onclick: () => guardar(v) }, "📁"),
    h("button", { title: "Favorita", onclick: e => { const f = S.favs.some(x => x.id === v.id); set({ favs: f ? S.favs.filter(x => x.id !== v.id) : [v, ...S.favs] }); e.target.textContent = f ? "♡" : "♥" } }, S.favs.some(x => x.id === v.id) ? "♥" : "♡")));
function home() {
  if ($("#q").value && $("#results").dataset.q) return; $("#fil").hidden = true;
  const r = $("#results"); r.dataset.q = ""; r.replaceChildren();
  inicio(r);
}
function drawQueue() { const q = $("#queue"); q.hidden = !queue.length; q.replaceChildren(h("button", { c: "go", onclick: next }, `Cantar la fila (${queue.length})`), ...queue.map((v, i) => h("span", {}, v.song || v.title, h("button", { title: "Quitar", onclick: () => { queue.splice(i, 1); drawQueue() } }, "×")))) }
const next = () => { const v = queue.shift(); drawQueue(); v && start(v) };
let sq = 0;
async function search() {
  HUEVO.texto($("#q").value);
  const q = $("#q").value.trim(); if (!q) { $("#results").dataset.q = ""; return home() } $("#sug").hidden = true; clearTimeout(sugT); const n = ++sq, r = $("#results"); r.dataset.q = q; $("#fil").hidden = false; r.replaceChildren(h("p", { c: "load" }, espera()));
  try {
    const d = await api("search", { q: q + FIL.mas() }); if (n !== sq) return; r.replaceChildren();
    if (d.charts.length && FIL.tipo !== "vivo" && FIL.tipo !== "cover") r.append(h("h3", {}, "Con partitura UltraStar", h("small", {}, "notas hechas a mano: el puntaje más preciso")), h("div", { c: "rows" }, d.charts.map(c => h("button", { onclick: () => startChart(c) }, h("b", {}, c.title), h("span", {}, c.artist), h("em", {}, c.src === "local" ? "Tu carpeta" : "★ Cantar")))));
    if (!d.videos.length) r.append(h("h3", {}, "YouTube"), h("p", { c: "load" }, "Sin resultados. Probá con «artista + tema».")); else masVideos(n, q, r, d);
    if (d.videos[0]) send({ c: "prefetch", id: d.videos[0].id });
  } catch (e) { if (n === sq) r.replaceChildren(h("p", { c: "load" }, "No pude buscar. Revisá la conexión y probá otra vez.")) }
}
/* al llegar abajo trae la página siguiente; con la pantalla sin llenar sigue solo */
const verFin = new IntersectionObserver(l => l.some(x => x.isIntersecting) && masVideos.sigue && masVideos.sigue(), { root: $("#home"), rootMargin: "0px 0px 700px" });
function masVideos(n, q, r, d) {
  const g = h("div", { c: "grid" }, d.videos.filter(v => FIL.pasa(v, q)).map(card)), fin = h("div", { c: "load fin" }), ya = new Set(d.videos.map(v => v.id)); let p = 0, yendo = false;
  verFin.disconnect(); r.append(h("h3", {}, "YouTube"), g, fin); if (!d.mas) return;
  const sigue = masVideos.sigue = async () => {
    if (yendo || n !== sq || !fin.isConnected) return; yendo = true; fin.textContent = "Cargando más…";
    try { const x = await api("search", { q: q + FIL.mas(), p: p + 1 }); if (n !== sq) return; p++; g.append(...x.videos.filter(v => !ya.has(v.id) && ya.add(v.id) && FIL.pasa(v, q)).map(card)); fin.textContent = x.mas ? "" : "No hay más resultados."; verFin.unobserve(fin); if (x.mas) verFin.observe(fin) }
    catch (e) { verFin.unobserve(fin); fin.replaceChildren("No pude traer más. ", h("button", { onclick: sigue }, "Reintentar")) }
    yendo = false;
  };
  verFin.observe(fin);
}
async function startChart(c) { if (c.id) return start({ id: c.id, title: c.title, song: c.title, artist: c.artist, thumb: c.cover }); let v = c.video ? { id: c.video, thumb: `https://i.ytimg.com/vi/${c.video}/mqdefault.jpg` } : null; try { if (!v) { toast("Buscando el video para esa partitura…"); v = await api("resolve", { a: c.artist, t: c.title }) } start({ ...v, song: c.title, title: c.title, artist: c.artist, chart: c.path }, c) } catch (e) { toast(e.message, 1) } }
$("#sf").onsubmit = e => { e.preventDefault(); search() };
let sugT; $("#q").oninput = () => { clearTimeout(sugT); const q = $("#q").value.trim(); if (q.length < 2) return $("#sug").hidden = true; sugT = setTimeout(async () => { const l = await api("suggest", { q }).catch(() => []); if ($("#q").value.trim() !== q) return; $("#sug").replaceChildren(...l.map(x => h("button", { type: "button", onmousedown: e => { e.preventDefault(); $("#q").value = x; search() } }, x))); $("#sug").hidden = !l.length }, 160) };
$("#q").onblur = () => $("#sug").hidden = true;
$("#q").onkeydown = e => { if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return; const b = $$("#sug button"); if (!b.length) return; e.preventDefault(); let i = b.findIndex(x => x.className) + (e.key === "ArrowDown" ? 1 : -1); i = (i + b.length) % b.length; b.forEach((x, j) => x.className = i === j ? "sel" : ""); $("#q").value = b[i].textContent };

/* ---------- micrófonos abajo ---------- */
function dock() {
  if (!S) return;
  const tu = S.turnos && S.grupo.length > 1; $("#dock").replaceChildren(...(MOV ? [0] : [0, 1]).map(i => { const p = tu && i === (S.mics[0].on ? 0 : 1) ? { icon: "👥", name: S.grupo.map(x => (S.profiles.find(p => p.id === x) || {}).name).filter(Boolean).join(", ") } : prof(i), on = S.mics[i].on; return h("div", { c: "mic" + (on ? "" : " off"), style: `--c:${col(i)}`, "data-i": i },
    h("button", { c: "ic", title: "Elegir quién canta", "aria-label": `Elegir quién canta: ${p.name}`, onclick: () => tu ? turnos() : quien(i) }, p.icon),
    h("div", { c: "inf" }, h("b", {}, p.name), h("div", { c: "vu" }, h("i")), h("small", {}, on ? (dev && dev.used && dev.used[i] && (MOV ? `Suena por: ${dev.suena || "–"}` : dev.used[i])) || "Sin micrófono" : "Micrófono apagado")),
    MOV ? h("button", { onclick: () => calib(0) }, "Calibrar") : h("input", { type: "checkbox", c: "sw", checked: on, title: on ? "Apagar micrófono" : "Encender micrófono", onchange: e => { const m = S.mics.map(x => ({ ...x })); m[i].on = e.target.checked; const pl = [...S.players]; if (m[i].on && !pl[i]) pl[i] = (S.profiles.find(x => x.id !== pl[1 - i]) || {}).id; if (m[i].on && !m[i].dev && dev && dev.in.length > 1) { const o = dev.used && dev.used[1 - i]; m[i].dev = (dev.in.find(d => d.name !== o && /WO Mic/i.test(d.name)) || dev.in.find(d => d.name !== o) || dev.in[0]).name } set({ mics: m, players: pl }); dock() } })) }),
    h("button", { id: "bTur", c: tu ? "on" : "", title: "Varias personas con un solo micrófono", onclick: () => turnos() }, h("i", {}, "👥"), "Turnos"),
    MOV ? "" : h("div", { id: "mode" }, [["auriculares", "Auriculares", "Te escuchás con efectos"], ["parlantes", "Parlantes", "Anti-eco activo, tu voz no sale por los parlantes"]].map(([k, t, d]) => h("button", { c: S.mode === k ? "on" : "", title: d, onclick: () => { set({ mode: k }); dock(); toast(d) } }, t))));
}

/* ---------- ajustes ---------- */
const slider = (t, v, a, b, st, fmt, fn, hint) => { const o = h("output", {}, fmt(v)); return h("label", { c: "sl" }, h("span", {}, t), o, h("input", { type: "range", min: a, max: b, step: st, value: v, oninput: e => { const x = +e.target.value; o.textContent = fmt(x); fn(x) } }), hint ? h("small", {}, hint) : null) };
const pct = x => Math.round(x * 100) + " %", dB = x => (x > 0 ? "+" : "") + x + " dB", sw = (t, v, fn, hint) => h("div", { c: "line" }, h("span", {}, t, hint ? h("p", {}, hint) : null), h("input", { type: "checkbox", c: "sw", checked: v, "aria-label": t, onchange: e => fn(e.target.checked) }));
const pick = (t, v, o, fn) => h("div", { c: "line" }, h("span", {}, t), h("select", { "aria-label": t, onchange: e => fn(e.target.value) }, o.map(([k, x]) => h("option", { value: k, selected: String(k) === String(v) }, x))));
const V = i => ({ ...S.defaults, ...S.voice[i] }), setV = (i, o) => { const v = S.voice.map(x => ({ ...x })); Object.assign(v[i], o); set({ voice: v }) };
const FX = { tune: 0, tune_speed: .5, shift: 0, robot: 0, double: 0, harm: 0, harm_mix: 0, reverb: .22, delay: 0, drive: 0, radio: 0 };
const PRE = { Natural: {}, Seco: { reverb: 0 }, Estudio: { double: .25, reverb: .3 }, "Ayuda suave": { tune: .6, tune_speed: .35 }, "Autotune pop": { tune: 1, tune_speed: .75, double: .2 }, "Autotune extremo": { tune: 1, tune_speed: 1, reverb: .3 }, "Con coro": { harm: 4, harm_mix: .4, double: .4, tune: .7, reverb: .35 }, Estadio: { reverb: .6, delay: .22 }, Catedral: { reverb: .95 }, Robot: { robot: 1, tune_speed: 1, double: .3 }, Ardilla: { shift: 8 }, Monstruo: { shift: -8, drive: .15 }, "Radio vieja": { radio: 1, reverb: 0 }, Rockero: { drive: .35, reverb: .3 } };
const presets = i => h("div", { c: "chips", style: `--c:${col(i)}` }, Object.keys(PRE).map(n => h("button", { c: S.voice[i].preset === n ? "on" : "", onclick: e => { setV(i, { ...FX, ...PRE[n], preset: n }); [...e.target.parentNode.children].forEach(b => b.className = b === e.target ? "on" : ""); const p = e.target.closest("[data-re]"); if (p) setTimeout(p.dataset.re === "s" ? settings : mix, 80) } }, n)));
let stab = "m0";
function settings() {
  const v = $("#ajustes"), tabs = [...MOV ? [["m0", "Micrófono"]] : [["m0", "Micrófono 1"], ["m1", "Micrófono 2"]], ["son", "Sonido y eco"], ["jue", "Juego"], ["fue", "Letras y partituras"], ["yt", "Cuenta de YouTube"]];
  v.replaceChildren(h("div", { c: "sub" }, tabs.map(([k, t]) => h("button", { c: stab === k ? "on" : "", onclick: () => { stab = k; settings() } }, t))), stab[0] === "m" ? micPanel(+stab[1]) : { son: sound, jue: gameP, fue: sources, yt: cuentaP }[stab]());
}
function micPanel(i) {
  const v = V(i), s = (t, k, a, b, st, f, hint) => slider(t, v[k], a, b, st, f, x => setV(i, { [k]: x }), hint), m = S.mics[i], sm = o => { const l = S.mics.map(x => ({ ...x })); Object.assign(l[i], o); set({ mics: l }); dock() };
  return h("div", { c: "cols", style: `--c:${col(i)}`, "data-re": "s" },
    h("div", { c: "panel" }, h("h3", {}, "Entrada"), h("div", { c: "line" }, h("button", { c: "go", onclick: () => { if (!S.mics[i].on) return toast("Primero activá este micrófono.", 1); calib(i) } }, "Calibrar automáticamente"), S.calib && S.calib[i] ? h("small", {}, `Calidad ${S.calib[i].nota}/100`) : null), MOV ? null : [pick("Dispositivo", m.dev || "", [["", "El de Windows por defecto"], ...(dev ? dev.in.map(d => [d.name, d.name]) : [])], x => sm({ dev: x || null })),
      pick("Canal", m.chan, [[0, "Los dos"], [1, "Solo izquierdo"], [2, "Solo derecho"]], x => sm({ chan: +x })), h("p", {}, "Si tu receptor trae dos micrófonos en un solo USB, elegí el mismo dispositivo en los dos jugadores, uno con el izquierdo y otro con el derecho.")],
      h("div", { c: "tuner", "data-i": i }, h("b", {}, "–"), h("div", {}, h("i"))), h("div", { c: "vu", "data-i": i }, h("i")),
      s("Nivel automático", "agc", 0, 1, .05, pct, "Empareja tu volumen: ni grito saturado ni susurro perdido."), s("Ganancia", "gain", -20, 30, 1, dB, "Cantá fuerte: la barra no tiene que ponerse roja."), s("Puerta de ruido", "gate_db", -80, -20, 1, x => x + " dB", "Por debajo de este nivel el micrófono se calla y no puntúa."), s("Reducir ruido de fondo", "denoise", 0, 1, .05, pct, "Ventilador, calle, zumbido.")),
    h("div", { c: "panel" }, h("h3", {}, "Ayuda y efectos"), presets(i), s("Autotune", "tune", 0, 1, .05, pct, "Cuánto te lleva a la nota correcta. No cambia el puntaje: se mide tu voz real."), s("Velocidad del autotune", "tune_speed", 0, 1, .05, x => x > .85 ? "robótica" : x > .55 ? "rápida" : "natural"),
      pick("Corregir hacia", v.tune_mode, [[0, "La nota de la canción"], [1, "Una escala"], [2, "La nota más cercana"]], x => setV(i, { tune_mode: +x })),
      h("div", { c: "line" }, h("span", {}, "Escala"), h("select", { "aria-label": "Tónica", onchange: e => setV(i, { tune_key: +e.target.value }) }, NOTES.map((n, k) => h("option", { value: k, selected: k === v.tune_key }, n))), h("select", { "aria-label": "Tipo de escala", onchange: e => setV(i, { tune_scale: +e.target.value }) }, ["mayor", "menor", "pentatónica"].map((n, k) => h("option", { value: k, selected: k === v.tune_scale }, n)))),
      s("Reverb", "reverb", 0, 1, .02, pct), s("Repetición (delay)", "delay", 0, .8, .02, pct), s("Doblar la voz", "double", 0, 1, .05, pct), s("Volumen del coro", "harm_mix", 0, 1, .05, pct), s("Intervalo del coro", "harm", -12, 12, 1, x => (x > 0 ? "+" : "") + x + " semitonos"), s("Voz más grave / más aguda", "shift", -12, 12, 1, x => (x > 0 ? "+" : "") + x), s("Saturación", "drive", 0, 1, .05, pct)),
    h("div", { c: "panel" }, h("h3", {}, "Tono y volumen"), s("Mi voz en los auriculares", "monitor", 0, 1.5, .05, pct, MOV ? "Solo con auriculares de cable. Por el parlante o Bluetooth queda en cero: haría eco." : "En modo parlantes queda en cero para que no se acople."), s("Posición", "pan", -1, 1, .1, x => x === 0 ? "centro" : x < 0 ? "izquierda" : "derecha"), s("Cortar graves", "hpf", 40, 300, 5, x => x + " Hz"), s("Graves", "eq_low", -12, 12, 1, dB), s("Medios (claridad)", "eq_mid", -12, 12, 1, dB), s("Agudos (aire)", "eq_high", -12, 12, 1, dB), s("Suavizar las eses", "deess", 0, 1, .05, pct), s("Compresor: umbral", "comp_thr", -50, 0, 1, x => x + " dB"), s("Compresor: fuerza", "comp_ratio", 1, 12, .5, x => x + ":1"), s("Compresor: volumen final", "makeup", 0, 18, 1, dB), h("div", { c: "line" }, h("button", { onclick: () => { const l = S.voice.map(x => ({ ...x })); l[i] = {}; set({ voice: l }); setTimeout(settings, 100) } }, "Volver a los valores iniciales"))));
}
const calBtn = i => h("button", { onclick: () => { toast(MOV ? "Vas a escuchar 5 pitidos. Con auriculares, acercá uno al micrófono del celular." : "Vas a escuchar 5 pitidos. Dejá el micrófono cerca del parlante o apoyado en el auricular."); send({ c: "cal", m: i }) } }, MOV ? "Medir el retardo" : `Medir con micrófono ${i + 1}`);
/* prueba guiada: silencio 2,5 s, pitidos 5,6 s, voz 9 s (mismos tiempos que app/calibrar.py) */
const CALT = tc => [[0, 2.5, "Silencio", "No hables: mido el ruido del cuarto."], [2.5, 8.1, "Pitidos", "Van a sonar 5 pitidos: mido el retardo y cuánto se mete el parlante."], ...(tc ? [[8.1, 8.1 + tc, "Prueba del parlante", "Suena tu última canción. Quedate en silencio: compruebo que el cantante no sume por vos."]] : []), [8.1 + tc, 17.1 + tc, "Tu voz", "Cantá «aaa» de grave a agudo y después algo bien fuerte, como en un estribillo."]];
let CAL = CALT(0);
function calib(i) {
  let el = $("#cal"); if (!el) document.body.append(el = h("div", { id: "cal", role: "dialog", "aria-label": "Calibrar micrófono" })); clearInterval(calib.t);
  const close = () => { clearInterval(calib.t); send({ c: "calx" }); el.remove() }, box = (...c) => { el.style.setProperty("--c", col(i)); el.replaceChildren(h("div", { c: "box" }, ...c)) };
  box(h("h2", {}, MOV ? "Calibrar" : `Calibrar micrófono ${i + 1}`), h("p", {}, `${MOV ? "" : (S.mics[i].dev || "Micrófono por defecto") + ". "}Dura menos de medio minuto y deja todo configurado: volumen, ruido, eco, retardo y tono.`), h("p", {}, "Ponete como cuando vas a cantar: con los auriculares puestos, " + (MOV ? "o con el celular suelto y el volumen de siempre." : "o con los parlantes al volumen de siempre.")), h("div", { c: "line" }, h("button", { c: "go", onclick: run }, "Empezar"), h("button", { onclick: close }, "Cancelar")));
  function run() {
    CAL = CALT(MOV ? 0 : 7); calib.largo = tc => { t0 = performance.now(); if (!tc !== (CAL.length < 4)) { CAL = CALT(tc); li.splice(0, 9, ...CAL.map(x => h("li", {}, h("b", {}, x[2]), h("span", {}, x[3]), h("div", {}, h("i"))))); $("#cal ol").replaceChildren(...li) } };
    send({ c: "cal", m: i, full: true }); let t0 = performance.now(); const li = CAL.map(x => h("li", {}, h("b", {}, x[2]), h("span", {}, x[3]), h("div", {}, h("i")))), vu = h("div", { c: "vu", "data-i": i }, h("i"));
    box(h("h2", {}, MOV ? "Calibrando" : `Calibrando micrófono ${i + 1}`), h("ol", {}, li), vu, h("button", { onclick: close }, "Cancelar"));
    calib.t = setInterval(() => { const t = (performance.now() - t0) / 1000; CAL.forEach((x, k) => { li[k].className = t > x[1] ? "ok" : t > x[0] ? "on" : ""; li[k].querySelector("i").style.width = clamp((t - x[0]) / (x[1] - x[0]), 0, 1) * 100 + "%" }); if (t > 34) { clearInterval(calib.t); show({ ok: false, m: i, msg: "El micrófono dejó de responder. Revisá que siga conectado." }) } }, 60);
  }
  const show = calib.show = m => {
    clearInterval(calib.t); const r = m.med, again = h("button", { onclick: run }, "Repetir"), other = S.mics[1 - i].on && !(S.calib || [])[1 - i];
    if (!m.ok) return box(h("h2", {}, "No se pudo calibrar"), h("p", {}, m.msg || (m.avisos || [])[0]), h("div", { c: "line" }, again, h("button", { onclick: close }, "Cerrar")));
    const w = m.nota > 80 ? "Excelente" : m.nota > 62 ? "Buena" : m.nota > 42 ? "Aceptable" : "Floja";
    box(h("h2", {}, `Calidad: ${w} `, h("small", {}, `${m.nota}/100`)), h("dl", {}, ...[["Tu voz sobre el ruido", `${Math.round(r.snr)} dB`], ["Agudos hasta", `${(r.agudos / 1000).toFixed(1)} kHz`], ["Retardo", r.lag != null ? `${Math.round(m.ms)} ms` : "estimado"], ["Escuchás por", m.modo], r.grave ? ["Tu rango en la prueba", `${nn(r.grave)}${Math.floor(r.grave / 12) - 1} a ${nn(r.aguda)}${Math.floor(r.aguda / 12) - 1}`] : null, ["Ganancia", dB(m.p.gain)], ["Limpieza de ruido", pct(m.p.denoise)], r.fuga != null ? ["El parlante engaña a la app", r.fuga < 2 ? "No ✓" : `Sí, el ${Math.round(r.fuga)} % del tiempo`] : null].filter(Boolean).flatMap(([a, b]) => [h("dt", {}, a), h("dd", {}, b)])),
      h("ul", {}, m.avisos.map(x => h("li", {}, x))), h("div", { c: "line" }, h("button", { c: "go", onclick: () => { close(); if (other) calib(1 - i); else if ($("#ajustes").classList.contains("on")) settings() } }, other ? `Seguir con el micrófono ${2 - i}` : "Listo"), again));
  };
}
function calRes(m) { if (m.full) { if ($("#cal")) calib.show(m); return } toast(m.ok ? `Listo: ${m.ms.toFixed(0)} ms de ida y vuelta. Quedó guardado.` : m.msg, !m.ok); if (m.ok) { S.rt[m.m] = m.base; if ($("#ajustes").classList.contains("on")) settings() } }
const mixS = (t, k, a, b, st, f, hint) => slider(t, S.mix[k], a, b, st, f, x => set({ mix: { ...S.mix, [k]: x } }), hint);
function sound() {
  const v = V(0);
  return h("div", { c: "cols" }, h("div", { c: "panel" }, h("h3", {}, "Salida"), MOV ? null : [pick("Por dónde suena", S.out || "", [["", "La de Windows por defecto"], ...(dev ? dev.out.map(d => [d.name, d.name]) : [])], x => set({ out: x || null })), h("div", { c: "line" }, h("button", { onclick: () => send({ c: "rescan" }) }, "Volver a buscar dispositivos"))], mixS("Volumen general", "master", 0, 1.2, .02, pct), mixS("Música", "song", 0, 1.2, .02, pct), mixS("Voz original del cantante", "vocal", 0, 1, .02, pct, "En 0 se atenúa todo lo posible. No siempre desaparece del todo."), mixS("Tamaño de la reverb", "rev_size", 0, 1, .05, pct), mixS("Tiempo de la repetición", "del_time", .08, .8, .02, x => Math.round(x * 1000) + " ms")),
    h("div", { c: "panel" }, h("h3", {}, "Eco"), h("p", {}, MOV ? "Sin auriculares, la app resta del micrófono la música que suena, así no suma puntos sola. Con auriculares anda mejor todavía." : "En modo Parlantes la app resta del micrófono la música que está sonando, así no vuelve a entrar ni suma puntos sola."), slider("Fuerza del anti-eco", v.aec_supp, 0, 1, .05, pct, x => { const l = S.voice.map(y => ({ ...y, aec_supp: x })); set({ voice: l }) }, "Más fuerza limpia más, pero puede opacar tu voz."), MOV ? null : [sw("Escuchar mi voz por los parlantes", S.spkvoz, x => set({ spkvoz: x }), "Apagado es más limpio. Encendido depende del anti-eco: calibrá primero."), sw("Ignorar la voz del otro", S.bleed, x => set({ bleed: x }), "Si cantan cerca, tu micrófono no suma con la voz ajena.")]),
    h("div", { c: "panel" }, h("h3", {}, "Retardo"), h("p", {}, "Medilo una vez por cada equipo de audio: alinea tu voz con las notas y mejora el anti-eco. " + (MOV ? "Se guarda aparte para el parlante, el cable y el Bluetooth." : "Con un celular (WO Mic) es imprescindible: por wifi llega más tarde que un micrófono USB.")), h("p", {}, S.mics.map((m, i) => m.on ? `${MOV ? "Ahora" : "Micrófono " + (i + 1)}: ${Math.round(lat[i] || 0) + (S.rt[i] ? " ms medidos" : " ms estimados")}` : "").filter(Boolean).join(" · ") || "Sin micrófono"), h("div", { c: "line" }, S.mics.map((m, i) => m.on ? calBtn(i) : null), S.rt.some(x => x) ? h("button", { onclick: () => { set({ rt: [0, 0] }); settings() } }, "Olvidar") : null), slider("Colchón de audio", S.margin, 64, 2048, 64, x => Math.round(x / 48) + " ms", x => { clearTimeout(sound.t); sound.t = setTimeout(() => set({ margin: x }), 400) }, "Menos = te escuchás más rápido. Si hay cortes o clics, subilo."), MOV ? null : sw("Modo exclusivo", S.exclusive, x => set({ exclusive: x }), "Menor retardo, pero ninguna otra app puede sonar."), (MOV ? [0] : [0, 1]).map(i => slider(MOV ? "Ajuste fino" : `Ajuste fino del micrófono ${i + 1}`, S.offs[i], -200, 200, 5, x => x + " ms", x => { const o = [...S.offs]; o[i] = x; set({ offs: o }) }))));
}
function gameP() { return h("div", { c: "cols" }, h("div", { c: "panel ancho" }, h("h3", {}, "Estilo"), estilos()), h("div", { c: "panel" }, h("h3", {}, "Nivel"), niveles(), h("h4", {}, "Varios cantantes"), h("div", { c: "line" }, h("span", {}, "Con un solo micrófono", h("p", {}, S.turnos && S.grupo.length > 1 ? "Turnos activados." : "La letra se reparte entre los que juegan.")), h("button", { onclick: () => turnos() }, "Armar los turnos")), MOV ? null : pick("Con dos micrófonos", S.duet, [["duelo", "Duelo: cantan todo los dos"], ["dueto", "Dueto: se reparten los versos"]], x => set({ duet: x }))), h("div", { c: "panel" }, h("h3", {}, "Durante la canción"), sw("Saltar sola las partes sin letra", S.saltar, x => set({ saltar: x }), "Si está apagado, aparece un botón para saltarlas (tecla S)."), sw("Mostrar el puntaje al terminar la letra", S.corte, x => set({ corte: x }), "La música sigue sonando de fondo."), slider("Aplausos, grillos y otros sonidos", S.fx, 0, 1, .05, pct, x => { set({ fx: x }); clearTimeout(gameP.t); gameP.t = setTimeout(() => SND.aplausos(.4), 300) }), sw("Saltar partes sin música y avisos", S.skip, x => set({ skip: x }), "Las marca la comunidad de SponsorBlock."), sw("Grabar cada actuación", S.record, x => set({ record: x }), MOV ? "Quedan en la pestaña Grabaciones." : "Se guarda en la carpeta «grabaciones».")), h("div", { c: "panel" }, h("h3", {}, "Música y animación"), slider("Música del menú", S.musica, 0, 1, .05, pct, x => { set({ musica: x }); nota() }, "Se apaga sola al cantar, calibrar, afinar o escuchar una grabación."), slider("Sonidos de los botones", S.botones, 0, 1, .05, pct, x => set({ botones: x })), sw("Animación al abrir", S.intro, x => set({ intro: x }))), h("div", { c: "panel" }, h("h3", {}, "Video"), pick("Calidad", S.quality, [[360, "360p"], [480, "480p"], [720, "720p"], [1080, "1080p"]], x => set({ quality: +x })), slider("Oscurecer el fondo", S.dim, 0, .95, .05, pct, x => { set({ dim: x }); shade() }), slider("Espacio para canciones guardadas", S.cache_gb, 1, 40, 1, x => x + " GB", x => set({ cache_gb: x }))),
    h("div", { c: "panel" }, h("h3", {}, "Versión"), h("p", {}, `Tenés la ${S.version}.`), S.actualiza ? sw("Actualizar sola", S.auto, x => set({ auto: x }), MOV ? "Baja las versiones nuevas con wifi. Android te puede pedir que confirmes." : "Baja las versiones nuevas y las instala cuando cerrás la app.") : null)) }
function sources() {
  const u = h("input", { type: "text", value: S.usdb_user, placeholder: "Usuario", "aria-label": "Usuario de USDB" }), p = h("input", { type: "password", placeholder: S.usdb_pw ? "Contraseña guardada" : "Contraseña", "aria-label": "Contraseña de USDB" }), f = h("input", { type: "text", placeholder: "Por ejemplo D:\\UltraStar\\songs", "aria-label": "Carpeta", style: "flex:1" });
  return h("div", { c: "cols" }, h("div", { c: "panel" }, h("h3", {}, "Partituras UltraStar"), h("p", {}, `${S.nindex} en repositorios públicos y ${S.nlocal} en tus carpetas. Se buscan solas en cada tema y se alinean con el audio del video.`), MOV ? null : [h("h4", {}, "Tus carpetas"), h("p", {}, "Por ejemplo, donde guarda las canciones USDB Syncer. Si la carpeta trae audio y video propios, se usan esos."), S.folders.map(x => h("div", { c: "line" }, h("span", {}, x), h("button", { onclick: () => { set({ folders: S.folders.filter(y => y !== x) }); settings() } }, "Quitar"))), h("div", { c: "line" }, f, h("button", { onclick: () => { if (f.value.trim()) { set({ folders: [...S.folders, f.value.trim().replace(/^"|"$/g, "")] }); setTimeout(settings, 700) } } }, "Agregar"))]),
    h("div", { c: "panel" }, h("h3", {}, "Cuenta de USDB"), h("p", {}, "usdb.animux.de tiene unas 30.000 partituras, pero exige una cuenta gratuita. Con tu usuario, la app las busca y las baja sola."), h("div", { c: "line" }, u, p, h("button", { c: "go", onclick: () => { send({ c: "usdb", user: u.value.trim(), pw: p.value }); toast("Conectando con USDB…"); setTimeout(settings, 3500) } }, "Conectar")), h("p", {}, S.usdb_state ? `Estado: ${S.usdb_state}` : "Sin conectar."), h("p", {}, MOV ? "La contraseña se guarda cifrada en el celular." : "La contraseña se guarda cifrada con tu usuario de Windows.")),
    h("div", { c: "panel" }, h("h3", {}, "Fuentes de letra"), h("p", {}, "Better Lyrics, YouLy+ y LRC.RED (Apple), QQ Music, YouTube Music, LRCLIB, Unison, NetEase, KuGou y los subtítulos de YouTube, todas a la vez. Gana la que tiene tiempo por palabra y dura lo mismo que el video. Se puede cambiar mientras cantás, en Controles.")));
}
async function ranking() { const r = await api("rank"), v = $("#ranking"), nm = id => S.profiles.find(p => p.id === id); v.replaceChildren(r.length ? h("table", {}, h("tr", {}, ["", "Cantante", "Tema", "Puntos", "Afinación"].map(x => h("th", {}, x))), r.map((x, i) => { const p = nm(x.profile); return h("tr", {}, h("td", {}, i + 1), h("td", { style: `color:${p ? p.color : "inherit"}` }, p ? `${p.icon} ${p.name}` : "Perfil borrado"), h("td", {}, `${x.title} · ${x.artist}`), h("td", {}, h("b", {}, num(x.score)), " ", (S.niveles[x.level] || {}).icono || "", x.v > 1 ? "" : h("small", { style: "color:var(--dim)" }, " reglas viejas")), h("td", {}, x.acc + " %")) })) : h("p", { c: "load vacio" }, "(・o・) Todavía no hay puntajes. Cantá algo y aparecés acá.")) }
const callar = () => $$("#grabaciones audio").forEach(a => a.pause());
async function grabaciones() {
  const r = await api("recs"), v = $("#grabaciones"), url = f => `/api/rec?` + new URLSearchParams({ f, k: K });
  if (!r.length) return v.replaceChildren(h("p", { c: "load vacio" }, "(・o・) Todavía no hay grabaciones. Al terminar una canción, tu actuación queda guardada acá."));
  v.replaceChildren(h("div", { c: "line" }, h("span", { style: "color:var(--dim)" }, `${r.length} ${r.length === 1 ? "grabación" : "grabaciones"} · ${Math.round(r.reduce((a, x) => a + x.b, 0) / 1e6)} MB`), MOV ? null : h("button", { onclick: () => send({ c: "recdir" }) }, "Abrir la carpeta")),
    ...r.map(x => { const m = x.f.replace(/\.\w+$/, "").match(/^(.*?)\s*\d{4}-\d\d-\d\d \d\d\.\d\d$/), au = h("audio", { controls: true, preload: "metadata", src: url(x.f), onplay: () => $$("#grabaciones audio").forEach(a => a !== au && a.pause()) });
      const fila = h("div", { c: "rec" }, h("div", {}, h("b", {}, m ? m[1] : x.f), h("small", {}, new Date(x.t * 1000).toLocaleString("es-AR", { dateStyle: "long", timeStyle: "short" }))), au,
        MOV ? h("button", { onclick: () => send({ c: "recsh", f: x.f }) }, "Compartir") : null, h("button", { c: "quiet", onclick: e => { if (!e.target.dataset.s) { e.target.dataset.s = 1; e.target.textContent = "¿Seguro?"; return } au.pause(); au.removeAttribute("src"); au.load(); setTimeout(() => { send({ c: "recdel", f: x.f }); setTimeout(grabaciones, 500) }, 150) } }, "Borrar")); return fila }));
}
const ICONS = [..."🎤🎧🎸🎷🥁🎹🎻🎺🔥⭐🌙🌈⚡💎👑🚀🦊🐸🦄🐱🐶🐼🐯🐧🦁🐙🦋🌵🌸🍕🍓🍩⚽🎮😎🤠👻🤖👽🥷"];
const primera = t => Intl.Segmenter ? [...new Intl.Segmenter("es").segment(t.trim())].map(x => x.segment)[0] || "" : t.trim().slice(0, 8);      // un emoji puede ser varias letras
const nuevo = () => { const u = S.profiles.map(p => p.color), n = u.length, p = { id: "p" + Date.now(), name: "Cantante " + (n + 1), color: S.colors.find(c => !u.includes(c)) || S.colors[n % S.colors.length], icon: ICONS[n % ICONS.length] }; send({ c: "perfil", ...p }); S.profiles.push({ ...p, xp: 0 }); setTimeout(() => HUEVO("nacer"), 700); return p.id };
const num = x => Math.round(x || 0).toLocaleString("es-AR"), nota8 = m => `${nn(m)}${Math.floor(Math.round(m) / 12) - 1}`;
let psel = null, pn = 0;
async function perfiles() {
  const n = ++pn, v = $("#perfiles"); if (!S.profiles.some(p => p.id === psel)) psel = (S.profiles.find(p => p.id === S.players[0]) || S.profiles[0]).id;
  const p = S.profiles.find(x => x.id === psel), s = await api("stats", { p: psel }).catch(() => null); if (n !== pn) return; if (!s) return v.replaceChildren(h("p", { c: "load" }, "No pude leer las estadísticas."));
  const up = o => send({ c: "perfil", id: psel, ...o }), [l, f] = level(p.xp || 0), ir = id => { psel = id; perfiles() }, tile = (t, x) => h("div", {}, h("b", {}, x), h("span", {}, t));
    v.replaceChildren(h("div", { c: "cant" }, S.profiles.map(x => h("button", { c: x.id === psel ? "on" : "", style: `--c:${x.color}`, onclick: () => ir(x.id) }, h("i", {}, x.icon), h("span", {}, h("b", {}, x.name), h("small", {}, `Nivel ${level(x.xp || 0)[0]}`)))), h("button", { onclick: () => { psel = nuevo(); perfiles.foco = true; perfiles() } }, h("i", {}, "+"), h("span", {}, h("b", {}, "Nuevo cantante")))),
    h("div", { c: "cols", style: `--c:${p.color}` }, h("div", { c: "panel" }, h("div", { c: "prof" }, h("div", { c: "ic" }, p.icon), h("div", { style: "flex:1;min-width:0" }, h("label", { c: "campo" }, "Nombre", h("input", { type: "text", id: "pnom", value: p.name, maxLength: 24, onfocus: e => e.target.select(), oninput: e => { clearTimeout(up.t); const x = e.target.value; const o = $(".cant .on b"); if (o && x.trim()) o.textContent = x; up.t = setTimeout(() => x.trim() && up({ name: x }), 400) }, spellcheck: false, autocomplete: "off", onkeydown: e => { if (e.key === "Enter") e.target.blur() }, onblur: e => { clearTimeout(up.t); perfiles.quieto = Date.now() + 300; const x = e.target.value; if (!x.trim()) e.target.value = p.name; else if (x !== p.name) up({ name: x }) } })), h("div", { c: "xp", title: `${num(p.xp)} de experiencia` }, h("i", { style: `width:${f * 100}%` })), h("small", {}, `Nivel ${l} · ${num(p.xp)} de experiencia`))),
      h("h4", {}, "Ícono"), h("div", { c: "chips icos" }, ICONS.map(x => h("button", { c: x === p.icon ? "on" : "", "aria-label": "Ícono " + x, onclick: () => up({ icon: x }) }, x)), h("input", { type: "text", placeholder: "Otro", "aria-label": "Otro emoji", title: MOV ? "Escribí un emoji" : "Escribí un emoji (Windows + punto)", value: ICONS.includes(p.icon) ? "" : p.icon, onchange: e => { const x = primera(e.target.value); e.target.blur(); if (x) up({ icon: x }) } })),
      h("h4", {}, "Color"), h("div", { c: "chips" }, S.colors.map((c, k) => h("button", { c: "col" + (c === p.color ? " on" : ""), "aria-label": `Color ${k + 1}`, style: `background:${c}`, onclick: () => up({ color: c }) }))),
      h("div", { c: "line" }, (MOV ? [0] : [0, 1]).map(i => h("button", { c: S.players[i] === p.id ? "on" : "", onclick: () => canta(i, p.id) }, S.players[i] === p.id ? (MOV ? "✓ Canta ahora" : `✓ Micrófono ${i + 1}`) : MOV ? "Que cante" : `Usar en el micrófono ${i + 1}`)),
        S.profiles.length > 1 ? h("button", { c: "quiet", style: "margin-left:auto", onclick: e => { if (!e.target.dataset.s) { e.target.dataset.s = 1; e.target.textContent = "¿Seguro? Tocá otra vez"; return } send({ c: "perfilx", id: p.id }) } }, "Borrar perfil") : null)),
      h("div", { c: "panel" }, h("h3", {}, "Estadísticas"), s.n ? [h("div", { c: "tiles" }, tile("Mejor puntaje", num(s.best)), tile("Promedio", num(s.avg)), tile("Afinación media", Math.round(s.acc) + " %"), tile(s.n === 1 ? "Vez que cantó" : "Veces que cantó", num(s.n)), tile(s.songs === 1 ? "Canción distinta" : "Canciones distintas", num(s.songs)), tile("Temas donde va primero", num(s.records))),
        h("dl", {}, [["Versos perfectos", num(s.perfect)], ["Notas doradas", num(s.gold)], ["Notas clavadas", num(s.notas[4])], ["Mejor racha de notas", num(s.racha)], ["Mejor racha de versos", num(s.combo)], s.artist ? ["Lo que más canta", s.artist] : null].filter(Boolean).map(([a, b]) => [h("dt", {}, a), h("dd", {}, b)])), notasB(s.notas), h("h4", {}, "Niveles aprobados"), h("div", { c: "chips medallas" }, Object.entries(S.niveles).map(([k, n]) => h("span", { c: s.niveles[k].ok ? "ok" : "", title: `${n.nombre}: se aprueba con ${num(n.pasa)}` }, h("i", {}, n.icono), n.nombre, s.niveles[k].ok ? ` ×${s.niveles[k].ok}` : ""))),
        s.viejas ? h("p", {}, `${s.viejas === 1 ? "Una actuación es" : s.viejas + " actuaciones son"} de antes del puntaje nuevo: cuentan como cantadas, pero no como récord.`) : null] : h("p", {}, `Todavía no hay datos. ${p.name} tiene que cantar una canción hasta el final.`)),
      vozPanel(s.voz, p), p.examen ? h("div", { c: "panel" }, h("h3", {}, "🩺 Examen de voz"), ...boletin(p.examen)) : null, s.n ? h("div", { c: "panel ancho" }, h("h3", {}, "Canción por canción"), h("div", { c: "temas" }, [...s.canciones].sort((a, b) => b.best - a.best).map(filaTema))) : null));
  if (perfiles.foco) { perfiles.foco = false; const x = $("#pnom"); x && x.focus() }
}
/* pone a cantar un perfil en un micrófono; si estaba en el otro, se cambian */
function canta(i, id) { const pl = [...S.players]; if (id && pl[1 - i] === id) pl[1 - i] = pl[i]; pl[i] = id; set({ players: pl }); dock(); if ($("#perfiles").classList.contains("on")) perfiles() }
function modal(t, ...c) { const v = $("#cal"); if (v) v.remove(); const el = h("div", { id: "cal", role: "dialog", "aria-label": t, onclick: e => e.target === el && el.remove() }, h("div", { c: "box" }, h("h2", {}, t), ...c)); document.body.append(el); return el }
function quien(i) {
  const cerrar = () => $("#cal").remove(), fila = (ic, t, d, on, fn) => h("button", { c: on ? "on" : "", onclick: () => { cerrar(); fn() } }, h("i", {}, ic), h("span", {}, h("b", {}, t), h("small", {}, d)));
  modal(MOV ? "¿Quién canta?" : `¿Quién canta en el micrófono ${i + 1}?`, h("div", { c: "cant alto" }, S.profiles.map(p => { const b = fila(p.icon, p.name, `Nivel ${level(p.xp || 0)[0]}` + (!MOV && S.players[1 - i] === p.id && S.mics[1 - i].on ? ` · ahora en el micrófono ${2 - i}` : ""), S.players[i] === p.id, () => canta(i, p.id)); b.style.setProperty("--c", p.color); return b }),
    fila("👤", "Invitado", "No guarda puntaje", !prof(i).id, () => canta(i, null))),
    h("div", { c: "line" }, h("button", { onclick: () => { cerrar(); psel = nuevo(); perfiles.foco = true; canta(i, psel); $("#tabs [data-t=perfiles]").click() } }, "Nuevo cantante"), h("button", { onclick: () => { cerrar(); psel = prof(i).id || psel; $("#tabs [data-t=perfiles]").click() } }, "Editar perfiles"), h("button", { c: "quiet", onclick: cerrar }, "Cerrar")));
}

/* ---------- cuenta de YouTube ---------- */
function pideCuenta(modo, v) {
  modal(modo > 1 ? "Volvé a iniciar sesión" : "YouTube pide iniciar sesión", h("p", {}, modo > 1 ? "YouTube no aceptó la sesión guardada: puede haber vencido, o ese video pide una cuenta con la edad confirmada." : "A veces YouTube desconfía de una conexión a internet y exige una cuenta para dejar escuchar las canciones. Entrás una sola vez y seguís cantando."),
    h("p", {}, "Se abre la página de Google. La app no ve tu contraseña: guarda solo la sesión, cifrada " + (MOV ? "en este celular." : "en esta PC.")), h("p", {}, "Si podés, usá una cuenta secundaria: YouTube puede limitar las que se usan fuera de su app."),
    h("div", { c: "line" }, h("button", { c: "go", onclick: () => { $("#cal").remove(); entrar(v) } }, "Iniciar sesión"), h("button", { onclick: () => $("#cal").remove() }, "Ahora no")));
}
function entrar(v) { entrar.v = v; toast("Abriendo la página de Google…"); send({ c: "yt" }) }
function cuentaP() {
  return h("div", { c: "cols" }, h("div", { c: "panel" }, h("h3", {}, "Cuenta de YouTube"), h("p", {}, S.yt ? "Hay una sesión iniciada. La app la usa solo cuando YouTube la exige." : S.yt_exige ? "YouTube está pidiendo una cuenta en esta conexión. Iniciá sesión para seguir cantando." : "No hace falta para cantar. Sirve si aparece el aviso «YouTube pide iniciar sesión», o para videos con límite de edad."),
    h("div", { c: "line" }, h("button", { c: S.yt ? "" : "go", onclick: () => entrar() }, S.yt ? "Cambiar de cuenta" : "Iniciar sesión"), S.yt ? h("button", { onclick: () => send({ c: "ytx" }) }, "Cerrar sesión") : null),
    h("p", {}, "Entrás en la página de Google y la app no ve tu contraseña. La sesión queda cifrada " + (MOV ? "en este celular" : "en esta PC") + " y solo se usa con YouTube."), h("p", {}, "Si podés, usá una cuenta secundaria: YouTube puede limitar las que se usan fuera de su app.")));
}
function welcome() {
  S.first = false; set({ first: false }); const el = h("div", { id: "cal" }); document.body.append(el);
  el.append(h("div", { c: "box" }, h("h2", {}, "Antes de cantar"), h("p", {}, "Calibrá el micrófono: en menos de medio minuto la app mide el ruido, el eco y tu voz, y se configura sola."), h("p", {}, MOV ? "Con auriculares de cable te escuchás con efectos. Sin auriculares también anda: la app saca la música de tu micrófono." : "Si cantan de a dos, encendé el segundo micrófono abajo. Ahí mismo elegís auriculares o parlantes."), h("div", { c: "line" }, h("button", { c: "go", onclick: () => { el.remove(); calib(0) } }, "Calibrar ahora"), h("button", { onclick: () => el.remove() }, "Después"))));
}

/* ---------- cantar ---------- */
const mute = () => $$("#res audio").forEach(a => a.pause());   // corta la grabación que se esté escuchando
function start(v) { AF.corre++; INS.calla(); clearInterval(AF.metro); AF.metro = 0; if ($("#cal")) $("#cal").remove(); mute(); SND.parar(); if (!$("#chat").hidden) chat(false); callar(); cur = v; song = null; last = v; $("#res").hidden = true; $("#prep").hidden = false; $("#prep img").src = v.thumb || ""; $("#prep h2").textContent = v.song || v.title; $("#prep p").textContent = v.artist || v.channel || ""; $("#prep ul").replaceChildren(); const V = $("#vid"); V.pause(); V.removeAttribute("src"); V.load(); V.className = ""; $("#bg").style.backgroundImage = v.thumb ? `url("${encodeURI(v.thumb)}")` : ""; send({ c: "start", id: v.id, chart: v.chart && typeof v.chart === "string" ? v.chart : null, artist: v.chart && typeof v.chart === "string" ? v.artist : null, title: v.chart && typeof v.chart === "string" ? v.song : null }) }
$("#prepX").onclick = () => { $("#prep").hidden = true; send({ c: "cancel" }); cur = null; if (view === "sing") quit() };
const shade = () => $("#shade").style.opacity = S.dim;
function loadVideo(u) { const v = $("#vid"); if (v.dataset.u === u && v.src) return; v.dataset.u = u; v.src = u; v.oncanplay = () => { v.oncanplay = null; v.className = "on"; syncV(true) } }
function begin() { $("#prep").hidden = true; view = "sing"; vista("v-sing"); HUEVO.empieza(song); $("#pause").hidden = true; $("#mix").hidden = true; $("#tt b").textContent = `${song.title} · ${song.artist}`; $("#tt span").textContent = song.src; shade(); if (song.video) loadVideo(song.video); reset(); if (!song.lines.length) toast("No encontré letra sincronizada para este video. Probá con otra versión del tema.", 1); arranca(); wake(); requestAnimationFrame(draw) }
/* si la letra entra enseguida, primero hay cuenta regresiva y después suena la música */
function arranca() { const l = song && song.lines[0]; previa = 0; if (l && l.s < 3.4) previa = performance.now() + (3.4 - l.s) * 1000; else send({ c: "play" }) }
function quit() { previa = 0; mute(); SND.parar(); view = "home"; vista("v-home"); send({ c: "cancel" }); $("#vid").pause(); $("#res").hidden = true; song = cur = null; api("rank").catch(() => 0); home() }
function tick(m) {
  const t = performance.now(), e = now(); on = m.on; P = Math.abs(m.p - e) > .08 || !m.on ? m.p : e + (m.p - e) * .08; PT = t; lv = m.lv; lat = m.lat;
  llega(m); HUEVO.verso(m); if (m.sc) score = m.sc;
  if (view === "home") { meters(); afinar.oye && afinar.oye(m) }
}
function meters() {
  [0, 1].forEach(i => { const l = lv[i], w = l[0] > .001 ? clamp((20 * Math.log10(l[0]) + 60) / 60, 0, 1) * 100 : 0; for (const e of $$(`.mic[data-i="${i}"] .vu i,.vu[data-i="${i}"] i`)) { e.style.width = (S && S.mics[i].on ? w : 0) + "%"; e.className = l[0] > .97 ? "clip" : "" } const t = $(`.tuner[data-i="${i}"]`); if (t) { t.firstChild.textContent = l[2] ? nn(l[2]) : "–"; t.querySelector("i").style.left = 50 + (l[2] ? (l[2] - Math.round(l[2])) * 100 : 0) + "%" } });
}
function syncV(hard) { const v = $("#vid"); if (!v.src || v.readyState < 2) return; const t = now(); if (!on) { if (!v.paused) v.pause(); if (Math.abs(v.currentTime - t) > .1 && !v.seeking) v.currentTime = t; return } if (v.paused && t < v.duration) v.play().catch(() => { }); const d = t - v.currentTime; if ((hard || Math.abs(d) > .4) && !v.seeking) { v.currentTime = t + .05; v.playbackRate = 1 } else v.playbackRate = Math.abs(d) > .025 ? clamp(1 + d * .6, .9, 1.1) : 1 }
setInterval(() => view === "sing" && syncV(), 250);

/* controles */
let it; const wake = () => { $("#sing").classList.remove("idle"); clearTimeout(it); it = setTimeout(() => $("#mix").hidden && $("#pause").hidden && $("#sing").classList.add("idle"), 2500) }; $("#sing").onmousemove = $("#sing").ontouchstart = wake;
const pause = p => { if (p) { previa = 0; send({ c: "pause" }) } else if (song && P < .1) arranca(); else send({ c: "play" }); $("#pause").hidden = !p; wake() };
$("#pause").onclick = e => { const a = e.target.dataset.a; if (a === "play") pause(0); if (a === "restart") { reset(); (song.cuts || []).forEach(c => c[3] = 0); P = 0; on = false; send({ c: "restart", quieto: true }); arranca(); $("#pause").hidden = true } if (a === "finish") { $("#pause").hidden = true; send({ c: "finish" }) } if (a === "quit") quit(); if (a === "chat") chat(true) };
$("#bBack").onclick = () => pause(1); $("#bMix").onclick = () => { $("#mix").hidden = !$("#mix").hidden; mix() }; const full = () => window.pywebview ? pywebview.api.full() : document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen(); $("#bFull").onclick = full;
const seek = t => { trace = [[], []]; send({ c: "seek", t }) }; $("#bar").onclick = e => seek(e.clientX / innerWidth * song.dur);
let mt; const nudge = d => { song.ms += d; toast(`Letra y notas ${song.ms > 0 ? "+" : ""}${song.ms} ms`); clearTimeout(mt); mt = setTimeout(() => send({ c: "ms", ms: song.ms }), 250); const o = $("#msv"); if (o) o.textContent = song.ms + " ms" };
function mix() {
  if (!song || $("#mix").hidden) return; const keep = $("#mix").scrollTop;
  $("#mix").replaceChildren(h("h4", {}, "Mezcla"), mixS("Voz original del cantante", "vocal", 0, 1, .02, pct, song.mono ? "Este audio es mono: la voz original no se puede separar." : null), mixS("Música", "song", 0, 1.2, .02, pct),
    ...lanes.map(({ i, ks }) => { const v = V(i); return h("div", { "data-re": "m", style: `--c:${col(i)}` }, h("h4", { style: `color:${col(i)}` }, ks.map(k => pj(k).name).join(", ")), slider("Mi voz", v.monitor, 0, 1.5, .05, pct, x => setV(i, { monitor: x }), S.mode === "parlantes" ? (MOV ? "Sin auriculares no se reproduce: haría eco." : "En modo parlantes no se reproduce.") : null), slider("Autotune", v.tune, 0, 1, .05, pct, x => setV(i, { tune: x })), slider("Reverb", v.reverb, 0, 1, .02, pct, x => setV(i, { reverb: x })), presets(i)) }),
    h("h4", {}, "Canción"), h("div", { c: "line" }, h("span", {}, "Tono"), h("button", { onclick: () => send({ c: "key", k: song.key - 1 }) }, "−"), h("b", {}, (song.key > 0 ? "+" : "") + song.key), h("button", { onclick: () => send({ c: "key", k: song.key + 1 }) }, "+")),
    h("div", { c: "line" }, h("span", {}, "Sincronía"), h("button", { title: "Adelantar (←)", onclick: () => nudge(-50) }, "−"), h("b", { id: "msv" }, song.ms + " ms"), h("button", { title: "Atrasar (→)", onclick: () => nudge(50) }, "+")),
    h("h4", {}, "Fuente de letra y notas"), h("select", { style: "width:100%", "aria-label": "Fuente", onchange: e => { reset(); send({ c: "lyric", id: e.target.value }) } }, song.options.map(o => h("option", { value: o.id, selected: o.id === song.sel }, `${o.name} · ${{ notas: "partitura", word: "por palabra", line: "por verso" }[o.sync]}`))),
    slider("Oscurecer el video", S.dim, 0, .95, .05, pct, x => { set({ dim: x }); shade() })); $("#mix").scrollTop = keep; $("#tt span").textContent = song.src;
}
document.onkeydown = e => { if (/INPUT|SELECT/.test(e.target.tagName) && e.target.type !== "range") return; if (!$("#chat").hidden) { if (e.key === "Escape") chat(false); return } if (e.key === "f" || e.key === "F11") { e.preventDefault(); return full() } if (view !== "sing" || !$("#prep").hidden || !$("#res").hidden) return; if (e.key === " ") { e.preventDefault(); pause($("#pause").hidden) } else if (e.key === "Escape") pause($("#pause").hidden); else if (e.key === "c") $("#bMix").click(); else if (e.key.toLowerCase() === "s" && !$("#skip").hidden) $("#skip").click(); else if (e.target.type !== "range" && e.key === "ArrowLeft") nudge(-50); else if (e.target.type !== "range" && e.key === "ArrowRight") nudge(50) };

/* botón Atrás del celular: true si había algo que cerrar */
window.atras = () => {
  if (!$("#chat").hidden) { chat(false); return true }
  if ($("#tour")) { $("#tour").remove(); return true }
  if ($("#cal")) { [...$$("#cal button")].pop().click(); return true }
  if (!$("#prep").hidden) { $("#prepX").click(); return true }
  if (!$("#res").hidden) { quit(); return true }
  if (view === "sing") { if (!$("#mix").hidden) $("#mix").hidden = true; else pause($("#pause").hidden); return true }
  if (!$("#buscar").classList.contains("on")) { $("#tabs button").click(); return true }
  if ($("#results").dataset.q) { $("#q").value = ""; home(); return true }
  return false;
};
window.toast2 = t => toast(t, 1);
window.pausar = () => { callar(); mute(); if (view === "sing" && $("#prep").hidden && $("#res").hidden) pause(1) };

