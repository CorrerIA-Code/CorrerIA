// No computador, os cartões em duas colunas sem buraco (o mosaico), e as setas de quem passa da largura. Mixed into <cronologia-app>.
const MOSAIC_ROW = 2; // A linha da grade do mosaico do Agora, em px
const MOSAIC_GAP = 18; // o vão entre os cartões (a margem de baixo de cada um)
const ARROW_BORDER = 19; // A seta de um cartão que fecha, da borda direita dele (a borda e o respiro de 18 px)

export const MosaicMixin = (Base) => class extends Base {
  /** Rola a caixa que rola (o main, ou o corpo da janela) para o título tocado voltar a y0. */
  _noSkip() {
    const s = this._segura;
    if (!s) return;
    if (!s.el.isConnected || performance.now() > s.ate) {
      this._segura = null;
      this._trimSlack();
      return;
    }
    const d = Math.round(s.el.getBoundingClientRect().top - s.y0);
    if (Math.abs(d) < 2) return;
    for (let p = s.el.parentElement; p; p = p.parentElement) {
      const o = getComputedStyle(p).overflowY;
      if ((o === "auto" || o === "scroll") && p.scrollHeight > p.clientHeight) {
        // No fim da página, fechar um cartão encurta a página e a rolagem não passa do fim; a folga embaixo dá o espaço que falta para o título
        // ficar no lugar
        const missing = p.scrollTop + d - (p.scrollHeight - p.clientHeight);
        if (missing > 0) this._slack(p, (p._folgaPx || 0) + missing);
        p.scrollTop += d;
        return;
      }
    }
    window.scrollBy(0, d);
  }

  /** A folga embaixo da caixa que rola (o padding de baixo), px a mais; 0 tira. */
  _slack(p, px) {
    if (p._folgaBase == null) p._folgaBase = parseFloat(getComputedStyle(p).paddingBottom) || 0;
    p._folgaPx = Math.max(0, Math.round(px));
    if (p._folgaPx) {
      p.style.paddingBottom = `${p._folgaBase + p._folgaPx}px`;
      this._folgaEm = p;
    } else {
      p.style.removeProperty("padding-bottom");
      p._folgaBase = null;
      this._folgaEm = null;
    }
  }

  /**
   * Tira a parte da folga que ficou abaixo da tela (a pessoa rolou para cima, ou o cartão abriu de novo): o que está à vista não se mexe, e o fim da
   * página não fica com um vazio.
   */
  _trimSlack() {
    const p = this._folgaEm;
    if (!p || !p._folgaPx) return;
    // Com o título preso, a folga fica;
    // um desenho no meio (o mosaico, os dados que chegam) não a tira antes da hora. Ela sai quando o título é solto
    const s = this._segura;
    if (s && s.el.isConnected && performance.now() <= s.ate) return;
    const below = Math.floor(p.scrollHeight - p.clientHeight - p.scrollTop);
    if (below > 0) this._slack(p, p._folgaPx - below);
  }

  /**
   * No computador, a .now-grid do Agora é um mosaico. As linhas da grade têm 2 px (MOSAIC_ROW) e cada cartão ocupa as linhas da altura dele com
   * o vão (MOSAIC_GAP, a margem de baixo), então o seguinte entra na coluna mais curta. No fim de cada trecho (até um cartão na largura toda, a
   * Rotina da casa), o último de cada coluna estica até o mais comprido; o fechado não estica. A folhinha e o Resumo são os dois primeiros da grade
   * do Agora; e nela o que ficou sozinho num trecho (.is-wide) também ocupa a largura toda, sem a coluna vazia ao lado.
   */
  _mosaic() {
    // O mesmo mosaico também na .rep-grid dos cartões do Relatório
    if (!this.renderRoot) return;
    // Refazer o mosaico tira as alturas por um instante, e a tela encolhida levava a rolagem do main para o alto; ela volta para onde estava
    const main = this.renderRoot.querySelector("main");
    const scrolling = main ? main.scrollTop : 0;
    const now = this.renderRoot.querySelector(".now-grid");
    if (now) this._mosaicOf(now, true);
    const rel = this.renderRoot.querySelector(".rep-grid");
    if (rel) this._mosaicOf(rel, false);
    if (main && main.scrollTop !== scrolling) main.scrollTop = scrolling;
  }

  _mosaicOf(g, now) {
    const cards = [...g.children];
    cards.forEach((c) => {
      c.style.removeProperty("--mosaic");
      c.classList.remove("is-wide");
    });
    g.style.removeProperty("--folded-h");
    g.classList.remove("mosaic");
    if (now) this._memoFill(false); // A folha do MemorIA medida com as 6 linhas de sempre
    if (!this._desk || getComputedStyle(g).gridTemplateColumns.split(" ").length < 2) return;
    /** As alturas sem esticar. */
    const measure = (whichOnes) => {
      g.classList.add("mosaic", "measuring");
      const hs = whichOnes.map((c) => c.getBoundingClientRect().height);
      g.classList.remove("measuring");
      return hs;
    };
    const alt = measure(cards);
    // Todo fechado com a altura do mais alto dos fechados (o --folded-h, o min-height deles)
    const closeDay = cards.map((c, i) => (c.classList.contains("folded") ? i : -1)).filter((i) => i >= 0);
    if (closeDay.length > 1) {
      const h = Math.max(...closeDay.map((i) => alt[i]));
      g.style.setProperty("--folded-h", `${Math.ceil(h)}px`);
      closeDay.forEach((i) => (alt[i] = h));
    }
    const rows = (a) => Math.max(1, Math.ceil((a + MOSAIC_GAP) / MOSAIC_ROW));
    const span = alt.map(rows);
    cards.forEach((c, i) => c.style.setProperty("--mosaic", span[i]));
    const wid = g.getBoundingClientRect().width;
    const end = (ts) => {
      const last = new Map();
      ts.forEach((i) => {
        const r = cards[i].getBoundingClientRect();
        const x = Math.round(r.left);
        if (!last.has(x) || r.bottom > last.get(x).b) last.set(x, { i, b: r.bottom });
      });
      const max = Math.max(...[...last.values()].map((u) => u.b));
      last.forEach(({ i, b }) => {
        const n = Math.round((max - b) / MOSAIC_ROW);
        if (n > 0 && !cards[i].classList.contains("folded")) cards[i].style.setProperty("--mosaic", span[i] + n);
      });
    };
    // Os trechos pela posição na tela (o dense leva um cartão de depois para o vão de antes do largo)
    const excerpts = () => {
      const speakers = cards.map((c) => c.getBoundingClientRect());
      const wides = speakers.filter((r) => r.width > wid * 0.75).map((r) => r.top);
      const ts = new Map();
      speakers.forEach((r, i) => {
        if (r.width > wid * 0.75) return;
        const t = wides.filter((y) => y <= r.top).length;
        ts.set(t, [...(ts.get(t) || []), i]);
      });
      return ts;
    };
    const sos = now ? [...excerpts().values()].filter((ts) => ts.length === 1).flat() : [];
    sos.forEach((i) => {
      cards[i].classList.add("is-wide");
      span[i] = rows(measure([cards[i]])[0]);
      cards[i].style.setProperty("--mosaic", span[i]);
    });
    excerpts().forEach(end);
    if (now) this._memoFill(true);
  }

  /** O mosaico depois do desenho (uma vez por quadro). */
  _mosaicAfter() {
    if (this._mosPede) return;
    this._mosPede = true;
    requestAnimationFrame(() => {
      this._mosPede = false;
      this._mosaic();
      this._noSkip();
      this._trimSlack();
      this._arrows();
      this._scoreboardFits(); // O placar completo da Tela cheia, grande ou mais baixo
      this._findsFit(); // Os achados do Procurar da Tela cheia, dentro da tela
    });
  }

  /**
   * A seta de cada cartão que fecha (.panel.fold > .fold-head::after) fica a ARROW_BORDER px da borda direita do cartão, em todos. Ela é desenhada no
   * fim do título, e os títulos vão até lugares diferentes (o cartão com o respiro de 18 px, o .chores sem, o .sec-head com 2 px de margem): o
   * --arrow-x de cada título acerta a diferença.
   */
  _arrows() {
    const root = this.renderRoot;
    if (!root || !root.querySelectorAll) return;
    for (const h of root.querySelectorAll(".panel.fold > .fold-head")) {
      const pr = h.parentElement.getBoundingClientRect();
      const hr = h.getBoundingClientRect();
      if (!hr.width) continue;
      const x = `${Math.round(ARROW_BORDER - (pr.right - hr.right))}px`;
      if (h.style.getPropertyValue("--arrow-x") !== x) h.style.setProperty("--arrow-x", x);
    }
  }
};
