// O que cada pedido da tela entrega à regra dele: quem pediu, para quem é, o que vale quando a tela não diz, e o que é recusado antes de mexer em nada.
import { afterEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { liveApp } from "./live-app.mjs";

mock.timers.enable({ apis: ["Date"], now: Date.parse("2027-03-10T12:00:00-03:00") });
const app = await liveApp({ share: { "gerencia/acesso.json": { todos: true, quem: [] }, "memoria/acesso.json": { todos: true, quem: [] } } });
const { home, store, context, wiring } = app;
const CASA = "calendar.casa";
home.persons = new Map([
  ["person.ana", { id: "person.ana", name: "Ana", user_id: "u-ana", trackers: [], phones: [] }],
  ["person.beto", { id: "person.beto", name: "Beto", user_id: "u-beto", trackers: [], phones: [] }],
]);
const ana = app.screen({ id: "u-ana", name: "ana.da.casa" });
const guest = app.screen({ id: "u-visita", name: "" }); // entrou sem nome nenhum
const EVENT = { summary: "Dentista", start: "2027-03-20T10:00:00", end: "2027-03-20T11:00:00" };
/** A regra que o pedido chama, trocada por uma que só anota. */
const spy = (owner, name, answer) => mock.method(owner, name, () => answer);
const args = (s) => s.mock.calls.map((c) => c.arguments);
const refused = (promise, message, code = "invalid_format") => assert.rejects(promise, { code, ...(message ? { message } : {}) });
afterEach(() => mock.restoreAll());

describe("Marcar o que foi feito", () => {
  const KEY = "calendar.casa|uid-1|20270310";

  it("quem marcou e de quem é: o que a tela diz ou, sem ela dizer, a pessoa do login", async () => {
    const check = spy(home, "check", { ok: true });
    await ana.call("cronologia/check/set", { key: KEY, done: true, kind: "rotina", who: "Beto", frac: 50 });
    await ana.call("cronologia/check/set", { key: KEY });
    await guest.call("cronologia/check/set", { key: KEY, done: true });
    assert.deepEqual(args(check), [[KEY, true, "ana.da.casa", "rotina", "Beto", 50], [KEY, false, "ana.da.casa", "", "Ana", 0], [KEY, true, "", "", "", 0]]);
  });

  it("Pular não é Feito", async () => {
    const [check, skip] = [spy(home, "check"), spy(home, "skip", { pulou: true })];
    assert.deepEqual(await ana.call("cronologia/check/set", { key: KEY, skip: true }), { pulou: true });
    await guest.call("cronologia/check/set", { key: KEY, skip: true });
    assert.deepEqual([args(skip), args(check)], [[[KEY, "ana.da.casa"], [KEY, ""]], []]);
  });

  it("em parte: a parte, quem marcou e de quem é", async () => {
    const part = spy(home, "part", {});
    await ana.call("cronologia/check/part", { key: KEY, frac: "25", who: "Beto" });
    await ana.call("cronologia/check/part", { key: KEY, frac: 75 });
    await guest.call("cronologia/check/part", { key: KEY, frac: 75 });
    assert.deepEqual(args(part), [[KEY, 25, "ana.da.casa", "Beto"], [KEY, 75, "ana.da.casa", "Ana"], [KEY, 75, "", ""]]);
  });

  it("sem dizer o item, nada é marcado", async () => {
    const all = [spy(home, "check"), spy(home, "part"), spy(home, "skip")];
    for (const key of [undefined, "", 7, null]) {
      await refused(ana.call("cronologia/check/set", { key, done: true, skip: true }), "Item inválido");
      await refused(ana.call("cronologia/check/part", { key, frac: 50 }), "Item inválido");
    }
    assert.deepEqual(all.map((s) => s.mock.callCount()), [0, 0, 0]);
  });

  it("o Alterar e o Apagar de vários dizem quem fez", async () => {
    const batch = spy(wiring.tools, "lote", {});
    await ana.call("cronologia/catalog/bulk", { acao: "apagar", itens: ["a"] });
    await guest.call("cronologia/catalog/bulk", { itens: [] });
    assert.deepEqual(args(batch), [["apagar", ["a"], { nome: "Ana" }], ["", [], { nome: "" }]]);
  });
});

describe("A manutenção e o Amanhã", () => {
  const ITEM = { entity_id: CASA, uid: "uid-1" };

  it("Feito: de quem é, e os quilômetros só quando a tela diz", async () => {
    const done = spy(home, "maintDone", {});
    await ana.call("cronologia/maint/done", { ...ITEM, who: "Beto", km: 0 });
    await ana.call("cronologia/maint/done", ITEM);
    await guest.call("cronologia/maint/done", ITEM);
    assert.deepEqual(args(done), [[CASA, "uid-1", "ana.da.casa", "Beto", 0, 0], [CASA, "uid-1", "ana.da.casa", "Ana", 0, null], [CASA, "uid-1", "", "", 0, null]]);
  });

  it("Pular e Desfazer", async () => {
    const [skip, undo] = [spy(home, "maintSkip", {}), spy(home, "maintUndo")];
    await ana.call("cronologia/maint/skip", ITEM);
    await guest.call("cronologia/maint/skip", ITEM);
    await ana.call("cronologia/maint/undo", ITEM);
    assert.deepEqual([args(skip), args(undo)], [[[CASA, "uid-1", "ana.da.casa"], [CASA, "uid-1", ""]], [[CASA, "uid-1"]]]);
  });

  it("Amanhã ou hoje, e só este dia da série quando a tela diz qual", async () => {
    const move = spy(home, "toTomorrow", {});
    await ana.call("cronologia/event/tomorrow", { ...ITEM, recurrence_id: "20270310T100000" });
    await ana.call("cronologia/event/tomorrow", { ...ITEM, para: "hoje", recurrence_id: "x".repeat(300) });
    await ana.call("cronologia/event/tomorrow", { ...ITEM, para: "amanha", recurrence_id: "" });
    await ana.call("cronologia/event/tomorrow", { ...ITEM, recurrence_id: 7 });
    assert.deepEqual(args(move), [[CASA, "uid-1", false, "20270310T100000"], [CASA, "uid-1", true, "x".repeat(200)], [CASA, "uid-1", false, null], [CASA, "uid-1", false, null]]);
  });

  it("o que não é um calendário, ou não tem identificador, é recusado", async () => {
    const all = ["maintDone", "maintSkip", "maintUndo", "toTomorrow"].map((name) => spy(home, name));
    for (const type of ["cronologia/maint/done", "cronologia/maint/skip", "cronologia/maint/undo", "cronologia/event/tomorrow"]) {
      await refused(ana.call(type, { entity_id: "light.sala", uid: "uid-1" }), "Item inválido");
      await refused(ana.call(type, { entity_id: CASA }), "Item inválido");
    }
    assert.deepEqual(all.map((s) => s.mock.callCount()), [0, 0, 0, 0]);
  });
});

describe("A etiqueta de encostar e o aparelho", () => {
  it("o pedido de ler tem de 6 a 40 letras e números; a pessoa é a do login", async () => {
    const [read, stop] = [spy(home.etiquetas, "ler", { tag: "t" }), spy(home.etiquetas, "para", undefined)];
    for (const pedido of ["abcde", "a".repeat(41), "ABCDEF", "abc-def", 123456, undefined]) await refused(ana.call("cronologia/etiqueta/ler", { pedido }), "Pedido inválido");
    assert.equal(read.mock.callCount(), 0);
    assert.deepEqual(await ana.call("cronologia/etiqueta/ler", { pedido: "abc123" }), { tag: "t" });
    await ana.call("cronologia/etiqueta/ler", { pedido: "a".repeat(40) });
    assert.deepEqual(await ana.call("cronologia/etiqueta/parar", { pedido: "abc123" }), {});
    assert.deepEqual([args(read), args(stop)], [[["abc123", "Ana"], ["a".repeat(40), "Ana"]], [["abc123"]]]);
  });

  it("guardar: só num item que está na agenda; vazio tira", async () => {
    const uid = app.put(CASA, EVENT);
    const [tag, device] = [spy(home.etiquetas, "guarda"), spy(home.aparelhos, "guarda")];
    await ana.call("cronologia/etiqueta/guardar", { entity_id: CASA, uid, etiqueta: "aa-01" });
    await ana.call("cronologia/etiqueta/guardar", { entity_id: CASA, uid });
    await ana.call("cronologia/aparelho/guardar", { entity_id: CASA, uid, aparelho: null });
    assert.deepEqual([args(tag).map(([raw, v]) => [raw.uid, v]), args(device).map(([raw, v]) => [raw.uid, v])], [[[uid, "aa-01"], [uid, ""]], [[uid, null]]]);
    for (const type of ["cronologia/etiqueta/guardar", "cronologia/aparelho/guardar"]) {
      for (const msg of [{ entity_id: CASA, uid: "outro" }, { entity_id: "light.sala", uid }, { entity_id: CASA, uid: [uid] }]) await refused(ana.call(type, msg), "Não achei na agenda. Feche e abra de novo.", "not_found");
    }
    assert.deepEqual([tag.mock.callCount(), device.mock.callCount()], [2, 1]);
  });

  it("os aparelhos, com as palavras só quando a tela pede, e os estados de um", async () => {
    const [list, states] = [spy(home.aparelhos, "lista", ["l"]), spy(home.aparelhos, "estados", ["Pronto"])];
    assert.deepEqual(await ana.call("cronologia/aparelho/lista", { palavras: true }), { aparelhos: ["l"] });
    await ana.call("cronologia/aparelho/lista", { palavras: 1 });
    assert.deepEqual(await ana.call("cronologia/aparelho/estados", { sensor: "sensor.lavadora" }), { estados: ["Pronto"] });
    await ana.call("cronologia/aparelho/estados");
    assert.deepEqual([args(list), args(states)], [[[true], [false]], [["sensor.lavadora"], [""]]]);
  });
});

describe("As contas do GerencIA", () => {
  const act = () => spy(wiring.gerencia, "act", { ok: true });

  it("pagar e desfazer dizem qual conta, o valor e o dia", async () => {
    wiring.gerencia.state.paga_com_data = true;
    const s = act();
    await ana.call("cronologia/contas/pagar", { conta: "luz-03", valor: 187.4, data: "2027-03-09" });
    await ana.call("cronologia/contas/desfazer", { conta: "luz-03", valor: 187.4 });
    assert.deepEqual(args(s), [["pagar", { id: "luz-03", valor: 187.4, data: "2027-03-09" }], ["desfazer", { id: "luz-03" }]]);
    for (const conta of [undefined, "", 3]) await refused(ana.call("cronologia/contas/pagar", { conta }), "Conta inválida");
    assert.equal(s.mock.callCount(), 2);
  });

  it("quem não abre o GerencIA não paga, não desfaz e não cria", async () => {
    const s = act();
    app.write({ "gerencia/acesso.json": { todos: false, quem: [] } });
    for (const type of ["pagar", "desfazer", "nova"]) await refused(ana.call(`cronologia/contas/${type}`, { conta: "luz-03" }), "O GerencIA não está liberado para você.", "gerencia_off");
    assert.equal(s.mock.callCount(), 0);
    app.write({ "gerencia/acesso.json": { todos: true, quem: [] } });
  });

  it("a conta nova: o que a tela não diz vai vazio, e o Repete que não existe vira Não", async () => {
    const s = act();
    const create = (conta) => ana.call("cronologia/contas/nova", { conta });
    await create({ descricao: "Luz", valor: "187.4", vencimento: "2027-03-20", repete: "mensal", categoria: "Casa" });
    await create({ repete: "sempre", valor: 1, categoria: "c".repeat(80) });
    assert.deepEqual(args(s), [
      ["nova", { descricao: "Luz", valor: 187.4, vencimento: "2027-03-20", repete: "mensal", categoria: "Casa" }],
      ["nova", { descricao: "", valor: 1, vencimento: "", repete: "nao", categoria: "c".repeat(60) }],
    ]);
  });

  it("de tantos em tantos meses: de 2 a 120, inteiros", async () => {
    const s = act();
    const create = (cada, more) => ana.call("cronologia/contas/nova", { conta: { descricao: "Seguro", valor: 90, vencimento: "2027-03-20", repete: "meses", cada, ...more } });
    for (const n of [1, 121, 2.5, "dois", undefined]) await refused(create(n), "A conta se repete de 2 a 120 meses");
    await create(2);
    await create("120");
    assert.deepEqual(args(s).map(([, b]) => b.cada), [2, 120]);
  });

  it("no último dia do mês, só na que se repete todo mês e com o GerencIA que sabe", async () => {
    const s = act();
    const create = (repete, no_mes) => ana.call("cronologia/contas/nova", { conta: { descricao: "Aluguel", valor: 90, vencimento: "2027-03-31", repete, cada: 3, no_mes } });
    await create("mensal", "ultimo");
    wiring.gerencia.state.no_mes = ["ultimo"];
    for (const r of ["mensal", "meses", "anual", "nao"]) await create(r, "ultimo");
    await create("mensal", "primeiro");
    delete wiring.gerencia.state.no_mes;
    assert.deepEqual(args(s).map(([, b]) => b.no_mes), [undefined, "ultimo", "ultimo", undefined, undefined, undefined]);
  });
});

describe("O que acompanha um compromisso", () => {
  const BEFORE = { summary: "Viagem", start: "2027-05-01", end: "2027-05-05", description: "praia" };

  it("os preparativos: o evento da agenda ou, se ele já não está lá, o que a tela tinha", async () => {
    const uid = app.put(CASA, EVENT);
    const s = spy(home.preparos, "criar", {});
    await ana.call("cronologia/preparos/criar", { entity_id: CASA, uid, modelo: "viagem", nome: "Viagem", tarefas: ["Mala"], lista: "todo.casa", mais: true, antes: BEFORE });
    await ana.call("cronologia/preparos/criar", { entity_id: CASA, uid: "sumiu", recurrence_id: "20270501", antes: BEFORE, mais: "sim" });
    for (const antes of ["texto", null]) await ana.call("cronologia/preparos/criar", { entity_id: CASA, uid: "sumiu", antes });
    const [found, gone, empty, none] = args(s);
    assert.deepEqual([found[0].summary, found[1]], ["Dentista", { cal: CASA, modelo: "viagem", nome: "Viagem", tarefas: ["Mala"], lista: "todo.casa", mais: true }]);
    assert.deepEqual(gone, [{ uid: "sumiu", recurrence_id: "20270501", summary: "Viagem", start: "2027-05-01", description: "praia" }, { cal: CASA, modelo: "", nome: "", tarefas: undefined, lista: undefined, mais: false }]);
    for (const [raw] of [empty, none]) assert.deepEqual(raw, { uid: "sumiu", summary: "", start: "", description: "" });
  });

  it("os outros pedidos dos preparativos", async () => {
    const spies = Object.fromEntries(["apagar", "goBack", "leaveBe", "changeModel"].map((name) => [name, spy(home.preparos, name, 2)]));
    assert.deepEqual(await ana.call("cronologia/preparos/apagar", { chave: "k", evento: true }), { sairam: 2 });
    await ana.call("cronologia/preparos/apagar", { evento: 1 });
    for (const type of ["voltar", "deixar"]) (await ana.call(`cronologia/preparos/${type}`, { chave: "k" }), await ana.call(`cronologia/preparos/${type}`));
    await ana.call("cronologia/preparos/modelo", { modelo: "viagem", valor: { nome: "Praia" } });
    for (const valor of [null, "x", undefined]) await ana.call("cronologia/preparos/modelo", { valor });
    assert.deepEqual(Object.fromEntries(Object.entries(spies).map(([k, s]) => [k, args(s)])), {
      apagar: [["k", { evento: true }], ["", { evento: false }]],
      goBack: [["k"], [""]],
      leaveBe: [["k"], [""]],
      changeModel: [["viagem", { nome: "Praia" }], ["", null], ["", null], ["", null]],
    });
  });

  it("a contagem dos dias: a figura, e o evento que a tela tinha", async () => {
    const uid = app.put(CASA, EVENT);
    const [put, take] = [spy(home.contagem, "put", "k"), spy(home.contagem, "tira")];
    assert.deepEqual(await ana.call("cronologia/contagem/por", { entity_id: CASA, uid, figura: "aviao", antes: BEFORE }), { chave: "k" });
    await ana.call("cronologia/contagem/por", { entity_id: CASA, uid: "sumiu", recurrence_id: "20270501", antes: BEFORE });
    await ana.call("cronologia/contagem/por", { entity_id: CASA, uid: "sumiu", antes: null });
    await ana.call("cronologia/contagem/tirar", { chave: "k" });
    await ana.call("cronologia/contagem/tirar");
    const [found, gone, empty] = args(put);
    assert.deepEqual([found[0].summary, found[1]], ["Dentista", { cal: CASA, fig: "aviao" }]);
    assert.deepEqual(gone, [{ uid: "sumiu", recurrence_id: "20270501", summary: "Viagem", start: "2027-05-01", description: "praia" }, { cal: CASA, fig: "" }]);
    assert.deepEqual(empty[0], { uid: "sumiu", summary: "", start: "", description: "" });
    assert.deepEqual(args(take), [["k"], [""]]);
  });

  it("a mala: a dos Dias fora ou a de um compromisso, e o que a pessoa muda nela", async () => {
    const uid = app.put(CASA, EVENT);
    const outside = spy(home.malas, "fora", { dias: "fora" });
    const of = mock.method(home.malas, "ofEvent", (cal, raw) => ({ cal, raw }));
    const [see, keep] = [mock.method(home.malas, "ver", (v) => v), spy(home.malas, "guarda", { ok: 1 })];
    assert.deepEqual(await ana.call("cronologia/mala/ver", { fora: true }), { dias: "fora" });
    assert.equal(of.mock.callCount(), 0);
    assert.equal((await ana.call("cronologia/mala/ver", { entity_id: CASA, uid, antes: BEFORE })).raw.summary, "Dentista");
    assert.deepEqual(await ana.call("cronologia/mala/ver", { entity_id: CASA, uid: "sumiu", recurrence_id: "20270501", antes: BEFORE }), { cal: CASA, raw: { uid: "sumiu", recurrence_id: "20270501", ...BEFORE } });
    for (const antes of [3, null]) assert.deepEqual((await ana.call("cronologia/mala/ver", { entity_id: CASA, uid: "sumiu", antes })).raw, { uid: "sumiu", summary: "", start: "", end: "", description: "" });
    assert.deepEqual(await ana.call("cronologia/mala/guarda", { fora: true, quem: ["Ana"], reserva: 2, item: "Losartana", total: 0 }), { mala: { ok: 1 } });
    await ana.call("cronologia/mala/guarda", { fora: true, quem: "Ana", item: 4, total: "8" });
    assert.deepEqual(args(keep), [[{ dias: "fora" }, { quem: ["Ana"], reserva: 2, item: "Losartana", total: 0 }], [{ dias: "fora" }, { quem: undefined, reserva: undefined, item: "", total: null }]]);
    assert.ok(outside.mock.callCount() > 0 && see.mock.callCount() === 5);
  });

  it("sem dizer qual compromisso, nada é feito", async () => {
    const all = [spy(home.preparos, "criar"), spy(home.contagem, "put"), spy(home.malas, "ofEvent")];
    for (const type of ["cronologia/preparos/criar", "cronologia/contagem/por", "cronologia/mala/ver"]) {
      for (const msg of [{ entity_id: "light.sala", uid: "u" }, { entity_id: CASA, uid: "" }, { entity_id: CASA, uid: 5 }, { entity_id: CASA }]) await refused(ana.call(type, msg), "Compromisso inválido");
    }
    assert.deepEqual(all.map((s) => s.mock.callCount()), [0, 0, 0]);
  });

  it("onde está agora o evento que a janela conhece", async () => {
    const s = spy(home.trocas, "onde", { cal: "calendar.remedios", uid: "novo", rid: "" });
    assert.deepEqual(await ana.call("cronologia/event/atual", { entity_id: CASA, uid: "velho", recurrence_id: "20270310" }), { entity_id: "calendar.remedios", uid: "novo", recurrence_id: null });
    await ana.call("cronologia/event/atual", { entity_id: CASA, uid: "velho", recurrence_id: 9 });
    assert.deepEqual(args(s), [[{ cal: CASA, uid: "velho", rid: "20270310" }], [{ cal: CASA, uid: "velho", rid: "" }]]);
    await refused(ana.call("cronologia/event/atual", { entity_id: CASA }), "Item inválido");
    await refused(ana.call("cronologia/event/atual", { entity_id: "light.sala", uid: "velho" }), "Item inválido");
  });
});

describe("O MemorIA e o lugar do compromisso", () => {
  it("a folha de agora: da pessoa do login ou, na Tela cheia, a da casa com as 8 próximas", async () => {
    const s = spy(context.memoria, "agora", { trechos: [] });
    store.setApp({ memoria_on: true });
    await ana.call("cronologia/memoria/agora", { hora: "14:30", dia: "2027-03-10", fresh: 1 });
    await ana.call("cronologia/memoria/agora", { casa: true, hora: 14 });
    await app.screen({ id: "x".repeat(81), name: "Davi" }).call("cronologia/memoria/agora");
    await app.screen({ id: "com espaço", name: "" }).call("cronologia/memoria/agora", { casa: "sim" });
    assert.deepEqual(args(s), [
      [{ usuario: "u-ana", pessoa: "Ana", hora: "14:30", dia: "2027-03-10", proximos: 0 }, { fresh: true }],
      [{ usuario: "", pessoa: "", hora: "", dia: "", proximos: 8 }, { fresh: false }],
      [{ usuario: "", pessoa: "Davi", hora: "", dia: "", proximos: 0 }, { fresh: false }],
      [{ usuario: "", pessoa: "", hora: "", dia: "", proximos: 0 }, { fresh: false }],
    ]);
  });

  it("quem não abre o MemorIA não vê a folha nem a lista delas", async () => {
    const [now, list] = [spy(context.memoria, "agora", { trechos: ["segredo"] }), spy(context.sheets, "lista", ["segredo"])];
    spy(context.sheets, "estado", { tem: true, abre: "/app/x/" });
    app.write({ "memoria/acesso.json": { todos: false, quem: [] } });
    store.setApp({ memoria_on: true });
    assert.deepEqual(await ana.call("cronologia/memoria/agora"), { ligado: true, encontrado: true, fechado: true, erro: null, trechos: [] });
    assert.deepEqual(await ana.call("cronologia/folhas/get", { lista: true }), { tem: true, abre: null, erro: "", fechado: true });
    assert.deepEqual([now.mock.callCount(), list.mock.callCount()], [0, 0]);
    // com a ligação desligada, a resposta é a de desligada, e não a de fechado
    store.setApp({ memoria_on: false });
    assert.deepEqual(await ana.call("cronologia/memoria/agora"), { trechos: ["segredo"] });
    app.write({ "memoria/acesso.json": { todos: true, quem: [] } });
  });

  it("as folhas para escolher só vêm quando a tela pede; o erro vem escrito", async () => {
    spy(context.sheets, "estado", { tem: true, abre: "/app/x/" });
    const list = spy(context.sheets, "lista", [{ id: "f" }]);
    assert.deepEqual(await ana.call("cronologia/folhas/get"), { tem: true, abre: "/app/x/", erro: "" });
    assert.deepEqual(await ana.call("cronologia/folhas/get", { lista: true }), { tem: true, abre: "/app/x/", erro: "", folhas: [{ id: "f" }] });
    list.mock.mockImplementation(async () => Promise.reject(new Error("O MemorIA não respondeu.")));
    assert.deepEqual(await ana.call("cronologia/folhas/get", { lista: true }), { tem: true, abre: "/app/x/", erro: "O MemorIA não respondeu." });
  });

  it("a folha só fica num item do app que pode ter uma", async () => {
    const s = spy(home.como, "guarda");
    const plain = app.put(CASA, EVENT);
    const routine = app.put(CASA, { ...EVENT, summary: "Trocar o filtro", description: "#rotina" });
    await ana.call("cronologia/folhas/guarda", { entity_id: CASA, uid: routine, folha: { id: "f" } });
    assert.deepEqual(args(s), [[CASA, routine, { id: "f" }]]);
    for (const uid of [plain, "sumiu", [routine]]) await refused(ana.call("cronologia/folhas/guarda", { entity_id: CASA, uid, folha: null }), "Não achei na agenda. Feche e abra de novo.", "not_found");
    assert.equal(s.mock.callCount(), 1);
  });

  it("o lugar que o mapa acha, com o crédito só quando ele dá um, e as cidades da região", async () => {
    const trip = mock.method(home.sair.rotas, "viagem", async () => ({ lugar: "Clínica Sorriso", endereco: "Rua das Flores, 10", credito: "Mapa", minutos: 12 }));
    assert.deepEqual(await ana.call("cronologia/sair/lugar", { local: "Clínica" }), { lugar: "Clínica Sorriso", endereco: "Rua das Flores, 10", credito: "Mapa" });
    assert.deepEqual(trip.mock.calls[0].arguments, ["Clínica", { soLugar: true }]);
    trip.mock.mockImplementation(async () => ({ lugar: "Clínica", endereco: "", credito: "" }));
    assert.deepEqual(await ana.call("cronologia/sair/lugar", { local: "Clínica" }), { lugar: "Clínica", endereco: "" });
    const cities = spy(home.tempo, "cities", ["Aurora"]);
    await ana.call("cronologia/tempo/cidades", { regiao: "Sul" });
    await ana.call("cronologia/tempo/cidades");
    assert.deepEqual(args(cities), [["Sul"], [""]]);
  });
});
