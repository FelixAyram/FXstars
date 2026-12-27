"use strict";
/* Afinar: afinador de voz, instrumentos, biblioteca de acordes, examen nota por nota y juego de oído. Los instrumentos se calculan en el momento. */
const INS = (() => {
  let C, out, vol = .8, vivos = []; const mem = {};
  const forma = {      // (tiempo, frecuencia) => muestra
    flauta: (t, f) => { const v = 6.2832 * f * t + .12 * Math.sin(6.2832 * 5.2 * t) * Math.min(1, t * 2), e = Math.min(1, t * 14) * Math.min(1, (2.2 - t) * 7); return (Math.sin(v) * .46 + Math.sin(2 * v) * .09 + Math.sin(3 * v) * .04 + (Math.random() - .5) * .018) * e },
    violin: (t, f) => { const v = 6.2832 * f * t + .16 * Math.sin(6.2832 * 5.6 * t) * Math.min(1, t * 2.5), e = Math.min(1, t * 9) * Math.min(1, (2.2 - t) * 7); let y = 0; for (let k = 1; k < 13; k++) y += Math.sin(k * v) / k * (k * f > 900 && k * f < 3200 ? .9 : .55); return y * .36 * e }
  };
  /* suma de parciales que se apagan: [múltiplo, fuerza, caída]. Gira cada uno con una multiplicación, así sale al instante */
  const campana = (f, sr, ps) => { const n = Math.round(sr * 2.2), y = new Float32Array(n); for (const [k, a, d] of ps) { const w = 6.2832 * f * k / sr, e = Math.exp(-d / sr), c = Math.cos(w) * e, s = Math.sin(w) * e; if (f * k > sr * .45) continue; let u = a, v = 0; for (let i = 0; i < n; i++) { y[i] += v; const z = u * c - v * s; v = u * s + v * c; u = z } } for (let i = 0; i < 90; i++) y[i] *= i / 90; return y };
  const parciales = { piano: f => [1, 2, 3, 4, 5, 6, 7, 8].map(k => [k * Math.sqrt(1 + .0004 * k * k), .5 * Math.pow(k, -1.35), 1.3 + k * .75 + f / 700]), caja: () => [[2, .5, 2.6], [5.52, .22, 9]] };
  const cuerda = (f, sr, brillo) => { const n = Math.round(sr * 2.4), y = new Float32Array(n), p = sr / f, P = Math.floor(p - .5), fr = p - .5 - P; let lp = 0; const b = Float32Array.from({ length: P + 2 }, () => (lp += brillo * (Math.random() * 2 - 1 - lp))); y.set(b); const k0 = .4985 * (1 - fr), k1 = .4985, k2 = .4985 * fr; for (let i = P + 2; i < n; i++) y[i] = k0 * y[i - P] + k1 * y[i - P - 1] + k2 * y[i - P - 2]; let mx = .01; for (const x of y) mx = Math.max(mx, Math.abs(x)); for (let i = 0; i < n; i++) y[i] *= .6 / mx * Math.min(1, (n - i) / 2000); return y };
  const buf = (ins, m) => { const k = ins + m; if (mem[k]) return mem[k]; const sr = C.sampleRate, f = 440 * Math.pow(2, (m - 69) / 12); let y; if (ins === "guitarra" || ins === "arpa") y = cuerda(f, sr, ins === "arpa" ? .28 : .6); else if (parciales[ins]) y = campana(f, sr, parciales[ins](f)); else { y = new Float32Array(Math.round(sr * 2.2)); for (let i = 0; i < y.length; i++) y[i] = forma[ins](i / sr, f) } const b = C.createBuffer(1, y.length, sr); b.getChannelData(0).set(y); return mem[k] = b };
  return {
    onda: (k, f, sr) => k === "caja" ? campana(f, sr, parciales.caja()) : cuerda(f, sr, k === "lira" ? .45 : .24),
    hasta: 0, ins: "piano",
    toca(m, d = 0, v = 1, dur = 2.1, ins) { if (!C) { C = new (window.AudioContext || window.webkitAudioContext)(); out = C.createGain(); out.connect(C.destination) } if (C.state === "suspended") C.resume(); out.gain.value = vol; const s = C.createBufferSource(), e = C.createGain(), t = C.currentTime + .03 + d; s.buffer = buf(ins || INS.ins, m); e.gain.setValueAtTime(v * .6, t); e.gain.setValueAtTime(v * .6, t + dur * .85); e.gain.linearRampToValueAtTime(0, t + dur); s.connect(e); e.connect(out); s.start(t); s.stop(t + dur + .05); vivos.push(s); if (vivos.length > 60) vivos.splice(0, 20); INS.hasta = Math.max(INS.hasta, performance.now() + (d + dur) * 1000) },
    tic(fuerte) { INS.toca(fuerte ? 88 : 81, 0, .6, .09, "caja") }, calla() { for (const s of vivos) try { s.stop() } catch (e) { } vivos = []; INS.hasta = 0 }, vol(x) { if (x != null) { vol = x; if (out) out.gain.value = x } return vol }
  };
})();
const INSTR = [["piano", "🎹", "Piano"], ["guitarra", "🎸", "Guitarra"], ["arpa", "🧚", "Arpa"], ["flauta", "🪈", "Flauta"], ["violin", "🎻", "Violín"], ["caja", "🩰", "Caja musical"]];
const ACOR = [["Mayor", "", [0, 4, 7]], ["Menor", "m", [0, 3, 7]], ["Séptima", "7", [0, 4, 7, 10]], ["Mayor séptima", "maj7", [0, 4, 7, 11]], ["Menor séptima", "m7", [0, 3, 7, 10]], ["Sexta", "6", [0, 4, 7, 9]], ["Menor sexta", "m6", [0, 3, 7, 9]], ["Sus 2", "sus2", [0, 2, 7]], ["Sus 4", "sus4", [0, 5, 7]], ["Con novena", "add9", [0, 2, 4, 7]], ["Disminuido", "dim", [0, 3, 6]], ["Aumentado", "aug", [0, 4, 8]], ["Quinta", "5", [0, 7]]], CIF = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"];
/* digitación para guitarra: prueba posiciones y se queda con la más cómoda. [cuerda grave … aguda], -1 = no se toca */
const FE = { "0,4,7": [0, 2, 2, 1, 0, 0], "0,3,7": [0, 2, 2, 0, 0, 0], "0,4,7,10": [0, 2, 0, 1, 0, 0], "0,3,7,10": [0, 2, 0, 0, 0, 0], "0,4,7,11": [0, 2, 1, 1, 0, 0], "0,5,7": [0, 2, 2, 2, 0, 0] }, FA = { "0,4,7": [-1, 0, 2, 2, 2, 0], "0,3,7": [-1, 0, 2, 2, 1, 0], "0,4,7,10": [-1, 0, 2, 0, 2, 0], "0,3,7,10": [-1, 0, 2, 0, 1, 0], "0,4,7,11": [-1, 0, 2, 1, 2, 0], "0,5,7": [-1, 0, 2, 2, 3, 0], "0,2,7": [-1, 0, 2, 2, 0, 0] };
const AB = { "0|0,4,7": [-1, 3, 2, 0, 1, 0], "0|0,4,7,10": [-1, 3, 2, 3, 1, 0], "0|0,4,7,11": [-1, 3, 2, 0, 0, 0], "2|0,4,7": [-1, -1, 0, 2, 3, 2], "2|0,3,7": [-1, -1, 0, 2, 3, 1], "2|0,4,7,10": [-1, -1, 0, 2, 1, 2], "2|0,3,7,10": [-1, -1, 0, 2, 1, 1], "2|0,4,7,11": [-1, -1, 0, 2, 2, 2], "2|0,5,7": [-1, -1, 0, 2, 3, 3], "2|0,2,7": [-1, -1, 0, 2, 3, 0], "7|0,4,7": [3, 2, 0, 0, 0, 3], "7|0,4,7,10": [3, 2, 0, 0, 0, 1] };
function digita(r, iv) {
  if (AB[r + "|" + iv]) return AB[r + "|" + iv]; const e = (r + 8) % 12, a = (r + 3) % 12, mv = (l, s) => l.map(x => x < 0 ? x : x + s), pe = FE[iv], pa = FA[iv]; if (pe || pa) return pe && (!pa || e <= a) ? mv(pe, e) : mv(pa, a);
  const af = [40, 45, 50, 55, 59, 64], pc = iv.map(x => (r + x) % 12), pide = iv.length > 3 ? pc.filter((_, i) => iv[i] !== 7) : pc; let mejor = null, mp = -99;
  for (let b = 1; b < 10; b++) {
    const ops = af.map(a => { const o = [-1]; if (pc.includes(a % 12)) o.push(0); for (let f = b; f < b + 4; f++) if (pc.includes((a + f) % 12)) o.push(f); return o });
    const rec = (i, l) => {
      if (i < 6) { for (const f of ops[i]) { if (f < 0 && l.some(x => x >= 0)) continue; rec(i + 1, [...l, f]) } return }
      const k = l.findIndex(x => x >= 0); if (k < 0 || k > 3 && iv.length > 2 || (af[k] + l[k]) % 12 !== r) return; const no = new Set(l.map((f, i) => f < 0 ? -1 : (af[i] + f) % 12)); if (!pide.every(x => no.has(x))) return;
      const fr = l.filter(x => x > 0), mn = Math.min(...fr), mx = Math.max(0, ...fr), ab = l.filter(x => x === 0).length, ce = !ab && fr.filter(x => x === mn).length > 1, de = ce ? 1 + fr.filter(x => x > mn).length : fr.length; if (de > 4 || ab && mx > 4) return;
      const p = (6 - k) * 3 + ab - mx * 1.1 - (fr.length ? mx - mn : 0) - (ce ? .5 : 0) - de * .1; if (p > mp) { mp = p; mejor = l }
    }; rec(0, []);
  }
  return mejor;
}
const dibGuit = l => { const fr = l.filter(x => x > 0), mx = Math.max(...fr, 0), b = mx > 4 ? Math.min(...fr) : 1, X = i => 22 + i * 21, d = h("div"); d.innerHTML = `<svg viewBox="0 0 150 170"><g stroke="#6b4528" stroke-width="2">${[0, 1, 2, 3, 4, 5].map(i => `<path d="M${X(i)} 30V150"/>`).join("")}${[0, 1, 2, 3, 4].map(i => `<path d="M22 ${30 + i * 30}H127" stroke-width="${i || b > 1 ? 2 : 6}"/>`).join("")}</g><g font-family="Arial" font-size="15" font-weight="700" text-anchor="middle" fill="#43301f">${l.map((f, i) => f < 1 ? `<text x="${X(i)}" y="22">${f < 0 ? "×" : "○"}</text>` : `<circle cx="${X(i)}" cy="${45 + (f - b) * 30}" r="9" fill="#c76d88"/>`).join("")}${b > 1 ? `<text x="140" y="50">${b}</text>` : ""}</g></svg>`; return d.firstChild };
const teclado = (a, b, on = [], fn) => { const bl = [], T = h("div", { c: "teclas" }); for (let m = a; m <= b; m++) if (![1, 3, 6, 8, 10].includes(m % 12)) bl.push(m); T.style.setProperty("--a", 62 / bl.length + "%"); const te = (m, n, st) => h("button", { "data-m": m, c: (n ? "n " : "") + (on.includes(m) ? "on" : ""), style: st || "", "aria-label": nota8(m), onpointerdown: () => fn(m) }, n || m % 12 ? "" : nota8(m)); T.append(...bl.map(m => te(m, 0))); for (let m = a; m <= b; m++) if ([1, 3, 6, 8, 10].includes(m % 12)) T.append(te(m, 1, `left:${bl.filter(x => x < m).length / bl.length * 100}%`)); return T };

const AF = { v: "afinador", r: 0, t: 0, oct: 60, hist: [], corre: 0, bpm: 90 };
const micA = () => S.mics[0].on ? 0 : 1, dormir = ms => new Promise(r => setTimeout(r, ms));
/* con parlantes, la app no se escucha a sí misma: espera a que termine el instrumento */
afinar.oye = m => { const l = m.lv[micA()], T = performance.now(); let x = l ? l[2] : 0; if (S.mode === "parlantes" && T < INS.hasta + 250) x = 0; AF.x = x; AF.hist.push([T, x]); while (AF.hist.length && T - AF.hist[0][0] > 6000) AF.hist.shift(); AF.fr && x > 0 && AF.fr.push([T, x]) };
const vivo = n => n === AF.corre && view === "home" && $("#afinar").classList.contains("on");
/* espera que cantes `seg` segundos y mide contra la nota pedida */
async function escucha(n, m, seg, tope, libre, avisa) {
  AF.fr = []; const t0 = performance.now(), errs = () => AF.fr.map(f => { let e = f[1] - m; if (libre) e -= 12 * Math.round(e / 12); return e });
  while (vivo(n) && performance.now() - t0 < tope * 1000) { await dormir(40); const e = errs(), b = libre === 2 ? e.filter(x => Math.abs(x) < .6).length : e.length; avisa && avisa(e[e.length - 1], b); const hz = e.length ? e.length / Math.max(.2, (AF.fr[e.length - 1][0] - AF.fr[0][0]) / 1000) : 60; if (b > seg * Math.min(70, hz) && b > 8) break }
  const e = errs().slice(4), ab = AF.fr.map(f => f[1]).sort((a, b) => a - b); AF.fr = null; if (e.length < 8) return null; const s = [...e].sort((a, b) => a - b), md = s[s.length >> 1]; return { cents: Math.round(md * 100), pct: Math.round(100 * e.filter(x => Math.abs(x) < .5).length / e.length), est: Math.round(100 * s.reduce((a, x) => a + Math.abs(x - md), 0) / s.length), med: ab[ab.length >> 1] };
}
function afinar() {
  AF.corre++; AF.fr = null; INS.calla(); clearInterval(AF.metro); AF.metro = 0; const v = $("#afinar"), c = h("div"), no = !S.mics[micA()].on;
  v.replaceChildren(h("div", { c: "sub" }, [["afinador", "Afinador", "diana"], ["instr", "Instrumentos", "guitarra"], ["acordes", "Acordes", "libro"], ["examen", "Examen de voz", "corazon"], ["eco", "Eco del bosque", "caracola"]].map(([k, t, ic]) => h("button", { c: AF.v === k ? "on" : "", onclick: () => { AF.v = k; afinar() } }, KW(ic), t))), no ? h("p", { c: "load" }, "Encendé el micrófono abajo para que pueda escucharte.") : "", c);
  ({ afinador: aAfin, instr: aInstr, acordes: aAcor, examen: aExam, eco: aEco })[AF.v](c, AF.corre);
}
const elegirIns = () => h("div", { c: "chips" }, INSTR.map(([k, i, t]) => h("button", { c: INS.ins === k ? "on" : "", onclick: e => { INS.ins = k; [...e.currentTarget.parentNode.children].forEach(b => b.className = b === e.currentTarget ? "on" : ""); INS.toca(60) } }, `${i} ${t}`)));
const volIns = () => slider("Volumen de los instrumentos", INS.vol(), 0, 1, .05, pct, x => INS.vol(x), S.mode === "parlantes" ? "Con parlantes, te escucho cuando el instrumento deja de sonar. Con auriculares podés cantar encima." : null);
/* curva de tu voz sobre las notas cercanas */
function curva(cv, n) {
  const x = cv.getContext("2d"); let mid = 60; const f = () => {
    if (!vivo(n) || !cv.isConnected) return; requestAnimationFrame(f); const w = cv.clientWidth, a = cv.clientHeight, T = performance.now(); if (cv.width !== w * 2) { cv.width = w * 2; cv.height = a * 2 } x.setTransform(2, 0, 0, 2, 0, 0); x.clearRect(0, 0, w, a); const obj = AF.obj || (AF.x > 0 ? AF.x : mid); mid += (obj - mid) * .06; const Y = m => a / 2 - (m - mid) * a / 11;
    x.font = "700 13px Arial"; for (let m = Math.ceil(mid - 6); m < mid + 6; m++) { const y = Y(m), o = AF.obj && m === AF.obj; x.fillStyle = o ? "#f3bccb" : m % 2 ? (E0().noche ? "#ffffff12" : "#fff8") : "#0000"; x.fillRect(0, y - a / 22, w, a / 11); x.fillStyle = E0().noche ? "#d6cbe8" : "#735a3e"; x.fillText(nota8(m), 10, y + 5) }
    let ant = null; x.lineWidth = 8; x.lineCap = "round"; AF.hist.forEach(([t, m]) => { const px = w - 60 - (T - t) / 6000 * (w - 120); if (!(m > 0)) { ant = null; return } const d = Math.abs(m - (AF.obj || Math.round(m))); if (ant && Math.abs(m - ant[2]) < 3) { x.strokeStyle = d < .2 ? "#5f9a4c" : d < .4 ? "#eba04a" : "#d8586c"; x.beginPath(); x.moveTo(ant[0], ant[1] + Math.sin(ant[3] / 90) * 3); x.lineTo(px, Y(m) + Math.sin(t / 90) * 3); x.stroke() } ant = [px, Y(m), m, t] });
    const y = AF.x > 0 ? Y(AF.x) : a / 2, X = w - 56; x.fillStyle = "#7fae6a"; x.strokeStyle = "#3a2413"; x.lineWidth = 3; x.beginPath(); x.arc(X, y, 17, 0, 7); x.fill(); x.stroke(); x.fillStyle = "#3a2413"; for (const s of [-6, 6]) { x.beginPath(); x.arc(X + s, y - 4, 2.6, 0, 7); x.fill() } x.beginPath(); AF.x > 0 ? x.ellipse(X, y + 7, 4, 5, 0, 0, 7) : x.arc(X, y + 3, 6, .3, 2.8); AF.x > 0 ? x.fill() : x.stroke();
  }; f();
}
function aAfin(c, n) {
  AF.obj = null; const nt = h("b", {}, "–"), tx = h("p", {}, "Cantá una nota y sostenela."), cv = h("canvas"), obj = h("p", {}, "Tocá una tecla para fijar una nota y tratar de llegar."), T = teclado(48, 76, [], m => { INS.toca(m); const ya = AF.obj === m; AF.obj = ya ? null : m; [...T.children].forEach(b => b.classList.toggle("on", !ya && +b.dataset.m === m)); obj.textContent = ya ? "Sin nota fija." : `Buscando ${nota8(m)}. Tocala otra vez para soltarla.` });
  c.append(h("div", { c: "panel" }, h("div", { c: "pide" }, nt, tx), h("div", { c: "aguja" }, cv), obj, T, elegirIns(), volIns())); curva(cv, n); let q = [];
  const f = () => { if (!vivo(n)) return; setTimeout(f, 90); const x = AF.x; if (x > 0) q.push(x); else if (q.length) q.shift(); if (q.length > 6) q.shift(); if (!q.length) { nt.textContent = "–"; return } const m = [...q].sort((a, b) => a - b)[q.length >> 1], o = AF.obj || Math.round(m), ce = Math.round((m - o) * 100); nt.textContent = nota8(m); tx.textContent = Math.abs(ce) < 12 ? "¡Clavada! 🌸" : Math.abs(ce) > 99 ? `${ce > 0 ? "Bajá" : "Subí"} ${Math.round(Math.abs(ce) / 100)} semitonos` : `${ce > 0 ? "Estás alto" : "Estás bajo"}: ${Math.abs(ce)} centésimas`; [...T.children].forEach(b => b.classList.toggle("voz", +b.dataset.m === Math.round(m))) }; f();
}
function aInstr(c) {
  AF.obj = null; const caja = h("div"), dib = () => caja.replaceChildren(teclado(AF.oct - 12, AF.oct + 16, [], m => INS.toca(m)));
  const esc = [["Escala mayor", [0, 2, 4, 5, 7, 9, 11, 12]], ["Escala menor", [0, 2, 3, 5, 7, 8, 10, 12]], ["Pentatónica", [0, 2, 4, 7, 9, 12]], ["Arpegio", [0, 4, 7, 12, 7, 4, 0]], ["Cromática", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]]], bp = h("b", {}, AF.bpm + " por minuto"), bt = h("button", {}, "▶ Metrónomo");
  bt.onclick = () => { if (AF.metro) { clearInterval(AF.metro); AF.metro = 0; bt.textContent = "▶ Metrónomo"; return } let k = 0; const t = () => INS.tic(k++ % 4 === 0); t(); AF.metro = setInterval(t, 60000 / AF.bpm); bt.textContent = "■ Parar" }; dib();
  c.append(h("div", { c: "panel" }, h("h3", {}, "Tocá y cantá"), elegirIns(), caja, h("div", { c: "line" }, h("button", { onclick: () => { AF.oct = Math.max(48, AF.oct - 12); dib() } }, "← Más grave"), h("button", { onclick: () => { AF.oct = Math.min(72, AF.oct + 12); dib() } }, "Más agudo →"), ...esc.map(([t, l]) => h("button", { onclick: () => { INS.calla(); l.forEach((x, i) => INS.toca(AF.oct + x, i * .42, 1, .6)) } }, t))), volIns(), h("div", { c: "line" }, bt, h("input", { type: "range", min: 50, max: 180, value: AF.bpm, "aria-label": "Velocidad del metrónomo", oninput: e => { AF.bpm = +e.target.value; bp.textContent = AF.bpm + " por minuto"; if (AF.metro) { bt.click(); bt.click() } } }), bp)));
}
function aAcor(c, n) {
  const [t, s, iv] = ACOR[AF.t], b = 48 + AF.r, ns = iv.map(x => b + x), dg = digita(AF.r, iv), sel = (l, k) => h("div", { c: "chips" }, l.map((x, i) => h("button", { c: AF[k] === i ? "on" : "", onclick: () => { AF[k] = i; AF.v = "acordes"; afinar(); suena() } }, x))), est = h("p", { c: "pide" });
  const suena = arp => { INS.calla(); if (INS.ins === "guitarra" && dg) [40, 45, 50, 55, 59, 64].forEach((a, i) => dg[i] >= 0 && INS.toca(a + dg[i], i * (arp ? .3 : .03), .7)); else ns.concat(arp ? [b + 12] : []).forEach((m, i) => INS.toca(m, i * (arp ? .4 : 0), .7)) };
  const cantalo = async () => { let ok = 0; for (const m of ns) { est.textContent = `Escuchá: ${nota8(m)}`; INS.toca(m, 0, 1, .9); await dormir(1200); if (!vivo(n)) return; est.textContent = `Ahora cantá ${nn(m)} 🎤`; const r = await escucha(n, m, .7, 5, 1); if (!vivo(n)) return; if (r && Math.abs(r.cents) < 50) ok++; est.textContent = !r ? "No te escuché." : Math.abs(r.cents) < 50 ? "¡Esa es! 🌸" : r.cents > 0 ? "Te quedó un poco alta." : "Te quedó un poco baja."; await dormir(900) } if (vivo(n)) est.textContent = `${ok} de ${ns.length} notas del acorde. ${ok === ns.length ? "¡Acorde completo! 🦋" : "Probá otra vez."}` };
  c.append(h("div", { c: "panel" }, h("h3", {}, "Biblioteca de acordes"), sel(NOTES, "r"), sel(ACOR.map(x => x[0]), "t"), h("div", { c: "acorde" }, dg ? dibGuit(dg) : h("p", {}, "Sin posición cómoda en guitarra."), h("div", {}, h("div", { c: "gr" }, CIF[AF.r] + s), h("p", {}, `${NOTES[AF.r]} ${t.toLowerCase()}: ${iv.map(x => NOTES[(AF.r + x) % 12]).join(" · ")}`), h("div", { c: "line" }, h("button", { c: "go", onclick: () => suena() }, "Escuchar"), h("button", { onclick: () => suena(1) }, "Nota por nota"), h("button", { onclick: () => { INS.calla(); n = ++AF.corre; cantalo() } }, "🎤 Cantarlo")), est)), teclado(48, 71, ns, m => INS.toca(m)), elegirIns(), volIns()));
}
const FUERZA = [["#d8586c", "Floja"], ["#eba04a", "Va queriendo"], ["#a9c97c", "Buena"], ["#5f9a4c", "Fuerte"]], fz = x => { const v = x[1] - Math.max(0, x[3] - 12) * .8; return v > 82 ? 3 : v > 60 ? 2 : v > 32 ? 1 : 0 };
function boletin(e) {      // e = {t, notas: [[nota, % dentro, centésimas, temblor]]}
  const l = [...e.notas].sort((a, b) => a[0] - b[0]), z = k => l.filter(x => fz(x) === k).map(x => nota8(x[0])), f = z(3).concat(z(2)), d = z(0).concat(z(1)), sesgo = l.reduce((a, x) => a + x[2], 0) / l.length, can = l.filter(x => fz(x)).map(x => x[0]);
  return [h("div", { c: "exa" }, l.map(x => h("div", { title: `${nota8(x[0])}: ${x[1]} % en la nota, ${x[2] > 0 ? "+" : ""}${x[2]} centésimas, temblor ${x[3]}` }, h("i", { style: `height:${Math.max(5, x[1])}%;background:${FUERZA[fz(x)][0]}` }), h("small", {}, nota8(x[0]))))),
    h("dl", {}, [["Notas más fuertes", f.join(", ") || "Todavía ninguna"], ["Notas más flojas", d.join(", ") || "Ninguna 🌸"], can.length ? ["Rango que pudiste afinar", `${nota8(Math.min(...can))} a ${nota8(Math.max(...can))}`] : null].filter(Boolean).map(([a, b]) => [h("dt", {}, a), h("dd", {}, b)])),
    h("p", {}, Math.abs(sesgo) < 12 ? "No tirás ni para arriba ni para abajo: buen oído." : sesgo < 0 ? "Solés quedarte un poco abajo: pensá la nota un poquito más alta y soltá más aire." : "Solés pasarte un poco: cantá más suave y escuchá la nota antes de entrar."),
    l.some(x => x[3] > 25) ? h("p", {}, "En algunas notas te tiembla la voz: practicá «Notas largas», con aire parejo.") : ""];
}
function aExam(c, n) {
  AF.obj = null; const p = prof(micA()), pp = S.profiles.find(x => x.id === p.id), caja = h("div"), pon = (a, b, ...m) => caja.replaceChildren(h("div", { c: "pide" }, h("b", {}, a), h("p", {}, b)), ...m); c.append(h("div", { c: "panel" }, h("h3", {}, `Examen de voz de ${p.name}`), caja));
  const inicio = () => { caja.replaceChildren(h("p", {}, "Suena una nota y vos la repetís con «aaa». Sube y baja hasta encontrar tus límites. Dura dos o tres minutos y al final ves qué notas tenés fuertes y cuáles flojas. Si una te incomoda, no la fuerces."), h("div", { c: "line" }, h("button", { c: "go", onclick: () => { n = ++AF.corre; corre() } }, pp && pp.examen ? "Repetir el examen" : "Empezar"), h("button", { onclick: () => { carp = "calentar"; $("#tabs [data-t=carpetas]").click() } }, "Primero calentar la voz")), pp && pp.examen ? [h("h4", {}, `Último examen: ${new Date(pp.examen.t * 1000).toLocaleDateString("es-AR")}`), ...boletin(pp.examen)] : "") };
  const corre = async () => {
    const para = () => h("button", { onclick: () => { AF.corre++; afinar() } }, "Terminar"), cv = h("canvas"), ag = h("div", { c: "aguja" }, cv); pon("Aaaa…", "Cantá una nota cómoda, la que te salga sola.", ag, para()); curva(cv, n); let r = await escucha(n, 60, 1.1, 12, 1); if (!vivo(n)) return; if (!r) { pon("🙉", "No te escuché. Revisá que el micrófono esté encendido.", h("button", { c: "go", onclick: () => afinar() }, "Volver")); return }
    const m0 = clamp(Math.round(r.med), 40, 76), l = [];
    for (const paso of [1, -1]) { let mal = 0; for (let m = m0 + (paso < 0 ? -2 : 0), k = 0; mal < 2 && k < 11 && m > 33 && m < 89; m += 2 * paso, k++) {
      AF.obj = m; pon(nota8(m), "Escuchá…", ag, para()); INS.toca(m, 0, 1, 1); await dormir(1300); if (!vivo(n)) return; pon(nota8(m), "¡Ahora vos! 🎤", ag, para()); r = await escucha(n, m, 1.1, 4.5, 0); if (!vivo(n)) return; const bien = r && r.pct >= 30; mal = bien ? 0 : mal + 1; if (r) l.push([m, r.pct, clamp(r.cents, -1200, 1200), r.est]); else l.push([m, 0, 0, 0]); pon(nota8(m), !r ? "No te escuché: ¿muy lejos?" : r.pct > 80 ? "¡Perfecta! 🌸" : bien ? "Bien, casi." : Math.abs(Math.abs(r.cents) - 1200) < 150 ? "Esa es la nota, pero en otra octava." : r.cents > 0 ? "Te pasaste." : "Te quedaste abajo.", ag); await dormir(750); if (!vivo(n)) return } }
    AF.obj = null; const cl = l.map(x => Math.abs(x[2]) > 200 ? [x[0], x[1], 0, x[3]] : x), ex = { t: Date.now() / 1000 | 0, notas: cl }; if (p.id) { send({ c: "examen", id: p.id, notas: cl }); if (pp) pp.examen = ex } caja.replaceChildren(h("h4", {}, "Tu boletín"), ...boletin(ex), h("div", { c: "line" }, h("button", { c: "go", onclick: () => afinar() }, "Listo"))); SND.pop();
  }; inicio();
}
function aEco(c, n) {
  AF.obj = null; const caja = h("div"), p = prof(micA()), pp = S.profiles.find(x => x.id === p.id), pon = (a, b, ...m) => caja.replaceChildren(h("div", { c: "pide" }, h("b", {}, a), h("p", {}, b)), ...m); c.append(h("div", { c: "panel" }, h("h3", {}, "El eco del bosque"), caja));
  const ok = pp && pp.examen ? pp.examen.notas.filter(x => fz(x) > 0).map(x => x[0]) : [], base = ok.length > 2 ? clamp(Math.round((Math.min(...ok) + Math.max(...ok)) / 2) - 4, 43, 70) : 57;
  pon("🦜", "El bosque canta unas notas y vos las repetís en orden, en la octava que te quede cómoda. Cada vez se agrega una. Tenés tres vidas.", h("button", { c: "go", onclick: () => { n = ++AF.corre; juega() } }, "Jugar"));
  const juega = async () => {
    const esc = [0, 2, 4, 5, 7, 9]; let vidas = 3, sec = [uno(esc), uno(esc)], pt = 0;
    while (vidas > 0) {
      const flo = sec.map(() => h("span", { style: "font-size:40px;opacity:.35" }, "🌷")), fila = h("div", { c: "pide" }, flo); pon(`Ronda ${sec.length - 1}`, "Escuchá… " + "💗".repeat(vidas), fila); sec.forEach((x, i) => { INS.toca(base + x, i * .7, 1, .62); setTimeout(() => flo[i].style.opacity = 1, i * 700) }); await dormir(sec.length * 700 + 450); if (!vivo(n)) return;
      flo.forEach(f => f.style.opacity = .35); caja.querySelector("p").textContent = "¡Tu turno! 🎤 " + "💗".repeat(vidas); let bien = true;
      for (let i = 0; i < sec.length; i++) { const r = await escucha(n, base + sec[i], .3, 5, 2); if (!vivo(n)) return; if (!r || r.pct < 15 && Math.abs(r.cents) > 60) { bien = false; flo[i].textContent = "🍂"; flo[i].style.opacity = 1; break } flo[i].textContent = "🌸"; flo[i].style.opacity = 1; await dormir(180) }
      if (bien) { pt += sec.length; sec.push(uno(esc)); SND.pop() } else vidas--; await dormir(900); if (!vivo(n)) return;
    }
    pon(`${pt} notas`, pt > 25 ? "¡El bosque entero te aplaude!" : pt > 10 ? "Muy buen oído 🦋" : "El eco se fue. ¡Otra vez!", h("button", { c: "go", onclick: () => { n = ++AF.corre; juega() } }, "Jugar otra vez"));
  };
}
