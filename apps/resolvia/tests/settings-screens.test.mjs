// Mais e Configurações na tela (screens/settings.js): o menu, as abas, as Listas, as Opções, o aviso do que vence hoje e as repetições. Casa inventada (Ana, Beto).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, controls, fakeHass, fire, hostOf, labels, text } from "./_lit.mjs";

const { html } = await import("../frontend/vendor/lit-all.min.js");
const { SettingsScreen } = await import("../frontend/src/screens/settings.js");
const { colorById } = await import("../frontend/src/helpers/util.js");

const ANA = { id: "person.ana", name: "Ana", me: true, phone: true }, BETO = { id: "person.beto", name: "Beto", phone: false };
const card = (name) => () => html`<div class="panel">${name}</div>`;

class Panel extends hostOf(SettingsScreen) {
  constructor(more = {}, answers = {}) {
    super(fakeHass(answers));
    this.went = [];
    Object.assign(this, { _L: [], _rules: [], _rulesOk: true, _dark: true, _alertPeople: [ANA, BETO], tab: "opcoes", typed: {}, asked: 0, tested: 0 }, more);
    for (const n of ["Rewards", "Rooms", "Sheets", "Correria", "Ai", "Sensors", "Voice"]) this[`_render${n}Panel`] = card(n);
    for (const n of ["AiMemory", "Usage"]) this[`_render${n}`] = card(n);
    this._renderDataPanel = card("Dados daqui");
    this._renderAppearanceTab = card("Tema e cor");
    this._renderAccess = card("Quem abre");
    this._renderShortcut = card("Atalho");
    this._renderNoAgoraOption = card("No Agora");
    this._renderExternalOption = card("Serviço externo");
    this._renderFoot = card("Versão");
    this._renderNewList = card("Nova lista");
    this._renderPageHead = (t, s) => html`<h1>${t}</h1>${s || ""}`;
    this._searchNothing = () => "";
    this._searchField = (k, label) => html`<input aria-label=${label} />`;
    this._foldAll = () => "";
    this._markTabs = () => {};
    this._moreRows = () => [["/graficos", "chart", "Gráficos", "Atrasados e pendentes."], ["/config", "gear", "Configurações", "Integrações, dados e opções."]];
    this._configTabs = () => [["integracoes", "Integrações", "plug"], ["dados", "Dados", "database"], ["aparencia", "Aparência", "palette"], ["opcoes", "Opções", "sliders"]];
  }
  _configTab = () => this.tab;
  _configPath = (k) => `/config/${k}`;
  _go = (...a) => this.went.push(a);
  _openFromMenu = (p) => this.went.push([p]);
  _openInHA = (p) => this.went.push(["ha", p]);
  _openCustomize = (l) => this.went.push(["personalizar", l.name]);
  _searching = (k) => !!this.typed[k];
  _matches = (k, ...names) => names.some((n) => n.toLowerCase().includes((this.typed[k] || "").toLowerCase()));
  _saveListPrefs = (id, p) => this.went.push([id, p]);
  _notesOn = () => !this._app("notes_off", false);
  _ownersOn = () => this._app("owners_on", false);
  _repeatOn = () => this._app("repeat_on", true);
  _loadAlertPeople = () => this.asked++;
  _testDueAlert = () => this.tested++;
  _personColor = () => "";
  _setRule = (...a) => this.went.push(a);
  _returnOf = () => "volta amanhã";
  _list = (id) => this._L.find((l) => l.id === id);
}
const LISTS = [{ id: "todo.mercado", name: "Mercado", group: "Alexa", color: colorById("azul"), icon: "list-checks" }, { id: "todo.obra", name: "Obra", color: colorById("verde"), hidden: true }];

describe("Mais", () => {
  it("cada linha abre a tela dela", () => {
    const p = new Panel(), v = p._renderMore();
    assert.match(text(v), /Mais Gráficos Atrasados e pendentes\. Configurações Integrações, dados e opções\. Versão/);
    click(v, /^Gráficos/);
    assert.deepEqual(p.went, [["/graficos"]]);
    assert.equal(text(p._renderMoreScreen("Listas", "2", "o corpo")), "Listas 2 o corpo");
  });
  it("o tema escolhido fica no aparelho", () => {
    const p = new Panel();
    p._setTheme("dark");
    assert.equal(p._theme, "dark");
  });
});

describe("Configurações", () => {
  it("uma aba por vez; a já aberta não põe outra entrada", () => {
    globalThis.history = { state: { rvUp: true } };
    const p = new Panel({ tab: "dados" }), v = p._renderConfig();
    assert.match(text(v), /Dados daqui/);
    assert.doesNotMatch(text(v), /Tema e cor|Rewards/);
    click(v, "Dados");
    assert.deepEqual(p.went, []);
    click(v, "Aparência");
    assert.deepEqual(p.went, [["/config/aparencia", true, { rvUp: true }]]);
    p.tab = "integracoes";
    assert.match(text(p._renderConfig()), /Rewards Rooms Sheets Correria Ai/);
  });
  it("com algo escrito no Procurar, os cartões de todas as abas, sem as abas", () => {
    const t = text(new Panel({ typed: { config: "tema" } })._renderConfig());
    for (const x of ["Rewards", "Dados daqui", "Tema e cor", "Prazos"]) assert.ok(t.includes(x), x);
    assert.doesNotMatch(t, /Integrações/);
  });
});

describe("Mais › Listas", () => {
  it("as ativas e, embaixo, as inativas; tocar abre o Personalizar, e a chave mostra ou esconde", () => {
    const p = new Panel({ _L: LISTS }), v = p._renderListsTab();
    assert.match(text(v), /Ativas 1.*Mercado Alexa.*Inativas 1.*Obra/);
    fire(v, "Mostrar Mercado", "change", { target: { checked: false } });
    fire(v, "Mostrar Obra", "change", { target: { checked: true } });
    click(v, "Personalizar Obra");
    assert.deepEqual(p.went, [["todo.mercado", { hidden: true }], ["todo.obra", { hidden: null }], ["personalizar", "Obra"]]);
  });
  it("sem nenhuma, oferece criar; só com inativas, diz que nenhuma está ativa", () => {
    assert.match(text(new Panel()._renderListsTab()), /Nenhuma lista encontrada\. Nova lista/);
    assert.match(text(new Panel({ _L: [LISTS[1]] })._renderListsTab()), /Nenhuma lista ativa\./);
  });
  it("a busca filtra pelo nome e pelo grupo", () => {
    const t = text(new Panel({ _L: LISTS, typed: { listas: "alexa" } })._renderListsTab());
    assert.match(t, /Mercado/);
    assert.doesNotMatch(t, /Obra|Inativas/);
  });
});

describe("Opções", () => {
  it("cada chave grava a sua", () => {
    const p = new Panel(), v = p._renderOptionsTab(), turn = (name, checked) => fire(v, name, "change", { target: { checked } });
    turn("Controlar prazos", false);
    turn("De onde vem", false);
    turn("Mostrar os concluídos", true);
    turn("Observações", false);
    turn("De quem é", true);
    turn("Repetir tarefas", false);
    assert.deepEqual(p.prefs, [{ due_off: true }, { group_by_device: false }, { show_done: true }, { notes_off: true }, { owners_on: true }, { repeat_on: false }]);
    assert.doesNotMatch(text(p._renderOptionsTab()), /Avisar o que vence hoje/, "sem os prazos, o aviso some");
  });
});

describe("Avisar o que vence hoje", () => {
  const on = (more = {}, prefs = {}) => { const p = new Panel(more); p._app_ = { due_alert: true, ...prefs }; return p; };
  it("desligado, só a chave; ligado, o horário, os dias e as pessoas", () => {
    const p = new Panel(), v = p._renderOptionsTab();
    assert.doesNotMatch(text(v), /Horário/);
    fire(v, "Avisar o que vence hoje", "change", { target: { checked: true } });
    const t = text(p._renderOptionsTab());
    assert.match(t, /Horário.*Quando avisar.*Quem recebe .*Ana.*Beto.*Sem celular para Beto/);
    assert.equal(p._app("due_alert"), true);
  });
  it("o horário e o teste no celular", () => {
    const p = on(), v = p._renderOptionsTab();
    fire(v, "Horário do aviso", "change", { target: { value: "07:30" } });
    fire(v, "Horário do aviso", "change", { target: { value: "" } });
    click(v, "Testar no meu celular");
    assert.deepEqual([p.prefs, p.tested], [[{ due_alert_time: "07:30" }], 1]);
  });
  it("na véspera, três dias antes e outro número", () => {
    const p = on();
    click(p._renderOptionsTab(), "Na véspera");
    assert.match(text(p._renderOptionsTab()), /o que vence hoje e o que vence amanhã\./);
    click(p._renderOptionsTab(), "Outro");
    assert.match(text(p._renderOptionsTab()), /dia antes/);
    fire(p._renderOptionsTab(), "Quantos dias antes", "change", { target: { value: "10" } });
    assert.match(text(p._renderOptionsTab()), /o que vence em 10 dias\./);
    click(p._renderOptionsTab(), "No dia");
    assert.deepEqual(p.prefs, [{ due_alert_days: 1 }, { due_alert_days: 10 }, { due_alert_days: null }]);
  });
  it("as pessoas: procurando, sem resposta e sem ninguém", () => {
    const p = on({ _alertPeople: undefined });
    assert.match(text(p._renderOptionsTab()), /Procurando as pessoas da casa…/);
    assert.equal(p.asked, 1);
    p._alertPeople = null;
    const v = p._renderOptionsTab();
    assert.match(text(v), /Não consegui ver as pessoas da casa\./);
    click(v, "Tentar de novo");
    assert.equal(p._alertPeople, undefined);
    p._alertPeople = [];
    assert.match(text(p._renderOptionsTab()), /Nenhuma pessoa (da casa no Home Assistant|cadastrada no site)\./);
  });
  it("sem o próprio celular, o teste fica desligado e a tela diz por quê", () => {
    const v = on({ _alertPeople: [{ ...ANA, phone: false }] })._renderOptionsTab();
    const test = controls(v).find((c) => c.text === "Testar no meu celular");
    assert.match(test.attrs, /disabled/);
    assert.match(text(v), /Testar no meu celular \S+/);
  });
  it("só quem foi escolhido recebe", () => {
    const p = on({}, { due_alert_people: ["person.beto"] });
    assert.deepEqual(p._alertChosen(), ["person.beto"]);
    assert.equal(on()._alertChosen(), null);
    assert.match(text(p._renderOptionsTab()), /Sem celular para Beto/);
  });
});

describe("Repetição", () => {
  const RULES = [{ entity_id: "todo.mercado", uid: "1", summary: "Comprar gás", days: 30 }, { entity_id: "todo.mercado", uid: "2", match: "Trocar o filtro", days: 90, reopen_at: "2026-12-31" }];
  it("cada uma abre a lista dela, e o X pergunta antes de parar de repetir", async () => {
    const p = new Panel({ _L: LISTS, _rules: RULES }), v = p._renderRulesPanels();
    assert.match(text(v), /Tarefas que se repetem 2.*Comprar gás Mercado.*Trocar o filtro Mercado .* volta amanhã/);
    click(v, /^Comprar gás/);
    controls(v).filter((c) => c.aria === "Parar de repetir")[0].on.click();
    assert.deepEqual([p.sheets, p._form.title, p._form.label, p.went.length], [["confirm"], "Parar de repetir?", "Parar de repetir", 1], "nada mudou ainda");
    assert.equal(p._form.text, "“Comprar gás” continua em Mercado, mas não volta mais sozinha depois de concluída.");
    await p._form.run();
    assert.deepEqual(p.went, [["/lista/todo.mercado"], ["todo.mercado", { uid: "1", summary: "Comprar gás", days: null }]]);
  });
  it("sem nenhuma, diz onde escolher; desligada e vazia, só a chave", () => {
    const p = new Panel();
    assert.match(text(p._renderRulesPanels()), /Nenhuma tarefa se repete\. Abra uma tarefa e escolha em Repete\./);
    p._app_ = { repeat_on: false };
    assert.doesNotMatch(text(p._renderRulesPanels()), /Nenhuma tarefa/);
    assert.equal(text(new Panel({ _rulesOk: false })._renderRulesPanels()), "");
  });
  it("pausadas, dá para apagar todas, com a pergunta antes", async () => {
    const make = (answer) => { const p = new Panel({ _L: LISTS, _rules: RULES }, { "resolvia/recurring/clear": answer }); p._app_ = { repeat_on: false }; return p; };
    const p = make({});
    assert.match(text(p._renderRulesPanels()), /Pausadas: voltam a repetir.*· pausada/);
    assert.ok(labels(p._renderRulesPanels()).includes("Apagar 2 repetições"));
    click(p._renderRulesPanels(), "Apagar 2 repetições");
    assert.deepEqual([p.sheets, p._form.title], [["confirm"], "Apagar as repetições?"]);
    await p._form.run();
    assert.deepEqual([p.hass.calls.map((c) => c.type), p.toasts], [["resolvia/recurring/clear"], ["2 repetições apagadas"]]);
    const fails = make(new Error("O servidor caiu."));
    click(fails._renderRulesPanels(), "Apagar 2 repetições");
    await fails._form.run();
    assert.match(fails.toasts[0], /^Não consegui apagar as repetições\./);
  });
});
