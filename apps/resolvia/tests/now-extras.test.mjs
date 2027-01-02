// «Quanto tempo você tem?» e «Ainda vale?»: o que o servidor guarda por tarefa (per-task.js), o palpite da IA, as ferramentas e os dois cartões do
// Agora (now-extras.js). Tarefas inventadas.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { text, click, fire, labels, controls, hostOf, render } from "./_lit.mjs"; // antes da tela: o Lit pede um HTMLElement
import { html } from "../frontend/vendor/lit-all.min.js";
import { withAmount, dayOk, alreadyAsks, readTimes, cleanField, cleanItemTimes, withoutOverdue, durationInstructions, isTimeOk, staleOk, TIME_BATCH } from "../rootfs/app/services/per-task.js";
import { Store, normalize } from "../rootfs/app/data/store.js";
import { AI } from "../rootfs/app/ai/ai.js";
import { OnNowMixin, thisWeek, timeTxt } from "../frontend/src/screens/now-extras.js";
import { SuggestMixin } from "../frontend/src/screens/suggest.js";
import { PointsMixin } from "../frontend/src/screens/points.js";
import { RoomsMixin } from "../frontend/src/screens/rooms.js";
import { ExternalMixin } from "../frontend/src/components/external.js";
import { F } from "../frontend/src/helpers/util.js";
import { fakeLog, local, tmpDir } from "./_helpers.mjs";
import { taskKey } from "../rootfs/app/helpers/task-key.js";

const HOME = "todo.casa";
const NOW = local(2026, 11, 4, 10); // uma quarta-feira
const DAY = 86400000;

describe("o que se guarda por tarefa", () => {
  it("o tempo: minutos inteiros, de 1 a 600; o dia: um que existe", () => {
    assert.deepEqual([isTimeOk(20), isTimeOk("45"), isTimeOk({ m: 10, ia: true }), isTimeOk({ m: 10, ia: 1 })], [{ m: 20 }, { m: 45 }, { m: 10, ia: true }, { m: 10 }]);
    for (const x of [0, -5, 601, 2.5, "x", null, undefined, {}]) assert.equal(isTimeOk(x), null, String(x));
    assert.deepEqual([dayOk("2026-11-04"), dayOk("2026-02-30"), dayOk("ontem"), dayOk(5)], ["2026-11-04", null, null, null]);
  });

  it("do arquivo, só listas e valores que servem", () => {
    assert.deepEqual(cleanField("tempos", { [HOME]: { varrer: { m: 20 }, x: { m: 0 }, "": { m: 5 } }, "light.sala": { a: { m: 5 } }, "todo.b": { a: 9999 }, "todo.c": 3 }), { [HOME]: { varrer: { m: 20 } } });
    for (const x of [null, [], "a"]) assert.deepEqual(cleanField("depois", x), {});
    assert.deepEqual(normalize({ tempos: { [HOME]: { a: 5 } }, depois: { [HOME]: { a: "2026-11-01", b: "x" } } }).depois, { [HOME]: { a: "2026-11-01" } });
  });

  it("põe, troca, tira e leva com o nome novo", () => {
    let m = withAmount("tempos", undefined, HOME, "varrer", 20);
    m = withAmount("tempos", m, HOME, "varrer a sala", { m: 15 }, "varrer");
    assert.deepEqual(m, { [HOME]: { "varrer a sala": { m: 15 } } });
    assert.deepEqual(withAmount("tempos", m, HOME, "varrer a sala", null), {});
    assert.throws(() => withAmount("tempos", m, "light.sala", "a", 5));
    assert.throws(() => withAmount("tempos", m, HOME, "", 5));
  });

  it("a que ficou para depois volta a ser perguntada em 90 dias, e aí sai do arquivo", () => {
    assert.deepEqual([alreadyAsks(null, "2026-11-04"), alreadyAsks("2026-11-04", "2026-11-04"), alreadyAsks("2026-08-07", "2026-11-04"), alreadyAsks("2026-08-06", "2026-11-04")], [true, false, false, true]);
    assert.deepEqual(withoutOverdue({ [HOME]: { a: "2026-08-06", b: "2026-11-01" }, "todo.b": { c: "2025-01-01" } }, "2026-11-04"), { [HOME]: { b: "2026-11-01" } });
  });

  it("na loja: várias de uma vez, apagadas com a tarefa, levadas com a lista e zeradas no Começar do zero", () => {
    const s = new Store(tmpDir("resolvia-tempos-"), fakeLog());
    s.putInTasks("tempos", [{ entity_id: HOME, summary: "Varrer", valor: 20 }, { entity_id: HOME, summary: "Lavar", valor: { m: 40, ia: true } }]);
    const today = new Date();
    const day = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
    s.putInTasks("depois", [{ entity_id: HOME, summary: "Varrer", valor: day }, { entity_id: HOME, summary: "Lavar", valor: "2020-01-01" }]);
    assert.deepEqual(s.data.depois, { [HOME]: { varrer: day } });
    assert.deepEqual([s.ofTask("tempos", HOME, "VARRER"), s.ofTask("tempos", "todo.b", "x")], [{ m: 20 }, null]);
    assert.throws(() => s.putInTasks("points", []), /Unknown field/);
    s.renameLists({ [HOME]: "todo.lar" });
    assert.equal(s.ofTask("tempos", "todo.lar", "Lavar").m, 40);
    s.forgetTask("todo.lar", "varrer");
    assert.deepEqual([s.data.tempos, s.data.depois], [{ "todo.lar": { lavar: { m: 40, ia: true } } }, {}]);
    s.erase();
    assert.deepEqual([s.data.tempos, s.data.depois], [{}, {}]);
  });

  it("os limites: 29 de fevereiro só no ano que o tem, de 1 a 600 minutos, e parada depois de 2 a 3650 dias", () => {
    assert.deepEqual(["2028-02-29", "2027-02-29", "2027-12-31", "2027-04-31", "2027-13-01"].map(dayOk), ["2028-02-29", null, "2027-12-31", null, null]);
    assert.deepEqual([1, 600, 0, 601].map((m) => isTimeOk(m)), [{ m: 1 }, { m: 600 }, null, null]);
    assert.deepEqual([2, 3650, 1, 3651].map(staleOk), [2, 3650, null, null]);
  });

  it("a última vez de cada pessoa: só dias que existem", () => {
    const s = new Store(tmpDir("resolvia-rever-"), fakeLog());
    s.setAppPrefs({ rever_em: { "u-ana": "2026-11-04", "u-beto": "ontem" } });
    assert.deepEqual(s.prefs.app.rever_em, { "u-ana": "2026-11-04" });
    assert.throws(() => s.setAppPrefs({ rever_em: ["2026-11-04"] }));
    s.setAppPrefs({ rever_em: { "u-beto": "x" } });
    assert.equal(s.prefs.app.rever_em, undefined);
  });
});

describe("o palpite da IA", () => {
  it("o que vai: um por linha, sem repetir, até o limite", () => {
    const items = cleanItemTimes([{ key: `${HOME}|Varrer`, lista: "Casa", texto: "Varrer | a\nsala" }, { key: `${HOME}|Varrer`, texto: "de novo" }, { key: "", texto: "x" }, { texto: "x" }, null]);
    assert.deepEqual(items, [{ key: `${HOME}|Varrer`, lista: "Casa", texto: "Varrer a sala" }]);
    assert.equal(cleanItemTimes(Array.from({ length: 200 }, (_, i) => ({ key: `a${i}`, texto: "t" }))).length, TIME_BATCH);
    assert.deepEqual(cleanItemTimes("x"), []);
    const asked = durationInstructions([...items, { lista: "Casa", texto: "Lavar o quintal" }]).split("\n").filter((l) => l.includes(" | Casa | "));
    assert.deepEqual(asked, ["1 | Casa | Varrer a sala", "2 | Casa | Lavar o quintal"], "a resposta vem pelo número: o da primeira é o 1");
  });

  it("o que volta: número e minutos; o resto fica de fora", () => {
    assert.deepEqual([...readTimes({ items: ["1 | 20", "2 | 30 min", "2 | 5", "9 | 10", "3 | muito", "4 | 9999", null] }, 4)], [[1, 20], [2, 30]]);
    assert.deepEqual([...readTimes("1: 15\n2) 45", 2)], [[1, 15], [2, 45]]);
    assert.equal(readTimes(null, 3).size, 0);
  });

  const ia = (response) => {
    const requests = [];
    const usages = [];
    const ha = {
      ready: true,
      states: new Map([["ai_task.claude", { entity_id: "ai_task.claude", state: "unknown", attributes: { friendly_name: "Claude", supported_features: 1 } }]]),
      on() {},
      send: async (m) => {
        if (m.type === "get_states") return [{ entity_id: "ai_task.claude", state: "unknown", attributes: { friendly_name: "Claude", supported_features: 1 } }];
        if (m.type !== "call_service") return {};
        requests.push(m.service_data);
        return { response: { data: response() } };
      },
    };
    return { pedidos: requests, usos: usages, ha, ai: new AI({ ha, log: fakeLog(), mediaDir: tmpDir("resolvia-media-"), selected: () => "", usage: { record: (u) => usages.push(u) } }) };
  };
  const items = [{ key: `${HOME}|Varrer`, lista: "Casa", texto: "Varrer" }, { key: `${HOME}|Lavar`, lista: "Casa", texto: "Lavar" }];

  it("um pedido só, com o nome dele no Uso da IA", async () => {
    const t = ia(() => ({ items: ["2 | 40", "1 | 20"] }));
    assert.deepEqual(await t.ai.tempos(items), [{ key: `${HOME}|Lavar`, m: 40 }, { key: `${HOME}|Varrer`, m: 20 }]);
    assert.equal(t.pedidos.length, 1);
    assert.equal(t.pedidos[0].task_name, "ResolvIA: Quanto tempo leva cada tarefa");
    assert.deepEqual(t.usos.map((u) => [u.kind, u.result]), [["tempo", "ok"]]);
  });

  it("a resposta que não serve e o Home Assistant fora são ditos", async () => {
    const t = ia(() => ({ items: ["não sei"] }));
    await assert.rejects(t.ai.tempos(items), /não conseguiu dizer o tempo/);
    assert.equal(t.usos.at(-1).result, "formato");
    t.ha.ready = false;
    await assert.rejects(t.ai.tempos(items));
  });
});

// ------------------------------------------------------------ a tela

const RW = F.CREATE | F.UPDATE | F.DELETE | F.DUE_DATE;
const ago = (d) => NOW.getTime() - d * DAY;
class Base extends hostOf(PointsMixin, RoomsMixin, ExternalMixin) {}
const Screen = OnNowMixin(SuggestMixin(Base));
function screen({ itens: items, app = { tempo_on: true, rever_on: true }, ia = false, features = RW, idades: ages = {} } = {}) {
  const t = new Screen(null);
  const didSend = [];
  const itemList = { id: HOME, name: "Casa", features, canDue: true, items: (items || [{ summary: "Varrer a sala" }, { summary: "Lavar o carro" }]).map((i, k) => ({ uid: `u${k}`, status: "needs_action", ...i })) };
  Object.assign(t, {
    lista: itemList,
    mandou: didSend,
    toasts: [],
    _prefs: { app: structuredClone(app) },
    _ages: { [HOME]: Object.fromEntries(itemList.items.map((i, k) => [i.uid, ago(ages[k] ?? 40 + k)])) },
    _sheet: null,
    _form: null,
    regras: {},
    _app: (k, d) => t._prefs.app[k] ?? d,
    _saveAppPrefs: async (m) => {
      for (const [k, v] of Object.entries(m)) if (v == null) delete t._prefs.app[k];
        else t._prefs.app[k] = v;
      return true;
    },
    _visible: () => [itemList],
    _list: () => itemList,
    _ruleFor: (l, i) => t.regras[i.uid] || null,
    _mirrored: (l, uid) => (uid === t.espelhada ? { tipo: "rotina" } : null),
    _aiOn: () => ia,
    _aiInfo: () => ({ ready: true }),
    _dueOn: () => !t.semPrazos,
    _canSnooze: () => !t.semPrazos,
    _haptic() {},
    _showToast: (x, action) => t.toasts.push({ x, acao: action }),
    _openSheet: (s, f) => ((t._sheet = s), (t._form = f)),
    _requestClose: () => ((t._sheet = null), (t._form = null)),
    _setForm: (m) => (t._form = { ...t._form, ...m }),
    _secHead: (i, x) => html`<h2>${x}</h2>`,
    _renderItem: (l, i, o) => html`<div class="it">${i.summary} (${o.why})</div>`,
    _putDueDate: async (l, key, newItem) => ((itemList.items.find((i) => i.uid === key).due = newItem.date || undefined), !t.recusa),
    _deletes: async (l, [i]) => {
      if (t.recusa) return [];
      itemList.items = itemList.items.filter((x) => x !== i);
      return [{ points: 5 }];
    },
    _givesBack: async ({ item }) => (itemList.items.unshift(item), true),
    hass: {
      user: { id: "u-ana", name: "Ana" },
      resolvia: {},
      callWS: async (m) => {
        didSend.push(m);
        if (t.cai) throw t.cai;
        if (m.type === "resolvia/tarefa/set") for (const i of m.itens) t._daTarefa = { ...t._daTarefa, [m.campo]: withAmount(m.campo, (t._daTarefa || {})[m.campo], i.entity_id, taskKey(i.summary), i.valor, i.previous_summary && taskKey(i.previous_summary)) };
        if (m.type === "resolvia/tarefa/tempos_ia") return { tempos: { [HOME]: Object.fromEntries(m.itens.map((i, k) => [taskKey(i.texto), { m: k ? 90 : 10, ia: true }])) }, depois: {} };
        return t._daTarefa || {};
      },
    },
  });
  t._daTarefa = {};
  return t;
}
const pause = () => new Promise((r) => setImmediate(r));

describe("Quanto tempo você tem?", () => {
  beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
  afterEach(() => mock.timers.reset());

  it("desligado, nem o cartão nem o campo; as chaves em Opções", () => {
    const t = screen({ app: {} });
    assert.equal(text(t._renderLittleWhile()), "");
    assert.equal(text(t._renderTimeField({})), "");
    const sw = (on, name, ev) => html`<input aria-label=${name} .checked=${on} @change=${ev} />`;
    const v = t._renderNoAgoraOption(sw);
    assert.doesNotMatch(text(v), /palpite/);
    fire(v, "Tenho um tempinho", "change", { target: { checked: true } });
    fire(v, "Rever as paradas", "change", { target: { checked: true } });
    assert.deepEqual(t._prefs.app, { tempo_on: true, rever_on: true });
    t._aiOn = () => true;
    assert.match(text(t._renderNoAgoraOption(sw)), /A IA dá um palpite/);
    fire(t._renderNoAgoraOption(sw), "Tenho um tempinho", "change", { target: { checked: false } });
    fire(t._renderNoAgoraOption(sw), "Rever as paradas", "change", { target: { checked: false } });
    assert.deepEqual(t._prefs.app, {});
  });

  it("Parada depois de: 30 dias de início, os botões e o Outro; muda o cartão e o que se rever", () => {
    const t = screen({ itens: [{ summary: "Varrer" }, { summary: "Lavar" }], idades: { 0: 20, 1: 70 } });
    const sw = () => html``;
    const card = () => t._renderNoAgoraOption(sw);
    assert.match(text(card()), /Parada depois de\s*15 dias\s*30 dias\s*60 dias\s*90 dias\s*Outro/);
    assert.match(text(t._renderReview()), /1 tarefa está parada há mais de 30 dias\./);
    click(card(), "15 dias");
    assert.deepEqual([t._prefs.app.paradas_dias, t._stops().length], [15, 2]);
    assert.match(text(t._renderReview()), /2 tarefas estão paradas há mais de 15 dias\./);
    click(card(), "Outro");
    fire(card(), "Quantos dias na lista", "change", { target: { value: "120" } });
    assert.deepEqual([t._prefs.app.paradas_dias, t._stops().length, text(t._renderReview())], [120, 0, ""]);
    fire(card(), "Quantos dias na lista", "change", { target: { value: "" } });
    assert.equal("paradas_dias" in t._prefs.app, false, "vazio volta ao de início, que não fica guardado");
    assert.match(render(card()).html, /Quantos dias na lista/, "o campo continua à vista");
    click(card(), "30 dias");
    assert.doesNotMatch(render(card()).html, /Quantos dias na lista/);
  });

  it("sem a IA, só o que tem o tempo dito; outro toque fecha", async () => {
    const t = screen();
    click(t._renderLittleWhile(), "20 min");
    await pause();
    assert.equal(t.mandou.length, 0, "sem a IA, nenhum pedido");
    assert.match(text(t._renderLittleWhile()), /Nenhuma tarefa diz quanto tempo leva/);
    t._daTarefa = { tempos: { [HOME]: { "varrer a sala": { m: 15 }, "lavar o carro": { m: 60 } } } };
    assert.match(text(t._renderLittleWhile()), /Varrer a sala \(15.min\)/);
    assert.doesNotMatch(text(t._renderLittleWhile()), /Lavar/);
    click(t._renderLittleWhile(), "10 min");
    assert.match(text(t._renderLittleWhile()), /Nada cabe em 10.min\./);
    click(t._renderLittleWhile(), "10 min");
    assert.doesNotMatch(text(t._renderLittleWhile()), /Nada cabe/);
  });

  it("o palpite da IA some com ela desligada, no cartão e no campo, e volta com ela", () => {
    const t = screen();
    t._daTarefa = { tempos: { [HOME]: { "varrer a sala": { m: 15, ia: true } } } };
    assert.equal(t._timeRaw(HOME, "Varrer a sala"), null);
    click(t._renderLittleWhile(), "20 min");
    assert.match(text(t._renderLittleWhile()), /Nenhuma tarefa diz quanto tempo leva/);
    t._aiOn = () => true;
    assert.deepEqual(t._timeRaw(HOME, "Varrer a sala"), { m: 15, ia: true });
    assert.match(text(t._renderLittleWhile()), /Varrer a sala \(Cerca de 15.min\)/);
  });

  it("com a IA, o palpite de uma vez; o serviço de fora não entra", async () => {
    const t = screen({ ia: true, itens: [{ summary: "Varrer a sala" }, { summary: "Lavar o carro" }, { summary: "Podar a árvore" }] });
    t._ext = { [HOME]: { "podar a arvore": "Beto Jardins" } };
    click(t._renderLittleWhile(), "20 min");
    assert.match(text(t._renderLittleWhile()), /Vendo quanto tempo leva cada uma/);
    t._guessTimes(); // já está pensando: não pede de novo
    await pause();
    assert.equal(t.mandou.length, 1);
    assert.deepEqual(t.mandou[0].itens.map((i) => i.texto).sort(), ["Lavar o carro", "Varrer a sala"]);
    assert.match(text(t._renderLittleWhile()), /\(Cerca de 10.min\)/);
    await t._guessTimes();
    assert.equal(t.mandou.length, 1, "todas têm tempo: nenhum pedido");
  });

  it("o erro da IA fica escrito", async () => {
    const t = screen({ ia: true });
    t.cai = Object.assign(new Error("A IA está sem limite."), { code: "limite" });
    click(t._renderLittleWhile(), "1 hora");
    await pause();
    assert.match(render(t._renderLittleWhile()).html, /ai-note err/);
  });

  it("Outro: os minutos escritos; mais de três, Mostrar outras", async () => {
    const items = Array.from({ length: 5 }, (_, k) => ({ summary: `Tarefa ${k}` }));
    const t = screen({ itens: items });
    t._daTarefa = { tempos: { [HOME]: Object.fromEntries(items.map((i) => [taskKey(i.summary), { m: 25 }])) } };
    click(t._renderLittleWhile(), "Outro");
    fire(t._renderLittleWhile(), "Quantos minutos você tem", "input", { target: { value: "30x" } });
    clearTimeout(t._tempinhoTimer);
    const theyFit = () => (text(t._renderLittleWhile()).match(/Tarefa \d/g) || []).length;
    assert.equal(theyFit(), 3);
    click(t._renderLittleWhile(), "Mostrar outras");
    assert.equal(theyFit(), 2);
    click(t._renderLittleWhile(), "Mostrar outras");
    assert.equal(theyFit(), 3, "volta para as primeiras");
    fire(t._renderLittleWhile(), "Quantos minutos você tem", "input", { target: { value: "" } });
    clearTimeout(t._tempinhoTimer);
    assert.equal(theyFit(), 0);
  });

  it("o campo da tarefa: os prontos, Outro e o palpite; salvar leva o nome novo", async () => {
    const t = screen();
    t._form = { tempo: { m: 20, ia: true } };
    assert.match(text(t._renderTimeField(t._form)), /Palpite da IA/);
    click(t._renderTimeField(t._form), "10 min");
    assert.deepEqual(t._form.tempo, { m: 10 });
    click(t._renderTimeField(t._form), "10 min");
    assert.equal(t._form.tempo, null);
    click(t._renderTimeField(t._form), "Outro");
    fire(t._renderTimeField(t._form), "Quantos minutos", "input", { target: { value: "75" } });
    assert.deepEqual(t._form.tempo, { m: 75 });
    assert.ok(controls(t._renderTimeField(t._form)).some((c) => c.text === "Outro" && c.attrs.includes('aria-pressed="true"')));
    click(t._renderTimeField(t._form), "Outro");
    assert.equal(t._form.tempo, null);
    await t._saveTaskTime(HOME, "Varrer", { tempo: { m: 5 }, tempoOrig: { m: 5 } });
    assert.equal(t.mandou.length, 0, "nada mudou");
    await t._saveTaskTime(HOME, "Varrer a casa", { tempo: { m: 5 }, tempoOrig: { m: 5 } }, "Varrer");
    assert.equal(t.mandou[0].itens[0].previous_summary, "Varrer");
    assert.deepEqual(t._timeRaw(HOME, "Varrer a casa"), { m: 5 });
  });

  it("os tempos por extenso", () => {
    assert.deepEqual([5, 60, 90, 120].map(timeTxt), ["5\u00a0min", "1\u00a0h", "1\u00a0h 30\u00a0min", "2\u00a0h"]);
  });

  it("lê do servidor; sem resposta, fica o de antes", async () => {
    const t = screen();
    t._daTarefa = { tempos: { [HOME]: { a: { m: 5 } } } };
    t.cai = new Error("caiu");
    await t._loadFromTask();
    assert.equal(t._timeRaw(HOME, "a").m, 5);
    assert.equal(await t._storesInTasks("tempos", [], "o tempo"), false);
    t.hass = { user: null };
    await t._loadFromTask();
    assert.equal(await t._storesInTasks("tempos", [], "o tempo"), false);
  });
});

describe("Ainda vale?", () => {
  beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
  afterEach(() => mock.timers.reset());

  it("só as paradas que dá para decidir aqui, da mais velha para a mais nova", () => {
    const t = screen({
      itens: [{ summary: "Nova" }, { summary: "Velha" }, { summary: "Mais velha" }, { summary: "Com prazo para a frente", due: "2026-12-01" }, { summary: "Atrasada", due: "2026-09-01" }, { summary: "Vence hoje", due: "2026-11-04" }, { summary: "Repete" }, { summary: "Do CronologIA" }, { summary: "Feita", status: "completed" }, { summary: "Ficou" }],
      // (a data de uma integração, numa lista que não aceita prazo, é «desde quando»: fora também)
      idades: { 0: 30, 1: 31, 2: 400, 4: 50 },
    });
    t.regras = { u6: { days: 7 } };
    t.espelhada = "u7";
    t._daTarefa = { depois: { [HOME]: { ficou: "2026-10-01" } } };
    assert.deepEqual(t._stops().map((r) => r.i.summary), ["Mais velha", "Atrasada", "Velha"]);
    t.lista.canDue = false;
    assert.deepEqual(t._stops().map((r) => r.i.summary), ["Mais velha", "Velha"]);
    t.lista.canDue = true;
    assert.match(text(t._renderReview()), /Ainda vale\? 3 tarefas estão paradas há mais de 30 dias\. Agora não Rever/);
  });

  it("Agora não: some por um mês, só para a pessoa; Desfazer volta", async () => {
    const t = screen({ itens: [{ summary: "Pintar o portão" }] });
    assert.match(text(t._renderReview()), /1 tarefa está parada/);
    click(t._renderReview(), "Agora não");
    await pause();
    assert.deepEqual(t._prefs.app.rever_em, { "u-ana": "2026-11-04" });
    assert.equal(text(t._renderReview()), "");
    t.hass.user = { id: "u-beto" };
    assert.notEqual(text(t._renderReview()), "");
    t.hass.user = { id: "u-ana" };
    await t.toasts[0].acao.run();
    assert.notEqual(text(t._renderReview()), "");
    t._prefs.app.rever_em = { "u-ana": "2026-10-05" };
    assert.notEqual(text(t._renderReview()), "", "um mês depois, pergunta de novo");
    t._prefs.app.rever_on = undefined;
    assert.equal(text(t._renderReview()), "");
  });

  it("uma por vez, as três respostas, a conta no fim e o Desfazer", async () => {
    const t = screen({ itens: [{ summary: "Arrumar o armário", description: "O da cozinha" }, { summary: "Vender a bicicleta" }, { summary: "Pintar o portão" }], idades: { 0: 90, 1: 80, 2: 70 } });
    click(t._renderReview(), "Rever");
    assert.equal(t._sheet, "rever");
    assert.match(text(t._renderReviewSheet()), /^Ainda vale\? 1 de 3 Arrumar o armário Casa · na lista há 3 meses O da cozinha Fazer nesta semana Com prazo até sábado, 07\/11\. Deixar para depois Pergunto de novo daqui a 3 meses\. Não preciso mais Sai da lista\.$/);
    click(t._renderReviewSheet(), /^Fazer nesta semana/);
    await pause();
    assert.equal(t.lista.items[0].due, "2026-11-07");
    assert.match(text(t._renderReviewSheet()), /2 de 3 Vender a bicicleta/);
    click(t._renderReviewSheet(), /^Não preciso mais/);
    await pause();
    assert.equal(t.lista.items.length, 2);
    await t.toasts.at(-1).acao.run();
    assert.match(text(t._renderReviewSheet()), /2 de 3 Vender a bicicleta/);
    click(t._renderReviewSheet(), /^Não preciso mais/);
    await pause();
    click(t._renderReviewSheet(), /^Deixar para depois/);
    await pause();
    assert.match(text(t._renderReviewSheet()), /Tudo revisto 1 para esta semana, 1 para depois, 1 fora da lista\. Pronto/);
    assert.deepEqual(t._prefs.app.rever_em, { "u-ana": "2026-11-04" }, "só no mês que vem");
    click(t._renderReviewSheet(), "Pronto");
    assert.equal(t._sheet, null);
    await t.toasts.at(-1).acao.run();
    assert.equal(t._prefs.app.rever_em, undefined, "o Desfazer de depois de fechar traz o cartão de volta");
    assert.match(text(t._renderReview()), /1 tarefa está parada/);
    // o Desfazer do prazo
    await t.toasts[0].acao.run();
    assert.equal(t.lista.items.find((i) => i.summary === "Arrumar o armário").due, undefined);
  });

  it("sem dar certo, a mesma tarefa continua; sem prazos ou sem apagar, sem esses botões", async () => {
    const t = screen({ itens: [{ summary: "Pintar o portão" }] });
    click(t._renderReview(), "Rever");
    t.recusa = true;
    click(t._renderReviewSheet(), /^Não preciso mais/);
    await pause();
    click(t._renderReviewSheet(), /^Fazer nesta semana/);
    await pause();
    t.cai = new Error("caiu");
    t.lista.items[0].due = undefined;
    click(t._renderReviewSheet(), /^Deixar para depois/);
    await pause();
    assert.match(text(t._renderReviewSheet()), /1 de 1 Pintar o portão/);
    t.semPrazos = true;
    t.lista.features = F.UPDATE;
    assert.deepEqual(labels(t._renderReviewSheet()).filter((x) => !/Fechar/.test(x)).map((x) => x.split(" ")[0]), ["Deixar"]);
  });

  it("numa lista que não recebe itens, apagar não tem Desfazer", async () => {
    const t = screen({ itens: [{ summary: "Pintar o portão" }], features: F.UPDATE | F.DELETE });
    click(t._renderReview(), "Rever");
    click(t._renderReviewSheet(), /^Não preciso mais/);
    await pause();
    assert.equal(t.toasts.at(-1).acao, null);
  });

  it("nesta semana: até o sábado; no sábado, até a sexta", () => {
    assert.deepEqual([local(2026, 11, 1, 9), local(2026, 11, 4, 9), local(2026, 11, 7, 9)].map(thisWeek), ["2026-11-07", "2026-11-07", "2026-11-13"]);
  });
});
