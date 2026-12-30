// A tela Folhas: todas as folhas da casa, da que mudou por último para a mais antiga, com a primeira linha do texto, o bloco (o ícone na cor dele) e
// o dia. O Procurar, o Filtros e o Agrupar por valem para as folhas; o Selecionar dos blocos ficou em Blocos › Lista. A lista é inteira, sem botão
// de mostrar mais, e uma casa pode ter milhares de folhas: as primeiras LEVA linhas são desenhadas na hora, e o resto entra sozinho quando o fim
// delas chega perto. A conta do alto, o Procurar, o Abrir tudo e as setas valem para todas.
import { guard, html, nothing, repeat, staticHtml, unsafeStatic } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { closedTop } from "../shared/search.js";
import { colorById, colorVars, local, brands, plural, writtenAt } from "../helpers/util.js";
import { saidOfPhotos, photosOf, linksToText, noPhotos } from "../../../rootfs/app/helpers/links.js";
import { foundIn, folded, whereFound, photoExcerpt } from "../../../rootfs/app/helpers/writing.js";

export const BATCH_SIZE = 200; // as linhas da primeira vez, e as que entram a cada vez
const SLICE = 20; // as linhas vão em fatias, e o navegador só desenha as que estão perto da tela (o .slice do CSS)
const FEW = 20; // as de um grupo aberto depois das primeiras LEVA: nunca o título sozinho
const NEAR = 1600; // os px que faltam para chegar às que ainda não entraram, para entrarem
const NAME = 150; // as letras de um nome; a primeira linha mais comprida que isso é um parágrafo
const EXCERPT = 300; // as do trecho, que mostra até duas linhas da tela

// as escolhas da tela, guardadas no aparelho (o caminho e as chaves são de quando ela se chamava Buscar)
const SEARCH_WHO_KEY = "memoria.buscar.pessoa"; // De quem é: "" quem usa (as dela e as de todos), um nome ou "*"
const SEARCH_CAT_KEY = "memoria.buscar.categoria"; // "" todas, uma categoria ou "sem"
const SEARCH_ARCH_KEY = "memoria.buscar.arquivados";
const SEARCH_FOLD_KEY = "memoria.buscar.filtros"; // o Filtros fechado
const SEARCH_GROUP_KEY = "memoria.buscar.agrupar"; // cat, quem, comodo, equip ou nenhum
const SEARCH_GROUP_CLOSED_KEY = "memoria.buscar.agrupar.fechado";
const SEARCH_GROUPS_KEY = "memoria.buscar.grupos"; // os grupos fechados

// cada ícone é um modelo só, usado em todas as linhas (com o unsafeSVG, o navegador lê o desenho de novo em cada uma)
const drawings = {};
const icon = (name, cls = "") =>
  (drawings[`${name} ${cls}`] ||= staticHtml`<svg class="i ${unsafeStatic(cls)}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeStatic(ICONS[name] || ICONS.notebook)}</svg>`);

// o que já se leu de cada folha, enquanto ela não muda (a que muda é um objeto novo): com milhares, cada letra do Procurar
// não lê tudo de novo
const readItems = new WeakMap();
function read(p, k, does) {
  let l = readItems.get(p);
  if (!l) readItems.set(p, (l = {}));
  return k in l ? l[k] : (l[k] = does(p.text || ""));
}

/** Uma linha como se lê: os links pelo nome, sem os códigos do negrito e da cor e sem as fotos. */
const clean = (row) => linksToText(noPhotos(row)).replace(/\s+/g, " ").trim();
/** Corta em até n letras, no fim de uma palavra. */
const cuts = (s, n) => (s.length <= n ? s : `${s.slice(0, Math.max(s.lastIndexOf(" ", n), 0) || n)}…`);

/** A primeira linha escrita, como se lê, e onde o nome termina nela: no fim; num parágrafo comprido, no fim da primeira frase ou,
 *  sem ponto, de uma palavra. */
const firstOfGroup = (p) =>
  read(p, "primeira", (text) => {
    const row = text.split("\n").reduce((found, l) => found || clean(l), "") || (photosOf(text).length ? "Foto" : "");
    if (row.length <= NAME) return [row, row.length];
    const sentence = row.slice(0, NAME + 1).match(/^.{40,}?[.!?…](?=\s)/);
    return [row, sentence ? sentence[0].length : Math.max(row.lastIndexOf(" ", NAME), 0) || NAME];
  });

/** O nome da folha na lista, sempre inteiro ("": em branco). */
export function nameOf(p) {
  const [row, end] = firstOfGroup(p);
  return row.slice(0, end);
}

/** O que vem depois do nome, numa linha só, com as linhas separadas por « · ». */
const restOf = (p) =>
  read(p, "resto", (text) => {
    const [row, end] = firstOfGroup(p);
    return [row.slice(end).trim(), ...text.split("\n").map(clean).filter(Boolean).slice(1)].filter(Boolean).join(" · ");
  });

/** Embaixo do nome: o resto de um parágrafo comprido; procurando, o pedaço da folha com o que se procura (se isso só está no nome
 *  dela ou do bloco, o que vem depois do nome). */
export function excerptOf(p, q) {
  const [row, end] = firstOfGroup(p);
  if (!q) return cuts(row.slice(end).trim(), EXCERPT);
  const photo = photoExcerpt(p, q);
  if (photo) return cuts(photo, EXCERPT);
  const rest = restOf(p);
  const at = whereFound(rest, q, nameOf(p));
  if (at <= 60) return cuts(rest, EXCERPT);
  // a partir de uma palavra inteira, perto de 40 letras antes
  return `…${cuts(rest.slice(Math.min(at, rest.indexOf(" ", at - 40) + 1)), EXCERPT)}`;
}

/** As folhas dos blocos, da que mudou por último para a mais antiga, e as dos arquivados no fim: [{b, p}]. */
export const sheetsOf = (blocks, pages) =>
  blocks
    .flatMap((b) => pages(b).map((p) => ({ b, p })))
    .sort((x, y) => Number(!!x.b.archived) - Number(!!y.b.archived) || y.p.updated - x.p.updated || y.p.created - x.p.created);

/** O texto da folha como o Procurar o vê; E o que há nas fotos dela. */
const textOf = (p) => read(p, "dobrado", (text) => folded(p.fotos ? `${text}\n${saidOfPhotos(p)}` : text));

/**
 * As folhas com o que se procura: todas as palavras, em qualquer ordem. Antes as que têm a frase como foi escrita, depois as
 * que têm as palavras no texto e, por último, as que só têm com o nome do bloco («mercado leite» acha o leite nas folhas do
 * Mercado); em cada parte, na ordem em que vieram, com as dos arquivados no fim.
 */
export function search(sheets, q) {
  const sentence = folded(q);
  if (!sentence) return sheets;
  const words = sentence.split(" ");
  const stillMissing = new Map(); // de cada bloco, as palavras que o nome dele não tem
  const piles = [[], [], [], [], [], []];
  for (const f of sheets) {
    if (!stillMissing.has(f.b)) {
      const name = folded(f.b.name);
      stillMissing.set(f.b, words.filter((w) => !name.includes(w)));
    }
    const text = textOf(f.p);
    const missing = stillMissing.get(f.b);
    const note = foundIn(text, sentence) || (missing.length < words.length && missing.every((w) => text.includes(w)) ? 0 : -1);
    if (note >= 0) piles[(f.b.archived ? 3 : 0) + 2 - note].push(f);
  }
  return piles.flat();
}

/**
 * As linhas de cada grupo aberto que são desenhadas, [ate, de]: do começo até `ate` e de `de` até o fim. De início, as primeiras
 * LEVA da tela; depois, as que a pessoa alcançou (alcance, por grupo). As duas pontas juntas: o grupo inteiro.
 */
export function cashRows(groups, reach = {}) {
  let remains = BATCH_SIZE;
  return groups.map((g) => {
    const n = g.fechado ? 0 : g.folhas.length;
    const [until = 0, src = n] = reach[g.id] || [];
    const goes = Math.min(n, Math.max(until, remains, FEW));
    remains = Math.max(0, remains - goes);
    return goes >= src ? [n, n] : [goes, Math.min(src, n)];
  });
}

/** As linhas de [de, ate) em fatias de lugar fixo (de FATIA em FATIA desde o começo da lista): uma que entra não mexe nas outras. */
function slices(sheets, src, until) {
  const out = [];
  for (let i = src; i < until; ) {
    const n = Math.floor(i / SLICE);
    const end = Math.min(until, (n + 1) * SLICE);
    out.push({ n, folhas: sheets.slice(i, end) });
    i = end;
  }
  return out;
}

/** O texto com o que se procura marcado. */
function highlighter(text, q) {
  const out = [];
  let src = 0;
  for (const [a, b] of q ? brands(text, q) : []) {
    if (a > src) out.push(text.slice(src, a));
    out.push(html`<mark>${text.slice(a, b)}</mark>`);
    src = b;
  }
  if (src < text.length) out.push(text.slice(src));
  return out;
}

export const SheetsMixin = (Base) =>
  class extends Base {
    connectedCallback() {
      super.connectedCallback();
      // antes do keyboard-keys.js, que leva o End à última linha desenhada
      this._folhasTecla = this._folhasTecla || ((e) => this._sheetsEnd(e));
      window.addEventListener("keydown", this._folhasTecla, true);
    }

    disconnectedCallback() {
      clearTimeout(this._folhasLendo);
      window.removeEventListener("keydown", this._folhasTecla, true);
      super.disconnectedCallback();
    }

    _renderSearch() {
      const blocks = this._allBlocks();
      // a casa sem nenhum bloco ou sem nenhuma folha: nada para procurar nem para filtrar
      const blank = (text, first) => html`<section class="page">${this._renderHead("Folhas", null)}${this._blank("file-text", "Nenhuma folha", html`<p>${text}</p>`, first, true)}</section>`;
      if (!blocks.length) return blank("Cada folha fica dentro de um bloco. Crie o primeiro.", true);
      if (!this._data.pages.length) return blank("Toque em Adicionar para escrever a primeira.", false);
      const q = this._query.trim();
      const who = this._shelfWho(SEARCH_WHO_KEY);
      const withFile = this._withArchived();
      const cat = this._searchCat();
      const seenItems = this._watchedItems(who, withFile);
      const fromScreen = seenItems.filter((b) => !cat || (cat === "sem" ? !this._cat(b.category) : b.category === cat));
      const sheets = this._screenSheets(fromScreen, q);
      const ags = this._searchGroup();
      const how = this._searchAs(ags);
      return html`
        <section class="page">
          ${this._renderHead("Folhas", null)}
          <div class="search-line">
            <label class="search-box">
              ${icon("search")}
              <input type="search" placeholder="Procurar" .value=${this._query} @input=${(e) => (this._query = e.target.value)} enterkeyhint="search" aria-label="Procurar nas folhas" /><kbd aria-hidden="true">/</kbd>
              ${this._query ? html`<button class="icon-btn" @click=${() => (this._query = "")} aria-label="Limpar">${icon("x")}</button>` : nothing}
            </label>
            <button type="button" class="fold-all-button" data-cabecas=".shelf-grp > .grp-h" data-escopo=".page" data-min="1" hidden></button>
          </div>
          ${this._renderSearchFilters(who, this._catsFilter(seenItems), cat, withFile, sheets.length ? this._renderSearchGroupBy(ags, how) : nothing)}
          ${sheets.length
            ? this._renderSheets(this._sheetsGroups(fromScreen, sheets, how), sheets.length, q, [how, who, cat, withFile])
            : q
              ? this._searchNothing("", "", () => (this._query = ""))
              : this._data.pages.every((p) => (this._block(p.block) || { archived: true }).archived)
                ? this._noBlocks("Todas as folhas estão em blocos arquivados.", "Incluir arquivados", "archive", { [SEARCH_ARCH_KEY]: true })
                : this._noBlocks("Nenhuma folha com esses filtros.", "Limpar filtros", "x", { [SEARCH_WHO_KEY]: "*", [SEARCH_CAT_KEY]: "" })}
        </section>
      `;
    }

    /** As folhas dos blocos da tela, na ordem; a mesma lista enquanto nada muda (a tela é desenhada a toda hora). */
    _screenSheets(blocks, q) {
      const m = this._folhasMemo;
      const equal = m && m.data === this._data && m.blocos.length === blocks.length && m.blocos.every((b, i) => b === blocks[i]);
      const everyOne = equal ? m.todas : sheetsOf(blocks, (b) => this._pagesOf(b.id));
      if (!equal) this._sheetsRead(everyOne);
      const sheets = equal && m.q === q ? m.folhas : search(everyOne, q);
      this._folhasMemo = { data: this._data, blocos: blocks, todas: everyOne, q, folhas: sheets };
      return sheets;
    }

    /** Lê o texto das folhas aos poucos, com a tela livre: a primeira letra do Procurar não espera por milhares. */
    _sheetsRead(sheets, src = 0) {
      clearTimeout(this._folhasLendo);
      if (src >= sheets.length) return;
      this._folhasLendo = setTimeout(() => {
        for (const f of sheets.slice(src, src + 300)) textOf(f.p);
        this._sheetsRead(sheets, src + 300);
      }, 20);
    }

    /** As folhas nos grupos do Agrupar por (os de Blocos, na ordem deles), só os que têm alguma; com o Nenhum, um grupo só. */
    _sheetsGroups(blocks, sheets, how) {
      const closed = new Set(local.get(SEARCH_GROUPS_KEY, []) || []);
      const group = (g) => ({ ...g, id: `${how}:${g.k || "-"}`, fechado: closed.has(`${how}:${g.k || "-"}`) });
      if (!how) return [{ ...group({ k: "", nome: "Folhas", ic: "file-text" }), folhas: sheets }];
      const groups = this._shelfGroups(blocks, how).map((g) => ({ ...group(g), folhas: [] }));
      const src = new Map(groups.flatMap((g) => g.blocks.map((b) => [b.id, g])));
      for (const f of sheets) src.get(f.b.id).folhas.push(f);
      return groups.filter((g) => g.folhas.length);
    }

    /** A contagem de todas e os grupos, cada um num cartão que fecha pelo título. escolhas: mudou uma, a lista recomeça. */
    _renderSheets(groups, total, q, choices) {
      const key = JSON.stringify([q, ...choices]);
      if (!this._folhasAlcance || this._folhasAlcance.chave !== key) this._folhasAlcance = { chave: key, linhas: {} };
      const sight = cashRows(groups, this._folhasAlcance.linhas);
      const today = new Date(this._now);
      // uma fatia só é montada de novo quando uma folha dela, o bloco, a busca, o dia ou o tema mudou
      const slicePart = (l) => html`<div class="slice">${guard([q, this._dark, today.toDateString(), ...l.folhas.flatMap((f) => [f.p, f.b])], () => repeat(l.folhas, (f) => f.p.id, (f) => this._sheetRow(f, q, today)))}</div>`;
      return html`<div class="sel-head"><span class="sel-n">${q ? plural(total, "folha encontrada", "folhas encontradas") : plural(total, "folha", "folhas")}</span></div>
        ${repeat(
          groups,
          (g) => g.id,
          (g, i) => {
            const [until, src] = sight[i];
            const cv = g.cor ? colorVars(colorById(g.cor) || colorById("grafite"), this._dark) : "";
            return html`<section class="shelf-grp ${g.fechado ? "shut" : ""}" data-grupo=${g.id}>
              <button type="button" class="grp-h" style=${cv} tabindex="-1" aria-expanded=${g.fechado ? "false" : "true"} @click=${(e) => this._foldsGroup(SEARCH_GROUPS_KEY, g.id, e.currentTarget)}>
                <span class="tile">${icon(g.ic)}</span><span class="grp-t"><b>${g.nome}</b><span class="grp-n">${plural(g.folhas.length, "folha", "folhas")}</span></span>${icon("chevron-down", "arrow")}
              </button>
              ${g.fechado
                ? nothing
                : html`<div class="panel shelf-list" data-results>
                    ${repeat(slices(g.folhas, 0, until), (l) => l.n, slicePart)}
                    ${until < src ? html`<div class="remaining" data-ate=${until} data-de=${src}></div>` : nothing}
                    ${repeat(slices(g.folhas, src, g.folhas.length), (l) => l.n, slicePart)}
                  </div>`}
            </section>`;
          },
        )}`;
    }

    _sheetRow({ b, p }, q, today) {
      const name = nameOf(p);
      const excerpt = excerptOf(p, q);
      return html`<button class="row block-row page-sheet" data-resultado data-folha=${p.id} @click=${(e) => this._openNotebookPage(b, p, q, e.currentTarget)}>
        <span class="tile" style=${this._cv(b)}>${icon("notebook")}</span>
        <span class="grow">
          <span class="label">${name ? highlighter(name, q) : (this._data.wifi || {})[p.id] ? "Wi-Fi da visita" : "Folha em branco"}</span>
          ${excerpt ? html`<span class="hint excerpt">${highlighter(excerpt, q)}</span>` : nothing}
          <span class="hint where-to"><span>${highlighter(b.name, q)}</span><span> · ${writtenAt(p.updated, today)}${b.archived ? " · arquivado" : ""}</span></span>
        </span>
        ${icon("chevron-right", "chev")}
      </button>`;
    }

    /** Abre a folha tocada; achada pela busca, o que se procurou continua marcado nela (o _highlightLater). */
    _openNotebookPage(b, p, q, row) {
      this._achada = q ? p.id : "";
      this._folhasDeixou = { id: p.id, y: row.getBoundingClientRect().top };
      this._openPage(b.id, p.id);
    }

    /** O Voltar da folha: a linha dela no mesmo lugar da tela (antes, a lista voltava ao começo). */
    async _sheetsInPlace() {
      const before = this._folhasDeixou;
      this._folhasDeixou = null;
      await this.updateComplete;
      const row = before && this.renderRoot.querySelector(`.page-sheet[data-folha="${before.id}"]`);
      if (!row) return;
      const put = () => this.renderRoot.querySelector("main")?.scrollBy({ top: row.getBoundingClientRect().top - before.y, behavior: "instant" });
      put();
      // as fatias perto dela só têm a altura de verdade depois de desenhadas: acerta de novo
      requestAnimationFrame(() => requestAnimationFrame(put));
    }

    // ---------- o resto da lista entra sozinho (a .remaining marca o lugar das folhas que ainda não entraram)

    /** Depois de cada desenho: vigia as listas que ainda têm folhas por entrar. */
    _sheetsWatch() {
      if (this._folhasOlho) this._folhasOlho.disconnect();
      this._folhasOlho = null;
      const stillMissing = this.renderRoot.querySelectorAll(".remaining");
      if (!stillMissing.length) return;
      this._folhasOlho = new IntersectionObserver((seenItems) => this._sheetsNearby(seenItems.filter((v) => v.isIntersecting).map((v) => v.target)), {
        root: this.renderRoot.querySelector("main"),
        rootMargin: `${NEAR}px 0px`,
      });
      for (const f of stillMissing) this._folhasOlho.observe(f);
    }

    /** O lugar das que faltam chegou perto: entram mais LEVA ali. Para quem desce, as seguintes; para quem vem de baixo (o lugar está
     *  acima da tela), as de antes das que já se veem. */
    _sheetsNearby(stillMissing) {
      if (!stillMissing.length || !this._folhasAlcance) return;
      const main = this.renderRoot.querySelector("main");
      const top = (el) => el.getBoundingClientRect().top;
      let stays = null;
      for (const f of stillMissing) {
        const above = top(f) < top(main);
        if (above) stays = f.nextElementSibling ? f.nextElementSibling.firstElementChild : f.closest(".shelf-grp").nextElementSibling;
        this._sheetsEnter(f, above);
      }
      // o que entra acima da tela não a mexe: o Chrome e o Firefox seguram a rolagem sozinhos; o Safari, não
      if (!stays || CSS.supports("overflow-anchor", "auto")) return;
      const before = top(stays);
      this.updateComplete.then(() => main.scrollBy({ top: top(stays) - before, behavior: "instant" }));
    }

    /** Mais uma leva de um grupo: no fim do que já entrou do começo ou, com noFim, antes do que já entrou do fim. */
    _sheetsEnter(f, atEnd) {
      const { ate: until, de: src } = f.dataset;
      this._folhasAlcance.linhas[f.closest(".shelf-grp").dataset.grupo] = atEnd ? [Number(until), (Math.ceil(src / BATCH_SIZE) - 1) * BATCH_SIZE] : [(Math.floor(until / BATCH_SIZE) + 1) * BATCH_SIZE, Number(src)];
      this.requestUpdate();
    }

    /** O End numa folha da lista vai à última de todas, também com parte da lista por entrar. */
    async _sheetsEnd(e) {
      const focus = e.key === "End" ? this.renderRoot && this.renderRoot.activeElement : null;
      if (!focus || !focus.matches(".page-sheet")) return;
      const allLists = this.renderRoot.querySelectorAll(".shelf-grp:not(.shut)");
      const missing = allLists[allLists.length - 1].querySelector(".remaining");
      if (!missing) return; // a última lista está inteira: o keyboard-keys.js
      e.preventDefault();
      e.stopImmediatePropagation();
      if (!missing.nextElementSibling) this._sheetsEnter(missing, true);
      await this.updateComplete;
      const rows = this.renderRoot.querySelectorAll(".page-sheet");
      rows[rows.length - 1].focus();
    }

    // ---------- o Filtros e o Agrupar por

    /** A categoria escolhida em Folhas (guardada à parte da de Blocos). */
    _searchCat() {
      return this._chosenCat(SEARCH_CAT_KEY, this._watchedItems(this._shelfWho(SEARCH_WHO_KEY), this._withArchived()));
    }

    /** O Incluir arquivados, com algum bloco arquivado. */
    _withArchived() {
      return local.get(SEARCH_ARCH_KEY, false) === true && this._allBlocks().some((b) => b.archived);
    }

    /** O Filtros (De quem é, Categoria e Incluir arquivados, só o que houver para filtrar) e o Agrupar por, num cartão. */
    _renderSearchFilters(who, cats, cat, withFile, group = nothing) {
      const hasFile = this._allBlocks().some((b) => b.archived);
      const applyFilter = this._whoOn() || cats.length || hasFile;
      if (!applyFilter && group === nothing) return nothing;
      const isValid = [this._filtersVal(who, cat), withFile ? "Com arquivados" : ""].filter(Boolean).join(", ") || "Todas as folhas";
      return html`<div class="panel upper-list">${!applyFilter
        ? nothing
        : this._renderFilters(
            "filtros",
            SEARCH_FOLD_KEY,
            isValid,
            html`${this._renderWhoChips(who, SEARCH_WHO_KEY)}
              ${this._renderCatChips(cats, cat, SEARCH_CAT_KEY)}
              ${hasFile
                ? this._renderArchivedToggle(withFile, () => {
                    this._haptic("light");
                    local.set(SEARCH_ARCH_KEY, !withFile);
                    this.requestUpdate();
                  })
                : nothing}`,
          )}${group}</div>`;
    }

    /** A Categoria (com categorias), De quem é (com o Controle por pessoa), o Cômodo e o Equipamento (com o InventarIA) e, por último, o Nenhum. */
    _searchGroup() {
      return [
        ...(this._catsOn() && this._cats().length ? [["cat", "Categoria", "tag"]] : []),
        ...(this._whoOn() ? [["quem", "De quem é", "user-round"]] : []),
        ...this._invGroupBy(),
        ["nenhum", "Nenhum", "layout-grid"],
      ];
    }

    /** O agrupamento de agora ("": Nenhum): o que o aparelho guardou; de início, o Nenhum, com as mais novas da casa em cima. */
    _searchAs(ags = this._searchGroup()) {
      const v = local.get(SEARCH_GROUP_KEY, "") || "";
      return v !== "nenhum" && ags.some(([k]) => k === v) ? v : "";
    }

    /** O Agrupar por, com duas escolhas ou mais. */
    _renderSearchGroupBy(ags, how) {
      if (ags.length < 2) return nothing;
      const shut = closedTop(local.get(SEARCH_GROUP_CLOSED_KEY));
      const cur = how || "nenhum";
      const name = ags.find(([k]) => k === cur)[1];
      return html`<div class="grouping ${shut ? "is-closed" : ""}">
        <button type="button" class="grouping-l" id="fetch-grouping" tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => (local.set(SEARCH_GROUP_CLOSED_KEY, !shut), this.requestUpdate())}>${icon("layers", "lbl-ic")}<span>Agrupar por</span>${shut ? html`<span class="grouping-val">· ${name}</span>` : nothing}${icon("chevron-down", "arrow")}</button>
        ${shut
          ? nothing
          : html`<div class="seg grouping-seg" role="radiogroup" aria-labelledby="fetch-grouping" style="--n:${ags.length}">
              ${ags.map(([k, n, ic]) => html`<button type="button" class=${cur === k ? "on" : ""} role="radio" aria-checked=${cur === k ? "true" : "false"} @click=${() => {
                this._haptic("light");
                local.set(SEARCH_GROUP_KEY, k);
                this.requestUpdate();
              }}>${icon(ic)}<span>${n}</span></button>`)}
            </div>`}
      </div>`;
    }
  };
