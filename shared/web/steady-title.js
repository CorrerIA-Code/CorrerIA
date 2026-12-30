/* O título do cartão que fecha ou abre fica no mesmo lugar da tela. O modelo é o _noSkip da CronologIA 1.209.5.

   Arquivo igual no ResolvIA, no MemorIA e no EconomIA. Sem exportar nada: num app com módulos, `import "./steady-title.js"`; numa página comum, <script
   src="steady-title.js">. Os dois põem window.semPular, e o app chama no toque do título:

   semPular.segurar(titulo)   antes de fechar ou abrir o cartão (guarda onde o título está na tela)
   semPular.acertar()         depois (e o arquivo acerta de novo nos dois quadros seguintes e a cada rolagem)

   No meio da página, o que muda fica abaixo do título e nada se mexe. No fim da página, fechar um cartão encurta a página, e o navegador corta a
   rolagem: o título desce. Aí entra a folga embaixo da caixa que rola (o padding de baixo), só o que falta para o título voltar ao lugar. O título
   fica preso por 1 s (o que chega depois, como os dados ou um desenho do app, também é acertado); depois, a folga que ficou abaixo da tela sai, e
   sai também quando a pessoa rola para cima. A roda, o dedo na tela e um toque em outro lugar soltam o título na hora. No Abrir tudo e no Fechar
   tudo, que tocam em todos os títulos de uma vez, vale o primeiro: o botão fica no lugar. */
(() => {
  if (window.semPular) return;
  const STUCK_MS = 1000;
  let s = null; // o título preso: {el, y0, ate, p}
  let leeway = null; // {p, c, alvo, base, px}: a caixa que rola, quem leva o padding, quem avisa a rolagem
  let batch = false;
  let releaseT = 0;

  const isPage = (p) => p === document.scrollingElement || p === document.documentElement || p === document.body;
  /** A caixa que rola em volta do título, atravessando o Shadow DOM dos apps em Lit; sem nenhuma, a página. */
  function boxOf(el) {
    const above = (n) => n.parentElement || (n.parentNode && n.parentNode.host) || null;
    for (let n = above(el); n && !isPage(n); n = above(n)) {
      const o = getComputedStyle(n).overflowY;
      if ((o === "auto" || o === "scroll") && n.scrollHeight > n.clientHeight) return n;
    }
    return document.scrollingElement || document.documentElement;
  }
  const targetOf = (p) => (isPage(p) ? window : p);
  const stuck = () => !!s && s.el.isConnected && performance.now() <= s.ate;

  function putSlack(p, px) {
    if (leeway && leeway.p !== p) removeSlack();
    if (!leeway) {
      const c = isPage(p) ? document.body : p;
      leeway = { p, c, alvo: targetOf(p), base: parseFloat(getComputedStyle(c).paddingBottom) || 0, px: 0 };
      leeway.alvo.addEventListener("scroll", onScroll, { passive: true });
    }
    leeway.px = Math.max(0, Math.round(px));
    if (leeway.px) leeway.c.style.paddingBottom = `${leeway.base + leeway.px}px`;
    else removeSlack();
  }
  function removeSlack() {
    if (!leeway) return;
    leeway.c.style.removeProperty("padding-bottom");
    if (!(s && s.alvo === leeway.alvo)) leeway.alvo.removeEventListener("scroll", onScroll);
    leeway = null;
  }
  /** A parte da folga que ficou abaixo da tela sai (o que está à vista não se mexe); com o título preso, fica. */
  function trim() {
    if (!leeway || stuck()) return;
    const p = leeway.p;
    const below = Math.floor(p.scrollHeight - p.clientHeight - p.scrollTop);
    if (below > 0) putSlack(p, leeway.px - below);
  }
  function release() {
    if (!s) return;
    if (s.alvo !== (leeway && leeway.alvo)) s.alvo.removeEventListener("scroll", onScroll);
    s = null;
    clearTimeout(releaseT);
    trim();
  }
  /** Rola a caixa para o título voltar ao lugar de quando foi tocado; no fim da página, com a folga que falta. */
  function fixUp() {
    if (!s) return;
    if (!stuck()) return release();
    const d = Math.round(s.el.getBoundingClientRect().top - s.y0);
    if (Math.abs(d) < 2) return;
    const p = s.p;
    const missing = p.scrollTop + d - (p.scrollHeight - p.clientHeight);
    if (missing > 0) putSlack(p, (leeway && leeway.p === p ? leeway.px : 0) + missing);
    p.scrollTop += d;
  }
  function onScroll() {
    fixUp();
    trim();
  }
  function hold(el) {
    if (!el || !el.getBoundingClientRect || batch) return;
    batch = true;
    queueMicrotask(() => (batch = false));
    if (s) release();
    const p = boxOf(el);
    s = { el, y0: el.getBoundingClientRect().top, ate: performance.now() + STUCK_MS, p, alvo: targetOf(p) };
    s.alvo.addEventListener("scroll", onScroll, { passive: true });
    clearTimeout(releaseT);
    releaseT = setTimeout(release, STUCK_MS + 50);
    requestAnimationFrame(() => {
      fixUp();
      requestAnimationFrame(fixUp);
    });
  }
  for (const ev of ["wheel", "touchmove", "pointerdown"]) window.addEventListener(ev, () => s && release(), { capture: true, passive: true });
  window.semPular = { segurar: hold, acertar: fixUp, solta: release, _state: () => ({ s, folga: leeway }) };
})();
