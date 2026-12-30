// tests/ui: Agora › Remédios de hoje fora da Tela cheia (models.js, o _renderMedsPanel): Em cima só o que falta, o título do cartão (Tudo tomado,
// Doses puladas, «N de M tomados»), o aviso de uma ou de várias atrasadas, e o Tomados (n), que abre e fecha a lista do que foi tomado (e fecha de
// novo quando nada mais está tomado). Nomes e remédios inventados.
import { at } from "../helpers.mjs";
import "../_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { nothing } from "../../frontend/vendor/lit-all.min.js";
import { text, render, fakeApi, hostOf } from "../_lit.mjs";
import { CarMixin } from "../../frontend/src/screens/family/car-ui.js";
import { HowMixin } from "../../frontend/src/screens/routines/how-to-ui.js";
import { ModelsMixin } from "../../frontend/src/screens/routines/models.js";
import { TitleDateMixin } from "../../frontend/src/screens/calendar/title-date.js";
import { RememberMixin } from "../../frontend/src/screens/routines/remind.js";
import { TagMixin } from "../../frontend/src/screens/routines/touch-tag-ui.js";
import { DeviceMixin } from "../../frontend/src/screens/routines/device-ui.js";
import { SheetMixin } from "../../frontend/src/screens/routines/doctor-sheet-ui.js";
import { StockMixin } from "../../frontend/src/screens/routines/stock-ui.js";
import { TasksMixin } from "../../frontend/src/screens/routines/tasks.js";
import { RewardsMixin } from "../../frontend/src/screens/score/rewards.js";

const NOW = at(2026, 11, 16, 12);
const iso = (h, m = 0) => at(2026, 11, 16, h, m).toISOString();
const PEOPLE = [
  { name: "Ana", person: "person.ana", pet: false, phone: true, care: null, reach: true },
  { name: "Rex", person: null, pet: true, phone: false, care: "Ana", reach: false },
];
class App extends hostOf(ModelsMixin, TasksMixin, RewardsMixin, StockMixin, TitleDateMixin, RememberMixin, TagMixin, DeviceMixin, SheetMixin, CarMixin, HowMixin) {
  constructor(meds) {
    super(fakeApi());
    this._home = { meds, routines: [], bills: [], maint: [], checks: {}, people: PEOPLE, caregivers: [], gerencia: { ligado: false, contas: [] }, score: null };
    this._app_ = { alerts: { meds: false } };
    this._user = { person: "Ana" };
    this._now = NOW.getTime();
    this._dark = false;
  }
  _fullOn() {
    return false;
  }
  _cals() {
    return [];
  }
}
const dose = (summary, h, over = {}) => ({ key: `d|${over.who ?? "Ana"}|${summary}`, summary, who: "Ana", dose: "1", time: `${String(h).padStart(2, "0")}:00`, start: iso(h), allDay: false, state: "depois", ...over });
const took = (summary, h, over = {}) => dose(summary, h, { state: "tomado", taken: { at: iso(h, 5), by: "Ana" }, ...over });
const hasSkipped = (summary, h, over = {}) => dose(summary, h, { state: "pulado", taken: { at: iso(h, 5), by: "Ana", skipped: true }, ...over });
const t = (app) => text(app._renderMedsPanel()).replace(/\s+/g, " ").trim();

describe("Remédios de hoje: on top, only what is left", () => {
  it("1.159.0: whoever has nothing left has no line (no «tomou todos»); the title and the count stay", () => {
    const everything = new App([took("Lecitina", 8), took("Vitamina D", 10), hasSkipped("Magnésio", 9, { who: "Rex" }), dose("Melatonina", 21, { who: "Beto" })]);
    const h = render(everything._renderMedsPanel()).html;
    assert.doesNotMatch(t(everything), /tomou todos|Rex pulou|em dia/);
    assert.doesNotMatch(h, /ready-who|meds-ready/);
    assert.match(t(everything), /Beto 0 de 1 21:00 Melatonina/);
    assert.match(t(everything), /2 de 3 tomados/, "the skipped one leaves the count");
    const upToDate = new App([took("Lecitina", 8), hasSkipped("Vitamina D", 10)]);
    assert.match(t(upToDate), /Tudo tomado/);
    const skipped = new App([hasSkipped("Lecitina", 8)]);
    assert.match(t(skipped), /Doses puladas/);
    skipped._medsDoneOpen = true;
    const hp = render(skipped._renderMedsPanel()).html;
    assert.match(hp, /<div class="meds-tomados">/);
  });

  it("the warning: one late dose with whose it is, or how many", () => {
    const single = new App([dose("Lecitina", 8, { state: "atrasado", late_min: 240 })]);
    assert.match(t(single), /Lecitina de Ana está atrasado/);
    const without = new App([dose("Lecitina", 8, { who: "", state: "atrasado", late_min: 30 })]);
    assert.doesNotMatch(t(without), / de  /);
    assert.match(t(without), /Lecitina está atrasado/);
    const twoOf = new App([dose("Lecitina", 8, { state: "atrasado", late_min: 240 }), dose("Vitamina D", 10, { state: "atrasado", late_min: 120 })]);
    assert.match(t(twoOf), /2 doses atrasadas: Lecitina, Vitamina D/);
  });

  it("Tomados (n) opens the list of what was taken below it and closes it; nothing taken any more: closed again", () => {
    const meds = [took("Lecitina", 8), dose("Melatonina", 21)];
    const app = new App(meds);
    assert.match(t(app), /Tomados \(1\)/);
    assert.doesNotMatch(t(app), /Lecitina/, "closed: only what is left");
    let button = render(app._renderMedsPanel()).html;
    assert.match(button, /aria-expanded="false"/);
    app._medsDoneOpen = true;
    assert.match(t(app), /Melatonina [^]*Tomados \(1\) [^]*Lecitina/, "what was taken comes below Tomados");
    assert.doesNotMatch(t(app), /Lecitina[^]*Tomados \(1\)/);
    button = render(app._renderMedsPanel()).html;
    assert.match(button, /aria-expanded="true"/);
    app._home.meds = [dose("Lecitina", 8), dose("Melatonina", 21)];
    app._renderMedsPanel();
    assert.equal(app._medsDoneOpen, false, "nothing taken: the next one taken starts closed");
    app._home.meds = [];
    assert.equal(app._renderMedsPanel(), nothing, "no medicine: no card");
  });
});
