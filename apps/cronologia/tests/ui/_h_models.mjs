// The app of the tests of models.js (tests/ui/model-list.test.mjs): what <cronologia-app> gives the mixins.
import { at } from "../helpers.mjs";
import "../_lit.mjs";
import { html } from "../../frontend/vendor/lit-all.min.js";
import { fakeApi, hostOf } from "../_lit.mjs";
import { CarMixin } from "../../frontend/src/screens/family/car-ui.js";
import { HowMixin } from "../../frontend/src/screens/routines/how-to-ui.js";
import { SearchMixin } from "../../frontend/src/shared/search.js";
import { ModelsMixin } from "../../frontend/src/screens/routines/models.js";
import { StockMixin } from "../../frontend/src/screens/routines/stock-ui.js";
import { TasksMixin } from "../../frontend/src/screens/routines/tasks.js";
import { RewardsMixin } from "../../frontend/src/screens/score/rewards.js";
import { ChangedMixin } from "../../frontend/src/screens/calendar/edit-conflict.js";
import { DeletedMixin } from "../../frontend/src/screens/settings/deleted.js";
import { TitleDateMixin } from "../../frontend/src/screens/calendar/title-date.js";
import { RememberMixin } from "../../frontend/src/screens/routines/remind.js";
import { TagMixin } from "../../frontend/src/screens/routines/touch-tag-ui.js";
import { DeviceMixin } from "../../frontend/src/screens/routines/device-ui.js";
import { SheetMixin } from "../../frontend/src/screens/routines/doctor-sheet-ui.js";
import { VaccinesMixin } from "../../frontend/src/screens/family/vaccines-ui.js";
import { PALETTE } from "../../frontend/src/helpers/util.js";

export const NOW = at(2026, 11, 18, 10);
export const HOME = { id: "calendar.casa", name: "Casa", color: PALETTE[0], canCreate: true, canUpdate: true, canDelete: true };
export const HEALTH = { id: "calendar.saude", name: "Saúde", color: PALETTE[1], canCreate: true, canUpdate: true, canDelete: true };
export const READING = { id: "calendar.feriados", name: "Feriados", color: PALETTE[2], canCreate: true, canUpdate: false, canDelete: false };
export const ANA = { name: "Ana", person: "person.ana", pet: false, phone: true, reach: true };
export const DAVI = { name: "Davi", person: "person.davi", pet: false, phone: false, reach: false };
export const REX = { name: "Rex", pet: true, phone: false, reach: true, care: "Ana" };
export const SCORE = { enabled: true, period: "semana", participants: ["Ana", "Davi"], leader: "Ana", current: { key: "k", label: "16 a 22/11", start: "2026-11-16", end: "2026-11-22" }, rows: [], entries: [] };

export class App extends hostOf(SearchMixin, ModelsMixin, TasksMixin, RewardsMixin, ChangedMixin, DeletedMixin, StockMixin, TitleDateMixin, RememberMixin, TagMixin, DeviceMixin, SheetMixin, CarMixin, HowMixin, VaccinesMixin) {
  constructor({ home = {}, app = {}, api = fakeApi(), me = "Ana", cals = [HOME, HEALTH], away = null, full = false, form = {}, now = NOW, def = null, saveFails = null } = {}) {
    super(api);
    this._home = { meds: [], routines: [], bills: [], maint: [], checks: {}, people: [ANA, DAVI], caregivers: [], gerencia: { ligado: false, contas: [] }, catalog: [], todos: { lists: [], items: [] }, score: null, ...home };
    this._app_ = { ...app };
    this._form = form;
    this._user = me ? { person: me } : null;
    this._now = now.getTime();
    this._dark = false;
    this.cals = cals;
    this.def = def;
    this.away = away;
    this.full = full;
    this.opened = [];
    this.went = [];
    this.saved = [];
    this.saveFails = saveFails;
    this.refreshed = [];
    this.dones = [];
    this._store = { refresh: (c) => this.refreshed.push(c), query: () => [] };
    this.found = null;
    this.renderRoot = { querySelector: (q) => (this.asked = q, this.found) };
    this.updateComplete = Promise.resolve();
  }
  _view() {
    return { name: "now" };
  }
  // Mais › Rotinas › Selecionar
  get _path() {
    return "/mais/rotinas";
  }
  _popEntry() {
    return Promise.resolve();
  }
  _fullOn() {
    return this.full;
  }
  _cals() {
    return this.cals;
  }
  _writable() {
    return this.cals.filter((c) => c.canCreate);
  }
  _cal(id) {
    return this.cals.find((c) => c.id === id) || null;
  }
  // O lápis de cada linha de Mais › Rotinas (o mesmo do app)
  _canEdit(id) {
    const c = this._cal(id);
    return !!c && (c.canUpdate || (c.canCreate && c.canDelete));
  }
  _defaultCal() {
    return this.def;
  }
  _colorOfEvent() {
    return PALETTE[3];
  }
  _away() {
    return this.away;
  }
  _awayNow() {
    return !!this.away;
  }
  _sheetHead(t) {
    return html`<h3>${t}</h3>`;
  }
  _profileHead(ic, name, sub) {
    return html`<h3>${name}</h3><p>${sub}</p><button aria-label="Fechar" @click=${() => this._closeSheet()}></button>`;
  }
  _openEvent(e) {
    this.opened.push(e);
  }
  _openForm(o) {
    this.opened.push(["evento", o]);
  }
  async _go(path) {
    this.went.push(path);
  }
  async _changeEvent(f, ev, more = {}) {
    if (this.saveFails) throw this.saveFails;
    this.saved.push([f.uid, ev, ...(f.cal !== f.origCal ? [{ para: f.cal }] : []), ...(Object.keys(more).length ? [more] : [])]);
  }
  _saveNumber(f) {
    this._setForm({ pedido: f.pedido || "janela-1" });
    return { pedido: f.pedido || "janela-1", deNovo: !!f.pedido };
  }
  // A pergunta do evento que se repete abre por cima da janela (o X volta para ela)
  _openSubSheet(name, form) {
    this._openSheet(name, form);
  }
  _done(msg, cal, start) {
    this.dones.push([msg, cal, start]);
    this._sheet = null;
  }
  // O X e o Cancelar passam pelo _requestClose do StoreMixin (sem mudança, fecha)
  _requestClose() {
    return this._closeSheet();
  }
  async _closeSheet() {
    this._sheet = null;
  }
}
export const tick = () => new Promise((r) => setImmediate(r));
