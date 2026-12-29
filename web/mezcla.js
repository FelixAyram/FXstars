"use strict";
/* Volúmenes después de cantar: tu voz, el cantante del disco y la música vienen por separado. El cambio se escucha al instante. En la PC se cargan las partes enteras; en el celular se van pidiendo de a un segundo, que enteras no entran en la memoria. */
const MEZ = (() => {
  const P = [["voz", "Tu voz", "Lo que grabaste vos"], ["cantante", "Voz del cantante", "La del disco original"], ["instrumental", "Instrumental", "Solo los instrumentos"], ["musica", "Música", "Instrumental y cantante juntos"]];
  const BASE = { voz: 1, cantante: 0, instrumental: 1, musica: 1 }, CAPAS = ["instrumental", "cantante", "voz"]; let C, act = null; const espera = {};
  const gan = (v, n) => 2 * v[n] * (n === "voz" ? 1 : v.musica);      // las partes se guardan a la mitad
  const para = () => { if (act) act.para() };
  function panel(f, vol, au) {
    const v = { ...BASE, ...vol }, url = au.src; let guardado = JSON.stringify(v), B = null, G = null, F = [], on = false, t0 = 0, en = 0, tic = 0, pide = 0;
    let tot = 0, tanda = 0; const dur = () => MOV ? tot : B ? Math.max(...Object.values(B).map(b => b.duration)) : 0, va = () => on ? Math.min(dur(), en + C.currentTime - t0) : en;
    const corta = () => { for (const s of F) try { s.stop() } catch (e) { } F = []; clearInterval(tic); tanda++; on = false };
    const pinta = () => { bt.textContent = pide ? "Cargando…" : on ? "Pausar" : "Escuchar"; if (!B) return; if (document.activeElement !== ps || on) ps.value = va() / dur() * 1000; hr.textContent = `${mmss(va())} / ${mmss(dur())}` };
    const yo = { para() { pide = 0; if (on) en = va(); corta(); if (act === yo) act = null; pinta() } };
    const suelta = () => { yo.para(); B = G = null };
    const SR = 48000, trozo = async (a, n) => {                      // pista, tema entero y tu voz: seis canales de 16 bits
      const r = await fetch("/api/partes?" + new URLSearchParams({ f, k: K, a, n })); if (!r.ok) throw Error("sin partes");
      tot = +r.headers.get("X-Cuadros") / SR; const x = new Int16Array(await r.arrayBuffer()), m = x.length / 6 | 0; if (!m) return null;
      const b = {}; for (const k of CAPAS) b[k] = C.createBuffer(2, m, SR);
      for (let c = 0; c < 2; c++) { const p = b.instrumental.getChannelData(c), o = b.cantante.getChannelData(c), z = b.voz.getChannelData(c); for (let i = 0, j = c; i < m; i++, j += 6) { p[i] = x[j] / 32768; o[i] = (x[j + 2] - x[j]) / 32768; z[i] = x[j + 4] / 16384 } }
      return b;
    };
    const chorro = async pri => {                                     // va pidiendo y encadenando, siempre unos segundos adelante
      const yo2 = ++tanda; let a = Math.round(en * SR), b = pri;
      try {
        let t = 0;
        while (yo2 === tanda) {
          b = b || await trozo(a, SR); if (yo2 !== tanda) return; if (!b) break;
          const m = b.voz.length; if (!t) { t = C.currentTime + .08; t0 = t } else if (t < C.currentTime + .01) { const d = C.currentTime + .05 - t; t += d; t0 += d }
          for (const n of CAPAS) { const s = C.createBufferSource(); s.buffer = b[n]; s.connect(G[n]); s.start(t); s.onended = () => { F = F.filter(q => q !== s) }; F.push(s) }
          t += m / SR; a += m; b = null; if (a >= tot * SR - 1) break;
          while (yo2 === tanda && t - C.currentTime > 2.5) await new Promise(r => setTimeout(r, 150));
        }
      } catch (e) { console.error(e); if (yo2 === tanda) { yo.para(); toast("No pude leer la grabación", 1) } }
    };
    const suena = pri => {
      corta(); if (en >= dur() - .1) en = 0; const t = C.currentTime + .06;
      t0 = t; if (MOV) chorro(pri); else for (const n in B) { const s = C.createBufferSource(); s.buffer = B[n]; s.connect(G[n]); s.start(t, en); F.push(s) }
      on = true; act = yo; tic = setInterval(() => { if (!el.isConnected || !el.offsetParent) return suelta(); MUS.calla && MUS.calla(1200); if (va() >= dur()) { corta(); en = 0; act = null } pinta() }, 200); pinta();
    };
    const toca = async () => {
      if (on || pide) return yo.para(); para(); $$("#grab audio,#grabaciones audio").forEach(a => a.pause()); SND.parar(); send({ c: "pause" });
      C = C || new (window.AudioContext || window.webkitAudioContext)(MOV ? { sampleRate: 48000 } : {}); C.resume(); act = yo;
      let pri;
      if (!B) {
        const yaP = pide = Date.now(); pinta();
        try {
          if (MOV) { pri = await trozo(Math.round(en * SR), SR); if (pide !== yaP) return; if (!pri) throw Error("sin partes"); B = { instrumental: 1, cantante: 1, voz: 1 } } else {
          const l = await Promise.all(CAPAS.map(async n => { const r = await fetch("/api/capa?" + new URLSearchParams({ f, c: n, k: K })); return r.ok ? [n, await C.decodeAudioData(await r.arrayBuffer())] : null }));
          if (pide !== yaP) return; B = Object.fromEntries(l.filter(Boolean)); if (!Object.keys(B).length) throw Error("sin partes") }
          const li = C.createDynamicsCompressor(); li.threshold.value = -3; li.knee.value = 0; li.ratio.value = 20; li.attack.value = .003; li.release.value = .12; li.connect(C.destination);
          G = {}; for (const n in B) { G[n] = C.createGain(); G[n].gain.value = gan(v, n); G[n].connect(li) }
        } catch (e) { console.error(e); B = null; if (pide === yaP) { pide = 0; act = null; pinta(); toast("No pude cargar las partes de la grabación", 1) } return }
        pide = 0;
      }
      suena(pri);
    };
    const mueve = () => { for (const n in G || {}) G[n].gain.setTargetAtTime(gan(v, n), C.currentTime, .02); estado() };
    const bt = h("button", { onclick: toca }, "Escuchar"), hr = h("output", {}, ""), ps = h("input", { type: "range", min: 0, max: 1000, step: 1, value: 0, "aria-label": "Posición", oninput: () => { if (!B) return; en = ps.value / 1000 * dur(); on ? suena() : pinta() } });
    const fila = P.map(([k, t, d]) => { const o = h("output"), r = h("input", { type: "range", min: 0, max: 150, step: 5, "aria-label": t, oninput: () => { v[k] = r.value / 100; o.textContent = r.value + " %"; mueve() } }), pon = () => { r.value = Math.round(v[k] * 100); o.textContent = r.value + " %" }; pon(); return { pon, el: h("label", {}, h("span", {}, h("b", {}, t), h("small", {}, d)), r, o) } });
    const nota = h("small", { role: "status" }), gu = h("button", { c: "go", onclick: () => { yo.para(); gu.disabled = true; nota.textContent = "Guardando…"; au.pause(); au.removeAttribute("src"); au.load(); espera[f] = m => { au.src = url + "&r=" + Date.now(); if (m.ok) guardado = JSON.stringify(v); estado(); nota.textContent = m.ok ? "Guardada con estos volúmenes" : "No se pudo guardar. La grabación quedó como estaba." }; setTimeout(() => send({ c: "mezcla", f, vol: v }), 150) } }, "Guardar mezcla");
    const estado = () => { const igual = JSON.stringify(v) === guardado, nada = !(v.voz > 0 || v.musica > 0 && (v.instrumental > 0 || v.cantante > 0)); gu.disabled = igual || nada; nota.textContent = nada ? "Subí al menos un volumen" : igual ? "" : "Cambios sin guardar" };
    const el = h("div", { c: "mezcla" }, h("h3", {}, "Volúmenes de tu grabación"), h("p", {}, "Tocá Escuchar y movelos mientras suena: se oye al instante. Al guardar, la grabación queda así."), h("div", { c: "oye" }, bt, ps, hr), fila.map(x => x.el), h("div", { c: "line" }, gu, h("button", { onclick: () => { Object.assign(v, BASE); fila.forEach(x => x.pon()); mueve() } }, "Como al principio"), nota));
    au.hidden = true; estado(); return el;                            // un solo reproductor: el de arriba tocaría la mezcla vieja sin enterarse de los volúmenes
  }
  H.mezcla = m => { const e = espera[m.f]; delete espera[m.f]; if (e) e(m) };
  return { panel, para };
})();
