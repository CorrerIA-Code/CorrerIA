// Os cantos dos preparativos e da contagem dos dias: o compromisso que some por um instante, a vez certa de uma série, o prazo que a pessoa mudou e anda
// duas vezes, a tarefa renomeada na lista, e a contagem no dia dele. Com o relógio parado e a casa inventada.
import { makeLog } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { Preparations } from "../rootfs/app/services/preparations.js";
import { cleanPreps, cleanTasks, inOrder, suggestsModel } from "../rootfs/app/services/preparation-rules.js";
import { Countdowns, cleanCounts } from "../rootfs/app/services/countdown.js";

const CAL = "calendar.familia";
const LIST = "todo.casa";
const KEY = `${CAL}|f1`;
const MIN = 60000;
const NOW = Date.parse("2027-01-10T12:00:00-03:00");
const PARTY = { uid: "f1", summary: "Festa do Davi", start: "2027-03-20", end: "2027-03-21" };

beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
afterEach(() => mock.timers.reset());

/** A casa: um calendário (events), uma lista (items) e o que o app mandou para ela (sent). */
function house({ events = [PARTY], items = [], tasks = [{ nome: "Bolo", dias: 7, prazo: "2027-03-13", uid: "t1", posta: true }], more = {}, key = KEY } = {}) {
  const h = { events, sent: [], read: true, state: "off", saved: 0, lists: new Map([[LIST, items]]) };
  const todos = {
    items: h.lists,
    states: new Map([[LIST, { state: "0", attributes: { supported_features: 127 } }]]),
    appDue: () => false,
    app: () => null,
    refresh() {},
    ha: { send: async (m) => void h.sent.push(m.service_data) },
    add: async (id, t) => (h.sent.push(t), {}),
  };
  const home = {
    ha: { ready: true },
    changed() {},
    agenda: { segue() {} },
    trocas: { atual: (cal, uid, rid) => ({ cal, uid, rid }) },
    calState: () => new Map([[CAL, { state: h.state }]]),
    leu: () => h.read,
    eventosDe: () => h.events,
    paraResolvia: async () => {},
  };
  const e = { nome: "Festa do Davi", data: "2027-03-20", modelo: "", lista: LIST, em: "2027-01-01T12:00:00.000Z", tarefas: tasks, ...more };
  h.p = new Preparations({ store: { data: { preparos: cleanPreps({ feitos: { [key]: e } }) }, save: () => h.saved++ }, log: makeLog(), home, todos, ligado: () => true });
  h.it = () => h.p.feitos[key];
  h.goes = (start, more = {}) => ((h.events = [{ ...PARTY, ...more, start }]), h.p.sync());
  return h;
}
const item = (more) => ({ uid: "t1", summary: "Bolo", status: "needs_action", due: "2027-03-13", description: "Para Festa do Davi, em 20/03/2027.", ...more });

describe("as regras", () => {
  it("o prazo vai até 730 dias antes, e a mais cedo vem primeiro", () => {
    assert.deepEqual(cleanTasks([{ nome: "a", dias: 730 }, { nome: "b", dias: 731 }]).map((t) => t.nome), ["a"]);
    assert.deepEqual(inOrder([{ dias: 2 }, { dias: 30 }, { dias: 7 }]).map((t) => t.dias), [30, 7, 2]);
  });
  it("o modelo da casa só é sugerido quando o nome dele está no compromisso", () => {
    const own = { m1: { nome: "Acampamento" } };
    assert.deepEqual([suggestsModel("Viagem", own), suggestsModel("Acampamento da escola", own), suggestsModel("Dentista", own)], ["viagem", "m1", ""]);
  });
  it("o que está nos dados: nada, um vazio, a chave comprida demais e a tarefa com o uid quebrado", () => {
    assert.deepEqual(cleanPreps(null), { modelos: {}, feitos: {} });
    const e = (more) => ({ nome: "x", data: "2027-03-20", lista: LIST, tarefas: [{ nome: "Bolo", dias: 1, uid: 5 }], ...more });
    const [ok, long] = [`${CAL}|`.padEnd(700, "u"), `${CAL}|`.padEnd(701, "u")];
    const { feitos } = cleanPreps({ feitos: { [`${CAL}|a`]: null, [ok]: e({ tiradas: "evento" }), [long]: e(), [`${CAL}|b`]: e({ tiradas: "pessoa" }), [`${CAL}|c`]: e({ tiradas: "outro" }) } });
    assert.deepEqual(Object.keys(feitos), [ok, `${CAL}|b`, `${CAL}|c`]);
    assert.deepEqual(Object.values(feitos).map((x) => x.tiradas), ["evento", "pessoa", undefined]);
    assert.deepEqual(feitos[ok].tarefas, [{ nome: "Bolo", dias: 1, prazo: "" }]);
  });
});

describe("para a tela", () => {
  it("a tarefa com o nome de agora na lista; com a lista ainda sem ler, o de antes", () => {
    const h = house({ items: [item({ summary: "Bolo de chocolate" })] });
    const task = () => h.p.indice().feitos[KEY].tarefas[0];
    assert.deepEqual([task().nome, task().saiu], ["Bolo de chocolate", false]);
    h.lists.delete(LIST);
    assert.deepEqual([task().nome, task().saiu, task().uid], ["Bolo", false, "t1"]);
  });
});

describe("qual é o compromisso", () => {
  const times = ["2027-03-20", "2027-04-20", "2027-05-20"].map((start) => ({ ...PARTY, start, recurrence_id: start.replaceAll("-", ""), rrule: "FREQ=MONTHLY" }));
  const found = (k, e, h = house({ events: times })) => h.p.evento(k, e);
  it("o de uma série: a vez da chave; sem ela, a do mesmo dia; sem nenhuma, não está mais", () => {
    assert.equal(found(`${KEY}|20270420`, { vez: true, data: "2027-03-20" }).start, "2027-04-20");
    assert.equal(found(`${KEY}|outra`, { vez: true, data: "2027-05-20" }).start, "2027-05-20");
    assert.equal(found(`${KEY}|outra`, { vez: true, data: "2027-06-20" }), null);
  });
  it("sem a vez na chave, o dia mais perto do que era", () => {
    assert.equal(found(KEY, { data: "2027-04-25" }).start, "2027-04-20");
    assert.equal(found(KEY, { data: "2027-06-01" }).start, "2027-05-20");
  });
  it("com o calendário sem responder, não se sabe: não é que ele saiu", () => {
    const h = house({ events: [] });
    assert.equal(found(KEY, { data: "2027-03-20" }, h), null);
    h.read = false;
    assert.equal(found(KEY, { data: "2027-03-20" }, h), undefined);
    Object.assign(h, { read: true, state: "unavailable" });
    assert.equal(found(KEY, { data: "2027-03-20" }, h), undefined);
  });
});

describe("seguir o compromisso", () => {
  it("o que some por menos de 10 minutos não saiu; depois disso, saiu, e fica gravado", async () => {
    const h = house({ items: [item()] });
    h.events = [];
    await h.p.sync(NOW);
    await h.p.sync(NOW + 9 * MIN);
    assert.deepEqual([h.it().sumiu, h.saved], [undefined, 0], "nada mudou: nada é gravado");
    await h.p.sync(NOW + 10 * MIN);
    assert.deepEqual([h.it().sumiu, h.saved], [true, 1]);
  });
  it("o que o app apagou e o calendário ainda mostra continua fora por 2 minutos; depois, é porque voltou", async () => {
    const h = house({ items: [item()] });
    h.p.apagou(CAL, "f1");
    await h.p.sync(NOW + MIN);
    assert.equal(h.it().sumiu, true);
    await h.p.sync(NOW + 2 * MIN);
    assert.equal(h.it().sumiu, undefined);
  });
  it("o prazo que a pessoa mudou na lista anda o mesmo tanto, também na segunda mudança", async () => {
    // o do app é 13/03 (7 dias antes); a pessoa pôs 10/03
    const h = house({ items: [item({ due: "2027-03-10" })] });
    await h.goes("2027-03-22");
    assert.equal(h.sent[0].due_date, "2027-03-12");
    h.lists.set(LIST, [item({ due: "2027-03-12", description: "Para Festa do Davi, em 22/03/2027." })]);
    await h.goes("2027-03-25");
    assert.deepEqual([h.sent[1].due_date, h.sent[1].description], ["2027-03-15", "Para Festa do Davi, em 25/03/2027."]);
  });
  it("só o nome mudou: só a frase muda na lista", async () => {
    const h = house({ items: [item()] });
    await h.goes("2027-03-20", { summary: "Aniversário do Davi" });
    assert.deepEqual(h.sent, [{ item: "t1", description: "Para Aniversário do Davi, em 20/03/2027." }]);
  });
  it("apagar as tarefas: a já feita continua ligada à da lista, e a aberta sai", async () => {
    const tasks = [{ nome: "Bolo", dias: 7, prazo: "2027-03-13", uid: "t1", posta: true }, { nome: "Convites", dias: 21, prazo: "2027-02-27", uid: "t2", posta: true }, { nome: "Gelo", dias: 1, prazo: "2027-03-19", uid: "t3", posta: true }];
    const h = house({ tasks, items: [item(), item({ uid: "t2", summary: "Convites", status: "completed" })] });
    assert.equal(await h.p.apagar(KEY), 1);
    assert.deepEqual(h.it().tarefas.map((t) => [t.uid, !!t.posta, !!t.feita]), [[undefined, false, false], ["t2", true, true], ["t3", true, false]], "a que a pessoa tirou da lista não volta com as outras");
  });
  it("preparar o compromisso de hoje ainda dá; o de ontem, não", async () => {
    const h = house();
    const creates = (uid, start) => h.p.criar({ ...PARTY, uid, start }, { cal: CAL, tarefas: [{ nome: "Gelo", dias: 1 }], lista: LIST });
    assert.equal((await creates("a", "2027-01-10")).criadas, 1);
    await assert.rejects(creates("b", "2027-01-09"), { code: "passou" });
  });
});

describe("contar os dias", () => {
  /** counts: {chave: contagem}; events: o que o calendário mostra. */
  function counter({ counts = { [KEY]: {} }, events = [PARTY], today = "2027-01-10" } = {}) {
    const h = { events, quiet: false };
    const base = { nome: "Festa do Davi", data: "2027-03-20", figura: "festa" };
    const store = { data: { app: { contagem_on: true }, contagens: Object.fromEntries(Object.entries(counts).map(([k, c]) => [k, { ...base, ...c }])) }, save() {} };
    const home = {
      get quieto() {
        return h.quiet;
      },
      changed() {}, agenda: { segue() {} }, eventosDe: () => h.events,
      preparos: { evento: (k, c) => h.events.find((e) => e.uid === k.split("|")[1] && (!c.vez || e.recurrence_id === k.split("|")[2])) || null },
    };
    h.c = new Countdowns({ store, log: makeLog(), home });
    h.c.hoje = () => today;
    h.it = () => h.c.todas[KEY];
    return h;
  }
  const weekly = (...starts) => starts.map((start) => ({ ...PARTY, start, rrule: "FREQ=WEEKLY", recurrence_id: start.replaceAll("-", "") }));

  it("o que está nos dados: um vazio e a chave comprida demais ficam de fora", () => {
    const c = { nome: "Praia", data: "2027-01-22", figura: "praia" };
    const [ok, long] = [`${CAL}|`.padEnd(700, "u"), `${CAL}|`.padEnd(701, "u")];
    assert.deepEqual(Object.keys(cleanCounts({ [`${CAL}|a`]: null, [ok]: c, [long]: c })), [ok]);
  });
  it("no dia dele ainda conta, também numa série; no dia seguinte, sai", () => {
    for (const events of [[{ ...PARTY, start: "2027-01-10" }], weekly("2027-01-10", "2027-01-17")]) {
      const h = counter({ counts: { [KEY]: { data: "2027-01-10" } }, events });
      h.c.sync(NOW);
      assert.ok(h.it());
    }
    const after = counter({ counts: { [KEY]: { data: "2027-01-10" } }, events: weekly("2027-01-17"), today: "2027-01-11" });
    after.c.sync(NOW);
    assert.equal(after.it(), undefined, "a próxima vez da série não é a dela");
  });
  it("a data passou, e o compromisso foi para outro dia: a contagem vai junto, também para hoje", () => {
    const of = (events) => {
      const h = counter({ counts: { [KEY]: { data: "2027-01-09" } }, events });
      h.c.sync(NOW);
      return h.it() && h.it().data;
    };
    assert.equal(of([{ ...PARTY, start: "2027-01-10" }]), "2027-01-10");
    assert.equal(of([{ ...PARTY, start: "2027-02-01" }]), "2027-02-01");
    // um calendário que não diz a repetição: dois do mesmo evento são uma série
    assert.equal(of([{ ...PARTY, start: "2027-01-16" }, { ...PARTY, start: "2027-01-23" }]), undefined);
  });
  it("outro compromisso de hoje com o mesmo nome também conta como outro", () => {
    const h = counter({ events: [PARTY, { ...PARTY, uid: "f2", start: "2027-01-10" }, { ...PARTY, uid: "f3", start: "2027-01-09" }] });
    assert.deepEqual(h.c.sameName(KEY, "festa do davi").map((e) => e.uid), ["f2"]);
  });
  it("apagar uma vez da série só tira a contagem dela; «esta e as próximas», também a das seguintes", () => {
    const key = (d) => `${KEY}|${d}`;
    const gone = (more) => {
      const h = counter({ counts: Object.fromEntries(["20270313", "20270320", "20270327"].map((d) => [key(d), { vez: true }])) });
      h.c.apagou(CAL, "f1", { recurrence_id: "20270320", ...more });
      return Object.entries(h.c.todas).filter(([, c]) => c.sumiu).map(([k]) => k.split("|")[2]);
    };
    assert.deepEqual(gone(), ["20270320"]);
    assert.deepEqual(gone({ recurrence_range: "THISANDFUTURE" }), ["20270320", "20270327"]);
  });
  it("o apagado pelo app que o calendário ainda mostra continua fora por 2 minutos", () => {
    const h = counter();
    h.c.apagou(CAL, "f1");
    h.c.sync(NOW + MIN);
    assert.equal(h.it().sumiu, true);
    h.c.sync(NOW + 2 * MIN);
    assert.equal(h.it().sumiu, undefined);
  });
  it("com o app quieto (um Restaurar andando), nada muda", () => {
    const h = counter({ events: [{ ...PARTY, start: "2027-04-01" }] });
    h.quiet = true;
    h.c.sync(NOW);
    assert.equal(h.it().data, "2027-03-20");
    h.quiet = false;
    h.c.sync(NOW);
    assert.equal(h.it().data, "2027-04-01");
  });
});
