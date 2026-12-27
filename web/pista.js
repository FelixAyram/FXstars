"use strict";
/* Lo que se ve al cantar: pentagrama con las notas, tu voz, la letra fija y los carteles. */
const VERDE = "#2fe06f", NARANJA = "#ff9d1c", ROJO = "#ff3b57", TINTA = "#0d0a1e", GRIS = "#8d8aa6";
const ARIAL = (s, w = 700) => `${w} ${s}px Arial,"Helvetica Neue",Roboto,sans-serif`, POP = s => `900 ${s}px Impact,"Arial Black","Roboto Condensed",sans-serif`;
const AL = [0, .5, 1, 1.5, 2, 3, 3.5, 4, 4.5, 5, 5.5, 6], paso = m => { const a = Math.floor(m), f = m - a, p = x => Math.floor(x / 12) * 7 + AL[((x % 12) + 12) % 12]; return p(a) * (1 - f) + p(a + 1) * f };   // altura en el pentagrama
const pal = n => (n.x || "").replace(/~/g, "").trim(), nota12 = m => NOTES[((Math.round(m) % 12) + 12) % 12];
let P = 0, PT = 0, on = false, trace = [[], []], score = [], shown = [], stick = [], boom = [], sparks = [], lanes = [], lyr = [], jug = [], huecos = [], err = [0, 0], combo = [];
const now = () => on ? P + (performance.now() - PT) / 1000 : P, sv = [{ t: 0 }, { t: 0 }];
const pj = k => { const j = jug[k] || {}; return S.profiles.find(p => p.id === j.pid) || { name: "Invitado", icon: "🎤", color: S.colors[k % S.colors.length] } };
const cj = k => { const ya = []; for (let i = 0; ; i++) { let c = pj(i).color; if (ya.includes(c)) c = S.colors.find(x => !ya.includes(x)) || c; if (i >= k) return c; ya.push(c) } };
const deQuien = l => { const k = l.who ? jug.findIndex(j => j.who === l.who) : -1; return k };
const cv = $("#cv"), g = cv.getContext("2d"); let W, HH, D;
const reset = () => { trace = [[], []]; sv[0] = { t: 0 }; sv[1] = { t: 0 }; score = []; shown = []; stick = []; boom = []; sparks = []; combo = []; if (song) for (const l of song.lines) for (const n of l.notes) delete n.gr };
function layout() {
  if (!song) return; jug = song.jug || []; const mics = [...new Set(jug.map(j => j.mic))], viejas = new Map(lanes.flatMap(L => L.notes.map(n => [n.s.toFixed(2), n.gr])));
  lanes = mics.map(i => {
    const ks = jug.map((j, k) => j.mic === i ? k : -1).filter(k => k >= 0), lines = song.lines.filter(l => !l.who || ks.some(k => jug[k].who === l.who)), notes = lines.flatMap(l => l.notes.map(n => { n.who = l.who; return n })).filter(n => n.t !== "f");
    const ps = notes.filter(n => n.p != null).map(n => n.p).sort((a, b) => a - b), med = ps[ps.length >> 1] || 60, oct = 12 * Math.round((71 - med) / 12);
    let lo = paso((ps[ps.length * .01 | 0] || 60) + oct) - 1.5, hi = paso((ps[ps.length * .99 | 0] || 66) + oct) + 1.5; lo = Math.min(lo, 36); hi = Math.max(hi, 46);
    return { i, ks, lines, notes, oct, lo, hi, dir: 0 };
  });
  for (const L of lanes) for (const n of L.notes) if (viejas.get(n.s.toFixed(2)) != null) n.gr = viejas.get(n.s.toFixed(2));
  lyr = song.lines;
  /* velocidad: que la mayoría de las sílabas entre al lado de su nota */
  const r = []; for (const l of lyr) l.notes.forEach((n, i) => { const q = l.notes[i + 1]; if (q && pal(n)) r.push((pal(n).length + .8) / Math.max(.08, q.s - n.s)) }); r.sort((a, b) => a - b); song.densa = r[r.length * .8 | 0] || 12;
  huecos = []; let fin = 0; for (const l of lyr) { if (l.s - fin > 7.5) huecos.push([fin, l.s]); fin = Math.max(fin, l.e) } song.ult = fin;
}
const size = () => { D = Math.min(2, devicePixelRatio || 1); const w = innerWidth, x = innerHeight; if (cv.width !== (w * D | 0) || cv.height !== (x * D | 0)) { cv.width = w * D | 0; cv.height = x * D | 0 } W = w; HH = x; g.setTransform(D, 0, 0, D, 0, 0) };
const rr = (x, y, w, q, r) => { r = Math.max(0, Math.min(r, w / 2, q / 2)); g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + q, r); g.arcTo(x + w, y + q, x, y + q, r); g.arcTo(x, y + q, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath() };
const chica = () => W < 760 || HH < 480;
const texto = (s, x, y, f, c, b = .16) => { g.font = f; const z = parseFloat(f.match(/([\d.]+)px/)[1]); g.lineJoin = "round"; if (b) { g.strokeStyle = TINTA; g.lineWidth = z * b * 2; g.strokeText(s, x, y) } g.fillStyle = c; g.fillText(s, x, y) };

/* ---------- lo que llega del motor ---------- */
/* r = [micrófono, tiempo, nota, valor 0..1, desvío]. Guarda en r[5] el escalón a dibujar y en r[6] el color */
function soft(r) {
  const s = sv[r[0]], dt = r[1] - s.t; if (dt > .2 || dt < 0) { s.q = []; s.lv = s.c = 0; s.v = 0 } s.q = s.q || []; s.t = r[1]; if (!(r[2] > 0)) { r[5] = 0; if ((s.g = (s.g || 0) + 1) > 14) { s.lv = 0; s.q = [] } return } s.g = 0;
  s.q.push(r[2]); if (s.q.length > 17) s.q.shift(); const med = [...s.q].sort((a, b) => a - b)[s.q.length >> 1];
  s.v = (s.v || 0) + (r[3] - (s.v || 0)) * .2; const obj = r[4] == null ? null : Math.round(r[2] - r[4]);
  if (obj != null && s.v > .75) { s.lv = obj; s.c = 0 } else if (!s.lv) s.lv = Math.round(med); else if (Math.abs(med - s.lv) > .8) { if (++s.c > 5) { s.lv = Math.round(med); s.c = 0 } } else s.c = 0;
  r[5] = s.lv; r[6] = r[4] == null ? "#b9b6d6" : s.v > .72 ? VERDE : s.v > .22 ? NARANJA : ROJO; err[r[0]] = r[4] == null ? 0 : err[r[0]] * .85 + r[4] * .15; s.obj = obj; s.col = r[6];
}
const uno = l => l[Math.random() * l.length | 0];
const NOTA = { 4: ["¡CLAVADA!", "¡JUSTO!", "¡AHÍ!", "¡ESO!"], 3: ["¡Bien!", "¡Dale!"], 2: ["Casi…", "¡Uy, casi!"], alta: ["¡Bajá!", "¡Te fuiste!"], baja: ["¡Subí!", "¡Más arriba!"] };
const VERSO = {
  6: [["¡PERFECTO!", "ヽ(★ω★)ノ"], ["¡GUAAAU!", "(⊙o⊙)"], ["¡DE OTRO PLANETA!", "👽"], ["¡TREMENDO!", "🤯"], ["¡QUÉ VOZARRÓN!", "🦁"]],
  5: [["¡GENIAL!", "(•̀ᴗ•́)و"], ["¡LA ROMPÉS!", "💥"], ["¡FUEGO!", "🔥"], ["¡TEMAZO!", "🕺"]], 4: [["¡BIEN AHÍ!", "👍"], ["¡VA QUEDANDO!", "(¬‿¬)"], ["¡ESO, ESO!", "👏"]],
  3: [["MASO…", "(・_・;)"], ["CASI, CASI", "🤏"], ["ZAFASTE", "😅"]], 2: [["¡AY, AY, AY!", "🙉"], ["EL PERRO AÚLLA", "🐶"], ["SE ROMPIÓ UN VASO", "🥂"]],
  1: [["¡HORRIBLE!", "(╯°□°)╯"], ["¡MIS OÍDOS!", "🙈"], ["¿ESO ERA UN GATO?", "🐱"], ["LLAMEN A UN VECINO", "🚨"]], 0: [["¿TE DORMISTE?", "😴"], ["¿HOLA? ¿HAY ALGUIEN?", "🦗"], ["SE OYE EL SILENCIO", "🤐"]]
};
const PAL = { 6: ["#ffe600", "#ff2e74", "#00d0ff"], 5: ["#2fe06f", "#ffe600", "#ff2e74"], 4: ["#00d0ff", "#ffffff", "#ffe600"], 3: ["#ff9d1c", "#ffe600", "#ffffff"], 2: ["#ff7a45", "#7b5cff", "#ffe600"], 1: ["#ff3b57", "#5a1fb0", "#ffe600"], 0: ["#6f6b93", "#3a3658", "#ffffff"] };
function llega(m) {
  const T = performance.now();
  for (const r of m.tr || []) { const a = trace[r[0]]; soft(r); a.push(r); if (a.length > 900) a.splice(0, 300); if (r[3] > .8 && Math.random() < .16) sparks.push({ i: r[0], m: r[5], b: T, vx: -50 - Math.random() * 130, vy: Math.random() * 160 - 90, c: uno([VERDE, "#ffe600", "#fff"]) }) }
  for (const e of m.nt || []) {
    const L = lanes.find(l => l.ks.includes(e.pl)), n = L && L.notes.find(n => Math.abs(n.s - e.s) < .012); if (!n) continue; if (n.gr == null || e.g > n.gr) n.gr = e.g; combo[e.pl] = e.c;
    const largo = n.e - n.s; if (e.q || n.p == null || (stick.length && T - stick[stick.length - 1].b < 650)) continue;
    const w = e.g >= 2 ? (e.g === 4 || largo > .35 ? uno(NOTA[e.g]) : null) : e.g === 1 ? (e.d > 0 ? "▼ " + uno(NOTA.alta) : "▲ " + uno(NOTA.baja)) : null; if (w && (largo > .22 || e.g === 4 && e.c % 3 === 0)) stick.push({ L, n, w, b: T, c: e.g >= 3 ? VERDE : e.g === 2 ? NARANJA : ROJO, a: Math.random() * .3 - .15 });
    if (e.c && e.c % 10 === 0) boom.push({ L, b: T, t: `COMBO ×${e.c}`, k: uno(["⚡", "🔥", "🚀", "💣", "(ﾉ◕ヮ◕)ﾉ"]), p: ["#ff2e74", "#ffe600", "#00d0ff"], z: 1.12, a: -.1 });
  }
  for (const l of m.ln || []) { const L = lanes.find(x => x.ks.includes(l.pl)); if (!L || l.t < .6) continue; if (boom.some(b => b.L === L && T - b.b < 700)) continue; const [t, k] = uno(VERSO[l.g]); boom.push({ L, b: T, t, k, p: PAL[l.g], z: .75 + l.g * .06, a: Math.random() * .22 - .11, mal: l.g < 2 }) }
  stick = stick.filter(s => T - s.b < 1100); boom = boom.filter(s => T - s.b < 1700).slice(-4); sparks = sparks.filter(s => T - s.b < 700).slice(-120);
}

/* ---------- dibujo ---------- */
function estallido(x, y, R, b, T) {
  const a = (T - b.b) / 1700; if (a >= 1) return; const e = a < .12 ? 1 - Math.pow(1 - a / .12, 3) * 1 : 1, reb = a < .3 ? 1 + Math.sin(a / .3 * Math.PI * 3) * .14 * (1 - a / .3) : 1, k = e * reb * b.z * (a > .86 ? 1 + (a - .86) * 2 : 1), pts = 15;
  g.save(); g.globalAlpha = a > .86 ? (1 - a) / .14 : 1; g.translate(x + (b.mal ? Math.sin(T / 26) * 5 * (1 - a) : 0), y); g.rotate(b.a + Math.sin(T / 170) * .025); g.scale(k, k);
  const star = (r1, r2, f) => { g.beginPath(); for (let i = 0; i < pts * 2; i++) { const u = i * Math.PI / pts + f, r = (i % 2 ? r2 : r1 * (.86 + .2 * Math.abs(Math.sin(i * 2.7 + b.b)))); g.lineTo(Math.cos(u) * r * 1.42, Math.sin(u) * r * .82) } g.closePath() };
  g.fillStyle = TINTA; g.save(); g.translate(R * .07, R * .09); star(R * 1.08, R * .78, 0); g.fill(); g.restore();
  g.lineJoin = "round"; g.lineWidth = R * .07; g.strokeStyle = TINTA; star(R * 1.06, R * .76, 0); g.stroke(); g.fillStyle = b.p[1]; g.fill(); star(R * .88, R * .66, .1); g.fillStyle = b.p[0]; g.fill(); g.lineWidth = R * .035; g.stroke();
  g.save(); g.clip(); g.fillStyle = b.p[2]; g.globalAlpha *= .5; const q = R * .1; for (let i = -14; i < 15; i++) for (let j = 0; j < 9; j++) { const d = q * .44 * (j / 9); g.beginPath(); g.arc(i * q + (j % 2) * q / 2, j * q * .9, d, 0, 7); g.fill() } g.restore();
  g.textAlign = "center"; let z = R * .4; g.font = POP(z); const ps = b.t.split(" "); let ls = [b.t]; if (b.t.length > 11 && ps.length > 1) { const m = Math.ceil(ps.length / 2); ls = [ps.slice(0, m).join(" "), ps.slice(m).join(" ")] } const an = Math.max(...ls.map(l => g.measureText(l).width)); z *= Math.min(1.25, R * 1.85 / an); if (ls.length > 1) z = Math.min(z, R * .36);
  ls.forEach((l, i) => { const yy = (i - (ls.length - 1) / 2) * z * 1.02 + z * .2; g.fillStyle = TINTA; g.font = POP(z); g.lineWidth = z * .24; g.strokeStyle = TINTA; g.strokeText(l, z * .06, yy + z * .08); texto(l, 0, yy, POP(z), "#fff", .1) });
  texto(b.k, 0, ls.length * z * .5 + R * .34, ARIAL(R * .24), "#fff", .12); g.restore();
}
function clave(x, y, q, z) {      // clave de sol
  g.save(); g.translate(x, y); g.scale(q / 10, q / 10); g.strokeStyle = "#ffffffd8"; g.lineWidth = 2.6; g.lineCap = "round"; g.beginPath(); g.moveTo(1, 8); g.bezierCurveTo(-7, 6, -6, -6, 3, -7); g.bezierCurveTo(13, -8, 15, 6, 6, 10); g.bezierCurveTo(-6, 14, -17, 4, -13, -9); g.bezierCurveTo(-9, -22, 9, -28, 8, -42); g.bezierCurveTo(7, -54, -1, -50, -2, -38); g.bezierCurveTo(-2, -20, 7, 12, 7, 24); g.bezierCurveTo(6, 34, -6, 33, -6, 26); g.stroke(); g.beginPath(); g.arc(-4, 26, 3.4, 0, 7); g.fillStyle = "#ffffffd8"; g.fill(); if (z) { g.font = ARIAL(15); g.textAlign = "center"; g.fillText("8", 3, z > 0 ? 48 : -56) } g.restore();
}
function draw() {
  if (view !== "sing" || !song || !$("#res").hidden) return; requestAnimationFrame(draw); size(); g.clearRect(0, 0, W, HH); const t = now(), T = performance.now();
  $("#bar i").style.width = clamp(t / song.dur, 0, 1) * 100 + "%"; saltos(t);
  if (on && S.skip) for (const c of song.cuts || []) if (t > c[0] + .15 && t < c[1] - 1 && !c[3]) { c[3] = 1; if (!song.lines.some(l => l.s < c[1] && l.e > c[0])) { send({ c: "seek", t: c[1] }); toast(c[2] === "music_offtopic" ? "Salteo una parte sin música" : "Salteo un aviso") } }
  const top = chica() ? 48 : 66, ley = Math.min(HH * (lanes.length > 1 ? .24 : .27), W < HH ? 210 : 330), bot = HH - ley, each = (bot - top) / lanes.length; lanes.forEach((L, k) => lane(L, top + k * each, each - 8, t, T)); lyrics(t, bot, ley);
}
/* partes sin letra: botón para saltarlas, o solas si está pedido */
function saltos(t) {
  const b = $("#skip"), q = huecos.find(x => t >= x[0] - .2 && t < x[1] - 5), ya = song.ult && t > song.ult + .6; let d = null, tx = "";
  if (q) { d = q[1] - 3.5; tx = `Saltar ${Math.round(q[1] - t)} s de música` } else if (ya && lyr.length) { d = -1; tx = "Ver mi puntaje" }
  b.hidden = d == null || !$("#pause").hidden; if (d == null) return; if (b.dataset.t !== tx) { b.dataset.t = tx; b.replaceChildren(h("span", {}, tx), h("i", {}, d < 0 ? "🏁" : "⏩")) } b.onclick = () => d < 0 ? send({ c: "finish" }) : seek(d);
  if (on && S.saltar && q && t > q[0] + .8 && q.ya !== 1) { q.ya = 1; seek(d); toast("Salto directo a la parte que se canta ⏩") }
}
function lane(L, y, H, t, T) {
  const ch = chica(), vert = W < HH, px = W * (vert ? .2 : .25), c0 = cj(L.ks[0]), pie = 10, cab = ch ? 40 : 54, q = (H - pie - cab) / (L.hi - L.lo), Y = m => y + H - pie - (paso(m + L.oct) - L.lo) * q, nh = clamp(q * 1.9, ch ? 25 : 42, ch ? 44 : 70), fz = clamp(nh * .84, ch ? 20 : 34, ch ? 34 : 54);
  const pps = clamp(song.densa * fz * .5, W / (vert ? 3 : 6), W / (vert ? 1.9 : 3)), X = s => px + (s - t) * pps, vis = L.notes.filter(n => n.e > t - px / pps - .3 && n.s < t + (W - px) / pps + .3);
  g.fillStyle = "#0d0a1eb8"; g.fillRect(0, y, W, H); g.save(); g.beginPath(); g.rect(0, y, W, H); g.clip();
  /* pentagrama: Mi4 Sol4 Si4 Re5 Fa5 */
  const li = [37, 39, 41, 43, 45], yp = p => y + H - pie - (p - L.lo) * q; g.lineWidth = ch ? 1.5 : 2.5; g.strokeStyle = "#ffffff58"; g.beginPath(); for (const p of li) { g.moveTo(0, yp(p)); g.lineTo(W, yp(p)) } g.stroke(); clave(ch ? 20 : 40, yp(39), q * 1.02, L.oct);
  /* compás de fondo: franjas que avanzan */
  g.fillStyle = "#ffffff0a"; for (let s = Math.ceil(t - 2); s < t + 8; s += 2) g.fillRect(X(s), y, pps, H);
  const act = vis.find(n => n.s <= t && n.e >= t), lr = trace[L.i][trace[L.i].length - 1], voz = lr && t - lr[1] < .3 && lr[5] > 0 ? lr : null;
  let nomAnt = null, finAnt = -9;
  for (const n of vis) {
    const x = X(n.s), w = Math.max(9, (n.e - n.s) * pps - 4), gold = n.t === "g" || n.t === "rg", past = n.e < t, cur = n === act, largo = n.e - n.s > 1.1, k = n.who ? jug.findIndex(j => j.who === n.who) : -1; let yy, c;
    if (n.p == null) { yy = y + H - pie - nh; c = "#6d6a8c" } else yy = Y(n.p) - nh / 2;
    if (n.p != null) c = n.q ? "#77739b" : gold ? "#ffd400" : largo ? "#c06bff" : L.ks.length > 1 && k >= 0 ? cj(k) : "#2aa8ff"; if (past) c = n.gr >= 3 ? VERDE : n.gr === 2 ? NARANJA : n.gr === 1 ? ROJO : "#565273";
    /* líneas adicionales */
    if (n.p != null) { const p = paso(n.p + L.oct); g.strokeStyle = "#ffffff58"; g.beginPath(); for (let a = 35; a > p - .3; a -= 2) { g.moveTo(x - 6, yp(a)); g.lineTo(x + w + 6, yp(a)) } for (let a = 47; a < p + .3; a += 2) { g.moveTo(x - 6, yp(a)); g.lineTo(x + w + 6, yp(a)) } g.stroke() }
    const la = cur ? Math.sin(T / 90) * 1.5 + 2 : 0; g.globalAlpha = past && !(n.gr > 0) ? .55 : 1; g.fillStyle = TINTA; rr(x + 3, yy + 5 - la, w, nh + la, nh * .3); g.fill(); rr(x, yy - la, w, nh + la * 2, nh * .3); g.fillStyle = c; g.fill();
    if (gold && !past) { g.save(); g.clip(); g.fillStyle = "#fff8"; const u = (T / 5 + x) % 260; g.beginPath(); g.moveTo(x + u, yy); g.lineTo(x + u + 26, yy); g.lineTo(x + u + 6, yy + nh); g.lineTo(x + u - 20, yy + nh); g.fill(); g.restore() }
    if (n.q && !past) { g.save(); g.clip(); g.strokeStyle = "#0d0a1e70"; g.lineWidth = 3; g.beginPath(); for (let a = -nh; a < w; a += 11) { g.moveTo(x + a, yy + nh); g.lineTo(x + a + nh, yy) } g.stroke(); g.restore() }
    rr(x, yy - la, w, nh + la * 2, nh * .3); g.lineWidth = cur ? 4 : 2.5; g.strokeStyle = cur ? "#fff" : TINTA; g.stroke();
    if (n.p != null) { const nm = nota12(n.p); if (nm !== nomAnt || n.s - finAnt > .8) { g.textAlign = "left"; const zz = ch ? 14 : clamp(nh * .46, 19, 26); if (gold && !past) texto("★ " + nm, x + 2, yy - 7, ARIAL(zz), "#ffd400"); else texto(nm, x + 2, yy - 7, ARIAL(zz), past ? "#ffffffa0" : "#fff") } nomAnt = nm; finAnt = n.e }
    g.globalAlpha = 1;
  }
  /* tu voz: barra al alto que cantaste, con el color de cómo vas */
  const tr = trace[L.i], ini = t - px / pps - .3; let k0 = tr.length; while (k0 > 0 && tr[k0 - 1][1] > ini) k0--; let run = null; const vh = Math.max(7, nh * .34);
  const end = () => { if (run && run.b - run.a > .05) { const x0 = X(run.a), w = Math.max(5, X(run.b) - x0); rr(x0, Y(run.p) - vh / 2, w, vh, vh / 2); g.fillStyle = run.c; g.fill(); g.lineWidth = 2; g.strokeStyle = TINTA; g.stroke() } run = null };
  for (let k = k0; k < tr.length; k++) { const r = tr[k]; if (!(r[5] > 0)) continue; if (run && (r[1] - run.b > .16 || run.p !== r[5] || run.c !== r[6])) end(); if (!run) run = { a: r[1], b: r[1], p: r[5], c: r[6] }; run.b = r[1] } end();
  /* la sílaba va encima de todo: es lo que se lee */
  g.textAlign = "left"; vis.forEach((n, i) => { const w = pal(n) || (n.p != null && n.e - n.s > .25 ? "~" : ""); if (!w) return; const x = X(n.s) + 5, sig = vis[i + 1], lugar = sig && sig.p != null && n.p != null && Math.abs(Y(sig.p) - Y(n.p)) > fz ? 1e9 : sig ? X(sig.s) - x - 2 : 1e9; g.font = ARIAL(fz); const an = g.measureText(w).width, k = clamp(lugar / an, ch ? .5 : .62, 1), yy = n.p == null ? y + H - pie - nh / 2 : Y(n.p); texto(w, x, yy + fz * k * .35, ARIAL(fz * k), n.e < t ? "#ffffffb8" : "#fff", .13) });
  for (const s of sparks) if (s.i === L.i && s.m) { const a = (T - s.b) / 700; g.globalAlpha = 1 - a; g.fillStyle = s.c; g.beginPath(); g.arc(px + s.vx * a, Y(s.m) + s.vy * a + 60 * a * a, 5 * (1 - a) + 1, 0, 7); g.fill() } g.globalAlpha = 1;
  /* acá se canta */
  g.fillStyle = "#fff"; g.fillRect(px - 2, y, 4, H); g.beginPath(); g.moveTo(px - 11, y); g.lineTo(px + 11, y); g.lineTo(px, y + 15); g.fill();
  if (voz) { const yy = clamp(Y(voz[5]), y + 20, y + H - 16), r = clamp(nh * .4, 11, 22); g.fillStyle = voz[6]; g.strokeStyle = "#fff"; g.lineWidth = 4; g.beginPath(); g.arc(px - r - 3, yy, r, 0, 7); g.fill(); g.stroke(); if (act && voz[4] != null && Math.abs(err[L.i]) > .5 && voz[6] !== VERDE) { const s = err[L.i] > 0 ? 1 : -1, u = Math.sin(T / 110) * 5; g.fillStyle = voz[6]; g.strokeStyle = TINTA; g.lineWidth = 4; g.beginPath(); const bx = px - r - 3; g.moveTo(bx - r, yy + s * (r + 9 + u)); g.lineTo(bx + r, yy + s * (r + 9 + u)); g.lineTo(bx, yy + s * (r * 2.1 + 9 + u)); g.closePath(); g.stroke(); g.fill() } }
  for (const s of stick) if (s.L === L) { const a = (T - s.b) / 1100; if (a > 1) continue; g.save(); g.globalAlpha = a > .7 ? (1 - a) / .3 : 1; g.translate(Math.max(ch ? 50 : 90, X((s.n.s + s.n.e) / 2)), clamp(Y(s.n.p) - nh * 1.15 - a * 26, y + 60, y + H)); g.rotate(s.a); const k = Math.min(1, a * 9) * (1 + .25 * Math.max(0, 1 - a * 6)); g.scale(k, k); g.textAlign = "center"; texto(s.w, 0, 0, POP(ch ? 21 : 34), s.c, .13); g.restore() }
  /* tablero: nota que va y nota que hacés */
  const obj = act && act.p != null ? act : vis.find(n => n.s > t && n.p != null), z = ch ? .62 : 1, caja = (x, tit, val, c, sub) => { const w = 148 * z, a = 46 * z; g.fillStyle = TINTA; rr(x + 3, y + 7, w, a, 10); g.fill(); g.fillStyle = c; rr(x, y + 4, w, a, 10); g.fill(); g.lineWidth = 2.5; g.strokeStyle = TINTA; g.stroke(); g.textAlign = "left"; g.fillStyle = TINTA; g.font = ARIAL(13 * z); g.fillText(tit, x + 10 * z, y + 4 + 19 * z); if (sub) g.fillText(sub, x + 10 * z, y + 4 + 36 * z); g.textAlign = "right"; g.font = ARIAL(29 * z); g.fillText(val, x + w - 9 * z, y + 4 + 34 * z) };
  const x0 = ch ? 40 : 84; caja(x0, act ? "CANTÁ" : "VIENE", obj ? nota12(obj.p) : "–", obj && (obj.t === "g" || obj.t === "rg") ? "#ffd400" : "#7fd0ff", obj && (obj.t === "g" || obj.t === "rg") ? "×2" : ""); caja(x0 + 158 * z, "HACÉS", voz ? nota12(voz[5]) : "–", voz ? voz[6] : GRIS, voz && act && voz[4] != null && voz[6] !== VERDE ? (err[L.i] > 0 ? "▼ bajá" : "▲ subí") : voz && voz[6] === VERDE && act && act.p != null && nota12(voz[5]) === nota12(act.p) ? "¡ahí!" : "");
  /* puntajes */
  let xr = W - 14 * z; [...L.ks].reverse().forEach(k => { const f = act && act.who ? jug[k].who === act.who : true; shown[k] = (shown[k] || 0) + ((score[k] || 0) - (shown[k] || 0)) * .12; const tx = Math.round(shown[k]).toLocaleString("es-AR"), sz = (L.ks.length > 1 ? (f ? 34 : 25) : 44) * z; g.textAlign = "right"; g.font = POP(sz); const a = Math.max(g.measureText("0.000").width, g.measureText(tx).width); texto(tx, xr, y + 40 * z, POP(sz), cj(k), .1); const nm = `${pj(k).icon} ${pj(k).name}`.slice(0, 16); g.font = ARIAL(14 * z); const b = g.measureText(nm).width; texto(nm, xr, y + 60 * z, ARIAL(14 * z), "#fff"); if (combo[k] > 2) texto(`🔥 ${combo[k]}`, xr, y + 82 * z, ARIAL(18 * z), "#ffe600"); xr -= Math.max(a, b) + 26 * z });
  g.restore(); const R = Math.min(H * .36, vert ? W * .2 : px * .35, 210), bs = boom.filter(b => b.L === L); bs.forEach(b => { if (b.y == null) b.y = act && act.p != null ? Y(act.p) > y + H * .62 && !vert : false; estallido(vert ? W * .56 : px * .5, b.y ? y + cab + R : y + H - R * (vert ? .9 : 1.05), R, b, T) });
}
/* letra: dos renglones fijos que se turnan; las palabras no se mueven, solo cambian de color */
let filas = [];
function lyrics(t, y, H) {
  g.fillStyle = "#0d0a1ee8"; g.fillRect(0, y, W, H); g.fillStyle = "#ffe600"; g.fillRect(0, y, W, 4); if (!lyr.length) return;
  let i = lyr.findIndex(l => t < l.e + .25); if (i < 0) i = lyr.length - 1; const L = lyr[i], vis = [[], []]; vis[i % 2] = [L, i]; if (lyr[i + 1]) vis[(i + 1) % 2] = [lyr[i + 1], i + 1];
  const big = Math.min(H * .33, W / (W < HH ? 12.5 : 21), 78);
  vis.forEach(([l, n], f) => {
    if (!l) return; const act = n === i, tx = l.notes.map(n => n.x.replace(/^~+\s?$/, m => /\s$/.test(m) ? " " : "").replace(/~/g, "")), k0 = deQuien(l), cc = k0 >= 0 ? cj(k0) : "#ffe600"; g.font = ARIAL(big); let w = tx.map(x => g.measureText(x).width), tot = w.reduce((a, b) => a + b, 0), an = W * .94 - (k0 >= 0 ? big * 1.2 : 0), k = Math.min(1, an / tot), yb = y + H * (f ? .84 : .42); w = w.map(x => x * k); tot *= k; let x = (W - tot) / 2 + (k0 >= 0 ? big * .6 : 0); const x0 = x; g.textAlign = "left"; g.font = ARIAL(big * k);
    if (k0 >= 0) { g.font = ARIAL(big * .7); g.fillStyle = "#fff"; g.fillText(pj(k0).icon, x0 - big * 1.15, yb - big * .04); g.font = ARIAL(big * k) }
    l.notes.forEach((q, j) => { const hecho = act && t >= q.s; g.fillStyle = hecho ? cc : act ? "#fff" : "#a9a6c6"; g.fillText(tx[j], x, yb); if (act && t >= q.s && t < q.e && tx[j].trim()) { g.fillRect(x, yb + big * .13, g.measureText(tx[j].trimEnd()).width, Math.max(4, big * .08)) } x += w[j] });
    /* cuándo entrar: la barra llega a la primera palabra */
    const falta = l.s - t, ant = lyr[n - 1], libre = ant ? l.s - ant.e : 99; if (act && falta > 0 && libre > .9) { const m = Math.min(3.5, libre - .1); if (falta < m) { const u = 1 - falta / m, fx = x0 - (k0 >= 0 ? big * 1.3 : big * .3); g.fillStyle = "#ffffff30"; g.fillRect(0, yb - big * .42, fx, big * .16); g.fillStyle = cc; g.fillRect(0, yb - big * .42, fx * u, big * .16); g.beginPath(); g.arc(fx * u, yb - big * .34, big * .2, 0, 7); g.fill(); g.strokeStyle = "#fff"; g.lineWidth = 3; g.stroke() } else if (falta > 4) { g.textAlign = "center"; g.fillStyle = "#fff"; g.font = ARIAL(big * .42); g.fillText(`Entrás en ${Math.ceil(falta)}`, W / 2, y + H * .13); g.textAlign = "left" } }
  });
}
