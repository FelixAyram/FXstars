"use strict";
/* Estilos: cada uno trae su fondo pintado, sus colores de interfaz (estilos.css) y los de la pista. */
const EST = {
  manuscrito: { n: "Manuscrito iluminado", d: "Pergamino, oro y flores azules", f0: "#ead7aef0", f1: "#dcc391f0", pe: "#6b431f80", ma: "#7a4c1c", pa: "#f8eccd", bo: "#a67c2e", le: "#2b1a10", si: "#6b4a2a", li: "#d9bf8a", ac: "#a3262c", or: "#c8922a", no: "#7f9bd6", lar: "#c98aa4", cu: "#f3d98e", num: "#2b1a10", ov: "#27509c", mu: "#b8a67e", osc: 1, cl: "#6b431f", tx: "#fbf0d2" },
  estanque: { n: "Estanque del hada", d: "Agua oscura, musgo y luz ámbar", f0: "#0d1a12e6", f1: "#1b2c1ce0", pe: "#e8c97a55", ma: "#0a130d", pa: "#14231a", bo: "#8a7434", le: "#f6ecca", si: "#c9b983", li: "#3d4c30", ac: "#ffc04d", or: "#f2b23f", no: "#d9b45c", lar: "#c98f4a", cu: "#4a4a1e", num: "#ffcf6a", ov: "#f2b23f", mu: "#7d8465", osc: 0, cl: "#f2d998", tx: "#f6ecca" },
  romance: { n: "Romance y rosas", d: "Piedra dorada, rosal y óleo", f0: "#3a1d18e6", f1: "#5a3126dd", pe: "#f6d9b070", ma: "#5b3223", pa: "#fbf0dd", bo: "#b98a5a", le: "#3a1a16", si: "#7a5040", li: "#e3c8a6", ac: "#b03a58", or: "#cf9438", no: "#e3a1ac", lar: "#cbb0a0", cu: "#f7d0cb", num: "#fbe3c4", ov: "#b03a58", mu: "#c2ad98", osc: 1, cl: "#f6dcb8", tx: "#fff3df" },
  jardin: { n: "Jardín secreto", d: "Hiedra, lavanda y luz de mañana", f0: "#1f3524e6", f1: "#355238dd", pe: "#eef0cc70", ma: "#3f5230", pa: "#fbfaec", bo: "#93a56c", le: "#22331f", si: "#58694a", li: "#d5dcb8", ac: "#6b56b0", or: "#c39a35", no: "#b6a3dc", lar: "#e2a9bf", cu: "#dfd6f5", num: "#f5f3da", ov: "#6b56b0", mu: "#bcc0a2", osc: 1, cl: "#eef0cc", tx: "#fbfaec" }
};
const E0 = () => EST[S && S.estilo] || EST.manuscrito;
const estilo = () => { const k = S && EST[S.estilo] ? S.estilo : "manuscrito", c = "e-" + k, b = document.body; if (!b.classList.contains(c)) { [...b.classList].filter(x => x.startsWith("e-")).forEach(x => b.classList.remove(x)); b.classList.add(c) } };
/* selector con miniaturas: se cambia al toque */
const estilos = () => h("div", { c: "ests" }, Object.entries(EST).map(([k, e]) => h("button", { c: E0() === e ? "on" : "", onclick: ev => { set({ estilo: k }); estilo(); [...ev.currentTarget.parentNode.children].forEach(b => b.classList.toggle("on", b === ev.currentTarget)) } }, h("i", { style: `background-image:url(/web/fondos/${k}.webp)` }), h("b", {}, e.n), h("small", {}, e.d))));
