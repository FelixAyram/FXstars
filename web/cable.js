"use strict";
/* Guitarra por cable: entra por la entrada de línea (o una placa USB) y no por el micrófono.
   Llega limpia: la música, la voz y los consejos hablados no la tapan, así que se corrige siempre. */
const lin = () => !MOV && !!(S && S.linea && S.linea.on), insA = () => lin() ? 2 : micA();
const okey = () => S.inst + (lin() ? "_cable" : "");      // lo aprendido con el micrófono no sirve para el cable
const claro = () => lin() ? .05 : .36;      // el micrófono descarta golpes y charla; por cable, un acorde que se apaga sigue siendo un acorde
const CABLE = {
  v: null, T: 0, sal: 0,
  pon(o) { set({ linea: { ...S.linea, ...o } }) },
  usa(on) { OIDO.cr = null; OIDO.ata = []; CABLE.v = null; CABLE.pon({ on }); toast(on ? "Listo: ahora te escucho por el cable" : "Listo: ahora te escucho por el micrófono") },
  /* nota que suena, para el afinador y las preguntas que se contestan tocando */
  nota: () => OIDO.cr && performance.now() - OIDO.T < 250 && OIDO.sal > 7 && OIDO.db > -70 && OIDO.ton > .6 ? OIDO.mi : 0,
  oye(m) { if (m.li) { if (CABLE.v && m.li[2] > CABLE.v[2]) CABLE.sat = performance.now(); CABLE.v = m.li; CABLE.T = performance.now(); if (m.li[0] > .004) CABLE.sal = CABLE.T } },
  estado() {
    const T = performance.now(); if (dev && !dev.linea && !(CABLE.v && T - CABLE.T < 500)) return [dev.ocupada ? "Otro programa tiene tomada esta entrada (REAPER, ASIO4ALL, un simulador de amplificador…). Cerralo y me conecto sola." : "No encontré la entrada. Enchufá el cable y tocá «Buscar de nuevo».", 1];
    if (!CABLE.v || T - CABLE.T > 1500) return ["Abriendo la entrada…", 0]; if (T - (CABLE.sat || -9e9) < 2500) return ["Llega saturada: bajá el volumen de la guitarra o el nivel de la entrada en Windows.", 1];
    if (T - CABLE.sal > 4000) return ["Conectada, pero no llega sonido. Tocá una cuerda y revisá el volumen de la guitarra y el cable.", 0];
    const n = CABLE.nota(); return [n ? `Te escucho: ${nn(n)}` : "Te escucho. Tocá cuando quieras.", 0];
  },
  chips: fn => [["Micrófono", false, "Te escucho por el micrófono"], ["Cable directo", true, "Guitarra enchufada a la entrada de línea o a una placa USB"]].map(([t, v, d]) => h("button", { type: "button", c: lin() === v ? "on" : "", title: d, onclick: () => { if (lin() !== v) CABLE.usa(v); fn && fn() } }, t)),
  panel(fn) {
    if (MOV) return ""; const c = h("div", { c: "panel cable" }, h("div", { c: "line" }, h("b", {}, "¿Por dónde te escucho?"), h("div", { c: "chips" }, CABLE.chips(fn)))); if (!lin()) return c;
    const L = S.linea, ba = h("i"), tx = h("p", { role: "status" }, "…"), ins = dev && dev.in ? dev.in.map(d => [d.name, d.name]) : [];
    if (L.dev && !ins.some(x => x[0] === L.dev)) ins.push([L.dev, L.dev + " (desenchufada)"]);
    c.append(h("div", { c: "vu" }, ba), tx, pick("Entrada", L.dev || "", [["", "Buscarla sola" + (dev && dev.linea && !L.dev ? `: ${dev.linea}` : "")], ...ins], x => CABLE.pon({ dev: x || null })),
      pick("Canal", L.chan || 0, [[0, "Los dos juntos"], [1, "Solo el izquierdo (entrada 1)"], [2, "Solo el derecho (entrada 2)"]], x => CABLE.pon({ chan: +x })),
      slider("Escuchar mi guitarra", L.vol || 0, 0, 4, .1, x => x ? Math.round(x * 100) + " %" : "No", x => CABLE.pon({ vol: x }), "Para oírte por la salida de la compu. Si ya te oís por un amplificador, dejalo en «No»."),
      h("div", { c: "line" }, h("button", { type: "button", onclick: () => send({ c: "rescan" }) }, "Buscar de nuevo"), h("button", { type: "button", onclick: () => conoce() }, "Que conozca mi " + ins0().n.toLowerCase())));
    const iv = setInterval(() => { if (!c.isConnected) return clearInterval(iv); const p = CABLE.v && performance.now() - CABLE.T < 500 ? CABLE.v[0] : 0; ba.style.width = (p > .001 ? clamp((20 * Math.log10(p) + 60) / 60, 0, 1) * 100 : 0) + "%"; ba.className = p > .97 ? "clip" : ""; const [t, mal] = CABLE.estado(); if (tx.textContent !== t) { tx.textContent = t; tx.className = mal ? "load" : "" } }, 90); return c;
  }
};
H.linea = m => { if (dev) { dev.linea = m.linea; dev.ocupada = false } toast("¡Guitarra conectada!"); if (tocOn()) { const v = $("#tocar .cable"); v && v.replaceWith(CABLE.panel(tocarT)) } };
/* si cambia la entrada encontrada, el panel se vuelve a dibujar con su nombre */
{ const f = H.devices; H.devices = m => { const a = dev && dev.linea; f.call(H, m); if (lin() && a !== m.linea && tocOn()) { const v = $("#tocar .cable"); v && v.replaceWith(CABLE.panel(tocarT)) } } }
