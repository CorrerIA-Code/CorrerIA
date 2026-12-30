// frontend/src/screens/score/rewards.js, 1.240.0: a Mesada pelos pontos na tela: a chave e os valores de cada pessoa em Configurações ›
// Opções › Placar, o cartão Mesada de Recompensas e o que falta no Placar da Tela cheia. Pessoas e valores inventados.
import { at } from "../helpers.mjs";
import "../_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { nothing } from "../../frontend/vendor/lit-all.min.js";
import { text, render, fire, fakeApi, hostOf } from "../_lit.mjs";
import { CarMixin } from "../../frontend/src/screens/family/car-ui.js";
import { HowMixin } from "../../frontend/src/screens/routines/how-to-ui.js";
import { ModelsMixin } from "../../frontend/src/screens/routines/models.js";
import { TasksMixin } from "../../frontend/src/screens/routines/tasks.js";
import { RewardsMixin } from "../../frontend/src/screens/score/rewards.js";
import { SearchMixin } from "../../frontend/src/shared/search.js";

const SCORE = (over = {}) => ({
  enabled: true, period: "semana", manual: false, notify: true, anchor: "2026-11-16", participants: ["Ana", "Davi"], leader: "Ana",
  current: { key: "2026-11-16", label: "16 a 22/11", start: "2026-11-16", end: "2026-11-23", reward: "", prizes: {} },
  next: { key: "2026-11-23", label: "23 a 29/11", start: "2026-11-23", end: "2026-11-30", reward: "", prizes: {} },
  rows: [{ name: "Ana", points: 40, count: 4, demerits: 0 }, { name: "Davi", points: 25, count: 3, demerits: 0 }], entries: [], log: [], log_count: 0, history: [], ...over,
});
const WITH = { ligado: true, contas: [], cofrinhos: [] };
class App extends hostOf(SearchMixin, ModelsMixin, TasksMixin, RewardsMixin, CarMixin, HowMixin) {
  constructor({ score = SCORE(), gerencia = WITH, app = { gerencia_on: true }, full = false } = {}) {
    super(fakeApi());
    this._home = { meds: [], routines: [], bills: [], maint: [], checks: {}, people: [], caregivers: [], gerencia, catalog: [], todos: { lists: [], items: [] }, score };
    this._app_ = app;
    this._now = at(2026, 11, 18, 19).getTime();
    this._dark = false;
    this.full = full;
    this.salvos = [];
  }
  _app(k, d) {
    return k in this._app_ ? this._app_[k] : d;
  }
  _fullOn() {
    return this.full;
  }
  _money(v) {
    return `R$ ${v.toFixed(2).replace(".", ",")}`;
  }
  _saveAppPrefs(p) {
    this.salvos.push(p);
  }
}
const ALLOWANCE = { on: true, pessoas: { Davi: { fixo: 5, ponto: 0.5 } } };
const DAVI = { nome: "Davi", valor: 17.5, saldo: 33.2, quer: "Patins", custa: 180, falta: 146.8 };

describe("Placar › Mesada pelos pontos", () => {
  it("sem o GerencIA, ou com um de antes, a chave diz o que falta", () => {
    const without = new App({ gerencia: { ligado: false, contas: [] } });
    assert.match(text(without._renderAllowanceOption(without._score())), /^Mesada pelos pontos Ligue antes o GerencIA em Integrações\.$/);
    assert.match(render(without._renderAllowanceOption(without._score())).html, /disabled/);
    const stale = new App({ gerencia: { ligado: true, contas: [] } });
    assert.match(text(stale._renderAllowanceOption(stale._score())), /Atualize o GerencIA para usar\.$/);
  });
  it("ligar, dizer os valores e desligar sem perder os valores", () => {
    const a = new App();
    const v = a._renderAllowanceOption(a._score());
    assert.equal(text(v), "Mesada pelos pontos Quando o placar fecha, o valor vai para o cofrinho no GerencIA.");
    fire(v, "Mesada pelos pontos", "change", { target: { checked: true } });
    assert.deepEqual(a.salvos.at(-1).score.mesada, { on: true, pessoas: {} });
    const b = new App({ score: SCORE({ mesada: ALLOWANCE }) });
    const w = b._renderAllowanceOption(b._score());
    assert.match(text(w), /Ana Por semana R\$ Por ponto R\$ .*Davi Por semana R\$ Por ponto R\$/);
    fire(w, "Por ponto, Ana", "change", { target: { value: "0,25" } });
    assert.deepEqual(b.salvos.at(-1).score.mesada, { on: true, pessoas: { Davi: { fixo: 5, ponto: 0.5 }, Ana: { fixo: 0, ponto: 0.25 } } });
    fire(w, "Por semana, Davi", "change", { target: { value: "" } });
    assert.deepEqual(b.salvos.at(-1).score.mesada.pessoas.Davi, { fixo: 0, ponto: 0.5 });
    const before = b.salvos.length;
    fire(w, "Por semana, Davi", "change", { target: { value: "5,00" } });
    assert.equal(b.salvos.length, before, "o mesmo valor não grava de novo");
    fire(w, "Mesada pelos pontos", "change", { target: { checked: false } });
    assert.deepEqual(b.salvos.at(-1).score.mesada, { on: false, pessoas: ALLOWANCE.pessoas });
    b._scorePrefs({ notify: false });
    assert.deepEqual(b.salvos.at(-1).score.mesada, ALLOWANCE, "mudar outra coisa guarda a mesada");
  });
});

describe("Recompensas › Mesada e o Placar da Tela cheia", () => {
  it("quanto já dá, o cofrinho e o que falta", () => {
    const a = new App();
    assert.equal(a._renderAllowance(a._score()), nothing);
    const v = a._renderAllowance(SCORE({ mesada_agora: [DAVI, { nome: "Ana", valor: 0 }, { nome: "Beto", valor: 1, saldo: 50, quer: "Livro", custa: 40, falta: 0 }] }));
    assert.equal(text(v), "Mesada desta semana D Davi No cofrinho: R$ 33,20 Faltam R$ 146,80 para Patins R$ 17,50 A Ana R$ 0,00 B Beto No cofrinho: R$ 50,00 Já dá para Livro R$ 1,00");
    assert.match(render(v).html, /width:18\.4%[\s\S]*width:100\.0%/);
  });
  it("na Tela cheia, só quem quer comprar alguma coisa; no compacto, nada", () => {
    const a = new App({ full: true, score: SCORE({ mesada_agora: [DAVI, { nome: "Ana", valor: 0 }] }) });
    assert.match(text(a._renderScoreboardNow()), /D Faltam R\$ 146,80 para Patins$/);
    assert.doesNotMatch(text(a._renderScoreboardNow(nothing, true)), /Patins/);
    a._withVisit = () => true; // Com visita em casa, sem os valores
    assert.doesNotMatch(text(a._renderScoreboardNow()), /R\$|Patins/);
    assert.equal(a._allowanceTargets(SCORE({ mesada_agora: [{ nome: "Ana", valor: 3 }] })), nothing);
  });
});
