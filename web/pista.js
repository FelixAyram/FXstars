"use strict";
/* Lo que se ve al cantar: pentagrama con las notas, tu voz, la letra fija y los carteles. */
const VERDE = "#8fcb74", NARANJA = "#f3be5c", ROJO = "#e58578"; let TINTA = "#3a2413";
const ARIAL = (s, w = 700) => `${w} ${s}px Arial,"Helvetica Neue",Roboto,sans-serif`, POP = s => `700 ${s}px "Palatino Linotype","Book Antiqua",Palatino,"Noto Serif",serif`;
const AL = [0, .5, 1, 1.5, 2, 3, 3.5, 4, 4.5, 5, 5.5, 6], paso = m => { const a = Math.floor(m), f = m - a, p = x => Math.floor(x / 12) * 7 + AL[((x % 12) + 12) % 12]; return p(a) * (1 - f) + p(a + 1) * f };   // altura en el pentagrama
const pal = n => { const s = (n.x || "").replace(/~/g, "").trim(); return /[^\s!?¡¿.,;:…"'()\-–—]/.test(s) ? s : "" }, nota12 = m => NOTES[((Math.round(m) % 12) + 12) % 12];
let previa = 0, P = 0, PT = 0, on = false, trace = [[], []], score = [], shown = [], stick = [], boom = [], sparks = [], lanes = [], lyr = [], jug = [], huecos = [], err = [0, 0], combo = [], est = [];
const now = () => previa ? Math.min(0, (performance.now() - previa) / 1000) : on ? P + (performance.now() - PT) / 1000 : P, sv = [{ t: 0 }, { t: 0 }];
const pj = k => { const j = jug[k] || {}; return S.profiles.find(p => p.id === j.pid) || { name: "Invitado", icon: "🎤", color: S.colors[k % S.colors.length] } };
const cj = k => { const ya = []; for (let i = 0; ; i++) { let c = pj(i).color; if (ya.includes(c)) c = S.colors.find(x => !ya.includes(x)) || c; if (i >= k) return c; ya.push(c) } };
const deQuien = l => { const k = l.who ? jug.findIndex(j => j.who === l.who) : -1; return k };
const cv = $("#cv"), g = cv.getContext("2d"); let W, HH, D;
const reset = () => { trace = [[], []]; sv[0] = { t: 0 }; sv[1] = { t: 0 }; score = []; shown = []; stick = []; boom = []; sparks = []; combo = []; est = []; if (song) for (const l of song.lines) for (const n of l.notes) { delete n.gr; delete n.ca } };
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
/* algunas fuentes cortan mal las palabras («ráp-i-da»): mismos pedazos y mismos tiempos, con las sílabas del castellano */
function recorta(ns) {
  for (let i = 0; i < ns.length; i++) { const p = []; let k = i; for (; k < ns.length; k++) { if (!/^\s*~/.test(ns[k].x || "") && ns[k].x) p.push(ns[k]); if (/\s$/.test(ns[k].x || "")) break } if (p.length > 1) { const w = p.map(n => n.x).join(""), s = silabas(w.trimEnd(), true); if (/^[\p{L}]+[^\p{L}\s]*\s?$/u.test(w) && s.length === p.length) { const fin = p[p.length - 1].x.match(/\s$/) ? " " : ""; p.forEach((n, j) => n.x = s[j] + (j === p.length - 1 ? fin : "")) } } i = k }
}
function layout() {
  if (!song) return; const todo = song.lines.map(l => l.notes.map(n => n.x || "").join("")).join(" "), es = (todo.match(/\b(que|de|la|el|los|las|un|una|mi|tu|me|te|no|con|por|para|en|y)\b|[ñáéíóú¿¡]/gi) || []).length > (todo.match(/\b(the|you|and|to|of|is|it|my|your|I|we|in|on|that)\b/gi) || []).length; for (const l of song.lines) { if (es) recorta(l.notes); repartir(l.notes, es); if (l.notes[0]) l.notes[0].ini = 1 } jug = song.jug || []; const mics = [...new Set(jug.map(j => j.mic))], viejas = new Map(lanes.flatMap(L => L.notes.map(n => [n.s.toFixed(2), n.gr])));
  lanes = mics.map(i => {
    const ks = jug.map((j, k) => j.mic === i ? k : -1).filter(k => k >= 0), lines = song.lines.filter(l => !l.who || ks.some(k => jug[k].who === l.who)), notes = lines.flatMap(l => l.notes.map(n => { n.who = l.who; return n })).filter(n => n.t !== "f");
    const ps = notes.filter(n => n.p != null).map(n => n.p).sort((a, b) => a - b), med = ps[ps.length >> 1] || 60, oct = 12 * Math.round((71 - med) / 12);
    let lo = paso((ps[ps.length * .01 | 0] || 60) + oct) - 1.5, hi = paso((ps[ps.length * .99 | 0] || 66) + oct) + 1.5; lo = Math.min(lo, 36); hi = Math.max(hi, 46);
    return { i, ks, lines, notes, oct, lo, hi, dir: 0 };
  });
  for (const L of lanes) for (const n of L.notes) if (viejas.get(n.s.toFixed(2)) != null) n.gr = viejas.get(n.s.toFixed(2));
  { const cu = {}, NP = { estrofa: "ESTROFA", estribillo: "ESTRIBILLO", puente: "PUENTE", pre: "PRE-ESTRIBILLO", intro: "INTRO", final: "FINAL" }; let u = null, no = ""; for (const l of song.lines) { if (l.np !== u) { u = l.np; const q = l.pt || "estrofa"; cu[q] = (cu[q] || 0) + 1; no = NP[q] + (q === "estrofa" ? " " + cu[q] : "") } l.no = no } }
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
  s.q.push(r[2]); if (s.q.length > 7) s.q.shift(); const med = [...s.q].sort((a, b) => a - b)[s.q.length >> 1];
  s.v = (s.v || 0) + (r[3] - (s.v || 0)) * .3; const obj = r[4] == null ? null : Math.round(r[2] - r[4]);
  if (obj != null && s.v > .75) { s.lv = obj; s.c = 0 } else if (!s.lv) s.lv = Math.round(med); else if (Math.abs(med - s.lv) > .8) { if (++s.c > 2) { s.lv = Math.round(med); s.c = 0 } } else s.c = 0;
  r[5] = s.lv; r[6] = r[4] == null ? "#c9d9b0" : s.v > .72 ? VERDE : s.v > .22 ? NARANJA : ROJO; err[r[0]] = r[4] == null ? 0 : err[r[0]] * .85 + r[4] * .15; s.obj = obj; s.col = r[6]; r[7] = s.v;
}
/* de rojo a verde sin saltos: 0 = lejos de la nota, 1 = clavada */
const GAMA = [[0, "#dc4b4b"], [.3, "#ee7f45"], [.55, "#f4c042"], [.78, "#b6d04c"], [1, "#4fb85f"]];
const tono = q => { q = clamp(q, 0, 1); let i = 1; while (i < GAMA.length - 1 && GAMA[i][0] < q) i++; const a = GAMA[i - 1], b = GAMA[i]; return mezcla(a[1], b[1], (q - a[0]) / (b[0] - a[0])) };
/* cada medición de la voz queda pintada en la nota donde cayó */
function anota(r) {
  if (r[4] == null) return; for (const L of lanes) { if (L.i !== r[0]) continue; const ns = L.notes; let a = 0, b = ns.length - 1; while (a < b) { const m = a + b + 1 >> 1; if (ns[m].s <= r[1]) a = m; else b = m - 1 } const n = ns[a]; if (!n || n.s > r[1] || n.e < r[1]) continue; const u = n.ca || (n.ca = []); if (u.length && r[1] < u[u.length - 1][0]) u.length = 0; u.push([r[1], r[7]]) }
}
const uno = l => l[Math.random() * l.length | 0];
const NOTA = { 4: ["¡CLAVADA!", "¡JUSTO!", "¡AHÍ!", "¡ESO!"], 3: ["¡BIEN!", "¡DALE!"], 2: ["¡CASI!", "¡UY!"], alta: ["¡BAJÁ!", "¡TE FUISTE!"], baja: ["¡SUBÍ!", "¡MÁS ARRIBA!"] };
function llega(m) {
  const T = performance.now();
  for (const r of m.tr || []) { const a = trace[r[0]]; soft(r); anota(r); a.push(r); if (a.length > 900) a.splice(0, 300); if (r[3] > .8 && Math.random() < .09) sparks.push({ i: r[0], m: r[5], b: T, vx: -50 - Math.random() * 130, vy: Math.random() * 160 - 90, c: uno(["#f7d3da", "#f8e6a8", "#fffaf0"]) }) }
  for (const e of m.nt || []) {
    const L = lanes.find(l => l.ks.includes(e.pl)), n = L && L.notes.find(n => Math.abs(n.s - e.s) < .012); if (!n) continue; if (n.gr == null || e.g > n.gr) n.gr = e.g; combo[e.pl] = e.c; const q = est[e.pl] || (est[e.pl] = { n: 0, s: 0 }); q.n++; q.s += e.g / 4;
    const largo = n.e - n.s; if (e.q || n.p == null || (stick.length && T - stick[stick.length - 1].b < 650)) continue;
    const w = e.g >= 2 ? (e.g === 4 || largo > .35 ? uno(NOTA[e.g]) : null) : e.g === 1 ? (e.d > 0 ? "▼ " + uno(NOTA.alta) : "▲ " + uno(NOTA.baja)) : null; if (w && (largo > .22 || e.g === 4 && e.c % 3 === 0)) stick.push({ L, n, w, b: T, c: tono(e.g / 4), g: e.g, a: Math.random() * .3 - .15 });
    if (e.c && e.c % 10 === 0) boom.push({ L, b: T, n: 7, t: `COMBO ×${e.c}`, k: uno(["¡imparable!", "¡estás on fire!", "¡no pares!"]) });
  }
  for (const l of m.ln || []) { const L = lanes.find(x => x.ks.includes(l.pl)); if (!L || l.t < .6) continue; if (boom.some(b => b.L === L && T - b.b < 1500)) continue; const [, , t, k] = uno(STICK[l.g]); boom.push({ L, b: T, n: l.g, t, k }) }
  stick = stick.filter(s => T - s.b < 1100); boom = boom.filter(s => T - s.b < 2000).slice(-2); sparks = sparks.filter(s => T - s.b < 700).slice(-120);
}

/* ---------- dibujo ---------- */
/* La canción se parte en pantallas de más de cinco segundos, con la letra justa para ese tiempo. Hay dos a la vista: la que se canta y la que viene.
   Cuando termina una, solo se cambia esa mitad: la otra no se mueve. */
const LETRA = { chica: .84, normal: 1, grande: 1.2 }, blando = x => x * x * (3 - 2 * x), DURA = 5;
function pantallas(L, x0, x1, alto, AT, gr) {
  const key = [x0, x1, alto | 0, AT, gr].join(); if (L.pk === key) return L.pg; L.pk = key; const A = x1 - x0; g.font = ARIAL(100, 600);
  const fin = (ns, i) => ns[i + 1] ? Math.max(ns[i].s + .02, Math.min(ns[i].e, ns[i + 1].s)) : ns[i].e;
  /* texto corrido y, para cada momento, hasta dónde va pintado. Los tiempos salen de cuándo empieza cada palabra (o sílaba, si la partitura
     la trae medida): que la nota cambie en el medio de una palabra no quiere decir que ahí empiece otra sílaba */
  /* la palabra siempre entera y, si se sostiene, un ~ por cada vez que cambia la nota: «all~~~». Cada ~ se pinta cuando toca */
  const sostiene = ns => {
    const o = []; for (let i = 0; i < ns.length;) {
      let k = i + 1; while (k < ns.length && !ns[k].ini && !/\s$/.test(ns[k - 1].x || "")) k++; const gr = ns.slice(i, k), es = n => /^\s*~/.test(n.x || ""), fi = /\s$/.test(gr[gr.length - 1].x || "") ? " " : ""; i = k;
      if (!gr.some(n => pal(n)) || es(gr[0])) { gr.forEach(n => o.push({ ...n, x: (n.x || "").replace(/~/g, "") })); continue }
      const t = [], c = []; gr.forEach(n => { const x = (n.x || "").replace(/~/g, "").trim(); if (es(n) || !x) { if (x) { t[t.length - 1].x += x; c.length = 0 } c.push(n) } else { if (c.length) t[t.length - 1].e = c[c.length - 1].e; c.length = 0; t.push({ ...n, x }) } });
      /* «~ll»: la consonante del final ya está en la palabra; las notas de antes siguen contando */
      const u = t[t.length - 1], j = gr.findIndex(n => n.s === u.s), co = gr.slice(j + 1), dur = gr[gr.length - 1].e - u.s; let q = dur >= .8 ? co : [], so = "";
      if (!q.length && dur >= 1.1) { const m = u.s + dur * .45; q = [{ ...u, ini: 0, s: m, e: u.s + dur }]; u.e = m } else if (!q.length && co.length) u.e = co[co.length - 1].e;
      if (q.length > 6) q = [...q.slice(0, 5), { ...q[5], e: q[q.length - 1].e }]; if (q.length) { const m = u.x.match(/[^\p{L}\d'’]+$/u); if (m && m[0].length < u.x.length) { so = m[0]; u.x = u.x.slice(0, -so.length) } }
      o.push(...t, ...q.map((n, a) => ({ ...n, ini: 0, x: "~" + (a === q.length - 1 ? so + fi : "") }))); if (!q.length) o[o.length - 1].x += fi;
    } return o };
  const linea = ns => {
    if (!S.partir) ns = sostiene(ns); let s = "", med = false; const p = []; ns.forEach((n, i) => { let x = (n.x || "").replace(/\s+/g, " "); const an = ns[i - 1], fi = /\s$/.test(x), sig = an && !n.ini && !/\s$/.test(an.x || ""), tild = x.includes("~"); if (n.ini && s) s = s.trimEnd() + "   "; if (!S.partir) { } else if (tild) { x = "~" + (fi ? " " : ""); if (fi && s && !/~~~$/.test(s)) x = "~ "; else if (/~~~$/.test(s)) x = fi ? " " : "" } else if (sig && /[\p{L}~']$/u.test(s) && /^[\p{L}]/u.test(x)) s += "-"; if (!s) x = x.trimStart(); if (n.x0) med = true; else if (!sig) med = false;
      const u = p[p.length - 1], sigue = u && (S.partir && tild || sig && !tild && med); if (!x.trim()) { if (u) u.e = fin(ns, i); if (x && !/\s$/.test(s)) s += " "; return } const a = g.measureText(s).width / 100; s += x; const b = g.measureText(s.trimEnd()).width / 100; if (sigue) { u.e = fin(ns, i); u.b = b } else p.push({ s: n.s, e: fin(ns, i), a, b }) }); s = s.trim();
    const k = [], mete = (t, a) => { const u = k[k.length - 1]; if (u && t <= u[0] + .004) { u[1] = Math.max(u[1], a); return } k.push([t, u ? Math.max(u[1], a) : a]) };
    p.forEach((q, i) => { const sg = p[i + 1]; mete(q.s, q.a); const e = Math.max(q.e, q.s + Math.min(.4, (q.b - q.a) * .11)); if (!sg) mete(e, q.b); else if (sg.s - e > .4) { mete(e, q.b); mete(sg.s, sg.a) } });
    /* curva monótona (Fritsch-Carlson): pasa justo por cada comienzo de palabra y cambia de velocidad de a poco */
    const m = k.map(() => 0), v = i => (k[i + 1][1] - k[i][1]) / (k[i + 1][0] - k[i][0]); for (let i = 0; i < k.length; i++) { if (k.length < 2) break; if (!i) m[i] = v(0); else if (i === k.length - 1) m[i] = v(i - 1); else { const a = v(i - 1), b = v(i); m[i] = a > 0 && b > 0 ? 2 * a * b / (a + b) : 0 } } k.forEach((q, i) => q[2] = m[i]);
    return { s, p: k, an: g.measureText(s).width / 100 } };
  const parrafo = (fM, n) => {   // la letra corrida: versos seguidos hasta llenar el renglón, siempre de a tres renglones
    const re = [], mete = (l, ns) => { const q = linea(ns); if (q.an * fM > AT && ns.length > 1) { let k = 0; ns.forEach((n, i) => { if (i < ns.length - 1 && /\s$/.test(n.x || "") && linea(ns.slice(0, i + 1)).an * fM <= AT) k = i + 1 }); if (k && linea(ns.slice(k)).an * fM < AT * .4) { let mej = 1e9; const tot = q.an, k0 = k; for (let i = 1; i < k0; i++) if (/\s$/.test(ns[i - 1].x || "")) { const d = Math.abs(linea(ns.slice(0, i)).an - tot / 2); if (d < mej && linea(ns.slice(i)).an * fM <= AT) { mej = d; k = i } } } if (k) { mete(l, ns.slice(0, k)); return mete(l, ns.slice(k)) } } re.push({ l, ns, tx: q.s, p: q.p, an: q.an, s: ns[0].s, e: Math.max(...ns.map(n => n.e)) }) };
    for (const l of L.lines) { if (!l.notes.length) continue; const u = re[re.length - 1]; if (u && (u.l.who || 0) === (l.who || 0) && u.l.np === l.np && l.notes[0].s - u.e < 7) { const ns = [...u.ns, ...l.notes], q = linea(ns); if (q.an * fM <= AT) { re[re.length - 1] = { l: u.l, ns, tx: q.s, p: q.p, an: q.an, s: u.s, e: Math.max(u.e, ...l.notes.map(n => n.e)) }; continue } } mete(l, l.notes) }
    /* cada parte de la canción en su propio bloque, repartida pareja: nunca el final de la estrofa pegado al estribillo */
    const b = []; for (let i = 0; i < re.length;) { let j = i; while (j < re.length && re[j].l.np === re[i].l.np) j++; const c = Math.ceil((j - i) / n); for (let q = 0, a = i; q < c; q++) { const z = i + Math.round((j - i) * (q + 1) / c), r = re.slice(a, z); a = z; b.push({ r, s: r[0].s, e: Math.max(...r.map(x => x.e)), pt: r[0].l.pt, no: r[0].l.no }) } i = j } return b;
  };
  const arma = fM => {      // renglones que entran a este tamaño, y después pantallas
    const re = [], parte = (l, ns) => { const q = linea(ns); if (q.an * fM > AT && ns.length > 1) { let k = 0, mej = 1e9; ns.forEach((n, i) => { if (i === ns.length - 1 || !/\s$/.test(n.x || "")) return; const d = Math.abs(linea(ns.slice(0, i + 1)).an - q.an / 2); if (d < mej) { mej = d; k = i + 1 } }); if (k) { parte(l, ns.slice(0, k)); return parte(l, ns.slice(k)) } } re.push({ l, ns, tx: q.s, p: q.p, an: q.an, s: ns[0].s, e: Math.max(...ns.map(n => n.e)) }) };
    for (const l of L.lines) if (l.notes.length) parte(l, l.notes);
    for (let i = 0; i + 1 < re.length; i++) { const a = re[i], b = re[i + 1]; if ((a.l.who || 0) === (b.l.who || 0) && a.l.np === b.l.np && b.s - a.e < 1.5 && b.e - a.s < 4.2 && (a.an + b.an + .9) * fM < AT) { const ns = [...a.ns, ...b.ns], q = linea(ns); re.splice(i, 2, { l: a.l, ns, tx: q.s, p: q.p, an: q.an, s: a.s, e: Math.max(a.e, b.e) }); i-- } }      // versos cortitos, en el mismo renglón
    const gs = []; for (const r of re) { const u = gs[gs.length - 1], k = u && u.r.length, d = u ? r.s - u.s : 0; if (u && u.r[0].l.np === r.l.np && r.s - u.e < 4 && (d < DURA && k < 3 && r.e - u.s < 9 || k < 2 && r.e - u.s < 7.5)) { u.r.push(r); u.e = Math.max(u.e, r.e) } else gs.push({ s: r.s, e: r.e, r: [r] }) } return gs;
  };
  /* un solo tamaño de letra para toda la canción: siempre hay lugar para tres renglones por mitad */
  const n = alto < 170 ? 2 : 3, fM = clamp(Math.min((alto - 26) / 2 / n * .76, 46) * gr, 13, 54), gs = arma(fM); L.bl = parrafo(fM, n); for (const b of L.bl) for (const r of b.r) r.f = Math.min(fM, AT / Math.max(r.an, .1));
  for (const p of gs) { p.v = A / Math.max(p.e - p.s, DURA * .8); p.xi = x0; p.c = []; for (const r of p.r) { r.f = Math.min(fM, AT / Math.max(r.an, .1)); r.ns.forEach((m, i) => { const an = r.ns[i - 1], u = p.c[p.c.length - 1], co = an && !m.ini && (!/\s$/.test(an.x || "") || /^\s*~/.test(m.x || "")), x = x0 + (m.s - p.s) * p.v, e = fin(r.ns, i), w = (e - m.s) * p.v;
      /* un rectángulo por nota: dentro de la palabra, si la nota sigue igual, es el mismo */
      if (co && u && u.r === r && m.p != null && an.p != null && Math.round(m.p) === Math.round(an.p) && m.s - an.e < .2 && (m.t === "g") === (u.n.t === "g")) { u.w = x + w - u.x; u.e = e; u.ns.push(m); return } p.c.push({ n: m, ns: [m], r, x, w, co, s: m.s, e }) }) }
    /* los adornos finitos se pegan a la nota de al lado o toman un ancho que se pueda leer */
    const c = p.c, mn = Math.min(18, p.v * .16), cerca = (a, b) => a.r === b.r && b.x - a.x - a.w < 5 && a.n.p != null && b.n.p != null && Math.abs(a.n.p - b.n.p) <= 2; for (let i = 0; i < c.length; i++) { const k = c[i], a = c[i - 1], b = c[i + 1]; if (k.w >= mn) continue; if (a && k.co && cerca(a, k)) { a.w = k.x + k.w - a.x; a.e = k.e; a.ns.push(...k.ns); c.splice(i--, 1) } else if (b && b.co && cerca(k, b)) { b.w += b.x - k.x; b.x = k.x; b.s = k.s; b.ns.unshift(...k.ns); b.co = k.co; c.splice(i--, 1) } else { const iz = a ? a.x + a.w + 1 : k.x - mn, de = b ? b.x - 1 : k.x + mn, m = k.x + k.w / 2; let x = Math.max(iz, Math.min(m - mn / 2, de - mn)); const e = Math.min(de, x + mn); if (e - x > k.w) { k.x = x; k.w = e - x } } } }
  L.nr = n; L.re = !!L.pg; return L.pg = gs;
}
const cual = (pg, t) => { for (let i = 0; i < pg.length; i++) { const p = pg[i], q = pg[i + 1]; if (!q || t < Math.min(p.e + .5, Math.max(p.e, q.s - .9))) return i } return -1 };
const donde = (p, t) => p.xi + Math.max(-.12, Math.min(t - p.s, p.e - p.s + .1)) * p.v;
const pintado = (p, t) => { const k = p.p; if (!k.length || t <= k[0][0]) return 0; if (t >= k[k.length - 1][0]) return p.an; let i = 1; while (k[i][0] < t) i++; const a = k[i - 1], b = k[i], h = b[0] - a[0], u = (t - a[0]) / h, v = u * u, w = v * u; return a[1] * (2 * w - 3 * v + 1) + h * a[2] * (w - 2 * v + u) + b[1] * (3 * v - 2 * w) + h * b[2] * (w - v) };
const mezclaRGB = (a, b, k) => { const x = [1, 3, 5].map(i => parseInt(a.substr(i, 2), 16)), y = b.match(/\d+/g).map(Number); return "rgb(" + x.map((v, i) => Math.round(v + (y[i] - v) * k)).join() + ")" };
const mezcla = (a, b, k) => { const h = c => [1, 3, 5].map(i => parseInt(c.substr(i, 2), 16)), x = h(a), y = h(b); return "rgb(" + x.map((v, i) => Math.round(v + (y[i] - v) * k)).join() + ")" };
/* flor: carteles, cuenta regresiva y adornos */
const flor = (x, y, r, n, c, m, giro = 0) => { g.save(); g.translate(x, y); g.rotate(giro); g.fillStyle = c; for (let i = 0; i < n; i++) { g.rotate(Math.PI * 2 / n); g.beginPath(); g.ellipse(0, -r * .62, r * .36, r * .46, 0, 0, 7); g.fill() } if (m) { g.fillStyle = m; g.beginPath(); g.arc(0, 0, r * .34, 0, 7); g.fill() } g.restore() };
/* reacción: explosión de historieta. Cuanto mejor salió, más grande, más colores y más papelitos; si salió mal, se raja y se cae */
const POPS = { 7: ["#ff4f9a", "#ffe14d", "#7a4dff"], 6: ["#ff9d1f", "#fff06a", "#ff3f86"], 5: ["#ff6f3c", "#ffe27a", "#d93ba0"], 4: ["#2fb866", "#dcf77e", "#138f8b"], 3: ["#f2a21f", "#fff0a8", "#e0662a"], 2: ["#f0603a", "#ffcfa3", "#a92f4d"], 1: ["#d22a44", "#ffb09f", "#4e1b3c"], 0: ["#6e7a9a", "#dfe4f2", "#3c4460"] };
const puntas = (n, r1, r2, giro, irr = 0) => { g.beginPath(); for (let i = 0; i < n * 2; i++) { const u = giro + i * Math.PI / n, r = i % 2 ? r2 : r1 * (1 + irr * Math.sin(i * 7.3)); g[i ? "lineTo" : "moveTo"](Math.cos(u) * r, Math.sin(u) * r) } g.closePath() };
function estallido(x, y, R, b, T) {
  const DU = 1900, a = (T - b.b) / DU; if (a >= 1) return; const n = b.n, [c1, c2, c3] = POPS[n], mal = n < 3, fza = mal ? .8 + (2 - n) * .06 : .74 + n * .07, seg = a * DU / 1000, ent = Math.min(1, seg / .16), sal = a > .82 ? (a - .82) / .18 : 0, reb = ent < 1 ? 1 - Math.pow(1 - ent, 3) : 1 + Math.exp(-seg * 6) * Math.sin(seg * 22) * .16;
  g.save(); g.globalAlpha = 1 - sal; g.translate(x + (mal ? Math.sin(T / 23) * 9 * Math.exp(-seg * 3.2) : 0), y + (mal ? sal * R * .9 : -sal * R * .3)); const k = reb * fza * (mal ? 1 : 1 + sal * .25);
  /* onda y papelitos */
  if (!mal) { g.lineWidth = R * .16 * Math.max(0, 1 - seg * 1.6); if (g.lineWidth > .5) { g.strokeStyle = c2; g.beginPath(); g.ellipse(0, 0, R * (1 + seg * 4.2), R * (.62 + seg * 2.6), 0, 0, 7); g.stroke() }
    const m = n >= 5 ? 34 : 16, cs = n >= 6 ? ["#ff4f9a", "#ffd21f", "#38c172", "#3aa0f0", "#9a5cf0"] : [c1, c2, c3]; for (let i = 0; i < m; i++) { const u = i * 2.4, v = R * (2.1 + (i * 37 % 10) * .17) * (1 - Math.exp(-seg * 3)), px = Math.cos(u) * v * 1.35, py = Math.sin(u) * v * .75 + seg * seg * R * 1.1, z = R * (.07 + (i % 4) * .022); g.save(); g.translate(px, py); g.rotate(u + seg * 7); g.fillStyle = cs[i % cs.length]; if (i % 3) g.fillRect(-z, -z * .5 * Math.abs(Math.cos(seg * 9 + i)), z * 2, z * Math.abs(Math.cos(seg * 9 + i)) + 1); else flor(0, 0, z * 1.5, 5, cs[i % cs.length], "#fff") ; g.restore() } }
  g.scale(k, k); g.rotate(mal ? -.07 - sal * .25 : Math.sin(seg * 5) * .025);
  /* estrella de historieta en dos capas, con puntitos */
  const N = mal ? 11 : 15, gi = mal ? .3 : seg * .35; g.save(); g.scale(1.62, 1); g.lineJoin = "round"; puntas(N, R * 1.24, R * .93, gi, mal ? .16 : .07); g.fillStyle = c3; g.fill(); puntas(N, R * 1.1, R * .82, -gi, mal ? .16 : .07); const de = g.createRadialGradient(0, 0, R * .1, 0, 0, R * 1.1); de.addColorStop(0, c2); de.addColorStop(.62, c1); de.addColorStop(1, c3); g.fillStyle = de; g.fill(); g.clip(); g.fillStyle = "#ffffff30"; for (let i = -5; i <= 5; i++) for (let j = -5; j <= 5; j++) { const px = (i + (j % 2) * .5) * R * .21, py = j * R * .19, d = Math.hypot(px, py) / R; if (d > .5) { g.beginPath(); g.arc(px, py, R * .062 * Math.min(1, d), 0, 7); g.fill() } } g.restore();
  if (mal) { g.strokeStyle = c3; g.lineWidth = R * .035; g.lineCap = "round"; for (const s of [-1, 1]) { g.beginPath(); g.moveTo(s * R * .5, -R * .75); [[.72, -.42], [.55, -.2], [.86, .1], [.7, .42]].forEach(q => g.lineTo(s * q[0] * R * 1.4, q[1] * R)); g.stroke() } }
  /* texto: cada letra entra saltando */
  const ps = b.t.split(" "); let ls = [b.t]; if (b.t.length > 11 && ps.length > 1) { let me = 1e9, c = 1; for (let i = 1; i < ps.length; i++) { const d = Math.abs(ps.slice(0, i).join(" ").length - b.t.length / 2); if (d < me) { me = d; c = i } } ls = [ps.slice(0, c).join(" "), ps.slice(c).join(" ")] }
  let z = R * (ls.length > 1 ? .5 : .66); const fu = q => `900 ${q}px "Arial Black",Arial,Roboto,sans-serif`; g.font = fu(z); z *= Math.min(1, R * 2.75 / Math.max(...ls.map(l => g.measureText(l).width))); g.font = fu(z); g.textAlign = "left"; g.lineJoin = "round"; let q = 0;
  ls.forEach((l, i) => { let px = -g.measureText(l).width / 2; const yy = (i - (ls.length - 1) / 2) * z * 1.06 + z * .34 - (b.k ? R * .08 : 0); for (const ch of l) { const w = g.measureText(ch).width, e = clamp((seg - .06 - q * .018) / .2, 0, 1), sa = mal ? 0 : -Math.abs(Math.sin(seg * 7 - q * .45)) * z * .13 * (1 - a), cae = mal ? Math.max(0, seg - .7) ** 2 * R * .5 * ((q * 13 % 5) / 4) : 0; g.save(); g.translate(px + w / 2, yy + sa + cae); g.rotate(mal ? Math.sin(q * 5.1) * .13 : 0); g.scale(1 + (1 - e) * 1.5, e); g.globalAlpha *= e; g.lineWidth = z * .3; g.strokeStyle = "#2b1230"; g.strokeText(ch, -w / 2, 0); const gt = g.createLinearGradient(0, -z * .75, 0, z * .05); gt.addColorStop(0, "#fff"); gt.addColorStop(.5, mal ? "#ffe3d6" : "#fffbe0"); gt.addColorStop(1, c2); g.fillStyle = gt; g.fillText(ch, -w / 2, 0); g.restore(); px += w; q++ } });
  if (b.k && seg > .22) { let z2 = R * .23; g.font = ARIAL(z2, 700); z2 *= Math.min(1, R * 2.3 / g.measureText(b.k).width); texto(b.k, -(g.font = ARIAL(z2, 700), g.measureText(b.k).width) / 2, ls.length * z * .53 + z2 * 1.15, ARIAL(z2, 700), "#fff", .15) } g.restore();
}
/* los bordes de la pista se encienden del color de cómo salió el verso */
function resplandor(y, h, b, T) { const a = (T - b.b) / 1100; if (a >= 1) return; const c = POPS[b.n][0], f = (1 - a) * (1 - a) * .5, an = Math.min(W * .16, 200); for (const s of [0, 1]) { const q = g.createLinearGradient(s ? W : 0, 0, s ? W - an : an, 0); q.addColorStop(0, c); q.addColorStop(1, c + "00"); g.globalAlpha = f; g.fillStyle = q; g.fillRect(s ? W - an : 0, y, an, h) } g.globalAlpha = 1 }
function clave(x, y, q, z) {      // clave de sol
  g.save(); g.translate(x, y); g.scale(q / 10, q / 10); g.strokeStyle = E0().cl; g.lineWidth = 2.6; g.lineCap = "round"; g.beginPath(); g.moveTo(1, 8); g.bezierCurveTo(-7, 6, -6, -6, 3, -7); g.bezierCurveTo(13, -8, 15, 6, 6, 10); g.bezierCurveTo(-6, 14, -17, 4, -13, -9); g.bezierCurveTo(-9, -22, 9, -28, 8, -42); g.bezierCurveTo(7, -54, -1, -50, -2, -38); g.bezierCurveTo(-2, -20, 7, 12, 7, 24); g.bezierCurveTo(6, 34, -6, 33, -6, 26); g.stroke(); g.beginPath(); g.arc(-4, 26, 3.4, 0, 7); g.fillStyle = E0().cl; g.fill(); if (z) { g.font = ARIAL(15); g.textAlign = "center"; g.fillText("8", 3, z > 0 ? 48 : -56) } g.restore();
}
function draw() {
  if (view !== "sing" || !song || !$("#res").hidden) return; requestAnimationFrame(draw); size(); g.clearRect(0, 0, W, HH); TINTA = E0().ti || "#3a2413"; if (previa && performance.now() >= previa) { previa = 0; send({ c: "play" }) } const t = now(), T = performance.now();
  saltos(t);
  if (on && S.skip) for (const c of song.cuts || []) if (t > c[0] + .15 && t < c[1] - 1 && !c[3]) { c[3] = 1; if (!song.lines.some(l => l.s < c[1] && l.e > c[0])) { seek(c[1]); toast(c[2] === "music_offtopic" ? "Salteo una parte sin música" : "Salteo un aviso") } }
  /* si los dos cantan lo mismo, la letra va una sola vez, abajo de todo */
  if (TOC.on) { pintaToc(t, T); if (S.modo === "tocar") { barra(t, T); return } }
  const amb = TOC.on, top = chica() ? 46 : 64, igual = lanes.length > 1 && lanes[0].lines.length === lanes[1].lines.length && lanes[0].lines.every((l, i) => l === lanes[1].lines[i]), nl = igual ? 1 : lanes.length, ley = amb ? 0 : clamp((HH - top - BAR.al) * (nl > 1 ? .28 : .45), chica() ? 130 : 180, 430), pen = ((HH - top - BAR.al) * (amb ? .42 : 1) - ley * nl) / lanes.length; let y = top; { const E = E0(); g.fillStyle = E.f0; g.fillRect(0, 0, W, top); }
  /* celular acostado con dos: uno al lado del otro, apilados no entran */
  if (lanes.length > 1 && !amb && HH < 560 && W > HH * 1.5) { const w0 = W, n = lanes.length, h = HH - top - BAR.al, le = clamp(h * .45, 130, 430); W = w0 / n; try { lanes.forEach((L, k) => { g.save(); g.beginPath(); g.rect(k * W, 0, W, HH); g.clip(); g.translate(k * W, 0); lane(L, top, h, le, t, T, false); g.restore() }) } finally { W = w0 } g.fillStyle = E0().bo; g.fillRect(W / 2 - 1, top, 2, h); return barra(t, T) }
  lanes.forEach((L, k) => { const h = pen + (!igual || k === lanes.length - 1 ? ley : 0); lane(L, y, h, h > pen + 1 ? ley : 0, t, T, igual); y += h }); barra(t, T);
}
/* responde al apoyar, no al soltar, y no se puede tocar dos veces */
const salta = e => { if (e) e.preventDefault(); const d = saltos.d; if (d == null || saltos.ya > performance.now()) return; saltos.ya = performance.now() + 900; $("#skip").hidden = true; if (d < 0) { toast("Contando los puntos…"); send({ c: "finish" }) } else seek(d) };
$("#skip").onpointerdown = salta; $("#skip").onclick = salta;
/* la canción entera, siempre a la vista: qué partes se cantan, quién las canta y el 39 que te lleva */
const BAR = { al: 50, x0: 78, x1: 0 }, mmss2 = s => `${Math.floor(Math.max(0, s) / 60)}:${String(Math.floor(Math.max(0, s) % 60)).padStart(2, "0")}`;
function bondi(x, y, a, T) {      // colectivito de la línea 39
  const z = a / 30; g.save(); g.translate(x, y + (on ? Math.sin(T / 110) * .5 : 0)); g.scale(z, z); g.lineJoin = "round"; g.lineWidth = 1.6; g.strokeStyle = "#5b4030"; g.fillStyle = "#f7ecd2"; rr(-29, -25, 58, 22, 7); g.fill(); g.fillStyle = "#a9795a"; g.fillRect(-28.5, -12, 57, 6); g.fillStyle = "#d9938c"; g.fillRect(-28.5, -6, 57, 2); rr(-29, -25, 58, 22, 7); g.stroke();
  g.fillStyle = "#d5e8e6"; for (const u of [-24, -13, -2]) { rr(u, -21, 9, 7.5, 2); g.fill(); g.lineWidth = 1; g.stroke() } rr(17, -21, 10, 9, 2.5); g.fill(); g.stroke(); g.fillStyle = "#5b4030"; rr(8.5, -22.5, 8, 8, 2); g.fill(); g.fillStyle = "#f8e6a8"; g.textAlign = "center"; g.font = ARIAL(6.6); g.fillText("39", 12.5, -16.2); g.fillStyle = "#f8e6a8"; g.beginPath(); g.arc(27.5, -8.5, 1.7, 0, 7); g.fill();
  for (const u of [-16, 16]) { g.fillStyle = "#5b4030"; g.beginPath(); g.arc(u, -3, 4.6, 0, 7); g.fill(); g.fillStyle = "#e6dcc8"; g.beginPath(); g.arc(u, -3, 2, 0, 7); g.fill(); g.fillStyle = "#5b4030"; g.beginPath(); g.arc(u + Math.cos(T / 160) * 1.2, -3 + Math.sin(T / 160) * 1.2, .6, 0, 7); g.fill() } g.restore();
}
function barra(t, T) {
  const E = E0(), ch = chica(), y = HH - BAR.al, x0 = BAR.x0 = ch ? 48 : 78, x1 = BAR.x1 = W - x0, A = x1 - x0, X = s => x0 + clamp(s / song.dur, 0, 1) * A, yc = y + 31, al = 12, duo = song.lines.some(l => l.who);
  g.fillStyle = E.pa; g.fillRect(0, y, W, BAR.al); g.fillStyle = E.bo; g.fillRect(0, y, W, 1.5); g.fillStyle = E.le; g.font = ARIAL(ch ? 13 : 17, 600); g.textAlign = "center"; g.fillText(mmss2(t), x0 / 2, yc + 6); g.fillText(mmss2(song.dur), W - x0 / 2, yc + 6);
  g.fillStyle = E.li; rr(x0, yc - al / 2, A, al, al / 2); g.fill(); if (!barra.k || barra.de !== song.lines || barra.w !== W) { barra.de = song.lines; barra.w = W; const k = barra.k = []; for (const l of song.lines) { const u = k[k.length - 1]; if (u && u[2] === (l.who || 0) && l.s - u[1] < 2.2) u[1] = Math.max(u[1], l.e); else k.push([l.s, l.e, l.who || 0]) } }
  let ult = -1; for (const [a, b, w] of barra.k) { const xa = X(a), xb = Math.max(xa + 3, X(b)), k = w ? jug.findIndex(j => j.who === w) : -1, cs = k >= 0 ? [cj(k)] : jug.length > 1 ? jug.map((_, i) => cj(i)) : [E.osc ? "#b9cf9b" : E.or]; g.save(); rr(xa, yc - al / 2, xb - xa, al, al / 2); g.clip(); cs.forEach((c, i) => { g.fillStyle = c; g.fillRect(xa, yc - al / 2 + i * al / cs.length, xb - xa, al / cs.length + .5) }); if (t > a) { g.fillStyle = "#5b403030"; g.fillRect(xa, yc - al / 2, X(Math.min(t, b)) - xa, al) } g.restore(); g.lineWidth = 1; g.strokeStyle = "#5b403055"; rr(xa, yc - al / 2, xb - xa, al, al / 2); g.stroke(); if (duo && k >= 0 && k !== ult && xb - xa > 14) { g.fillStyle = cj(k); g.beginPath(); g.arc((xa + xb) / 2, y + 13, 9, 0, 7); g.fill(); g.textAlign = "center"; g.font = ARIAL(12, 700); g.fillStyle = "#fff"; g.fillText((pj(k).name || "?").trim().charAt(0).toUpperCase(), (xa + xb) / 2, y + 17.300) } ult = k }
  bondi(X(t), yc + 5, ch ? 24 : 30, T);
}
/* partes sin letra: botón para saltarlas, o solas si está pedido */
function saltos(t) {
  const b = $("#skip"); if (TOC.on) { b.hidden = true; saltos.d = null; return } const q = huecos.find(x => t >= x[0] - .2 && t < x[1] - 5), ya = song.ult && t > song.ult + .6; let d = null, tx = "";
  if (q) { d = q[1] - 3.5; tx = `Saltar ${Math.round(q[1] - t)} s de música` } else if (ya && lyr.length) { d = -1; tx = "Ver mi puntaje" }
  saltos.d = d; const ver = d != null && $("#pause").hidden && !(saltos.ya > performance.now()); if (b.hidden === ver) b.hidden = !ver; if (!ver) return; if (!b.firstChild) b.append(h("span"), h("i")); const [a, z] = b.children, em = d < 0 ? "🏁" : "⏩"; if (a.textContent !== tx) a.textContent = tx; if (z.textContent !== em) z.textContent = em;
  if (on && S.saltar && q && t > q[0] + .8 && q.ya !== 1) { q.ya = 1; seek(d); toast("Salto directo a la parte que se canta ⏩") }
}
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
/* tu voz es un gusanito de un solo cuerpo: el degradé cuenta cómo te fue, de verde (justo) a rojizo (lejos) */
const BIENC = "#85c56b", MALC = "#e0796c", NEUTRO = "#b9d18f";
function gusano(L, p, i, cx, voz, act, y0, y1, Y, nh, t, T) {
  const G = L.gu || (L.gu = { v: 0, q: 0 }), r = clamp(nh * .32, 8, 17), largo = r * 15, dt = Math.min(.05, (T - (G.T || T)) / 1000); G.T = T;
  const meta = voz ? clamp(Y(voz[5]), y0 + r, y1 - r) : G.y == null ? (y0 + y1) / 2 : G.y; if (G.y == null) G.y = meta; G.y += (meta - G.y) * (1 - Math.exp(-dt * 24)); G.v += ((voz ? 1 : 0) - G.v) * (1 - Math.exp(-dt * 14));
  const notaQ = voz && act && voz[4] != null ? voz[7] * 2 - 1 : 0; G.q += (notaQ - G.q) * (1 - Math.exp(-dt * 12)); G.on = (G.on || 0) + ((voz && act && voz[4] != null ? 1 : 0) - (G.on || 0)) * (1 - Math.exp(-dt * 8));
  const n = 26, d = largo / n; if (G.p !== i || !G.h) { G.p = i; G.h = Array.from({ length: n + 1 }, (_, j) => [cx - j * d, G.y, 0, 0]) } G.h[0] = [cx, G.y, G.q, G.on];
  G.c = (G.c || 0) + dt; const corre = G.c > .035; if (corre) G.c = 0;
  for (let j = 1; j <= n; j++) { const a = G.h[j - 1], b = G.h[j]; b[1] += (a[1] - b[1]) * (1 - Math.exp(-dt * 8)); const dx = Math.min(-d * .3, b[0] - a[0]), dy = b[1] - a[1], m = Math.hypot(dx, dy) || 1; b[0] = a[0] + dx / m * d; b[1] = a[1] + dy / m * d } if (corre) for (let j = n; j >= 1; j--) { G.h[j][2] = G.h[j - 1][2]; G.h[j][3] = G.h[j - 1][3] }
  /* cuerpo: una cinta ondulada continua, más fina hacia la cola */
  const pt = G.h.map((a, j) => [a[0], a[1] + Math.sin(j * .5 - T / 170) * r * .42 * Math.min(1, j / 6), a[2], a[3]]), izq = [], der = []; pt.forEach((a, j) => { const u = pt[Math.max(0, j - 1)], w = pt[Math.min(n, j + 1)], dx = w[0] - u[0], dy = w[1] - u[1], m = Math.hypot(dx, dy) || 1, an = r * (j > n * .55 ? 1 - .82 * (j - n * .55) / (n * .45) : 1); izq.push([a[0] - dy / m * an, a[1] + dx / m * an]); der.push([a[0] + dy / m * an, a[1] - dx / m * an]) });
  const curva = l => { for (let j = 1; j < l.length - 1; j++) g.quadraticCurveTo(l[j][0], l[j][1], (l[j][0] + l[j + 1][0]) / 2, (l[j][1] + l[j + 1][1]) / 2); g.lineTo(...l[l.length - 1]) }, forma = () => { g.beginPath(); g.moveTo(...izq[0]); curva(izq); const c = pt[n]; g.quadraticCurveTo(c[0] - r * .3, c[1], ...der[n]); curva([...der].reverse()); g.closePath() };
  const co = (q, o) => mezclaRGB(NEUTRO, tono((q + 1) / 2), clamp(o || 0, 0, 1)), x9 = pt[n][0], gr = g.createLinearGradient(pt[0][0], 0, Math.min(x9, pt[0][0] - 1), 0); for (let j = 0; j <= n; j += 2) gr.addColorStop(j / n, co(pt[j][2], pt[j][3]));
  g.save(); g.lineJoin = "round"; g.shadowColor = "#5a452f38"; g.shadowBlur = 8; g.shadowOffsetY = 3; forma(); g.fillStyle = gr; g.fill(); g.shadowColor = "transparent"; g.lineWidth = 1.6; g.strokeStyle = TINTA; g.stroke(); g.beginPath(); g.moveTo(pt[1][0], pt[1][1] - r * .45); for (let j = 2; j < n * .7; j++) g.lineTo(pt[j][0], pt[j][1] - r * .45); g.strokeStyle = "#ffffff66"; g.lineWidth = r * .22; g.lineCap = "round"; g.stroke(); g.restore();
  /* cabeza tierna: ojazos, cachetes y boquita que canta */
  const [hx, hy] = pt[0], R = r * 1.42, q = G.q, quien = act && act.n.who ? jug.findIndex(j => j.who === act.n.who) : L.ks[0], pf = pj(quien < 0 ? L.ks[0] : quien); g.save(); g.translate(hx, hy); g.rotate(Math.sin(T / 560) * .05); g.beginPath(); g.ellipse(0, 0, R * 1.06, R, 0, 0, 7); g.fillStyle = co(q, G.on); g.fill(); g.lineWidth = 1.8; g.strokeStyle = TINTA; g.stroke(); g.fillStyle = "#ffffff60"; g.beginPath(); g.ellipse(-R * .35, -R * .6, R * .32, R * .15, -.5, 0, 7); g.fill(); gorro(pf.gorro || "antenas", R, pf.color, T);
  g.lineCap = "round"; const feliz = q > .75 && G.v > .4, mal = q < -.6, gu = T % 4100 < 140, bo = "#5b4030"; for (const s of [-1, 1]) { const x = s * R * .44; g.fillStyle = "#efa3ae99"; g.beginPath(); g.ellipse(s * R * .74, R * .3, R * .2, R * .13, 0, 0, 7); g.fill(); g.strokeStyle = bo; g.lineWidth = R * .11; if (feliz || gu) { g.beginPath(); g.arc(x, feliz ? R * .08 : -R * .12, R * .2, feliz ? Math.PI : .2, feliz ? 0 : Math.PI - .2); g.stroke() } else { g.fillStyle = bo; g.beginPath(); g.ellipse(x, -R * .04, R * .23, R * .31, 0, 0, 7); g.fill(); g.fillStyle = "#fff"; g.beginPath(); g.arc(x + R * .08, -R * .16, R * .1, 0, 7); g.arc(x - R * .08, R * .1, R * .05, 0, 7); g.fill(); if (mal) { g.beginPath(); g.moveTo(x - s * R * .2, -R * .52); g.lineTo(x + s * R * .2, -R * .42); g.stroke() } } }
  g.lineWidth = R * .08; g.strokeStyle = bo; g.beginPath(); if (G.v > .2) { g.ellipse(0, R * .42, R * .13, R * (.07 + .15 * G.v * (.85 + .15 * Math.sin(T / 130))), 0, 0, 7); g.fillStyle = "#c9788a"; g.fill() } else { g.arc(-R * .1, R * .3, R * .1, 0, Math.PI); g.moveTo(R * .2, R * .3); g.arc(R * .1, R * .3, R * .1, 0, Math.PI) } g.stroke(); g.restore();
  if (act && voz && voz[4] != null && Math.abs(err[L.i]) > .5 && voz[6] !== VERDE) { const s = err[L.i] > 0 ? 1 : -1, a = hy + s * (R * (s < 0 ? 1.9 : 1.2) + 9 + Math.sin(T / 260) * 3); g.fillStyle = MALC; g.strokeStyle = TINTA; g.lineWidth = 1.6; g.lineJoin = "round"; g.beginPath(); g.moveTo(hx - r * .7, a); g.lineTo(hx + r * .7, a); g.lineTo(hx, a + s * r * .8); g.closePath(); g.fill(); g.stroke() }
}
/* ficha del cantante: quién es, cuánto lleva, cómo viene y cuánto le falta para aprobar */
function ficha(k, xr, y, w, a, viva, E, T) {
  const p = pj(k), c = cj(k), z = a / 100, x = xr - w, pasa = ((song.metas || [])[k] || {}).pasa || (S.niveles[S.level] || {}).pasa || 5000, e = est[k] || { n: 0, s: 0 }, pt = shown[k] || 0, f = clamp(pt / pasa, 0, 1), chicaF = w < 300 * z, r = 33 * z, ax = x + 14 * z + r, ay = y + a / 2 - (chicaF ? 0 : 7 * z);
  g.save(); if (!viva) g.globalAlpha = .62; g.shadowColor = "#5a452f40"; g.shadowBlur = 12 * z; g.shadowOffsetY = 3; g.fillStyle = E.pa; rr(x, y, w, a, 22 * z); g.fill(); g.shadowColor = "transparent"; g.fillStyle = c + "44"; g.fill(); g.lineWidth = 2.5; g.strokeStyle = c; g.stroke(); g.save(); rr(x, y, w, a, 22 * z); g.clip(); flor(xr - 6 * z, y + 6 * z, 17 * z, 5, c, "#fffaf0", T / 9000); flor(xr - 34 * z, y + 2 * z, 10 * z, 5, "#fffaf0", "#f3d58a", -T / 9000); g.restore();
  g.lineWidth = 6 * z; g.lineCap = "round"; g.strokeStyle = E.li; g.beginPath(); g.arc(ax, ay, r, 0, 7); g.stroke(); g.fillStyle = "#fffdf6"; g.beginPath(); g.arc(ax, ay, r - 3 * z, 0, 7); g.fill(); if (f > .005) { g.strokeStyle = c; g.beginPath(); g.arc(ax, ay, r, -Math.PI / 2, -Math.PI / 2 + f * 6.283); g.stroke(); g.lineWidth = 1.5; g.strokeStyle = E.le + "55"; g.beginPath(); g.arc(ax, ay, r + 3.5 * z, -Math.PI / 2, -Math.PI / 2 + f * 6.283); g.stroke() }
  const le = E.osc ? E.le : "#f6ecca", tx = (s, x, y, f, al = "left", an) => { g.font = f; g.textAlign = al; let q = s; if (an && g.measureText(q).width > an) { while (q.length > 1 && g.measureText(q + "…").width > an) q = q.slice(0, -1); q += "…" } g.fillText(q, x, y) }; g.fillStyle = le; if (AVA.con(p)) { const im = AVA.img(p, viva ? undefined : "normal"); if (im.complete && im.naturalWidth) { g.save(); g.beginPath(); g.arc(ax, ay, r - 3 * z, 0, 7); g.clip(); g.drawImage(im, ax - r + 3 * z, ay - r + 3 * z, 2 * r - 6 * z, 2 * r - 6 * z); g.restore() } } else tx(p.icon, ax, ay + 12 * z, ARIAL(34 * z, 400), "center");
  const x2 = ax + r + 13 * z, n = Math.round(pt).toLocaleString("es-AR"), zp = chicaF ? 27 * z : 42 * z; g.font = POP(zp); const wp = Math.max(g.measureText("0.000").width, g.measureText(n).width);
  if (chicaF) { tx(p.name, x2, y + 38 * z, ARIAL(18 * z), "left", xr - x2 - 12 * z); tx(n, x2, y + 70 * z, POP(zp)); g.restore(); return }
  tx(n, xr - 16 * z, y + 48 * z, POP(zp), "right"); const lib = xr - 28 * z - wp - x2; tx(p.name, x2, y + 31 * z, ARIAL(23 * z), "left", lib); g.globalAlpha *= .85; tx(p.lema || `Nivel ${level(p.xp || 0)[0]}`, x2, y + 50 * z, ARIAL(14 * z, 400), "left", lib); g.globalAlpha = viva ? 1 : .62;
  const ba = x2, bw = xr - 16 * z - ba, by = y + a - 16 * z; g.fillStyle = E.li; rr(ba, by, bw, 7 * z, 4); g.fill(); if (f > .01) { g.fillStyle = f >= 1 ? VERDE : c; rr(ba, by, bw * f, 7 * z, 4); g.fill(); g.lineWidth = 1; g.strokeStyle = E.le + "44"; g.stroke() }
  g.fillStyle = le; const fz = ARIAL(14 * z, 600), yy = y + a - 23 * z; tx(e.n ? `${song.nopitch ? "Ritmo" : bw > 215 * z ? "Afinación" : "Afin."} ${Math.round(e.s / e.n * 100)} %` : (S.niveles[S.level] || {}).nombre || "", ba, yy, fz); tx(combo[k] > 1 && bw > 215 * z ? `✿ racha ${combo[k]}` : "", ba + bw * .5, yy, fz, "center"); tx(f >= 1 ? "¡Aprobado!" : `faltan ${Math.ceil(pasa - pt).toLocaleString("es-AR")}`, ba + bw, yy, fz, "right"); g.restore();
}
/* más difícil, rectángulo más finito: hay que apuntar mejor */
const GROSOR = { calentar: 1.3, facil: 1.15, normal: 1, dificil: .84, experto: .7 };
/* color de una barra: por cantar, el de siempre; lo cantado queda pintado momento a momento de rojo a verde; lo que se dejó pasar, apagado */
function pintura(k, x, w, base, t) {
  let m = 0; for (const n of k.ns) m += n.ca ? n.ca.length : 0; const past = k.e < t, off = mezcla(base, "#a9a39a", .62); if (!m) { if (!past) return base; const gr = Math.max(...k.ns.map(n => n.gr == null ? -1 : n.gr)); return gr < 0 || k.n.p != null && !gr ? off : tono(gr / 4) }
  if (past && k.gm === m && k.gx === x) return k.gp; const pt = [], dt = Math.max(.001, k.e - k.s); for (const n of k.ns) for (const c of n.ca || []) { const u = clamp((c[0] - k.s) / dt, 0, 1), a = pt[pt.length - 1]; if (a && (u - a[0]) * w < 5) { a[1] += c[1]; a[2]++; a[3] = c[0]; continue } pt.push([u, c[1], 1, c[0], c[0]]) }
  const gr = g.createLinearGradient(x, 0, x + w, 0); if (pt[0][0] * w > 7) { gr.addColorStop(0, off); gr.addColorStop(pt[0][0], off) } pt.forEach((a, i) => { const co = tono(a[1] / a[2]), b = pt[i + 1]; if (!i && pt[0][0] * w <= 7) gr.addColorStop(0, co); gr.addColorStop(a[0], co); if (b && b[4] - a[3] > .13) { gr.addColorStop(a[0], off); gr.addColorStop(b[0], off) } });
  const z = pt[pt.length - 1], co = tono(z[1] / z[2]); if (past && (1 - z[0]) * dt < .18) gr.addColorStop(1, co); else { const f = Math.min(1, z[0] + 6 / w); gr.addColorStop(f, co); gr.addColorStop(f, past ? off : base) } if (past) { k.gm = m; k.gx = x; k.gp = gr } return gr;
}
function lane(L, y, H, ley, t, T, junta) {
  t += song.av || 0;      // la palabra empieza antes que su nota (la consonante no tiene altura): gráfico, gusanito y letra van con la palabra
  const E = E0(), CE = E.ce || "#1279bd", CB = E.noche ? "#062b45" : "#0a3c63", ch = chica(), Hp = H - ley, pie = ch ? 8 : 16, zf = clamp(Hp * .25 / 100, ch ? .56 : .6, 1), af = 100 * zf, cab = af + 14, q = (Hp - pie - cab) / (L.hi - L.lo), Y = m => y + Hp - pie - (paso(m + L.oct) - L.lo) * q, nh = clamp(q * 2.1 * (GROSOR[S.level] || 1), ch ? 15 : 22, ch ? 42 : 66), x0 = ch ? 46 : 112, x1 = W - (ch ? 12 : 46);
  const alto = ley || clamp((HH - 64 - BAR.al) * .26, 170, 360), AT = Math.min(W - (ch ? lanes.length > 1 ? 84 : 28 : 290), 1500), pg = pantallas(L, x0, x1, alto, AT, LETRA[pj(L.ks[0]).letra] || 1), i = cual(pg, t), p = pg[i];
  if (L.i0 !== i) { L.sube = i === L.i0 + 1; L.i0 = i; L.tc = L.re ? -1e9 : T } if (L.re) { L.re = false; L.pone = [cual(L.bl || [], t), -1]; if (L.bl && L.bl.length) { const q = L.pone[0] < 0 ? L.bl.length - 1 : L.pone[0]; const o = L.bl[q + 1] ? q + 1 : q - 1; L.pone = q % 2 ? [o, q] : [q, o]; L.tm0 = L.tm1 = -1e9 } }      /* al girar o agrandar, la letra no se va */ const pasoP = blando(clamp((T - L.tc) / 800, 0, 1));
  const fo = g.createLinearGradient(0, y, 0, y + Hp); fo.addColorStop(0, E.f0); fo.addColorStop(1, E.f1); g.fillStyle = fo; g.fillRect(0, y, W, Hp); g.save(); g.beginPath(); g.rect(0, y, W, H); g.clip();
  /* pentagrama: Mi4 Sol4 Si4 Re5 Fa5 */
  const yp = s => y + Hp - pie - (s - L.lo) * q; g.lineWidth = ch ? 1.2 : 2; g.strokeStyle = E.pe; g.beginPath(); for (const s of [37, 39, 41, 43, 45]) { g.moveTo(0, yp(s)); g.lineTo(W, yp(s)) } g.stroke(); clave(ch ? 20 : 50, yp(39), q * 1.02, L.oct);
  if (ley) { const b = y + Hp; g.fillStyle = E.ma; g.fillRect(0, b, W, ley); g.fillStyle = E.pa; rr(6, b + 6, W - 12, ley - 12, 16); g.fill(); g.strokeStyle = E.bo; g.lineWidth = 1.5; g.stroke() }
  const c = p ? p.c : [], act = c.find(k => k.s <= t && k.e >= t && k.n.t !== "f"), an = act && (act.ns.find(n => n.s <= t && n.e >= t) || act.n), lr = trace[L.i][trace[L.i].length - 1], voz = lr && t - lr[1] < .45 && lr[5] > 0 ? lr : null, cx = p ? donde(p, t) : 0;
  const col = n => { const k = n.who ? jug.findIndex(j => j.who === n.who) : -1; return n.p == null || n.t === "f" ? n.h || song.nopitch ? E.lar : E.mu : n.t === "g" || n.t === "rg" ? "#f8d765" : L.ks.length > 1 && k >= 0 ? cj(k) : E.no }, nombres = [];
  if (p) for (const k of c) {
    const n = k.n, x = k.x + 1, w = Math.max(6, k.w - 3), sin = n.p == null || n.t === "f"; if (sin && !song.nopitch && !n.h) continue; const rap = sin, yy = rap ? y + cab + (Hp - cab) * .52 - nh * .5 : Y(n.p) - nh / 2, hh = nh, cur = k === act, gold = n.t === "g" || n.t === "rg", past = k.e < t, rad = Math.min(hh * .5, w / 2); g.globalAlpha = pasoP;
    if (!sin) { const s = paso(n.p + L.oct); g.strokeStyle = E.pe; g.lineWidth = 1.5; g.beginPath(); for (let a = 35; a > s - .3; a -= 2) { g.moveTo(x - 6, yp(a)); g.lineTo(x + w + 6, yp(a)) } for (let a = 47; a < s + .3; a += 2) { g.moveTo(x - 6, yp(a)); g.lineTo(x + w + 6, yp(a)) } g.stroke() }
    /* si la nota se mueve en el disco, la barra se dobla igual; si se mantiene, un solo rectángulo */
    const cu = !sin && w > hh * 1.1 && k.ns.some(m => m.cv), pin = pintura(k, x, w, col(n), t); let alto1 = yy;
    if (cu) {
      const pts = [], f = w / Math.max(.001, k.e - k.s), ho = hh * .84, r2 = ho / 2; for (const m of k.ns) { const e = Math.min(m.e, k.e), v = m.cv || [0, 0]; v.forEach((d, i) => { const X = x + (m.s + (e - m.s) * i / (v.length - 1) - k.s) * f; pts.push([clamp(X, x + r2, x + w - r2), Y(n.p + d * (m.cv ? 1 : 0))]) }) } alto1 = Math.min(...pts.map(q => q[1])) - r2;
      const via = () => { g.beginPath(); g.moveTo(...pts[0]); for (let i = 1; i < pts.length - 1; i++) g.quadraticCurveTo(pts[i][0], pts[i][1], (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2); g.lineTo(...pts[pts.length - 1]) }; g.save(); g.lineCap = g.lineJoin = "round"; via(); if (cur) { g.lineWidth = ho + 8; g.strokeStyle = TINTA; g.stroke(); g.lineWidth = ho + 6; g.strokeStyle = "#fffaf0"; g.stroke() } g.lineWidth = ho + 2; g.strokeStyle = TINTA; g.stroke(); g.lineWidth = ho - 1; g.strokeStyle = pin; g.stroke(); g.translate(0, -ho * .28); via(); g.lineWidth = ho * .14; g.strokeStyle = "#ffffff66"; g.stroke(); g.restore();
    } else {
      g.fillStyle = "#5a452f22"; rr(x + 1, yy + 3, w, hh, rad); g.fill(); rr(x, yy, w, hh, rad); g.fillStyle = pin; g.fill(); if (w > hh * .7) { g.fillStyle = "#ffffff66"; rr(x + hh * .25, yy + hh * .13, w - hh * .5, hh * .16, hh * .08); g.fill() }
      if (gold && !past) { g.save(); rr(x, yy, w, hh, rad); g.clip(); g.fillStyle = "#fff9"; const u = (T / 12 + x) % 320; g.beginPath(); g.moveTo(x + u, yy); g.lineTo(x + u + 22, yy); g.lineTo(x + u + 4, yy + hh); g.lineTo(x + u - 18, yy + hh); g.fill(); g.restore() }
      rr(x, yy, w, hh, rad); g.lineWidth = cur ? 3 : 1.5; g.strokeStyle = cur ? "#fffaf0" : TINTA; g.stroke(); if (cur) { g.lineWidth = 1; g.strokeStyle = TINTA; rr(x - 2, yy - 2, w + 4, hh + 4, rad + 2); g.stroke() }
    }
    /* cada barra dice su nota; si arriba no entra, va abajo */
    if (!sin) { const nm = nota12(n.p) + (gold ? " ★" : ""); let z = ch ? 11 : 15; g.font = ARIAL(z); let lw = g.measureText(nm).width; if (lw > w + 12) { z = Math.max(10, z * (w + 12) / lw); g.font = ARIAL(z); lw = g.measureText(nm).width } const lx = x + w / 2 - lw / 2, choca = yb => nombres.some(q => lx < q[1] + 3 && lx + lw > q[0] - 3 && Math.abs(yb - q[2]) < z); let yb = alto1 - 6; if (choca(yb)) { const ab = yy + hh + z + 1; if (!choca(ab) && ab < y + Hp) yb = ab } nombres.push([lx, lx + lw, yb]); g.textAlign = "left"; g.fillStyle = E.tn || E.tx; g.fillText(nm, lx, yb) } g.globalAlpha = 1;
  }
  /* la letra: dos bloques quietos. Se canta uno mientras el otro ya muestra lo que viene */
  if (ley && L.bl && L.bl.length) {
    const tl = t, pg = L.bl, i = Math.max(0, cual(L.bl, tl) < 0 ? pg.length - 1 : cual(L.bl, tl));
    const b = y + Hp, mit = (ley - 26) / 2, fila = mit / (L.nr || 2); L.pone = L.pone || [-1, -1];
    for (const m of [0, 1]) { const quiere = i % 2 === m ? i : pg[i + 1] ? i + 1 : i - 1; if (L.pone[m] !== quiere) { L.pone[m] = quiere; L["tm" + m] = T + (i % 2 === m ? 0 : 350) } }
    const yb0 = b + 13 + (i % 2) * mit, tf = performance.now(); L.fy = L.fy == null || L.fk !== H ? yb0 : L.fy + (yb0 - L.fy) * (1 - Math.exp((L.ft - tf) / 140)); L.ft = tf; L.fk = H; const TP = { estribillo: E.noche ? "#7a2f5a99" : "#f9c4d6cc", puente: E.noche ? "#4b3a8a99" : "#d9cbf7cc", pre: E.noche ? "#7a552a88" : "#fbdcb4cc" }; g.fillStyle = TP[pg[i].pt] || (E.noche ? E.cu : E.cu + "aa"); rr(14, L.fy - 1, W - 28, mit - 1, 14); g.fill();
    for (const m of [0, 1]) {
      const o = pg[L.pone[m]]; if (!o) continue; const af = blando(clamp((T - L["tm" + m]) / 650, 0, 1)), va = L.pone[m] === i, y0 = b + 13 + m * mit + (mit - o.r.length * fila) / 2;
      /* qué parte de la canción es */
      if (o.no) { const kc = { estribillo: "#d2467f", puente: "#7a5ac8", pre: "#c9792a", intro: "#6f7f8f", final: "#6f7f8f" }[o.pt] || (E.noche ? "#6fae5c" : "#5f8a45"), yc = b + 13 + m * mit + mit / 2; g.globalAlpha = af * (va ? 1 : .6); if (ch) { g.fillStyle = kc; rr(8, yc - mit * .36, 5, mit * .72, 2.5); g.fill() } else { g.font = ARIAL(12.5, 700); const w = Math.min(124, g.measureText(o.no).width + 20); g.fillStyle = kc; rr(24, yc - 13, w, 26, 13); g.fill(); g.textAlign = "center"; g.fillStyle = "#fff"; g.fillText(o.no, 24 + w / 2, yc + 4.5) } }
      o.r.forEach((q, j) => { const yy = y0 + fila * (j + .5) + q.f * .35, an = q.an * q.f, xl = W / 2 - an / 2, lleno = pintado(q, tl) * q.f, dq = deQuien(q.l); g.globalAlpha = af * (va ? 1 : .82); g.textAlign = "left"; g.font = ARIAL(q.f, 600);
        g.fillStyle = E.le; g.fillText(q.tx, xl, yy);
        if (lleno > 0) { g.save(); g.beginPath(); g.rect(xl - 4, yy - q.f, lleno + (lleno >= an - .5 ? 8 : 4), q.f * 1.4); g.clip(); g.lineJoin = "round"; g.lineWidth = Math.max(1.3, q.f * .05); g.strokeStyle = CB; g.strokeText(q.tx, xl, yy); g.fillStyle = CE; g.fillText(q.tx, xl, yy); g.restore() }
        if (dq >= 0) { const z = q.f * 1.2; g.fillStyle = cj(dq); rr(xl - 13 - z, yy - q.f * .95, z, z, q.f * .4); g.fill(); g.textAlign = "center"; g.font = ARIAL(q.f * .8, 700); g.fillStyle = "#fff"; g.fillText((pj(dq).name || "?").trim().charAt(0).toUpperCase(), xl - 13 - z / 2, yy - q.f * .06) } }); g.globalAlpha = 1;
    }
    /* un ramo que se abre o se cierra según cómo venís cantando */
    if (!ch) { const G = L.gu || {}, q = G.on > .3 ? G.q : 0; L.ramo = L.ramo == null ? 0 : L.ramo + ((G.on > .3 ? q : L.ramo * .2) - L.ramo) * .035; const v = L.ramo, xb = W - 74, yb = b + ley - 12, al = Math.min(ley * .5, 104); [[-34, .66, "#f59ab8"], [30, .74, "#b79af0"], [-2, 1, "#ffc94d"]].forEach(([dx, h, co], i) => { const fx = xb + dx + Math.sin(T / 700 + i * 2) * 4 + (v < 0 ? dx * -v * .5 : 0), fy = yb - al * h * (.72 + .28 * v), r = al * .2 * (.8 + .5 * v); g.strokeStyle = v < -.3 ? "#9a9068" : "#6f9a4c"; g.lineWidth = 3.5; g.lineCap = "round"; g.beginPath(); g.moveTo(xb + dx * .25, yb); g.quadraticCurveTo(xb + dx * .4, yb - al * h * .5, fx, fy); g.stroke(); flor(fx, fy, r, 7, v < 0 ? mezcla(co, "#a89c8c", Math.min(1, -v)) : co, "#fff6d8", T / 2600 + i) }) }
  }
  if (p) gusano(L, p, i, cx, voz, act, y + cab, y + Hp, Y, nh, t, T);
  for (const s of sparks) if (s.i === L.i && s.m) { const a = Math.min(1, (T - s.b) / 900); g.globalAlpha = (1 - a) * .8; flor(cx + s.vx * a, Y(s.m) + s.vy * a + 40 * a * a, 7 * (1 - a) + 2, 5, s.c, "#fff", a * 2) } g.globalAlpha = 1;
  for (const s of stick) if (s.L === L && p) { const k = c.find(k => k.ns.includes(s.n)), a = (T - s.b) / 1100; if (!k || a > 1) continue; const seg = a * 1.1, en = Math.min(1, seg / .13), es = (1 + (1 - en) * 1.1) * (1 + Math.exp(-seg * 7) * Math.sin(seg * 26) * .2), mal = s.g < 2, z = (ch ? 20 : 31) + s.g * 2.5; g.save(); g.globalAlpha = a > .7 ? (1 - a) / .3 : en; g.translate(clamp(k.x + k.w / 2, 90, W - 100) + (mal ? Math.sin(T / 21) * 5 * Math.exp(-seg * 4) : 0), clamp(Y(s.n.p) - nh * 1.35 - (mal ? -seg * 14 : seg * 34), y + cab + 18, y + Hp)); g.rotate(s.a); g.scale(es, es); g.textAlign = "center"; g.font = `900 ${z}px "Arial Black",Arial,Roboto,sans-serif`; g.lineJoin = "round"; g.strokeStyle = "#2b1230"; g.lineWidth = z * .34; g.strokeText(s.w, 0, 0); g.strokeStyle = "#fff"; g.lineWidth = z * .14; g.strokeText(s.w, 0, 0); g.fillStyle = s.c; g.fillText(s.w, 0, 0); g.restore() }
  /* cuenta regresiva: 3, 2, 1 antes de entrar */
  if (p) { const falta = p.s - t, libre = i ? p.s - pg[i - 1].e : 99; if (falta > 0 && libre >= 3.2) { const m = y + cab + (Hp - cab) / 2; if (falta <= 3) { const n = Math.ceil(falta), u = n - falta, z = Math.min(Hp * .17, 62) * (1.12 - u * .12); g.globalAlpha = u > .75 ? (1 - u) * 4 : Math.min(1, u * 6 + .2); flor(W / 2, m, z * 1.25, 8, "#fbdfe3", "#f8e6a8", u * .2); g.textAlign = "center"; texto(String(n), W / 2, m + z * .34, POP(z), "#a3556c", 0); g.globalAlpha = 1 } else { const z = ch ? 15 : 22, s = `Entrás en ${Math.ceil(falta)}`; g.font = POP(z); const w = g.measureText(s).width + z * 1.6, yy = y + cab * .5; g.fillStyle = E.pa; rr(W / 2 - w / 2, yy - z, w, z * 2, z); g.fill(); g.lineWidth = 1.5; g.strokeStyle = E.bo; g.stroke(); g.textAlign = "center"; g.fillStyle = E.le; g.fillText(s, W / 2, yy + z * .36) } } }
  /* tablero: nota que va y nota que hacés */
  const obj = act && an.p != null ? an : (c.find(k => k.n.s > t && k.n.p != null && k.n.t !== "f") || (pg[i + 1] ? pg[i + 1].c.find(k => k.n.p != null) : null) || {}).n, ob = obj || null, z = clamp(zf, .6, 1), caja = (x, tit, val, c, sub) => { const w = 132 * z, a = 58 * z; const os = E.noche && /^#(fffaf0|efe6d2)$/.test(c); g.fillStyle = os ? E.pa : c; rr(x, y + 10, w, a, 16 * z); g.fill(); g.lineWidth = 1.5; g.strokeStyle = os ? E.bo : TINTA; g.stroke(); g.textAlign = "left"; g.fillStyle = os ? E.le : "#4a3222"; g.font = ARIAL(12 * z, 600); g.fillText(tit, x + 11 * z, y + 10 + 23 * z); if (sub) g.fillText(sub, x + 11 * z, y + 10 + 43 * z); g.textAlign = "right"; g.font = ARIAL(29 * z); g.fillText(val, x + w - 10 * z, y + 10 + 40 * z) };
  const xb = ch ? 12 : 22, dor = ob && (ob.t === "g" || ob.t === "rg"); caja(xb, act && act.n.p == null ? "RITMO" : act ? "CANTÁ" : "VIENE", act && act.n.p == null ? "♪" : ob ? nota12(ob.p) : "–", dor ? "#f8e6a8" : "#fffaf0", dor ? "×2" : ""); if (!ch || W > 560) caja(xb + 142 * z, "HACÉS", voz ? nota12(voz[5]) : "–", voz ? voz[6] : "#efe6d2", voz && act && voz[4] != null && voz[6] !== VERDE ? (err[L.i] > 0 ? "▼ bajá" : "▲ subí") : voz && voz[6] === VERDE && act && an.p != null && nota12(voz[5]) === nota12(an.p) ? "¡ahí!" : "");
  let xr = W - 14; const nk = L.ks.length, hueco = W - 28 - (xb + 284 * z) - (ch ? -140 * z : 0); [...L.ks].reverse().forEach(k => { const viva = an && an.who ? jug[k].who === an.who : true; shown[k] = (shown[k] || 0) + ((score[k] || 0) - (shown[k] || 0)) * .12; const w = nk > 1 ? Math.min(214 * zf, hueco / nk - 8) : Math.min(430 * zf, hueco); ficha(k, xr, y + 7, w, af, viva, E, T); xr -= w + 10 });
  g.restore(); const R = Math.min(Hp * .25, W * .13, 128); boom.filter(b => b.L === L).forEach(b => { resplandor(y, Hp, b, T); if (b.x == null) b.x = cx < W / 2 ? .7 : .32; estallido(W * b.x, y + cab + R * .98, R, b, T) });
}
