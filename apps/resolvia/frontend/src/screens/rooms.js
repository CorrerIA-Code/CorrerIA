// Cômodos e equipamentos: each task can say where in the house it is done and
// which item it is about, with the rooms and items of the InventarIA (the
// inventory app of the same family). Turned on in Mais › Configurações › Integrações › InventarIA;
// the server reads them and keeps the room and the item of each task (by its name,
// like the points), and shares them with the CronologIA.
// Mixed into <resolvia-panel>.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { plural, colorById, colorVars, didNotSave, failedMsg } from "../helpers/util.js";
import { renderEquipPicker } from "../shared/equip-picker.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS["list-checks"])}</svg>`;

/** How a task is known for its room: the name, folded (same as the server and the CronologIA). */
export const taskKey = (s) =>
  String(s || "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 255);

/** A link as the server keeps it: one id, or a list of ids (several items, several rooms). */
const asIds = (v) => (Array.isArray(v) ? v : v ? [v] : []);
const sameIds = (a, b) => asIds(a).join("|") === asIds(b).join("|");

export const RoomsMixin = (Base) =>
  class extends Base {
    async _loadRooms(type = "resolvia/rooms/get") {
      if (!this.hass || !this.hass.resolvia) return;
      try {
        this._rooms = await this.hass.callWS({ type });
      } catch {
        this._rooms = this._rooms || null;
      }
      this.requestUpdate();
    }

    /** On, and the InventarIA gave the rooms: tasks show and take a room. */
    _roomsOn() {
      const r = this._rooms;
      return !!(r && r.on && r.comodos && r.comodos.length);
    }

    _roomList() {
      return (this._rooms && this._rooms.comodos) || [];
    }

    // Casa ou Bens: the area Bens of the InventarIA (house, car: what is outside the house) is not a room of the house. The item first says where
    // (Casa or Bens), and only Casa shows the rooms; each one has its own equipment.
    /** The id of the area Bens of the InventarIA (or null). */
    _assetsId() {
      const b = this._roomList().find((c) => c.tipo === "bens");
      return b ? b.id : null;
    }

    /** The rooms of the house (without Bens). */
    _houseRooms() {
      const b = this._assetsId();
      return this._roomList().filter((c) => c.id !== b);
    }

    /**
     * Where the form is: "nenhum" (no room and no item: where a new item starts), "casa" or "bens": chosen (f.where), or from its items or its
     * rooms. Without the area Bens there is nothing to choose: "casa".
     */
    _whereOf(f) {
      const b = this._assetsId();
      if (!b || !(this._roomsOn() || this._equipsOn())) return "casa";
      if (f.where) return f.where;
      const ids = this._equipsOn() ? f.equips || [] : [];
      const rooms = ids.length ? this._roomsOfEquips(ids) : this._pickedRooms(f);
      return rooms.includes(b) ? "bens" : rooms.length || ids.length ? "casa" : "nenhum";
    }

    /** The form is about a bem. */
    _inAssets(f) {
      return this._whereOf(f) === "bens";
    }

    /** Casa | Bens, before the rooms: only when the InventarIA has the area Bens. */
    _renderWhere(f) {
      const b = this._assetsId();
      if (!b || !(this._roomsOn() || this._equipsOn())) return nothing;
      const now = this._whereOf(f);
      const equips = this._equipsOn() ? f.equips || [] : [];
      const go = (to) => {
        if (to === now) return;
        // each side keeps only its own items; Bens is the room of a bem; Nenhum: no room and no item
        const keep = to === "nenhum" ? [] : equips.filter((id) => ((this._equipOf(id) || {}).comodo === b) === (to === "bens"));
        this._setForm({ where: to, equips: keep, equipQ: "", equipMore: false, equipAdding: false, ...(to === "bens" ? { room: b, rooms: [b] } : { room: null, rooms: [] }) });
      };
      // As escolhas como as do Quem faz
      const opt = (id, ic, label) => html`<button class="pick ${now === id ? "on" : ""}" aria-pressed=${now === id ? "true" : "false"} @click=${() => go(id)}>${icon(ic)}<span>${label}</span></button>`;
      const so = this._assetsOnly() && !this._roomsOn();
      // Nenhum first, and where a new item starts (the rooms and the items only show after Casa or Bens) 2.93.0: with its title (Onde), so it folds
      // like the other fields ("Onde · Casa")
      return html`<div class="field where-field">
        <span class="flabel">${icon("map-pin", "lbl-ic")}Onde</span>
        <div class="chip-row where ${so ? "two" : ""}" role="group" aria-label=${so ? "Nenhum ou Bens" : "Nenhum, Casa ou Bens"}>${opt("nenhum", "x", "Nenhum")}${so ? nothing : opt("casa", "house", "Casa")}${opt("bens", "car", "Bens")}</div>
      </div>`;
    }

    /** Usar equipamentos (or, 2.102.0, Usar bens alone) on, and the InventarIA gave the items. */
    _equipsOn() {
      const r = this._rooms;
      return !!(r && (r.equips_on || r.bens_on) && r.itens && r.itens.length);
    }

    /** Usar bens without Usar equipamentos: the items are only the bens, and the item has Nenhum or Bens. */
    _assetsOnly() {
      const r = this._rooms;
      return !!(r && r.bens_on && !r.equips_on);
    }

    _equipList() {
      return (this._rooms && this._rooms.itens) || [];
    }

    _equipOf(id) {
      return id ? this._equipList().find((x) => x.id === id) || null : null;
    }

    /** The item ids of a task ([] when none). */
    _equipIdsOf(listId, summary) {
      if (!this._equipsOn()) return [];
      const map = this._rooms.emap && this._rooms.emap[listId];
      return asIds(map && map[taskKey(summary)]).filter((id) => this._equipOf(id));
    }

    /** The first item id of a task (or null). */
    _equipIdOf(listId, summary) {
      return this._equipIdsOf(listId, summary)[0] || null;
    }

    /** The rooms of some items (each once, in their order). */
    _roomsOfEquips(ids) {
      const rooms = asIds(ids).map((id) => (this._equipOf(id) || {}).comodo).filter((c) => c && this._roomList().some((r) => r.id === c));
      return [...new Set(rooms)];
    }

    /** Sets the items of a task (an id, a list of ids; null or [] removes); its room comes from them. */
    async _setTaskEquip(listId, summary, equips) {
      if (!this._equipsOn()) return;
      try {
        this._rooms = await this.hass.callWS({ type: "resolvia/equips/set", entity_id: listId, summary, equips: asIds(equips) });
        this.requestUpdate();
      } catch (err) {
        didNotSave(this, err, "o equipamento", failedMsg("Não consegui guardar o equipamento.", err));
      }
    }

    /** The items of a task as a tag: one, its name; several, "Vários equipamentos" (which ones: opening the item). */
    _renderEquipTag(listId, item) {
      const es = this._equipIdsOf(listId, item.summary).map((id) => this._equipOf(id));
      if (!es.length) return nothing;
      if (es.length > 1) return html`<span class="tag room" title=${es.map((e) => e.nome).join(", ")}>${icon("package")}Vários equipamentos</span>`;
      return html`<span class="tag room" title=${es[0].nome}>${icon("package")}${es[0].nome}</span>`;
    }

    /** The items for the picker: with the name of their room; with `f`, only those of its side (Casa or Bens). */
    _equipItems(f = null) {
      const b = this._assetsId();
      const all = this._equipList().map((i) => ({ id: i.id, nome: i.nome, zona: i.zona, roomId: i.comodo, roomName: this._roomName(i.comodo) || "" }));
      if (!f || !b) return all;
      const assets = this._inAssets(f);
      return all.filter((i) => (i.roomId === b) === assets);
    }

    /**
     * Item sheet: Equipamentos (when on), one or several, searched among the items of the room chosen
     * above (the others apart). With items, the room is theirs (one or several) and is locked.
     */
    _renderEquipField(f) {
      if (!this._equipsOn() || this._whereOf(f) === "nenhum" || (this._assetsOnly() && !this._inAssets(f))) return nothing;
      const ids = f.equips || [];
      const assets = this._inAssets(f);
      // with every room (Todos), the search is the whole house; Bens: the bens
      const room = assets ? this._assetsId() : this._roomsOn() ? (ids.length ? this._roomsOfEquips(ids)[0] || null : this._allRooms(this._pickedRooms(f)) ? null : f.room) : null;
      return html`<div class="field" data-varios=${assets ? "Vários bens" : "Vários equipamentos"}>
        <span class="flabel">${icon(assets ? "car" : "package", "lbl-ic")}${assets ? (ids.length > 1 ? "Bens" : "Bem") : ids.length > 1 ? "Equipamentos" : "Equipamento"}</span>
        ${renderEquipPicker({
          lit: { html, nothing },
          icon,
          items: this._equipItems(f),
          bens: assets,
          room,
          roomName: room ? this._roomName(room) || "" : "",
          value: ids,
          query: f.equipQ || "",
          more: !!f.equipMore,
          adding: !!f.equipAdding,
          autofocus: !!f.equipAdding,
          onQuery: (q) => this._setForm({ equipQ: q, equipMore: false }),
          onMore: () => this._setForm({ equipMore: true }),
          onAdd: () => this._setForm({ equipAdding: true, equipQ: "", equipMore: false }),
          onPick: (id) => this._setForm({ equips: [...ids, id], equipQ: "", equipMore: false, equipAdding: false }),
          onRemove: (id) => {
            const next = ids.filter((x) => x !== id);
            // the last one out: the room is free again, starting from the one it had
            const back = this._roomsOfEquips(ids);
            this._setForm({ equips: next, ...(assets ? { where: "bens" } : {}), ...(!next.length && this._roomsOn() ? { room: back[0] || f.room || null, rooms: back.length ? back : f.room ? [f.room] : [] } : {}) });
          },
        })}
      </div>`;
    }

    /** The rooms a form saves: those of its items (locked), or the one chosen. */
    _formRooms(f) {
      if (!this._roomsOn()) return [];
      const ids = this._equipsOn() ? f.equips || [] : [];
      return ids.length ? this._roomsOfEquips(ids) : this._pickedRooms(f);
    }

    /** The rooms chosen in a form without items: several (f.rooms), or the one of before (f.room). */
    _pickedRooms(f) {
      const list = Array.isArray(f.rooms) ? f.rooms : f.room ? [f.room] : [];
      return list.filter((id) => this._roomList().some((c) => c.id === id));
    }

    /**
     * A task that changes its name or its list takes along the rooms and the items kept for it. The server moves them: the screen does not know them
     * with the option off, nor before the InventarIA answers (after a power cut, a new name lost the room of the task).
     */
    async _moveTaskPlace(from, fromSummary, to, summary) {
      try {
        this._rooms = await this.hass.callWS({ type: "resolvia/place/move", entity_id: from, summary: fromSummary, to_entity_id: to, to_summary: summary });
        this.requestUpdate();
      } catch (err) {
        didNotSave(this, err, "o cômodo", failedMsg("Não consegui guardar o cômodo.", err));
      }
    }

    /** Saves the room and the items of a task when they changed; from {list, summary}: where it was (a new name or list). */
    async _saveTaskPlace(listId, summary, f, from = null) {
      const rooms = this._formRooms(f);
      const equips = this._equipsOn() ? f.equips || [] : [];
      if (from) await this._moveTaskPlace(from.list, from.summary, listId, summary);
      if (!sameIds(rooms, f.roomsOrig || [])) await this._setTaskRoom(listId, summary, rooms);
      if (!sameIds(equips, f.equipsOrig || [])) await this._setTaskEquip(listId, summary, equips);
    }

    /** Where a task is, as text for Buscar: its rooms, its items (and their zones); each can be left out. */
    _placeText(listId, summary, { rooms = true, equips = true } = {}) {
      const rs = rooms ? this._roomIdsOf(listId, summary).map((id) => this._roomName(id)) : [];
      const es = equips ? this._equipIdsOf(listId, summary).map((id) => this._equipOf(id)) : [];
      return [...rs, ...es.flatMap((e) => [e.nome, e.zona || ""])].filter(Boolean).join(" ");
    }

    /** The room ids of a task ([] when none; several when its items are in several rooms). */
    _roomIdsOf(listId, summary) {
      if (!this._roomsOn()) return [];
      const map = this._rooms.map && this._rooms.map[listId];
      return asIds(map && map[taskKey(summary)]).filter((id) => this._roomList().some((c) => c.id === id));
    }

    /** The (first) room id of a task, or null. */
    _roomIdOf(listId, summary) {
      return this._roomIdsOf(listId, summary)[0] || null;
    }

    _roomName(id) {
      const c = this._roomList().find((x) => x.id === id);
      return c ? c.nome : null;
    }

    /**
     * A cor do cômodo, a do InventarIA, como as variáveis de uma lista (--c, --ci, --cs); sem ela (um InventarIA antigo), "" (o botão neutro, com a
     * porta).
     */
    _roomColor(id) {
      const c = this._roomList().find((x) => x.id === id);
      const color = c && colorById(c.cor);
      return color ? colorVars(color, this._dark) : "";
    }

    /**
     * O ícone de um lugar, o mesmo no grupo, na etiqueta e no Revisar itens: o carro nos Bens, a casa em Todos os cômodos («*»), a porta num cômodo.
     */
    _roomIc(id) {
      return id === "*" ? "house" : id && id === this._assetsId() ? "car" : "door-open";
    }

    /** O botão de um cômodo (o Cômodo do item e o do Alterar N itens): com a cor, o pontinho dela; marcado, tingido. */
    _roomPick(c, on, locked, click) {
      const color = this._roomColor(c.id);
      return html`<button class="pick room ${color ? "list" : ""} ${on ? "on" : ""}" style=${color} aria-pressed=${on ? "true" : "false"} ?disabled=${locked} @click=${click}>${color ? html`<span class="dot"></span>` : icon("door-open")}<span>${c.nome}</span></button>`;
    }

    /** Every room of the house (2 or more; Bens is not one) is in ids? (Todos: a task of the whole house.) */
    _allRooms(ids) {
      const list = this._houseRooms();
      return list.length > 1 && list.every((c) => (ids || []).includes(c.id));
    }

    /** Sets the room(s) of a task (an id or a list; null or [] removes it). */
    async _setTaskRoom(listId, summary, room) {
      if (!this._roomsOn()) return;
      try {
        this._rooms = await this.hass.callWS({ type: "resolvia/rooms/set", entity_id: listId, summary, rooms: asIds(room) });
        this.requestUpdate();
      } catch (err) {
        didNotSave(this, err, "o cômodo", failedMsg("Não consegui guardar o cômodo.", err));
      }
    }

    _renderRoomTag(listId, item) {
      // several items: no rooms (the first item and +N say enough)
      if (this._equipIdsOf(listId, item.summary).length > 1) return nothing;
      const ids = this._roomIdsOf(listId, item.summary);
      // every room of the house: one tag; several: one tag too, Vários cômodos (which ones: opening the item)
      const names = ids.map((id) => this._roomName(id)).join(", ");
      if (this._allRooms(ids)) return html`<span class="tag room" title=${names}>${icon("house")}Todos os cômodos</span>`;
      if (ids.length > 1) return html`<span class="tag room" title=${names}>${icon("door-open")}Vários cômodos</span>`;
      if (!ids.length) return nothing;
      // Na cor do cômodo, como a lista
      const color = this._roomColor(ids[0]);
      return html`<span class="tag room ${color ? "cor" : ""}" style=${color}>${icon(this._roomIc(ids[0]))}${this._roomName(ids[0])}</span>`;
    }

    /** Item sheet: Cômodo (when on). With equipment, the rooms are those of the items, locked. */
    _renderRoomField(f, withWhere = true) {
      // In the item sheet, Casa ou Bens comes before Prazo (it renders it there: withWhere false)
      const where = withWhere ? this._renderWhere(f) : nothing;
      // Bens: no rooms (the bem says where it is); Nenhum: neither
      if (!this._roomsOn() || this._whereOf(f) !== "casa") return where;
      const locked = this._equipsOn() && (f.equips || []).length > 0;
      const rooms = locked ? this._roomsOfEquips(f.equips) : this._pickedRooms(f);
      // without items, several rooms (a task of the whole house floor, say): each one turns on and off
      const toggle = (id) => {
        const next = rooms.includes(id) ? rooms.filter((x) => x !== id) : [...rooms, id];
        this._setForm({ rooms: next, room: next[0] || null });
      };
      // Todos: every room of the house (a task of the whole house); tapped again, none
      const allIds = this._houseRooms().map((c) => c.id);
      const all = !locked && this._allRooms(rooms);
      return html`${where}<div class="field">
        <span class="flabel">${icon("door-open", "lbl-ic")}${rooms.length > 1 ? "Cômodos" : "Cômodo"}</span>
        <div class="chip-row grid ${locked ? "locked" : ""}">
          <button class="pick ${!rooms.length ? "on" : ""}" ?disabled=${locked} @click=${() => this._setForm({ room: null, rooms: [] })}>${icon("x")}<span>Nenhum</span></button>
          ${allIds.length > 1
            ? html`<button class="pick room all-rooms ${all ? "on" : ""}" aria-pressed=${all ? "true" : "false"} ?disabled=${locked} @click=${() => this._setForm(all ? { room: null, rooms: [] } : { rooms: allIds, room: allIds[0] })}>${icon("house")}<span>Todos</span></button>`
            : nothing}
          ${this._houseRooms().map((c) => this._roomPick(c, rooms.includes(c.id), locked, () => toggle(c.id)))}
        </div>
        ${locked ? html`<span class="field-hint">${icon("lock")}<span>Vem ${f.equips.length > 1 ? "dos equipamentos" : "do equipamento"}.</span></span>` : nothing}
      </div>`;
    }

    /** Mais › Configurações › Integrações › InventarIA: cômodos and equipamentos. */
    _renderRoomsPanel() {
      if (!this.hass.resolvia) return nothing;
      const r = this._rooms || {};
      const on = this._app("rooms_on", false) === true;
      const eon = this._app("equips_on", false) === true;
      const nr = (r.comodos || []).length;
      const ne = (r.itens || []).length;
      const ICON = { "Usar cômodos": "door-open", "Usar equipamentos": "package", "Usar bens": "car" };
      const sw = (label, value, hint, change, off = "", locked = false) => html`<div class="row switch-row">
        <div class="grow"><div class="label">${icon(ICON[label], "lbl-ic")}${label}</div><div class="hint" style="white-space:normal">${off || hint}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${value} ?disabled=${locked} @change=${(e) => change(e.target.checked)} aria-label=${label} /><span class="track"></span></label>
      </div>`;
      // Usar bens: only when the InventarIA uses bens (its Usar bens); also alone, without the rooms and the equipment
      const bon = this._app("bens_on", false) === true; // Off at first
      const readData = (on || eon || bon) && r.encontrado && !this._roomsBusy; // the InventarIA was read: r.bens says if it has the area
      const assets =
        !readData || r.bens
          ? sw("Usar bens", bon, "Cada item pode ser de um bem, como a casa ou o carro.", (v) => this._toggleAssets(v))
          : sw("Usar bens", false, "", () => {}, "O InventarIA não usa bens.", true);
      const nb = bon ? (r.itens || []).filter((i) => i.comodo === this._assetsId()).length : 0;
      let state = nothing;
      if (on || eon || bon) {
        const got = [on && nr ? plural(nr, "cômodo", "cômodos") : "", eon && ne ? plural(ne, "equipamento", "equipamentos") : "", !eon && nb ? plural(nb, "bem", "bens") : ""].filter(Boolean).join(" · ");
        const tone = this._roomsBusy ? "off" : got ? (r.erro ? "warn" : "ok") : "bad";
        // Sem resposta e sem nada lido antes, «Nada cadastrado» não era verdade
        const title = this._roomsBusy ? "Verificando…" : got || (!r.encontrado ? "InventarIA não encontrado" : r.erro ? "Não consegui ler o InventarIA" : "Nada cadastrado");
        const detail = this._roomsBusy
          ? ""
          : r.erro || (got ? (on && nr ? r.comodos.map((c) => c.nome).join(", ") : "") : r.encontrado ? "Cadastre os cômodos e os itens no InventarIA." : "Instale ou atualize o InventarIA (1.15.0 ou mais nova) neste Home Assistant.");
        state = html`<div class="sub-op"><div class="sub-box"><div class="ai-state ${tone}"><span class="dot"></span><div><b>${title}</b>${detail ? html`<span>${detail}</span>` : nothing}</div></div>
          <div class="ai-actions"><button class="btn outline" ?disabled=${this._roomsBusy} @click=${() => this._refreshRooms()}>${icon("rotate-cw")}Verificar de novo</button></div></div></div>`;
      }
      // "a IA sugere qual" only with Usar IA on (off, it suggests nothing)
      const ai = this._aiOn() ? ", e a IA sugere qual" : "";
      return html`<div class="panel" id="comodos">
        ${this._secHead("package", "InventarIA", "Para ligar um item a um cômodo ou a um equipamento da casa.")}
        ${sw("Usar cômodos", on, `Cada item pode ter um cômodo${ai}.`, (v) => this._toggleRooms(v))}
        ${sw("Usar equipamentos", eon, `Cada item pode ser de um equipamento ou móvel${ai}.`, (v) => this._toggleEquips(v))}
        ${assets}
        ${state}
      </div>`;
    }

    async _toggleAssets(on) {
      await this._saveAppPrefs({ bens_on: on ? true : null });
      await this._refreshRooms();
    }

    async _toggleEquips(on) {
      await this._saveAppPrefs({ equips_on: on ? true : null });
      await this._refreshRooms();
    }

    async _toggleRooms(on) {
      await this._saveAppPrefs({ rooms_on: on ? true : null });
      await this._refreshRooms();
    }

    async _refreshRooms() {
      this._roomsBusy = true;
      this.requestUpdate();
      await this._loadRooms("resolvia/rooms/refresh");
      this._roomsBusy = false;
      this.requestUpdate();
    }
  };
