// Blocos: a estante, a categoria, de quem é, o Agrupar por, as capas e a lista. Mixed into <memoria-app>.
import { html, nothing, repeat } from "../../vendor/lit-all.min.js";
import { altoFechado } from "../shared/busca.js";
import { colorById, colorVars, local, plural, clip, firstLine } from "../helpers/util.js";
import { linksToText } from "../../../rootfs/app/helpers/links.js";
import { corDaPessoa } from "../../../rootfs/app/shared/cor-pessoas.js";
import { PERIODS, timeline, fmtMin, periodAt, periodTimes, sameName, ownerName, toMin } from "../../../rootfs/app/services/schedule.js";
import { SHELF_KEY, icon, COMECE, periodOf } from "../core/keys.js";

// Blocos em lista: "lista", or "" for the covers (kept on this device)
const VIEW_KEY = "memoria.blocos.vista";
// Blocos de quem: "" the person using it (theirs and everyone's), a name, or "*" every block (on this device)
const WHO_KEY = "memoria.blocos.pessoa";
// Blocos › Agrupar por (o que está escolhido, o bloco fechado e os grupos fechados ficam no aparelho)
const AGRUPAR_KEY = "memoria.blocos.agrupar";
const AGRUPAR_FECHADO_KEY = "memoria.blocos.agrupar-fechado";
const VER_FECHADO_KEY = "memoria.blocos.ver-fechado";  // O Ver como, uma linha que fecha sozinha
const GRUPOS_KEY = "memoria.blocos.grupos-fechados";
// Blocos › Filtros fechado
const SHELF_FOLD_KEY = "memoria.blocos.filtros";

export const ShelfScreen = (Base) => class extends Base {
  // ---------- Blocos

  /** The category chosen in Blocos (kept on this device): "" all, a category id or "sem". */
  _shelfCat() {
    return this._catEscolhida(SHELF_KEY, this._vistos(this._shelfWho()));
  }

  _catEscolhida(key, vistos) {
    if (!this._catsOn()) return "";
    const v = local.get(key, "") || "";
    if (v === "sem") return this._cats().length && this._allBlocks().some((b) => !this._cat(b.category)) ? "sem" : "";
    return this._catsFiltro(vistos).some((c) => c.id === v) ? v : "";
  }

  /** Os blocos à vista numa tela, antes da categoria: os de quem está escolhido no Filtros e, com arq, também os arquivados. */
  _vistos(who, arq = false) {
    return this._allBlocks().filter((b) => (arq || !b.archived) && this._ofWho(b, who));
  }

  /** As categorias que o Filtros mostra: as ativas e, das inativas, só as de algum bloco à vista. */
  _catsFiltro(vistos) {
    return this._catsOn() ? this._cats().filter((c) => !c.inactive || vistos.some((b) => b.category === c.id)) : [];
  }

  /** O nome da categoria do bloco nas telas ("" sem ela e, sempre, com o Usar categorias desligado). */
  _catNome(b) {
    return ((this._catsOn() && this._cat(b.category)) || {}).name || "";
  }

  _setShelfCat(v, key = SHELF_KEY) {
    this._haptic("light");
    local.set(key, v);
    this.requestUpdate();
  }

  /** The chips of the categories (Blocos and Buscar): Todas, each one (cats, the _catsFiltro) with its color, Sem categoria. */
  _renderCatChips(cats, fcat, key) {
    if (!cats.length) return nothing;
    const none = this._allBlocks().some((b) => !this._cat(b.category));
    const chip = (v, label, c = null, ic = "") => html`<button class="pick ${c ? "list" : ""} ${fcat === v ? "on" : ""}" style=${c ? colorVars(colorById(c.color) || colorById("grafite"), this._dark) : ""} aria-pressed=${fcat === v ? "true" : "false"} @click=${() => this._setShelfCat(v, key)}>${c ? html`<span class="dot"></span>` : icon(ic)}<span>${label}</span></button>`;
    return html`<div class="field"><span class="flabel" id="filtro-cat">${icon("tag", "lbl-ic")}Categoria</span><div class="chip-row cat-filter" role="group" aria-labelledby="filtro-cat"><div class="chip-track">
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
  _novoDono() {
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
    return this._whoField([...this._whoNames().map((n) => [n, n, "user-round", this._pessoaCor(n)]), ["*", "Todos", "users", ""]], who, (v) => this._setShelfWho(v, key));
  }

  /** O De quem é de um Filtros (Blocos, Folhas e, desde a 1.119.0, os Gráficos): [valor, nome, ícone, cor] de cada botão. */
  _whoField(opcoes, who, escolher) {
    return html`<div class="field"><span class="flabel" id="filtro-quem">${icon("user-round", "lbl-ic")}De quem é</span><div class="chip-row who-filter" role="radiogroup" aria-labelledby="filtro-quem"><div class="chip-track">
      ${opcoes.map(([v, nome, ic, cor]) => {
        const on = sameName(v, who);
        return html`<button class="pick ${cor ? "list" : ""} ${on ? "on" : ""}" style=${cor} role="radio" aria-checked=${on ? "true" : "false"} @click=${() => escolher(v)}>${cor ? html`<span class="dot"></span>` : icon(ic)}<span>${nome}</span></button>`;
      })}
    </div></div></div>`;
  }

  /** O Incluir arquivados de um Filtros (Folhas e Gráficos). */
  _renderArquivados(on, mudar) {
    return html`<div class="chip-row search-opts"><button class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${mudar}>${icon("archive")}<span>Incluir arquivados</span></button></div>`;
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
    if (!all.length) return html`<section class="page">${this._renderHead("Blocos", null)}${this._vazia("notebook-pen", "Comece um bloco", COMECE, true)}</section>`;
    const fcat = this._shelfCat();
    const who = this._shelfWho();
    const cats = this._catsFiltro(this._vistos(who));
    // O nome do bloco, a categoria ou de quem é
    const acha = (b) => this._casa("blocos", b.name, this._catNome(b), this._owner(b) || "");
    const inCat = (b) => this._ofWho(b, who) && (!fcat || (fcat === "sem" ? !this._cat(b.category) : b.category === fcat)) && acha(b);
    const blocks = this._blocks().filter(inCat);
    // Arquivados: at the end of the shelf, folded (the last archived first)
    const archived = all.filter((b) => b.archived && inCat(b)).sort((a, b) => b.archived - a.archived);
    // A busca e os filtros valem para a tela toda: no Seu dia, só os horários dos blocos à vista
    const passam = new Set(blocks.map((b) => b.id));
    const groups = timeline(this._schedule().filter((e) => passam.has(e.block)));
    // O Selecionar, que muda a categoria e o De quem é de vários blocos de uma vez, fica aqui, em Lista (era em Folhas). Os arquivados entram nele
    // com o grupo deles aberto
    const lista = this._shelfList();
    const sel = lista && !!this._sel;
    const marcaveis = this._archOpen ? [...blocks, ...archived] : blocks;
    const diaShut = (local.get(GRUPOS_KEY, []) || []).includes("seu-dia");
    const { min, cur } = this._slot();
    const ags = this._shelfAgrupar();
    const como = this._shelfComo(ags);
    // Os grupos do Agrupar e o Seu dia; ao lado da busca ou, sem ela, no fim de uma linha fina. O Filtros e o Agrupar e ver como num cartão só, com
    // o que mostram abertos: nos grupos de uma lista, já com um
    const dobrar = html`<button type="button" class="dobrar-tudo" data-cabecas=".shelf-grp > .grp-h" data-escopo=".page" data-min="1" hidden></button>`;
    // O Procurar bloco à vista já com um bloco, com o Abrir tudo e o Fechar tudo à direita dele (.busca-linha)
    return html`
      <section class="page">
        ${this._renderHead("Blocos", null)}
        ${this._buscaCampo("blocos", "Procurar bloco", !blocks.length && !archived.length, dobrar)}
        ${/* A classe busca deixa o Filtros e o Agrupar por de fora da marca do que se procura (o teclas.js) */ ""}
        <div class="panel alto-lista busca">
          ${this._whoOn() || cats.length
            ? this._renderFiltros("blocos-filtros", SHELF_FOLD_KEY, this._filtrosVal(who, fcat) || "Todos os blocos", html`${this._renderWhoChips(who, WHO_KEY)}${this._renderCatChips(cats, fcat, SHELF_KEY)}`)
            : nothing}
          ${this._renderAgrupar(ags, como)}
        </div>
        ${lista && (sel || blocks.length) ? this._renderSelHead(marcaveis, blocks.length) : nothing}
        ${this._renderShelfGroups(blocks, como)}
        ${archived.length ? this._renderArchived(archived) : nothing}
        ${!blocks.length && !archived.length && !this._buscando("blocos") ? this._semBlocos("Nenhum bloco com esses filtros.", "Limpar filtros", "x", { [WHO_KEY]: "*", [SHELF_KEY]: "" }) : nothing}
        ${/* O Seu dia é um grupo como os de Blocos (o .shelf-grp: o mesmo título, a mesma altura fechado), e fecha pelo título como eles */ ""}
        ${groups.length && !sel
          ? html`<section class="shelf-grp seu-dia ${diaShut ? "shut" : ""}" data-grupo="seu-dia">
              <button type="button" class="grp-h" tabindex="-1" aria-expanded=${diaShut ? "false" : "true"} @click=${(e) => this._dobraGrupo(GRUPOS_KEY, "seu-dia", e.currentTarget)}><span class="tile">${icon("calendar-clock")}</span><span class="grp-t"><b>Seu dia</b><span class="grp-n">${plural(groups.reduce((t, g) => t + g.entries.length, 0), "horário", "horários")}</span></span>${icon("chevron-down", "seta")}</button>
              ${diaShut ? nothing : html`<div class="dia-linhas">${groups.map((g) =>
                g.entries.map((e) => {
                  const eb = this._block(e.block);
                  if (!eb) return nothing;
                  const pg = e.page ? this._page(e.page) : null;
                  const why = e.kind === "period" ? `${periodOf(e.period).label}` : e.kind === "page" ? `Folha: ${clip(firstLine(linksToText(pg && pg.text)) || "em branco", 34)}` : "Horário fixo";
                  // 1.82.0 / 1.95.2: o horário que já passou hoje (antes da hora atual, mesmo fora de um horário ativo) fica apagado, com o ✓ verde
                  const isCur = !!cur && cur.min === g.min;
                  const passou = !isCur && g.min < min;
                  return html`<button class="day-row ${isCur ? "on" : ""} ${passou ? "passou" : ""}" aria-current=${isCur ? "time" : "false"} style=${this._cv(eb)} @click=${() => this._openPage(eb.id, e.page || null)}>
                    <b>${fmtMin(e.min)}</b><span class="dot"></span>
                    <span class="grow"><span class="label">${eb.name}</span><span class="hint">${why}</span></span>
                    ${isCur ? html`<span class="now-tag">agora</span>` : passou ? html`<span class="feito" aria-label="Já passou">${icon("check")}</span>` : icon("chevron-right")}
                  </button>`;
                }),
              )}</div>`}
            </section>`
          : nothing}
        ${sel ? this._renderSelBar(marcaveis) : nothing}
      </section>
    `;
  }

  /** Fecha ou abre um grupo de Blocos ou de Folhas; o aparelho lembra os fechados (key), e o título fica no mesmo lugar da
   *  tela, também no fim da página (o sempular.js). */
  _dobraGrupo(key, id, titulo) {
    const shut = new Set(local.get(key, []) || []);
    if (!shut.delete(id)) shut.add(id);
    local.set(key, [...shut]);
    window.semPular.segurar(titulo);
    this.requestUpdate();
  }

  /**
   * Blocos › Agrupar por Nenhum, Categoria (com categorias), De quem é (com o Controle por pessoa e mais de uma pessoa) e Horário (Manhã, Tarde,
   * Noite, Sem horário; um bloco que abre em mais de um período aparece em cada um).
   */
  _shelfAgrupar() {
    // 1.52.0 (PADROES.md): de início, a que mais ajuda (a primeira); o Nenhum por último
    return [
      ...(this._catsOn() && this._cats().length ? [["cat", "Categoria", "tag"]] : []),
      ...(this._whoOn() ? [["quem", "De quem é", "user-round"]] : []),
      ...this._invAgrupar(),
      ["hora", "Horário", "clock"],
      ["nenhum", "Nenhum", "layout-grid"],
    ];
  }

  /** O Cômodo e o Equipamento no Agrupar por (Blocos e Buscar), com as opções ligadas e o InventarIA lido. */
  _invAgrupar() {
    return [...(this._roomsOn() && this._invRooms().length ? [["comodo", "Cômodo", "door-open"]] : []), ...(this._equipsOn() && this._invItems().length ? [["equip", "Equipamento", "package"]] : [])];
  }

  /** The grouping now: the one chosen on this device, or the first; Nenhum is "". */
  _shelfComo(ags = this._shelfAgrupar()) {
    const v = local.get(AGRUPAR_KEY, "") || "";
    const k = ags.some(([x]) => x === v) ? v : ags[0][0];
    return k === "nenhum" ? "" : k;
  }

  /** The Agrupar por block: the small title that folds it (folded, the choice at its side), the choices in one bar. */
  /**
   * Um bloco só, que fecha como o Filtros; aberto, o Agrupar (com duas escolhas ou mais) e o Ver como (Capas ou Lista); fechado, os dois escolhidos
   * ao lado do título. O título é Agrupar, e a primeira barra, Por.
   */
  _renderAgrupar(ags, como) {
    // Duas linhas, como o Filtros: o Agrupar por (com duas escolhas ou mais) e o Ver como (Capas ou Lista), cada uma fecha sozinha (o aparelho
    // lembra) e, fechada, diz o escolhido ao lado; as escolhas logo abaixo, sem o subtítulo
    const cur = como || "nenhum";
    const agrupa = ags.length > 1;
    const list = this._shelfList();
    const pick = (k) => {
      this._haptic("light");
      local.set(AGRUPAR_KEY, k);
      this.requestUpdate();
    };
    const linha = (id, chave, ic, titulo, val, corpo) => {
      const shut = altoFechado(local.get(chave));
      return html`<div class="agrupar ${shut ? "fechado" : ""}">
        <button type="button" class="agrupar-l" id=${id} tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => (local.set(chave, !shut), this.requestUpdate())}>${icon(ic, "lbl-ic")}<span>${titulo}</span>${shut ? html`<span class="agrupar-val">· ${val}</span>` : nothing}${icon("chevron-down", "seta")}</button>
        ${shut ? nothing : corpo(id)}
      </div>`;
    };
    const verOps = [[false, "Capas", "layout-grid"], [true, "Lista", "list"]];
    return html`${agrupa
        ? linha("blocos-agrupar", AGRUPAR_FECHADO_KEY, "layers", "Agrupar por", (ags.find(([k]) => k === cur) || ags[0])[1], (id) => html`<div class="seg agrupar-seg" role="radiogroup" aria-labelledby=${id} style="--n:${ags.length}">
            ${ags.map(([k, n, ic]) => html`<button type="button" class=${cur === k ? "on" : ""} role="radio" aria-checked=${cur === k ? "true" : "false"} @click=${() => pick(k)}>${icon(ic)}<span>${n}</span></button>`)}
          </div>`)
        : nothing}
      ${linha("blocos-ver", VER_FECHADO_KEY, "layout-grid", "Ver como", list ? "Lista" : "Capas", (id) => html`<div class="seg agrupar-seg ver-seg" role="radiogroup" aria-labelledby=${id} style="--n:2">
          ${verOps.map(([v, n, ic]) => html`<button type="button" class=${list === v ? "on" : ""} role="radio" aria-checked=${list === v ? "true" : "false"} @click=${() => this._setShelfView(v)}>${icon(ic)}<span>${n}</span></button>`)}
        </div>`)}`;
  }

  /** The groups of Blocos for Agrupar por: [{k, nome, ic, cor?, blocks}], in order, only the ones with blocks. */
  _shelfGroups(blocks, como) {
    // Com o Nenhum, os blocos num cartão só (Blocos, com quantos), que fecha como os outros grupos
    if (!como) return blocks.length ? [{ k: "", nome: "Blocos", ic: "notebook", blocks }] : [];
    const m = new Map();
    const put = (k, b) => (m.has(k) ? m.get(k) : m.set(k, []).get(k)).push(b);
    let ordem;
    if (como === "cat") {
      for (const b of blocks) put(this._cat(b.category) ? b.category : "", b);
      ordem = [...this._cats().map((c) => ({ k: c.id, nome: c.name, ic: "tag", cor: c.color })), { k: "", nome: "Sem categoria", ic: "tag" }];
    } else if (como === "quem") {
      const names = this._whoNames();
      for (const b of blocks) put(b.owner ? names.find((n) => sameName(n, b.owner)) || ownerName(b.owner) : "", b);
      ordem = [...names.map((n) => ({ k: n, nome: n, ic: "user-round", cor: corDaPessoa(this._pessoas || [], n) })), { k: "", nome: "De todos", ic: "users" }];
    } else if (como === "comodo") {
      // O primeiro cômodo do bloco (sem cômodo, o dos equipamentos dele), como no Buscar do ResolvIA
      const rooms = this._invRooms();
      for (const b of blocks) put(this._roomsOfBlock(b).find((id) => rooms.some((c) => c.id === id)) || "", b);
      ordem = [...rooms.map((c) => ({ k: c.id, nome: c.nome, ic: "door-open", cor: c.cor })), { k: "", nome: "Sem cômodo", ic: "door-open" }];
    } else if (como === "equip") {
      const items = this._invItems();
      for (const b of blocks) put((b.equips || []).find((id) => items.some((i) => i.id === id)) || "", b);
      ordem = [...items.map((i) => ({ k: i.id, nome: i.nome, ic: "package" })), { k: "", nome: "Sem equipamento", ic: "package" }];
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
      ordem = [...PERIODS.map((p) => ({ k: p.id, nome: p.label, ic: p.icon })), { k: "", nome: "Sem horário", ic: "notebook" }];
    }
    return ordem.filter((g) => m.has(g.k)).map((g) => ({ ...g, blocks: m.get(g.k) }));
  }

  /** Blocos grouped: each group with the icon, the name and how many, folding by its title. */
  /**
   * Cada grupo na largura toda e, em Lista, no computador (a partir de 1000 px, fora da Tela cheia), os blocos dele em duas colunas (o CSS de
   * .shelf-grp > .panel.shelf-list). Em Capas, no computador, os grupos de até três capas (data-capas) ficam lado a lado (o .shelf-grps).
   */
  _renderShelfGroups(blocks, como) {
    const shut = new Set(local.get(GRUPOS_KEY, []) || []);
    const list = this._shelfList();
    const grupos = this._shelfGroups(blocks, como).map((g) => {
      const id = `${como}:${g.k || "-"}`;
      const off = shut.has(id);
      const n = g.blocks.length;
      const cv = g.cor ? colorVars(colorById(g.cor) || colorById("grafite"), this._dark) : "";
      return html`<section class="shelf-grp ${off ? "shut" : ""}" data-grupo=${id} data-capas=${!list && n <= 3 ? n : nothing}>
          <button type="button" class="grp-h" style=${cv} tabindex="-1" aria-expanded=${off ? "false" : "true"} @click=${(e) => this._dobraGrupo(GRUPOS_KEY, id, e.currentTarget)}>
            <span class="tile">${icon(g.ic)}</span><span class="grp-t"><b>${g.nome}</b><span class="grp-n">${plural(n, "bloco", "blocos")}</span></span>${icon("chevron-down", "seta")}
          </button>
          ${off ? nothing : list ? this._renderShelfList(g.blocks, como, g.nome) : this._renderCovers(g.blocks)}
        </section>`;
    }); // O + da barra cria
    return list ? html`${grupos}` : html`<div class="shelf-grps">${grupos}</div>`;
  }

  /** A lista que os filtros deixaram sem nenhum bloco: a frase e o botão que muda as escolhas guardadas no aparelho (chaves)
   *  ou, nos Gráficos, as da tela (a função). */
  _semBlocos(frase, rotulo, ic, chaves) {
    return html`<div class="busca-nada" role="status"><p>${frase}</p><button type="button" class="btn outline" @click=${() => {
      if (typeof chaves === "function") return chaves();
      this._haptic("light");
      for (const [k, v] of Object.entries(chaves)) local.set(k, v);
      this.requestUpdate();
    }}>${icon(ic)}${rotulo}</button></div>`;
  }

  /**
   * O lápis que abre o Ajustes do bloco (a janela de sempre) sem abrir o bloco; no caderno, embaixo à direita, na altura dos horários; na lista, no
   * fim da linha, antes da seta. Fica no Tab (é um botão de ação); no Selecionar e na Tela cheia, não há.
   */
  _lapis(b, onde) {
    return html`<button type="button" class="lapis ${onde}" aria-label="Editar bloco" title="Editar bloco" @click=${(e) => {
      e.stopPropagation();
      this._haptic("light");
      this._openBlockSheet(b);
    }}>${icon("pencil")}</button>`;
  }

  /** The covers of some blocks. */
  _renderCovers(blocks) {
    return html`<div class="shelf" data-resultados>
      ${repeat(
        blocks,
        (b) => b.id,
        (b) => {
          const n = this._pagesOf(b.id).length;
          // Embaixo, quantas folhas o bloco tem; na etiqueta, o nome e de quem é (o quando abre fica no Ajustes)
          return html`<div class="capa" data-resultado style=${this._cv(b)}>
            <button class="cover" @click=${() => this._openPage(b.id)} aria-label="Abrir ${b.name}">
              <div class="sticker"><b>${b.name}</b>${this._deQuem(b) ? html`<small><span class="owner">${clip(this._deQuem(b), 19)}</span></small>` : nothing}</div>
              <div class="when"><span>${icon("notebook-text")}${plural(n, "folha", "folhas")}</span></div>
            </button>
            ${this._lapis(b, "na-capa")}
          </div>`;
        },
      )}
    </div>`;
  }

  /** Blocos em lista: uma linha por bloco (o ícone na cor dele, o nome, as folhas, de quem é, os equipamentos e quando abre),
   *  sem o que o nome do grupo já diz (como e grupo; 1.121.0). Selecionando, a linha marca (_renderSelRow). */
  _renderShelfList(blocks, como = "", grupo = "") {
    if (this._sel) return html`<div class="panel shelf-list" data-resultados>${repeat(blocks, (b) => b.id, (b) => this._renderSelRow(b, como))}</div>`;
    return html`<div class="panel shelf-list" data-resultados>
      ${repeat(
        blocks,
        (b) => b.id,
        (b) => {
          const quando = this._whenParts(b).map((p) => p.label);
          const hint = [
            plural(this._pagesOf(b.id).length, "folha", "folhas"),
            como !== "quem" || b.so ? this._deQuem(b) : "",
            this._equipNames(b).filter((n) => como !== "equip" || n !== grupo).join(", "),
            ...(quando.length ? quando : ["Sem horário"]).filter((q) => como !== "hora" || q !== grupo),
          ].filter(Boolean).map((t) => t.replace(" ", "\u00a0")).join("\u00a0· "); // a linha não quebra entre o número e o nome dele
          return html`<div class="bl-linha" data-resultado style=${this._cv(b)}>
            <button class="row block-row" @click=${() => this._openPage(b.id)} @contextmenu=${(e) => this._selSegura(e, b)} aria-label="Abrir ${b.name}">
              <span class="tile">${icon("notebook")}</span>
              <span class="grow"><span class="label">${b.name}</span><span class="hint">${hint}</span></span>
              <span class="lapis-lugar"></span>${icon("chevron-right", "chev")}
            </button>
            ${this._lapis(b, "na-linha")}
          </div>`;
        },
      )}
    </div>`;
  }

  /** Blocos › Arquivados: um grupo como os outros, no fim e fechado de início; a linha abre o bloco. */
  _renderArchived(list) {
    const open = this._archOpen;
    const sel = this._shelfList() && this._sel;
    return html`<section class="shelf-grp arquivados ${open ? "" : "shut"}" data-grupo="arquivados">
      <button type="button" class="grp-h" tabindex="-1" aria-expanded=${open ? "true" : "false"} @click=${(e) => {
        this._archOpen = !this._archOpen;
        window.semPular.segurar(e.currentTarget);
        this.requestUpdate();
      }}><span class="tile">${icon("archive")}</span><span class="grp-t"><b>Arquivados</b><span class="grp-n">${plural(list.length, "bloco", "blocos")}</span></span>${icon("chevron-down", "seta")}</button>
      ${open
        ? html`<div class="panel shelf-list" data-resultados>${repeat(
            list,
            (b) => b.id,
            (b) => sel ? this._renderSelRow(b) : html`<button class="row block-row arch-row" data-resultado style=${this._cv(b)} @click=${() => this._openPage(b.id)} @contextmenu=${(e) => this._selSegura(e, b)} aria-label="Abrir ${b.name} (arquivado)">
              <span class="tile">${icon("notebook")}</span>
              <span class="grow"><span class="label">${b.name}</span><span class="hint">${[plural(this._pagesOf(b.id).length, "folha", "folhas"), this._deQuem(b), `arquivado ${this._day(b.archived)}`].filter(Boolean).join(" · ")}</span></span>
              ${icon("chevron-right", "chev")}
            </button>`,
          )}</div>`
        : nothing}
    </section>`;
  }
};
