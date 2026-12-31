// A busca e os filtros: em todas as listas, por pessoa, por cômodo e por prazo. Mixed into <resolvia-panel>.
import { html, nothing, repeat } from "../../vendor/lit-all.min.js";
import { hasAll } from "../shared/search.js";
import { stripMark } from "./points.js";
import { DUE_GROUPS } from "./suggest.js";
import { colorVars, fold, plural, whoseGroups, dueInfo, isDone, countOf } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { store, INCLUDE_KEY, GROUP_CLOSED_KEY } from "../core/keys.js";

const GROUP_KEY = "resolvia-buscar-agrupar"; // Buscar › Agrupar por (lista ou comodo), kept on the device

export const SearchScreen = (Base) => class extends Base {
  /** Buscar with the cursor in the box: from the "/" key and from the box of the home. */
  _toSearch() {
    this._focusSearch = true;
    if (this._view().name === "search") this._focusSearchBox();
    else this._go("/buscar");
  }

  _focusSearchBox() {
    const inp = this.renderRoot && this.renderRoot.querySelector("input[data-q='buscar']");
    if (!inp) return;
    this._focusSearch = false;
    inp.focus({ preventScroll: true });
    try {
      inp.setSelectionRange(inp.value.length, inp.value.length);
    } catch {
      /* type=search may refuse */
    }
  }

  // ---------- search

  /**
   * Buscar › Incluir › De quem é: Todos, or a person, whose lists show with the ones of everyone. Only when a list has a person (Personalizar › De
   * quem é). It opens on who uses the app; a choice lasts while it is open.
   */
  _renderSearchWho() {
    const people = this._searchPeople();
    if (!people.length) return nothing;
    const cur = this._searchWhoNow();
    const pick = (n) => {
      this._haptic("light");
      this._searchWho = n;
      this.requestUpdate();
    };
    return html`<span class="filters-sub" id="include-who">${icon("user-round", "lbl-ic")}De quem é</span>
      <div class="filters who-filter" role="radiogroup" aria-labelledby="include-who" style="--n:${people.length + 1}">${["", ...people].map((n) => {
        const on = n ? fold(cur) === fold(n) : !cur;
        const color = n ? this._personColor(n) : ""; // A pessoa na cor dela (a da CronologIA), com o pontinho
        return html`<button class="pick ${color ? "list" : ""} ${on ? "on" : ""}" style=${color} role="radio" aria-checked=${on ? "true" : "false"} @click=${() => pick(n)}>${color ? html`<span class="dot"></span>` : icon(n ? "user-round" : "users")}<span>${n || "Todos"}</span></button>`;
      })}</div>`;
  }

  /** A Buscar › Incluir button, on or off. */
  /**
   * Buscar › Agrupar por: Lista (as always), Prazo (the groups of Agora: Atrasados, Hoje, Amanhã, Próximos 7 dias, Mais adiante, then Sem prazo) or
   * Cômodo (only with Usar cômodos on); the device keeps it.
   */
  _searchGroupNow() {
    const k = this._searchGroup ?? store.get(GROUP_KEY, "lista");
    // Sem o Controlar prazos, sem o Prazo
    if (k === "prazo" && this._dueOn()) return "prazo";
    if (k === "quem" && this._byPerson()) return "quem"; // Também com as tarefas divididas
    return k === "comodo" && this._roomsOn() && this._rooms && this._rooms.encontrado ? "comodo" : "lista";
  }

  _renderSearchGroup() {
    const rooms = this._rooms && this._rooms.encontrado && this._roomsOn();
    const cur = this._searchGroupNow();
    const pick = (k) => {
      this._haptic("light");
      this._searchGroup = k;
      this._openRoom = "";
      store.set(GROUP_KEY, k);
      this._searchShut.clear();
      this.requestUpdate();
    };
    // As escolhas numa barra só, do mesmo tamanho
    const op = (k, ic, name) => html`<button type="button" class=${cur === k ? "on" : ""} role="radio" aria-checked=${cur === k ? "true" : "false"} @click=${() => pick(k)}>${icon(ic)}<span>${name}</span></button>`;
    // Um bloco dele, embaixo dos Filtros, que fecha e abre pelo título como eles (o aparelho lembra); fechado, o escolhido ao lado
    const name = { lista: "Lista", prazo: "Prazo", comodo: "Cômodo", quem: "De quem é" }[cur];
    const due = this._dueOn();
    // Com o De quem é ligado
    const who = this._byPerson();
    if (!due && !rooms && !who) return nothing; // a Lista sozinha: sem o Agrupar por
    return html`<button type="button" class="filters-label grouping-l" id="grouping-by" tabindex="-1" aria-expanded=${this._agruparShut ? "false" : "true"} @click=${() => {
        this._haptic("light");
        this._agruparShut = !this._agruparShut;
        store.set(GROUP_CLOSED_KEY, this._agruparShut);
        this.requestUpdate();
      }}>${icon("layers", "lbl-ic")}Agrupar por${this._agruparShut ? html`<span class="filters-val">· ${name}</span>` : nothing}</button>
      <div class="include ${this._agruparShut ? "shut" : ""}">
        <div class="seg grouping-seg" role="radiogroup" aria-labelledby="grouping-by" style="--n:${1 + (due ? 1 : 0) + (rooms ? 1 : 0) + (who ? 1 : 0)}">${op("lista", "list-checks", "Lista")}${due ? op("prazo", "calendar-days", "Prazo") : nothing}${rooms ? op("comodo", "door-open", "Cômodo") : nothing}${who ? op("quem", "user-round", "De quem é") : nothing}</div>
      </div>`;
  }

  /** The hits of Buscar by when they are due, like the cards of Agora; the sooner first inside each group. */
  _byDue(results) {
    const now = new Date();
    const by = new Map();
    const put = (id, row) => (by.has(id) ? by.get(id) : by.set(id, []).get(id)).push(row);
    for (const { l, hits } of results) {
      for (const i of hits) {
        // Na lista em que a data não é prazo, ela é só informação: Sem prazo, como no Agora e nos Gráficos
        const d = isDone(i) || l.noDue ? null : dueInfo(i.due, now);
        put(isDone(i) ? "done" : d ? DUE_GROUPS.find((g) => g.test(d)).id : "none", { l, i, at: d ? d.at.getTime() : 0 });
      }
    }
    const all = [...DUE_GROUPS.map((g) => [g.id, g.title]), ["none", "Sem prazo"], ["done", "Concluídos"]];
    const ics = { ...Object.fromEntries(DUE_GROUPS.map((g) => [g.id, g.icon])), none: "calendar-off", done: "circle-check" };
    return all.filter(([id]) => by.has(id)).map(([id, name]) => ({ id: `prazo:${id}`, name, icon: ics[id], rows: by.get(id).sort((a, b) => a.at - b.at) }));
  }

  /** The hits of Buscar by room: in the order of the rooms of the InventarIA, then Sem cômodo. */
  _byRoom(results) {
    const by = new Map();
    for (const { l, hits } of results) {
      for (const i of hits) {
        const id = this._roomIdOf(l.id, i.summary) || "";
        if (!by.has(id)) by.set(id, []);
        by.get(id).push({ l, i });
      }
    }
    const order = this._roomList().map((c) => c.id).filter((id) => by.has(id));
    return [...order.map((id) => ({ id: `comodo:${id}`, name: this._roomName(id), icon: this._roomIc(id), tile: this._roomColor(id), rows: by.get(id) })), ...(by.has("") ? [{ id: "comodo:", name: "Sem cômodo", icon: "ban", rows: by.get("") }] : [])];
  }

  /** 2.97.0: o Filtros fechado diz os que estão ligados ao lado do nome. */
  _filtersVal(selecting) {
    const r = this._rooms && this._rooms.encontrado;
    const on = [
      this._searchWhoNow(), // De quem são as tarefas: sem isso, a lista parecia incompleta
      !selecting && this._searchDone && "Concluídos",
      this._extOn() && this._searchExt && "Serviços externos",
      r && this._roomsOn() && this._searchRooms && "Cômodos",
      r && this._equipsOn() && this._searchEquips && "Equipamentos",
    ].filter(Boolean);
    return on.join(", ");
  }

  _searchToggle(ic, label, on, toggle) {
    return html`<button class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${toggle}>${icon(ic)}<span>${label}</span></button>`;
  }

  /** Buscar › Incluir › De quem é: the people with a list of their own (Personalizar › De quem é), in order. */
  _searchPeople() {
    const seen = new Map();
    const put = (n) => n && !seen.has(fold(n)) && seen.set(fold(n), n);
    for (const l of this._visible()) {
      put(l.owner);
      if (this._splitOn()) for (const i of l.items || []) if (!isDone(i)) put(this._taskOwner(l.id, i.summary));
    }
    return [...seen.values()].sort((a, b) => a.localeCompare(b, "pt-BR"));
  }

  /** The person chosen in De quem é ("" = everyone), while someone still has a list; never chosen, who uses the app. */
  _searchWhoNow() {
    const people = this._searchPeople();
    if (this._searchWho == null) {
      const u = fold(((this.hass && this.hass.user && this.hass.user.name) || "").trim());
      return people.find((n) => fold(n) === u || u.split(/\s+/)[0] === fold(n).split(/\s+/)[0]) || "";
    }
    const w = this._searchWho;
    return w && people.some((n) => fold(n) === fold(w)) ? w : "";
  }

  /** The lists of Buscar: a person's, with the ones of everyone (De quem é: Todos), like the alert of Prazos. */
  _searchLists() {
    const w = this._searchWhoNow();
    return this._visible().filter((l) => !w || !l.owner || fold(l.owner) === fold(w) || (this._splitOn() && (l.items || []).some((i) => fold(this._taskOwner(l.id, i.summary)) === fold(w))));
  }

  _renderSearch() {
    const without = this._noList();
    if (without) return html`<section class="page">${this._renderPageHead("Tarefas", null)}${without}</section>`;
    const q = this._query.trim();
    const needle = fold(q);
    const selecting = this._bselOn();
    const results = [];
    let count = 0;
    const byRoom = this._roomsOn() && this._searchRooms;
    const byEquip = this._equipsOn() && this._searchEquips;
    const byExt = this._extOn() && this._searchExt;
    // As palavras em qualquer ordem, como nas outras buscas, cada uma no nome, na observação, no cômodo, no equipamento ou em quem faz («cozinha
    // torneira»)
    const hit = (l, i) =>
      !needle ||
      hasAll(
        [i.summary, stripMark(i.description), byRoom || byEquip ? this._placeText(l.id, i.summary, { rooms: byRoom, equips: byEquip }) : "", byExt ? this._externalText(l.id, i.summary) : ""].join(" "),
        q,
      );
    // like the InventarIA: everything pending from the start (only the lists that are on, Mais › Listas), and a word
    // narrows it, also by the room or the item of the InventarIA ("cozinha", "fogão"); selecting, only what is pending
    const who = this._searchWhoNow(); // A tarefa dividida é da pessoa dela, em qualquer lista
    const its = (l, i) => !who || !this._whose(l, i) || fold(this._whose(l, i)) === fold(who);
    const matches = (l, i) => ((this._searchDone && !selecting) || !isDone(i)) && hit(l, i);
    for (const l of this._searchLists()) {
      const hits = (l.items || []).filter((i) => its(l, i) && matches(l, i));
      if (hits.length) {
        hits.sort((a, b) => Number(isDone(a)) - Number(isDone(b)));
        results.push({ l, hits });
        count += hits.length;
      }
    }
    const whoHides = !count && !!who && this._visible().some((l) => (l.items || []).some((i) => matches(l, i)));
    // Agrupar por: the lists (as always), when they are due (_byDue) or the rooms of the InventarIA (a task in several rooms goes in the first; the
    // ones without a room, last). Each group: {id, name, color, rows: [{l, i}]}
    const how = this._searchGroupNow();
    const groups = how === "comodo" ? this._byRoom(results) : how === "prazo" ? this._byDue(results) : how === "quem" ? whoseGroups(results, (l, i) => this._whose(l, i)).map((g) => (g.id === "quem:" ? g : { ...g, tile: this._personColor(g.name) })) : results.map(({ l, hits }) => ({ id: l.id, name: `${l.name}${l.group ? ` · ${l.group}` : ""}`, color: l.color, icon: l.icon || "list-checks", rows: hits.map((i) => ({ l, i })) }));
    // The link of a round: while nobody opens or closes a group, only the room of the link is open (the lists and the rooms of the InventarIA arrive
    // little by little: a set of closed ids made in one render would miss the later ones)
    const only = this._openRoom && how === "comodo" && groups.some((x) => fold(x.name) === fold(this._openRoom)) ? fold(this._openRoom) : "";
    const shown = results.flatMap(({ l, hits }) => hits.filter((i) => !this._bulkLocked(l, i)).map((i) => this._bkey(l, i)));
    // Fora do agrupar por Lista, cada linha diz de que lista é, como no Agora
    const showList = how !== "lista";
    const head = selecting
      ? this._renderSelHead(this._bsel.keys, shown, (keys) => (this._bsel = { ...this._bsel, keys }), () => this._endBulk())
      : html`<div class="result-head">
          <p class="page-sub">${needle || this._searchDone ? plural(count, "resultado", "resultados") : plural(count, "pendente", "pendentes")}</p>
          ${count ? html`<button class="text-btn" @click=${() => this._startBulk()}>${icon("list-checks")}Selecionar</button>` : nothing}
        </div>`;
    return html`
      <section class="page ${selecting ? "selecting-page" : ""}">
        ${'' }${this._renderPageHead("Tarefas", null)}
        ${/* O Abrir tudo e o Fechar tudo dos grupos à direita do Procurar (saíram da linha da contagem) */ ""}
        <div class="search-line">
        <label class="search-box">
          ${icon("search")}
          <input type="search" data-q="buscar" placeholder="Procurar" .value=${this._query} @input=${(e) => (this._query = e.target.value)} enterkeyhint="search" aria-label="Procurar em todas as listas" /><kbd aria-hidden="true">/</kbd>
          ${this._query ? html`<button class="icon-btn" @click=${() => (this._query = "")} aria-label="Limpar">${icon("x")}</button>` : nothing}
        </label>
        ${selecting ? nothing : this._foldAll(".grp-h, .queue > .more-head", false)}
        </div>
        ${selecting ? nothing : this._renderQueue()}
        ${'' /* O Filtros e o Agrupar por num cartão só (.panel.upper-list) */}
        <div class="panel upper-list">
        <button type="button" class="filters-label" id="include" tabindex="-1" aria-expanded=${this._incluirShut ? "false" : "true"} @click=${() => {
          this._haptic("light");
          this._incluirShut = !this._incluirShut;
          store.set(INCLUDE_KEY, this._incluirShut);
          this.requestUpdate();
        }}>${icon("sliders-horizontal", "lbl-ic")}Filtros${this._incluirShut ? html`<span class="filters-val">· ${this._filtersVal(selecting) || "Só pendentes"}</span>` : nothing}</button>
        <div class="include ${this._incluirShut ? "shut" : ""}">
        ${'' /* O --n é o número de escolhas, para caberem todas numa linha quando há lugar (o .filters do styles.js) */}
        <div class="filters" role="group" aria-labelledby="include" style="--n:${[!selecting, this._extOn(), this._rooms && this._rooms.encontrado && this._roomsOn(), this._rooms && this._rooms.encontrado && this._equipsOn()].filter(Boolean).length}">
          ${selecting ? nothing : this._searchToggle("circle-check", "Concluídos", this._searchDone, () => (this._searchDone = !this._searchDone))}
          ${/* Serviços externos, Cômodos and Equipamentos only with their option on (off: they aren't there) */ ""}
          ${this._extOn() ? this._searchToggle("hard-hat", "Serviços externos", this._searchExt, () => (this._searchExt = !this._searchExt)) : nothing}
          ${this._rooms && this._rooms.encontrado && this._roomsOn() ? this._searchToggle("door-open", "Cômodos", this._searchRooms, () => (this._searchRooms = !this._searchRooms)) : nothing}
          ${this._rooms && this._rooms.encontrado && this._equipsOn() ? this._searchToggle("package", "Equipamentos", this._searchEquips, () => (this._searchEquips = !this._searchEquips)) : nothing}
        </div>
        ${this._renderSearchWho()}
        </div>
        ${this._renderSearchGroup()}
        </div>
        ${results.length
          ? html`${head}
              <div class="grp-cols" data-results>${groups.map((g) => {
                  // Each group folds with a tap on its name (open again each time Buscar is entered)
                  const shut = only ? fold(g.name) !== only : this._searchShut.has(g.id);
                  return html`
                  <div class="panel items search-list" data-group=${g.id} style=${g.color ? colorVars(g.color, this._dark) : ""}>
                    <button type="button" class="grp-h" tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => {
                      this._haptic("light");
                      if (only) {
                        this._searchShut = new Set(groups.filter((x) => fold(x.name) !== only).map((x) => x.id));
                        this._openRoom = "";
                      }
                      if (shut) this._searchShut.delete(g.id);
                      else this._searchShut.add(g.id);
                      this.requestUpdate();
                    }}><span class="tile" style=${g.tile || ""}>${icon(g.icon)}</span><span class="grp-t"><b>${g.name}</b><span class="grp-n">${countOf(g.rows.map((r) => r.l), g.rows.length, "", "")}</span></span></button>
                    ${shut ? nothing : repeat(g.rows, ({ l, i }) => this._bkey(l, i), ({ l, i }) =>
                      selecting
                        ? this._renderItem(l, i, { showList, selecting: true, selected: this._bsel.keys.has(this._bkey(l, i)), locked: this._bulkLocked(l, i), onToggle: () => this._toggleBulk(l, i) })
                        : this._renderItem(l, i, { showList, query: q, onHold: isDone(i) || this._bulkLocked(l, i) ? null : () => this._startBulk(l, i) }),
                    )}
                  </div>
                `;
                },
              )}</div>
              ${selecting
                ? html`<div class="sel-bar ${this._splitOn() ? "three-cols" : "two-cols"}">${this._renderSelDelete()}${this._renderSelSplit()}${this._renderSelUpdate()}</div>`
                : nothing}`
          : whoHides
            ? html`<div class="search-nothing" role="status"><p>Nenhuma tarefa com esses filtros.</p><button type="button" class="btn outline" @click=${() => {
                this._haptic("light");
                this._searchWho = "";
                this.requestUpdate();
              }}>${icon("x")}Limpar filtros</button></div>`
            : needle
              ? this._searchNothing("", "", () => (this._query = ""))
              : html`<div class="panel"><div class="empty"><div class="emoji-icon">${icon("circle-check")}</div><h3>Nada pendente</h3><p>Tudo concluído nas listas.</p></div></div>`}
      </section>
    `;
  }
};
