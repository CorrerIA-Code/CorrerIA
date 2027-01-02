// O que o servidor sabe da casa em volta das listas: os cômodos e os equipamentos, os consertos, a divisão das tarefas e o Começar do zero
// (services/house.js), as fotos e o backup (services/copies.js) e os lembretes (services/alerts.js). Casa inventada.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { done, open, openServer } from "./_server.mjs";

const HOME = "todo.casa";
const ALEXA = "todo.alexa";
const MIN = 60_000;
const DAY = 86400000;
const s = await openServer();
const { context: c, store, house, wiring } = s;
const person = (id, name, state, phones = []) => ({ entity_id: `person.${id}`, state, attributes: { friendly_name: name, user_id: `u-${id}`, device_trackers: phones.map((p) => `device_tracker.${p}`) } });
const PEOPLE = [person("ana", "Ana", "home", ["celular_da_ana"]), person("beto", "Beto", "not_home", ["celular_do_beto"]), person("davi", "Davi", "unknown"), person("aurora", "Aurora", "unavailable", ["celular_da_aurora"])];

beforeEach(() => {
  store.data.prefs = { lists: {}, app: { rooms_on: true, equips_on: true, bens_on: true } };
  Object.assign(store.data, { rooms: {}, equips: {}, dues: {}, photos: {}, anexos: {}, quem: {}, consertos: [] });
  Object.assign(wiring.inventaria.state, { comodos: [{ id: "sala", nome: "Sala" }, { id: "cozinha", nome: "Cozinha" }], itens: [{ id: "tv", nome: "Televisão", comodo: "sala" }, { id: "fogao", nome: "Fogão", comodo: "cozinha" }] });
  s.list(HOME, "Casa", 127, [open("h1", "Limpar o forno")]);
  s.list(ALEXA, "Alexa", 7, [open("a1", "Ração"), done("a2", "Leite")]);
  s.answers.get_states = PEOPLE;
  s.answers.get_services = { notify: { mobile_app_celular_da_ana: {}, mobile_app_celular_do_beto: {}, mobile_app_celular_da_aurora: {} } };
  s.sent.length = 0;
});

describe("os cômodos e os equipamentos de uma tarefa", () => {
  const OLD = Date.now() - 5 * MIN; // esperou o ResolvIA abrir
  const NEW = Date.now() + MIN;

  it("o cômodo é o do equipamento, e muda com ele; sem os cômodos ligados, nenhum se grava", () => {
    store.setEquip(HOME, "Limpar o forno", "fogao");
    house.roomsFromEquips(HOME, "Limpar o forno");
    assert.deepEqual(store.roomsFor(HOME, "Limpar o forno"), ["cozinha"]);
    store.data.prefs.app.rooms_on = false;
    store.setRoom(HOME, "Limpar o forno", null);
    house.roomsFromEquips(HOME, "Limpar o forno");
    assert.deepEqual(store.roomsFor(HOME, "Limpar o forno"), []);
  });

  it("o que o CronologIA disse da tarefa nova: o cômodo só com os cômodos ligados, e sem falar dele, o de antes fica", () => {
    house.externalRoom({ entity_id: HOME, tarefa: "Limpar o forno", comodo: "sala" }, NEW);
    house.externalRoom({ entity_id: HOME, tarefa: "Limpar o forno", origem: "CronologIA" }, NEW);
    for (const incomplete of [{ entity_id: HOME, comodo: "sala" }, { entity_id: "light.sala", tarefa: "Varrer", comodo: "sala" }]) house.externalRoom(incomplete, NEW);
    assert.deepEqual(store.roomsFor(HOME, "Limpar o forno"), ["sala"]);
    store.data.prefs.app.rooms_on = false;
    house.externalRoom({ entity_id: HOME, tarefa: "Limpar o forno", comodo: "cozinha" }, NEW);
    assert.deepEqual(store.data.rooms, { [HOME]: { "limpar o forno": "sala" } });
  });

  it("o que esperou o ResolvIA abrir só vale para a que está na lista, e o prazo, para a pendente", () => {
    for (const tarefa of ["Ração", "Leite", "Café"]) house.externalRoom({ entity_id: ALEXA, tarefa, comodo: "sala", prazo: "2027-01-20" }, OLD);
    assert.deepEqual([store.data.rooms, store.dues], [{ [ALEXA]: { racao: "sala", leite: "sala" } }, { [ALEXA]: { racao: "2027-01-20" } }]);
  });

  it("os recados que esperam a tarefa: a pendente com esse nome; depois de 10 minutos, basta a lista ter respondido", () => {
    const now = (name, min, list = ALEXA) => s.alerts.messagesLeft.pode("resolvia_comodo", { entity_id: list, tarefa: name }, Date.now() - min * MIN);
    assert.deepEqual([now("Ração", 0), now("Leite", 0), now("Leite", 2), now("Café", 2), now("Café", 11)], [true, false, true, false, true]);
    s.show(HOME, []);
    assert.equal(now("Café", 11, HOME), false, "vazia pode ser um soluço");
    s.show(HOME, [open("h9", "Podar")]);
    assert.equal(now("Podar", 11, HOME), true, "a única da lista também vale");
  });
});

describe("guardar um conserto e lançar o gasto", () => {
  it("o nome do equipamento vai junto; mudar o valor depois de lançado avisa, e a primeira vez não", async (t) => {
    const posted = t.mock.method(c.gerencia, "postEntry", async () => "g1");
    const first = await house.storeRepair({ id: "aaaaaaaa", nome: "Carla", data: "2026-12-10", valor: 250, itens: ["fogao"] }, true);
    assert.deepEqual([posted.mock.calls[0].arguments[1], first.valor_mudou, store.consertos[0].gasto], ["Fogão", undefined, "g1"]);
    const change = (valor, expense) => house.storeRepair({ id: "aaaaaaaa", nome: "Carla", data: "2026-12-10", valor, itens: ["fogao"] }, expense);
    assert.deepEqual([(await change(250, true)).valor_mudou, (await change(300, false)).valor_mudou, (await change(350, true)).valor_mudou], [undefined, undefined, true]);
    assert.equal(posted.mock.callCount(), 1, "o gasto foi uma vez só");
  });
});

describe("dividir as tarefas", () => {
  it("quem tem celular e quem está em casa; o que o Home Assistant não sabe fica sem dizer", async () => {
    assert.deepEqual(await house.splitPeople(), [
      { name: "Ana", phone: true, home: true },
      { name: "Aurora", phone: true, home: null },
      { name: "Beto", phone: true, home: false },
      { name: "Davi", phone: false, home: null },
    ]);
  });

  it("quem só está no placar entra, sem celular", async (t) => {
    t.mock.method(c.scoreboard, "read", () => ({ participantes: ["Vovó"] }));
    assert.deepEqual((await house.splitPeople()).at(-1), { name: "Vovó", phone: false, home: null });
  });

  it("cada um recebe a parte dele no próprio celular, com todas contadas", async () => {
    const of = (quem, n) => Array.from({ length: n }, (_, k) => ({ entity_id: HOME, summary: `${quem} ${k + 1}`, quem }));
    assert.deepEqual(await house.writeSplit([...of("Ana", 11), ...of("Beto", 1), ...of("Davi", 1)], true), []);
    const notes = s.sent.filter((m) => m.domain === "notify").map((m) => [m.service, m.service_data.title, m.service_data.message.split("\n").at(-1)]);
    assert.deepEqual(notes, [
      ["mobile_app_celular_da_ana", "ResolvIA · 🧹 A sua parte: 11 tarefas", "e mais 1"],
      ["mobile_app_celular_do_beto", "ResolvIA · 🧹 A sua parte: 1 tarefa", "• Beto 1"],
    ]);
  });
});

describe("Começar do zero", () => {
  it("só as listas que aparecem, respondem e aceitam as tarefas de volta", async () => {
    const add = (id, features, state) => s.state(id, id, features, state);
    add("todo.so_apaga", 2 | 4);
    add("todo.so_recebe", 1 | 4);
    add("todo.fora", 127, "unavailable");
    add("todo.sem_resposta", 127, "unknown");
    add("todo.oculta", 127);
    store.setListPrefs("todo.oculta", { hidden: true });
    assert.deepEqual((await house.eraseLists()).map((l) => l.entity_id).sort(), [ALEXA, HOME]);
    for (const id of ["so_apaga", "so_recebe", "fora", "sem_resposta", "oculta"]) s.lists.setTodoState(`todo.${id}`, null);
  });

  it("as que o CronologIA pôs na lista são rotinas dele: ficam", async (t) => {
    t.mock.method(c.scoreboard, "mirrored", (id, uid) => (uid === "cr-1" ? { tipo: "rotina" } : null));
    const items = [open("h1", "Varrer"), open("cr-1", "Lavar a louça"), { summary: "Sem id", status: "needs_action" }];
    assert.equal(await house.eraseItems([{ entity_id: HOME, items }, { entity_id: ALEXA, items: [open("cr-1", "Remédio")] }]), 1);
    assert.deepEqual(s.calls("remove_item"), [{ item: ["h1"], on: HOME }]);
  });
});

describe("as fotos e o backup", () => {
  const photo = (n) => `${String(n).repeat(16)}.jpg`;
  const put = (name, daysAgo) => {
    fs.mkdirSync(c.PHOTO_DIR, { recursive: true });
    const full = path.join(c.PHOTO_DIR, name);
    fs.writeFileSync(full, "x");
    const at = new Date(Date.now() - daysAgo * DAY);
    fs.utimesSync(full, at, at);
  };
  const left = () => fs.readdirSync(c.PHOTO_DIR).sort();

  it("ao abrir, só sai a foto sem tarefa e parada há mais de 30 dias", () => {
    for (const [name, days] of [[photo(1), 90], [photo(2), 31], [photo(3), 29], ["leia-me.txt", 90]]) put(name, days);
    store.setPhotos(HOME, "Limpar o forno", [photo(1)]);
    s.copies.sweepPhotos();
    assert.deepEqual(left(), [photo(1), photo(3), "leia-me.txt"]);
  });

  it("a que a pessoa tirou da tarefa sai na hora; a que outra ainda usa, não", () => {
    store.setPhotos(HOME, "Limpar o forno", [photo(1)]);
    s.copies.sweepPhotos([photo(1), photo(3)]);
    assert.deepEqual(left(), [photo(1), "leia-me.txt"]);
  });

  it("o backup diz as listas que ficaram de fora", async () => {
    s.state("todo.fora", "Do trabalho", 127, "unavailable");
    assert.deepEqual((await s.copies.makeBackup()).fora, ["Do trabalho"]);
    s.lists.setTodoState("todo.fora", null);
    assert.deepEqual((await s.copies.makeBackup()).fora, []);
  });
});

describe("o lembrete de uma tarefa", () => {
  const day = (n) => {
    const d = new Date();
    d.setDate(d.getDate() + n);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  };
  const finds = (uid) => s.alerts.remember.acha(`${HOME}:${uid}`);

  it("a linha de baixo diz quando vence; sem os prazos, nada", () => {
    s.show(HOME, [-1, 0, 1, 40, -40].map((n) => open(`d${n}`, `Tarefa ${n}`, { due: day(n) })).concat(open("sem", "Sem prazo"), done("feita", "Feita"), open("hora", "Dentista", { due: `${day(0)}T15:00:00` })));
    const br = (n) => day(n).split("-").reverse().slice(0, 2).join("/");
    assert.deepEqual([-1, 0, 1, 40, -40].map((n) => finds(`d${n}`).mais), ["Venceu ontem", "Vence hoje", "Vence amanhã", `Vence ${br(40)}`, `Venceu ${br(-40)}`]);
    assert.deepEqual([finds("sem"), finds("feita"), finds("hora").mais], [{ nome: "Sem prazo", mais: "" }, null, "Vence hoje às 15:00"]);
    store.data.prefs.app.due_off = true;
    assert.equal(finds("d0").mais, "");
  });

  it("a lista que não respondeu não diz que a tarefa acabou", () => {
    s.show(HOME, []);
    assert.deepEqual([finds("h1"), s.alerts.remember.acha("todo.nenhuma:h1")], [undefined, undefined]);
  });
});
