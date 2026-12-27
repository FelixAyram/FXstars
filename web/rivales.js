"use strict";
/* Torneo: rivales inventados (nombres en chiste, puntajes calculados por la app), perfiles de la compu y puntajes reales del mundo. */
const RIV = { v: null, ult: 0 };
const rivCara = (x, g = "normal", an = "respira", tam = 70) => x.t === "p" ? AVA.el(S.profiles.find(p => p.id === x.id), g, an, tam) : x.t === "m" ? KW("castillo") : CHIBI.el(CHIBI.hay(x.id) ? x.id : "gorra", g, an, tam);
/* a quién desafiar: fila corta en la portada de canciones */
const elegirRival = () => {
  const el = h("div", { c: "desafio" }), dib = async () => {
    const t = await api("torre", { p: yo().id }).catch(() => []), n = dib.n = (dib.n || 0) + 1; let x = null; for (const e of t) for (const r of e.l) if (r.id === S.rival) x = { ...r, t: "r" }; if (String(S.rival).startsWith("p:")) { const p = S.profiles.find(q => q.id === S.rival.slice(2)); if (p) x = { t: "p", id: p.id, n: p.name, q: "Compite con su récord en cada tema." } } if (n !== dib.n) return;
    el.replaceChildren(x ? rivCara(x, "enojo", "respira", 62) : KW("corona"), h("div", {}, h("b", {}, x ? `Contra ${x.n}` : "Sin rival"), h("small", {}, x ? x.q : "Elegí a alguien para ganarle mientras cantás.")), h("button", { type: "button", onclick: () => elige(t, dib) }, x ? "Cambiar" : "Elegir rival"));
  }; dib(); return el;
};
const fichaR = (r, ab, fn) => h("button", { c: "friv" + (r.ok ? " ok" : "") + (S.rival === r.id ? " on" : "") + (ab ? "" : " cerr"), disabled: !ab, title: ab ? r.q : "Vencé a dos del escalón anterior", onclick: () => fn(r) }, CHIBI.el(r.id, ab ? r.ok ? "llora" : "normal" : "duerme", "", 76), h("b", {}, r.n), h("small", {}, ab ? r.ok ? "Vencido" : r.q : "Bloqueado: vencé a dos del escalón anterior"));
const elige = (t, dib) => {
  const pon = id => { set({ rival: id }); const m = $("#cal"); m && m.remove(); setTimeout(dib, 120) }, otros = S.profiles.filter(p => p.id !== yo().id);
  modal("¿Contra quién cantás?", h("div", { c: "line" }, h("button", { c: S.rival ? "" : "go", onclick: () => pon("") }, "Sin rival"), ...otros.map(p => h("button", { c: S.rival === "p:" + p.id ? "go" : "", onclick: () => pon("p:" + p.id) }, `Contra ${p.name}`))), h("div", { c: "torre chica" }, torreV(t, r => pon(r.id))));
};
const torreV = (t, fn) => t.map(e => h("div", { c: "piso" + (e.abierto ? "" : " cerr") }, h("h4", {}, `${e.e + 1}. ${e.n}`, h("small", {}, ` ${e.l.filter(x => x.ok).length} de ${e.l.length}`)), h("div", { c: "frivs" }, e.l.map(r => fichaR(r, e.abierto, fn)))));

/* pestaña Torneo dentro del ranking */
{
  const base = ranking; ranking = async () => {
    const v = $("#ranking"); if (rkv !== "torneo") { base(); } else {
      ranking.n = (ranking.n || 0) + 1; const c = h("div"); v.replaceChildren(h("div", { c: "sub" }, [["liga", "Rangos", "corona"], ["temas", "Puntajes", "estrella"], ["mundo", "Mundial", "castillo"]].map(([k, t, i]) => h("button", { onclick: () => { rkv = k; ranking() } }, KW(i), t))), c);
      const t = await api("torre", { p: yo().id }).catch(() => []), g = t.reduce((a, e) => a + e.l.filter(x => x.ok).length, 0), n = t.reduce((a, e) => a + e.l.length, 0); if (rkv !== "torneo") return;
      c.append(h("div", { c: "panel" }, h("h3", {}, `Torneo de ${yo().name}`), h("p", {}, `Venciste a ${g} de ${n}. Elegí a tu rival y después una canción. Con dos vencidos se abre el escalón que sigue.`), h("div", { c: "xp" }, h("i", { style: `width:${g / Math.max(1, n) * 100}%` })), h("p", { c: "min" }, "Son personajes inventados. Sus puntajes los calcula la app: no son de personas reales.")), h("div", { c: "torre" }, torreV(t, r => { set({ rival: r.id }); toast(`${r.n} te espera. ¡Elegí la canción!`); irA("buscar") })));
    }
    const s = v.querySelector(".sub"); if (s && !s.querySelector(".tor")) s.append(h("button", { c: "tor" + (rkv === "torneo" ? " on" : ""), onclick: () => { rkv = "torneo"; ranking() } }, KW("diana"), "Torneo"));
  };
}

/* durante el tema: el rival suma a la par y se ve quién va ganando */
RIV.arma = () => {
  const v = $("#rival"); if (v) v.remove(); RIV.v = null; const r = song && song.rival; if (!r || S.modo === "tocar") return; const ns = []; for (const l of song.lines) for (const n of l.notes) if (n.p != null) ns.push([n.s, n.e]); if (!ns.length) return; ns.sort((a, b) => a[0] - b[0]); let a = 0; const ac = ns.map(n => a += n[1] - n[0]);
  RIV.v = { r, ns, ac, tot: a, va: null, i: 0, t: 0 }; $("#sing").classList.toggle("solo1", jug.length < 2); $("#sing").append(h("div", { id: "rival" }, rivCara(r, "normal", "respira", 58), h("div", {}, h("b", {}, r.n), h("span", {}, "0"), h("small", {}, "")), h("em", {})));
};
RIV.pts = t => { const q = RIV.v; while (q.i < q.ns.length && q.ns[q.i][1] < t) q.i++; while (q.i > 0 && q.ns[q.i - 1][1] > t) q.i--; const n = q.ns[q.i], b = q.i ? q.ac[q.i - 1] : 0, x = (b + (n && t > n[0] ? Math.min(t, n[1]) - n[0] : 0)) / q.tot; return q.r.s * clamp(x + .035 * Math.sin(x * 19 + q.r.s) * Math.sin(Math.PI * x), 0, 1) };
RIV.dice = t => { const e = $("#rival em"); if (!e) return; e.textContent = t; e.classList.add("va"); clearTimeout(RIV.td); RIV.td = setTimeout(() => e.classList.remove("va"), 3200) };
const PASO = ["¡Ey! ¿De dónde saliste?", "Suerte de principiante.", "Bueno, bueno, bueno…", "Permiso, estaba yo."], VUELVE = ["Con permiso, paso.", "¿Te saludo desde acá?", "Nos vemos en el estribillo.", "Tranqui, es práctica."];
RIV.tick = m => {
  const q = RIV.v, e = $("#rival"); if (!q || !e || !m.sc) return; const T = performance.now(); if (T - q.t < 260) return; q.t = T; const yoP = Math.max(...m.sc), su = Math.round(RIV.pts(m.p)), d = yoP - su, va = d > 25 ? 1 : d < -25 ? -1 : 0; e.querySelector("span").textContent = num(su); e.querySelector("small").textContent = va === 0 ? "cabeza a cabeza" : va > 0 ? `le ganás por ${num(d)}` : `te gana por ${num(-d)}`; e.className = va > 0 ? "gano" : va < 0 ? "pierdo" : "";
  if (va && va !== q.va) { if (q.va !== null && T - RIV.ult > 9000) { RIV.ult = T; RIV.dice(uno(va > 0 ? PASO : VUELVE)); if (q.r.t === "r") e.querySelector("img").src = CHIBI.url(q.r.id, va > 0 ? "susto" : "lentes") } q.va = va }
};
{ const t = H.t; H.t = m => { t(m); RIV.tick(m) }; const f = H.ready; H.ready = m => { f(m); if (cur && song && song.id === m.song.id) RIV.arma() }; const q = quit; quit = () => { const v = $("#rival"); v && v.remove(); RIV.v = null; q() } }

/* resultado: cómo salió el duelo, a quién superaste y quién sigue */
const dueloRes = r => {
  const d = r.duelo; if (!d) return null; const x = d.rival, fila = (y, c) => h("div", { c: "frow " + c }, rivCara(y, c === "yo" ? "feliz" : c === "me" ? "llora" : "lentes", "", 44), h("span", {}, y.n, y.t === "p" ? h("small", {}, " récord de esta compu") : y.t === "m" ? h("small", {}, " puntaje real del mundo") : null), h("b", {}, num(y.s)));
  return h("div", { c: "duelo" }, x ? h("div", { c: "versus " + (d.gano ? "gano" : "pierdo") }, rivCara(x, d.gano ? "llora" : "lentes", d.gano ? "tiembla" : "baila", 96), h("div", {}, h("b", {}, d.gano ? `¡Le ganaste a ${x.n}!` : `${x.n} te ganó por ${num(x.s - r.score)}`), x.gana ? h("p", {}, `«${d.gano ? x.pierde : x.gana}»`) : null, d.nuevo ? h("small", {}, "Rival vencido" + (d.abre ? ` · se abrió «${d.abre}»` : "")) : null)) : null,
    h("h4", {}, d.n ? `Superaste a ${d.n} de ${d.de} en este tema` : "Todavía no superaste a nadie en este tema"), h("div", { c: "escalera" }, d.mas.slice(0, 2).reverse().map(y => fila(y, "ma")), h("div", { c: "frow yo" }, AVA.el(S.profiles.find(p => p.id === r.pid), "feliz", "", 44), h("span", {}, "Vos"), h("b", {}, num(r.score))), [...d.menos].reverse().slice(0, 3).map(y => fila(y, "me"))),
    d.mas[0] ? h("p", { c: "min" }, `Te faltan ${num(d.mas[0].s - r.score + 1)} puntos para pasar a ${d.mas[0].n}.`) : h("p", { c: "min" }, "No queda nadie arriba. Esto ya es un problema para ellos."));
};
