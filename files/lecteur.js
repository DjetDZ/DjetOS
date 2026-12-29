/* La liseuse : met un chapitre en pages, tourne, cherche, surligne. Injecté par djet-bibliotheque. */
(function () {
  if (window.djet) return;
  const dit = m => window.webkit.messageHandlers.djet.postMessage(JSON.stringify(m));
  const S = () => document.scrollingElement, sens = () => getComputedStyle(document.body).direction === "rtl" ? -1 : 1;
  const enPages = () => document.documentElement.classList.contains("djet-pages");
  const BL = "p,li,h1,h2,h3,h4,h5,h6,blockquote,dd,dt,pre,td,figcaption";
  let total = 1, page = 0, ici = null;
  const textes = () => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); const r = []; let n, o = 0; while ((n = w.nextNode())) { r.push([n, o]); o += n.length; } return r; };
  const plat = t => Array.from(t, c => c.normalize("NFD")[0].toLowerCase()[0] || " ").join("");
  function mesure() {
    total = Math.max(1, enPages() ? Math.round(S().scrollWidth / innerWidth) : Math.ceil(S().scrollHeight / innerHeight));
    page = Math.min(total - 1, Math.max(0, enPages() ? Math.round(Math.abs(S().scrollLeft) / innerWidth) : Math.round(S().scrollTop / innerHeight)));
  }
  /* le premier mot de la page : on y revient quand la fenêtre ou les lettres changent */
  function debut() {
    const m = parseFloat(getComputedStyle(document.body).paddingLeft) || 0, x = sens() > 0 ? m + 3 : innerWidth - m - 3;
    for (let y = 40; y < innerHeight; y += 12) for (const dx of [0, 40, 120]) { const r = document.caretRangeFromPoint(x + sens() * dx, y); if (r && r.startContainer.nodeType === 3 && r.startContainer.data.trim()) { const n = r.startContainer, o = Math.min(r.startOffset, n.length - 1), q = new Range(); q.setStart(n, o); q.setEnd(n, o + 1); const b = q.getClientRects()[0]; if (b && b.left >= -2 && b.right <= innerWidth + 2) return q; } }
    return null;
  }
  function etat() { mesure(); if (enPages()) ici = debut(); dit({ page, total }); }
  function va(n) { mesure(); n = Math.min(total - 1, Math.max(0, n)); if (enPages()) S().scrollLeft = sens() * n * innerWidth; else scrollTo(0, n * innerHeight); etat(); }
  function vers(r) { if (!r) return; if (enPages()) { const x = (r.left + r.right) / 2; va(Math.floor((Math.abs(S().scrollLeft) + (sens() > 0 ? r.left + 2 : innerWidth - r.right + 2)) / innerWidth)); } else { S().scrollTop += r.top - innerHeight / 4; etat(); } }
  /* le moteur oublie parfois d'effacer l'ancien surlignage : on fait repeindre la page */
  function pose(nom, h) { CSS.highlights.delete(nom); if (h) CSS.highlights.set(nom, h); const b = document.body.style; b.opacity = b.opacity === "0.999" ? "1" : "0.999"; }
  function marques(nom, L) {
    if (!window.Highlight) return; const h = new Highlight(), T = textes();
    for (const [a, b] of L) { const r = new Range(); let d = 0; for (const [n, o] of T) { if (!d && a < o + n.length) { r.setStart(n, Math.max(0, a - o)); d = 1; } if (d && b <= o + n.length) { r.setEnd(n, b - o); d = 2; break; } } if (d === 2) h.add(r); }
    pose(nom, h); return h;
  }
  const premier = () => { for (const e of document.querySelectorAll(BL)) { const r = e.getClientRects(); for (const q of r) if (q.width && q.left >= -2 && q.left < innerWidth && q.bottom > 0 && q.top < innerHeight) return e; } return null; };
  window.djet = {
    regle(css, pages) { const e = ici; let s = document.getElementById("djet-style"); if (!s) { s = document.createElementNS("http://www.w3.org/1999/xhtml", "style"); s.id = "djet-style"; (document.head || document.documentElement).appendChild(s); } s.textContent = css; document.documentElement.classList.toggle("djet-pages", pages); void document.body.offsetWidth; if (e && djet.pret) vers(e.getClientRects()[0]); else etat(); djet.pret = 1; },
    va, tourne(d) { mesure(); const n = page + d; if (n < 0 || n >= total) dit({ bord: d }); else va(n); },
    part(f) { mesure(); va(Math.round(f * (total - 1))); },
    ancre(i) { const e = document.getElementById(i) || document.getElementsByName(i)[0]; if (e) vers(e.getClientRects()[0] || e.getBoundingClientRect()); else va(0); },
    trouve(q, n) { const T = textes(), t = plat(T.map(x => x[0].data).join("")), k = plat(q), L = []; let i = -1; while (k && (i = t.indexOf(k, i + 1)) >= 0 && L.length < 500) L.push([i, i + k.length]); const h = marques("djet-trouve", L); if (h && h.size) vers([...h][Math.min(n || 0, h.size - 1)].getClientRects()[0]); return L.length; },
    surligne(L) { marques("djet-marque", L); },
    choix() { const s = getSelection(); if (!s.rangeCount || s.isCollapsed) return; const r = s.getRangeAt(0); let a = -1, b = -1; for (const [n, o] of textes()) { if (n === r.startContainer) a = o + r.startOffset; if (n === r.endContainer) b = o + r.endOffset; } dit({ marque: [a, b], texte: s.toString().slice(0, 600) }); s.removeAllRanges(); },
    paroles() { const p = premier(), E = [...document.querySelectorAll(BL)].filter(e => !e.querySelector(BL)); const i = Math.max(0, E.findIndex(e => e === p || (p && p.contains(e)))); djet.lus = E; dit({ paroles: E.slice(i).map((e, j) => [i + j, e.innerText.replace(/\s+/g, " ").trim()]).filter(x => x[1]) }); },
    lit(i) { if (!window.Highlight) return; if (i < 0 || !djet.lus || !djet.lus[i]) { pose("djet-lu"); return; } const r = new Range(); r.selectNodeContents(djet.lus[i]); pose("djet-lu", new Highlight(r)); const q = r.getClientRects()[0]; if (q && (enPages() ? q.left < 0 || q.left >= innerWidth : q.top < 0 || q.bottom > innerHeight)) vers(q); },
  };
  let bas = null;
  addEventListener("mousedown", e => { bas = [e.clientX, e.clientY]; }, true);
  addEventListener("mouseup", e => { setTimeout(() => {
    const t = getSelection().toString().trim(); if (t) { dit({ choisi: t.slice(0, 600) }); return; } dit({ choisi: "" });
    if (!enPages() || e.button || !bas || Math.hypot(e.clientX - bas[0], e.clientY - bas[1]) > 6 || e.target.closest("a")) return;
    const x = e.clientX / innerWidth; if (x > .7) djet.tourne(sens()); else if (x < .3) djet.tourne(-sens());
  }, 0); }, true);
  let roue = 0; addEventListener("wheel", e => { if (!enPages() || e.ctrlKey) return; e.preventDefault(); const t = Date.now(); if (t - roue < 180) return; roue = t; djet.tourne((e.deltaY || e.deltaX) > 0 ? 1 : -1); }, { passive: false });
  addEventListener("scroll", () => { if (!enPages()) { clearTimeout(window._dj); window._dj = setTimeout(etat, 200); } });
  let gr = 0; addEventListener("resize", () => { clearTimeout(gr); gr = setTimeout(() => dit({ large: innerWidth }), 80); });
  dit({ pret: 1 });
})();
