// A busca rápida: o campo fica sempre no alto da lista, com a lupa dentro, e filtra enquanto se escreve, sem acento nem maiúscula; o X (só com algo
// escrito) limpa, e a lista volta inteira. Arquivo igual nos três apps em Lit. Quem usa guarda a busca em this._busca ({chave:
// texto}, uma propriedade reativa) e chama _searchLeft ao trocar de tela.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.star || "")}</svg>`;

/** O texto para comparar: sem acento, minúsculo, os espaços juntos. */
export const fold = (t) =>
  String(t == null ? "" : t)
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();

// o PADROES.md, «Espaçamentos»: 18 px entre a busca e o que vem embaixo, o mesmo vão entre os blocos de uma tela
export const searchStyles = `
  .search-quick { display: flex; align-items: center; position: relative; margin: 0 0 18px; }
  .search-quick > .i { position: absolute; left: 14px; top: 50%; transform: translateY(-50%); width: 18px; height: 18px; color: var(--rv-muted); pointer-events: none; }
  .search-quick input { flex: 1; min-width: 0; box-sizing: border-box; height: 50px; padding: 0 46px 0 42px; border-radius: 12px;
    border: 1px solid var(--rv-field-line); background: var(--rv-surface-2); color: var(--rv-text); font: inherit; font-size: 16px; }
  .search-quick input:focus { outline: none; border-color: var(--rv-accent); }
  .search-quick input::-webkit-search-cancel-button { display: none; }
  .search-quick .search-x { position: absolute; right: 4px; top: 50%; transform: translateY(-50%); width: 42px; height: 42px; padding: 0;
    display: grid; place-items: center; border: 0; border-radius: 50%; background: none; color: var(--rv-muted); cursor: pointer;
    -webkit-tap-highlight-color: transparent; }
  .search-quick .search-x .i { width: 18px; height: 18px; }
  /* a dica da tecla «/» no Procurar: só no computador, com o campo vazio */
  .search-quick, .search-box { position: relative; }
  .search-quick kbd, .search-box kbd { position: absolute; top: 50%; right: 12px; transform: translateY(-50%); padding: 3px 6px; border: 1px solid var(--rv-line-strong); border-bottom-width: 2px; border-radius: 5px; background: var(--rv-surface); color: var(--rv-muted); font-size: 12px; font-weight: 500; line-height: 1; pointer-events: none; }
  .search-quick input:focus ~ kbd, .search-box input:focus ~ kbd, .search-quick input:not(:placeholder-shown) ~ kbd, .search-box input:not(:placeholder-shown) ~ kbd { display: none; }
  @media (max-width: 999px), (pointer: coarse) { .search-quick kbd, .search-box kbd { display: none; } }
  .search-nothing { color: var(--rv-muted); margin: 0 0 18px; }
  .search-nothing[hidden] { display: none; }
  .search-nothing > p { margin: 0 0 12px; }
  .search-nothing > .btn { width: 100%; }
  @media (min-width: 700px) { .search-nothing > .btn { width: 280px; } }
  /* O Selecionar (o PADROES.md, «Selecionar»): a marca é o círculo de 26 px na ponta esquerda da linha; a barra dos botões
     tem fundo e encosta na barra de baixo, e a lista não aparece através deles. */
  .sel-mark { flex: none; box-sizing: border-box; display: grid; place-items: center; width: 26px; height: 26px; border-radius: 50%; border: 2px solid var(--rv-line-strong); color: transparent; }
  .sel-mark .i { width: 15px; height: 15px; stroke-width: 3; }
  .sel-mark.on { background: var(--rv-accent); border-color: var(--rv-accent); color: var(--rv-on-accent); }
  .sel-bar { position: sticky; z-index: 5; bottom: 0; display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; margin: 12px -6px 0; padding: 10px 6px; background: var(--rv-bg); border-top: 1px solid var(--rv-line); }
  .sel-bar.two-cols { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .sel-bar.three-cols { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .sel-bar .btn { width: 100%; min-width: 0; padding: 0 8px; }
  .sel-bar .btn.outline { background: var(--rv-surface); }
  /* o que não chegou (deNovo), com 18 px dos quatro lados; dentro de uma janela, sem outra moldura */
  .panel.did-not-come { padding-bottom: 18px; }
  .did-not-come > p { color: var(--rv-muted); margin: 0 0 12px; }
  .panel.did-not-come > p:first-child { margin-top: 12px; }
  .sheet .panel.did-not-come { background: none; border: 0; padding: 0; margin: 0; }
  .did-not-come > .btn { width: 100%; }
  @media (min-width: 700px) { .did-not-come > .btn { width: 280px; } }
  .search-line { display: flex; align-items: center; gap: 12px; margin: 0 0 18px; }
  .search-line > .search-quick { flex: 1; min-width: 0; margin: 0; }
  .search-line > .fold-all-button { flex: none; }
  .search-line input { text-overflow: ellipsis; }
  [data-search-outside] { display: none !important; }
  /* As Configurações em linhas de dois: no computador, os
     cartões de cada aba dois a dois, na ordem de sempre, e os dois de uma linha com a altura do maior; um fechado fica só
     com o título; um cartão sozinho usa a largura toda. No celular, um embaixo do outro, como sempre. */
  @media (min-width: 1000px) {
    .cfg-pairs { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; align-items: stretch; align-content: start; }
    .cfg-pairs > .cfg-together { display: contents !important; }
    .cfg-pairs > *, .cfg-pairs > .cfg-together > * { min-width: 0; }
    .cfg-pairs > :not(.cfg-together), .cfg-pairs > .cfg-together > * { margin-top: 0 !important; margin-bottom: 0 !important; }
    .cfg-pairs > .folded, .cfg-pairs > .cfg-together > .folded { align-self: start; }
    .cfg-pairs.mosaic-one > *, .cfg-pairs.mosaic-one > .cfg-together > * { grid-column: 1 / -1; }
  }
  ::highlight(search-quick) { background-color: color-mix(in srgb, var(--rv-accent) 26%, var(--rv-surface)); color: var(--rv-text); text-decoration: underline 2px var(--rv-accent); text-underline-offset: 2px; }
`;

/**
 * O Filtros e o Agrupar por do alto de uma lista estão fechados? guardado: o que o aparelho lembra (true ou false). Sem nada guardado, a primeira
 * vez: fechados no celular, para a lista aparecer, e abertos no computador.
 */
export const closedTop = (kept) =>
  typeof kept === "boolean" ? kept : typeof matchMedia === "function" && !matchMedia("(min-width: 1000px)").matches;

/** Marca o termo na tela, sem mexer no texto: o realce do keyboard-keys.js (window.realcarBusca, o mesmo em todos os apps). */
export const highlightSearch = (root, searchTerm, name) =>
  typeof window !== "undefined" && typeof window.realcarBusca === "function" ? window.realcarBusca(root, searchTerm, name) : 0;

/** A busca que não achou nada: a mesma frase em todos os apps. */
export const SEARCH_NOTHING = "Nada com esse nome. Tente outra palavra.";

/** O que não carregou: sem rede (o pedido que nem saiu, a conexão que caiu), a frase do Home Assistant; senão, quem não
 *  respondeu foi o app. O texto do navegador («Failed to fetch») nunca vai para a tela. */
export const didNotCome = (e, app) => (e instanceof TypeError || (e && e.code === "disconnected") ? `Sem conexão com o ${globalThis.appsDoSite?.casa().onde || "Home Assistant"}.` : `O ${app} não respondeu.`);
/** O cartão do que não carregou: a frase e o Tentar de novo (quando a conexão volta, a tela carrega sozinha). */
export const again = (text, fn) =>
  html`<div class="panel did-not-come" role="status"><p>${text}</p><button type="button" class="btn outline" @click=${fn}>${icon("rotate-cw")}Tentar de novo</button></div>`;

/** O texto tem todas as palavras procuradas, em qualquer ordem («bolo vó» acha «Bolo da vó»); sem nada escrito, tem. */
export const hasAll = (text, q) => {
  const t = fold(text);
  return fold(q).split(" ").every((p) => t.includes(p));
};

// espera a tela parar de mudar antes de marcar: cada render com a busca refaz uma vez, não a cada tecla
export const HIGHLIGHT_MS = 150;

/* As Configurações em linhas de dois (o CSS do buscaStyles, a partir de 1000 px): a grade põe os cartões dois a dois e
   estica os dois de uma linha até o maior; aqui, só o mosaic-one, quando sobra um cartão à vista (a busca que deixou um), que
   então usa a largura toda. O que está escondido (a busca, uma opção desligada) não conta. Uma caixa .cfg-together (a do
   #dados) some no computador (display: contents) e os cartões dela entram na grade como os outros. */
export const pairCards = (g) => [...g.children].flatMap((c) => (c.classList.contains("cfg-together") ? [...c.children] : [c]));
export function cfgPairsGrid(g) {
  g.classList.toggle("mosaic-one", pairCards(g).filter((c) => c.getClientRects().length > 0).length < 2);
}

export const SearchMixin = (Base) =>
  class extends Base {
    /** Há o que filtrar (algo escrito no campo). */
    _searching(k) {
      return !!this._search && !!fold(this._search[k]);
    }

    /** O texto casa com a busca (sem nada escrito, tudo casa). */
    _matches(k, ...txt) {
      return !this._searching(k) || hasAll(txt.join(" "), this._search[k]);
    }

    /**
     * O campo, no alto da lista; ph: o nome dele para o leitor de tela («Procurar item»); dentro, só «Procurar»; nada: quando nada casou (o
     * _searchNothing); lado: o que vai na mesma linha, à direita do campo.
     */
    _searchField(k, ph, nothingVal = false, side = nothing) {
      const v = (this._search && this._search[k]) || "";
      const field = html`<div class="search-quick">${icon("search")}<input id=${`search-${k}`} type="search" autocomplete="off" enterkeyhint="search" placeholder="Procurar" aria-label=${ph}
          .value=${v} @input=${(e) => (this._search = { ...(this._search || {}), [k]: e.target.value })}
          @keydown=${(e) => {
            if (e.key === "Escape" && v) {
              e.stopPropagation();
              this._searchClear(k);
            }
          }} />${k === "mem" ? nothing : html`<kbd aria-hidden="true">/</kbd>`}
        ${v ? html`<button type="button" class="search-x" aria-label="Limpar a busca" @click=${() => this._searchClear(k)}>${icon("x")}</button>` : nothing}</div>`;
      return html`${side === nothing ? field : html`<div class="search-line">${field}${side}</div>`}
        ${nothingVal && this._searching(k) ? this._searchNothing(k) : nothing}`;
    }

    /** A frase da busca que não achou, com o Limpar. id: a que a tela mostra e esconde sozinha (a das Configurações);
     *  limpar: o da tela que guarda a busca noutro lugar (a de Buscar). */
    _searchNothing(k, id = "", clear = () => this._searchClear(k)) {
      return html`<div class="search-nothing" role="status" id=${id || nothing} ?hidden=${!!id}><p>${SEARCH_NOTHING}</p><button type="button" class="btn outline" @click=${clear}>${icon("x")}Limpar</button></div>`;
    }

    _searchClear(k) {
      const r = { ...(this._search || {}) };
      delete r[k];
      this._search = r;
    }

    /** Ao trocar de tela: a busca é da tela de onde se saiu. */
    _searchLeft() {
      if (this._search && Object.keys(this._search).length) this._search = {};
      clearTimeout(this._realceT);
      this._realceQ = "";
      highlightSearch(null, "");
    }

    /** No updated do app: marca o termo da tela (o do Buscar, que o app passa, ou o da busca rápida) depois de
     *  HIGHLIGHT_MS sem render novo; sem termo, tira a marca uma vez. */
    _highlightLater(extra = "") {
      const q = fold(extra) ? extra : Object.values(this._search || {}).find((v) => fold(v)) || "";
      clearTimeout(this._realceT);
      if (!fold(q)) {
        if (this._realceQ) {
          this._realceQ = "";
          highlightSearch(null, "");
        }
        return;
      }
      this._realceT = setTimeout(() => {
        this._realceQ = q;
        highlightSearch(this.renderRoot, q);
      }, HIGHLIGHT_MS);
    }

    /** As Configurações em linhas de dois no computador (o cfgPairsGrid): quem usa põe a classe cfg-pairs na caixa dos
     *  cartões e chama isto no updated(); depois do desenho (a busca esconde os cartões no updated), conta os que ficaram. */
    _cfgPairs() {
      if (this._cfgParesRaf || !this.renderRoot?.querySelector(".cfg-pairs")) return;
      this._cfgParesRaf = requestAnimationFrame(() => {
        this._cfgParesRaf = 0;
        if (this.renderRoot) for (const g of this.renderRoot.querySelectorAll(".cfg-pairs")) cfgPairsGrid(g);
      });
    }

    /** As Configurações com a busca: esconde os cartões (.panel) cujo texto não casa; true quando algum ficou. */
    _searchCards(root, k) {
      const cards = [...root.querySelectorAll(".panel")].filter((c) => !c.parentElement.closest(".panel"));
      let someOne = false;
      for (const c of cards) {
        const v = !this._searching(k) || hasAll(c.textContent, this._search[k]);
        if (v) {
          c.removeAttribute("data-search-outside");
          someOne = true;
        } else c.setAttribute("data-search-outside", "");
      }
      return someOne;
    }
  };
