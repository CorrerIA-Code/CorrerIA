// Os preparativos de um compromisso (services/preparation-rules.js e services/preparations.js): os modelos, o prazo contado para trás, o que o app faz
// quando o compromisso muda de dia, sai da agenda e volta. Com a casa inventada e as listas de mentira.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { makeLog } from "./helpers.mjs";
import { TodoLists } from "../rootfs/app/integrations/todos.js";
import { sentence, Preparations } from "../rootfs/app/services/preparations.js";
import { daysBefore, betweenDays, sameAsReady, cleanModels, cleanPreps, cleanTasks, MAX_TASKS, modelsOf, dueDateOf, PRESETS, sumDay, suggestsModel } from "../rootfs/app/services/preparation-rules.js";
import { dataFollows } from "../rootfs/app/data/series.js";

const CAL = "calendar.familia";
const PARTY = { uid: "f1", summary: "Aniversário do Davi", start: "2027-03-20T15:00:00-03:00", end: "2027-03-20T19:00:00-03:00" };
const T = [{ nome: "Mandar os convites", dias: 21 }, { nome: "Encomendar o bolo", dias: 7 }, { nome: "Buscar o bolo", dias: 0 }];

describe("as regras dos preparativos", () => {
  it("o prazo é contado para trás e nunca antes de hoje", () => {
    assert.equal(dueDateOf("2027-03-20", 7, "2027-01-10"), "2027-03-13");
    assert.equal(dueDateOf("2027-03-01", 1, "2027-01-10"), "2027-02-28");
    assert.equal(dueDateOf("2027-03-20", 30, "2027-03-10"), "2027-03-10");
    assert.equal(sumDay("2027-12-31", 1), "2028-01-01");
    assert.equal(betweenDays("2027-03-20", "2027-03-27"), 7);
    assert.deepEqual([0, 1, 7].map(daysBefore), ["no dia", "na véspera", "7 dias antes"]);
  });
  it("os modelos: os prontos primeiro, o mudado no lugar, e os da casa", () => {
    assert.deepEqual(modelsOf().map((m) => m.nome), ["Festa", "Viagem", "Volta às aulas"]);
    const home = cleanModels({ festa: { nome: "x", tarefas: [{ nome: " Bolo  grande ", dias: 3 }] }, m1a: { nome: "Festa junina", tarefas: [{ nome: "Bandeirinhas", dias: 5, fora: true }] }, vazio: { nome: "Nada", tarefas: [] }, "A B": { nome: "x", tarefas: T }, m2: null });
    assert.deepEqual(home, { festa: { nome: "Festa", tarefas: [{ nome: "Bolo grande", dias: 3 }] }, m1a: { nome: "Festa junina", tarefas: [{ nome: "Bandeirinhas", dias: 5, fora: true }] } });
    const l = modelsOf(home);
    assert.deepEqual([l[0].mudado, l[0].tarefas[0].nome, l[3].nome, l[3].pronto], [true, "Bolo grande", "Festa junina", false]);
    assert.deepEqual(cleanModels([1]), {});
  });
  it("cada tarefa conferida: sem nome, com dias demais ou pela metade não entra", () => {
    assert.deepEqual(cleanTasks([{ nome: "a", dias: 1 }, { nome: "", dias: 1 }, { nome: "b", dias: 366 }, { nome: "c", dias: 1.5 }, { nome: "d", dias: -1 }, null, "x"]), [{ nome: "a", dias: 1 }]);
    assert.equal(cleanTasks(Array.from({ length: 60 }, (_, i) => ({ nome: `t${i}`, dias: 1 }))).length, MAX_TASKS);
    assert.deepEqual(cleanTasks("x"), []);
  });
  it("o nome do compromisso sugere o modelo", () => {
    assert.deepEqual(["Aniversário da Ana", "Chá de bebê", "Viagem para a serra", "Férias na praia", "Volta às aulas", "Dentista", ""].map((t) => suggestsModel(t)), ["festa", "festa", "viagem", "viagem", "aulas", "", ""]);
    assert.equal(suggestsModel("Festa junina da escola", { m1a: { nome: "Festa junina", tarefas: T } }), "m1a");
  });
  it("igualAoPronto: a ordem não importa, o que muda sim", () => {
    const l = PRESETS.festa.tarefas.map(([name, days]) => ({ nome: name, dias: days }));
    assert.ok(sameAsReady("festa", l));
    assert.ok(sameAsReady("festa", [...l].reverse().sort((a, b) => b.dias - a.dias)));
    assert.ok(!sameAsReady("festa", l.slice(1)));
    assert.ok(!sameAsReady("m1", l));
  });
  it("o que está nos dados é conferido campo a campo", () => {
    const e = { nome: "Festa", data: "2027-03-20", modelo: "Festa", lista: "todo.casa", em: "2027-01-10T12:00:00.000Z", tarefas: [{ nome: "Bolo", dias: 7, prazo: "2027-03-13", uid: "u1", posta: true, feita: true, para: "2027-03-27", outras: ["a", 2] }, { nome: "x", dias: "z" }], vez: true, sumiu: true, tiradas: "pessoa" };
    const { feitos: done, modelos: modelList } = cleanPreps({ modelos: null, feitos: { [`${CAL}|f1|r1`]: e, ruim: e, [`${CAL}|f2`]: { ...e, data: "x" }, [`${CAL}|f3`]: { ...e, tarefas: null }, [`${CAL}|f4`]: { ...e, em: "x", tiradas: "y", vez: 1, sumiu: 0, tarefas: [{ nome: "Bolo", dias: 1 }] } } });
    assert.deepEqual(modelList, {});
    assert.deepEqual(Object.keys(done), [`${CAL}|f1|r1`, `${CAL}|f4`]);
    assert.deepEqual(done[`${CAL}|f1|r1`], { ...e, tarefas: [{ ...e.tarefas[0], outras: ["a"] }] });
    assert.deepEqual(done[`${CAL}|f4`].tarefas, [{ nome: "Bolo", dias: 1, prazo: "" }]);
    assert.deepEqual(cleanPreps([]), { modelos: {}, feitos: {} });
    assert.deepEqual(cleanPreps({ feitos: [] }), { modelos: {}, feitos: {} });
  });
});

/** Uma casa com um calendário e uma lista: tudo o que o Preparos pede da casa. */
function home({ features = 127, eventos: events = [PARTY], app = null } = {}) {
  const c = { on: true, eventos: [...events], itens: [], mandou: [], lido: true, estado: "off", falha: null, resolvia: [], salvou: 0, seguiu: [] };
  let n = 0;
  const ha = {
    ready: true,
    subscribe: () => ({ unsubscribe() {} }),
    send: async (m) => {
      if (c.falha && c.falha(m)) throw Object.assign(new Error("a lista não respondeu"), { code: "ha_error" });
      c.mandou.push(m);
      const d = m.service_data;
      if (m.service === "add_item") c.itens.push({ uid: `t${++n}`, summary: d.item, status: "needs_action", ...(d.due_date || d.due_datetime ? { due: d.due_date || d.due_datetime.replace(" ", "T") } : {}), ...(d.description ? { description: d.description } : {}) });
      if (m.service === "remove_item") c.itens = c.itens.filter((i) => !d.item.includes(i.uid));
      if (m.service === "update_item") {
        const i = c.itens.find((x) => x.uid === d.item);
        if (d.due_date || d.due_datetime) i.due = d.due_date || d.due_datetime.replace(" ", "T");
        if (d.description) i.description = d.description;
      }
      if (!c.atrasa) c.le();
      return {};
    },
  };
  c.le = () => c.todos.items.set("todo.casa", c.itens.map((i) => ({ ...i })));
  c.todos = new TodoLists({ ha, log: makeLog(), onChange() {}, readApp: () => app });
  c.todos.states.set("todo.casa", { entity_id: "todo.casa", state: "0", attributes: { friendly_name: "Casa", supported_features: features } });
  c.le();
  c.store = { data: { preparos: cleanPreps({}) }, save: () => c.salvou++ };
  c.home = {
    ha,
    changed() {},
    agenda: { segue: (cal) => c.seguiu.push(cal) },
    trocas: { atual: (cal, uid, rid) => ({ cal, uid, rid }) },
    calState: () => new Map([[CAL, { state: c.estado }]]),
    leu: () => c.lido,
    eventosDe: () => c.eventos,
    paraResolvia: async (_, d) => c.resolvia.push(d),
  };
  c.p = new Preparations({ store: c.store, log: makeLog(), home: c.home, todos: c.todos, ligado: () => c.on });
  c.criar = (o = {}, ev = PARTY) => c.p.criar(ev, { cal: CAL, modelo: "festa", tarefas: T, lista: "todo.casa", ...o });
  c.prazos = () => c.itens.map((i) => i.due);
  c.dele = () => c.p.feitos[`${CAL}|f1`];
  return c;
}

describe("o Preparar", () => {
  beforeEach(() => mock.timers.enable({ apis: ["Date", "setTimeout"], now: Date.parse("2027-01-10T12:00:00") }));
  afterEach(() => mock.timers.reset());

  it("cria as tarefas com o prazo e a frase, e guarda o modelo como a pessoa deixou", async () => {
    const c = home();
    const r = await c.criar({ tarefas: [...T, { nome: "Alugar cadeiras", dias: 3, fora: true }] });
    assert.deepEqual(r, { chave: `${CAL}|f1`, criadas: 3, faltam: 0 });
    assert.deepEqual(c.itens.map((i) => [i.summary, i.due, i.description]), [
      ["Mandar os convites", "2027-02-27", "Para Aniversário do Davi, em 20/03/2027."],
      ["Encomendar o bolo", "2027-03-13", "Para Aniversário do Davi, em 20/03/2027."],
      ["Buscar o bolo", "2027-03-20", "Para Aniversário do Davi, em 20/03/2027."],
    ]);
    assert.equal(c.store.data.preparos.modelos.festa.tarefas.length, 4);
    assert.deepEqual(c.seguiu, [CAL]);
    mock.timers.tick(1500);
    await new Promise((r2) => setImmediate(r2));
    assert.deepEqual(c.dele().tarefas.map((t) => t.uid), ["t1", "t2", "t3"]);
    const ix = c.p.indice();
    assert.equal(ix.on, true);
    assert.deepEqual(ix.feitos[`${CAL}|f1`].tarefas[1], { nome: "Encomendar o bolo", dias: 7, prazo: "2027-03-13", uid: "t2", feita: false, saiu: false });
    // o pronto que voltou ao original não fica guardado
    c.p.storeModel("festa", "", modelsOf()[0].tarefas);
    assert.deepEqual(c.store.data.preparos.modelos, {});
  });

  it("um modelo novo, com nome, fica guardado; mudado, no mesmo; sem nome, não fica", async () => {
    const c = home();
    await c.criar({ modelo: "", nome: " Festa  junina " });
    const [[id, m]] = Object.entries(c.store.data.preparos.modelos);
    assert.match(id, /^m[a-z0-9]+$/);
    assert.equal(m.nome, "Festa junina");
    assert.equal(c.dele().modelo, "Festa junina");
    assert.equal(c.p.storeModel(id, "", T.slice(1)), id);
    assert.equal(c.store.data.preparos.modelos[id].tarefas.length, 2);
    assert.equal(c.p.storeModel("", "", T), "");
    c.p.changeModel(id);
    assert.deepEqual(c.store.data.preparos.modelos, {});
    c.p.changeModel(id, m);
    c.p.changeModel("festa", { tarefas: T });
    c.p.changeModel("mzz", { tarefas: T });
    assert.deepEqual(Object.values(c.store.data.preparos.modelos).map((x) => x.nome), ["Festa junina", "Festa", "Modelo"]);
    for (let i = 0; i < 15; i++) c.p.changeModel(`mm${i}`, { nome: `M${i}`, tarefas: T });
    assert.throws(() => c.p.storeModel("", "Mais um", T), /Até 17 modelos/);
  });

  it("recusa o que não dá, dizendo por quê", async () => {
    const c = home();
    const no = (o, re, ev) => assert.rejects(async () => c.criar(o, ev), re);
    c.on = false;
    assert.deepEqual(c.p.indice(), { on: false });
    await no({}, /Ligue o Preparar festas e viagens/);
    c.on = true;
    await no({}, /Não achei na agenda/, null);
    await no({}, /Não achei na agenda/, { uid: "f1", start: "x" });
    await no({}, /só dos compromissos/, { ...PARTY, description: "#rotina" });
    await no({}, /já passou/, { ...PARTY, start: "2027-01-09" });
    await no({ tarefas: [{ nome: "a", dias: 1, fora: true }] }, /pelo menos uma tarefa/);
    await no({ lista: "todo.outra" }, /Escolha a lista/);
    await c.criar();
    await no({}, /já tem preparativos/);
    await no({ mais: true, tarefas: Array.from({ length: 38 }, (_, i) => ({ nome: `t${i}`, dias: 1 })) }, /Até 40 tarefas/);
    assert.throws(() => c.p.acha("x"), /Não achei os preparativos/);
    const noDueDate = home({ features: 7 });
    await assert.rejects(noDueDate.criar(), /não aceita tarefa com prazo/);
    c.todos.states.set("todo.casa", { state: "unavailable" });
    await no({ mais: true }, /Escolha a lista/);
  });

  it("o mesmo pedido ao mesmo tempo cria uma vez só; o mais soma às que há", async () => {
    const c = home();
    const [a, b] = await Promise.all([c.criar(), c.criar()]);
    assert.equal(a, b);
    assert.equal(c.itens.length, 3);
    const r = await c.criar({ mais: true, tarefas: [{ nome: "Comprar gelo", dias: 1 }] });
    assert.equal(r.criadas, 1);
    assert.deepEqual(c.dele().tarefas.map((t) => t.nome), ["Mandar os convites", "Encomendar o bolo", "Buscar o bolo", "Comprar gelo"]);
    assert.equal(c.store.data.preparos.modelos.festa.tarefas.length, 3);
  });

  it("a lista falhou na primeira: nada fica; no meio, as que faltam entram depois", async () => {
    const c = home();
    c.falha = () => true;
    await assert.rejects(c.criar(), /não respondeu/);
    assert.equal(c.dele(), undefined);
    c.falha = (m) => m.service_data.item === "Encomendar o bolo";
    assert.deepEqual(await c.criar(), { chave: `${CAL}|f1`, criadas: 1, faltam: 2 });
    await c.p.sync();
    assert.equal(c.itens.length, 1);
    c.falha = null;
    await c.p.sync();
    assert.deepEqual(c.itens.map((i) => i.summary), ["Mandar os convites", "Encomendar o bolo", "Buscar o bolo"]);
  });

  it("uma lista só com data e hora: às 9h; o prazo que o ResolvIA guarda vai para ele", async () => {
    const h = home({ features: 7 | 32 });
    await h.criar({ tarefas: [T[1]] });
    assert.deepEqual(h.prazos(), ["2027-03-13T09:00:00"]);
    assert.equal(h.itens[0].description, undefined);
  });

  it("uma tarefa de mesmo nome que já estava na lista não é a dos preparativos", async () => {
    const c = home();
    c.itens.push({ uid: "velha", summary: "Encomendar o bolo", status: "needs_action" });
    c.le();
    await c.criar();
    await c.p.sync();
    assert.deepEqual(c.dele().tarefas.map((t) => t.uid), ["t1", "t2", "t3"]);
    assert.ok(!c.dele().tarefas.some((t) => t.outras));
  });
});

describe("os preparativos seguem o compromisso", () => {
  beforeEach(() => mock.timers.enable({ apis: ["Date", "setTimeout"], now: Date.parse("2027-01-10T12:00:00") }));
  afterEach(() => mock.timers.reset());
  const ready = async (o) => {
    const c = home(o);
    await c.criar();
    await c.p.sync();
    return c;
  };

  it("mudou de dia: os prazos mudam juntos; o que a pessoa mudou anda os mesmos dias; a feita fica", async () => {
    const c = await ready();
    c.itens[0].status = "completed";
    c.itens[1].due = "2027-03-10T18:30:00";
    c.itens[1].description = "Pedir de chocolate";
    c.le();
    c.eventos = [{ ...PARTY, summary: "Festa do Davi", start: "2027-03-27T15:00:00-03:00" }];
    await c.p.sync();
    assert.deepEqual(c.prazos(), ["2027-02-27", "2027-03-17T18:30:00", "2027-03-27"]);
    assert.deepEqual(c.itens.map((i) => i.description), ["Para Aniversário do Davi, em 20/03/2027.", "Pedir de chocolate", "Para Festa do Davi, em 27/03/2027."]);
    assert.deepEqual([c.dele().nome, c.dele().data, c.dele().tarefas[0].feita, c.dele().tarefas[2].prazo], ["Festa do Davi", "2027-03-27", true, "2027-03-27"]);
    const n = c.mandou.length;
    await c.p.sync();
    assert.equal(c.mandou.length, n);
    // reaberta, e sem prazo: continua sem prazo
    c.itens[0].status = "needs_action";
    delete c.itens[2].due;
    c.le();
    c.eventos = [{ ...PARTY, summary: "Festa do Davi", start: "2027-01-12" }];
    await c.p.sync();
    assert.deepEqual(c.prazos(), ["2027-01-10", "2027-01-10T18:30:00", undefined]);
  });

  it("numa lista sem data, o prazo fica no ResolvIA: vai e muda por ele", async () => {
    const app = { app: "resolvia", gravado_em: new Date().toISOString(), com_prazo_app: ["todo.casa"], prazos_app: { "todo.casa": { "encomendar o bolo": "2027-03-13", "buscar o bolo": "2027-03-19T08:00:00" } } };
    const c = await ready({ features: 7, app });
    assert.deepEqual(c.prazos(), [undefined, undefined, undefined]);
    assert.deepEqual(c.resolvia[1], { entity_id: "todo.casa", tarefa: "Encomendar o bolo", prazo: "2027-03-13", origem: "CronologIA" });
    c.resolvia.length = 0;
    c.eventos = [{ ...PARTY, start: "2027-03-27" }];
    await c.p.sync();
    assert.deepEqual(c.resolvia.map((d) => [d.tarefa, d.prazo]), [["Encomendar o bolo", "2027-03-20"], ["Buscar o bolo", "2027-03-26T08:00:00"]]);
    assert.ok(!c.mandou.some((m) => m.service === "update_item"));
  });

  it("falhou no meio da mudança: a próxima vez termina, sem andar duas vezes", async () => {
    const c = await ready();
    c.itens[1].due = "2027-03-10";
    c.le();
    c.eventos = [{ ...PARTY, start: "2027-03-27" }];
    c.falha = (m) => m.service_data.item === "t3";
    await c.p.sync();
    assert.equal(c.dele().data, "2027-03-20");
    c.falha = null;
    await c.p.sync();
    assert.deepEqual(c.prazos(), ["2027-03-06", "2027-03-17", "2027-03-27"]);
    assert.equal(c.dele().data, "2027-03-27");
  });

  it("saiu da agenda: só depois de 10 minutos; voltou, volta ao normal; calendário fora do ar, não conta", async () => {
    const c = await ready();
    const now = Date.now();
    c.eventos = [];
    c.lido = false;
    await c.p.sync(now);
    c.lido = true;
    c.estado = "unavailable";
    await c.p.sync(now);
    c.estado = "off";
    await c.p.sync(now);
    assert.ok(!c.dele().sumiu);
    await c.p.sync(now + 11 * 60000);
    assert.equal(c.p.indice().feitos[`${CAL}|f1`].sumiu, true);
    c.eventos = [PARTY];
    await c.p.sync(now + 12 * 60000);
    assert.ok(!c.dele().sumiu);
    c.eventos = [];
    c.p.apagou(CAL, "f1");
    assert.ok(c.dele().sumiu);
    c.p.leaveBe(`${CAL}|f1`);
    assert.equal(c.dele(), undefined);
    assert.equal(c.itens.length, 3);
  });

  it("apagadas com o compromisso, voltam com ele; apagadas pela pessoa, só com o Desfazer", async () => {
    const c = await ready();
    c.itens[0].status = "completed";
    c.le();
    assert.equal(await c.p.apagar(`${CAL}|f1`, { evento: true }), 2);
    c.p.apagou(CAL, "f1");
    await c.p.sync(); // o calendário mostra o apagado por um instante
    assert.deepEqual(c.itens.map((i) => i.uid), ["t1"]);
    assert.deepEqual(c.p.indice().feitos, {});
    c.eventos = [];
    await c.p.sync();
    c.eventos = [{ ...PARTY, uid: "f9" }];
    dataFollows(Object.assign(c.store.data, { checks: {}, parts: {}, vez: {}, sent: {}, score: { entries: [], log: [] } }), new Map([[`${CAL}|f1`, { para: `${CAL}|f9`, vezes: new Map() }]]));
    await c.p.sync();
    assert.deepEqual(c.itens.map((i) => i.summary), ["Mandar os convites", "Encomendar o bolo", "Buscar o bolo"]);
    const k = `${CAL}|f9`;
    await c.p.sync();
    assert.equal(await c.p.apagar(k), 2);
    await c.p.sync();
    assert.equal(c.itens.length, 1);
    await c.p.goBack(k);
    assert.equal(c.itens.length, 3);
    // as que já não estão na lista: nada a mandar
    c.itens = [];
    c.le();
    const n = c.mandou.length;
    assert.equal(await c.p.apagar(k), 0);
    assert.equal(c.mandou.length, n);
    // apagado e preparado de novo: começa do zero
    await c.criar({}, { ...PARTY, uid: "f9" });
    assert.equal(c.p.feitos[k].tarefas.length, 3);
  });

  it("não deixa apagar, ou a lista não respondeu: diz", async () => {
    const c = await ready({ features: 1 | 4 | 16 | 64 });
    await assert.rejects(c.p.apagar(`${CAL}|f1`), /não deixa apagar/);
    c.todos.items.clear();
    await assert.rejects(c.p.apagar(`${CAL}|f1`), /não respondeu/);
    c.eventos = [{ ...PARTY, start: "2027-03-27" }];
    await c.p.sync();
    assert.equal(c.dele().data, "2027-03-20");
    c.todos.states.clear();
    await c.p.sync();
    assert.equal(c.dele().data, "2027-03-20");
  });

  it("numa série, só a vez preparada: segue o dia dela e sai com ela", async () => {
    const occasion = (rid, start) => ({ uid: "s1", summary: "Reunião de família", recurrence_id: rid, start });
    const c = home({ eventos: [occasion("20270201", "2027-02-01"), occasion("20270301", "2027-03-01")] });
    await c.criar({ tarefas: [T[1]] }, occasion("20270301", "2027-03-01"));
    const k = `${CAL}|s1|20270301`;
    c.eventos[1] = occasion("20270301", "2027-03-02");
    await c.p.sync();
    assert.deepEqual(c.prazos(), ["2027-02-23"]);
    c.eventos[1] = occasion("outro", "2027-03-02"); // o calendário mudou o nome da vez, no mesmo dia
    await c.p.sync();
    assert.ok(!c.p.feitos[k].sumiu);
    c.p.apagou(CAL, "s1", { recurrence_id: "20270201" });
    assert.ok(!c.p.feitos[k].sumiu);
    c.p.apagou(CAL, "s1", { recurrence_id: "20270201", recurrence_range: "THISANDFUTURE" });
    assert.ok(c.p.feitos[k].sumiu);
  });

  it("30 dias depois do compromisso, o app esquece; desligado ou sem o Home Assistant, espera", async () => {
    const c = await ready();
    mock.timers.setTime(Date.parse("2027-04-25T12:00:00"));
    c.on = false;
    await c.p.sync();
    c.on = true;
    c.home.quieto = true;
    await c.p.sync();
    assert.ok(c.dele());
    c.home.quieto = false;
    c.p.agenda();
    c.p.agenda();
    mock.timers.tick(1500);
    await new Promise((r) => setImmediate(r));
    assert.equal(c.dele(), undefined);
    c.p.agenda(); // sem preparativos, nem espera
    assert.equal(c.p.relogio, null);
  });

  it("a frase", () => assert.equal(sentence({ nome: "Festa", data: "2027-03-20" }), "Para Festa, em 20/03/2027."));
});
