// Tarefas: os cartões das listas e o Agrupar por deles. Mixed into <resolvia-panel>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { closedTop } from "../shared/search.js";
import { colorVars, plural, groupLists } from "../helpers/util.js";
import { icon, store } from "../core/keys.js";

// Minhas listas › Agrupar por (quem, dispositivo ou nenhum), o bloco fechado e os grupos fechados, no aparelho
const LISTS_GROUP_KEY = "resolvia-listas-agrupar";
const LISTS_GROUP_CLOSED_KEY = "resolvia-listas-agrupar-fechado";
const LISTS_GROUPS_KEY = "resolvia-listas-grupos";

export const ListsScreen = (Base) => class extends Base {
  /** The lists with more pending first (ties keep the order of Mais › Listas). */
  _byPending(lists) {
    return lists.toSorted((a, b) => b.pending - a.pending);
  }

  /** Listas (the tab): every list, with what is pending in each. */
  /** Minhas listas › Agrupar por De quem é (com o De quem é ligado), De onde vem (com o De onde vem das Opções) e, por último, Nenhum. */
  _listsGroupOps() {
    return [
      ...(this._ownersOn() ? [["quem", "De quem é", "user-round"]] : []),
      ...(this._app("group_by_device", true) ? [["dispositivo", "De onde vem", "layers"]] : []),
      ["nenhum", "Nenhum", "layout-grid"],
    ];
  }

  /** The grouping of Minhas listas now: the one chosen on this device, or the first. */
  _listsGroupNow(ops = this._listsGroupOps()) {
    const v = store.get(LISTS_GROUP_KEY, "") || "";
    return ops.some(([k]) => k === v) ? v : ops[0][0];
  }

  /** The Agrupar por block of Minhas listas (the one of Buscar and of a list), only with two choices or more. */
  _renderListsGroupBy(ops, cur) {
    if (ops.length < 2) return nothing;
    const shut = closedTop(store.get(LISTS_GROUP_CLOSED_KEY));
    const name = (ops.find(([k]) => k === cur) || ops[0])[1];
    const pick = (k) => {
      this._haptic("light");
      store.set(LISTS_GROUP_KEY, k);
      this.requestUpdate();
    };
    return html`<button type="button" class="filters-label agrupar-l" id="listas-agrupar" tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => {
        this._haptic("light");
        store.set(LISTS_GROUP_CLOSED_KEY, !shut);
        this.requestUpdate();
      }}>${icon("layers", "lbl-ic")}Agrupar por${shut ? html`<span class="filters-val">· ${name}</span>` : nothing}</button>
      <div class="incluir ${shut ? "shut" : ""}">
        <div class="seg agrupar-seg" role="radiogroup" aria-labelledby="listas-agrupar" style="--n:${ops.length}">
          ${ops.map(([k, n, ic]) => html`<button type="button" class=${cur === k ? "on" : ""} role="radio" aria-checked=${cur === k ? "true" : "false"} @click=${() => pick(k)}>${icon(ic)}<span>${n}</span></button>`)}
        </div>
      </div>`;
  }

  _renderLists() {
    const without = this._noList();
    if (without) return html`<section class="page">${this._renderPageHead("Catálogo", null)}${without}</section>`;
    // O Procurar filtra as listas aqui mesmo, pelo nome, e não leva mais às Tarefas
    const home = (l) => this._matches("minhas", l.name);
    const lists = this._byPending(this._visible()).filter(home);
    const ops = this._listsGroupOps();
    const how = this._listsGroupNow(ops);
    // As listas inativas ficam só em Mais › Listas (fora de Minhas listas)
    const groups = groupLists(lists, [], how); // util.js
    // Cada grupo fecha pelo título (o aparelho lembra), e o Abrir tudo e o Fechar tudo ficam ao lado da busca
    const shutGrps = new Set(store.get(LISTS_GROUPS_KEY, []) || []);

    return html`
      <section class="page">
        ${this._renderPageHead("Catálogo", null)}

        ${/* O resumo (Atrasados, Para hoje, Próximo prazo, Mais cheia) foi para o Agora, ao lado do caderno */ ""}
        ${this._searchField("minhas", "Procurar nas listas", !lists.length, this._foldAll(".panel.grp > .grp-head", false))}
        ${ops.length > 1 ? html`<div class="panel alto-lista">${this._renderListsGroupBy(ops, how)}</div>` : nothing}
        <div class="groups ${groups.length > 1 ? "two" : ""}" data-resultados>
        ${groups.map((g) => {
          // the heading: on the phone only when there are groups; on the computer always, with its icon
          const shown = groups.length > 1 || (how === "dispositivo" && g.key);
          const id = `${how}:${g.key}`;
          const closed = shutGrps.has(id);
          return html`
            <div class="panel grp ${closed ? "fechada" : ""}" data-grupo=${id}>
              <button type="button" class="grp-head ${shown ? "" : "desk-only"}" tabindex="-1" aria-expanded=${closed ? "false" : "true"} @click=${() => {
                this._haptic("light");
                closed ? shutGrps.delete(id) : shutGrps.add(id);
                store.set(LISTS_GROUPS_KEY, [...shutGrps]);
                this.requestUpdate();
              }}><span class="sec-ic" aria-hidden="true">${icon(g.icon)}</span><span class="grp-t"><h2>${g.name}</h2><small>${plural(g.lists.length, "lista", "listas")}</small></span></button>
              ${closed
                ? nothing
                : html`${g.lists.map((l) => this._renderListCard(l, how !== "dispositivo"))}`}
            </div>
          `;
        })}
        </div>
      </section>
    `;
  }

  /** The box of the home, like the InventarIA: the first letter already opens Buscar with it. */
  _renderHomeSearch() {
    const n = this._visible().reduce((sum, l) => sum + ((l.items && l.items.length) || 0), 0);
    return html`<form class="search-box home-search" role="search" @submit=${(e) => {
      e.preventDefault();
      this._query = e.target.q.value.trim();
      this._toSearch();
    }}>
      ${icon("search")}
      <input type="search" name="q" placeholder="Procurar" aria-label=${n ? `Procurar entre ${plural(n, "item", "itens")}` : "Procurar nas listas"} autocomplete="off" enterkeyhint="search" @input=${(e) => {
        if (!e.target.value.trim()) return;
        this._query = e.target.value;
        e.target.value = "";
        this._toSearch();
      }} />
      <kbd>/</kbd>
    </form>`;
  }

  /** What the list card says, in words (the red and the yellow tags are only a number): «Casa: 33 pendentes, 2 atrasados, 3 vencem hoje». */
  _listCardLabel(l, showGroup) {
    if (l.unavailable || !l.items) return `${l.name}: ${l.unavailable ? "indisponível" : "carregando"}`;
    const parts = [showGroup && l.group ? l.group : "", l.pending ? plural(l.pending, "pendente", "pendentes") : "nada pendente", l.done ? plural(l.done, "concluído", "concluídos") : ""];
    if (l.late) parts.push(`${l.late} ${l.late === 1 ? "atrasado" : "atrasados"}`);
    if (l.today) parts.push(`${l.today} ${l.today === 1 ? "vence" : "vencem"} hoje`);
    return `${l.name}: ${parts.filter(Boolean).join(", ")}`;
  }

  _renderListCard(l, showGroup) {
    const total = l.pending + l.done;
    const pct = total ? Math.round((l.done / total) * 100) : 0;
    const meta = [];
    // Os pendentes só no número da direita; o ponto entre as palavras, nunca sozinho numa linha
    const texts = [showGroup && l.group];
    if (l.unavailable) texts.push("Indisponível");
    else if (!l.items) texts.push("Carregando…");
    else {
      texts.push(l.pending ? "" : "Nada pendente", l.done ? plural(l.done, "concluído", "concluídos") : "");
      if (l.late) meta.push(html`<span class="tag late">${icon("circle-alert")}${plural(l.late, "atrasado", "atrasados")}</span>`);
      // O de hoje também quando há atrasados, ao lado do vermelho
      if (l.today) meta.push(html`<span class="tag today">${icon("clock")}${l.today} hoje</span>`);
    }
    const text = texts.filter(Boolean).join("\u00a0·\u00a0");
    if (text) meta.unshift(html`<span>${text}</span>`);
    const n = l.unavailable ? "–" : l.pending || (l.items ? "" : "–"); // o ✓ só quando se sabe que não falta nada
    return html`
      <button class="list-card ${l.unavailable ? "off" : ""}" data-resultado style=${colorVars(l.color, this._dark)} aria-label=${this._listCardLabel(l, showGroup)} @click=${() => this._go(`/lista/${l.id}`)}>
        ${l.icon ? html`<span class="tile">${icon(l.icon)}</span>` : nothing}
        <span class="lc-main">
          <span class="lc-title">${l.name}</span>
          ${meta.length ? html`<span class="lc-meta">${meta}</span>` : nothing}
          ${total ? html`<span class="bar"><i style="width:${pct}%"></i></span>` : nothing}
        </span>
        <span class="lc-num ${n ? "" : "zero"}">${n || icon("circle-check")}</span>
      </button>
    `;
  }
};
