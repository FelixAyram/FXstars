"use strict";
/* Sorpresas escondidas. Los dibujos y sonidos son propios: guiños, no copias. */
const HUEVO = (() => {
  const gato = `<svg viewBox="0 0 120 100"><path d="M26 92Q18 40 34 32L30 8l18 14h24L90 8l-4 24q16 8 8 60Z" fill="#2b2430"/><ellipse cx="47" cy="42" rx="7" ry="8" fill="#e8d25a"/><ellipse cx="73" cy="42" rx="7" ry="8" fill="#e8d25a"/><path d="M47 36v12M73 36v12" stroke="#2b2430" stroke-width="4"/><path d="M56 54h8l-4 4Z" fill="#eb9db3"/><path d="M36 58l-22-4M36 63l-22 3M84 58l22-4M84 63l22 3" stroke="#8a7f92" stroke-width="1.500"/><ellipse class="p1" cx="46" cy="78" rx="11" ry="9" fill="#4a4052"/><ellipse class="p2" cx="74" cy="78" rx="11" ry="9" fill="#4a4052"/></svg>`;
  const L = {
    67: ["<span>🫴</span><span>🫴</span>", "siiix seveeen", "i67"], aura: ["🗿✨", "+1000 de aura"], sinaura: ["🗿💨", "−1000 de aura"], fuego: ["🐶☕🔥", "todo está bien"], cortisol: ["📈😵‍💫", "holy cortisol spike"], nacer: ["🐣", "hola, acabo de nacer"],
    gato: [gato, "clap… clap… clap…"], ew: ["🧚💅", "eww, no"], tres: ["🕒👁️", "¿qué hacés cantando a las 3 AM?"], npc: ["🧍", "[ personaje secundario sin diálogo ]"], dano: ["💔", "daño emocional"], croto: ["📱", "hello, croto"], retro: ["📸", "2026 es el nuevo 2016"], pasto: ["🌱", "andá a tocar pasto (te queremos)"], perdon: ["🎤😔", "sorry… sorry… sorry…"]
  }; let ult = 0, ya = new Set();
  /* Nocturno op. 9 n.º 2 de Chopin (dominio público), en caja musical, para las caídas con estilo */
  const nocturno = () => { if (!S.fx) return; const v = INS.vol(); INS.vol(S.fx * .8); let t = 0; for (const [m, d] of [[70, .4], [79, 1.1], [77, .25], [79, .25], [77, .6], [75, .85], [70, .4], [79, .55], [72, .3], [84, .6], [79, .3], [82, 1.2]]) { INS.toca(m, t, .7, Math.max(.7, d * 1.4), "caja"); t += d } setTimeout(() => INS.vol(v), t * 1000 + 900) };
  const F = (k, unaVez = true) => { const T = Date.now(); if (unaVez && ya.has(k) || T - ult < 5000) return false; ult = T; ya.add(k); const [i, t, c] = L[k], e = h("div", { c: "huevo " + (c || "") }, h("i"), t); e.firstChild.innerHTML = i; document.body.append(e); setTimeout(() => e.remove(), 3700); return true };
  let malos = 0, buenos = 0, mudos = 0, antes = {}, rei = {};
  F.verso = m => {
    for (const l of m.ln || []) { if (l.t < .6) continue; malos = l.g <= 1 ? malos + 1 : 0; mudos = l.g === 0 ? mudos + 1 : 0; const b0 = buenos; buenos = l.g === 6 ? buenos + 1 : 0; if (mudos === 5) F("npc"); else if (malos === 4 && !mudos) F("fuego"); if (buenos === 3) F("aura"); else if (b0 >= 3 && l.g <= 2) F("sinaura") }
    for (const e of m.nt || []) { if ((antes[e.pl] || 0) >= 25 && !e.c) F("dano"); antes[e.pl] = e.c }
  };
  F.empieza = v => { malos = buenos = mudos = 0; antes = {}; rei[v.id] = (rei[v.id] || 0) + 1; const hr = new Date().getHours(); if (rei[v.id] === 4) F("pasto"); else if (hr === 3) F("tres"); else if (/2016/.test(v.title || "")) F("retro"); else if (/\bsorry\b/i.test(v.title || "")) F("perdon") };
  F.final = (m, ok) => { const r = m.res.reduce((a, b) => b.score > a.score ? b : a); setTimeout(() => { if ($("#res").hidden) return; if (/67$/.test(String(r.score)) || Math.round(r.acc) === 67) F("67", false); else if (!ok && r.pasa - r.score < 250) { F("gato", false); nocturno() } else if (!ok && r.score < 400) F("cortisol") }, 6500) };
  let toques = []; F.hada = () => { const T = Date.now(); toques = toques.filter(t => T - t < 3000).concat(T); if (toques.length > 6) { toques = []; F("ew", false) } };
  F.texto = q => { const t = q.toLowerCase(); if (/\b(67|six ?seven|seis siete)\b/.test(t)) return F("67", false); if (/\baura\b/.test(t)) return F("aura", false); if (/\b2016\b/.test(t)) return F("retro"); if (/\bcroto\b|motorola/.test(t)) return F("croto", false) };
  return F;
})();
