"use strict";
/* Aplausos y festejo (archivos propios en web/sonidos), y grillos y trombón triste hechos en el momento. */
const SND = (() => {
  let C, out, ruido, vivos = [];
  const ctx = () => {
    if (!C) { C = new (window.AudioContext || window.webkitAudioContext)(); out = C.createGain(); out.connect(C.destination); ruido = C.createBuffer(1, C.sampleRate * 2, C.sampleRate); const d = ruido.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1 }
    if (C.state === "suspended") C.resume(); out.gain.value = S && S.fx != null ? S.fx : .7; return C.currentTime + .05;
  };
  const env = (t, a, pico, d) => { const g = C.createGain(); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(pico, t + a); g.gain.exponentialRampToValueAtTime(.0005, t + a + d); g.connect(out); return g };
  const osc = (tipo, f, t, dur, dest) => { const o = C.createOscillator(); o.type = tipo; o.frequency.setValueAtTime(f, t); o.connect(dest); o.start(t); o.stop(t + dur); vivos.push(o); return o };
  const soplo = (t, dur, f, q, dest) => { const b = C.createBufferSource(), k = C.createBiquadFilter(); b.buffer = ruido; b.loop = true; k.type = "bandpass"; k.frequency.value = f; k.Q.value = q; b.connect(k); k.connect(dest); b.start(t, Math.random() * 1.5); b.stop(t + dur); vivos.push(b); return k };
  const F = {
    /* aplausos cortos y suaves; cada vez toca uno distinto al anterior */
    aplausos(k = 1) { let i; do i = 1 + Math.floor(Math.random() * 6); while (i === F.ult); F.ult = i; const a = F.toca(`/web/sonidos/aplauso${i}.m4a`, .42 * (.5 + .5 * k)); a.playbackRate = .96 + Math.random() * .08; return a },
    toca(u, v = 1) { ctx(); const a = new Audio(u); a.volume = Math.min(1, (S && S.fx != null ? S.fx : .7) * v); a.play().catch(() => { }); vivos.push({ stop: () => a.pause() }); return a },
    festejo() { F.parar(); if (!S.fx) return; if (S.festejo && S.festejo.son) F.toca(`/api/festejo?f=son&k=${K}&t=${S.festejo.son}`, .5); else F.aplausos(1) },
    grillos() { const t = ctx(); for (let k = 0; k < 6; k++) { const a = t + .5 + k * .85, f = 4300 + (k % 2) * 260; for (let j = 0; j < 3; j++) for (let i = 0; i < 4; i++) { const u = a + j * .13 + i * .022; osc("sine", f, u, .02, env(u, .003, .09, .014)) } } },
    trombon() { const t = ctx(); [[233, .38], [220, .38], [208, .38], [196, 1.5]].forEach(([f, d], i) => { const a = t + i * .42, g = env(a, .04, .17, d), k = C.createBiquadFilter(); k.type = "lowpass"; k.Q.value = 5; k.frequency.setValueAtTime(350, a); k.frequency.linearRampToValueAtTime(1300, a + .12); k.frequency.linearRampToValueAtTime(400, a + d); k.connect(g); const o = osc("sawtooth", f, a, d + .1, k); if (i === 3) for (let j = 0; j < 14; j++) o.frequency.linearRampToValueAtTime(f * (1 + (j % 2 ? .025 : -.03)) * (1 - j * .006), a + .1 * (j + 1)) }) },
    redoble(d = 1.7) { const t = ctx(); for (let a = 0; a < d; a += .045) soplo(t + a, .06, 260, .8, env(t + a, .002, .08 + .16 * a / d, .045)); soplo(t + d, 1, 5200, .5, env(t + d, .003, .28, .8)) },
    /* campanita de cuerda afinada; con todas listas, tres seguidas */
    ting(todas) { const t = ctx(); (todas ? [2093, 2637, 3136] : [2637]).forEach((f, i) => { const a = t + i * .13; [[1, .2, 1.1], [2.76, .07, .5], [5.4, .03, .22]].forEach(([k, v, d]) => osc("sine", f * k, a, d + .05, env(a, .002, v, d))) }) },
    pop() { const t = ctx(), o = osc("sine", 380, t, .1, env(t, .004, .13, .07)); o.frequency.exponentialRampToValueAtTime(900, t + .07) },
    parar() { for (const x of vivos) try { x.stop() } catch (e) { } vivos = [] },
    fin(ok, est) { F.parar(); if (!S.fx) return; if (ok) F.aplausos(est >= 4 ? 1 : .7); else { F.trombon(); setTimeout(() => $("#res").hidden || F.grillos(), 1900) } }
  };
  return F;
})();
