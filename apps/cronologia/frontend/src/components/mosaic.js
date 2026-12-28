// No computador, os cartões em duas colunas sem buraco (o mosaico), e as setas de quem passa da largura. Mixed into <cronologia-app>.
const MOSAICO_LINHA = 2; // A linha da grade do mosaico do Agora, em px
const MOSAICO_VAO = 18; // o vão entre os cartões (a margem de baixo de cada um)
const SETA_BORDA = 19; // A seta de um cartão que fecha, da borda direita dele (a borda e o respiro de 18 px)

export const MosaicMixin = (Base) => class extends Base {
  /** Rola a caixa que rola (o main, ou o corpo da janela) para o título tocado voltar a y0. */
  _semPular() {
    const s = this._segura;
    if (!s) return;
    if (!s.el.isConnected || performance.now() > s.ate) {
      this._segura = null;
      this._aparaFolga();
      return;
    }
    const d = Math.round(s.el.getBoundingClientRect().top - s.y0);
    if (Math.abs(d) < 2) return;
    for (let p = s.el.parentElement; p; p = p.parentElement) {
      const o = getComputedStyle(p).overflowY;
      if ((o === "auto" || o === "scroll") && p.scrollHeight > p.clientHeight) {
        // No fim da página, fechar um cartão encurta a página e a rolagem não passa do fim; a folga embaixo dá o espaço que falta para o título
        // ficar no lugar
        const falta = p.scrollTop + d - (p.scrollHeight - p.clientHeight);
        if (falta > 0) this._folga(p, (p._folgaPx || 0) + falta);
        p.scrollTop += d;
        return;
      }
    }
    window.scrollBy(0, d);
  }

  /** A folga embaixo da caixa que rola (o padding de baixo), px a mais; 0 tira. */
  _folga(p, px) {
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
  _aparaFolga() {
    const p = this._folgaEm;
    if (!p || !p._folgaPx) return;
    // 1.209.5 (o cr_sempular vermelho só no GitHub, com a folga vazia logo depois de fechar): com o título preso, a folga fica;
    // um desenho no meio (o mosaico, os dados que chegam) não a tira antes da hora. Ela sai quando o título é solto
    const s = this._segura;
    if (s && s.el.isConnected && performance.now() <= s.ate) return;
    const abaixo = Math.floor(p.scrollHeight - p.clientHeight - p.scrollTop);
    if (abaixo > 0) this._folga(p, p._folgaPx - abaixo);
  }

  /**
   * No computador, a .now-grade do Agora é um mosaico. As linhas da grade têm 2 px (MOSAICO_LINHA) e cada cartão ocupa as linhas da altura dele com
   * o vão (MOSAICO_VAO, a margem de baixo), então o seguinte entra na coluna mais curta. No fim de cada trecho (até um cartão na largura toda, a
   * Rotina da casa), o último de cada coluna estica até o mais comprido; o fechado não estica. A folhinha e o Resumo são os dois primeiros da grade
   * do Agora; e nela o que ficou sozinho num trecho (.larga) também ocupa a largura toda, sem a coluna vazia ao lado.
   */
  _mosaico() {
    // O mesmo mosaico também na .rep-grade dos cartões do Relatório
    if (!this.renderRoot) return;
    // Refazer o mosaico tira as alturas por um instante, e a tela encolhida levava a rolagem do main para o alto; ela volta para onde estava
    const main = this.renderRoot.querySelector("main");
    const rolagem = main ? main.scrollTop : 0;
    const agora = this.renderRoot.querySelector(".now-grade");
    if (agora) this._mosaicoDe(agora, true);
    const rel = this.renderRoot.querySelector(".rep-grade");
    if (rel) this._mosaicoDe(rel, false);
    if (main && main.scrollTop !== rolagem) main.scrollTop = rolagem;
  }

  _mosaicoDe(g, agora) {
    const cards = [...g.children];
    cards.forEach((c) => {
      c.style.removeProperty("--mos");
      c.classList.remove("larga");
    });
    g.style.removeProperty("--fechada-h");
    g.classList.remove("mosaico");
    if (agora) this._memoEncher(false); // A folha do MemorIA medida com as 6 linhas de sempre
    if (!this._desk || getComputedStyle(g).gridTemplateColumns.split(" ").length < 2) return;
    /** As alturas sem esticar. */
    const medir = (quais) => {
      g.classList.add("mosaico", "medindo");
      const hs = quais.map((c) => c.getBoundingClientRect().height);
      g.classList.remove("medindo");
      return hs;
    };
    const alt = medir(cards);
    // Todo fechado com a altura do mais alto dos fechados (o --fechada-h, o min-height deles)
    const fech = cards.map((c, i) => (c.classList.contains("fechada") ? i : -1)).filter((i) => i >= 0);
    if (fech.length > 1) {
      const h = Math.max(...fech.map((i) => alt[i]));
      g.style.setProperty("--fechada-h", `${Math.ceil(h)}px`);
      fech.forEach((i) => (alt[i] = h));
    }
    const linhas = (a) => Math.max(1, Math.ceil((a + MOSAICO_VAO) / MOSAICO_LINHA));
    const span = alt.map(linhas);
    cards.forEach((c, i) => c.style.setProperty("--mos", span[i]));
    const larg = g.getBoundingClientRect().width;
    const fim = (ts) => {
      const ult = new Map();
      ts.forEach((i) => {
        const r = cards[i].getBoundingClientRect();
        const x = Math.round(r.left);
        if (!ult.has(x) || r.bottom > ult.get(x).b) ult.set(x, { i, b: r.bottom });
      });
      const max = Math.max(...[...ult.values()].map((u) => u.b));
      ult.forEach(({ i, b }) => {
        const n = Math.round((max - b) / MOSAICO_LINHA);
        if (n > 0 && !cards[i].classList.contains("fechada")) cards[i].style.setProperty("--mos", span[i] + n);
      });
    };
    // Os trechos pela posição na tela (o dense leva um cartão de depois para o vão de antes do largo)
    const trechos = () => {
      const caixas = cards.map((c) => c.getBoundingClientRect());
      const largos = caixas.filter((r) => r.width > larg * 0.75).map((r) => r.top);
      const ts = new Map();
      caixas.forEach((r, i) => {
        if (r.width > larg * 0.75) return;
        const t = largos.filter((y) => y <= r.top).length;
        ts.set(t, [...(ts.get(t) || []), i]);
      });
      return ts;
    };
    const sos = agora ? [...trechos().values()].filter((ts) => ts.length === 1).flat() : [];
    sos.forEach((i) => {
      cards[i].classList.add("larga");
      span[i] = linhas(medir([cards[i]])[0]);
      cards[i].style.setProperty("--mos", span[i]);
    });
    trechos().forEach(fim);
    if (agora) this._memoEncher(true);
  }

  /** O mosaico depois do desenho (uma vez por quadro). */
  _mosaicoDepois() {
    if (this._mosPede) return;
    this._mosPede = true;
    requestAnimationFrame(() => {
      this._mosPede = false;
      this._mosaico();
      this._semPular();
      this._aparaFolga();
      this._setas();
      this._placarCabe(); // O placar completo da Tela cheia, grande ou mais baixo
      this._achadosCabem(); // Os achados do Procurar da Tela cheia, dentro da tela
    });
  }

  /**
   * A seta de cada cartão que fecha (.panel.dobra > .fold-head::after) fica a SETA_BORDA px da borda direita do cartão, em todos. Ela é desenhada no
   * fim do título, e os títulos vão até lugares diferentes (o cartão com o respiro de 18 px, o .chores sem, o .sec-head com 2 px de margem): o
   * --seta-x de cada título acerta a diferença.
   */
  _setas() {
    const raiz = this.renderRoot;
    if (!raiz || !raiz.querySelectorAll) return;
    for (const h of raiz.querySelectorAll(".panel.dobra > .fold-head")) {
      const pr = h.parentElement.getBoundingClientRect();
      const hr = h.getBoundingClientRect();
      if (!hr.width) continue;
      const x = `${Math.round(SETA_BORDA - (pr.right - hr.right))}px`;
      if (h.style.getPropertyValue("--seta-x") !== x) h.style.setProperty("--seta-x", x);
    }
  }
};
