"use strict";
/* Lo que se ve al cantar: pentagrama con las notas, tu voz, la letra fija y los carteles. */
const VERDE = "#6fd257", NARANJA = "#ffa53a", ROJO = "#f0566c", TINTA = "#3a2413";
const ARIAL = (s, w = 700) => `${w} ${s}px Arial,"Helvetica Neue",Roboto,sans-serif`, POP = s => `700 ${s}px "Palatino Linotype","Book Antiqua",Palatino,"Noto Serif",serif`;
const AL = [0, .5, 1, 1.5, 2, 3, 3.5, 4, 4.5, 5, 5.5, 6], paso = m => { const a = Math.floor(m), f = m - a, p = x => Math.floor(x / 12) * 7 + AL[((x % 12) + 12) % 12]; return p(a) * (1 - f) + p(a + 1) * f };   // altura en el pentagrama
const pal = n => { const s = (n.x || "").replace(/~/g, "").trim(); return /[^\s!?¡¿.,;:…"'()\-–—]/.test(s) ? s : "" }, nota12 = m => NOTES[((Math.round(m) % 12) + 12) % 12];
let previa = 0, P = 0, PT = 0, on = false, trace = [[], []], score = [], shown = [], stick = [], boom = [], sparks = [], lanes = [], lyr = [], jug = [], huecos = [], err = [0, 0], combo = [];
const now = () => previa ? Math.min(0, (performance.now() - previa) / 1000) : on ? P + (performance.now() - PT) / 1000 : P, sv = [{ t: 0 }, { t: 0 }];
const pj = k => { const j = jug[k] || {}; return S.profiles.find(p => p.id === j.pid) || { name: "Invitado", icon: "🎤", color: S.colors[k % S.colors.length] } };
const cj = k => { const ya = []; for (let i = 0; ; i++) { let c = pj(i).color; if (ya.includes(c)) c = S.colors.find(x => !ya.includes(x)) || c; if (i >= k) return c; ya.push(c) } };
const deQuien = l => { const k = l.who ? jug.findIndex(j => j.who === l.who) : -1; return k };
const cv = $("#cv"), g = cv.getContext("2d"); let W, HH, D;
const reset = () => { trace = [[], []]; sv[0] = { t: 0 }; sv[1] = { t: 0 }; score = []; shown = []; stick = []; boom = []; sparks = []; combo = []; if (song) for (const l of song.lines) for (const n of l.notes) delete n.gr };
/* parte una palabra en sílabas (reglas del castellano; en otros idiomas es una aproximación) */
function silabas(w, es = true) {
  const V = "aeiouáéíóúüAEIOUÁÉÍÓÚÜ", F = "aeoáéíóúAEOÁÉÍÓÚ", v = c => V.includes(c), r = []; let a = "", i = 0; const par = /^(?:[bcdfgpt][rl]|ch|ll|rr|qu|th|sh|ph)/i;
  while (i < w.length) {
    while (i < w.length && !v(w[i])) a += w[i++]; if (i >= w.length) break; a += w[i++]; while (i < w.length && v(w[i]) && !(es && F.includes(w[i]) && F.includes(w[i - 1]))) a += w[i++]; if (i < w.length && v(w[i])) { r.push(a); a = ""; continue }
    let j = i; while (j < w.length && !v(w[j])) j++; if (j >= w.length) { a += w.slice(i); i = w.length; break } const k = j - i, corte = k < 2 ? 0 : par.test(w.slice(j - 2, j)) && !/^[dt]l/i.test(w.slice(j - 2, j)) ? k - 2 : k - 1; a += w.slice(i, i + corte); i += corte; r.push(a); a = "";
  }
  if (a) { if (r.length && ![...a].some(v)) r[r.length - 1] += a; else r.push(a) } if (!es && r.length > 1 && /^[^aeiouy]+e[sd]?$/i.test(r[r.length - 1]) && !/[td]ed$|[sxz]es$|[bcdfgkptz]le$/i.test(w)) { const u = r.pop(); r[r.length - 1] += u } return r;      // en inglés la «e» final no suena
}
function repartir(ns, es) {
  for (let i = 0; i < ns.length; i++) { const n = ns[i], w = pal(n); if (!w || n.x0) continue; let k = i + 1; while (k < ns.length && !pal(ns[k]) && !/\s$/.test(ns[k - 1].x || "")) k++; if (k - i < 2) continue; const s = silabas(w, es), c = Math.min(s.length, k - i); if (c < 2) continue; const fin = /\s$/.test(ns[k - 1].x || ""); n.x0 = n.x;
    for (let j = 0; j < c; j++) ns[i + j].x = j === c - 1 ? s.slice(j).join("") : s[j]; if (fin && c === k - i) ns[k - 1].x += " " }
}
function layout() {
  if (!song) return; const todo = song.lines.map(l => l.notes.map(n => n.x || "").join("")).join(" "), es = (todo.match(/\b(que|de|la|el|los|las|un|una|mi|tu|me|te|no|con|por|para|en|y)\b|[ñáéíóú¿¡]/gi) || []).length > (todo.match(/\b(the|you|and|to|of|is|it|my|your|I|we|in|on|that)\b/gi) || []).length; for (const l of song.lines) repartir(l.notes, es); jug = song.jug || []; const mics = [...new Set(jug.map(j => j.mic))], viejas = new Map(lanes.flatMap(L => L.notes.map(n => [n.s.toFixed(2), n.gr])));
  lanes = mics.map(i => {
    const ks = jug.map((j, k) => j.mic === i ? k : -1).filter(k => k >= 0), lines = song.lines.filter(l => !l.who || ks.some(k => jug[k].who === l.who)), notes = lines.flatMap(l => l.notes.map(n => { n.who = l.who; return n })).filter(n => n.t !== "f");
    const ps = notes.filter(n => n.p != null).map(n => n.p).sort((a, b) => a - b), med = ps[ps.length >> 1] || 60, oct = 12 * Math.round((71 - med) / 12);
    let lo = paso((ps[ps.length * .01 | 0] || 60) + oct) - 1.5, hi = paso((ps[ps.length * .99 | 0] || 66) + oct) + 1.5; lo = Math.min(lo, 36); hi = Math.max(hi, 46);
    return { i, ks, lines, notes, oct, lo, hi, dir: 0 };
  });
  for (const L of lanes) for (const n of L.notes) if (viejas.get(n.s.toFixed(2)) != null) n.gr = viejas.get(n.s.toFixed(2));
  lyr = song.lines;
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
  r[5] = s.lv; r[6] = r[4] == null ? "#a9c98a" : s.v > .72 ? VERDE : s.v > .22 ? NARANJA : ROJO; err[r[0]] = r[4] == null ? 0 : err[r[0]] * .85 + r[4] * .15; s.obj = obj; s.col = r[6];
}
const uno = l => l[Math.random() * l.length | 0];
const NOTA = { 4: ["¡CLAVADA!", "¡JUSTO!", "¡AHÍ!", "¡ESO!"], 3: ["¡Bien!", "¡Dale!"], 2: ["Casi…", "¡Uy, casi!"], alta: ["¡Bajá!", "¡Te fuiste!"], baja: ["¡Subí!", "¡Más arriba!"] };
const VERSO = {
  6: [["¡PERFECTO!", "ヽ(★ω★)ノ"], ["¡GUAAAU!", "(⊙o⊙)"], ["¡DE OTRO PLANETA!", "👽"], ["¡TREMENDO!", "🤯"], ["¡QUÉ VOZARRÓN!", "🦁"]],
  5: [["¡GENIAL!", "(•̀ᴗ•́)و"], ["¡LA ROMPÉS!", "💥"], ["¡FUEGO!", "🔥"], ["¡TEMAZO!", "🕺"]], 4: [["¡BIEN AHÍ!", "👍"], ["¡VA QUEDANDO!", "(¬‿¬)"], ["¡ESO, ESO!", "👏"]],
  3: [["MASO…", "(・_・;)"], ["CASI, CASI", "🤏"], ["ZAFASTE", "😅"]], 2: [["¡AY, AY, AY!", "🙉"], ["EL PERRO AÚLLA", "🐶"], ["SE ROMPIÓ UN VASO", "🥂"]],
  1: [["¡HORRIBLE!", "(╯°□°)╯"], ["¡MIS OÍDOS!", "🙈"], ["¿ESO ERA UN GATO?", "🐱"], ["LLAMEN A UN VECINO", "🚨"]], 0: [["¿TE DORMISTE?", "😴"], ["¿HOLA? ¿HAY ALGUIEN?", "🦗"], ["SE OYE EL SILENCIO", "🤐"]]
};
const PAL = { 6: ["#e58aa4", "#ffd766", "#fdf6e6"], 5: ["#5f9a4c", "#f6a8c0", "#ffd766"], 4: ["#7fae6a", "#fdf6e6", "#f6a8c0"], 3: ["#c98a4b", "#f3e4c8", "#ffd766"], 2: ["#a9744f", "#cda9ee", "#f3e4c8"], 1: ["#8d4a52", "#5b7a4c", "#cda9ee"], 0: ["#7d7363", "#b9ae97", "#f3e4c8"] };
function llega(m) {
  const T = performance.now();
  for (const r of m.tr || []) { const a = trace[r[0]]; soft(r); a.push(r); if (a.length > 900) a.splice(0, 300); if (r[3] > .8 && Math.random() < .16) sparks.push({ i: r[0], m: r[5], b: T, vx: -50 - Math.random() * 130, vy: Math.random() * 160 - 90, c: uno(["#f6a8c0", "#ffd766", "#fff"]) }) }
  for (const e of m.nt || []) {
    const L = lanes.find(l => l.ks.includes(e.pl)), n = L && L.notes.find(n => Math.abs(n.s - e.s) < .012); if (!n) continue; if (n.gr == null || e.g > n.gr) n.gr = e.g; combo[e.pl] = e.c;
    const largo = n.e - n.s; if (e.q || n.p == null || (stick.length && T - stick[stick.length - 1].b < 650)) continue;
    const w = e.g >= 2 ? (e.g === 4 || largo > .35 ? uno(NOTA[e.g]) : null) : e.g === 1 ? (e.d > 0 ? "▼ " + uno(NOTA.alta) : "▲ " + uno(NOTA.baja)) : null; if (w && (largo > .22 || e.g === 4 && e.c % 3 === 0)) stick.push({ L, n, w, b: T, c: e.g >= 3 ? VERDE : e.g === 2 ? NARANJA : ROJO, a: Math.random() * .3 - .15 });
    if (e.c && e.c % 10 === 0) boom.push({ L, b: T, t: `COMBO ×${e.c}`, k: uno(["🌸", "🦋", "✨", "🍄", "(ﾉ◕ヮ◕)ﾉ"]), p: ["#e58aa4", "#fdf6e6", "#ffd766"], z: 1.12, a: -.1 });
  }
  for (const l of m.ln || []) { const L = lanes.find(x => x.ks.includes(l.pl)); if (!L || l.t < .6) continue; if (boom.some(b => b.L === L && T - b.b < 700)) continue; const [t, k] = uno(VERSO[l.g]); boom.push({ L, b: T, t, k, p: PAL[l.g], z: .75 + l.g * .06, a: Math.random() * .22 - .11, mal: l.g < 2 }) }
  stick = stick.filter(s => T - s.b < 1100); boom = boom.filter(s => T - s.b < 1700).slice(-4); sparks = sparks.filter(s => T - s.b < 700).slice(-120);
}

/* ---------- dibujo ---------- */
/* Cada verso es una página quieta: arriba los rectángulos, abajo la letra, y cada sílaba comparte columna con su rectángulo. */
const corta = (n, q) => !q || /\s$/.test(n.x || "") || /^\s/.test(q.x || "");      // ¿termina la palabra acá?
function paginas(L, x0, x1, fM, fm) {
  const key = [x0, x1, fM, fm].join(); if (L.pk === key) return L.pg; L.pk = key; const A = x1 - x0, r = []; g.font = ARIAL(100);
  const an = (n, q) => { const s = pal(n); return (s ? g.measureText(s).width / 100 : .5) + (corta(n, q) ? .36 : .1) }, suma = ns => ns.reduce((a, n, i) => a + an(n, ns[i + 1]), 0);
  const parte = (l, ns) => {
    if (suma(ns) * fm > A && ns.length > 3) { const tot = suma(ns); let ac = 0, k = ns.length >> 1, mej = 1e9; ns.forEach((n, i) => { ac += an(n, ns[i + 1]); const d = Math.abs(ac - tot / 2) + (corta(n, ns[i + 1]) ? 0 : tot); if (i < ns.length - 1 && d < mej) { mej = d; k = i + 1 } }); parte(l, ns.slice(0, k)); return parte(l, ns.slice(k)) }
    const f = Math.min(fM, A / suma(ns)), w = ns.map((n, i) => an(n, ns[i + 1]) * f), base = w.reduce((a, b) => a + b, 0), fin = ns.map((n, i) => ns[i + 1] ? Math.max(n.s + .02, Math.min(n.e, ns[i + 1].s)) : n.e), dur = ns.map((n, i) => fin[i] - n.s), sil = ns.map((n, i) => ns[i + 1] ? Math.min(.8, Math.max(0, ns[i + 1].s - fin[i] - .04)) : 0);
    const T = dur.reduce((a, b) => a + b, 0) + sil.reduce((a, b) => a + b, 0) || 1, R = Math.min(A - base, base * 1.3); let x = x0 + (A - base - R) / 2; const k = [], c = [];
    ns.forEach((n, i) => { const z = w[i] + R * dur[i] / T; c.push({ n, x, w: z, tx: pal(n), corta: corta(n, ns[i + 1]) }); k.push([n.s, x], [fin[i], x + z]); x += z + R * sil[i] / T });
    r.push({ l, c, k, f, s: ns[0].s, e: Math.max(...ns.map(n => n.e)) });
  };
  for (const l of L.lines) if (l.notes.length) parte(l, l.notes); return L.pg = r;
}
const cual = (pg, t) => { for (let i = 0; i < pg.length; i++) { const p = pg[i], q = pg[i + 1]; if (!q || t < Math.min(p.e + .45, Math.max(p.e, q.s - 1))) return i } return -1 };
const suave = k => { const q = []; for (const [a, b] of k) { const u = q[q.length - 1]; if (u && a - u[0] < .012) u[1] = Math.max(u[1], b); else q.push([a, b, 0]) } const d = q.map((u, i) => i < q.length - 1 ? Math.max(0, (q[i + 1][1] - u[1]) / (q[i + 1][0] - u[0])) : 0); q.forEach((u, i) => { const a = d[i - 1], b = d[i]; u[2] = i === 0 ? b : i === q.length - 1 ? a : a * b > 0 ? 2 * a * b / (a + b) : 0 }); return q };
const donde = (p, t) => { const k = p.cu || (p.cu = suave(p.k)), u = k.length - 1; if (t <= k[0][0]) return k[0][1] - (k[0][0] - t) * 90; if (t >= k[u][0]) return k[u][1] + Math.min(30, (t - k[u][0]) * 60); let i = 1; while (k[i][0] < t) i++; const a = k[i - 1], b = k[i], z = b[0] - a[0], x = (t - a[0]) / z, y = x * x, w = y * x; return a[1] * (2 * w - 3 * y + 1) + a[2] * z * (w - 2 * y + x) + b[1] * (3 * y - 2 * w) + b[2] * z * (w - y) };
/* flor: carteles, cuenta regresiva y adornos */
const flor = (x, y, r, n, c, m, giro = 0) => { g.save(); g.translate(x, y); g.rotate(giro); g.fillStyle = c; for (let i = 0; i < n; i++) { g.rotate(Math.PI * 2 / n); g.beginPath(); g.ellipse(0, -r * .62, r * .36, r * .46, 0, 0, 7); g.fill() } if (m) { g.fillStyle = m; g.beginPath(); g.arc(0, 0, r * .34, 0, 7); g.fill() } g.restore() };
function estallido(x, y, R, b, T) {
  const a = (T - b.b) / 1700; if (a >= 1) return; const E = E0(); b = { ...b, p: b.mal ? ["#7d6a5c", "#d8c9a2", "#a3262c"] : [E.ov, "#fff0c4", E.or] }; const reb = a < .3 ? 1 + Math.sin(a / .3 * Math.PI * 3) * .12 * (1 - a / .3) : 1, k = (a < .12 ? 1 - Math.pow(1 - a / .12, 3) : 1) * reb * b.z;
  g.save(); g.globalAlpha = a > .8 ? (1 - a) / .2 : 1; g.translate(x + (b.mal ? Math.sin(T / 26) * 4 * (1 - a) : 0), y); g.rotate(b.a * .5); g.scale(k, k);
  for (let i = 0; i < 12; i++) { const u = i * Math.PI / 6 + .2, d = R * (1.05 + a * .7); flor(Math.cos(u) * d * 1.5, Math.sin(u) * d * .72 + a * a * 40, R * (.13 + (i % 3) * .035), 5, b.p[i % 2 ? 1 : 2], b.p[0], T / 700 + i) }
  g.save(); g.scale(1.62, .8); flor(0, 0, R * 1.2, 11, TINTA, TINTA, .1); flor(0, 0, R * 1.13, 11, b.p[1], b.p[1], .1); flor(0, 0, R * .95, 11, b.p[0], b.p[0], .38); g.beginPath(); g.arc(0, 0, R * .72, 0, 7); g.fillStyle = b.p[0]; g.fill(); g.restore();
  g.textAlign = "center"; let z = R * .42; g.font = POP(z); const ps = b.t.split(" "); let ls = [b.t]; if (b.t.length > 11 && ps.length > 1) { const m = Math.ceil(ps.length / 2); ls = [ps.slice(0, m).join(" "), ps.slice(m).join(" ")] } z *= Math.min(1.2, R * 2 / Math.max(...ls.map(l => g.measureText(l).width))); if (ls.length > 1) z = Math.min(z, R * .36);
  ls.forEach((l, i) => texto(l, 0, (i - (ls.length - 1) / 2) * z * 1.05 + z * .16, POP(z), "#fff", .13)); texto(b.k, 0, ls.length * z * .5 + R * .3, ARIAL(R * .22), "#fff", .12); g.restore();
}
function clave(x, y, q, z) {      // clave de sol
  g.save(); g.translate(x, y); g.scale(q / 10, q / 10); g.strokeStyle = E0().cl; g.lineWidth = 2.6; g.lineCap = "round"; g.beginPath(); g.moveTo(1, 8); g.bezierCurveTo(-7, 6, -6, -6, 3, -7); g.bezierCurveTo(13, -8, 15, 6, 6, 10); g.bezierCurveTo(-6, 14, -17, 4, -13, -9); g.bezierCurveTo(-9, -22, 9, -28, 8, -42); g.bezierCurveTo(7, -54, -1, -50, -2, -38); g.bezierCurveTo(-2, -20, 7, 12, 7, 24); g.bezierCurveTo(6, 34, -6, 33, -6, 26); g.stroke(); g.beginPath(); g.arc(-4, 26, 3.4, 0, 7); g.fillStyle = E0().cl; g.fill(); if (z) { g.font = ARIAL(15); g.textAlign = "center"; g.fillText("8", 3, z > 0 ? 48 : -56) } g.restore();
}
function draw() {
  if (view !== "sing" || !song || !$("#res").hidden) return; requestAnimationFrame(draw); size(); g.clearRect(0, 0, W, HH); if (previa && performance.now() >= previa) { previa = 0; send({ c: "play" }) } const t = now(), T = performance.now();
  $("#bar i").style.width = clamp(t / song.dur, 0, 1) * 100 + "%"; saltos(t);
  if (on && S.skip) for (const c of song.cuts || []) if (t > c[0] + .15 && t < c[1] - 1 && !c[3]) { c[3] = 1; if (!song.lines.some(l => l.s < c[1] && l.e > c[0])) { send({ c: "seek", t: c[1] }); toast(c[2] === "music_offtopic" ? "Salteo una parte sin música" : "Salteo un aviso") } }
  /* si los dos cantan lo mismo, la letra va una sola vez, abajo de todo */
  const top = chica() ? 46 : 64, igual = lanes.length > 1 && lanes[0].lines.length === lanes[1].lines.length && lanes[0].lines.every((l, i) => l === lanes[1].lines[i]), nl = igual ? 1 : lanes.length, ley = clamp((HH - top) * (nl > 1 ? .19 : .3), chica() ? 84 : 120, W < HH ? 170 : 250), pen = (HH - top - 10 - ley * nl) / lanes.length; let y = top;
  lanes.forEach((L, k) => { const h = pen + (!igual || k === lanes.length - 1 ? ley : 0); lane(L, y, h, h > pen + 1 ? ley : 0, t, T, igual); y += h });
}
/* partes sin letra: botón para saltarlas, o solas si está pedido */
function saltos(t) {
  const b = $("#skip"), q = huecos.find(x => t >= x[0] - .2 && t < x[1] - 5), ya = song.ult && t > song.ult + .6; let d = null, tx = "";
  if (q) { d = q[1] - 3.5; tx = `Saltar ${Math.round(q[1] - t)} s de música` } else if (ya && lyr.length) { d = -1; tx = "Ver mi puntaje" }
  b.hidden = d == null || !$("#pause").hidden; if (d == null) return; if (b.dataset.t !== tx) { b.dataset.t = tx; b.replaceChildren(h("span", {}, tx), h("i", {}, d < 0 ? "🏁" : "⏩")) } b.onclick = () => d < 0 ? send({ c: "finish" }) : seek(d);
  if (on && S.saltar && q && t > q[0] + .8 && q.ya !== 1) { q.ya = 1; seek(d); toast("Salto directo a la parte que se canta ⏩") }
}
/* tu voz es un gusanito: la cabeza va por donde va la canción, a la altura que cantás, y el cuerpo la sigue ondulando */
function gusano(L, p, i, cx, voz, act, y0, y1, Y, nh, t, T) {
  const G = L.gu || (L.gu = { v: 0, c: "#a9c98a" }), r = clamp(nh * .36, 8, 21), largo = r * 11, dt = Math.min(.05, (T - (G.T || T)) / 1000); G.T = T;
  const meta = voz ? clamp(Y(voz[5]), y0 + r, y1 - r) : G.y == null ? (y0 + y1) / 2 : G.y; if (G.p !== i || G.y == null || Math.abs(cx - (G.x || 0)) > 260) { G.p = i; G.h = []; if (G.y == null) G.y = meta } G.y += (meta - G.y) * (1 - Math.exp(-dt * 13)); G.x = cx; G.v += ((voz ? 1 : 0) - G.v) * (1 - Math.exp(-dt * 9)); const base = voz ? voz[6][0] === "#" ? voz[6] : VERDE : "#a9c98a";
  const u = G.h[G.h.length - 1]; if (!u || cx - u[0] > 2) G.h.push([cx, G.y, base]); else u[2] = base; while (G.h.length > 2 && cx - G.h[0][0] > largo) G.h.shift();
  const n = 13, pts = []; let k = G.h.length - 1; for (let j = 0; j <= n; j++) { const d = largo * j / n, x = cx - d; while (k > 0 && G.h[k][0] > x) k--; const a = G.h[k] || [x, G.y, base], amp = r * (.32 + .5 * j / n) * (voz ? 1 : .6); pts.push([x, (j ? a[1] : G.y) + Math.sin(d / (r * 1.25) - T / 130) * amp, a[2]]) }
  g.lineCap = "round"; for (const [z, c] of [[3.5, TINTA], [0, null]]) for (let j = n; j >= 1; j--) { const [x, y, cc] = pts[j], w = r * (1 - .55 * j / n); g.beginPath(); g.arc(x, y, w + z, 0, 7); g.fillStyle = c || cc; g.fill(); if (!c && j % 3 === 1) { g.fillStyle = "#e2ae34"; g.beginPath(); g.arc(x, y, w * .42, 0, 7); g.fill(); g.fillStyle = "#fff3b8"; g.beginPath(); g.arc(x - w * .12, y - w * .14, w * .16, 0, 7); g.fill() } }
  const [hx, hy] = pts[0], R = r * 1.28, bien = voz && voz[6] === VERDE, mal = voz && voz[6] === ROJO; g.save(); g.translate(hx, hy); g.rotate(Math.sin(T / 210) * .12); g.strokeStyle = TINTA; g.lineWidth = 3; for (const s of [-1, 1]) { g.beginPath(); g.moveTo(s * R * .35, -R * .8); g.quadraticCurveTo(s * R * .5, -R * 1.5, s * R * (.8 + Math.sin(T / 150) * .1), -R * 1.6); g.stroke(); g.fillStyle = "#e2ae34"; g.beginPath(); g.arc(s * R * .85, -R * 1.62, R * .2, 0, 7); g.fill(); g.lineWidth = 2; g.stroke(); g.lineWidth = 3 }
  g.beginPath(); g.arc(0, 0, R + 3.5, 0, 7); g.fillStyle = TINTA; g.fill(); g.beginPath(); g.arc(0, 0, R, 0, 7); g.fillStyle = base; g.fill();
  const gu = T % 3600 < 120; for (const s of [-1, 1]) { g.fillStyle = "#fff"; g.beginPath(); g.ellipse(s * R * .36, -R * .16, R * .23, gu ? R * .04 : R * .24, s * .18, 0, 7); g.fill(); if (!gu) { g.fillStyle = TINTA; g.beginPath(); g.arc(s * R * .36 + R * .07, -R * .16 + (act && voz && !bien ? Math.sign(err[L.i] || 0) * R * .1 : 0), R * .14, 0, 7); g.fill() } }
  g.fillStyle = "#8d2f45"; g.strokeStyle = TINTA; g.lineWidth = 2.5; g.beginPath(); if (G.v > .15) g.ellipse(0, R * .45, R * (.16 + .12 * G.v), R * (.08 + .26 * G.v * (.75 + .25 * Math.sin(T / 60))), 0, 0, 7); else { g.arc(0, R * .28, R * .26, .25, Math.PI - .25) } if (G.v > .15) g.fill(); g.stroke(); g.restore();
  if (act && voz && voz[4] != null && Math.abs(err[L.i]) > .5 && !bien) { const s = err[L.i] > 0 ? 1 : -1, u = Math.sin(T / 110) * 5, a = hy + s * (R * (s < 0 ? 2.2 : 1.3) + 8 + u); g.fillStyle = voz[6]; g.strokeStyle = TINTA; g.lineWidth = 4; g.beginPath(); g.moveTo(hx - r, a); g.lineTo(hx + r, a); g.lineTo(hx, a + s * r * 1.1); g.closePath(); g.stroke(); g.fill() }
}
const OSC = { [VERDE]: "#3d7f2c", [NARANJA]: "#b8620a", [ROJO]: "#b92f45" };
function lane(L, y, H, ley, t, T, junta) {
  const E = E0(), ch = chica(), vert = W < HH, Hp = H - ley, pie = ch ? 8 : 16, cab = ch ? 40 : 58, q = (Hp - pie - cab) / (L.hi - L.lo), Y = m => y + Hp - pie - (paso(m + L.oct) - L.lo) * q, nh = clamp(q * 1.9, ch ? 18 : 34, ch ? 40 : 66), x0 = ch ? 46 : 112, x1 = W - (ch ? 12 : 40);
  const L0 = junta ? lanes[lanes.length - 1] : L, alto = ley || (HH - 64) * .24, pg = paginas(L, x0, x1, clamp(Math.min((alto - 26) * .43, W / 11), 20, 84), ch ? 19 : 34), i = cual(pg, t), p = pg[i];
  const fo = g.createLinearGradient(0, y, 0, y + Hp); fo.addColorStop(0, E.f0); fo.addColorStop(1, E.f1); g.fillStyle = fo; g.fillRect(0, y, W, Hp); g.save(); g.beginPath(); g.rect(0, y, W, H); g.clip();
  /* pentagrama: Mi4 Sol4 Si4 Re5 Fa5 */
  const yp = s => y + Hp - pie - (s - L.lo) * q; g.lineWidth = ch ? 1.5 : 2.5; g.strokeStyle = E.pe; g.beginPath(); for (const s of [37, 39, 41, 43, 45]) { g.moveTo(0, yp(s)); g.lineTo(W, yp(s)) } g.stroke(); clave(ch ? 20 : 50, yp(39), q * 1.02, L.oct);
  if (ley) { const b = y + Hp; g.fillStyle = E.ma; g.fillRect(0, b, W, ley); g.fillStyle = E.pa; rr(6, b + 6, W - 12, ley - 12, 8); g.fill(); g.strokeStyle = E.bo; g.lineWidth = 2; g.stroke(); rr(11, b + 11, W - 22, ley - 22, 5); g.lineWidth = 1; g.stroke() }
  const c = p ? p.c : [], act = c.find(k => k.n.s <= t && k.n.e >= t && k.n.t !== "f"), an = act && act.n, lr = trace[L.i][trace[L.i].length - 1], voz = lr && t - lr[1] < .3 && lr[5] > 0 ? lr : null, cx = p ? donde(p, t) : 0;
  let nomAnt = null; const col = n => { const k = n.who ? jug.findIndex(j => j.who === n.who) : -1; if (n.e < t && n.gr != null) return n.gr >= 3 ? VERDE : n.gr === 2 ? NARANJA : n.gr === 1 ? ROJO : E.mu; return n.p == null || n.t === "f" ? E.mu : n.t === "g" || n.t === "rg" ? "#ffd766" : n.q ? E.mu : L.ks.length > 1 && k >= 0 ? cj(k) : n.e - n.s > 1.1 ? E.lar : E.no };
  if (p) for (const k of c) {
    const n = k.n, x = k.x + 2, w = Math.max(8, k.w - 5), sin = n.p == null || n.t === "f", yy = sin ? y + Hp - pie - nh * .7 : Y(n.p) - nh / 2, hh = sin ? nh * .5 : nh, cur = k === act, gold = n.t === "g" || n.t === "rg", past = n.e < t;
    if (!sin) { const s = paso(n.p + L.oct); g.strokeStyle = E.pe; g.lineWidth = 2; g.beginPath(); for (let a = 35; a > s - .3; a -= 2) { g.moveTo(x - 6, yp(a)); g.lineTo(x + w + 6, yp(a)) } for (let a = 47; a < s + .3; a += 2) { g.moveTo(x - 6, yp(a)); g.lineTo(x + w + 6, yp(a)) } g.stroke() }
    /* la columna une el rectángulo con su sílaba */
    if (ley) { g.fillStyle = cur ? E.or + "44" : E.tx + "0a"; g.fillRect(x, yy + hh, w, y + Hp - yy - hh) }
    g.globalAlpha = sin ? .5 : 1; rr(x, yy, w, hh, Math.min(hh * .5, w / 2)); g.fillStyle = TINTA; g.save(); g.translate(2, 4); g.fill(); g.restore(); g.fillStyle = col(n); g.fill(); if (w > hh * .5) { g.fillStyle = "#5e1a3c26"; rr(x + 2, yy + hh * .64, w - 4, hh * .34, Math.min(hh * .17, w / 2 - 2)); g.fill(); g.fillStyle = "#ffffff8c"; rr(x + hh * .22, yy + hh * .13, w - hh * .44, hh * .2, Math.min(hh * .1, w / 2 - hh * .22)); g.fill() }
    if (n.q && !past) { g.save(); g.clip(); g.strokeStyle = "#6b452850"; g.lineWidth = 3; g.beginPath(); for (let a = -hh; a < w; a += 12) { g.moveTo(x + a, yy + hh); g.lineTo(x + a + hh, yy) } g.stroke(); g.restore() }
    if (gold && !past) { g.save(); g.clip(); g.fillStyle = "#fffb"; const u = (T / 5 + x) % 260; g.beginPath(); g.moveTo(x + u, yy); g.lineTo(x + u + 22, yy); g.lineTo(x + u + 4, yy + hh); g.lineTo(x + u - 18, yy + hh); g.fill(); g.restore() }
    rr(x, yy, w, hh, Math.min(hh * .5, w / 2)); g.lineWidth = cur ? 5 : 2.5; g.strokeStyle = cur ? "#fff3c4" : TINTA; g.stroke(); g.globalAlpha = 1;
    if (!sin) { const nm = (gold && !past ? "★ " : "") + nota12(n.p); if (nm !== nomAnt) { g.textAlign = "left"; texto(nm, x + 3, yy - 7, ARIAL(ch ? 13 : 20), gold && !past ? "#ffd766" : "#fff") } nomAnt = nm }
  }
  /* la letra: quieta, grande, cada sílaba debajo de su rectángulo */
  if (ley && p) {
    const b = y + Hp, f = p.f, sig = pg[i + 1], ym = b + 13 + f * 1.12, k0 = deQuien(p.l); g.textAlign = "center";
    /* todo lo cantado queda subrayado hasta el cursor; la sílaba que va se levanta del renglón */
    const gx = Math.max(5, f * .13), yu = ym + f * .2, x0l = c[0].x + 2, x1l = c[c.length - 1].x + c[c.length - 1].w - 3, tinta = (k, cl) => E.osc ? OSC[cl] || E.le : cl === E.mu ? E.le : cl, dl = 1 - Math.exp(-Math.min(60, T - (L.tl || T)) / 70); L.tl = T;
    g.fillStyle = E.li; rr(x0l, yu + gx * .3, x1l - x0l, gx * .4, gx * .2); g.fill();
    if (t >= p.s) { const xs = clamp(cx, x0l, x1l); g.fillStyle = E.or; rr(x0l, yu, Math.max(gx, xs - x0l), gx, gx / 2); g.fill();
      for (const k of c) if (k.n.e < t && k.n.gr != null) { g.fillStyle = col(k.n); rr(k.x + 1, yu, Math.max(3, Math.min(k.w, xs - k.x) - 2), gx, gx / 2); g.fill() }
      if (t <= p.e + .25) { const q = g.createRadialGradient(xs, yu + gx / 2, 0, xs, yu + gx / 2, gx * 2.4); q.addColorStop(0, "#fff6d0"); q.addColorStop(.3, E.or); q.addColorStop(1, E.or + "00"); g.fillStyle = q; g.beginPath(); g.arc(xs, yu + gx / 2, gx * 2.4, 0, 7); g.fill() } }
    let alza = null; c.forEach((k, j) => { const n = k.n, m = k.x + k.w / 2, cur = n.s <= t && n.e >= t && c.find(q => q.n.s <= t && q.n.e >= t) === k; k.lv = (k.lv || 0) + ((cur ? 1 : 0) - (k.lv || 0)) * (cur ? Math.min(1, dl * 1.6) : dl);
      if (!k.corta && c[j + 1]) { g.fillStyle = E.bo; for (let a = b + 18; a < ym + f * .1; a += 9) g.fillRect(k.x + k.w - 2, a, 2, 4) }
      if (cur) { alza = k; return } if (!k.tx) return; g.font = ARIAL(f); const ya = n.e < t; g.fillStyle = ya ? tinta(k, col(n)) : E.le; g.globalAlpha = ya || t < p.s ? 1 : .86; g.fillText(k.tx, m, ym - k.lv * f * .2); g.globalAlpha = 1 });
    if (alza) { const k = alza, m = k.x + k.w / 2, u = k.lv, sube = f * .2 * u, z = 1 + .13 * u, an = Math.max(k.w - 1, 12);
      g.fillStyle = "#0000002e"; g.beginPath(); g.ellipse(m, yu - gx * .1, an * .42, f * .07, 0, 0, 7); g.fill();
      g.save(); g.shadowColor = "#00000055"; g.shadowBlur = f * .16; g.shadowOffsetY = f * .1 * D; g.fillStyle = E.cu; rr(k.x - 2, ym - f * .92 - sube, an + 4, f * 1.12, f * .16); g.fill(); g.restore(); g.strokeStyle = E.or; g.lineWidth = 2; rr(k.x - 2, ym - f * .92 - sube, an + 4, f * 1.12, f * .16); g.stroke();
      if (k.tx) { const pinta = c => { g.save(); g.translate(m, ym - sube); g.scale(z, z); g.font = ARIAL(f); g.fillStyle = c; g.fillText(k.tx, 0, 0); g.restore() }; pinta(E.le); g.save(); g.beginPath(); g.rect(k.x - f, b, Math.max(0, cx - k.x + f), ley); g.clip(); pinta(E.ac); g.restore() } }
    if (k0 >= 0) { g.font = ARIAL(ch ? 20 : 34); g.fillStyle = E.le; g.fillText(pj(k0).icon, ch ? 26 : 58, ym) }
    if (sig) {      // el verso que sigue, para leerlo con tiempo
      const s = sig.c.map((k, j) => k.tx + (k.corta ? " " : sig.c[j + 1].tx && k.tx ? "·" : "")).join("").replace(/\s+/g, " ").trim(), y2 = b + 14 + f * 1.62, z = Math.min(f * .62, (b + ley - 12 - y2) * .72); g.fillStyle = E.li; g.fillRect(24, y2, W - 48, 1.5); g.font = ARIAL(z); const an = g.measureText(s).width, e = Math.min(1, (W - 60) / an); g.font = ARIAL(z * e); g.fillStyle = E.si; g.fillText(s, W / 2, y2 + (b + ley - 10 - y2) / 2 + z * e * .36);
    }
  }
  if (p) gusano(L, p, i, cx, voz, act, y + cab, y + Hp, Y, nh, t, T);
  for (const s of sparks) if (s.i === L.i && s.m) { const a = Math.min(1, (T - s.b) / 700); g.globalAlpha = 1 - a; flor(cx + s.vx * a, Y(s.m) + s.vy * a + 60 * a * a, 8 * (1 - a) + 2, 5, s.c, "#fff", a * 4) } g.globalAlpha = 1;
  for (const s of stick) if (s.L === L && p) { const k = c.find(k => k.n === s.n), a = (T - s.b) / 1100; if (!k || a > 1) continue; g.save(); g.globalAlpha = a > .7 ? (1 - a) / .3 : 1; g.translate(clamp(k.x + k.w / 2, 70, W - 80), clamp(Y(s.n.p) - nh * 1.1 - a * 24, y + cab + 14, y + Hp)); g.rotate(s.a * .6); const z = Math.min(1, a * 9) * (1 + .25 * Math.max(0, 1 - a * 6)); g.scale(z, z); g.textAlign = "center"; texto(s.w, 0, 0, POP(ch ? 18 : 30), s.c, .13); g.restore() }
  /* cuenta regresiva: 3, 2, 1 antes de entrar */
  if (p) { const falta = p.s - t, libre = i ? p.s - pg[i - 1].e : 99; if (falta > 0 && libre >= 3.2) { const m = y + cab + (Hp - cab) / 2; if (falta <= 3) { const n = Math.ceil(falta), u = n - falta, z = Math.min(Hp * .2, 74) * (1.25 - u * .3); g.globalAlpha = u > .75 ? (1 - u) * 4 : 1; flor(W / 2, m, z * 1.25, 8, "#fdf6e6", "#ffd766", u * .5); g.textAlign = "center"; texto(String(n), W / 2, m + z * .34, POP(z), "#b92f45", 0); g.globalAlpha = 1 } else { g.textAlign = "center"; texto(`Entrás en ${Math.ceil(falta)}`, W / 2, y + cab * .7, POP(ch ? 17 : 28), "#fdf6e6", .1) } } }
  /* tablero: nota que va y nota que hacés */
  const obj = act && an.p != null ? an : (c.find(k => k.n.s > t && k.n.p != null && k.n.t !== "f") || (pg[i + 1] ? pg[i + 1].c.find(k => k.n.p != null) : null) || {}).n, ob = obj || null, z = ch ? .62 : 1, caja = (x, tit, val, c, sub) => { const w = 148 * z, a = 46 * z; g.fillStyle = TINTA; rr(x + 2, y + 7, w, a, 12); g.fill(); g.fillStyle = c; rr(x, y + 4, w, a, 12); g.fill(); g.lineWidth = 2; g.strokeStyle = "#fdf6e6"; g.stroke(); g.textAlign = "left"; g.fillStyle = TINTA; g.font = ARIAL(13 * z); g.fillText(tit, x + 10 * z, y + 4 + 19 * z); if (sub) g.fillText(sub, x + 10 * z, y + 4 + 36 * z); g.textAlign = "right"; g.font = ARIAL(29 * z); g.fillText(val, x + w - 9 * z, y + 4 + 34 * z) };
  const xb = ch ? 40 : 104, dor = ob && (ob.t === "g" || ob.t === "rg"); caja(xb, act ? "CANTÁ" : "VIENE", ob ? nota12(ob.p) : "–", dor ? "#ffd766" : E.pa === "#14231a" ? "#e9d49a" : E.pa, dor ? "×2" : ""); caja(xb + 158 * z, "HACÉS", voz ? nota12(voz[5]) : "–", voz ? voz[6] : "#d8c9a2", voz && act && voz[4] != null && voz[6] !== VERDE ? (err[L.i] > 0 ? "▼ bajá" : "▲ subí") : voz && voz[6] === VERDE && act && an.p != null && nota12(voz[5]) === nota12(an.p) ? "¡ahí!" : "");
  /* puntajes */
  let xr = W - 14 * z; [...L.ks].reverse().forEach(k => { const f = an && an.who ? jug[k].who === an.who : true; shown[k] = (shown[k] || 0) + ((score[k] || 0) - (shown[k] || 0)) * .12; const tx = Math.round(shown[k]).toLocaleString("es-AR"), sz = (L.ks.length > 1 ? (f ? 32 : 24) : 40) * z; g.textAlign = "right"; g.font = POP(sz); const a = Math.max(g.measureText("0.000").width, g.measureText(tx).width); texto(tx, xr, y + 36 * z, POP(sz), "#fff3d4", .1); const nm = `${pj(k).icon} ${pj(k).name}`.slice(0, 16) + (combo[k] > 2 ? `  ✦ ${combo[k]}` : ""); g.font = ARIAL(14 * z); const b = g.measureText(nm).width; texto(nm, xr, y + 55 * z, ARIAL(14 * z), cj(k)); xr -= Math.max(a, b) + 26 * z });
  g.restore(); const R = Math.min(Hp * .19, W * .1, 92); boom.filter(b => b.L === L).forEach(b => { if (b.x == null) b.x = cx < W / 2 ? .72 : .3; estallido(W * b.x, y + R * 1.1, R, b, T) });
}
