// A moldura do app: a barra de baixo, a lateral, o alto da tela, a marca, o botão de adicionar e os avisos. Mixed into <resolvia-panel>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { SEARCH_NOTHING, hasAll } from "../shared/search.js";
import { colorVars, fold, plural, greeting, taskOrItem } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { VERSION, WIDE_DIALOGS } from "../core/labels.js";
import { IN_MORE, SHORT_SIDE, store } from "../core/keys.js";
import { ShellBase } from "../shared/shell.js";

// O título de cada tela com o ícone (o da aba de baixo ou o da linha do Mais), como as seções
const PAGE_IC = { Agora: "clock", Tarefas: "square-check-big", Catálogo: "list-todo", Mais: "ellipsis", Listas: "list-checks", "Gráficos": "chart-column", "Configurações": "settings-2", Sobre: "info", "Relatório": "clipboard-list" };
/** O que o número em vermelho do Agora diz a quem ouve a tela. */
const theyNeed = (n) => `${plural(n, "precisa", "precisam")} de atenção`;

export const ShellMixin = (Base) => class extends ShellBase(Base) {
  get _version() {
    return VERSION;
  }
  get _shortcut() {
    return this.hass && this.hass.resolvia && this.hass.resolvia.atalho;
  }
  _storesSide(short) {
    store.set(SHORT_SIDE, short);
  }

  _showToast(text, action = null) {
    clearTimeout(this._toastTimer);
    this._toast = { text, action, id: Date.now() };
    this._toastTimer = setTimeout(() => (this._toast = null), action ? 4500 : Math.min(8000, Math.max(2600, text.length * 55)));
  }

  /** O Adicionar do meio (e o da barra lateral): o app sabe onde está; em Mais › Listas, uma lista nova; no resto, uma tarefa. */
  _addHere(view) {
    if (view.name === "consertos" && this._repairsOn()) return this._openRepair();
    if (this._addList(view)) return this._newList();
    return this._openAdd(view.name === "list" ? view.id : null);
  }

  /** O + cria uma lista: em Mais › Listas e em toda tela, enquanto a casa não tem nenhuma. */
  _addList(view) {
    return (view.name === "listas" || !this._L.length) && this._canNewList();
  }

  /** O que o _addHere cria na tela (o title do Adicionar do alto e do + da barra). */
  _addName(view) {
    if (view.name === "consertos" && this._repairsOn()) return "Novo conserto";
    return this._addList(view) ? "Nova lista" : taskOrItem(view.name === "list" && this._list(view.id), "Nova tarefa", "Novo item");
  }

  /**
   * Na tela, sempre Adicionar; o nome do botão (o aria-label) começa por ele, como o addButton do CorrerIA: «Adicionar: nova tarefa», «Adicionar:
   * nova lista».
   */
  _addButtonLabel(view) {
    return `Adicionar: ${this._addName(view).toLowerCase()}`;
  }

  _renderNav(view, attention = this._nowAttention()) {
    const cur = view.name === "list" ? "lists" : IN_MORE.includes(view.name) ? "more" : view.name;
    const tab = (name, path, label, ic, badge = 0) => html`
      <button class="tab ${cur === name ? "on" : ""}" @click=${() => this._goTab(path)} aria-label=${badge ? `${label}: ${theyNeed(badge)}` : label}>
        ${icon(ic)}<span>${label}</span>
        ${badge ? html`<span class="badge">${badge > 99 ? "99+" : badge}</span>` : nothing}
      </button>
    `;
    return html`
      <nav>
        <div class="tabs">
          ${tab("home", "", "Agora", "clock", attention)} ${tab("search", "/buscar", "Tarefas", "square-check-big")}
          <button class="tab fab" @click=${() => this._addHere(view)} aria-label=${this._addButtonLabel(view)} title=${this._addName(view)}>
            <span class="pill">${icon("plus")}</span>
          </button>
          ${/* O nome na tela; o caminho fica */ ""}${tab("lists", "/minhas-listas", "Catálogo", "list-checks")} ${tab("more", "/mais", "Mais", "ellipsis")}
        </div>
      </nav>
    `;
  }

  /**
   * Computador (1000 px ou mais): a barra lateral no lugar das abas de baixo, como no
   * InventarIA. Adicionar, as seções e as listas com o que falta em cada uma.
   */
  _renderSide(view, attention = this._nowAttention()) {
    const lists = this._byPending(this._visible());
    const sideQ = fold((this._sideQ || "").trim());
    const sideShown = lists.filter((l) => hasAll(l.name, sideQ));
    const cur = view.name === "graficos" || view.name === "relatorio" ? view.name : IN_MORE.includes(view.name) ? "more" : view.name;
    // O data-caminho do new-tab.js
    const item = (name, path, label, ic, badge = 0, key = "") => html`<button class="side-link" data-caminho=${path || "/"} aria-current=${cur === name ? "page" : "false"} @click=${() => this._goTab(path)} title=${this._ladoCurto ? label : nothing}>
      ${icon(ic)}<span>${label}</span>${badge ? html`<span class="side-badge" aria-label=${theyNeed(badge)}>${badge > 99 ? "99+" : badge}</span>` : nothing}${key ? html`<kbd>${key}</kbd>` : nothing}
    </button>`;
    return html`<aside class="side" aria-label="Navegação">
      <div class="side-upper">${this._brand("side-brand", this._ladoCurto)}${this._foldsSide()}</div>
      <div class="side-nav">
        ${item("home", "", "Agora", "clock", attention)} ${item("search", "/buscar", "Tarefas", "square-check-big", 0, "/")}
        ${item("lists", "/minhas-listas", "Catálogo", "list-checks")}
        ${'' /* Na barra lateral também */}
        ${item("graficos", "/graficos", "Gráficos", "chart-column")}
        ${item("relatorio", "/relatorio", "Relatório", "clipboard-list")}
        ${item("more", "/mais", "Mais", "ellipsis")}
      </div>
      ${lists.length
        ? html`<div class="side-h"><span>Listas</span><small>${lists.length}</small></div>
            ${'' /* O Procurar das listas; à vista também com uma lista só */}
            <label class="side-search">${icon("search")}<input type="search" placeholder="Procurar" aria-label="Procurar lista" .value=${this._sideQ || ""} @input=${(e) => (this._sideQ = e.target.value)} /></label>
            <div class="side-lists" data-results>
              ${sideShown.length ? nothing : html`<p class="side-empty">${SEARCH_NOTHING}</p>`}
              ${sideShown.map(
                (l) => html`<button class="side-list" data-resultado data-caminho=${`/lista/${l.id}`} aria-current=${view.name === "list" && view.id === l.id ? "page" : "false"} style=${colorVars(l.color, this._dark)} @click=${() => this._go(`/lista/${l.id}`)}>
                  ${l.icon ? html`<span class="side-tile">${icon(l.icon)}</span>` : html`<span class="side-tile no"></span>`}<span class="sl-name">${l.name}</span><span class="sl-num">${l.pending || ""}</span>
                </button>`,
              )}
            </div>`
        : nothing}
      <apps-do-site></apps-do-site>
      <div class="side-foot">ResolvIA ${VERSION}</div>
    </aside>`;
  }

  // ---------- page header (same pattern as EconomIA / InventarIA)

  /** Computador: the actions at the top right (Conversar, Falar, Adicionar). O Ler com IA está dentro da Nova tarefa. */
  _renderTopActs() {
    return html`<div class="top-acts">
      ${this._renderChatBtn()}${this._renderMicBtn()}
      ${'' /* Dentro de uma lista, nela, como o + da barra. O mesmo _addHere do + (em Mais › Listas, uma lista nova) */}
      <button class="btn new-button sm" aria-label=${this._addButtonLabel(this._view())} title=${this._addName(this._view())} @click=${() => this._addHere(this._view())}>${icon("plus")}Adicionar</button>
    </div>`;
  }

  /**
   * up: a screen of Mais, with "‹ Mais" above the title, like the InventarIA; "lateral": one that is also a line of the sidebar (the Gráficos, the
   * Relatório), whose ‹ Mais hides with the sidebar on screen. ola: sem o «Olá, Ana» no Agora, onde a folha do caderno já diz «Bom dia, Ana»
   */
  _renderPageHead(title, status, up = false, hello = true) {
    const name = hello ? ((this.hass.user && this.hass.user.name) || "").trim().split(/\s+/)[0] : "";
    // Nada embaixo do título; sem conexão, quem diz é a faixa do alto (a .offline)
    return html`<header class="brand-head">
      ${this._renderBrandRow(name)}
      ${up ? html`<button class="uplink ${up === "lateral" ? "in-side" : ""}" @click=${() => this._toMenu()}>${icon("chevron-left")}Mais</button>` : nothing}
      <h1 class="page-title">${PAGE_IC[title] ? html`<span class="more-ic page-ic" aria-hidden="true">${icon(PAGE_IC[title])}</span>` : nothing}${title}</h1>
    </header>${title === "Agora" ? this._cardData() : nothing}`;
  }

  /** The top line of every screen: the app, the hello, Conversar and Falar. */
  _renderBrandRow(name, micList = undefined) {
    return html`<div class="head-row"><p class="eyebrow">${this._brand("brand")}${name ? html`<span class="greeting"><span class="sep"> · </span>Olá, ${name}</span>` : ""}</p>${this._renderChatBtn()}${this._renderMicBtn(micList)}${this._renderTopActs()}</div>`;
  }

  // ---------- home

  /** A folha do caderno com o olá, quantos pendentes, em quantas listas, os de hoje e os atrasados; no alto do Agora (antes, em Listas). */
  _renderHero() {
    const lists = this._visible();
    const pending = lists.reduce((n, l) => n + l.pending, 0);
    const late = lists.reduce((n, l) => n + l.late, 0);
    const today = lists.reduce((n, l) => n + l.today, 0);
    const withPending = lists.filter((l) => l.pending > 0).length;
    const subBits = [];
    if (pending) subBits.push(`em ${plural(withPending, "lista", "listas")}`);
    if (today) subBits.push(`${today} para hoje`);
    if (late) subBits.push(`${plural(late, "atrasado", "atrasados")}`);
    return html`<div class="hero now-hero">
      <div class="rings">${Array.from({ length: 9 }, () => html`<span class="ring"></span>`)}</div>
      <div class="hero-card">
        <div class="hero-kicker">${greeting(this.hass.user && this.hass.user.name)}</div>
        ${pending
          ? html`<div class="hero-big">${pending}<small>${pending === 1 ? "pendente" : "pendentes"}</small></div>
              <div class="hero-sub">${subBits.join(" · ")}</div>`
          : html`<div class="hero-big">Tudo<small>resolvido</small></div>
              <div class="stamp">RESOLVIDO</div>`}
        <div class="hero-fold"></div>
      </div>
    </div>`;
  }

  _renderSheet() {
    if (!this._sheet) return nothing;
    let body = nothing;
    if (this._sheet === "item") body = this._renderItemSheet();
    else if (this._sheet === "customize") body = this._renderCustomize();
    else if (this._sheet === "confirm") body = this._renderConfirm();
    else if (this._sheet === "backups") body = this._renderBackups();
    else if (this._sheet === "import") body = this._renderImportSheet();
    else if (this._sheet === "versions") body = this._renderVersions();
    else if (this._sheet === "who") body = this._renderWhoSheet();
    else if (this._sheet === "move") body = this._renderMoveSheet();
    else if (this._sheet === "adiar") body = this._renderSnoozeSheet();
    else if (this._sheet === "lembrar") body = this._renderRemember();
    else if (this._sheet === "passos") body = this._renderSteps();
    else if (this._sheet === "conserto") body = this._renderRepair();
    else if (this._sheet === "rever") body = this._renderReviewSheet();
    else if (this._sheet === "dividir") body = this._renderSplitSheet();
    else if (this._sheet === "apagados") body = this._renderDeleted();
    else if (this._sheet === "bulk") body = this._renderBulkSheet();
    else if (this._sheet === "chat") body = this._renderChatSheet();
    else if (this._sheet === "cards") body = this._renderCardsSheet();
    else if (this._sheet === "graficos") body = this._renderChartsSheet(); // Gráficos › Ordem dos cartões
    else if (this._sheet === "relatorio") body = this._renderRestockSheet(); // Relatório › Ordem dos cartões
    else if (this._sheet === "lista") body = this._renderNewListForm();
    else if (this._sheet === "crono") body = this._renderCrono(); // O Editar da CronologIA
    const cr = this._sheet === "crono" ? `sheet-cr ${this._cq && this._cq.pronto ? "ready" : ""}` : "";
    const speak = this._stepSpeak();
    return html`
      <div class="scrim ${this._sheet === "chat" ? "chat-scrim" : ""}" @click=${() => this._requestClose()}></div>
      <div class="sheet ${WIDE_DIALOGS.has(this._sheet) && !speak ? "is-wide" : ""} ${speak ? "speak" : ""} ${this._sheet === "chat" ? "sheet-chat" : ""} ${cr}" tabindex="-1" role="dialog" aria-modal="true" style=${this._chronoHeight()} @keydown=${(e) => e.key === "Escape" && this._requestClose()}>
        ${body}
      </div>
      ${this._renderLeave()}
    `;
  }

  /** As janelas com Salvar (a pergunta antes de fechar sem salvar) e o que salva cada uma. */
  _storeSave(sheet) {
    return { item: "_saveItem", customize: "_saveCustomize", bulk: "_applyBulk", lista: "_saveNewList", conserto: "_saveRepair" }[sheet] || "";
  }
};
