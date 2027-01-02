// Os pedidos da tela sobre remédios, estoque, medidas, carros, voos, pontos, tarefas do ResolvIA, IA e dados: o que chega à regra, e quem pode.
import { afterEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { liveApp } from "./live-app.mjs";

mock.timers.enable({ apis: ["Date"], now: Date.parse("2027-03-10T12:00:00-03:00") });
const app = await liveApp();
const { home, store, context, wiring } = app;
const person = (id, name, user_id, phones = []) => [id, { id, name, user_id, trackers: [], phones }];
home.persons = new Map([person("person.ana", "Ana", "u-ana"), person("person.beto", "Beto", "u-beto"), person("person.davi", "Davi", "")]);
const ana = app.screen({ id: "u-ana", name: "ana.da.casa" });
const guest = app.screen({ id: "u-visita", name: "" });
const spy = (owner, name, answer) => mock.method(owner, name, () => answer);
const args = (s) => s.mock.calls.map((c) => c.arguments);
const refused = (promise, message, code = "invalid_format") => assert.rejects(promise, { code, ...(message ? { message } : {}) });
afterEach(() => mock.restoreAll());

describe("Lembrar alguém e os avisos de teste", () => {
  it("sem dizer o quê, nada sai", async () => {
    for (const key of [undefined, "", 4]) await refused(ana.call("cronologia/lembrar", { key, para: "person.beto" }), "Item inválido");
  });

  it("as pessoas em ordem alfabética, com quem tem celular e quem é a própria", async () => {
    spy(home, "loadPeople");
    mock.method(home, "phonesOfPerson", (p) => (p.id === "person.beto" ? ["notify.celular"] : []));
    home.persons = new Map([person("person.davi", "Davi", ""), person("person.beto", "Beto", "u-beto"), person("person.ana", "Ana", "u-ana")]);
    const people = (id, phone, me) => ({ id: `person.${id.toLowerCase()}`, name: id, phone, me });
    assert.deepEqual(await ana.call("cronologia/lembrar/people"), [people("Ana", false, true), people("Beto", true, false), people("Davi", false, false)]);
    // quem entrou sem login não é ninguém da lista, nem quem não tem login
    assert.deepEqual((await app.screen({ id: "", name: "Davi" }).call("cronologia/lembrar/people")).map((p) => p.me), [false, false, false]);
  });

  it("o aviso de teste vai para a pessoa dita, e o do placar para a do login", async () => {
    const [alert, score] = [spy(home, "testAlert", { n: 1 }), spy(home, "testScoreReminder")];
    assert.deepEqual(await ana.call("cronologia/notify/test", { person: "person.beto" }), { n: 1 });
    await ana.call("cronologia/notify/test");
    await ana.call("cronologia/score/remind_test");
    assert.deepEqual([args(alert), args(score)], [[["person.beto"], [""]], [["Ana"]]]);
  });
});

describe("As informações médicas dos remédios", () => {
  const INFO = { resumo: "Baixa a pressão." };
  const list = async () => Object.fromEntries(Object.entries((await ana.call("cronologia/med_info/list")).items).map(([k, v]) => [k, [v.nome, v.quem, v.em]]));
  const clean = () => (store.data.med_info = {});
  const NOW = "2027-03-10T15:00:00.000Z";

  it("o que a IA trouxe fica guardado pelo nome e por quem toma, com o perfil da pessoa", async () => {
    clean();
    store.setApp({ people: { Ana: { perfil: "mulher", nasc: "1990-05-10" } }, ai_off: false });
    const ask = mock.method(context.ai, "medInfo", async () => ({ info: INFO, provider: "ai_task.casa" }));
    const out = await ana.call("cronologia/med_info/fetch", { nome: "Losartana", quem: "Ana" });
    assert.deepEqual([out.key, out.provider, out.info.nome, out.info.quem, out.info.perfil, out.info.em], ["losartana|ana", "ai_task.casa", "Losartana", "Ana", "mulher", NOW]);
    assert.equal(ask.mock.calls[0].arguments[0].perfil, "mulher");
    assert.deepEqual(await list(), { "losartana|ana": ["Losartana", "Ana", NOW] });
    clean();
    await ana.call("cronologia/med_info/fetch", { nome: "Losartana", quem: "Ana", salvar: false });
    assert.deepEqual(await list(), {});
  });

  it("com o Usar IA desligado, nenhuma pergunta sai", async () => {
    const ask = spy(context.ai, "medInfo", {});
    store.setApp({ ai_off: true });
    await refused(ana.call("cronologia/med_info/fetch", { nome: "Losartana" }), null, "ai_off");
    assert.equal(ask.mock.callCount(), 0);
    store.setApp({ ai_off: false });
  });

  it("o que a pessoa escreve: o nome e quem toma, da janela ou de dentro das informações", async () => {
    clean();
    const save = (msg) => ana.call("cronologia/med_info/save", msg).then((r) => [r.key, r.info.nome, r.info.quem]);
    assert.deepEqual(await save({ nome: " Losartana ", quem: " Ana ", info: { ...INFO, nome: "Outro", quem: "Beto" } }), ["losartana|ana", "Losartana", "Ana"]);
    assert.deepEqual(await save({ key: "vitamina c|beto", nome: 7, info: { ...INFO, nome: "Vitamina C", quem: "Beto" } }), ["vitamina c|beto", "Vitamina C", "Beto"]);
    assert.deepEqual(await save({ key: "", nome: "Zinco", info: INFO }), ["zinco|", "Zinco", ""]);
    assert.deepEqual(await save({ key: 9, nome: "Ferro", quem: "Davi", info: INFO }), ["ferro|davi", "Ferro", "Davi"]);
    await refused(ana.call("cronologia/med_info/save", { nome: "Nada" }), "informações médicas inválidas");
    assert.deepEqual(Object.keys(await list()).sort(), ["ferro|davi", "losartana|ana", "vitamina c|beto", "zinco|"]);
  });

  it("apagar: pela chave ou pelo nome e quem toma; o que não há, diz que não", async () => {
    clean();
    for (const nome of ["Losartana", "Zinco", "Ferro"]) await ana.call("cronologia/med_info/save", { nome, quem: "Ana", info: INFO });
    const remove = (msg) => ana.call("cronologia/med_info/delete", msg);
    assert.deepEqual(await remove({ key: "losartana|ana", nome: "Zinco", quem: "Ana" }), { ok: true, key: "losartana|ana" });
    assert.deepEqual(await remove({ key: "", nome: "Zinco", quem: "Ana" }), { ok: true, key: "zinco|ana" });
    assert.deepEqual(await remove({ key: 3, nome: "Ferro", quem: "Ana" }), { ok: true, key: "ferro|ana" });
    assert.deepEqual(await remove({}), { ok: false, key: "|" });
    assert.deepEqual(await list(), {});
  });
});

describe("Quanto resta do remédio", () => {
  const save = (msg) => ana.call("cronologia/estoque/save", msg);
  const sum = (msg) => ana.call("cronologia/estoque/soma", { nome: "Losartana", quem: "Ana", ...msg });
  const has = () => (store.data.estoque["losartana|ana"] || {}).tem;

  it("o que há em casa; vazio para de contar, e zero é zero", async () => {
    store.data.estoque = {};
    assert.deepEqual(await save({ nome: " Losartana ", quem: " Ana ", tem: 20, sai: 1 }), { tem: 20 });
    assert.deepEqual(Object.values(store.data.estoque).map((e) => [e.nome, e.quem, e.tem, e.sai]), [["Losartana", "Ana", 20, 1]]);
    assert.deepEqual(await save({ nome: "Losartana", quem: "Ana", tem: 0 }), { tem: 0 });
    for (const tem of ["", null]) {
      await save({ nome: "Losartana", quem: "Ana", tem: 5 });
      assert.deepEqual(await save({ nome: "Losartana", quem: "Ana", tem }), { tem: null });
      assert.deepEqual(store.data.estoque, {});
    }
  });

  it("Comprei mais soma, e o Desfazer tira", async () => {
    await save({ nome: "Losartana", quem: "Ana", tem: 20 });
    assert.deepEqual(await sum({ n: 30 }), { tem: 50 });
    assert.deepEqual(await sum({ n: -30 }), { tem: 20 });
    assert.deepEqual(await sum({ n: "0.5" }), { tem: 20.5 });
    assert.deepEqual(await sum({ n: -0.5 }), { tem: 20 });
    for (const n of [0, "duas", undefined, 1e9]) await refused(sum({ n }), "Escreva quantos você comprou, só o número.");
    assert.equal(has(), 20);
    await refused(sum({ quem: "Beto", n: 1 }), "Esse remédio não está sendo contado. Preencha Tenho em casa.", "not_found");
    await refused(ana.call("cronologia/estoque/soma", { n: 1 }), null, "not_found");
  });

  it("a lista de compras: só o remédio que é contado, pelo nome sem acento", async () => {
    const move = spy(wiring.purchases, "muda", { ok: true });
    const { index } = home;
    home.index = { ...index, estoque: [{ nome: "Ácido fólico" }] };
    assert.deepEqual(await ana.call("cronologia/estoque/lista", { nome: " acido folico " }), { ok: true });
    await ana.call("cronologia/estoque/lista", { nome: "Ácido fólico", por: false, desfazer: true });
    assert.deepEqual(args(move), [["acido folico", true, false], ["Ácido fólico", false, true]]);
    await refused(ana.call("cronologia/estoque/lista", { nome: "Zinco" }), null, "not_found");
    await refused(ana.call("cronologia/estoque/lista", { nome: 5 }), null, "not_found");
    for (const none of [{ ...index, estoque: undefined }, null]) {
      home.index = none;
      await refused(ana.call("cronologia/estoque/lista", { nome: "Zinco" }), null, "not_found");
    }
    home.index = index;
    assert.equal(move.mock.callCount(), 2);
  });
});

describe("A diarista, os carros, as medidas e os sensores", () => {
  it("a guia do mês: paga, a não ser que a tela diga que não", async () => {
    const paid = spy(home.diarista, "guidePaid");
    for (const msg of [{ mes: "2027-02" }, { mes: "2027-02", paga: false }, {}]) await ana.call("cronologia/diarista/guia", msg);
    assert.deepEqual(args(paid), [["2027-02", true], ["2027-02", false], ["", true]]);
  });

  it("os carros", async () => {
    const spies = Object.fromEntries(["salva", "apaga", "volta", "notesDown", "tira", "sensores"].map((n) => [n, spy(home.carros, n, { n })]));
    assert.deepEqual(await ana.call("cronologia/carros/salva", { carro: { nome: "Aurora" } }), { carro: { n: "salva" } });
    await ana.call("cronologia/carros/salva");
    for (const type of ["apaga", "volta"]) assert.deepEqual([await ana.call(`cronologia/carros/${type}`, { carro: "c1" }), await ana.call(`cronologia/carros/${type}`)], [{ carro: { n: type } }, { carro: { n: type } }]);
    assert.deepEqual(await ana.call("cronologia/carros/anota", { carro: "c1", km: 52000, em: "2027-03-09" }), { n: "notesDown" });
    await ana.call("cronologia/carros/anota");
    assert.deepEqual(await ana.call("cronologia/carros/tira", { carro: "c1", em: "2027-03-09" }), { leitura: { n: "tira" } });
    await ana.call("cronologia/carros/tira");
    assert.deepEqual(await ana.call("cronologia/carros/sensores"), { sensores: { n: "sensores" } });
    assert.deepEqual(Object.fromEntries(Object.entries(spies).map(([k, s]) => [k, args(s)])), {
      salva: [[{ nome: "Aurora" }], [{}]],
      apaga: [["c1"], [""]],
      volta: [["c1"], [""]],
      notesDown: [["c1", { km: 52000, em: "2027-03-09" }], ["", { km: undefined, em: undefined }]],
      tira: [["c1", "2027-03-09"], ["", ""]],
      sensores: [[]],
    });
  });

  it("as medidas de uma pessoa; a que não é uma medida chega vazia, e a regra recusa", async () => {
    const spies = Object.fromEntries(["de", "notesDown", "apaga", "sensoresPara"].map((n) => [n, spy(home.medidas, n, [n])]));
    await ana.call("cronologia/medidas/lista", { quem: "Ana" });
    await ana.call("cronologia/medidas/lista");
    await ana.call("cronologia/medidas/anota", { quem: "Ana", medida: { t: "pressao", v: 12, w: 8, em: "2027-03-10T08:00", id: "m1", outro: 1 } });
    const empty = { t: undefined, v: undefined, w: undefined, em: undefined, id: undefined };
    for (const medida of [undefined, null, "12 por 8"]) await ana.call("cronologia/medidas/anota", { medida });
    await ana.call("cronologia/medidas/apaga", { quem: "Ana", medida: "m1" });
    await ana.call("cronologia/medidas/apaga");
    for (const grupo of ["medidas", "sono"]) await ana.call("cronologia/sensores/lista", { grupo });
    await refused(ana.call("cronologia/sensores/lista", { grupo: "luz" }), "Grupo inválido");
    assert.deepEqual(Object.fromEntries(Object.entries(spies).map(([k, s]) => [k, args(s)])), {
      de: [["Ana"], [""]],
      notesDown: [["Ana", { t: "pressao", v: 12, w: 8, em: "2027-03-10T08:00", id: "m1" }], ["", empty], ["", empty], ["", empty]],
      apaga: [["Ana", "m1"], ["", ""]],
      sensoresPara: [["medidas"], ["sono"]],
    });
  });
});

describe("Os voos", () => {
  it("o voo novo é buscado na hora só com a chave e dentro da janela dele", async () => {
    const add = spy(wiring.flights, "adicionar", { id: "v1" });
    const read = mock.method(wiring.flights, "refreshFlight", async () => {});
    spy(wiring.flights, "estado", { voos: [] });
    const conditions = { key: "", inside: true };
    mock.method(wiring.flights, "chave", () => conditions.key);
    mock.method(wiring.flights, "_activeInDialog", () => conditions.inside);
    const create = () => ana.call("cronologia/voos/adicionar", { codigo: "XX1234", data: "2027-03-11", nota: "Ana chega", outro: 1 });
    assert.deepEqual(await create(), { voos: [] });
    Object.assign(conditions, { key: "chave-de-teste", inside: false });
    await create();
    assert.equal(read.mock.callCount(), 0);
    conditions.inside = true;
    await create();
    assert.deepEqual([args(read), args(add)[0]], [[["v1", { forcar: true }]], [{ codigo: "XX1234", data: "2027-03-11", nota: "Ana chega" }]]);
  });

  it("atualizar um ou todos, e remover pelo id ou pelo código", async () => {
    const [one, all, remove] = [spy(wiring.flights, "refreshFlight"), spy(wiring.flights, "refreshAll"), spy(wiring.flights, "remover")];
    await ana.call("cronologia/voos/atualizar", { voo_id: 7 });
    await ana.call("cronologia/voos/atualizar");
    await ana.call("cronologia/voos/remover", { voo_id: "v1", codigo: "XX1234" });
    await ana.call("cronologia/voos/remover", { codigo: "XX1234" });
    assert.deepEqual([args(one), args(all), args(remove)], [[["7", { forcar: true }]], [[{ forcar: true }]], [["v1"], ["XX1234"]]]);
  });
});

describe("Os pontos", () => {
  it("cada pedido chega inteiro à regra", async () => {
    const names = ["reassign", "extraPoints", "demerit", "removePoints", "scoreLog", "restorePoints"];
    const spies = Object.fromEntries(names.map((n) => [n, spy(home, n, [n])]));
    Object.assign(spies, Object.fromEntries(["setPrizes", "setReward", "setDelivered"].map((n) => [n, spy(store, n)])));
    const all = async (type, full) => (await ana.call(`cronologia/score/${type}`, full), await ana.call(`cronologia/score/${type}`));
    await all("reassign", { key: "k", who: "Beto" });
    await all("extra", { who: "Beto", points: 5, title: "Ajudou" });
    await all("demerit", { demerit: "d1", who: "Beto" });
    await all("remove", { key: "k" });
    await all("log", { before: "b", limit: 20, from: "2027-03-01", to: "2027-03-10" });
    await all("restore", { key: "k" });
    await all("prizes", { period: "p", shared: "Pizza", per: { Ana: "Cinema" } });
    await all("reward", { period: "p", text: "Pizza" });
    await all("delivered", { period: "p", delivered: 1 });
    const no = undefined;
    assert.deepEqual(Object.fromEntries(Object.entries(spies).map(([k, s]) => [k, args(s)])), {
      reassign: [["k", "Beto"], ["", ""]],
      extraPoints: [["Beto", 5, "Ajudou"], ["", no, no]],
      demerit: [["d1", "Beto"], ["", ""]],
      removePoints: [["k"], [""]],
      scoreLog: [["b", 20, "2027-03-01", "2027-03-10"], [no, no, no, no]],
      restorePoints: [["k"], [""]],
      setPrizes: [["p", "Pizza", { Ana: "Cinema" }], ["", no, no]],
      setReward: [["p", "Pizza"], ["", no]],
      setDelivered: [["p", true], ["", false]],
    });
  });
});

describe("As tarefas do ResolvIA", () => {
  const OFF = "A integração com o ResolvIA está desligada em Mais › Configurações › Integrações.";
  const LIST = "todo.casa";

  it("com a integração desligada, nada é criado, trazido nem marcado", async () => {
    store.setApp({ resolvia_on: false });
    const all = [spy(wiring.allItems, "add"), spy(wiring.allItems, "setDone"), spy(home, "bring")];
    for (const type of ["add", "bring", "set"]) await refused(ana.call(`cronologia/todo/${type}`, { entity_id: LIST, task: { summary: "Varrer" } }), OFF, "resolvia_off");
    assert.deepEqual(all.map((s) => s.mock.callCount()), [0, 0, 0]);
  });

  it("a tarefa nova; o cômodo, o equipamento e o prazo vão à parte, só quando há", async () => {
    store.setApp({ resolvia_on: true });
    let added = {};
    const add = mock.method(wiring.allItems, "add", async () => added);
    const tell = spy(home, "paraResolvia");
    const create = (task) => ana.call("cronologia/todo/add", { entity_id: LIST, task });
    await create({ summary: " Varrer ", date: "2027-03-11", time: "10:00", description: "canto", outro: 1 });
    assert.deepEqual([args(add), args(tell)], [[[LIST, { summary: " Varrer ", date: "2027-03-11", time: "10:00", description: "canto" }]], []]);
    await create({ summary: " Varrer ", room: "sala", equip: "asp-001" });
    await create({ summary: "Varrer", rooms: ["sala", "sala", "cozinha"], equips: ["asp-001", "rod-002"] });
    await create({ summary: "Varrer", rooms: ["sala dos fundos", "", null, "x".repeat(65), "x".repeat(64)], equips: [null, "a/b"] });
    added = { prazo: "2027-03-12" };
    await create({ summary: "Varrer" });
    const base = { entity_id: LIST, tarefa: "Varrer", origem: "CronologIA" };
    assert.deepEqual(args(tell), [
      ["resolvia_comodo", { ...base, comodo: "sala", equipamento: "asp-001" }],
      ["resolvia_comodo", { ...base, comodo: ["sala", "cozinha"], equipamento: ["asp-001", "rod-002"] }],
      ["resolvia_comodo", { ...base, comodo: "x".repeat(64) }],
      ["resolvia_comodo", { ...base, prazo: "2027-03-12" }],
    ]);
    await ana.call("cronologia/todo/add");
    assert.deepEqual(args(tell).at(-1), ["resolvia_comodo", { entity_id: "", tarefa: "", origem: "CronologIA", prazo: "2027-03-12" }]);
  });

  it("trazer uma lista: tira da lista de lá, a não ser que a tela diga que não", async () => {
    const [see, bring] = [spy(home, "bringPreview", []), spy(home, "bring", {})];
    await ana.call("cronologia/todo/bring_preview", { entity_id: LIST });
    await ana.call("cronologia/todo/bring_preview");
    await ana.call("cronologia/todo/bring", { entity_id: LIST, calendar: "calendar.casa", uids: ["a"] });
    await ana.call("cronologia/todo/bring", { remove: false });
    assert.deepEqual([args(see), args(bring)], [[[LIST], [""]], [[{ entity_id: LIST, calendar: "calendar.casa", uids: ["a"], remove: true }], [{ entity_id: "", calendar: "", uids: undefined, remove: false }]]]);
  });

  it("marcar: os pontos vão para quem a tela diz ou, sem ela, para a pessoa do login; sem pontos, para ninguém", async () => {
    let points = 3;
    const done = spy(wiring.allItems, "setDone");
    spy(wiring.allItems, "summaryOf", "Varrer");
    mock.method(wiring.allItems, "pointsOf", () => points);
    const give = spy(home, "todoPoints", { deu: 3 });
    const set = (msg, who = ana) => who.call("cronologia/todo/set", { entity_id: LIST, uid: "t1", ...msg });
    assert.deepEqual(await set({ done: 1, who: "Beto" }), { deu: 3 });
    await set({ done: true });
    await set({}, guest);
    points = 0;
    assert.equal(await set({ done: true }), null);
    assert.deepEqual(args(give), [[LIST, "t1", "Varrer", 3, true, "Beto"], [LIST, "t1", "Varrer", 3, true, "Ana"], [LIST, "t1", "Varrer", 3, false, ""]]);
    assert.deepEqual(args(done).map((a) => a[2]), [true, true, false, true]);
  });
});

describe("Quem administra", () => {
  const AUTH = [{ id: "u-ana", is_owner: false, group_ids: ["system-admin"] }, { id: "u-beto", is_owner: false, group_ids: ["system-users"] }];
  const ONLY = ["cronologia/versions/restore", "cronologia/backups/restore", "cronologia/data/reset", "cronologia/voos/chave", "cronologia/football/key"];

  it("restaurar, começar do zero e as chaves: quem não administra não faz", async () => {
    app.answers["config/auth/list"] = () => AUTH;
    const beto = app.screen({ id: "u-beto", name: "Beto" });
    const keys = [spy(wiring.flights, "saveKey", { ok: 1 }), spy(wiring.football, "saveKey", { ok: 1 })];
    for (const type of ONLY) await assert.rejects(beto.call(type, { key: "chave-de-teste", name: "x" }), { code: "unauthorized" }, type);
    for (const type of ONLY.slice(3)) await assert.rejects(beto.call(type, { key: "chave-de-teste" }), { message: "Só quem administra muda as chaves e as contas da casa." });
    assert.deepEqual(keys.map((s) => s.mock.callCount()), [0, 0]);
    for (const type of ONLY.slice(3)) assert.deepEqual(await ana.call(type, { key: "chave-de-teste" }), { ok: 1 });
    assert.deepEqual(keys.map(args), [[["chave-de-teste"]], [["chave-de-teste"]]]);
  });

  it("sem a resposta do Home Assistant, ou com ele fora, ninguém faz", async () => {
    app.answers["config/auth/list"] = () => null;
    await assert.rejects(ana.call("cronologia/data/reset"), { code: "unavailable" });
    context.ha.ready = false;
    await assert.rejects(ana.call("cronologia/data/reset"), { code: "ha_fora", message: "Sem conexão com o Home Assistant. Tente de novo." });
    context.ha.ready = true;
  });
});

describe("A tela aberta", () => {
  it("o ping, um pedido que não existe e deixar de acompanhar", async () => {
    assert.equal(await ana.call("ping"), "pong");
    for (const type of ["cronologia/inventado", "toString"]) await assert.rejects(ana.call(type), { code: "unknown_command" });
    const screen = app.screen();
    await screen.call("cronologia/subscribe_calendars"); // o pedido número 1
    await screen.call("unsubscribe_events", { subscription: 1 });
    app.calendars.setCalState("calendar.casa", { entity_id: "calendar.casa", state: "on", attributes: {} });
    assert.deepEqual(screen.events(), []);
    await assert.rejects(screen.call("unsubscribe_events", { subscription: 1 }), { code: "not_found" });
  });

  it("abrir: o que já se sabe vem junto, e a pessoa é a do login", async () => {
    app.answers["config/entity_registry/list_for_display"] = () => ({ entities: [] });
    app.answers["config/device_registry/list"] = () => [];
    mock.method(context.ai, "status", async () => Promise.reject(new Error("sem resposta")));
    const out = await ana.call("cronologia/bootstrap");
    assert.deepEqual(out.user, { id: "u-ana", name: "ana.da.casa", person: "Ana" });
    assert.equal(out.time_zone, process.env.TZ || null);
    assert.deepEqual(out.ai, { ready: false, images: false, entities: [], reason: "sem resposta" });
    assert.deepEqual(Object.keys(out.states).sort(), ["calendar.casa", "calendar.remedios"]);
  });

  it("o Agora chega na hora quando já está pronto; sem ele, é pedido", async () => {
    spy(wiring.gerencia, "refresh", Promise.resolve());
    const changed = spy(home, "changed");
    const screen = app.screen();
    await screen.call("cronologia/home/subscribe");
    assert.deepEqual([screen.events().length, changed.mock.callCount()], [1, 0]);
    const { index } = home;
    home.index = null;
    const other = app.screen();
    await other.call("cronologia/home/subscribe");
    assert.deepEqual([other.events().length, changed.mock.callCount()], [0, 1]);
    home.index = index;
  });

  it("o que a pessoa faz fica com o nome dela no Extrato", async () => {
    const { actor } = await import("../rootfs/app/helpers/actor.js");
    const seen = [];
    mock.method(home, "extraPoints", () => seen.push(actor().by));
    await ana.call("cronologia/score/extra", {});
    await app.screen({ id: "u-tia", name: "Tia Aurora" }).call("cronologia/score/extra", {});
    await guest.call("cronologia/score/extra", {});
    assert.deepEqual(seen, ["Ana", "Tia", ""]);
  });
});

describe("A IA pela tela", () => {
  it("a Conversa, só com o Usar IA ligado", async () => {
    const chat = spy(context.ai, "chat", { reply: "Oi" });
    assert.deepEqual(await ana.call("cronologia/ai/chat", { messages: [1], context: { tela: "agora" } }), { reply: "Oi" });
    store.setApp({ ai_off: true });
    await refused(ana.call("cronologia/ai/chat", { messages: [1] }), null, "ai_off");
    store.setApp({ ai_off: false });
    assert.deepEqual(args(chat), [[{ messages: [1], context: { tela: "agora" } }]]);
  });

  it("a Memória da IA guarda quem contou, e apaga", async () => {
    await app.screen({ id: "u-ana", name: "Ana" }).call("cronologia/memoria_ia/add", { texto: "A Aurora não come amendoim." });
    const kept = async () => JSON.stringify(await ana.call("cronologia/memoria_ia/get"));
    assert.match(await kept(), /A Aurora não come amendoim\..*"quem":"Ana"/);
    const { lista: list } = await ana.call("cronologia/memoria_ia/get");
    await ana.call("cronologia/memoria_ia/del", { frase: list[0].id });
    assert.doesNotMatch(await kept(), /amendoim/);
  });
});

describe("O futebol", () => {
  it("os times da liga escolhida, e o estado depois de conferir as ligas", async () => {
    const [refresh, teams] = [spy(wiring.football, "refreshLeagues"), spy(wiring.football, "listTeams", [])];
    spy(wiring.football, "state", { on: true });
    assert.deepEqual(await ana.call("cronologia/football/state"), { on: true });
    await ana.call("cronologia/football/teams", { league: "BSA" });
    await ana.call("cronologia/football/teams");
    assert.deepEqual([refresh.mock.callCount(), args(teams)], [1, [["BSA"], [""]]]);
  });
});
