// Blocos: a estante, a categoria, de quem é, o Agrupar por, as capas e a lista. Mixed into <memoria-app>.
import { html, nothing, repeat } from "../../vendor/lit-all.min.js";
import { closedTop } from "../shared/search.js";
import { colorById, colorVars, local, plural, clip, firstLine } from "../helpers/util.js";
import { linksToText } from "../../../rootfs/app/helpers/links.js";
import { icon } from "../helpers/icon.js";
import { colorOfPerson } from "../../../rootfs/app/shared/people-colors.js";
import { PERIODS, timeline, fmtMin, periodAt, periodTimes, sameName, ownerName, toMin } from "../../../rootfs/app/services/schedule.js";
import { SHELF_KEY, BEGIN, periodOf } from "../core/keys.js";

// Blocos em lista: "lista", or "" for the covers (kept on this device)
const VIEW_KEY = "memoria.blocos.vista";
// Blocos de quem: "" the person using it (theirs and everyone's), a name, or "*" every block (on this device)
const WHO_KEY = "memoria.blocos.pessoa";
// Blocos › Agrupar por (o que está escolhido, o bloco fechado e os grupos fechados ficam no aparelho)
const GROUP_KEY = "memoria.blocos.agrupar";
const GROUP_CLOSED_KEY = "memoria.blocos.agrupar-fechado";
const VIEW_CLOSED_KEY = "memoria.blocos.ver-fechado";  // O Ver como, uma linha que fecha sozinha
const GROUPS_KEY = "memoria.blocos.grupos-fechados";
// Blocos › Filtros fechado
const SHELF_FOLD_KEY = "memoria.blocos.filtros";

export const ShelfScreen = (Base) => class extends Base {
  // ---------- Blocos

  /** The category chosen in Blocos (kept on this device): "" all, a category id or "sem". */
  _shelfCat() {
    return this._chosenCat(SHELF_KEY, this._watchedItems(this._shelfWho()));
  }

  _chosenCat(key, seenItems) {
    if (!this._catsOn()) return "";
    const v = local.get(key, "") || "";
    if (v === "sem") return this._cats().length && this._allBlocks().some((b) => !this._cat(b.category)) ? "sem" : "";
    return this._catsFilter(seenItems).some((c) => c.id === v) ? v : "";
  }

  /** Os blocos à vista numa tela, antes da categoria: os de quem está escolhido no Filtros e, com arq, também os arquivados. */
  _watchedItems(who, file = false) {
    return this._allBlocks().filter((b) => (file || !b.archived) && this._ofWho(b, who));
  }

  /** As categorias que o Filtros mostra: as ativas e, das inativas, só as de algum bloco à vista. */
  _catsFilter(seenItems) {
    return this._catsOn() ? this._cats().filter((c) => !c.inactive || seenItems.some((b) => b.category === c.id)) : [];
  }

  /** O nome da categoria do bloco nas telas ("" sem ela e, sempre, com o Usar categorias desligado). */
  _catTitle(b) {
    return ((this._catsOn() && this._cat(b.category)) || {}).name || "";
  }

  _setShelfCat(v, key = SHELF_KEY) {
    this._haptic("light");
    local.set(key, v);
    this.requestUpdate();
  }

  /** The chips of the categories (Blocos and Buscar): Todas, each one (cats, the _catsFilter) with its color, Sem categoria. */
  _renderCatChips(cats, fcat, key) {
    if (!cats.length) return nothing;
    const none = this._allBlocks().some((b) => !this._cat(b.category));
    const chip = (v, label, c = null, ic = "") => html`<button class="pick ${c ? "list" : ""} ${fcat === v ? "on" : ""}" style=${c ? colorVars(colorById(c.color) || colorById("grafite"), this._dark) : ""} aria-pressed=${fcat === v ? "true" : "false"} @click=${() => this._setShelfCat(v, key)}>${c ? html`<span class="dot"></span>` : icon(ic)}<span>${label}</span></button>`;
    return html`<div class="field"><span class="flabel" id="filter-cat">${icon("tag", "lbl-ic")}Categoria</span><div class="chip-row cat-filter" role="group" aria-labelledby="filter-cat"><div class="chip-track">
        ${chip("", "Todas", null, "layers")} ${cats.map((c) => chip(c.id, c.name, c))} ${none ? chip("sem", "Sem categoria", null, "x") : nothing}
      </div></div></div>`;
  }

  /** The people to filter Blocos by: the person using it first, the others of the house, then names written on blocks. */
  _whoNames() {
    const out = [];
    const add = (n) => n && !out.some((x) => sameName(x, n)) && out.push(n);
    add(this._me());
    for (const n of this._people || []) add(n);
    for (const b of this._allBlocks()) add(ownerName(b.owner || ""));
    return out;
  }

  /** Whether the filter de quem shows: more than one person, or a block with an owner. */
  _whoOn() {
    return this._ownersOn() && (this._whoNames().length > 1 || this._allBlocks().some((b) => b.owner));
  }

  /** De quem (Blocos, Buscar): a name (their blocks and everyone's) or "*" (all); the person using it to begin with. */
  /** The person of a new block from Blocos: the one chosen in Filtros › De quem (chosen, not the start), else "". */
  _newOwner() {
    if (!this._whoOn() || this._view().name !== "shelf") return "";
    const v = local.get(WHO_KEY, "") || "";
    return v && v !== "*" ? this._whoNames().find((x) => sameName(x, v)) || "" : "";
  }

  _shelfWho(key = WHO_KEY) {
    if (!this._whoOn()) return "*";
    const v = local.get(key, "") || "";
    if (v === "*") return "*";
    const n = v && this._whoNames().find((x) => sameName(x, v));
    if (n) return n;
    return this._me() || "*";
  }

  _setShelfWho(v, key = WHO_KEY) {
    this._haptic("light");
    local.set(key, v === this._me() ? "" : v);
    this.requestUpdate();
  }

  /** A block of that filter: someone's blocks come with everyone's (the ones without an owner). */
  _ofWho(b, who) {
    return who === "*" || !b.owner || sameName(b.owner, who);
  }

  /** The chips de quem: each person (the one using it first), then Todos. */
  _renderWhoChips(who, key) {
    if (!this._whoOn()) return nothing;
    // A pessoa na cor dela (a da CronologIA), com o pontinho
    return this._whoField([...this._whoNames().map((n) => [n, n, "user-round", this._personColor(n)]), ["*", "Todos", "users", ""]], who, (v) => this._setShelfWho(v, key));
  }

  /** O De quem é de um Filtros (Blocos, Folhas e os Gráficos): [valor, nome, ícone, cor] de cada botão. */
  _whoField(options, who, choose) {
    return html`<div class="field"><span class="flabel" id="filter-who">${icon("user-round", "lbl-ic")}De quem é</span><div class="chip-row who-filter" role="radiogroup" aria-labelledby="filter-who"><div class="chip-track">
      ${options.map(([v, name, ic, color]) => {
        const on = sameName(v, who);
        return html`<button class="pick ${color ? "list" : ""} ${on ? "on" : ""}" style=${color} role="radio" aria-checked=${on ? "true" : "false"} @click=${() => choose(v)}>${color ? html`<span class="dot"></span>` : icon(ic)}<span>${name}</span></button>`;
      })}
    </div></div></div>`;
  }

  /** O Incluir arquivados de um Filtros (Folhas e Gráficos). */
  _renderArchivedToggle(on, doChange) {
    return html`<div class="chip-row search-opts"><button class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${doChange}>${icon("archive")}<span>Incluir arquivados</span></button></div>`;
  }

  /** Blocos in a list instead of the covers (the quick choice at the top, kept on this device). */
  _shelfList() {
    return local.get(VIEW_KEY, "") === "lista";
  }

  _setShelfView(list) {
    if (list === this._shelfList()) return;
    this._haptic("light");
    if (this._sel) this._selEnd(); // o Selecionar é da Lista
    local.set(VIEW_KEY, list ? "lista" : "");
    this.requestUpdate();
  }

  _renderShelf() {
    const all = this._allBlocks();
    // A casa sem nenhum bloco, com o mesmo começo do Agora
    if (!all.length) return html`<section class="page">${this._renderHead("Blocos", null)}${this._blank("notebook-pen", "Comece um bloco", BEGIN, true)}</section>`;
    const fcat = this._shelfCat();
    const who = this._shelfWho();
    const cats = this._catsFilter(this._watchedItems(who));
    // O nome do bloco, a categoria ou de quem é
    const finds = (b) => this._matches("blocos", b.name, this._catTitle(b), this._owner(b) || "");
    const inCat = (b) => this._ofWho(b, who) && (!fcat || (fcat === "sem" ? !this._cat(b.category) : b.category === fcat)) && finds(b);
    const blocks = this._blocks().filter(inCat);
    // Arquivados: at the end of the shelf, folded (the last archived first)
    const archived = all.filter((b) => b.archived && inCat(b)).sort((a, b) => b.archived - a.archived);
    // A busca e os filtros valem para a tela toda: no Seu dia, só os horários dos blocos à vista
    const theyPass = new Set(blocks.map((b) => b.id));
    const groups = timeline(this._schedule().filter((e) => theyPass.has(e.block)));
    // O Selecionar, que muda a categoria e o De quem é de vários blocos de uma vez, fica aqui, em Lista (era em Folhas). Os arquivados entram nele
    // com o grupo deles aberto
    const itemList = this._shelfList();
    const sel = itemList && !!this._sel;
    const markables = this._archOpen ? [...blocks, ...archived] : blocks;
    const dayShut = (local.get(GROUPS_KEY, []) || []).includes("seu-dia");
    const { min, cur } = this._slot();
    const ags = this._shelfGroupBy();
    const how = this._shelfHow(ags);
    // Os grupos do Agrupar e o Seu dia; ao lado da busca ou, sem ela, no fim de uma linha fina. O Filtros e o Agrupar e ver como num cartão só, com
    // o que mostram abertos: nos grupos de uma lista, já com um
    const fold = html`<button type="button" class="fold-all-button" data-cabecas=".shelf-grp > .grp-h" data-escopo=".page" data-min="1" hidden></button>`;
    // O Procurar bloco à vista já com um bloco, com o Abrir tudo e o Fechar tudo à direita dele (.search-line)
    return html`
      <section class="page">
        ${this._renderHead("Blocos", null)}
        ${this._searchField("blocos", "Procurar bloco", !blocks.length && !archived.length, fold)}
        ${/* A classe busca deixa o Filtros e o Agrupar por de fora da marca do que se procura (o keyboard-keys.js) */ ""}
        <div class="panel upper-list search">
          ${this._whoOn() || cats.length
            ? this._renderFilters("blocos-filtros", SHELF_FOLD_KEY, this._filtersVal(who, fcat) || "Todos os blocos", html`${this._renderWhoChips(who, WHO_KEY)}${this._renderCatChips(cats, fcat, SHELF_KEY)}`)
            : nothing}
          ${this._renderGroupBy(ags, how)}
        </div>
        ${itemList && (sel || blocks.length) ? this._renderSelHead(markables, blocks.length) : nothing}
        ${this._renderShelfGroups(blocks, how)}
        ${archived.length ? this._renderArchived(archived) : nothing}
        ${!blocks.length && !archived.length && !this._searching("blocos") ? this._noBlocks("Nenhum bloco com esses filtros.", "Limpar filtros", "x", { [WHO_KEY]: "*", [SHELF_KEY]: "" }) : nothing}
        ${/* O Seu dia é um grupo como os de Blocos (o .shelf-grp: o mesmo título, a mesma altura fechado), e fecha pelo título como eles */ ""}
        ${groups.length && !sel
          ? html`<section class="shelf-grp your-day ${dayShut ? "shut" : ""}" data-grupo="seu-dia">
              <button type="button" class="grp-h" tabindex="-1" aria-expanded=${dayShut ? "false" : "true"} @click=${(e) => this._foldsGroup(GROUPS_KEY, "seu-dia", e.currentTarget)}><span class="tile">${icon("calendar-clock")}</span><span class="grp-t"><b>Seu dia</b><span class="grp-n">${plural(groups.reduce((t, g) => t + g.entries.length, 0), "horário", "horários")}</span></span>${icon("chevron-down", "arrow")}</button>
              ${dayShut ? nothing : html`<div class="day-lines">${groups.map((g) =>
                g.entries.map((e) => {
                  const eb = this._block(e.block);
                  if (!eb) return nothing;
                  const pg = e.page ? this._page(e.page) : null;
                  const why = e.kind === "period" ? `${periodOf(e.period).label}` : e.kind === "page" ? `Folha: ${clip(firstLine(linksToText(pg && pg.text)) || "em branco", 34)}` : "Horário fixo";
                  // 1.82.0 / 1.95.2: o horário que já passou hoje (antes da hora atual, mesmo fora de um horário ativo) fica apagado, com o ✓ verde
                  const isCur = !!cur && cur.min === g.min;
                  const passed = !isCur && g.min < min;
                  return html`<button class="day-row ${isCur ? "on" : ""} ${passed ? "over" : ""}" aria-current=${isCur ? "time" : "false"} style=${this._cv(eb)} @click=${() => this._openPage(eb.id, e.page || null)}>
                    <b>${fmtMin(e.min)}</b><span class="dot"></span>
                    <span class="grow"><span class="label">${eb.name}</span><span class="hint">${why}</span></span>
                    ${isCur ? html`<span class="now-tag">agora</span>` : passed ? html`<span class="completed" aria-label="Já passou">${icon("check")}</span>` : icon("chevron-right")}
                  </button>`;
                }),
              )}</div>`}
            </section>`
          : nothing}
        ${sel ? this._renderSelBar(markables) : nothing}
      </section>
    `;
  }

  /** Fecha ou abre um grupo de Blocos ou de Folhas; o aparelho lembra os fechados (key), e o título fica no mesmo lugar da
   *  tela, também no fim da página (o steady-title.js). */
  _foldsGroup(key, id, title) {
    const shut = new Set(local.get(key, []) || []);
    if (!shut.delete(id)) shut.add(id);
    local.set(key, [...shut]);
    window.semPular.segurar(title);
    this.requestUpdate();
  }

  /**
   * Blocos › Agrupar por Nenhum, Categoria (com categorias), De quem é (com o Controle por pessoa e mais de uma pessoa) e Horário (Manhã, Tarde,
   * Noite, Sem horário; um bloco que abre em mais de um período aparece em cada um).
   */
  _shelfGroupBy() {
    // De início, a que mais ajuda (a primeira); o Nenhum por último
    return [
      ...(this._catsOn() && this._cats().length ? [["cat", "Categoria", "tag"]] : []),
      ...(this._whoOn() ? [["quem", "De quem é", "user-round"]] : []),
      ...this._invGroupBy(),
      ["hora", "Horário", "clock"],
      ["nenhum", "Nenhum", "layout-grid"],
    ];
  }

  /** O Cômodo e o Equipamento no Agrupar por (Blocos e Buscar), com as opções ligadas e o InventarIA lido. */
  _invGroupBy() {
    return [...(this._roomsOn() && this._invRooms().length ? [["comodo", "Cômodo", "door-open"]] : []), ...(this._equipsOn() && this._invItems().length ? [["equip", "Equipamento", "package"]] : [])];
  }

  /** The grouping now: the one chosen on this device, or the first; Nenhum is "". */
  _shelfHow(ags = this._shelfGroupBy()) {
    const v = local.get(GROUP_KEY, "") || "";
    const k = ags.some(([x]) => x === v) ? v : ags[0][0];
    return k === "nenhum" ? "" : k;
  }

  /** The Agrupar por block: the small title that folds it (folded, the choice at its side), the choices in one bar. */
  /**
   * Um bloco só, que fecha como o Filtros; aberto, o Agrupar (com duas escolhas ou mais) e o Ver como (Capas ou Lista); fechado, os dois escolhidos
   * ao lado do título. O título é Agrupar, e a primeira barra, Por.
   */
  _renderGroupBy(ags, how) {
    // Duas linhas, como o Filtros: o Agrupar por (com duas escolhas ou mais) e o Ver como (Capas ou Lista), cada uma fecha sozinha (o aparelho
    // lembra) e, fechada, diz o escolhido ao lado; as escolhas logo abaixo, sem o subtítulo
    const cur = how || "nenhum";
    const groupsBy = ags.length > 1;
    const list = this._shelfList();
    const pick = (k) => {
      this._haptic("light");
      local.set(GROUP_KEY, k);
      this.requestUpdate();
    };
    const row = (id, key, ic, title, val, body) => {
      const shut = closedTop(local.get(key));
      return html`<div class="grouping ${shut ? "is-closed" : ""}">
        <button type="button" class="grouping-l" id=${id} tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => (local.set(key, !shut), this.requestUpdate())}>${icon(ic, "lbl-ic")}<span>${title}</span>${shut ? html`<span class="grouping-val">· ${val}</span>` : nothing}${icon("chevron-down", "arrow")}</button>
        ${shut ? nothing : body(id)}
      </div>`;
    };
    const viewOps = [[false, "Capas", "layout-grid"], [true, "Lista", "list"]];
    return html`${groupsBy
        ? row("blocos-agrupar", GROUP_CLOSED_KEY, "layers", "Agrupar por", (ags.find(([k]) => k === cur) || ags[0])[1], (id) => html`<div class="seg grouping-seg" role="radiogroup" aria-labelledby=${id} style="--n:${ags.length}">
            ${ags.map(([k, n, ic]) => html`<button type="button" class=${cur === k ? "on" : ""} role="radio" aria-checked=${cur === k ? "true" : "false"} @click=${() => pick(k)}>${icon(ic)}<span>${n}</span></button>`)}
          </div>`)
        : nothing}
      ${row("blocos-ver", VIEW_CLOSED_KEY, "layout-grid", "Ver como", list ? "Lista" : "Capas", (id) => html`<div class="seg grouping-seg view-choice" role="radiogroup" aria-labelledby=${id} style="--n:2">
          ${viewOps.map(([v, n, ic]) => html`<button type="button" class=${list === v ? "on" : ""} role="radio" aria-checked=${list === v ? "true" : "false"} @click=${() => this._setShelfView(v)}>${icon(ic)}<span>${n}</span></button>`)}
        </div>`)}`;
  }

  /** The groups of Blocos for Agrupar por: [{k, nome, ic, cor?, blocks}], in order, only the ones with blocks. */
  _shelfGroups(blocks, how) {
    // Com o Nenhum, os blocos num cartão só (Blocos, com quantos), que fecha como os outros grupos
    if (!how) return blocks.length ? [{ k: "", nome: "Blocos", ic: "notebook", blocks }] : [];
    const m = new Map();
    const put = (k, b) => (m.has(k) ? m.get(k) : m.set(k, []).get(k)).push(b);
    let order;
    if (how === "cat") {
      for (const b of blocks) put(this._cat(b.category) ? b.category : "", b);
      order = [...this._cats().map((c) => ({ k: c.id, nome: c.name, ic: "tag", cor: c.color })), { k: "", nome: "Sem categoria", ic: "tag" }];
    } else if (how === "quem") {
      const names = this._whoNames();
      for (const b of blocks) put(b.owner ? names.find((n) => sameName(n, b.owner)) || ownerName(b.owner) : "", b);
      order = [...names.map((n) => ({ k: n, nome: n, ic: "user-round", cor: colorOfPerson(this._pessoas || [], n) })), { k: "", nome: "De todos", ic: "users" }];
    } else if (how === "comodo") {
      // O primeiro cômodo do bloco (sem cômodo, o dos equipamentos dele), como no Buscar do ResolvIA
      const rooms = this._invRooms();
      for (const b of blocks) put(this._roomsOfBlock(b).find((id) => rooms.some((c) => c.id === id)) || "", b);
      order = [...rooms.map((c) => ({ k: c.id, nome: c.nome, ic: "door-open", cor: c.cor })), { k: "", nome: "Sem cômodo", ic: "door-open" }];
    } else if (how === "equip") {
      const items = this._invItems();
      for (const b of blocks) put((b.equips || []).find((id) => items.some((i) => i.id === id)) || "", b);
      order = [...items.map((i) => ({ k: i.id, nome: i.nome, ic: "package" })), { k: "", nome: "Sem equipamento", ic: "package" }];
    } else {
      const periods = periodTimes(this._data);
      for (const b of blocks) {
        const ids = new Set(b.periods || []);
        for (const t of [...(b.times || []), ...this._pagesOf(b.id).flatMap((p) => p.times || [])]) {
          const min = toMin(t);
          if (min != null) ids.add(periodAt(min, periods));
        }
        const ok = PERIODS.filter((p) => ids.has(p.id));
        if (!ok.length) put("", b);
        for (const p of ok) put(p.id, b);
      }
      order = [...PERIODS.map((p) => ({ k: p.id, nome: p.label, ic: p.icon })), { k: "", nome: "Sem horário", ic: "notebook" }];
    }
    return order.filter((g) => m.has(g.k)).map((g) => ({ ...g, blocks: m.get(g.k) }));
  }

  /** Blocos grouped: each group with the icon, the name and how many, folding by its title. */
  /**
   * Cada grupo na largura toda e, em Lista, no computador (a partir de 1000 px, fora da Tela cheia), os blocos dele em duas colunas (o CSS de
   * .shelf-grp > .panel.shelf-list). Em Capas, no computador, os grupos de até três capas (data-covers) ficam lado a lado (o .shelf-grps).
   */
  _renderShelfGroups(blocks, how) {
    const shut = new Set(local.get(GROUPS_KEY, []) || []);
    const list = this._shelfList();
    const groups = this._shelfGroups(blocks, how).map((g) => {
      const id = `${how}:${g.k || "-"}`;
      const off = shut.has(id);
      const n = g.blocks.length;
      const cv = g.cor ? colorVars(colorById(g.cor) || colorById("grafite"), this._dark) : "";
      return html`<section class="shelf-grp ${off ? "shut" : ""}" data-grupo=${id} data-covers=${!list && n <= 3 ? n : nothing}>
          <button type="button" class="grp-h" style=${cv} tabindex="-1" aria-expanded=${off ? "false" : "true"} @click=${(e) => this._foldsGroup(GROUPS_KEY, id, e.currentTarget)}>
            <span class="tile">${icon(g.ic)}</span><span class="grp-t"><b>${g.nome}</b><span class="grp-n">${plural(n, "bloco", "blocos")}</span></span>${icon("chevron-down", "arrow")}
          </button>
          ${off ? nothing : list ? this._renderShelfList(g.blocks, how, g.nome) : this._renderCovers(g.blocks)}
        </section>`;
    }); // O + da barra cria
    return list ? html`${groups}` : html`<div class="shelf-grps">${groups}</div>`;
  }

  /** A lista que os filtros deixaram sem nenhum bloco: a frase e o botão que muda as escolhas guardadas no aparelho (chaves)
   *  ou, nos Gráficos, as da tela (a função). */
  _noBlocks(sentence, label, ic, keys) {
    return html`<div class="search-nothing" role="status"><p>${sentence}</p><button type="button" class="btn outline" @click=${() => {
      if (typeof keys === "function") return keys();
      this._haptic("light");
      for (const [k, v] of Object.entries(keys)) local.set(k, v);
      this.requestUpdate();
    }}>${icon(ic)}${label}</button></div>`;
  }

  /**
   * O lápis que abre o Ajustes do bloco (a janela de sempre) sem abrir o bloco; no caderno, embaixo à direita, na altura dos horários; na lista, no
   * fim da linha, antes da seta. Fica no Tab (é um botão de ação); no Selecionar e na Tela cheia, não há.
   */
  _pencil(b, where) {
    return html`<button type="button" class="pencil ${where}" aria-label="Editar bloco" title="Editar bloco" @click=${(e) => {
      e.stopPropagation();
      this._haptic("light");
      this._openBlockSheet(b);
    }}>${icon("pencil")}</button>`;
  }

  /** The covers of some blocks. */
  _renderCovers(blocks) {
    return html`<div class="shelf" data-results>
      ${repeat(
        blocks,
        (b) => b.id,
        (b) => {
          const n = this._pagesOf(b.id).length;
          // Embaixo, quantas folhas o bloco tem; na etiqueta, o nome e de quem é (o quando abre fica no Ajustes)
          return html`<div class="front-cover" data-resultado style=${this._cv(b)}>
            <button class="cover" @click=${() => this._openPage(b.id)} aria-label="Abrir ${b.name}">
              <div class="sticker"><b>${b.name}</b>${this._whose(b) ? html`<small><span class="owner">${clip(this._whose(b), 19)}</span></small>` : nothing}</div>
              <div class="when"><span>${icon("notebook-text")}${plural(n, "folha", "folhas")}</span></div>
            </button>
            ${this._pencil(b, "on-cover")}
          </div>`;
        },
      )}
    </div>`;
  }

  /** Blocos em lista: uma linha por bloco (o ícone na cor dele, o nome, as folhas, de quem é, os equipamentos e quando abre),
   *  sem o que o nome do grupo já diz (como e grupo; 1.121.0). Selecionando, a linha marca (_renderSelRow). */
  _renderShelfList(blocks, how = "", group = "") {
    if (this._sel) return html`<div class="panel shelf-list" data-results>${repeat(blocks, (b) => b.id, (b) => this._renderSelRow(b, how))}</div>`;
    return html`<div class="panel shelf-list" data-results>
      ${repeat(
        blocks,
        (b) => b.id,
        (b) => {
          const when = this._whenParts(b).map((p) => p.label);
          const hint = [
            plural(this._pagesOf(b.id).length, "folha", "folhas"),
            how !== "quem" || b.so ? this._whose(b) : "",
            this._equipNames(b).filter((n) => how !== "equip" || n !== group).join(", "),
            ...(when.length ? when : ["Sem horário"]).filter((q) => how !== "hora" || q !== group),
          ].filter(Boolean).map((t) => t.replace(" ", "\u00a0")).join("\u00a0· "); // a linha não quebra entre o número e o nome dele
          return html`<div class="bl-line" data-resultado style=${this._cv(b)}>
            <button class="row block-row" @click=${() => this._openPage(b.id)} @contextmenu=${(e) => this._selHold(e, b)} aria-label="Abrir ${b.name}">
              <span class="tile">${icon("notebook")}</span>
              <span class="grow"><span class="label">${b.name}</span><span class="hint">${hint}</span></span>
              <span class="pencil-place"></span>${icon("chevron-right", "chev")}
            </button>
            ${this._pencil(b, "in-line")}
          </div>`;
        },
      )}
    </div>`;
  }

  /** Blocos › Arquivados: um grupo como os outros, no fim e fechado de início; a linha abre o bloco. */
  _renderArchived(list) {
    const open = this._archOpen;
    const sel = this._shelfList() && this._sel;
    return html`<section class="shelf-grp archived ${open ? "" : "shut"}" data-grupo="arquivados">
      <button type="button" class="grp-h" tabindex="-1" aria-expanded=${open ? "true" : "false"} @click=${(e) => {
        this._archOpen = !this._archOpen;
        window.semPular.segurar(e.currentTarget);
        this.requestUpdate();
      }}><span class="tile">${icon("archive")}</span><span class="grp-t"><b>Arquivados</b><span class="grp-n">${plural(list.length, "bloco", "blocos")}</span></span>${icon("chevron-down", "arrow")}</button>
      ${open
        ? html`<div class="panel shelf-list" data-results>${repeat(
            list,
            (b) => b.id,
            (b) => sel ? this._renderSelRow(b) : html`<button class="row block-row arch-row" data-resultado style=${this._cv(b)} @click=${() => this._openPage(b.id)} @contextmenu=${(e) => this._selHold(e, b)} aria-label="Abrir ${b.name} (arquivado)">
              <span class="tile">${icon("notebook")}</span>
              <span class="grow"><span class="label">${b.name}</span><span class="hint">${[plural(this._pagesOf(b.id).length, "folha", "folhas"), this._whose(b), `arquivado ${this._day(b.archived)}`].filter(Boolean).join(" · ")}</span></span>
              ${icon("chevron-right", "chev")}
            </button>`,
          )}</div>`
        : nothing}
    </section>`;
  }
};
