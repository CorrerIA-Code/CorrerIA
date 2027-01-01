// Os blocos, as folhas, as categorias e as pessoas: o que está guardado, quem vê e o que chega do servidor. Mixed into <memoria-app>.
import { ALL_SWAPPED } from "./save.js";
import { colorOfDay } from "../shared/look.js";
import { OptionsWaiting } from "../shared/options-waiting.js";
import { PALETTE, colorById, colorVars, byCreated } from "../helpers/util.js";
import { manages } from "../api/api.js";
import { colorOfPerson } from "../../../rootfs/app/shared/people-colors.js";
import { buildSchedule, opensFor } from "../../../rootfs/app/services/schedule.js";

export const BlocksCore = (Base) => class extends Base {
  _reindex() {
    const pages = new Map();
    for (const p of this._data.pages) {
      if (!pages.has(p.block)) pages.set(p.block, []);
      pages.get(p.block).push(p);
    }
    for (const list of pages.values()) list.sort(byCreated);
    // the Agora of the person using this screen: their blocks and everyone's, never the archived ones
    const person = this._nowPerson();
    this._cache = { data: this._data, person, pages, schedule: buildSchedule(this._data, { person }) };
  }

  /** Every block, archived too, in order. */
  _allBlocks() {
    return ((this._data && this._data.blocks) || []).toSorted((a, b) => a.order - b.order || a.created - b.created);
  }

  /** The blocks in use (not archived), in order: the shelf, Nova, Buscar, the Conversa. */
  _blocks() {
    return this._allBlocks().filter((b) => !b.archived);
  }

  /** Whether a block opens in this person's Agora (theirs or everyone's, not archived; every one without Controle por pessoa). */
  _mine(b) {
    return opensFor(b, this._nowPerson());
  }

  /**
   * Whose Agora this is: the person using the screen ("" sees every block: a login that is not a person, Controle por
   * pessoa off, or, 1.30.1, Tela cheia, the screen of the house, like a TV, with everyone's).
   */
  _nowPerson() {
    return this._ownersOn() && !(this._full && this._wide) ? this._me() : "";
  }

  /** Mais › Configurações › Opções › Usar categorias (on unless turned off): off, no category anywhere. */
  _catsOn() {
    return this._app("cats_off", false) !== true;
  }

  /**
   * Mais › Configurações › Opções › Controle por pessoa (on unless turned off): off, no De quem é, every block opens for everyone and no filter De
   * quem (the owners stay saved, for when it is turned on again).
   */
  _ownersOn() {
    return this._app("owners_off", false) !== true;
  }

  /**
   * Integrações › InventarIA › Usar cômodos e Usar equipamentos (desligados de início). Desligado, some de tudo (o Ajustes do bloco, o Agrupar por e
   * a lista), e o que o bloco tinha fica guardado.
   */
  _roomsOn() {
    return this._app("rooms_on", false) === true;
  }

  _equipsOn() {
    return this._app("equips_on", false) === true;
  }

  /** The rooms read from the InventarIA, in its order ([{id, nome}]). */
  _invRooms() {
    return (this._rooms && this._rooms.comodos) || [];
  }

  /**
   * A cor do cômodo, a do InventarIA, como as variáveis de uma categoria (--c, --ci, --cs); sem ela (um InventarIA antigo), "" (o botão neutro, com
   * a porta).
   */
  _roomColor(id) {
    const c = this._invRooms().find((x) => x.id === id);
    const color = c && colorById(c.cor);
    return color ? colorVars(color, this._dark) : "";
  }

  /**
   * A cor de uma pessoa, a da CronologIA (Mais › Família de lá), pelo nome inteiro sem acento ou pelo primeiro nome de uma pessoa só; sem a
   * CronologIA ou sem a pessoa lá, "" (o botão neutro).
   */
  _personColor(name) {
    const color = colorById(colorOfPerson(this._pessoas || [], name));
    return color ? colorVars(color, this._dark) : "";
  }

  /** The items read (the equipment), with the room for the picker and the groups, by the room and then the name. */
  _invItems() {
    const src = this._rooms;
    if (this._itemsMemo && this._itemsMemo.src === src) return this._itemsMemo.list;
    const rooms = this._invRooms();
    const at = (id) => {
      const i = rooms.findIndex((c) => c.id === id);
      return i < 0 ? rooms.length : i;
    };
    const list = ((src && src.itens) || [])
      .map((i) => ({ ...i, roomId: i.comodo, roomName: (rooms.find((c) => c.id === i.comodo) || {}).nome || "" }))
      .sort((a, b) => at(a.roomId) - at(b.roomId) || a.nome.localeCompare(b.nome, "pt-BR"));
    this._itemsMemo = { src, list };
    return list;
  }

  /** The rooms of a block (ids): its own or, without them, the rooms of its equipment. */
  _roomsOfBlock(b) {
    if (b.rooms && b.rooms.length) return b.rooms;
    const items = this._invItems();
    return [...new Set((b.equips || []).map((id) => (items.find((i) => i.id === id) || {}).roomId).filter(Boolean))];
  }

  /** The names of the equipment of a block (only with Usar equipamentos), for the line of Blocos. */
  _equipNames(b) {
    if (!this._equipsOn() || !(b.equips && b.equips.length)) return [];
    const items = this._invItems();
    return b.equips.map((id) => (items.find((i) => i.id === id) || {}).nome).filter(Boolean);
  }

  /** Whose a block is, as the screens show it ("" everyone's, and always without Controle por pessoa). */
  _owner(b) {
    return this._ownersOn() ? (b && b.owner) || "" : "";
  }

  /** «de Ana»; «só eu vejo» num bloco com essa chave, também com o Controle por pessoa desligado. */
  _whose(b) {
    if (b && b.so) return "só eu vejo";
    return this._owner(b) ? `de ${this._owner(b)}` : "";
  }

  _block(id) {
    return this._data && this._data.blocks.find((b) => b.id === id);
  }

  /** The categories of the blocks (Mais › Categorias), in order. */
  _cats() {
    return ((this._data && this._data.categories) || []).toSorted((a, b) => a.order - b.order || a.name.localeCompare(b.name, "pt-BR"));
  }

  _cat(id) {
    return id ? this._cats().find((c) => c.id === id) : null;
  }

  _page(id) {
    return this._data && this._data.pages.find((p) => p.id === id);
  }

  _pagesOf(blockId) {
    if (this._data && this._cache.data !== this._data) this._reindex();
    return this._cache.pages.get(blockId) || [];
  }

  _schedule() {
    if (this._data && (this._cache.data !== this._data || this._cache.person !== this._nowPerson())) this._reindex();
    return this._cache.schedule;
  }

  _app(key, fallback) {
    const v = this._data && this._data.app ? this._data.app[key] : undefined;
    return v === undefined ? fallback : v;
  }

  _accent() {
    if (this._accentDaily()) return colorOfDay(PALETTE, new Date(this._now));
    return colorById(this._app("accent", "lilas")) || colorById("lilas");
  }

  _colorOf(block) {
    return (block && colorById(block.color)) || colorById("lilas");
  }

  _cv(block) {
    return colorVars(this._colorOf(block), this._dark);
  }

  _putPage(page) {
    const pages = this._data.pages.slice();
    const i = pages.findIndex((p) => p.id === page.id);
    if (i >= 0) pages[i] = page;
    else pages.push(page);
    this._data = { ...this._data, pages };
  }

  _removePage(id) {
    this._data = { ...this._data, pages: this._data.pages.filter((p) => p.id !== id) };
  }

  _putBlock(block) {
    const blocks = this._data.blocks.slice();
    const i = blocks.findIndex((b) => b.id === block.id);
    if (i >= 0) blocks[i] = block;
    else blocks.push(block);
    this._data = { ...this._data, blocks };
  }

  _onEvent(ev) {
    if (!this._data || !ev) return;
    if (ev.kind === "page") {
      const p = ev.page;
      if (this._dropped.has(p.id)) return;
      if (ev.quem && ev.quem === (this._user.person || this._user.name)) this._wrote(p.id);
      const mine = this._page(p.id);
      if (this._isDirty(p.id) && mine) {
        // Typing here: keep our text and take the rest (the times, the block), as the reconnection does. The same text there: that is the base now.
        // Another device changed the text: our next save joins the two (merge.js; the same line on both sides is a conflict, both versions kept).
        if (p.text === mine.text) this._confirms(p);
        this._putPage({ ...p, text: mine.text });
        return;
      }
      this._confirms(p);
      this._putSheet(p);
    } else if (ev.kind === "page_deleted") {
      this._sheetLeft(ev.id);
    } else if (ev.kind === "marks") {
      const marks = { ...(this._data.marks || {}) };
      if (ev.marks) marks[ev.id] = ev.marks;
      else delete marks[ev.id];
      this._data = { ...this._data, marks };
    } else if (ev.kind === "wifi") {
      this._putWifi(ev.id, ev.wifi);
    } else if (ev.kind === "block") {
      this._putBlock(ev.block);
      // archived or someone else's now: Agora goes to what is on for this person (and an empty Agora takes one back)
      const pb = this._pad && this._block(this._pad.block);
      if (this._view().name === "now" && (!pb || !this._mine(pb))) {
        this._peek = null;
        this._choice = null;
        this._setPad(this._nowPad());
      }
    } else if (ev.kind === "block_deleted") {
      this._removeBlock(ev.id);
    } else if (ev.kind === "block_restored") {
      this._restoreBlock(ev);
    } else if (ev.kind === "category") {
      const categories = this._cats().slice();
      const i = categories.findIndex((c) => c.id === ev.category.id);
      if (i >= 0) categories[i] = ev.category;
      else categories.push(ev.category);
      this._data = { ...this._data, categories };
    } else if (ev.kind === "category_deleted") {
      const blocks = this._data.blocks.map((b) => (b.category === ev.id ? Object.fromEntries(Object.entries(b).filter(([k]) => k !== "category")) : b));
      this._data = { ...this._data, categories: this._cats().filter((c) => c.id !== ev.id), blocks };
    } else if (ev.kind === "reset") {
      this._applyReset(ev.data);
      return;
    } else if (ev.kind === "correria") {
      this._correria = { ...this._correria, ultimo: ev.ultimo || null };
    } else if (ev.kind === "rooms") {
      this._rooms = ev.rooms || null;
    } else if (ev.kind === "notebook") {
      this._notebook = ev.notebook || null;
    } else if (ev.kind === "gravacoes") {
      this._recording = ev;
    } else if (ev.kind === "compras") {
      this._compras = ev.on === true;
    } else if (ev.kind === "settings") {
      // The CorrerIA option too (its Claude and Gemini come and go in the AI selects)
      const aiChanged = ["ai_entity", "ai_photos", "correria"].some((k) => (ev.app && ev.app[k]) !== this._app(k, undefined));
      const wasOn = this._aiOn();
      const speechChanged = (ev.app && ev.app.correria) !== this._app("correria", undefined); // The Gemini in the Falar too
      this._data = { ...this._data, periods: ev.periods, app: ev.app };
      if (aiChanged) this._refreshAi();
      if ((speechChanged || !wasOn) && this._aiOn()) this._loadVoice();
    }
    this._tick();
  }

  /** Import, restore or erase on any screen: take the new data as it is. */
  _applyReset(data) {
    const writings = this._swapAll(data);
    this._pad = null;
    this._peek = null;
    this._choice = null;
    this._slotKey = null;
    const v = this._view();
    if (v.name === "block" && !this._block(v.id)) this._go("/blocos", true);
    else this._enterView();
    for (const p of writings) this._becomesNew(p, ALL_SWAPPED);
    this._tick();
  }

  /** Só quem administra o Home Assistant importa, restaura e apaga tudo (o servidor confere: shared/admin-only.js). */
  _manages() {
    return manages();
  }

  /** The AI as the screens see it: with Usar IA off, none. */
  _aiEff() {
    return this._aiOn() ? this._ai || {} : { ready: false, images: false, entities: [], off: true };
  }

  async _setAiOn(on) {
    await this._saveSettings({ app: { ai_off: on ? null : true } });
    if (on) {
      this._refreshAi();
      this._loadVoice(true);
    }
  }

  /** De quem é: the people of the house, fresh from Home Assistant (the sheet shows them as they come). */
  async _loadPeople() {
    if (!this.api.people) return;
    try {
      const r = await this.api.people();
      if (Array.isArray(r.people)) this._people = r.people;
      if (Array.isArray(r.pessoas)) this._pessoas = r.pessoas;
      if ((r.person || "") !== this._me()) {
        // now the app knows who uses this screen: Agora becomes theirs
        this._user = { ...this._user, person: r.person || "" };
        this._cache = { ...this._cache, data: null };
        if (this._view().name === "now" && !this._sheet) this._enterView();
      }
      this.requestUpdate();
    } catch {
      /* keep the ones from the start */
    }
  }

  async _saveSettings(changes) {
    const waiting = (this._optionsWaiting = this._optionsWaiting || new OptionsWaiting());
    const ofApp = waiting.starts(this._data.app, changes.app);
    const ofPeriods = waiting.starts(this._data.periods, changes.periods, "periods");
    const app = { ...this._data.app, ...(changes.app || {}) };
    const periods = { ...this._data.periods, ...(changes.periods || {}) };
    this._data = { ...this._data, app, periods };
    let hasSaved = true; // false: quem chamou não diz que salvou
    try {
      const res = await this.api.saveSettings(changes);
      this._data = { ...this._data, ...res };
      waiting.ends(ofApp);
      waiting.ends(ofPeriods);
    } catch (err) {
      hasSaved = false;
      this._data = { ...this._data, app: waiting.putsBack(ofApp, this._data.app), periods: waiting.putsBack(ofPeriods, this._data.periods) };
      this._showToast(`Não consegui salvar: ${err.message}`);
    }
    this._tick();
    return hasSaved;
  }

  async _toggleInv(key, on) {
    await this._saveSettings({ app: { [key]: on ? true : null } });
    await this._refreshRooms();
  }

  async _refreshRooms() {
    if (!this.api.rooms) return;
    this._roomsBusy = true;
    this.requestUpdate();
    try {
      this._rooms = await this.api.rooms(true);
    } catch {
      /* keep the ones read before */
    }
    this._roomsBusy = false;
    this.requestUpdate();
  }
};
