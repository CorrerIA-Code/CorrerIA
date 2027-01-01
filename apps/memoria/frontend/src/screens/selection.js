// O Selecionar dos blocos, os filtros e a Tela cheia. Mixed into <memoria-app>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { closedTop } from "../shared/search.js";
import { local, plural } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { sameName } from "../../../rootfs/app/services/schedule.js";

export const SelectionMixin = (Base) => class extends Base {
  // ---------- Blocos › Lista › Selecionar (até a 1.120.0, em Folhas): marca vários blocos e muda a categoria e o De quem é de uma vez, como no
  // ResolvIA

  /** Só com algo para mudar: as categorias em uso (ligadas e com alguma criada) ou o Controle por pessoa. */
  _canSel() {
    return (this._catsOn() && this._cats().length > 0) || this._ownersOn();
  }

  /** A linha da contagem, com o Selecionar; selecionando, o X, quantos e o Todos. */
  _renderSelHead(markables, howMany) {
    const sel = this._sel;
    if (!sel) {
      return html`<div class="sel-head search">
        <span class="sel-n">${plural(howMany, "bloco", "blocos")}</span>
        ${this._canSel() ? html`<button class="text-btn" data-sel-start @click=${() => this._selStart()}>${icon("list-checks")}Selecionar</button>` : nothing}
      </div>`;
    }
    const n = markables.filter((b) => sel.has(b.id)).length;
    const all = n > 0 && n === markables.length;
    return html`<div class="sel-head on">
      <button class="icon-btn" @click=${() => this._selEnd()} aria-label="Cancelar seleção">${icon("x")}</button>
      <span class="sel-n">${n ? plural(n, "selecionado", "selecionados") : "Selecionar"}</span>
      <button class="text-btn" data-sel-all @click=${() => this._selAll(markables, all)}>${icon(all ? "x" : "square-check")}${all ? "Nenhum" : "Todos"}</button>
    </div>`;
  }

  /**
   * A linha de um bloco no Selecionar. A marca à vista em cada linha, vazia ou na cor do app; na ponta esquerda. Embaixo do nome, o que o Alterar
   * muda.
   */
  _renderSelRow(b, how = "") {
    const on = this._sel.has(b.id);
    const hint = [how === "cat" ? "" : this._catTitle(b), plural(this._pagesOf(b.id).length, "folha", "folhas"), how !== "quem" || b.so ? this._whose(b) : "", b.archived ? "arquivado" : ""].filter(Boolean).join(" · ");
    return html`<button class="row block-row selr ${on ? "on" : ""}" data-resultado style=${this._cv(b)} role="checkbox" aria-checked=${on ? "true" : "false"} @click=${() => this._selToggle(b.id)}>
      <span class="sel-mark ${on ? "on" : ""}" aria-hidden="true">${icon("check")}</span>
      <span class="tile">${icon("notebook")}</span>
      <span class="grow"><span class="label">${b.name}</span><span class="hint">${hint}</span></span>
    </button>`;
  }

  /** Segurar o dedo num bloco da Lista começa o Selecionar com ele marcado, como no ResolvIA. */
  _selHold(e, b) {
    if (!this._shelfList() || !this._canSel()) return;
    e.preventDefault();
    this._selStart(b.id);
  }

  /** Tela cheia is on and there is a notebook on screen (a wide screen: the block, or the Agora with one). */
  _fullOn() {
    if (!this._full || !this._wide || !this._fullAllowed()) return false;
    const v = this._view();
    // The Agora also with nothing now (only the next times): the top and the bar hide as well
    return v.name === "block" || v.name === "now";
  }

  /** Tela cheia on or off: the Agora shows what is on for everyone (or again for this person). */
  _fullAgora() {
    if (this._view().name !== "now" || !this._data) return;
    this._peek = null;
    this._choice = null;
    this._setPad(this._nowPad());
  }

  /** The button of the top of the notebook (wide screens). */
  /** Opções › Modo de ver › Tela cheia (app.full_off: off; a house that already used it, without the key, keeps it). */
  _fullAllowed() {
    return this._app("full_off", false) !== true;
  }

  _renderFullBtn() {
    if (!this._wide || !this._fullAllowed()) return nothing;
    // on already: the same button leaves it (in Tela cheia the top hides; Sair da tela cheia is in the bar, and Esc)
    const label = this._full ? "Sair da tela cheia" : "Tela cheia";
    // O mesmo botão do Conversar e do Falar (.mic-top), com o nome ao lado do ícone no computador (.top-lbl)
    return html`<button class="mic-top full-btn ${this._full ? "on" : ""}" @click=${() => this._setFull(!this._full)} aria-label=${label} title=${label}>${icon(this._full ? "minimize" : "maximize")}<span class="top-lbl">${label}</span></button>`;
  }

  /**
   * Tela cheia: only the notebook (the top row and the line of when it opens go away; the bar at the bottom shows when
   * the mouse goes down to it) and, when the browser lets, the whole screen (without the sidebar of the Home Assistant).
   */
  _setFull(on) {
    this._haptic("light");
    if (on) {
      const ta = [...this.renderRoot.querySelectorAll(".pad textarea.ink")].find((t) => t === this.renderRoot.activeElement);
      if (ta) ta.blur();
    }
    this._full = on;
    this._fullAgora();
    let el = document.documentElement;
    try {
      // inside the Home Assistant, the frame of the app (the same origin): the whole screen is the app
      if (window.frameElement) el = window.frameElement;
    } catch {
      // another origin around: only this page
    }
    const doc = el.ownerDocument;
    if (this._fsDoc !== doc) {
      if (this._fsDoc) this._fsDoc.removeEventListener("fullscreenchange", this._onFsChange);
      this._fsDoc = doc;
      doc.addEventListener("fullscreenchange", this._onFsChange);
    }
    try {
      if (on && !doc.fullscreenElement && el.requestFullscreen) el.requestFullscreen().catch(() => {});
      if (!on && doc.fullscreenElement && doc.exitFullscreen) doc.exitFullscreen().catch(() => {});
    } catch {
      // the browser doesn't let: only the app without its top
    }
  }

  /** 1.52.0 ("O alto das listas"): the Filtros row, that folds what is under it (the device remembers); folded,
   *  what is on goes beside the name. Blocos and Buscar. */
  _renderFilters(id, key, val, body) {
    const shut = closedTop(local.get(key));
    return html`<button type="button" class="filters-label" id=${id} tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => {
        this._haptic("light");
        local.set(key, !shut);
        this.requestUpdate();
      }}>${icon("sliders-horizontal", "lbl-ic")}<span>Filtros</span>${shut && val ? html`<span class="filters-val">· ${val}</span>` : nothing}</button>
      ${shut ? nothing : html`<div class="filters" role="group" aria-labelledby=${id}>${body}</div>`}`;
  }

  /** What the filters De quem and the category have now, for the folded Filtros ("Ana, Trabalho"). */
  _filtersVal(who, fcat) {
    const out = [];
    if (this._whoOn()) out.push(who === "*" ? "Todos" : who);
    if (this._catsOn() && fcat) out.push(fcat === "sem" ? "Sem categoria" : (this._cat(fcat) || {}).name || "");
    return out.filter(Boolean).join(", ");
  }

  _renderSelBar(blocks) {
    const n = blocks.filter((b) => this._sel.has(b.id)).length;
    return html`<div class="sel-bar"><button class="btn primary" data-sel-change ?disabled=${!n} @click=${() => this._openBulk(blocks)}>${icon("pencil")}${n ? `Alterar ${plural(n, "bloco", "blocos")}` : "Alterar"}</button></div>`;
  }

  _selStart(first = null) {
    this._haptic("light");
    if (this._sel) return; // already selecting: a tap marks
    this._sel = new Set(first ? [first] : []);
    try {
      history.pushState({ ...(history.state || {}), rvSel: true }, "");
    } catch {
      /* ignore */
    }
  }

  _selEnd() {
    if (history.state && history.state.rvSel) history.back(); // the popstate leaves it
    else this._sel = null;
  }

  _selToggle(id) {
    this._haptic("light");
    const s = new Set(this._sel);
    if (s.has(id)) s.delete(id);
    else s.add(id);
    this._sel = s;
  }

  _selAll(blocks, all) {
    this._haptic("light");
    this._sel = new Set(all ? [] : blocks.map((b) => b.id));
  }

  /** Alterar N blocos: Categoria and De quem é, each starting on Manter (nothing changes until something is chosen). */
  _openBulk(blocks) {
    const ids = blocks.filter((b) => this._sel.has(b.id)).map((b) => b.id);
    if (!ids.length) return;
    this._openSheet("bulk", { ids, category: null, owner: null });
  }

  _renderBulkSheet() {
    const f = this._form;
    const n = plural(f.ids.length, "bloco", "blocos");
    const cats = this._cats().filter((c) => !c.inactive); // Só as ativas, como no Ajustes do bloco
    const people = this._ownersOn() ? this._whoNames() : [];
    const pick = (key, value, label, ic = null, style = null) => {
      const on = f[key] === value;
      return html`<button class="pick ${style ? "list" : ""} ${on ? "on" : ""}" role="radio" aria-checked=${on ? "true" : "false"} style=${style || nothing} @click=${() => this._setForm({ [key]: value })}>${ic ? icon(ic) : style ? html`<span class="dot"></span>` : nothing}<span>${label}</span></button>`;
    };
    const changed = f.category !== null || f.owner !== null;
    return html`
      ${this._sheetHead(`Alterar ${n}`)}
      ${this._catsOn() && this._cats().length
        ? html`<div class="field">
            <span class="flabel" id="bk-cat">${icon("tag", "lbl-ic")}Categoria</span>
            <div class="chip-row grid bulk-pick" role="radiogroup" aria-labelledby="bk-cat">
              ${pick("category", null, "Manter", "lock")}${cats.map((c) => pick("category", c.id, c.name, null, this._cv(c)))}${pick("category", "", "Sem categoria", "x")}
            </div>
          </div>`
        : nothing}
      ${this._ownersOn()
        ? html`<div class="field">
            <span class="flabel" id="bk-owner">${icon("user-round", "lbl-ic")}De quem é</span>
            <div class="chip-row grid bulk-pick" role="radiogroup" aria-labelledby="bk-owner">
              ${pick("owner", null, "Manter", "lock")}${pick("owner", "", "Todos", "users")}${people.map((p) => pick("owner", p, p, this._personColor(p) ? null : "user-round", this._personColor(p) || null))}
            </div>
          </div>`
        : nothing}
      <div class="sheet-actions">
        <button class="btn primary" data-bulk-ok ?disabled=${!changed} @click=${() => this._applyBulk()}>${icon("check")}Aplicar</button>
      </div>
    `;
  }

  async _applyBulk() {
    const f = this._form;
    const todo = [];
    for (const id of f.ids) {
      const b = this._block(id);
      if (!b) continue;
      const c = {};
      if (f.category !== null && (b.category || "") !== f.category) c.category = f.category;
      if (f.owner !== null && !b.so && !sameName(b.owner || "", f.owner) && (b.owner || f.owner)) c.owner = f.owner;
      if (Object.keys(c).length) todo.push({ id, change: c, before: { category: b.category || "", owner: b.owner || "" } });
    }
    await this._closeSheet();
    if (!todo.length) return this._showToast("Nada mudou.");
    const put = async (id, change) => this._putBlock(await this.api.saveBlock({ id, ...change }));
    const undo = async (list) => {
      for (const t of list) await put(t.id, Object.fromEntries(Object.keys(t.change).map((k) => [k, t.before[k]])));
    };
    const withUndo = (list) => ({ label: "Desfazer", run: () => undo(list).catch((err) => this._showToast(`Não consegui desfazer: ${err.message}`)) });
    const done = [];
    try {
      for (const t of todo) {
        await put(t.id, t.change);
        done.push(t);
      }
    } catch (err) {
      if (!done.length) return this._showToast(`Não consegui alterar: ${err.message}`);
      // Parou no meio: diz quantos mudaram, e o Desfazer volta só esses. A seleção fica, para tentar o resto
      return this._showToast(`${done.length} de ${plural(todo.length, "bloco alterado", "blocos alterados")}. Não consegui o resto: ${err.message}`, withUndo(done));
    }
    this._selEnd();
    this._showToast(plural(todo.length, "bloco alterado", "blocos alterados"), withUndo(todo));
  }
};
