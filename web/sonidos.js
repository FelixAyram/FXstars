"use strict";
/* Sonidos hechos en el momento: aplausos, ovación, grillos, trombón triste. No usa archivos. */
const SND = (() => {
  let C, out, ruido, vivos = [];
  const ctx = () => {
    if (!C) { C = new (window.AudioContext || window.webkitAudioContext)(); out = C.createGain(); out.connect(C.destination); ruido = C.createBuffer(1, C.sampleRate * 2, C.sampleRate); const d = ruido.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1 }
    if (C.state === "suspended") C.resume(); out.gain.value = S && S.fx != null ? S.fx : .7; return C.currentTime + .05;
  };
  const env = (t, a, pico, d) => { const g = C.createGain(); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(pico, t + a); g.gain.exponentialRampToValueAtTime(.0005, t + a + d); g.connect(out); return g };
  const osc = (tipo, f, t, dur, dest) => { const o = C.createOscillator(); o.type = tipo; o.frequency.setValueAtTime(f, t); o.connect(dest); o.start(t); o.stop(t + dur); vivos.push(o); return o };
  const soplo = (t, dur, f, q, dest) => { const b = C.createBufferSource(), k = C.createBiquadFilter(); b.buffer = ruido; b.loop = true; k.type = "bandpass"; k.frequency.value = f; k.Q.value = q; b.connect(k); k.connect(dest); b.start(t, Math.random() * 1.5); b.stop(t + dur); vivos.push(b); return k };
  const palma = (t, v) => soplo(t, .09, 900 + Math.random() * 1500, 1.4, env(t, .002, v, .05 + Math.random() * .03));
  /* una persona gritando: sierra con dos resonancias que se mueven de "u" a "a" */
  const grito = (t, f0, dur, v, f1) => {
    const g = C.createGain(); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + .08); g.gain.setValueAtTime(v, t + dur * .7); g.gain.linearRampToValueAtTime(0, t + dur); g.connect(out);
    const o = C.createOscillator(); o.type = "sawtooth"; o.frequency.setValueAtTime(f0, t); o.frequency.linearRampToValueAtTime(f0 * f1, t + dur * .45); o.frequency.linearRampToValueAtTime(f0 * .85, t + dur);
    const vib = C.createOscillator(), vg = C.createGain(); vib.frequency.value = 5.5 + Math.random(); vg.gain.value = f0 * .02; vib.connect(vg); vg.connect(o.frequency);
    for (const [a, b, q] of [[330, 820, 6], [800, 1300, 8], [2500, 2700, 9]]) { const k = C.createBiquadFilter(); k.type = "bandpass"; k.Q.value = q; k.frequency.setValueAtTime(a, t); k.frequency.linearRampToValueAtTime(b, t + dur * .5); o.connect(k); k.connect(g) }
    for (const x of [o, vib]) { x.start(t); x.stop(t + dur); vivos.push(x) }
  };
  const F = {
    aplausos(k = 1) { const t = ctx(), d = 3 + 2 * k; for (let i = 0; i < 260 * k + 60; i++) { const u = Math.random(); palma(t + u * d, .22 * (1 - u * .7) * (.4 + Math.random())) } },
    ovacion() { F.aplausos(1.4); const t = ctx(); for (let i = 0; i < 9; i++) grito(t + Math.random() * .5, 170 + Math.random() * 260, 1.3 + Math.random() * .9, .055, 1.5 + Math.random() * .4); grito(t + 1.9, 330, 1.5, .16, 1.9); [523, 659, 784, 1047].forEach((f, i) => osc("square", f, t + i * .11, .5, env(t + i * .11, .01, .07, .35))) },
    grillos() { const t = ctx(); for (let k = 0; k < 6; k++) { const a = t + .5 + k * .85, f = 4300 + (k % 2) * 260; for (let j = 0; j < 3; j++) for (let i = 0; i < 4; i++) { const u = a + j * .13 + i * .022; osc("sine", f, u, .02, env(u, .003, .09, .014)) } } },
    trombon() { const t = ctx(); [[233, .38], [220, .38], [208, .38], [196, 1.5]].forEach(([f, d], i) => { const a = t + i * .42, g = env(a, .04, .17, d), k = C.createBiquadFilter(); k.type = "lowpass"; k.Q.value = 5; k.frequency.setValueAtTime(350, a); k.frequency.linearRampToValueAtTime(1300, a + .12); k.frequency.linearRampToValueAtTime(400, a + d); k.connect(g); const o = osc("sawtooth", f, a, d + .1, k); if (i === 3) for (let j = 0; j < 14; j++) o.frequency.linearRampToValueAtTime(f * (1 + (j % 2 ? .025 : -.03)) * (1 - j * .006), a + .1 * (j + 1)) }) },
    redoble(d = 1.7) { const t = ctx(); for (let a = 0; a < d; a += .045) soplo(t + a, .06, 260, .8, env(t + a, .002, .08 + .16 * a / d, .045)); soplo(t + d, 1, 5200, .5, env(t + d, .003, .28, .8)) },
    pop() { const t = ctx(), o = osc("sine", 380, t, .1, env(t, .004, .13, .07)); o.frequency.exponentialRampToValueAtTime(900, t + .07) },
    parar() { for (const x of vivos) try { x.stop() } catch (e) { } vivos = [] },
    fin(ok, est) { F.parar(); if (!S.fx) return; if (ok) est >= 4 ? F.ovacion() : F.aplausos(1); else { F.trombon(); setTimeout(() => $("#res").hidden || F.grillos(), 1900) } }
  };
  return F;
})();
