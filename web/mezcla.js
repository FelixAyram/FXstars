"use strict";
/* Volúmenes después de cantar: tu voz, el cantante del disco y la música vienen por separado. En la PC se escucha el cambio al instante; en el celular, al guardar. */
const MEZ = (() => {
  const P = [["voz", "Tu voz", "Lo que grabaste vos"], ["cantante", "Voz del cantante", "La del disco original"], ["instrumental", "Instrumental", "Solo los instrumentos"], ["musica", "Música", "Instrumental y cantante juntos"]];
  const BASE = { voz: 1, cantante: 0, instrumental: 1, musica: 1 }, CAPAS = ["instrumental", "cantante", "voz"]; let C, act = null; const espera = {};
  const gan = (v, n) => 2 * v[n] * (n === "voz" ? 1 : v.musica);      // las partes se guardan a la mitad
  const para = () => { if (act) act.para() };
  function panel(f, vol, au) {
    const v = { ...BASE, ...vol }, url = au.src; let guardado = JSON.stringify(v), B = null, G = null, F = [], on = false, t0 = 0, en = 0, tic = 0, pide = 0;
    const dur = () => B ? Math.max(...Object.values(B).map(b => b.duration)) : 0, va = () => on ? Math.min(dur(), en + C.currentTime - t0) : en;
    const corta = () => { for (const s of F) try { s.stop() } catch (e) { } F = []; clearInterval(tic); on = false };
    const pinta = () => { bt.textContent = pide ? "Cargando…" : on ? "Pausar" : "Escuchar"; if (!B) return; if (document.activeElement !== ps || on) ps.value = va() / dur() * 1000; hr.textContent = `${mmss(va())} / ${mmss(dur())}` };
    const yo = { para() { pide = 0; if (on) en = va(); corta(); if (act === yo) act = null; pinta() } };
    const suelta = () => { yo.para(); B = G = null };
    const suena = () => {
      corta(); if (en >= dur() - .1) en = 0; const t = C.currentTime + .06;
      for (const n in B) { const s = C.createBufferSource(); s.buffer = B[n]; s.connect(G[n]); s.start(t, en); F.push(s) }
      t0 = t; on = true; act = yo; tic = setInterval(() => { if (!el.isConnected || !el.offsetParent) return suelta(); MUS.calla && MUS.calla(1200); if (va() >= dur()) { corta(); en = 0; act = null } pinta() }, 200); pinta();
    };
    const toca = async () => {
      if (on || pide) return yo.para(); para(); $$("#grab audio,#grabaciones audio").forEach(a => a.pause()); SND.parar(); send({ c: "pause" });
      C = C || new (window.AudioContext || window.webkitAudioContext)(); C.resume(); act = yo;
      if (!B) {
        const yaP = pide = Date.now(); pinta();
        try {
          const l = await Promise.all(CAPAS.map(async n => { const r = await fetch("/api/capa?" + new URLSearchParams({ f, c: n, k: K })); return r.ok ? [n, await C.decodeAudioData(await r.arrayBuffer())] : null }));
          if (pide !== yaP) return; B = Object.fromEntries(l.filter(Boolean)); if (!Object.keys(B).length) throw Error("sin partes");
          const li = C.createDynamicsCompressor(); li.threshold.value = -3; li.knee.value = 0; li.ratio.value = 20; li.attack.value = .003; li.release.value = .12; li.connect(C.destination);
          G = {}; for (const n in B) { G[n] = C.createGain(); G[n].gain.value = gan(v, n); G[n].connect(li) }
        } catch (e) { console.error(e); B = null; if (pide === yaP) { pide = 0; act = null; pinta(); toast("No pude cargar las partes de la grabación", 1) } return }
        pide = 0;
      }
      suena();
    };
    const mueve = () => { for (const n in G || {}) G[n].gain.setTargetAtTime(gan(v, n), C.currentTime, .02); estado() };
    const bt = h("button", { onclick: toca }, "Escuchar"), hr = h("output", {}, ""), ps = h("input", { type: "range", min: 0, max: 1000, step: 1, value: 0, "aria-label": "Posición", oninput: () => { if (!B) return; en = ps.value / 1000 * dur(); on ? suena() : pinta() } });
    const fila = P.map(([k, t, d]) => { const o = h("output"), r = h("input", { type: "range", min: 0, max: 150, step: 5, "aria-label": t, oninput: () => { v[k] = r.value / 100; o.textContent = r.value + " %"; mueve() } }), pon = () => { r.value = Math.round(v[k] * 100); o.textContent = r.value + " %" }; pon(); return { pon, el: h("label", {}, h("span", {}, h("b", {}, t), h("small", {}, d)), r, o) } });
    const nota = h("small", { role: "status" }), gu = h("button", { c: "go", onclick: () => { yo.para(); gu.disabled = true; nota.textContent = "Guardando…"; au.pause(); au.removeAttribute("src"); au.load(); espera[f] = m => { au.src = url + "&r=" + Date.now(); if (m.ok) guardado = JSON.stringify(v); estado(); nota.textContent = m.ok ? "Guardada con estos volúmenes" : "No se pudo guardar. La grabación quedó como estaba." }; setTimeout(() => send({ c: "mezcla", f, vol: v }), 150) } }, "Guardar mezcla");
    const estado = () => { const igual = JSON.stringify(v) === guardado, nada = !(v.voz > 0 || v.musica > 0 && (v.instrumental > 0 || v.cantante > 0)); gu.disabled = igual || nada; nota.textContent = nada ? "Subí al menos un volumen" : igual ? "" : "Cambios sin guardar" };
    const el = h("div", { c: "mezcla" }, h("h3", {}, "Volúmenes de tu grabación"), h("p", {}, MOV ? "Movelos, guardá y escuchala de nuevo." : "Movelos mientras suena. Al guardar, la grabación queda así."), MOV ? null : h("div", { c: "oye" }, bt, ps, hr), fila.map(x => x.el), h("div", { c: "line" }, gu, h("button", { onclick: () => { Object.assign(v, BASE); fila.forEach(x => x.pon()); mueve() } }, "Como al principio"), nota));
    estado(); return el;
  }
  H.mezcla = m => { const e = espera[m.f]; delete espera[m.f]; if (e) e(m) };
  return { panel, para };
})();
