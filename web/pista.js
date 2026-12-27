"use strict";
/* Lo que se ve al cantar: pentagrama con las notas, tu voz, la letra fija y los carteles. */
const VERDE = "#9ccf92", NARANJA = "#f6c98d", ROJO = "#eda3b0"; let TINTA = "#3a2413";
const ARIAL = (s, w = 700) => `${w} ${s}px Arial,"Helvetica Neue",Roboto,sans-serif`, POP = s => `700 ${s}px "Palatino Linotype","Book Antiqua",Palatino,"Noto Serif",serif`;
const AL = [0, .5, 1, 1.5, 2, 3, 3.5, 4, 4.5, 5, 5.5, 6], paso = m => { const a = Math.floor(m), f = m - a, p = x => Math.floor(x / 12) * 7 + AL[((x % 12) + 12) % 12]; return p(a) * (1 - f) + p(a + 1) * f };   // altura en el pentagrama
const pal = n => { const s = (n.x || "").replace(/~/g, "").trim(); return /[^\s!?¡¿.,;:…"'()\-–—]/.test(s) ? s : "" }, nota12 = m => NOTES[((Math.round(m) % 12) + 12) % 12];
let previa = 0, P = 0, PT = 0, on = false, trace = [[], []], score = [], shown = [], stick = [], boom = [], sparks = [], lanes = [], lyr = [], jug = [], huecos = [], err = [0, 0], combo = [], est = [];
const now = () => previa ? Math.min(0, (performance.now() - previa) / 1000) : on ? P + (performance.now() - PT) / 1000 : P, sv = [{ t: 0 }, { t: 0 }];
const pj = k => { const j = jug[k] || {}; return S.profiles.find(p => p.id === j.pid) || { name: "Invitado", icon: "🎤", color: S.colors[k % S.colors.length] } };
const cj = k => { const ya = []; for (let i = 0; ; i++) { let c = pj(i).color; if (ya.includes(c)) c = S.colors.find(x => !ya.includes(x)) || c; if (i >= k) return c; ya.push(c) } };
const deQuien = l => { const k = l.who ? jug.findIndex(j => j.who === l.who) : -1; return k };
const cv = $("#cv"), g = cv.getContext("2d"); let W, HH, D;
const reset = () => { trace = [[], []]; sv[0] = { t: 0 }; sv[1] = { t: 0 }; score = []; shown = []; stick = []; boom = []; sparks = []; combo = []; est = []; if (song) for (const l of song.lines) for (const n of l.notes) delete n.gr };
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
  r[5] = s.lv; r[6] = r[4] == null ? "#c9d9b0" : s.v > .72 ? VERDE : s.v > .22 ? NARANJA : ROJO; err[r[0]] = r[4] == null ? 0 : err[r[0]] * .85 + r[4] * .15; s.obj = obj; s.col = r[6];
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
  for (const r of m.tr || []) { const a = trace[r[0]]; soft(r); a.push(r); if (a.length > 900) a.splice(0, 300); if (r[3] > .8 && Math.random() < .09) sparks.push({ i: r[0], m: r[5], b: T, vx: -50 - Math.random() * 130, vy: Math.random() * 160 - 90, c: uno(["#f7d3da", "#f8e6a8", "#fffaf0"]) }) }
  for (const e of m.nt || []) {
    const L = lanes.find(l => l.ks.includes(e.pl)), n = L && L.notes.find(n => Math.abs(n.s - e.s) < .012); if (!n) continue; if (n.gr == null || e.g > n.gr) n.gr = e.g; combo[e.pl] = e.c; const q = est[e.pl] || (est[e.pl] = { n: 0, s: 0 }); q.n++; q.s += e.g / 4;
    const largo = n.e - n.s; if (e.q || n.p == null || (stick.length && T - stick[stick.length - 1].b < 650)) continue;
    const w = e.g >= 2 ? (e.g === 4 || largo > .35 ? uno(NOTA[e.g]) : null) : e.g === 1 ? (e.d > 0 ? "▼ " + uno(NOTA.alta) : "▲ " + uno(NOTA.baja)) : null; if (w && (largo > .22 || e.g === 4 && e.c % 3 === 0)) stick.push({ L, n, w, b: T, c: e.g >= 3 ? VERDE : e.g === 2 ? NARANJA : ROJO, a: Math.random() * .3 - .15 });
    if (e.c && e.c % 10 === 0) boom.push({ L, b: T, t: `COMBO ×${e.c}`, k: uno(["🌸", "🦋", "✨", "🍄", "(ﾉ◕ヮ◕)ﾉ"]), p: ["#e58aa4", "#fdf6e6", "#ffd766"], z: 1.12, a: -.1 });
  }
  for (const l of m.ln || []) { const L = lanes.find(x => x.ks.includes(l.pl)); if (!L || l.t < .6) continue; if (boom.some(b => b.L === L && T - b.b < 700)) continue; const [t, k] = uno(VERSO[l.g]); boom.push({ L, b: T, t, k, p: PAL[l.g], z: .75 + l.g * .06, a: Math.random() * .22 - .11, mal: l.g < 2 }) }
  stick = stick.filter(s => T - s.b < 1100); boom = boom.filter(s => T - s.b < 1700).slice(-4); sparks = sparks.filter(s => T - s.b < 700).slice(-120);
}

/* ---------- dibujo ---------- */
/* Arriba, los rectángulos van a velocidad pareja; abajo, la letra es texto corrido en tres renglones que no se mueven mientras se cantan. */
const LETRA = { chica: .84, normal: 1, grande: 1.18 }, blando = x => x * x * (3 - 2 * x);
function paginas(L, x0, x1, fM, AT) {
  const key = [x0, x1, fM, AT].join(); if (L.pk === key) return L.pg; L.pk = key; const A = x1 - x0, r = []; g.font = ARIAL(100, 600);
  const fin = (ns, i) => ns[i + 1] ? Math.max(ns[i].s + .02, Math.min(ns[i].e, ns[i + 1].s)) : ns[i].e;
  /* texto corrido y, para cada momento, hasta dónde va pintado */
  const linea = ns => { let s = ""; const p = []; ns.forEach((n, i) => { let x = (n.x || "").replace(/~/g, "").replace(/\s+/g, " "); if (!s) x = x.trimStart(); if (!x.trim()) { if (p.length) p[p.length - 1][0] = fin(ns, i); if (x && !/\s$/.test(s)) s += " "; return } const a = g.measureText(s).width / 100; s += x; p.push([n.s, a], [fin(ns, i), g.measureText(s.trimEnd()).width / 100]) }); s = s.trim(); return { s, p, an: g.measureText(s).width / 100 } };
  const parte = (l, ns) => {
    const q = linea(ns);
    if (q.an * fM > AT && ns.length > 3) { let k = 0, mej = 1e9; ns.forEach((n, i) => { if (i === ns.length - 1 || !/\s$/.test(n.x || "")) return; const d = Math.abs(linea(ns.slice(0, i + 1)).an - q.an / 2); if (d < mej) { mej = d; k = i + 1 } }); if (k) { parte(l, ns.slice(0, k)); return parte(l, ns.slice(k)) } }
    const s = ns[0].s, e = Math.max(...ns.map(n => n.e)), v = A / Math.max(e - s, 4.6), xi = x0 + (A - v * (e - s)) / 2;
    r.push({ l, s, e, v, xi, tx: q.s, p: q.p, an: q.an, f: Math.min(fM, AT / Math.max(q.an, .1)), c: ns.map((n, i) => ({ n, x: xi + (n.s - s) * v, w: (fin(ns, i) - n.s) * v, tx: pal(n) })) });
  };
  for (const l of L.lines) if (l.notes.length) parte(l, l.notes); return L.pg = r;
}
const cual = (pg, t) => { for (let i = 0; i < pg.length; i++) { const p = pg[i], q = pg[i + 1]; if (!q || t < Math.min(p.e + .45, Math.max(p.e, q.s - 1))) return i } return -1 };
const donde = (p, t) => p.xi + Math.max(-.25, Math.min(t - p.s, p.e - p.s + .1)) * p.v;
const pintado = (p, t) => { const k = p.p; if (!k.length || t <= k[0][0]) return 0; if (t >= k[k.length - 1][0]) return p.an; let i = 1; while (k[i][0] < t) i++; const a = k[i - 1], b = k[i]; return a[1] + (b[1] - a[1]) * (t - a[0]) / Math.max(.001, b[0] - a[0]) };
/* flor: carteles, cuenta regresiva y adornos */
const flor = (x, y, r, n, c, m, giro = 0) => { g.save(); g.translate(x, y); g.rotate(giro); g.fillStyle = c; for (let i = 0; i < n; i++) { g.rotate(Math.PI * 2 / n); g.beginPath(); g.ellipse(0, -r * .62, r * .36, r * .46, 0, 0, 7); g.fill() } if (m) { g.fillStyle = m; g.beginPath(); g.arc(0, 0, r * .34, 0, 7); g.fill() } g.restore() };
function estallido(x, y, R, b, T) {
  const a = (T - b.b) / 1700; if (a >= 1) return; const E = E0(); b = { ...b, p: b.mal ? ["#b9a08e", "#efe3c8", "#d98fa6"] : [E.ov, "#fff0c4", E.or] }; const reb = a < .3 ? 1 + Math.sin(a / .3 * Math.PI * 3) * .05 * (1 - a / .3) : 1, k = (a < .12 ? 1 - Math.pow(1 - a / .12, 3) : 1) * reb * b.z;
  g.save(); g.globalAlpha = a > .8 ? (1 - a) / .2 : 1; g.translate(x + (b.mal ? Math.sin(T / 60) * 2 * (1 - a) : 0), y); g.rotate(b.a * .5); g.scale(k, k);
  for (let i = 0; i < 12; i++) { const u = i * Math.PI / 6 + .2, d = R * (1.05 + a * .7); flor(Math.cos(u) * d * 1.5, Math.sin(u) * d * .72 + a * a * 40, R * (.13 + (i % 3) * .035), 5, b.p[i % 2 ? 1 : 2], b.p[0], T / 700 + i) }
  g.save(); g.scale(1.62, .8); flor(0, 0, R * 1.2, 11, TINTA, TINTA, .1); flor(0, 0, R * 1.13, 11, b.p[1], b.p[1], .1); flor(0, 0, R * .95, 11, b.p[0], b.p[0], .38); g.beginPath(); g.arc(0, 0, R * .72, 0, 7); g.fillStyle = b.p[0]; g.fill(); g.restore();
  g.textAlign = "center"; let z = R * .42; g.font = POP(z); const ps = b.t.split(" "); let ls = [b.t]; if (b.t.length > 11 && ps.length > 1) { const m = Math.ceil(ps.length / 2); ls = [ps.slice(0, m).join(" "), ps.slice(m).join(" ")] } z *= Math.min(1.2, R * 2 / Math.max(...ls.map(l => g.measureText(l).width))); if (ls.length > 1) z = Math.min(z, R * .36);
  ls.forEach((l, i) => texto(l, 0, (i - (ls.length - 1) / 2) * z * 1.05 + z * .16, POP(z), "#fff", .13)); texto(b.k, 0, ls.length * z * .5 + R * .3, ARIAL(R * .22), "#fff", .12); g.restore();
}
function clave(x, y, q, z) {      // clave de sol
  g.save(); g.translate(x, y); g.scale(q / 10, q / 10); g.strokeStyle = E0().cl; g.lineWidth = 2.6; g.lineCap = "round"; g.beginPath(); g.moveTo(1, 8); g.bezierCurveTo(-7, 6, -6, -6, 3, -7); g.bezierCurveTo(13, -8, 15, 6, 6, 10); g.bezierCurveTo(-6, 14, -17, 4, -13, -9); g.bezierCurveTo(-9, -22, 9, -28, 8, -42); g.bezierCurveTo(7, -54, -1, -50, -2, -38); g.bezierCurveTo(-2, -20, 7, 12, 7, 24); g.bezierCurveTo(6, 34, -6, 33, -6, 26); g.stroke(); g.beginPath(); g.arc(-4, 26, 3.4, 0, 7); g.fillStyle = E0().cl; g.fill(); if (z) { g.font = ARIAL(15); g.textAlign = "center"; g.fillText("8", 3, z > 0 ? 48 : -56) } g.restore();
}
function draw() {
  if (view !== "sing" || !song || !$("#res").hidden) return; requestAnimationFrame(draw); size(); g.clearRect(0, 0, W, HH); TINTA = E0().ti || "#3a2413"; if (previa && performance.now() >= previa) { previa = 0; send({ c: "play" }) } const t = now(), T = performance.now();
  $("#bar i").style.width = clamp(t / song.dur, 0, 1) * 100 + "%"; saltos(t);
  if (on && S.skip) for (const c of song.cuts || []) if (t > c[0] + .15 && t < c[1] - 1 && !c[3]) { c[3] = 1; if (!song.lines.some(l => l.s < c[1] && l.e > c[0])) { seek(c[1]); toast(c[2] === "music_offtopic" ? "Salteo una parte sin música" : "Salteo un aviso") } }
  /* si los dos cantan lo mismo, la letra va una sola vez, abajo de todo */
  const top = chica() ? 46 : 64, igual = lanes.length > 1 && lanes[0].lines.length === lanes[1].lines.length && lanes[0].lines.every((l, i) => l === lanes[1].lines[i]), nl = igual ? 1 : lanes.length, ley = clamp((HH - top) * (nl > 1 ? .2 : .29), chica() ? 96 : 128, 236), pen = (HH - top - 10 - ley * nl) / lanes.length; let y = top; { const E = E0(); g.fillStyle = E.f0; g.fillRect(0, 0, W, top); g.fillStyle = E.ma; g.fillRect(0, HH - 10, W, 10) }
  lanes.forEach((L, k) => { const h = pen + (!igual || k === lanes.length - 1 ? ley : 0); lane(L, y, h, h > pen + 1 ? ley : 0, t, T, igual); y += h });
}
/* responde al apoyar, no al soltar, y no se puede tocar dos veces */
const salta = e => { if (e) e.preventDefault(); const d = saltos.d; if (d == null || saltos.ya > performance.now()) return; saltos.ya = performance.now() + 900; $("#skip").hidden = true; if (d < 0) { toast("Contando los puntos…"); send({ c: "finish" }) } else seek(d) };
$("#skip").onpointerdown = salta; $("#skip").onclick = salta;
/* partes sin letra: botón para saltarlas, o solas si está pedido */
function saltos(t) {
  const b = $("#skip"), q = huecos.find(x => t >= x[0] - .2 && t < x[1] - 5), ya = song.ult && t > song.ult + .6; let d = null, tx = "";
  if (q) { d = q[1] - 3.5; tx = `Saltar ${Math.round(q[1] - t)} s de música` } else if (ya && lyr.length) { d = -1; tx = "Ver mi puntaje" }
  saltos.d = d; const ver = d != null && $("#pause").hidden && !(saltos.ya > performance.now()); if (b.hidden === ver) b.hidden = !ver; if (!ver) return; if (!b.firstChild) b.append(h("span"), h("i")); const [a, z] = b.children, em = d < 0 ? "🏁" : "⏩"; if (a.textContent !== tx) a.textContent = tx; if (z.textContent !== em) z.textContent = em;
  if (on && S.saltar && q && t > q[0] + .8 && q.ya !== 1) { q.ya = 1; seek(d); toast("Salto directo a la parte que se canta ⏩") }
}
/* tu voz es un gusanito: la cabeza va por donde va la canción, a la altura que cantás, y el cuerpo la sigue ondulando */
const SUAVE = "#c9d9b0";
function gorro(q, R, c, T) {      // lo que lleva en la cabeza, a elección en el perfil
  g.lineWidth = 2; g.strokeStyle = TINTA; const ov = (x, y, a, b, r, f) => { g.fillStyle = f; g.beginPath(); g.ellipse(x, y, a, b, r, 0, 7); g.fill(); g.stroke() };
  if (q === "antenas") for (const s of [-1, 1]) { g.beginPath(); g.moveTo(s * R * .35, -R * .85); g.quadraticCurveTo(s * R * .5, -R * 1.4, s * R * (.75 + Math.sin(T / 420) * .06), -R * 1.55); g.stroke(); ov(s * R * .78, -R * 1.58, R * .17, R * .17, 0, c) }
  if (q === "flores") for (const [x, y, r, k] of [[-.72, -.72, .36, "#f7d3da"], [-.26, -1.02, .4, "#f8e6a8"], [.28, -1.02, .4, "#f2b8c6"], [.72, -.72, .36, "#d8cdf0"]]) flor(x * R, y * R, R * r, 5, k, "#fffaf0", x * 2);
  if (q === "hongo") { g.fillStyle = "#eba9b2"; g.beginPath(); g.moveTo(-R * 1.02, -R * .62); g.bezierCurveTo(-R * .95, -R * 1.75, R * .95, -R * 1.75, R * 1.02, -R * .62); g.quadraticCurveTo(0, -R * .95, -R * 1.02, -R * .62); g.fill(); g.stroke(); g.fillStyle = "#fffaf0"; for (const [x, y, r] of [[-.45, -1, .14], [.1, -1.25, .17], [.52, -.95, .11]]) { g.beginPath(); g.arc(x * R, y * R, r * R, 0, 7); g.fill() } }
  if (q === "corona") { g.fillStyle = "#f3d58a"; g.beginPath(); g.moveTo(-R * .62, -R * .72); g.lineTo(-R * .72, -R * 1.45); g.lineTo(-R * .3, -R * 1.1); g.lineTo(0, -R * 1.6); g.lineTo(R * .3, -R * 1.1); g.lineTo(R * .72, -R * 1.45); g.lineTo(R * .62, -R * .72); g.quadraticCurveTo(0, -R, -R * .62, -R * .72); g.fill(); g.stroke() }
  if (q === "monio") { ov(-R * .42, -R * 1.02, R * .42, R * .27, .35, "#f2b8c6"); ov(R * .42, -R * 1.02, R * .42, R * .27, -.35, "#f2b8c6"); ov(0, -R * 1, R * .16, R * .17, 0, "#e79db3") }
  if (q === "orejas") for (const s of [-1, 1]) { ov(s * R * .48, -R * 1.25, R * .25, R * .58, s * .2, c); g.fillStyle = "#f7d3da"; g.beginPath(); g.ellipse(s * R * .48, -R * 1.2, R * .11, R * .36, s * .2, 0, 7); g.fill() }
}
function gusano(L, p, i, cx, voz, act, y0, y1, Y, nh, t, T) {
  const G = L.gu || (L.gu = { v: 0 }), r = clamp(nh * .34, 8, 19), largo = r * 10, dt = Math.min(.05, (T - (G.T || T)) / 1000), quien = act && act.n.who ? jug.findIndex(j => j.who === act.n.who) : L.ks[0], pf = pj(quien < 0 ? L.ks[0] : quien), piel = pf.color; G.T = T;
  const meta = voz ? clamp(Y(voz[5]), y0 + r, y1 - r) : G.y == null ? (y0 + y1) / 2 : G.y; if (G.p !== i || G.y == null || Math.abs(cx - (G.x || 0)) > 260) { G.p = i; G.h = []; if (G.y == null) G.y = meta } G.y += (meta - G.y) * (1 - Math.exp(-dt * 10)); G.x = cx; G.v += ((voz ? 1 : 0) - G.v) * (1 - Math.exp(-dt * 7)); const base = voz ? voz[6][0] === "#" ? voz[6] : VERDE : SUAVE;
  /* cada anillo sigue al de adelante a la misma distancia: nunca se corta, aunque la voz salte */
  const n = 12, paso1 = largo / n; if (!G.h.length) G.h = Array.from({ length: n + 1 }, (_, j) => [cx - j * paso1, G.y, base]); G.h[0] = [cx, G.y, base]; G.tc = (G.tc || 0) + dt; const pinta1 = G.tc > .085; if (pinta1) G.tc = 0;
  for (let j = 1; j <= n; j++) { const a = G.h[j - 1], b = G.h[j]; b[1] += (a[1] - b[1]) * (1 - Math.exp(-dt * 5)); const dx = Math.min(-paso1 * .35, b[0] - a[0]), dy = b[1] - a[1], m = Math.hypot(dx, dy) || 1; b[0] = a[0] + dx / m * paso1; b[1] = a[1] + dy / m * paso1 } if (pinta1) for (let j = n; j >= 1; j--) G.h[j][2] = G.h[j - 1][2];
  const pts = G.h.map((a, j) => [a[0], a[1] + (j ? Math.sin(j * .75 - T / 280) * r * (.1 + .26 * j / n) * (.6 + .4 * G.v) : 0), a[2]]);
  const cu = pf.cuerpo || "lunares"; for (const borde of [1, 0]) for (let j = n; j >= 1; j--) { const [x, y, cc] = pts[j], w = r * (1 - .55 * j / n); g.beginPath(); g.arc(x, y, w + borde * 2, 0, 7); g.fillStyle = borde ? TINTA : cu === "rayas" && j % 2 ? piel : cc; g.fill(); if (!borde && cu === "lunares" && j % 3 === 1) { g.fillStyle = piel; g.beginPath(); g.arc(x, y, w * .45, 0, 7); g.fill() } }
  const [hx, hy] = pts[0], R = r * 1.3, bien = voz && voz[6] === VERDE; g.save(); g.translate(hx, hy); g.rotate(Math.sin(T / 520) * .06);
  g.beginPath(); g.arc(0, 0, R + 2, 0, 7); g.fillStyle = TINTA; g.fill(); g.beginPath(); g.arc(0, 0, R, 0, 7); g.fillStyle = base; g.fill(); g.fillStyle = "#ffffff55"; g.beginPath(); g.ellipse(-R * .3, -R * .5, R * .4, R * .22, -.5, 0, 7); g.fill(); gorro(pf.gorro || "antenas", R, piel, T);
  const gu = T % 3900 < 130; for (const s of [-1, 1]) { g.fillStyle = "#f6b3c0aa"; g.beginPath(); g.ellipse(s * R * .62, R * .22, R * .2, R * .13, 0, 0, 7); g.fill(); g.fillStyle = "#4a3222"; g.beginPath(); g.ellipse(s * R * .36, -R * .1 + (act && voz && !bien ? Math.sign(err[L.i] || 0) * R * .07 : 0), R * .13, gu ? R * .03 : R * .17, 0, 0, 7); g.fill(); if (!gu) { g.fillStyle = "#fff"; g.beginPath(); g.arc(s * R * .36 + R * .04, -R * .16, R * .05, 0, 7); g.fill() } }
  g.fillStyle = "#c9788a"; g.strokeStyle = "#7a4a3f"; g.lineWidth = 1.8; g.lineCap = "round"; g.beginPath(); if (G.v > .15) { g.ellipse(0, R * .42, R * (.13 + .1 * G.v), R * (.06 + .2 * G.v * (.85 + .15 * Math.sin(T / 120))), 0, 0, 7); g.fill() } else g.arc(0, R * .22, R * .22, .3, Math.PI - .3); g.stroke(); g.restore();
  if (act && voz && voz[4] != null && Math.abs(err[L.i]) > .5 && !bien) { const s = err[L.i] > 0 ? 1 : -1, u = Math.sin(T / 240) * 3, a = hy + s * (R * (s < 0 ? 2.2 : 1.3) + 8 + u); g.fillStyle = voz[6]; g.strokeStyle = TINTA; g.lineWidth = 2; g.lineJoin = "round"; g.beginPath(); g.moveTo(hx - r * .8, a); g.lineTo(hx + r * .8, a); g.lineTo(hx, a + s * r); g.closePath(); g.fill(); g.stroke() }
}
/* ficha del cantante: quién es, cuánto lleva, cómo viene y cuánto le falta para aprobar */
function ficha(k, xr, y, w, a, viva, E, T) {
  const p = pj(k), c = cj(k), z = a / 100, x = xr - w, pasa = (S.niveles[S.level] || {}).pasa || 5000, e = est[k] || { n: 0, s: 0 }, pt = shown[k] || 0, f = clamp(pt / pasa, 0, 1), chicaF = w < 300 * z, r = 33 * z, ax = x + 14 * z + r, ay = y + a / 2 - (chicaF ? 0 : 7 * z);
  g.save(); if (!viva) g.globalAlpha = .62; g.shadowColor = "#5a452f40"; g.shadowBlur = 12 * z; g.shadowOffsetY = 3; g.fillStyle = E.pa; rr(x, y, w, a, 22 * z); g.fill(); g.shadowColor = "transparent"; g.fillStyle = c + "44"; g.fill(); g.lineWidth = 2.5; g.strokeStyle = c; g.stroke(); g.save(); rr(x, y, w, a, 22 * z); g.clip(); flor(xr - 6 * z, y + 6 * z, 17 * z, 5, c, "#fffaf0", T / 9000); flor(xr - 34 * z, y + 2 * z, 10 * z, 5, "#fffaf0", "#f3d58a", -T / 9000); g.restore();
  g.lineWidth = 6 * z; g.lineCap = "round"; g.strokeStyle = E.li; g.beginPath(); g.arc(ax, ay, r, 0, 7); g.stroke(); g.fillStyle = "#fffdf6"; g.beginPath(); g.arc(ax, ay, r - 3 * z, 0, 7); g.fill(); if (f > .005) { g.strokeStyle = c; g.beginPath(); g.arc(ax, ay, r, -Math.PI / 2, -Math.PI / 2 + f * 6.283); g.stroke(); g.lineWidth = 1.5; g.strokeStyle = E.le + "55"; g.beginPath(); g.arc(ax, ay, r + 3.5 * z, -Math.PI / 2, -Math.PI / 2 + f * 6.283); g.stroke() }
  const le = E.osc ? E.le : "#f6ecca", tx = (s, x, y, f, al = "left", an) => { g.font = f; g.textAlign = al; let q = s; if (an && g.measureText(q).width > an) { while (q.length > 1 && g.measureText(q + "…").width > an) q = q.slice(0, -1); q += "…" } g.fillText(q, x, y) }; g.fillStyle = le; tx(p.icon, ax, ay + 12 * z, ARIAL(34 * z, 400), "center");
  const x2 = ax + r + 13 * z, n = Math.round(pt).toLocaleString("es-AR"), zp = chicaF ? 27 * z : 42 * z; g.font = POP(zp); const wp = Math.max(g.measureText("0.000").width, g.measureText(n).width);
  if (chicaF) { tx(p.name, x2, y + 38 * z, ARIAL(18 * z), "left", xr - x2 - 12 * z); tx(n, x2, y + 70 * z, POP(zp)); g.restore(); return }
  tx(n, xr - 16 * z, y + 48 * z, POP(zp), "right"); const lib = xr - 28 * z - wp - x2; tx(p.name, x2, y + 31 * z, ARIAL(23 * z), "left", lib); g.globalAlpha *= .85; tx(p.lema || `Nivel ${level(p.xp || 0)[0]}`, x2, y + 50 * z, ARIAL(14 * z, 400), "left", lib); g.globalAlpha = viva ? 1 : .62;
  const ba = x2, bw = xr - 16 * z - ba, by = y + a - 16 * z; g.fillStyle = E.li; rr(ba, by, bw, 7 * z, 4); g.fill(); if (f > .01) { g.fillStyle = f >= 1 ? VERDE : c; rr(ba, by, bw * f, 7 * z, 4); g.fill(); g.lineWidth = 1; g.strokeStyle = E.le + "44"; g.stroke() }
  g.fillStyle = le; const fz = ARIAL(14 * z, 600), yy = y + a - 23 * z; tx(e.n ? `Afinación ${Math.round(e.s / e.n * 100)} %` : (S.niveles[S.level] || {}).nombre || "", ba, yy, fz); tx(combo[k] > 1 ? `✿ racha ${combo[k]}` : "", ba + bw * .5, yy, fz, "center"); tx(f >= 1 ? "¡Aprobado!" : `faltan ${Math.ceil(pasa - pt).toLocaleString("es-AR")}`, ba + bw, yy, fz, "right"); g.restore();
}
const OSC = { [VERDE]: "#4f7d3f", [NARANJA]: "#a8681c", [ROJO]: "#b04a63" };
function lane(L, y, H, ley, t, T, junta) {
  const E = E0(), CE = E.ce || (E.osc ? "#2a86bd" : "#8fd3f5"), ch = chica(), Hp = H - ley, pie = ch ? 8 : 16, zf = clamp(Hp * .25 / 100, ch ? .56 : .6, 1), af = 100 * zf, cab = af + 14, q = (Hp - pie - cab) / (L.hi - L.lo), Y = m => y + Hp - pie - (paso(m + L.oct) - L.lo) * q, nh = clamp(q * 1.8, ch ? 16 : 24, ch ? 36 : 54), x0 = ch ? 46 : 112, x1 = W - (ch ? 12 : 46);
  const alto = ley || (HH - 64) * .24, fila = (alto - 26) / 3, AT = W - (ch ? 44 : 150), pg = paginas(L, x0, x1, clamp(Math.min(fila * .55, W / 15) * (LETRA[pj(L.ks[0]).letra] || 1), 15, fila * .8), AT), i = cual(pg, t), p = pg[i];
  if (L.i0 !== i) { L.sube = i === L.i0 + 1; L.i0 = i; L.tc = T } const pasoP = blando(clamp((T - L.tc) / 520, 0, 1));
  const fo = g.createLinearGradient(0, y, 0, y + Hp); fo.addColorStop(0, E.f0); fo.addColorStop(1, E.f1); g.fillStyle = fo; g.fillRect(0, y, W, Hp); g.save(); g.beginPath(); g.rect(0, y, W, H); g.clip();
  /* pentagrama: Mi4 Sol4 Si4 Re5 Fa5 */
  const yp = s => y + Hp - pie - (s - L.lo) * q; g.lineWidth = ch ? 1.2 : 2; g.strokeStyle = E.pe; g.beginPath(); for (const s of [37, 39, 41, 43, 45]) { g.moveTo(0, yp(s)); g.lineTo(W, yp(s)) } g.stroke(); clave(ch ? 20 : 50, yp(39), q * 1.02, L.oct);
  if (ley) { const b = y + Hp; g.fillStyle = E.ma; g.fillRect(0, b, W, ley); g.fillStyle = E.pa; rr(6, b + 6, W - 12, ley - 12, 16); g.fill(); g.strokeStyle = E.bo; g.lineWidth = 1.5; g.stroke() }
  const c = p ? p.c : [], act = c.find(k => k.n.s <= t && k.n.e >= t && k.n.t !== "f"), an = act && act.n, lr = trace[L.i][trace[L.i].length - 1], voz = lr && t - lr[1] < .3 && lr[5] > 0 ? lr : null, cx = p ? donde(p, t) : 0;
  let nomAnt = null, xAnt = -99; const col = n => { const k = n.who ? jug.findIndex(j => j.who === n.who) : -1; if (n.e < t && n.gr != null) return n.gr >= 3 ? VERDE : n.gr === 2 ? NARANJA : n.gr === 1 ? ROJO : E.mu; return n.p == null || n.t === "f" ? E.mu : n.t === "g" || n.t === "rg" ? "#f6dc92" : n.q ? E.mu : L.ks.length > 1 && k >= 0 ? cj(k) : n.e - n.s > 1.1 ? E.lar : E.no };
  if (p) for (const k of c) {
    const n = k.n, x = k.x + 1, w = Math.max(6, k.w - 3), sin = n.p == null || n.t === "f", yy = sin ? y + Hp - pie - nh * .7 : Y(n.p) - nh / 2, hh = sin ? nh * .5 : nh, cur = k === act, gold = n.t === "g" || n.t === "rg", past = n.e < t, rad = Math.min(hh * .5, w / 2); g.globalAlpha = pasoP;
    if (!sin) { const s = paso(n.p + L.oct); g.strokeStyle = E.pe; g.lineWidth = 1.5; g.beginPath(); for (let a = 35; a > s - .3; a -= 2) { g.moveTo(x - 6, yp(a)); g.lineTo(x + w + 6, yp(a)) } for (let a = 47; a < s + .3; a += 2) { g.moveTo(x - 6, yp(a)); g.lineTo(x + w + 6, yp(a)) } g.stroke() }
    g.globalAlpha = pasoP * (sin ? .5 : 1); g.fillStyle = "#5a452f22"; rr(x + 1, yy + 3, w, hh, rad); g.fill(); rr(x, yy, w, hh, rad); g.fillStyle = col(n); g.fill(); if (w > hh * .7) { g.fillStyle = "#ffffff70"; rr(x + hh * .25, yy + hh * .13, w - hh * .5, hh * .16, hh * .08); g.fill() }
    if (cur) { g.save(); rr(x, yy, w, hh, rad); g.clip(); g.fillStyle = "#ffffff66"; g.fillRect(x, yy, Math.max(0, cx - x), hh); g.restore() }
    if (gold && !past) { g.save(); rr(x, yy, w, hh, rad); g.clip(); g.fillStyle = "#fff9"; const u = (T / 12 + x) % 320; g.beginPath(); g.moveTo(x + u, yy); g.lineTo(x + u + 22, yy); g.lineTo(x + u + 4, yy + hh); g.lineTo(x + u - 18, yy + hh); g.fill(); g.restore() }
    rr(x, yy, w, hh, rad); g.lineWidth = cur ? 3 : 1.5; g.strokeStyle = cur ? "#fffaf0" : TINTA; g.stroke(); if (cur) { g.lineWidth = 1; g.strokeStyle = TINTA; rr(x - 2, yy - 2, w + 4, hh + 4, rad + 2); g.stroke() }
    if (k.tx) { const z = Math.min(hh * .46, 22); g.font = ARIAL(z, 600); if (g.measureText(k.tx).width < w - 6) { g.textAlign = "center"; g.fillStyle = "#4a3222"; g.fillText(k.tx, x + w / 2, yy + hh * .5 + z * .36) } }
    if (!sin) { const nm = (gold && !past ? "★ " : "") + nota12(n.p); if (nm !== nomAnt && x - xAnt > (ch ? 22 : 32)) { g.textAlign = "left"; g.font = ARIAL(ch ? 11 : 15); g.fillStyle = E.tn || E.tx; g.fillText(nm, x + 3, yy - 6); xAnt = x } nomAnt = nm } g.globalAlpha = 1;
  }
  /* la letra: tres renglones quietos. Cuando termina uno, los demás suben despacio */
  if (ley && p) {
    const b = y + Hp + 13, k = L.sube ? 1 - pasoP : 0; g.save(); g.beginPath(); g.rect(8, b - 5, W - 16, ley - 16); g.clip(); g.fillStyle = E.cu + "77"; rr(14, b, W - 28, fila - 2, 14); g.fill();
    for (let j = i - (k ? 1 : 0); j < Math.min(pg.length, i + 3); j++) {
      const o = pg[j], yb = b + fila * (j - i + k) + fila * .5 + o.f * .34, an = o.an * o.f, xl = W / 2 - an / 2, lleno = pintado(o, t) * o.f, dq = deQuien(o.l), af = (j < i ? 1 - pasoP : j === i + 2 && L.sube ? pasoP : 1) * (L.sube ? 1 : pasoP); g.globalAlpha = af; g.textAlign = "left"; g.font = ARIAL(o.f, 600); g.fillStyle = E.le; g.fillText(o.tx, xl, yb);
      if (lleno > 0) { g.save(); g.beginPath(); g.rect(xl - 4, yb - o.f, lleno + (lleno >= an - .5 ? 8 : 4), o.f * 1.4); g.clip(); g.fillStyle = E.pa; g.fillRect(xl - 4, yb - o.f, 0, 0); g.fillStyle = CE; g.fillText(o.tx, xl, yb); g.restore() }
      if (dq >= 0) { g.font = ARIAL(o.f * .8, 400); g.textAlign = "right"; g.fillStyle = E.le; g.fillText(pj(dq).icon, xl - 10, yb) } g.globalAlpha = 1;
    }
    g.restore(); const wl = Math.min(W * .4, 420), xl = W / 2 - wl / 2, yl = y + H - 13, fr = clamp((t - p.s) / (p.e - p.s), 0, 1); g.fillStyle = E.li; rr(xl, yl, wl, 3, 1.5); g.fill(); if (fr > .01) { g.globalAlpha = .7; g.fillStyle = CE; rr(xl, yl, wl * fr, 3, 1.5); g.fill(); g.globalAlpha = 1 }
  }
  if (p) gusano(L, p, i, cx, voz, act, y + cab, y + Hp, Y, nh, t, T);
  for (const s of sparks) if (s.i === L.i && s.m) { const a = Math.min(1, (T - s.b) / 900); g.globalAlpha = (1 - a) * .8; flor(cx + s.vx * a, Y(s.m) + s.vy * a + 40 * a * a, 7 * (1 - a) + 2, 5, s.c, "#fff", a * 2) } g.globalAlpha = 1;
  for (const s of stick) if (s.L === L && p) { const k = c.find(k => k.n === s.n), a = (T - s.b) / 1100; if (!k || a > 1) continue; g.save(); g.globalAlpha = a > .6 ? (1 - a) / .4 : Math.min(1, a * 8); g.translate(clamp(k.x + k.w / 2, 70, W - 80), clamp(Y(s.n.p) - nh * 1.1 - a * 18, y + cab + 14, y + Hp)); g.textAlign = "center"; const z = ch ? 17 : 26; g.font = POP(z); g.lineJoin = "round"; g.strokeStyle = "#fffaf0"; g.lineWidth = z * .28; g.strokeText(s.w, 0, 0); g.fillStyle = OSC[s.c] || "#4a3020"; g.fillText(s.w, 0, 0); g.restore() }
  /* cuenta regresiva: 3, 2, 1 antes de entrar */
  if (p) { const falta = p.s - t, libre = i ? p.s - pg[i - 1].e : 99; if (falta > 0 && libre >= 3.2) { const m = y + cab + (Hp - cab) / 2; if (falta <= 3) { const n = Math.ceil(falta), u = n - falta, z = Math.min(Hp * .17, 62) * (1.12 - u * .12); g.globalAlpha = u > .75 ? (1 - u) * 4 : Math.min(1, u * 6 + .2); flor(W / 2, m, z * 1.25, 8, "#fbdfe3", "#f8e6a8", u * .2); g.textAlign = "center"; texto(String(n), W / 2, m + z * .34, POP(z), "#a3556c", 0); g.globalAlpha = 1 } else { g.textAlign = "center"; g.font = POP(ch ? 17 : 26); g.fillStyle = E.tn || E.tx; g.fillText(`Entrás en ${Math.ceil(falta)}`, W / 2, m) } } }
  /* tablero: nota que va y nota que hacés */
  const obj = act && an.p != null ? an : (c.find(k => k.n.s > t && k.n.p != null && k.n.t !== "f") || (pg[i + 1] ? pg[i + 1].c.find(k => k.n.p != null) : null) || {}).n, ob = obj || null, z = clamp(zf, .6, 1), caja = (x, tit, val, c, sub) => { const w = 132 * z, a = 58 * z; g.fillStyle = c; rr(x, y + 10, w, a, 16 * z); g.fill(); g.lineWidth = 1.5; g.strokeStyle = TINTA; g.stroke(); g.textAlign = "left"; g.fillStyle = "#4a3222"; g.font = ARIAL(12 * z, 600); g.fillText(tit, x + 11 * z, y + 10 + 23 * z); if (sub) g.fillText(sub, x + 11 * z, y + 10 + 43 * z); g.textAlign = "right"; g.font = ARIAL(29 * z); g.fillText(val, x + w - 10 * z, y + 10 + 40 * z) };
  const xb = ch ? 12 : 22, dor = ob && (ob.t === "g" || ob.t === "rg"); caja(xb, act ? "CANTÁ" : "VIENE", ob ? nota12(ob.p) : "–", dor ? "#f8e6a8" : "#fffaf0", dor ? "×2" : ""); if (!ch || W > 560) caja(xb + 142 * z, "HACÉS", voz ? nota12(voz[5]) : "–", voz ? voz[6] : "#efe6d2", voz && act && voz[4] != null && voz[6] !== VERDE ? (err[L.i] > 0 ? "▼ bajá" : "▲ subí") : voz && voz[6] === VERDE && act && an.p != null && nota12(voz[5]) === nota12(an.p) ? "¡ahí!" : "");
  let xr = W - 14; const nk = L.ks.length, hueco = W - 28 - (xb + 284 * z) - (ch ? -140 * z : 0); [...L.ks].reverse().forEach(k => { const viva = an && an.who ? jug[k].who === an.who : true; shown[k] = (shown[k] || 0) + ((score[k] || 0) - (shown[k] || 0)) * .12; const w = nk > 1 ? Math.min(214 * zf, hueco / nk - 8) : Math.min(430 * zf, hueco); ficha(k, xr, y + 7, w, af, viva, E, T); xr -= w + 10 });
  g.restore(); const R = Math.min(Hp * .17, W * .09, 78); boom.filter(b => b.L === L).forEach(b => { if (b.x == null) b.x = cx < W / 2 ? .72 : .3; estallido(W * b.x, y + cab + R * .9, R, b, T) });
}
