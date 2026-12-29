"use strict";
/* Música del menú, sonidos de los botones y animación de entrada. Todo se calcula acá: no hay archivos de audio.
   La melodía es propia, en modo dórico y compás de 6/8, con finales «ouvert» y «clos» como las danzas medievales francesas. */
const MUS = (() => {
  let C, mus, bot, sala, prox = 0, paso = 0, cola = [], nivel = 0, drone = null, calla = 0; const mem = {}, RND = Math.random;
  const init = () => {
    if (C) { if (C.state === "suspended") C.resume().catch(() => { }); return C }
    C = new (window.AudioContext || window.webkitAudioContext)(); const lim = C.createDynamicsCompressor(); lim.threshold.value = -10; lim.ratio.value = 6; lim.connect(C.destination);
    mus = C.createGain(); mus.gain.value = 0; mus.connect(lim); bot = C.createGain(); bot.gain.value = .6; bot.connect(lim);
    const n = Math.round(C.sampleRate * 2.1), ir = C.createBuffer(2, n, C.sampleRate); for (const c of [0, 1]) { const d = ir.getChannelData(c); let l = 0; for (let i = 0; i < n; i++) { const k = i / n; l += (.55 - .4 * k) * (RND() * 2 - 1 - l); d[i] = l * Math.pow(1 - k, 3.2) * Math.min(1, i / 400) } }
    const hace = d => { const c = C.createConvolver(), g = C.createGain(); c.buffer = ir; g.gain.value = .55; c.connect(g); g.connect(d); return c }; sala = new Map([[mus, hace(mus)], [bot, hace(bot)]]); return C;
  };
  const hz = m => 440 * Math.pow(2, (m - 69) / 12);
  const pone = (b, m, t, v, dur, eco, pan = 0) => { const s = C.createBufferSource(), g = C.createGain(); s.buffer = m; g.gain.setValueAtTime(v, t); g.gain.setValueAtTime(v, t + dur * .6); g.gain.linearRampToValueAtTime(0, t + dur); s.connect(g); let o = g; if (C.createStereoPanner && pan) { o = C.createStereoPanner(); o.pan.value = pan; g.connect(o) } o.connect(b); if (eco) { const e = C.createGain(); e.gain.value = eco; o.connect(e); e.connect(sala.get(b)) } s.start(t); s.stop(t + dur + .02) };
  const buf = (k, m) => { const id = k + m; if (mem[id]) return mem[id]; const y = INS.onda(k, hz(m), C.sampleRate), b = C.createBuffer(1, y.length, C.sampleRate); b.getChannelData(0).set(y); return mem[id] = b };
  const V = {
    lira: (b, m, t, d, v = .5, p = -.15) => pone(b, buf("lira", m), t, v, Math.max(1.3, Math.min(2.3, d + 1)), .5, p),
    arpa: (b, m, t, d, v = .3, p = .25) => pone(b, buf("arpa", m), t, v, 2.2, .45, p),
    caja: (b, m, t, d, v = .3, p = .1) => pone(b, buf("caja", m), t, v, 1.9, .6, p),
    flauta(b, m, t, d, v = .2) { const g = C.createGain(), o = C.createOscillator(), o2 = C.createOscillator(), g2 = C.createGain(), vib = C.createOscillator(), gv = C.createGain(), e = C.createGain(); o.type = "triangle"; o.frequency.value = hz(m); o2.frequency.value = hz(m) * 2; g2.gain.value = .12; vib.frequency.value = 5.1; gv.gain.setValueAtTime(0, t); gv.gain.linearRampToValueAtTime(hz(m) * .006, t + Math.min(.5, d)); vib.connect(gv); gv.connect(o.frequency); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + .05); g.gain.setValueAtTime(v * .85, t + Math.max(.06, d - .07)); g.gain.linearRampToValueAtTime(0, t + d + .06); o.connect(g); o2.connect(g2); g2.connect(g); g.connect(b); e.gain.value = .6; g.connect(e); e.connect(sala.get(b)); for (const x of [o, o2, vib]) { x.start(t); x.stop(t + d + .1) } },
    /* zanfona: bordón de dos cuerdas frotadas, muy suave */
    zanfona(b, m, t, d, v = .02) { const g = C.createGain(), k = C.createBiquadFilter(); k.type = "lowpass"; k.frequency.value = 520; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + .5); g.gain.setValueAtTime(v, t + d - .5); g.gain.linearRampToValueAtTime(0, t + d); for (const [f, x] of [[hz(m), -3], [hz(m + 7), 3], [hz(m + 12), 4]]) { const o = C.createOscillator(); o.type = "sawtooth"; o.frequency.value = f; o.detune.value = x; o.connect(k); o.start(t); o.stop(t + d + .05) } k.connect(g); g.connect(b) }
  };
  const A = [[74, 2], [76, 1], [77, 2], [76, 1], [74, 3], [69, 3], [72, 2], [74, 1], [76, 2], [72, 1], [74, 6], [77, 2], [79, 1], [81, 2], [79, 1], [77, 2], [76, 1], [74, 3]],
    B = [[81, 3], [79, 1], [77, 1], [79, 1], [81, 2], [84, 1], [81, 3], [79, 2], [77, 1], [76, 2], [79, 1], [77, 2], [76, 1], [74, 3], [69, 1], [74, 1], [76, 1], [77, 3], [79, 1], [77, 1], [76, 1], [74, 2], [72, 1]],
    Z = [[77, 3], [72, 3], [74, 1], [76, 1], [77, 1], [79, 3], [81, 2], [79, 1], [77, 3], [76, 6], [74, 3], [77, 3], [79, 2], [77, 1], [76, 2], [74, 1]],
    OUV = [[76, 1], [77, 1], [76, 1], [72, 2], [71, 1], [69, 6]], CLO = [[76, 1], [74, 1], [72, 1], [76, 3], [74, 6]];
  const AC = { D: [50, 57, 62, 65], C: [48, 55, 60, 64], F: [53, 60, 65, 69], A: [45, 52, 57, 60], G: [43, 50, 55, 59] }, ARM = new Map([[A, "DDCDFD"], [B, "DFCDDC"], [Z, "FGFCDC"]]);
  /* qué suena en cada vuelta: melodía, instrumento, segunda voz, bordón */
  const FORMA = [[A, "lira", null, 0], [B, "flauta", null, 1], [Z, "caja", "lira", 0], [A, "flauta", "lira", 1], [B, "lira", "caja", 0], [Z, "flauta", null, 1]], TONO = [0, -2, 3], CO = .262;
  const escribe = (n, t0, b = mus) => {      // una vuelta entera; devuelve [tiempo, función]
    const [mel, ins, ins2, bor] = FORMA[n % FORMA.length], tr = TONO[Math.floor(n / FORMA.length) % TONO.length], ev = []; MUS.tono = tr; let t = t0;
    for (const fin of [OUV, CLO]) {
      const ini = t; for (const [m, d] of [...mel, ...fin]) { const a = t + (RND() - .5) * .014, L = d * CO, fz = (t - ini) / CO % 6 < .1 ? 1 : .82; if (d > 2 && RND() < .22 && ins !== "flauta") ev.push([a - .07, () => V[ins](b, m + tr + 2, a - .07, .1, .16)]); ev.push([a, () => V[ins](b, m + tr, a, L, (ins === "flauta" ? .15 : ins === "caja" ? .3 : .5) * fz)]); if (ins2) ev.push([a, () => V[ins2](b, m + tr - 12, a + .012, L, ins2 === "caja" ? .14 : .24, .3)]); t += L }
      [...ARM.get(mel), ...(fin === OUV ? "CA" : "CD")].forEach((c, k) => { [0, 1, 2, 3, 2, 1].forEach((i, j) => { const a = ini + (k * 6 + j) * CO + (RND() - .5) * .016; if (k === 7 && j > 3) return; ev.push([a, () => V.arpa(b, AC[c][i] + tr, a, 1, (j ? .15 : .26) * (.85 + RND() * .3))]) }) });
      if (bor) ev.push([ini, () => V.zanfona(b, 38 + tr, ini, 48 * CO, .016)]);
    }
    ev.sort((x, y) => x[0] - y[0]); return [ev, t];
  };
  /* una sola decisión: cuándo tiene que sonar. Nunca mientras se canta, se calibra, se afina o se escucha una grabación */
  let cal = 0; const suena = new Set();
  document.addEventListener("play", e => { if (e.target.id !== "vid") suena.add(e.target) }, true); for (const x of ["pause", "ended", "emptied"]) document.addEventListener(x, e => suena.delete(e.target), true);
  const quiere = () => { for (const a of suena) if (!a.isConnected || a.paused) suena.delete(a); if (cal && !$("#cal") && performance.now() > calla) cal = 0; return S && S.musica > 0 && !$("#cal") && !(MOV && S.mode === "parlantes" && S.spkvoz) && view === "home" && !document.hidden && !cal && performance.now() > calla && !suena.size && !$("#afinar").classList.contains("on") && !$("#intro") && $("#res").hidden ? S.musica * ($("#prep").hidden ? 1.8 : 1) : 0 };
  const late = () => {
    const q = quiere(); if (!C && !q) return; if (!C && q) init(); if (C.state !== "running") { if (q && MUS.toco) C.resume().catch(() => { }); return }
    if (q !== nivel) { mus.gain.cancelScheduledValues(C.currentTime); mus.gain.setTargetAtTime(q, C.currentTime, q ? .5 : .16); nivel = q; if (!q) late.f = performance.now() }
    if (!q && performance.now() - late.f > 900) { if (cola.length) { cola = []; prox = 0 } return }
    if (!q) return; const t = C.currentTime; if (!cola.length && (!prox || prox < t + .8)) { const [ev, fin] = escribe(paso++, Math.max(prox || 0, t + .25)); cola = ev; prox = fin }
    while (cola.length && cola[0][0] < t + .7) { const x = cola.shift(); if (x[0] > t - .02) x[1]() }
  };
  setInterval(late, 120); document.addEventListener("visibilitychange", late);
  /* ---- sonidos de los botones: arpa, campanitas y madera, siempre en la escala de la música ---- */
  const ESC = [62, 65, 67, 69, 72, 74, 77, 79, 81, 84, 86, 89], n = (i, k = 0) => ESC[Math.max(0, Math.min(ESC.length - 1, i))] + k + (MUS.tono || 0), ya = () => C.currentTime + .012;
  const golpe = (t, f, v) => { const o = C.createOscillator(), g = C.createGain(); o.type = "sine"; o.frequency.setValueAtTime(f * 1.7, t); o.frequency.exponentialRampToValueAtTime(f, t + .03); g.gain.setValueAtTime(v, t); g.gain.exponentialRampToValueAtTime(.0005, t + .09); o.connect(g); g.connect(bot); o.start(t); o.stop(t + .1) };
  const toque = v => golpe(ya(), 420, v || .1);
  const B_ = {
    pasa() { V.caja(bot, n(9 + RND() * 3 | 0), ya(), .2, .05) },
    toca() { const t = ya(); toque(); V.lira(bot, n(4 + RND() * 4 | 0), t, .3, .42) },
    solapa(i) { const t = ya(); toque(); V.lira(bot, n(i), t, .3, .45); V.lira(bot, n(i + 2), t + .075, .4, .4); V.caja(bot, n(i + 4), t + .15, .4, .16) },
    va() { const t = ya(); toque(); [0, 2, 3, 5, 7, 9].forEach((k, i) => V.arpa(bot, n(k), t + i * .05, .6, .42)); V.caja(bot, n(10), t + .3, .8, .22) },
    vuelve() { const t = ya(); toque(); V.arpa(bot, n(5), t, .3, .42); V.arpa(bot, n(3), t + .085, .4, .36) },
    tarjeta() { const t = ya(); toque(); [3, 5, 6].forEach((k, i) => V.lira(bot, n(k), t + i * .035, .5, .36)); V.caja(bot, n(9), t + .12, .6, .2) },
    prende() { const t = ya(); toque(); V.caja(bot, n(5), t, .3, .26); V.caja(bot, n(8), t + .09, .4, .28) },
    apaga() { const t = ya(); toque(); V.caja(bot, n(7), t, .3, .22); V.caja(bot, n(3), t + .09, .4, .2) },
    nivel(i) { const t = ya(); toque(); for (let k = 0; k <= i + 1; k++) V.lira(bot, n(k * 2), t + k * .065, .4, .4) },
    perilla(x) { V.lira(bot, n(Math.round(x * 11)), ya(), .1, .2) },
    hada() { const t = ya(); for (let i = 0; i < 9; i++) V.caja(bot, n(3 + i), t + i * .038, .4, .15) },
    madera() { const t = ya(); golpe(t, 190, .4); golpe(t + .11, 150, .32); V.arpa(bot, n(0), t + .1, .4, .3) },
    letra() { golpe(ya(), 520 + RND() * 160, .05) }
  };
  const bt = (k, x) => { if (!S || !(S.botones > 0) || cal || performance.now() < calla || view === "sing" && on) return; init(); if (C.state !== "running" && !MUS.toco) return; bot.gain.value = S.botones * 1.5; if ($("#afinar").classList.contains("on")) INS.hasta = Math.max(INS.hasta, performance.now() + 900); B_[k](x) };
  return { init, bt, V, escribe, calla: ms => { calla = performance.now() + ms }, toco: false, tono: 0, get C() { return C }, get bot() { return bot }, get nivel() { return nivel }, estado: () => ({ ctx: C && C.state, nivel, cola: cola.length, paso }), silencio(ms) { calla = performance.now() + ms; late() }, calibra() { cal = 1; calla = performance.now() + 1500; late() }, INTRO: v => { init(); bot.gain.value = v * 1.8 },
    /* deja calculadas las cuerdas de a una, sin trabar la pantalla */
    async prepara(l) { init(); for (const [k, m] of l) { buf(k, m); await new Promise(r => setTimeout(r, 0)) } } };
})();

/* a qué suena cada cosa */
{
  const sub = (l, b) => Math.max(0, [...l.parentNode.children].indexOf(b)), ult = { t: 0, k: null };
  document.addEventListener("pointerdown", () => { MUS.toco = true; if (MUS.C && MUS.C.state === "suspended") MUS.C.resume().catch(() => { }) }, true); document.addEventListener("keydown", () => { MUS.toco = true }, true);
  document.addEventListener("click", e => {
    const b = e.target.closest && e.target.closest("button"); if (!b || b.closest(".teclas")) return; const tx = b.textContent.trim(), sing = view === "sing" && $("#res").hidden;
    if (/^(calibrar|medir|repetir)/i.test(tx)) { if (!/^medir/i.test(tx)) MUS.calibra(); else MUS.silencio(9000); return }
    if (!sing && e.clientX) petalos(e.clientX, e.clientY, b.matches(".go,.poster,.card *,nav button") ? 10 : 6);
    if (b.closest("#afinar") && !b.closest(".sub")) return;
    if (b.closest("nav")) return MUS.bt("solapa", sub(b, b)); if (b.closest(".niv")) return MUS.bt("nivel", sub(b, b)); if (b.id === "hada") return MUS.bt("hada");
    if (b.classList.contains("sacar") || /^(borrar|¿seguro|olvidar|quitar)/i.test(tx)) return MUS.bt("madera"); if (b.matches("#bBack,#prepX,[data-a=quit]") || /^(←|cerrar|cancelar|ahora no|salir|×)/i.test(tx)) return MUS.bt("vuelve");
    if (b.matches(".go,.poster.ej")) return MUS.bt("va"); if (b.matches(".poster,.carp") || b.closest(".card,.tema")) return MUS.bt("tarjeta"); if (b.closest(".sub")) return MUS.bt("solapa", sub(b, b)); MUS.bt("toca");
  }, true);
  document.addEventListener("change", e => { const x = e.target; if (x.type === "checkbox") MUS.bt(x.checked ? "prende" : "apaga"); else if (x.tagName === "SELECT") MUS.bt("toca") }, true);
  document.addEventListener("input", e => { const x = e.target, T = performance.now(); if (x.type === "range") { const k = Math.round((x.value - x.min) / (x.max - x.min || 1) * 11); if (k !== ult.k && T - ult.t > 45) { ult.k = k; ult.t = T; MUS.bt("perilla", k / 11) } } else if (/text|search/.test(x.type) && T - ult.t > 40) { ult.t = T; MUS.bt("letra") } }, true);
  if (!MOV) document.addEventListener("pointerover", e => { const b = e.target.closest && e.target.closest("nav button,.poster,.carp,.go,.niv button,#hada"), T = performance.now(); if (b && b !== ult.b && T - ult.t > 90 && e.pointerType === "mouse") { ult.t = T; MUS.bt("pasa") } ult.b = b });
}

/* ---------- animación de entrada ---------- */
const intro = (() => {
  const el = $("#intro"); if (!el) return () => { }; if (document.body.classList.contains("sinintro") || PLACA.lenta) { el.remove(); return () => { } }
  const NOM = "FXstars", MEL = [62, 65, 69, 74, 72, 74, 77, 76, 74, 77, 79, 81]; let fin = 0;
  const arma = () => { let k = 0; el.innerHTML = `<div class="cie"><div class="luna"></div>${Array.from({ length: 26 }, (_, i) => `<b style="left:${(i * 61 + 9) % 100}%;top:${(i * 37 + 5) % 78}%;animation-delay:${-(i * .37) % 3}s"></b>`).join("")}</div><div class="vue">${HADA()}</div><div class="cen"><div class="hal"></div><div class="lg">${LOGO}</div><h1>${[...NOM].map(c => c === " " ? "<i>&nbsp;</i>" : `<span style="--d:${(2.35 + k++ * .15).toFixed(2)}s">${c}</span>`).join("")}</h1><p>una voz, un bosque, una canción</p></div>${Array.from({ length: 30 }, (_, i) => `<u class="pe" style="left:${(i * 43 + 3) % 104 - 4}%;--z:${(.6 + i * 17 % 10 / 9).toFixed(2)};animation-duration:${(4.2 + i * 13 % 7 * .5).toFixed(1)}s;animation-delay:${(-(i * 29 % 40) / 10).toFixed(1)}s"></u>`).join("")}<small>Tocá para entrar</small>` };
  const cierra = () => { if (fin) return; fin = 1; el.classList.add("listo"); requestAnimationFrame(() => requestAnimationFrame(() => { el.classList.add("chau"); setTimeout(() => el.remove(), 950) })) };
  const suena = () => {
    const v = S ? Math.max(S.botones, S.musica) : .5; if (!(v > 0)) return; MUS.INTRO(v); const C = MUS.C; if (C.state !== "running") return; const { V, bot } = MUS, t = C.currentTime + .05;
    GL.forEach((m, i) => V.arpa(bot, m, t + .1 + i * .07, 1, .2 + i * .012));                // glissando
    [74, 77, 81, 84, 86].forEach((m, i) => { V.lira(bot, m, t + 1.05 + i * .16, .5, .42); V.caja(bot, m, t + 1.05 + i * .16, .5, .12) });      // un pétalo, una nota
    V.zanfona(bot, 38, t + 1, 5, .02); MEL.forEach((m, i) => { V.lira(bot, m, t + 2.35 + i * .15, .4, .46); if (!(i % 3)) V.arpa(bot, [50, 57, 53, 55][i / 3], t + 2.35 + i * .15, 1, .3) });
    [50, 57, 62, 66, 69, 74, 78, 81, 86].forEach((m, i) => V.lira(bot, m, t + 4.35 + i * .035, 2, .38)); [86, 90, 93, 98].forEach((m, i) => V.caja(bot, m, t + 4.75 + i * .09, 1, .16));
  };
  const GL = [50, 57, 62, 64, 65, 67, 69, 72, 74, 76, 77, 81], usa = [...GL.map(m => ["arpa", m]), ["arpa", 53], ["arpa", 55], ...[50, 57, 62, 65, 66, 69, 72, 74, 76, 77, 78, 79, 81, 84, 86].map(m => ["lira", m]), ...[74, 77, 81, 84, 86, 90, 93, 98].map(m => ["caja", m])];
  arma(); el.classList.add("calienta");       // se dibuja de entrada, así cuando arranca ya está todo en la placa
  return async () => { el.onclick = cierra; document.addEventListener("keydown", cierra, { once: true }); if (!S || S.botones > 0 || S.musica > 0) try { await Promise.race([MUS.prepara(usa), new Promise(r => setTimeout(r, 2500))]) } catch (e) { console.error(e) } if (fin) return; try { suena() } catch (e) { console.error(e) } el.classList.add("va"); setTimeout(cierra, matchMedia("(prefers-reduced-motion:reduce)").matches ? 1500 : 6300) };
})();
{ const t0 = performance.now(), i = setInterval(() => { if (S || performance.now() - t0 > 1800) { clearInterval(i); intro() } }, 40) }
