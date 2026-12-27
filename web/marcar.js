"use strict";
/* Letra marcada a mano, para los temas que no están en ninguna fuente: se pega el texto y se aprieta Espacio cuando empieza
   cada verso. El servidor corrige el pulso con la voz del tema y la guarda para siempre. */
const MARCA = {
  el: null, v: [], m: [], on: false,
  caja(...c) { MARCA.cierra(); $("#sing").append(MARCA.el = h("div", { id: "marca" }, h("div", { c: "caja" }, c))) },
  cierra() { if (MARCA.el) MARCA.el.remove(); MARCA.el = null; clearInterval(MARCA.rel) },
  ofrece() {
    MARCA.caja(h("h2", {}, "Este tema no tiene letra con tiempos"), h("p", {}, "La busqué en todas las fuentes. Podés marcarla vos una sola vez, mientras suena: después queda guardada."),
      h("div", { c: "fila" }, h("button", { c: "go", onclick: () => MARCA.abre() }, "Marcar la letra"), h("button", { onclick: () => MARCA.cierra() }, "Dejar que suene")))
  },
  abre() {
    $("#mix").hidden = true; $("#pause").hidden = true; send({ c: "pause" });
    const tx = h("textarea", { rows: 12, spellcheck: false, placeholder: "Pegá la letra acá: un verso por renglón." }), nt = h("small", {}, "");
    const mia = song.sel === "propia", hay = song.lines.length;
    if (hay) tx.value = song.lines.map(l => l.notes.map(n => n.x || "").join("").replace(/~/g, "").replace(/\s+/g, " ").trim()).filter(Boolean).join("\n");
    else { nt.textContent = "Buscando el texto…"; MARCA.llega = t => { nt.textContent = t ? "Encontré el texto. Revisá que sea el de esta versión." : "No encontré el texto: pegalo vos."; if (t && !tx.value.trim()) tx.value = t.split("\n").map(x => x.trim()).filter(Boolean).join("\n") }; send({ c: "plana" }) }
    MARCA.caja(h("h2", {}, "Marcar la letra"), h("p", {}, "1. Revisá el texto: un verso por renglón. 2. Tocá Empezar y apretá Espacio justo cuando arranca cada verso."), tx, nt,
      h("div", { c: "fila" }, h("button", { c: "go", onclick: () => MARCA.empieza(tx.value) }, "Empezar"), mia ? h("button", { onclick: () => { send({ c: "marcada", m: [] }); MARCA.sale() } }, "Volver a la letra de internet") : null, h("button", { onclick: () => MARCA.sale() }, "Cancelar")));
  },
  sale() { const f = MARCA.on; MARCA.on = false; MARCA.cierra(); if (f) send({ c: "marca", on: false }); reset(); send({ c: "restart" }) },
  empieza(t) {
    MARCA.v = t.split("\n").map(x => x.trim()).filter(Boolean); MARCA.m = [];
    if (MARCA.v.length < 4) return toast("Hacen falta al menos 4 versos.", 1);
    MARCA.on = true; send({ c: "marca", on: true });
    MARCA.g = h("button", { onclick: () => MARCA.guarda() }, "Guardar hasta acá"); MARCA.pl = h("div", { c: "versos" }); MARCA.pi = h("small", {}, "");
    const toque = h("button", { c: "go toque" }, "Espacio, o tocá acá"); toque.onpointerdown = e => { e.preventDefault(); MARCA.toca() };
    MARCA.caja(MARCA.pl, toque, MARCA.pi, h("div", { c: "fila" }, h("button", { onclick: () => MARCA.vuelve() }, "Volver un verso"), h("button", { onclick: () => send({ c: on ? "pause" : "play" }) }, "Pausa / seguir"), MARCA.g, h("button", { onclick: () => MARCA.sale() }, "Cancelar")));
    MARCA.pinta(); seek(0); send({ c: "play" }); MARCA.rel = setInterval(() => { MARCA.pi.textContent = `Verso ${Math.min(MARCA.m.length + 1, MARCA.v.length)} de ${MARCA.v.length} · ${reloj(now())} de ${reloj(song.dur)}` }, 200);
  },
  pinta() {
    const i = MARCA.m.length; MARCA.g.disabled = i < 4;
    MARCA.pl.replaceChildren(h("p", { c: "ya" }, MARCA.v[i - 1] || "·"), h("p", { c: "va" }, MARCA.v[i] || "¡Listo!"), h("p", {}, MARCA.v[i + 1] || "·"), h("p", {}, MARCA.v[i + 2] || "·"));
  },
  toca() {
    if (!MARCA.on || !on || MARCA.m.length >= MARCA.v.length) return; const t = now(), u = MARCA.m[MARCA.m.length - 1]; if (u && t < u[0] + .15) return;      // doble toque sin querer
    MARCA.m.push([t, MARCA.v[MARCA.m.length]]); MARCA.pinta(); if (MARCA.m.length === MARCA.v.length) MARCA.guarda()
  },
  vuelve() { const u = MARCA.m.pop(); MARCA.pinta(); seek(Math.max(0, (u ? u[0] : 0) - 4)); send({ c: "play" }) },
  guarda() { if (MARCA.m.length < 4) return; send({ c: "pause" }); send({ c: "marcada", m: MARCA.m }) }
};
const reloj = t => { t = Math.max(0, Math.round(t)); return Math.floor(t / 60) + ":" + String(t % 60).padStart(2, "0") };
H.plana = m => { if (song && m.id === song.id && MARCA.llega) { const f = MARCA.llega; MARCA.llega = null; f(m.txt) } };
H.marcada = m => { if (m.n) toast(`Letra guardada: ${m.n} versos ajustados a la voz.`); if (MARCA.on) MARCA.sale() };
addEventListener("keydown", e => {
  if (!MARCA.el || view !== "sing") return; e.stopPropagation();
  if (e.target.tagName === "TEXTAREA") return;
  if (e.key === " ") { e.preventDefault(); if (!e.repeat) MARCA.toca() } else if (e.key === "Backspace" && MARCA.on) { e.preventDefault(); MARCA.vuelve() } else if (e.key === "Escape") MARCA.on || song.lines.length ? MARCA.sale() : MARCA.cierra()
}, true);
{ const q = quit; quit = () => { MARCA.on = false; MARCA.cierra(); q() } }
