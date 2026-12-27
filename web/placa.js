/* antes de dibujar nada: ¿hay placa de video, o todo lo dibuja el procesador? Va en <html> porque las clases de <body> cambian con cada pantalla */
const PLACA = (() => {
  let n = ""; try { const g = document.createElement("canvas").getContext("webgl", { powerPreference: "low-power" }), d = g && g.getExtension("WEBGL_debug_renderer_info"); n = d ? String(g.getParameter(d.UNMASKED_RENDERER_WEBGL)) : ""; const l = g && g.getExtension("WEBGL_lose_context"); if (l) l.loseContext() } catch (e) { console.error(e) }
  const lenta = /swiftshader|llvmpipe|software|basic render/i.test(n) && !window.CONLUZ || /[?&]lenta/.test(location.search); if (lenta) document.documentElement.classList.add("lenta");
  console.log((lenta ? "sin placa de video, modo liviano: " : "placa: ") + n); return { n, lenta };
})();
/* en modo liviano, cada dibujo del inicio se pinta una sola vez con el procesador y queda como foto: así la placa simulada no compila un programa por degradé */
if (PLACA.lenta) (() => {
  const DEF = {}, P = ["fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "opacity", "display", "stop-color", "stop-opacity"], D = ".tab.on,header,#dock,#hada";
  const foto = async s => {
    s.dataset.foto = "1"; const b = s.getBoundingClientRect(), w = Math.round(s.clientWidth || b.width), a = Math.round(s.clientHeight || b.height); if (!w || !a) { delete s.dataset.foto; return }
    try {
      const c = s.cloneNode(true), A = [s, ...s.querySelectorAll("*")], B = [c, ...c.querySelectorAll("*")]; A.forEach((e, i) => { const q = getComputedStyle(e); for (const p of P) { const v = q.getPropertyValue(p); if (v) B[i].style.setProperty(p, v.replace(/url\("[^"#]*#/, 'url("#')) } });
      c.querySelectorAll("[id]").forEach(e => { DEF[e.id] = DEF[e.id] || e.cloneNode(true) });      // un dibujo puede usar el degradé de otro
      const trae = x => { for (const q of x.match(/url\((&quot;|["'])?#[^)"'&]+/g) || []) { const id = q.split("#")[1]; if ([...c.querySelectorAll("[id]")].some(e => e.id === id)) continue; const d = DEF[id] || document.getElementById(id); if (d) { const n = c.insertBefore(d.cloneNode(true), c.firstChild); trae(n.outerHTML) } } }; trae(c.outerHTML);
      const m = Math.round(w * .12), k = Math.min(devicePixelRatio || 1, 2), v = s.viewBox.baseVal, vw = v && v.width || w, vh = v && v.height || a, vx = v && v.x || 0, vy = v && v.y || 0, e = Math.min(w / vw, a / vh), mx = (w / e - vw) / 2 + m / e, my = (a / e - vh) / 2 + m / e;      // con margen: varios dibujos se salen de su caja
      c.setAttribute("xmlns", "http://www.w3.org/2000/svg"); c.setAttribute("viewBox", [vx - mx, vy - my, vw + 2 * mx, vh + 2 * my].join(" ")); c.setAttribute("width", (w + 2 * m) * k); c.setAttribute("height", (a + 2 * m) * k); c.removeAttribute("style"); c.style.color = getComputedStyle(s).color;
      const im = new Image(); im.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(c)); await im.decode(); if (!s.isConnected) return;
      const cv = document.createElement("canvas"); cv.width = (w + 2 * m) * k; cv.height = (a + 2 * m) * k; cv.getContext("2d", { willReadFrequently: true }).drawImage(im, 0, 0, cv.width, cv.height);
      s.style.width = w + "px"; s.style.height = a + "px"; s.style.background = `url(${cv.toDataURL()}) 50% 50%/${w + 2 * m}px ${a + 2 * m}px no-repeat`; s.style.backgroundOrigin = "border-box"; s.textContent = ""; s.dataset.foto = "2";
    } catch (e) { s.dataset.foto = "3"; console.warn("dibujo sin convertir", e) }
  };
  const VI = {}, figura = async i => {      // los personajes ya son imágenes, pero vectoriales
    const o = i.src, b = i.getBoundingClientRect(), k = Math.min(devicePixelRatio || 1, 2); if (!b.width) return; i.dataset.foto = "1";
    try { const c = o + "|" + Math.round(b.width); if (!VI[c]) { await i.decode(); const cv = document.createElement("canvas"); cv.width = Math.ceil(b.width * k); cv.height = Math.ceil(b.height * k); cv.getContext("2d", { willReadFrequently: true }).drawImage(i, 0, 0, cv.width, cv.height); VI[c] = cv.toDataURL() } if (i.src === o) i.src = VI[c]; i.dataset.foto = "2" } catch (e) { i.dataset.foto = "3"; console.warn("figura sin convertir", e) }
  };
  let ya = 0; const mira = () => { ya = 0; document.querySelectorAll(D).forEach(z => z.querySelectorAll("svg:not([data-foto])").forEach(foto)); document.querySelectorAll(D).forEach(z => z.querySelectorAll('img[src^="data:image/svg"]').forEach(i => { if (i.dataset.foto !== "1" && i.dataset.foto !== "3") figura(i) })) };
  new MutationObserver(() => { if (!ya) { ya = 1; Promise.resolve().then(mira) } }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["src"] });
})();
