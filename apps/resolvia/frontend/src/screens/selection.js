// O Selecionar: marcar vários itens de uma lista ou da busca e mudar todos de uma vez. Mixed into <resolvia-panel>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { renderEquipPicker } from "../shared/equip-picker.js";
import { POINT_PICKS } from "./points.js";
import { F, has, colorVars, clip, quickDates, shortDate, numberOnly, keyOf, isDone, countOf } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { quickIc, DEFAULT_TIME } from "../core/keys.js";
import { NAME } from "../../../rootfs/app/shared/text-sizes.js";

export const SelectionMixin = (Base) => class extends Base {
  // ---------- Selecionar: several items of a list, moved to another list at once

  /** Selecting in this list (leaving it ends it: another page has another path). */
  _selOn(listId) {
    return !!(this._sel && this._sel.listId === listId && this._sel.path === this._path);
  }

  /** Starts selecting in a list (from its menu, or holding an item: that one comes selected). */
  _startSelect(l, item = null) {
    this._sel = { listId: l.id, path: this._path, keys: new Set(item ? [keyOf(item)] : []) };
    this._haptic("light");
    this._selEntry();
  }

  /** 2.107.5 (a seleção ocupa uma entrada no histórico): o Voltar do celular sai dela. */
  _selEntry() {
    try {
      if (!(history.state && history.state.rvSel)) history.pushState({ ...(history.state || {}), rvSel: true }, "");
    } catch {
      /* ignore */
    }
  }

  /** The X, the Mover or the Alterar ended the selection: its entry goes out (without leaving the screen). */
  _selExit() {
    if (!(history.state && history.state.rvSel)) return;
    // the window of the action (Mover, Alterar) is still going out: the entry of the selection goes right after it
    if (history.state.rvSheet) {
      this._selPopAfter = true;
      return;
    }
    this._selPop = true;
    history.back();
  }

  _toggleSel(item) {
    const keys = new Set(this._sel.keys);
    const k = keyOf(item);
    if (keys.has(k)) keys.delete(k);
    else keys.add(k);
    this._sel = { ...this._sel, keys };
  }

  _endSelect() {
    this._sel = null;
    this._selExit();
  }

  /** The list while selecting: a head with how many and Todos, the pending items, and Mover para… */
  /**
   * Em Tarefas e na tela de uma lista, em cima, o X, quantos e o Todos. tem: as chaves marcadas; daqui: as das linhas à vista que dá para marcar
   * (sem as que vêm do CronologIA).
   */
  _renderSelHead(has, fromHere, brand, leaves) {
    const n = this._bulkRows().length;
    const all = fromHere.length > 0 && fromHere.every((k) => has.has(k));
    return html`<div class="result-head sel-head">
      <button class="icon-btn" @click=${leaves} aria-label="Cancelar seleção">${icon("x")}</button>
      <b class="result-n">${n ? `${n} ${n === 1 ? "selecionado" : "selecionados"}` : "Selecionar"}</b>
      <button class="text-btn" ?disabled=${!fromHere.length} @click=${() => brand(all ? new Set() : new Set([...has, ...fromHere]))}>${icon(all ? "x" : "list-checks")}${all ? "Nenhum" : "Todos"}</button>
    </div>`;
  }

  /** Os botões de baixo do Selecionar (quantos já está em cima). */
  _renderSelDelete() {
    return html`<button class="btn outline danger sel-delete" ?disabled=${!this._deletables().length} @click=${() => this._confirmDeleteSel()}>${icon("trash")}Apagar</button>`;
  }
  _renderSelUpdate() {
    return html`<button class="btn primary" ?disabled=${!this._bulkRows().length} @click=${() => this._openBulk()}>${icon("pencil")}Alterar</button>`;
  }

  /** Mover N itens para: the other lists that take new items. */
  /** 2.183.0 (a ideia «Adiar em um toque»): Agora › Atrasados › Adiar: o novo prazo vale no toque, com o Desfazer. */
  _renderSnoozeSheet() {
    const f = this._form;
    return html`
      <div class="sheet-head">
        <h3 class="display">${icon("calendar-clock", "sh-ic")}Adiar para</h3>
        <button class="icon-btn" tabindex="-1" @click=${() => this._requestClose()} aria-label="Fechar">${icon("x")}</button>
      </div>
      <p class="confirm-text">${f.nome}</p>
      <div class="field">
        <div class="chip-row grid">
          ${quickDates().filter((q) => q.label !== "Hoje").map((q) => html`<button class="pick" @click=${() => this._postpone(q.date)}>${icon(quickIc(q.label))}<span>${q.label}</span></button>`)}
          <button class="pick" aria-expanded=${f.cal ? "true" : "false"} @click=${() => this._toggleCal()}>${icon("calendar")}<span>Outra data</span></button>
        </div>
        ${f.cal ? this._renderCal(null, (d) => this._postpone(d)) : nothing}
      </div>
    `;
  }

  _renderMoveSheet() {
    const l = this._list(this._form.listId);
    if (!l || !this._sel) return nothing;
    const n = this._bulkRows().length;
    const targets = this._L.filter((t) => t.id !== l.id && has(t.features, F.CREATE) && !t.unavailable && !t.hidden);
    return html`
      <div class="sheet-head">
        <h3 class="display">${icon("arrow-right-left", "sh-ic")}Mover ${countOf(l, n)} para</h3>
        <button class="icon-btn" tabindex="-1" @click=${() => this._requestClose()} aria-label="Fechar">${icon("x")}</button>
      </div>
      ${targets.length
        ? html`<div class="field"><div class="chip-row grid">${targets.map((t) => html`<button class="pick list" style=${colorVars(t.color, this._dark)} @click=${() => this._moveSelected(t.id)}><span class="dot"></span><span>${t.name}</span></button>`)}</div></div>`
        : html`<p class="page-sub">Nenhuma outra lista deixa adicionar.</p>`}
    `;
  }

  // ---------- Buscar › Selecionar: pending items of any list, changed at once (Alterar)

  _bkey(l, i) {
    return `${l.id}|${keyOf(i)}`;
  }

  /** Selecting in Buscar (leaving it ends it: another page has another path). */
  _bselOn() {
    return !!(this._bsel && this._bsel.path === this._path);
  }

  /** Why an item can't be picked (a maintenance or routine of the CronologIA is changed there), or "". */
  _bulkLocked(l, i) {
    return this._mirrored(l.id, i.uid) ? "Vem do CronologIA: mude por lá." : "";
  }

  /** From Selecionar, or holding an item (that one comes selected). */
  _startBulk(l = null, i = null) {
    this._bsel = { path: this._path, keys: new Set(l && i ? [this._bkey(l, i)] : []) };
    this._haptic("light");
    this._selEntry();
  }

  _toggleBulk(l, i) {
    const keys = new Set(this._bsel.keys);
    const k = this._bkey(l, i);
    if (keys.has(k)) keys.delete(k);
    else keys.add(k);
    this._bsel = { ...this._bsel, keys };
  }

  _endBulk() {
    this._bsel = null;
    this._selExit();
  }

  /** The selected items that are still there and pending: [{l, i}]. */
  _bulkRows() {
    // O mesmo Alterar do Buscar, com os itens selecionados da lista
    if (!this._bsel && this._sel) {
      const l = this._list(this._sel.listId);
      return l ? (l.items || []).filter((i) => !isDone(i) && this._sel.keys.has(keyOf(i)) && !this._bulkLocked(l, i)).map((i) => ({ l, i })) : [];
    }
    if (!this._bsel) return [];
    const out = [];
    for (const l of this._visible()) for (const i of l.items || []) if (!isDone(i) && this._bsel.keys.has(this._bkey(l, i)) && !this._bulkLocked(l, i)) out.push({ l, i });
    return out;
  }

  /** The selected items that can be deleted (their list deletes; not the ones of the CronologIA): [{l, i}]. */
  _deletables() {
    return this._bulkRows().filter(({ l }) => has(l.features, F.DELETE));
  }

  /** Apagar, with the question first (the only red one) and the Desfazer after, as the Apagar of one item. */
  _confirmDeleteSel() {
    const rows = this._deletables();
    const n = rows.length;
    if (!n) return;
    const allLists = new Set(rows.map(({ l }) => l.id)).size;
    this._openSheet("confirm", {
      title: n === 1 ? `Apagar “${clip(rows[0].i.summary, 28)}”?` : `Apagar ${countOf(rows.map((r) => r.l), n)}?`,
      text: `${n === 1 ? "Sai" : "Saem"} da${allLists > 1 ? "s listas" : " lista"}, com a repetição. Depois, o Desfazer põe de volta.`,
      label: "Apagar",
      run: () => this._deleteSel(rows),
    });
  }

  /** Alterar N itens: each field starts on Manter (nothing changes until another choice). */
  _openBulk() {
    this._openSheet("bulk", { where: null, setDue: false, date: null, time: null, setRooms: false, rooms: [], setEquips: false, equips: [], equipQ: "", equipMore: false, equipAdding: false, setExt: false, ext: null, target: null, setPts: false, pts: 0, ptsCustom: false });
  }

  /**
   * The sheet of Alterar: Prazo, Cômodo, Equipamento, Quem faz and Lista, each only when its option is on
   * (Controlar prazos, Usar cômodos, Usar equipamentos, Serviços externos), as in the item sheet.
   */
  _renderBulkSheet() {
    const f = this._form;
    const rows = this._bulkRows();
    const n = rows.length;
    if (!f || !n) return nothing;
    const canDate = this._dueOn() && rows.some(({ l }) => has(l.features, F.DUE_DATE) || has(l.features, F.DUE_DATETIME));
    const canTime = rows.some(({ l }) => has(l.features, F.DUE_DATETIME));
    const quick = quickDates();
    const isQuick = quick.some((q) => q.date === f.date);
    const keep = (on, change) => html`<button class="pick keep ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${change}>${icon("lock")}<span>Manter</span></button>`;
    const eqOn = this._equipsOn();
    const eqIds = f.setEquips ? f.equips || [] : [];
    const locked = eqOn && eqIds.length > 0;
    const rooms = locked ? this._roomsOfEquips(eqIds) : f.rooms || [];
    const allIds = this._houseRooms().map((c) => c.id);
    const allRooms = !locked && f.setRooms && this._allRooms(rooms);
    const toggleRoom = (id) => {
      const next = rooms.includes(id) ? rooms.filter((x) => x !== id) : [...rooms, id];
      this._setForm({ setRooms: true, rooms: next });
    };
    const e = f.setExt ? f.ext : null;
    const targets = this._L.filter((t) => has(t.features, F.CREATE) && !t.unavailable && !t.hidden);
    const changed = f.setDue || f.setRooms || f.setEquips || f.setExt || !!f.target || !!f.setPts;
    // With the area Bens, Manter | Nenhum | Casa | Bens first, as in the item (the rooms and the items only after Casa or Bens)
    const assetsId = (this._roomsOn() || eqOn) ? this._assetsId() : null;
    const where = assetsId ? f.where || null : "casa";
    const goWhere = (to) => {
      if (to === (f.where || null)) return;
      const base = { where: to, equipQ: "", equipMore: false, equipAdding: false };
      if (!to) this._setForm({ ...base, setRooms: false, rooms: [], setEquips: false, equips: [] });
      else if (to === "nenhum") this._setForm({ ...base, setRooms: true, rooms: [], setEquips: true, equips: [] });
      else if (to === "bens") this._setForm({ ...base, setRooms: true, rooms: [assetsId], setEquips: true, equips: [] });
      else this._setForm({ ...base, setRooms: false, rooms: [], setEquips: false, equips: [] });
    };
    const wOpt = (id, ic, label) => html`<button class="pick ${(f.where || null) === id ? "on" : ""}" aria-pressed=${(f.where || null) === id ? "true" : "false"} @click=${() => goWhere(id)}>${icon(ic)}<span>${label}</span></button>`;
    const eqItems = assetsId ? this._equipItems().filter((i) => (i.roomId === assetsId) === (where === "bens")) : this._equipItems();
    return html`
      <div class="sheet-head">
        <h3 class="display">${icon("pencil", "sh-ic")}Alterar ${countOf(rows.map((r) => r.l), n)}</h3>
        <button class="icon-btn" tabindex="-1" @click=${() => this._requestClose()} aria-label="Fechar">${icon("x")}</button>
      </div>
      ${canDate
        ? html`<div class="field" data-f="prazo">
            <span class="flabel">${icon("calendar", "lbl-ic")}Prazo</span>
            <div class="chip-row grid">
              ${keep(!f.setDue, () => this._setForm({ setDue: false, date: null, time: null, cal: null }))}
              ${quick.map((q) => html`<button class="pick ${f.setDue && f.date === q.date ? "on" : ""}" @click=${() => this._setForm({ setDue: true, date: q.date, cal: null })}>${icon(quickIc(q.label))}<span>${q.label}</span></button>`)}
              <button class="pick ${f.setDue && f.date && !isQuick ? "on" : ""}" aria-expanded=${f.cal ? "true" : "false"} @click=${() => this._toggleCal()}>
                ${icon("calendar")}<span>${f.setDue && f.date && !isQuick ? shortDate(f.date) : "Outra data"}</span>
              </button>
              <button class="pick ${f.setDue && !f.date ? "on" : ""}" @click=${() => this._setForm({ setDue: true, date: null, time: null, cal: null })}>${icon("x")}<span>Sem prazo</span></button>
            </div>
            ${f.cal ? this._renderCal(f.setDue ? f.date : null, (d) => this._setForm({ setDue: true, date: d, cal: null })) : nothing}
          </div>`
        : nothing}
      ${canDate && canTime && f.setDue && f.date
        ? html`<div class="field" data-f="horario">
            <span class="flabel">${icon("clock", "lbl-ic")}Horário</span>
            <div class="chip-row grid">
              <button class="pick ${!f.time ? "on" : ""}" @click=${() => this._setForm({ time: null })}>${icon("sun")}<span>Dia todo</span></button>
              <button class="pick ${f.time === DEFAULT_TIME ? "on" : ""}" @click=${() => this._setForm({ time: DEFAULT_TIME })}>${icon("clock")}<span>${DEFAULT_TIME}</span></button>
              <button class="pick time-other ${f.time && f.time !== DEFAULT_TIME ? "on" : ""}" @click=${() => this._pickTime("#rv-bulk-time")}>
                ${icon("clock-fading")}<span>${f.time && f.time !== DEFAULT_TIME ? f.time : "Outro horário"}</span>
              </button>
            </div>
            ${this._timeBox("rv-bulk-time", f.time)}
          </div>`
        : nothing}
      ${assetsId
        ? html`<div class="field where-field" data-f="onde">
            <span class="flabel">${icon("map-pin", "lbl-ic")}Onde</span>
            <div class="chip-row where four" role="group" aria-label="Manter, Nenhum, Casa ou Bens">${wOpt(null, "lock", "Manter")}${wOpt("nenhum", "x", "Nenhum")}${wOpt("casa", "house", "Casa")}${wOpt("bens", "car", "Bens")}</div>
          </div>`
        : nothing}
      ${this._roomsOn() && where === "casa"
        ? html`<div class="field" data-f="comodo">
            <span class="flabel">${icon("door-open", "lbl-ic")}Cômodo</span>
            <div class="chip-row grid ${locked ? "locked" : ""}">
              ${keep(!f.setRooms && !locked, () => this._setForm({ setRooms: false, rooms: [] }))}
              <button class="pick ${f.setRooms && !rooms.length && !locked ? "on" : ""}" ?disabled=${locked} @click=${() => this._setForm({ setRooms: true, rooms: [] })}>${icon("x")}<span>Nenhum</span></button>
              ${allIds.length > 1
                ? html`<button class="pick room all-rooms ${allRooms ? "on" : ""}" ?disabled=${locked} @click=${() => this._setForm(allRooms ? { setRooms: true, rooms: [] } : { setRooms: true, rooms: allIds })}>${icon("house")}<span>Todos</span></button>`
                : nothing}
              ${this._houseRooms().map((c) => this._roomPick(c, (f.setRooms || locked) && rooms.includes(c.id), locked, () => toggleRoom(c.id)))}
            </div>
            ${locked ? html`<span class="field-hint">${icon("lock")}<span>Vem ${eqIds.length > 1 ? "dos equipamentos" : "do equipamento"}.</span></span>` : nothing}
          </div>`
        : nothing}
      ${eqOn && (where === "casa" || where === "bens")
        ? html`<div class="field" data-f="equipamento">
            <span class="flabel">${icon("package", "lbl-ic")}${eqIds.length > 1 ? "Equipamentos" : "Equipamento"}</span>
            <div class="chip-row grid">
              ${where === "bens" ? nothing : keep(!f.setEquips, () => this._setForm({ setEquips: false, equips: [], equipAdding: false }))}
              <button class="pick ${f.setEquips && !eqIds.length ? "on" : ""}" @click=${() => this._setForm({ setEquips: true, equips: [], equipAdding: false })}>${icon("x")}<span>Nenhum</span></button>
            </div>
            ${renderEquipPicker({
              lit: { html, nothing },
              icon,
              items: eqItems,
              roomField: this._roomsOn(),
              room: eqIds.length ? this._roomsOfEquips(eqIds)[0] || null : this._roomsOn() && f.setRooms && rooms.length === 1 ? rooms[0] : null,
              roomName: eqIds.length ? this._roomName(this._roomsOfEquips(eqIds)[0]) || "" : this._roomsOn() && f.setRooms && rooms.length === 1 ? this._roomName(rooms[0]) || "" : "",
              value: eqIds,
              query: f.equipQ || "",
              more: !!f.equipMore,
              adding: !!f.equipAdding,
              autofocus: !!f.equipAdding,
              onQuery: (q) => this._setForm({ equipQ: q, equipMore: false }),
              onMore: () => this._setForm({ equipMore: true }),
              onAdd: () => this._setForm({ equipAdding: true, equipQ: "", equipMore: false }),
              onPick: (id) => this._setForm({ setEquips: true, equips: [...eqIds, id], equipQ: "", equipMore: false, equipAdding: false }),
              onRemove: (id) => this._setForm({ equips: eqIds.filter((x) => x !== id) }),
            })}
          </div>`
        : nothing}
      ${this._extOn()
        ? html`<div class="field" data-f="quem-faz">
            <span class="flabel">${icon("hard-hat", "lbl-ic")}Quem faz</span>
            <div class="chip-row ext-row bulk-ext">
              ${keep(!f.setExt, () => this._setForm({ setExt: false, ext: null }))}
              <button class="pick ${f.setExt && !e ? "on" : ""}" @click=${() => this._setForm({ setExt: true, ext: null })}>${icon("house")}<span>Nós mesmos</span></button>
              <button class="pick ${f.setExt && e ? "on" : ""}" @click=${() => this._setForm({ setExt: true, ext: e || true })}>${icon("hard-hat")}<span>Serviço externo</span></button>
            </div>
            ${f.setExt && e
              ? html`<input type="text" class="ext-who" maxlength="${NAME}" .value=${e === true ? "" : e} placeholder="Quem? Eletricista, assistência técnica…" aria-label="Quem vai fazer"
                  @input=${(ev) => this._setForm({ ext: ev.target.value.replace(/\s+/g, " ").trim().slice(0, NAME) || true })} />`
              : nothing}
          </div>`
        : nothing}
      ${targets.length > 1
        ? html`<div class="field" data-f="lista">
            <span class="flabel">${icon("list-todo", "lbl-ic")}Lista</span>
            <div class="chip-row grid">
              ${keep(!f.target, () => this._setForm({ target: null }))}
              ${targets.map((t) => html`<button class="pick list ${f.target === t.id ? "on" : ""}" style=${colorVars(t.color, this._dark)} @click=${() => this._setForm({ target: t.id })}><span class="dot"></span><span>${t.name}</span></button>`)}
            </div>
          </div>`
        : nothing}
      ${this._ptsActive()
        ? html`<div class="field" data-f="pontos">
            <span class="flabel">${icon("trophy", "lbl-ic")}Pontos para quem concluir</span>
            <div class="chip-row grid pts-row">
              ${keep(!f.setPts, () => this._setForm({ setPts: false, pts: 0, ptsCustom: false }))}
              <button class="pick ${f.setPts && !f.pts && !f.ptsCustom ? "on" : ""}" @click=${() => this._setForm({ setPts: true, pts: 0, ptsCustom: false })}>${icon("x")}<span>Sem pontos</span></button>
              ${POINT_PICKS.map((v) => html`<button class="pick ${f.setPts && f.pts === v && !f.ptsCustom ? "on" : ""}" @click=${() => this._setForm({ setPts: true, pts: v, ptsCustom: false })}>${icon("trophy")}<span>+${v}</span></button>`)}
              <button class="pick ${f.setPts && f.ptsCustom ? "on" : ""}" @click=${() => this._setForm({ setPts: true, ptsCustom: true, pts: f.pts || 15 })}>${icon("trophy")}<span>Outro</span></button>
            </div>
            ${f.setPts && f.ptsCustom
              ? html`<div class="time-row">
                  <input type="text" inputmode="numeric" maxlength="4" class="num" aria-label="Pontos" .value=${String(f.pts || "")} @input=${(e) => this._setForm({ pts: Math.max(0, Math.min(1000, parseInt(numberOnly(e), 10) || 0)) })} />
                  <span class="tl">pontos</span>
                </div>`
              : nothing}
          </div>`
        : nothing}
      ${this._noticeSave(f)}
      <div class="sheet-actions">
        <button class="btn primary" ?disabled=${!changed || !!f.busy} @click=${() => this._applyBulk()}>${this._icSave(f, "salvar", "check")}Aplicar</button>
      </div>
    `;
  }
};
