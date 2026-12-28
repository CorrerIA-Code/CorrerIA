// «Quanto tempo você tem?» e «Ainda vale?»: o que o servidor guarda por tarefa (por-tarefa.js), o palpite da IA, as ferramentas e os dois cartões do
// Agora (no-agora.js). Tarefas inventadas.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { text, click, fire, labels, controls, hostOf, render } from "./_lit.mjs"; // antes da tela: o Lit pede um HTMLElement
import { html } from "../frontend/vendor/lit-all.min.js";
import { comValor, diaOk, jaPergunta, leTempos, limpaCampo, limpaTempoItens, semVencidas, tempoInstrucoes, tempoOk, TEMPO_LOTE } from "../rootfs/app/services/por-tarefa.js";
import { Store, normalize } from "../rootfs/app/data/store.js";
import { AI } from "../rootfs/app/ai/ai.js";
import { NoAgoraMixin, nestaSemana, tempoTxt } from "../frontend/src/screens/no-agora.js";
import { SuggestMixin } from "../frontend/src/screens/suggest.js";
import { PointsMixin } from "../frontend/src/screens/points.js";
import { RoomsMixin } from "../frontend/src/screens/rooms.js";
import { ExternalMixin } from "../frontend/src/components/external.js";
import { F, taskKey } from "../frontend/src/helpers/util.js";
import { fakeLog, local, tmpDir } from "./_helpers.mjs";

const CASA = "todo.casa";
const NOW = local(2026, 11, 4, 10); // uma quarta-feira
const DAY = 86400000;

describe("o que se guarda por tarefa", () => {
  it("o tempo: minutos inteiros, de 1 a 600; o dia: um que existe", () => {
    assert.deepEqual([tempoOk(20), tempoOk("45"), tempoOk({ m: 10, ia: true }), tempoOk({ m: 10, ia: 1 })], [{ m: 20 }, { m: 45 }, { m: 10, ia: true }, { m: 10 }]);
    for (const x of [0, -5, 601, 2.5, "x", null, undefined, {}]) assert.equal(tempoOk(x), null, String(x));
    assert.deepEqual([diaOk("2026-11-04"), diaOk("2026-02-30"), diaOk("ontem"), diaOk(5)], ["2026-11-04", null, null, null]);
  });

  it("do arquivo, só listas e valores que servem", () => {
    assert.deepEqual(limpaCampo("tempos", { [CASA]: { varrer: { m: 20 }, x: { m: 0 }, "": { m: 5 } }, "light.sala": { a: { m: 5 } }, "todo.b": { a: 9999 }, "todo.c": 3 }), { [CASA]: { varrer: { m: 20 } } });
    for (const x of [null, [], "a"]) assert.deepEqual(limpaCampo("depois", x), {});
    assert.deepEqual(normalize({ tempos: { [CASA]: { a: 5 } }, depois: { [CASA]: { a: "2026-11-01", b: "x" } } }).depois, { [CASA]: { a: "2026-11-01" } });
  });

  it("põe, troca, tira e leva com o nome novo", () => {
    let m = comValor("tempos", undefined, CASA, "varrer", 20);
    m = comValor("tempos", m, CASA, "varrer a sala", { m: 15 }, "varrer");
    assert.deepEqual(m, { [CASA]: { "varrer a sala": { m: 15 } } });
    assert.deepEqual(comValor("tempos", m, CASA, "varrer a sala", null), {});
    assert.throws(() => comValor("tempos", m, "light.sala", "a", 5));
    assert.throws(() => comValor("tempos", m, CASA, "", 5));
  });

  it("a que ficou para depois volta a ser perguntada em 90 dias, e aí sai do arquivo", () => {
    assert.deepEqual([jaPergunta(null, "2026-11-04"), jaPergunta("2026-11-04", "2026-11-04"), jaPergunta("2026-08-07", "2026-11-04"), jaPergunta("2026-08-06", "2026-11-04")], [true, false, false, true]);
    assert.deepEqual(semVencidas({ [CASA]: { a: "2026-08-06", b: "2026-11-01" }, "todo.b": { c: "2025-01-01" } }, "2026-11-04"), { [CASA]: { b: "2026-11-01" } });
  });

  it("na loja: várias de uma vez, apagadas com a tarefa, levadas com a lista e zeradas no Começar do zero", () => {
    const s = new Store(tmpDir("resolvia-tempos-"), fakeLog());
    s.poeNasTarefas("tempos", [{ entity_id: CASA, summary: "Varrer", valor: 20 }, { entity_id: CASA, summary: "Lavar", valor: { m: 40, ia: true } }]);
    const hoje = new Date();
    const dia = `${hoje.getFullYear()}-${String(hoje.getMonth() + 1).padStart(2, "0")}-${String(hoje.getDate()).padStart(2, "0")}`;
    s.poeNasTarefas("depois", [{ entity_id: CASA, summary: "Varrer", valor: dia }, { entity_id: CASA, summary: "Lavar", valor: "2020-01-01" }]);
    assert.deepEqual(s.data.depois, { [CASA]: { varrer: dia } });
    assert.deepEqual([s.daTarefa("tempos", CASA, "VARRER"), s.daTarefa("tempos", "todo.b", "x")], [{ m: 20 }, null]);
    assert.throws(() => s.poeNasTarefas("points", []), /Unknown field/);
    s.renameLists({ [CASA]: "todo.lar" });
    assert.equal(s.daTarefa("tempos", "todo.lar", "Lavar").m, 40);
    s.forgetTask("todo.lar", "varrer");
    assert.deepEqual([s.data.tempos, s.data.depois], [{ "todo.lar": { lavar: { m: 40, ia: true } } }, {}]);
    s.erase();
    assert.deepEqual([s.data.tempos, s.data.depois], [{}, {}]);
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
    const itens = limpaTempoItens([{ key: `${CASA}|Varrer`, lista: "Casa", texto: "Varrer | a\nsala" }, { key: `${CASA}|Varrer`, texto: "de novo" }, { key: "", texto: "x" }, { texto: "x" }, null]);
    assert.deepEqual(itens, [{ key: `${CASA}|Varrer`, lista: "Casa", texto: "Varrer a sala" }]);
    assert.equal(limpaTempoItens(Array.from({ length: 200 }, (_, i) => ({ key: `a${i}`, texto: "t" }))).length, TEMPO_LOTE);
    assert.deepEqual(limpaTempoItens("x"), []);
    assert.match(tempoInstrucoes(itens), /1 \| Casa \| Varrer a sala/);
  });

  it("o que volta: número e minutos; o resto fica de fora", () => {
    assert.deepEqual([...leTempos({ items: ["1 | 20", "2 | 30 min", "2 | 5", "9 | 10", "3 | muito", "4 | 9999", null] }, 4)], [[1, 20], [2, 30]]);
    assert.deepEqual([...leTempos("1: 15\n2) 45", 2)], [[1, 15], [2, 45]]);
    assert.equal(leTempos(null, 3).size, 0);
  });

  const ia = (resposta) => {
    const pedidos = [];
    const usos = [];
    const ha = {
      ready: true,
      states: new Map([["ai_task.claude", { entity_id: "ai_task.claude", state: "unknown", attributes: { friendly_name: "Claude", supported_features: 1 } }]]),
      on() {},
      send: async (m) => {
        if (m.type === "get_states") return [{ entity_id: "ai_task.claude", state: "unknown", attributes: { friendly_name: "Claude", supported_features: 1 } }];
        if (m.type !== "call_service") return {};
        pedidos.push(m.service_data);
        return { response: { data: resposta() } };
      },
    };
    return { pedidos, usos, ha, ai: new AI({ ha, log: fakeLog(), mediaDir: tmpDir("resolvia-media-"), selected: () => "", usage: { record: (u) => usos.push(u) } }) };
  };
  const itens = [{ key: `${CASA}|Varrer`, lista: "Casa", texto: "Varrer" }, { key: `${CASA}|Lavar`, lista: "Casa", texto: "Lavar" }];

  it("um pedido só, com o nome dele no Uso da IA", async () => {
    const t = ia(() => ({ items: ["2 | 40", "1 | 20"] }));
    assert.deepEqual(await t.ai.tempos(itens), [{ key: `${CASA}|Lavar`, m: 40 }, { key: `${CASA}|Varrer`, m: 20 }]);
    assert.equal(t.pedidos.length, 1);
    assert.equal(t.pedidos[0].task_name, "ResolvIA: Quanto tempo leva cada tarefa");
    assert.deepEqual(t.usos.map((u) => [u.kind, u.result]), [["tempo", "ok"]]);
  });

  it("a resposta que não serve e o Home Assistant fora são ditos", async () => {
    const t = ia(() => ({ items: ["não sei"] }));
    await assert.rejects(t.ai.tempos(itens), /não conseguiu dizer o tempo/);
    assert.equal(t.usos.at(-1).result, "formato");
    t.ha.ready = false;
    await assert.rejects(t.ai.tempos(itens));
  });
});

// ------------------------------------------------------------ a tela

const RW = F.CREATE | F.UPDATE | F.DELETE | F.DUE_DATE;
const ago = (d) => NOW.getTime() - d * DAY;
class Base extends hostOf(PointsMixin, RoomsMixin, ExternalMixin) {}
const Tela = NoAgoraMixin(SuggestMixin(Base));
function tela({ itens, app = { tempo_on: true, rever_on: true }, ia = false, features = RW, idades = {} } = {}) {
  const t = new Tela(null);
  const mandou = [];
  const lista = { id: CASA, name: "Casa", features, canDue: true, items: (itens || [{ summary: "Varrer a sala" }, { summary: "Lavar o carro" }]).map((i, k) => ({ uid: `u${k}`, status: "needs_action", ...i })) };
  Object.assign(t, {
    lista,
    mandou,
    toasts: [],
    _prefs: { app: structuredClone(app) },
    _ages: { [CASA]: Object.fromEntries(lista.items.map((i, k) => [i.uid, ago(idades[k] ?? 40 + k)])) },
    _sheet: null,
    _form: null,
    regras: {},
    _app: (k, d) => t._prefs.app[k] ?? d,
    _saveAppPrefs: async (m) => {
      for (const [k, v] of Object.entries(m)) if (v == null) delete t._prefs.app[k];
        else t._prefs.app[k] = v;
      return true;
    },
    _visible: () => [lista],
    _list: () => lista,
    _ruleFor: (l, i) => t.regras[i.uid] || null,
    _mirrored: (l, uid) => (uid === t.espelhada ? { tipo: "rotina" } : null),
    _aiOn: () => ia,
    _aiInfo: () => ({ ready: true }),
    _dueOn: () => !t.semPrazos,
    _podeAdiar: () => !t.semPrazos,
    _haptic() {},
    _showToast: (x, acao) => t.toasts.push({ x, acao }),
    _openSheet: (s, f) => ((t._sheet = s), (t._form = f)),
    _fechar: () => ((t._sheet = null), (t._form = null)),
    _setForm: (m) => (t._form = { ...t._form, ...m }),
    _secHead: (i, x) => html`<h2>${x}</h2>`,
    _renderItem: (l, i, o) => html`<div class="it">${i.summary} (${o.why})</div>`,
    _poePrazo: async (l, key, novo) => ((lista.items.find((i) => i.uid === key).due = novo.date || undefined), !t.recusa),
    _apaga: async (l, [i]) => {
      if (t.recusa) return [];
      lista.items = lista.items.filter((x) => x !== i);
      return [{ points: 5 }];
    },
    _devolve: async ({ item }) => (lista.items.unshift(item), true),
    hass: {
      user: { id: "u-ana", name: "Ana" },
      resolvia: {},
      callWS: async (m) => {
        mandou.push(m);
        if (t.cai) throw t.cai;
        if (m.type === "resolvia/tarefa/set") for (const i of m.itens) t._daTarefa = { ...t._daTarefa, [m.campo]: comValor(m.campo, (t._daTarefa || {})[m.campo], i.entity_id, taskKey(i.summary), i.valor, i.previous_summary && taskKey(i.previous_summary)) };
        if (m.type === "resolvia/tarefa/tempos_ia") return { tempos: { [CASA]: Object.fromEntries(m.itens.map((i, k) => [taskKey(i.texto), { m: k ? 90 : 10, ia: true }])) }, depois: {} };
        return t._daTarefa || {};
      },
    },
  });
  t._daTarefa = {};
  return t;
}
const pausa = () => new Promise((r) => setImmediate(r));

describe("Quanto tempo você tem?", () => {
  beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
  afterEach(() => mock.timers.reset());

  it("desligado, nem o cartão nem o campo; as chaves em Opções", () => {
    const t = tela({ app: {} });
    assert.equal(text(t._renderTempinho()), "");
    assert.equal(text(t._renderTempoField({})), "");
    const sw = (on, nome, ev) => html`<input aria-label=${nome} .checked=${on} @change=${ev} />`;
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

  it("sem a IA, só o que tem o tempo dito; outro toque fecha", async () => {
    const t = tela();
    click(t._renderTempinho(), "20 min");
    await pausa();
    assert.equal(t.mandou.length, 0, "sem a IA, nenhum pedido");
    assert.match(text(t._renderTempinho()), /Nenhuma tarefa diz quanto tempo leva/);
    t._daTarefa = { tempos: { [CASA]: { "varrer a sala": { m: 15 }, "lavar o carro": { m: 60 } } } };
    assert.match(text(t._renderTempinho()), /Varrer a sala \(15.min\)/);
    assert.doesNotMatch(text(t._renderTempinho()), /Lavar/);
    click(t._renderTempinho(), "10 min");
    assert.match(text(t._renderTempinho()), /Nada cabe em 10.min\./);
    click(t._renderTempinho(), "10 min");
    assert.doesNotMatch(text(t._renderTempinho()), /Nada cabe/);
  });

  it("com a IA, o palpite de uma vez; o serviço de fora não entra", async () => {
    const t = tela({ ia: true, itens: [{ summary: "Varrer a sala" }, { summary: "Lavar o carro" }, { summary: "Podar a árvore" }] });
    t._ext = { [CASA]: { "podar a arvore": "Beto Jardins" } };
    click(t._renderTempinho(), "20 min");
    assert.match(text(t._renderTempinho()), /Vendo quanto tempo leva cada uma/);
    t._palpitaTempos(); // já está pensando: não pede de novo
    await pausa();
    assert.equal(t.mandou.length, 1);
    assert.deepEqual(t.mandou[0].itens.map((i) => i.texto).sort(), ["Lavar o carro", "Varrer a sala"]);
    assert.match(text(t._renderTempinho()), /\(Cerca de 10.min\)/);
    await t._palpitaTempos();
    assert.equal(t.mandou.length, 1, "todas têm tempo: nenhum pedido");
  });

  it("o erro da IA fica escrito", async () => {
    const t = tela({ ia: true });
    t.cai = Object.assign(new Error("A IA está sem limite."), { code: "limite" });
    click(t._renderTempinho(), "1 hora");
    await pausa();
    assert.match(render(t._renderTempinho()).html, /ai-note err/);
  });

  it("Outro: os minutos escritos; mais de três, Mostrar outras", async () => {
    const itens = Array.from({ length: 5 }, (_, k) => ({ summary: `Tarefa ${k}` }));
    const t = tela({ itens });
    t._daTarefa = { tempos: { [CASA]: Object.fromEntries(itens.map((i) => [taskKey(i.summary), { m: 25 }])) } };
    click(t._renderTempinho(), "Outro");
    fire(t._renderTempinho(), "Quantos minutos você tem", "input", { target: { value: "30x" } });
    clearTimeout(t._tempinhoTimer);
    const cabem = () => (text(t._renderTempinho()).match(/Tarefa \d/g) || []).length;
    assert.equal(cabem(), 3);
    click(t._renderTempinho(), "Mostrar outras");
    assert.equal(cabem(), 2);
    click(t._renderTempinho(), "Mostrar outras");
    assert.equal(cabem(), 3, "volta para as primeiras");
    fire(t._renderTempinho(), "Quantos minutos você tem", "input", { target: { value: "" } });
    clearTimeout(t._tempinhoTimer);
    assert.equal(cabem(), 0);
  });

  it("o campo da tarefa: os prontos, Outro e o palpite; salvar leva o nome novo", async () => {
    const t = tela();
    t._form = { tempo: { m: 20, ia: true } };
    assert.match(text(t._renderTempoField(t._form)), /Palpite da IA/);
    click(t._renderTempoField(t._form), "10 min");
    assert.deepEqual(t._form.tempo, { m: 10 });
    click(t._renderTempoField(t._form), "10 min");
    assert.equal(t._form.tempo, null);
    click(t._renderTempoField(t._form), "Outro");
    fire(t._renderTempoField(t._form), "Quantos minutos", "input", { target: { value: "75" } });
    assert.deepEqual(t._form.tempo, { m: 75 });
    assert.ok(controls(t._renderTempoField(t._form)).some((c) => c.text === "Outro" && c.attrs.includes('aria-pressed="true"')));
    click(t._renderTempoField(t._form), "Outro");
    assert.equal(t._form.tempo, null);
    await t._saveTaskTempo(CASA, "Varrer", { tempo: { m: 5 }, tempoOrig: { m: 5 } });
    assert.equal(t.mandou.length, 0, "nada mudou");
    await t._saveTaskTempo(CASA, "Varrer a casa", { tempo: { m: 5 }, tempoOrig: { m: 5 } }, "Varrer");
    assert.equal(t.mandou[0].itens[0].previous_summary, "Varrer");
    assert.deepEqual(t._tempoRaw(CASA, "Varrer a casa"), { m: 5 });
  });

  it("os tempos por extenso", () => {
    assert.deepEqual([5, 60, 90, 120].map(tempoTxt), ["5\u00a0min", "1\u00a0h", "1\u00a0h 30\u00a0min", "2\u00a0h"]);
  });

  it("lê do servidor; sem resposta, fica o de antes", async () => {
    const t = tela();
    t._daTarefa = { tempos: { [CASA]: { a: { m: 5 } } } };
    t.cai = new Error("caiu");
    await t._loadDaTarefa();
    assert.equal(t._tempoRaw(CASA, "a").m, 5);
    assert.equal(await t._guardaNasTarefas("tempos", [], "o tempo"), false);
    t.hass = { user: null };
    await t._loadDaTarefa();
    assert.equal(await t._guardaNasTarefas("tempos", [], "o tempo"), false);
  });
});

describe("Ainda vale?", () => {
  beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
  afterEach(() => mock.timers.reset());

  it("só as paradas que dá para decidir aqui, da mais velha para a mais nova", () => {
    const t = tela({
      itens: [{ summary: "Nova" }, { summary: "Velha" }, { summary: "Mais velha" }, { summary: "Com prazo para a frente", due: "2026-12-01" }, { summary: "Atrasada", due: "2026-09-01" }, { summary: "Vence hoje", due: "2026-11-04" }, { summary: "Repete" }, { summary: "Do CronologIA" }, { summary: "Feita", status: "completed" }, { summary: "Ficou" }],
      // (a data de uma integração, numa lista que não aceita prazo, é «desde quando»: fora também)
      idades: { 0: 30, 1: 31, 2: 400, 4: 50 },
    });
    t.regras = { u6: { days: 7 } };
    t.espelhada = "u7";
    t._daTarefa = { depois: { [CASA]: { ficou: "2026-10-01" } } };
    assert.deepEqual(t._paradas().map((r) => r.i.summary), ["Mais velha", "Atrasada", "Velha"]);
    t.lista.canDue = false;
    assert.deepEqual(t._paradas().map((r) => r.i.summary), ["Mais velha", "Velha"]);
    t.lista.canDue = true;
    assert.match(text(t._renderRever()), /Ainda vale\? 3 tarefas estão paradas há mais de 30 dias\. Agora não Rever/);
  });

  it("Agora não: some por um mês, só para a pessoa; Desfazer volta", async () => {
    const t = tela({ itens: [{ summary: "Pintar o portão" }] });
    assert.match(text(t._renderRever()), /1 tarefa está parada/);
    click(t._renderRever(), "Agora não");
    await pausa();
    assert.deepEqual(t._prefs.app.rever_em, { "u-ana": "2026-11-04" });
    assert.equal(text(t._renderRever()), "");
    t.hass.user = { id: "u-beto" };
    assert.notEqual(text(t._renderRever()), "");
    t.hass.user = { id: "u-ana" };
    await t.toasts[0].acao.run();
    assert.notEqual(text(t._renderRever()), "");
    t._prefs.app.rever_em = { "u-ana": "2026-10-05" };
    assert.notEqual(text(t._renderRever()), "", "um mês depois, pergunta de novo");
    t._prefs.app.rever_on = undefined;
    assert.equal(text(t._renderRever()), "");
  });

  it("uma por vez, as três respostas, a conta no fim e o Desfazer", async () => {
    const t = tela({ itens: [{ summary: "Arrumar o armário", description: "O da cozinha" }, { summary: "Vender a bicicleta" }, { summary: "Pintar o portão" }], idades: { 0: 90, 1: 80, 2: 70 } });
    click(t._renderRever(), "Rever");
    assert.equal(t._sheet, "rever");
    assert.match(text(t._renderReverSheet()), /^Ainda vale\? 1 de 3 Arrumar o armário Casa · na lista há 3 meses O da cozinha Fazer nesta semana Com prazo até sábado, 07\/11\. Deixar para depois Pergunto de novo daqui a 3 meses\. Não preciso mais Sai da lista\.$/);
    click(t._renderReverSheet(), /^Fazer nesta semana/);
    await pausa();
    assert.equal(t.lista.items[0].due, "2026-11-07");
    assert.match(text(t._renderReverSheet()), /2 de 3 Vender a bicicleta/);
    click(t._renderReverSheet(), /^Não preciso mais/);
    await pausa();
    assert.equal(t.lista.items.length, 2);
    await t.toasts.at(-1).acao.run();
    assert.match(text(t._renderReverSheet()), /2 de 3 Vender a bicicleta/);
    click(t._renderReverSheet(), /^Não preciso mais/);
    await pausa();
    click(t._renderReverSheet(), /^Deixar para depois/);
    await pausa();
    assert.match(text(t._renderReverSheet()), /Tudo revisto 1 para esta semana, 1 para depois, 1 fora da lista\. Pronto/);
    assert.deepEqual(t._prefs.app.rever_em, { "u-ana": "2026-11-04" }, "só no mês que vem");
    click(t._renderReverSheet(), "Pronto");
    assert.equal(t._sheet, null);
    await t.toasts.at(-1).acao.run();
    assert.equal(t._prefs.app.rever_em, undefined, "o Desfazer de depois de fechar traz o cartão de volta");
    assert.match(text(t._renderRever()), /1 tarefa está parada/);
    // o Desfazer do prazo
    await t.toasts[0].acao.run();
    assert.equal(t.lista.items.find((i) => i.summary === "Arrumar o armário").due, undefined);
  });

  it("sem dar certo, a mesma tarefa continua; sem prazos ou sem apagar, sem esses botões", async () => {
    const t = tela({ itens: [{ summary: "Pintar o portão" }] });
    click(t._renderRever(), "Rever");
    t.recusa = true;
    click(t._renderReverSheet(), /^Não preciso mais/);
    await pausa();
    click(t._renderReverSheet(), /^Fazer nesta semana/);
    await pausa();
    t.cai = new Error("caiu");
    t.lista.items[0].due = undefined;
    click(t._renderReverSheet(), /^Deixar para depois/);
    await pausa();
    assert.match(text(t._renderReverSheet()), /1 de 1 Pintar o portão/);
    t.semPrazos = true;
    t.lista.features = F.UPDATE;
    assert.deepEqual(labels(t._renderReverSheet()).filter((x) => !/Fechar/.test(x)).map((x) => x.split(" ")[0]), ["Deixar"]);
  });

  it("numa lista que não recebe itens, apagar não tem Desfazer", async () => {
    const t = tela({ itens: [{ summary: "Pintar o portão" }], features: F.UPDATE | F.DELETE });
    click(t._renderRever(), "Rever");
    click(t._renderReverSheet(), /^Não preciso mais/);
    await pausa();
    assert.equal(t.toasts.at(-1).acao, null);
  });

  it("nesta semana: até o sábado; no sábado, até a sexta", () => {
    assert.deepEqual([local(2026, 11, 1, 9), local(2026, 11, 4, 9), local(2026, 11, 7, 9)].map(nestaSemana), ["2026-11-07", "2026-11-07", "2026-11-13"]);
  });
});
