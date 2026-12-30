// A moldura do app: a barra de baixo, a lateral, o alto da tela, a marca, as janelas e os avisos. Mixed into <memoria-app>.
import { html, nothing, repeat } from "../../vendor/lit-all.min.js";
import { renderChartsOrder, renderReportOrder } from "../screens/charts.js";
import { SEARCH_NOTHING } from "../shared/search.js";
import { didFind, noticeTime, inTime } from "../helpers/util.js";
import { saidOfPhotos, linksToText } from "../../../rootfs/app/helpers/links.js";
import { icon } from "../helpers/icon.js";
import { IN_MORE, SHORT_SIDE } from "../core/keys.js";
import { WIDE_DIALOGS, sheetIc } from "../core/labels.js";
import { ShellBase } from "../shared/shell.js";

const PAGE_IC = { Agora: "clock-3", Blocos: "library", Folhas: "file-text", Mais: "ellipsis", Categorias: "tag", "Gráficos": "chart-column", "Configurações": "settings-2", Sobre: "info", "Relatório": "clipboard-list" };
const writtenSide = (short) => {
  try {
    localStorage.setItem(SHORT_SIDE, short ? "1" : "0");
  } catch {
    /* janela anônima: só por agora */
  }
};

export const ShellMixin = (Base) => class extends ShellBase(Base) {
  _storesSide(short) {
    writtenSide(short);
  }
  _sheetIc(title) {
    return sheetIc(title);
  }

  _showToast(text, action = null) {
    if (this._toastTira) this._toastTira();
    this._toast = { text, action, id: Date.now() };
    this._toastTira = inTime(noticeTime(text, !!action), () => (this._toast = null));
  }

  _renderSide(view) {
    // the blocks of the person chosen in Blocos (De quem é), like the shelf
    const who = this._shelfWho();
    const blocks = this._blocks().filter((b) => this._ofWho(b, who));
    // O Procurar acha pelo nome do bloco e pelo que está escrito nas folhas dele
    const sq = (this._sideQ || "").trim();
    const sideShown = sq ? blocks.filter((b) => didFind(b.name, sq) || this._pagesOf(b.id).some((p) => didFind(`${linksToText(p.text)}\n${saidOfPhotos(p)}`, sq))) : blocks;
    const listed = view.name === "block" && blocks.some((b) => b.id === view.id);
    const cur = view.name === "block" ? (listed ? "" : "shelf") : view.name === "graficos" ? "graficos" : view.name === "relatorio" ? "relatorio" : IN_MORE.includes(view.name) ? "more" : view.name;
    // O data-caminho do new-tab.js
    const item = (name, path, label, ic, badge = 0) => html`<button class="side-link" data-caminho=${path || "/"} aria-current=${cur === name ? "page" : "false"} aria-label=${badge ? this._nowLabel(badge) : nothing} @click=${() => this._goTab(path)} title=${this._ladoCurto ? label : nothing}>${icon(ic)}<span>${label}</span>${badge ? html`<span class="side-badge">${badge > 99 ? "99+" : badge}</span>` : nothing}</button>`;
    // A tela do Mais que tem uma linha aqui (Gráficos e Relatório) sai do Mais com a lateral à vista (IN_SIDEBAR, _moreRows)
    return html`<aside class="side" aria-label="Navegação">
      <div class="side-upper">${this._brand("side-brand", this._ladoCurto)}${this._foldsSide()}</div>
      <div class="side-nav">
        ${item("now", "", "Agora", "clock", this._openNow())} ${item("search", "/buscar", "Folhas", "file-text")}
        ${item("shelf", "/blocos", "Blocos", "library")}
        ${item("graficos", "/graficos", "Gráficos", "chart-column")}
        ${item("relatorio", "/relatorio", "Relatório", "clipboard-list")}
        ${item("more", "/mais", "Mais", "ellipsis")}
      </div>
      ${blocks.length
        ? html`<div class="side-h"><span>Blocos</span><small>${blocks.length}</small></div>
            ${/* O Procurar à vista com qualquer número de blocos */ nothing}
            <label class="side-search">${icon("search")}<input type="search" placeholder="Procurar" aria-label="Procurar nos blocos" .value=${this._sideQ || ""} @input=${(e) => (this._sideQ = e.target.value)} /></label>
            <div class="side-lists" data-results>
              ${sideShown.length ? nothing : html`<p class="side-empty">${SEARCH_NOTHING}</p>`}
              ${repeat(
                sideShown,
                (b) => b.id,
                (b) => html`<button class="side-list" data-resultado data-caminho=${`/bloco/${b.id}`} aria-current=${view.name === "block" && view.id === b.id ? "page" : "false"} style=${this._cv(b)} @click=${() => this._sideOpen(b.id)}>
                  <span class="side-tile">${icon("notebook")}</span><span class="sl-name">${b.name}</span><span class="sl-num">${this._pagesOf(b.id).length || ""}</span>
                </button>`,
              )}
            </div>`
        : nothing}
      <apps-do-site></apps-do-site>
      <div class="side-foot">MemorIA${this._version ? ` ${this._version}` : ""}</div>
    </aside>`;
  }

  /** A block of the sidebar: its screen (also the one open on the Agora), on the last sheet seen. */
  _sideOpen(id) {
    const v = this._view();
    if (v.name === "block" && v.id === id) return;
    this._closeSheet();
    this._openAt = { block: id, page: null };
    this._go(`/bloco/${id}`, v.name === "block");
  }

  _renderNav(view) {
    const tab = (names, path, label, ic, badge = 0) => html`
      <button class="tab ${names.includes(view.name) ? "on" : ""}" @click=${() => this._goTab(path)} aria-label=${badge ? this._nowLabel(badge) : label}>${icon(ic)}<span>${label}</span>${badge ? html`<span class="badge">${badge > 99 ? "99+" : badge}</span>` : nothing}</button>
    `;
    return html`
      <nav>
        <div class="tabs">
          ${tab(["now"], "", "Agora", "clock", this._openNow())} ${tab(["search"], "/buscar", "Folhas", "file-text")}
          <button class="tab fab" @click=${() => this._addHere(view)} aria-label=${this._addButtonLabel(view)} title=${this._addLabel(view)}>
            <span class="pill">${icon("plus")}</span>
          </button>
          ${tab(["shelf", "block"], "/blocos", "Blocos", "library")} ${tab(["more", ...IN_MORE], "/mais", "Mais", "ellipsis")}
        </div>
        ${this._full && this._wide ? html`<button class="full-exit" @click=${() => this._setFull(false)}>${icon("minimize")}<span>Sair da tela cheia</span></button>` : nothing}
      </nav>
    `;
  }

  /**
   * No computador, o Adicionar no alto, à direita, depois do Conversar e do Falar (a barra lateral fica só com as telas e os blocos); no celular, é
   * o + da barra de baixo.
   */
  _renderAddTop() {
    const v = this._view();
    return html`<button class="btn new-button add-top" aria-label=${this._addButtonLabel(v)} title=${this._addLabel(v)} @click=${() => this._addHere(v)}>${icon("plus")}Adicionar</button>`;
  }

  /** The top of a screen; up: a screen of Mais, with "‹ Mais" above the title; fit: a name (it shrinks to fit, never broken). */
  _renderHead(title, status, up = false, fit = false, ic = "", full = false, side = nothing) {
    const name = this._userName();
    // Embaixo do título, só o Espiando, que tem o Voltar para agora; sem conexão, quem diz é a faixa do alto (a .offline)
    const st = status && status.extra ? status : null;
    return html`<header class="brand-head">
      <div class="head-row"><p class="eyebrow">${this._brand("brand")}${name ? html`<span class="greeting"><span class="sep"> · </span>Olá, ${name}</span>` : ""}</p><div class="top-acts">${this._renderChatBtn()}${this._renderMicBtn()}${full ? this._renderFullBtn() : nothing}${this._renderAddTop()}</div></div>
      ${up ? html`<button class="uplink" @click=${() => this._toMenu()}>${icon("chevron-left")}Mais</button>` : nothing}
      ${side !== nothing
        ? html`<div class="title-row"><h1 class="page-title ${fit ? "fit-title" : ""}"><span class="more-ic page-ic" aria-hidden="true">${icon(PAGE_IC[ic || title] || "notebook")}</span>${title}</h1>${side}</div>`
        : html`<h1 class="page-title ${fit ? "fit-title" : ""}"><span class="more-ic page-ic" aria-hidden="true">${icon(PAGE_IC[ic || title] || "notebook")}</span>${title}</h1>`}
      ${st ? html`<p class="status"><span class="dot ${st.tone || ""}" aria-hidden="true"></span><span>${st.text}</span>${st.extra || nothing}</p>` : nothing}
    </header>${(ic || title) === "Agora" ? this._cardData() : nothing}`;
  }

  _renderSheet() {
    if (!this._sheet) return nothing;
    let body = nothing;
    if (this._sheet === "block") body = this._renderBlockSheet();
    else if (this._sheet === "category") body = this._renderCategorySheet();
    else if (this._sheet === "link") body = this._renderLinkSheet();
    else if (this._sheet === "chat") body = this._renderChatSheet();
    else if (this._sheet === "pagemenu") body = this._renderPageMenu();
    else if (this._sheet === "new") body = this._renderNewSheet();
    else if (this._sheet === "confirm") body = this._renderConfirm();
    else if (this._sheet === "versions") body = this._renderVersions();
    else if (this._sheet === "backups") body = this._renderBackups();
    else if (this._sheet === "apagados") body = this._renderDeleted();
    else if (this._sheet === "folhaversoes") body = this._renderSheetVersions();
    else if (this._sheet === "compras") body = this._renderShopping();
    else if (this._sheet === "wifi") body = this._renderWifi();
    else if (this._sheet === "cardapio") body = this._renderMealPlan();
    else if (this._sheet === "gravar") body = this._renderRecord();
    else if (this._sheet === "fazer") body = this._renderMake();
    else if (this._sheet === "outro") body = this._renderOther();
    else if (this._sheet === "cardapiodia") body = this._renderMealPlanDay();
    else if (this._sheet === "cardapiorepetir") body = this._renderRepeatWeek();
    else if (this._sheet === "textos") body = this._renderTexts();
    else if (this._sheet === "bulk") body = this._renderBulkSheet();
    else if (this._sheet === "graficos") body = renderChartsOrder(this, icon); // Gráficos › Ordem dos cartões
    else if (this._sheet === "relatorio") body = renderReportOrder(this, icon); // A do Relatório
    // A janela fica com a cor do app; a cor do bloco ou da categoria só nos botões .pick.list e nas amostras, cada um com o seu style
    const speak = this._stepSpeak();
    return html`
      <div class="scrim ${this._sheet === "chat" ? "chat-scrim" : ""}" @click=${() => this._sheetBack()}></div>
      <div class="sheet ${WIDE_DIALOGS.has(this._sheet) && !speak ? "is-wide" : ""} ${speak ? "speak" : ""} ${this._sheet === "chat" ? "sheet-chat" : ""} ${this._sheet === "outro" ? `sheet-rv ${this._outro && this._outro.pronto ? "ready" : ""}` : ""}" style=${this._sheet === "outro" && this._outro && this._outro.alt ? `height:${this._outro.alt}px` : nothing} tabindex="-1" role="dialog" aria-modal="true" @keydown=${(e) => e.key === "Escape" && this._sheetBack()}>
        ${body}
      </div>
      ${this._renderLeave()}
    `;
  }
};
