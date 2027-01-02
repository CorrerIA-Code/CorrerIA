// services/lists.js: o que o app guarda de uma tarefa quando a lista não guarda (o prazo e as notas), e o que acontece com isso ao criar, mudar, apagar e
// trazer de volta. Casa inventada.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { done, open, openServer } from "./_server.mjs";

const HOME = "todo.casa"; // aceita tudo
const ALEXA = "todo.alexa"; // nem prazo, nem notas
const GOOGLE = "todo.google"; // prazo, sem notas
const BOARD = "todo.quadro"; // notas, sem prazo
const NOTICES = "todo.avisos"; // só mostra
const [BASIC, DUE, NOTES] = [1 | 2 | 4, 16 | 32, 64];

const s = await openServer();
const { store } = s;
const { appSend, pushDues } = s.lists;
const call = (service, id, service_data, more = {}) => appSend({ type: "call_service", domain: "todo", service, service_data, target: { entity_id: id }, ...more });
/** As tarefas de uma lista como a tela as vê: [nome, prazo, notas]. */
const seen = (id) => s.lists.recurring.items.get(id).map((i) => [i.summary, i.due || "", i.description || ""]);
const deleted = () => s.context.stored.itens;

beforeEach(() => {
  s.context.stored.zerar();
  Object.assign(store.data, { dues: {}, notas: {}, points: {}, rules: {}, photos: {}, anexos: {} });
  s.list(HOME, "Casa", BASIC | DUE | NOTES, []);
  s.list(ALEXA, "Alexa", BASIC, []);
  s.list(GOOGLE, "Google", BASIC | DUE, []);
  s.list(BOARD, "Quadro", BASIC | NOTES, []);
  s.list(NOTICES, "Avisos", 0, []);
  s.sent.length = 0;
});

describe("o que cada lista aceita, e o que o app completa", () => {
  it("o prazo e as notas do app, só no que a lista não aceita e deixa mudar", () => {
    const added = (id) => {
      const { supported_features: f, resolvia_prazo: due, resolvia_notas: notes } = s.context.todoStates.get(id).attributes;
      return [f, !!due, !!notes];
    };
    const all = BASIC | DUE | NOTES;
    assert.deepEqual([HOME, ALEXA, GOOGLE, BOARD, NOTICES].map(added), [[all, false, false], [all, true, true], [all, false, true], [all, true, false], [0, false, false]]);
  });

  it("a tarefa nova: o que a lista aceita vai para ela, e o resto fica no app", async () => {
    const data = { item: "Trocar o filtro", due_date: "2027-01-10", description: "O da cozinha" };
    for (const id of [HOME, ALEXA, GOOGLE, BOARD]) await call("add_item", id, data);
    assert.deepEqual(s.calls("add_item"), [
      { ...data, on: HOME },
      { item: data.item, on: ALEXA },
      { item: data.item, due_date: data.due_date, on: GOOGLE },
      { item: data.item, description: data.description, on: BOARD },
    ]);
    assert.deepEqual(store.dues, { [ALEXA]: { "trocar o filtro": "2027-01-10" }, [BOARD]: { "trocar o filtro": "2027-01-10" } });
    assert.deepEqual(store.notas, { [ALEXA]: { "trocar o filtro": "O da cozinha" }, [GOOGLE]: { "trocar o filtro": "O da cozinha" } });
  });

  it("o prazo com a hora também; e cada tarefa aparece com o que é dela", async () => {
    await call("add_item", ALEXA, { item: "Dentista", due_datetime: "2027-01-10 15:00:00" });
    for (const id of [ALEXA, BOARD]) s.show(id, [open("u1", "Dentista"), open("u2", "Ração", { due: id === ALEXA ? undefined : null })]);
    assert.deepEqual(seen(ALEXA), [["Dentista", "2027-01-10T15:00:00", ""], ["Ração", "", ""]]);
    store.setNote(GOOGLE, "Ração", "A do gato");
    s.show(GOOGLE, [open("u1", "Ração", { due: "2027-02-01" })]);
    assert.deepEqual(seen(GOOGLE), [["Ração", "2027-02-01", "A do gato"]]);
    assert.deepEqual((await appSend({ type: "todo/item/list", entity_id: GOOGLE })).items, undefined, "a resposta sem as tarefas não quebra");
    s.answers["todo/item/list"] = ({ entity_id: id }) => ({ items: s.context.rawItems.get(id) });
    const answered = async (id) => (await appSend({ type: "todo/item/list", entity_id: id })).items.map((i) => [i.due || "", i.description || ""]);
    assert.deepEqual([await answered(ALEXA), await answered(GOOGLE)], [[["2027-01-10T15:00:00", ""], ["", ""]], [["2027-02-01", "A do gato"]]]);
  });

  it("a lista que passou a aceitar prazo e notas mostra só os dela", () => {
    store.setDue(HOME, "Varrer", "2027-01-10");
    store.setNote(HOME, "Varrer", "De antes");
    s.show(HOME, [open("u1", "Varrer")]);
    assert.deepEqual(seen(HOME), [["Varrer", "", ""]]);
  });
});

describe("mudar uma tarefa da lista que não guarda o prazo", () => {
  beforeEach(() => {
    store.setDue(ALEXA, "Leite", "2027-01-10");
    store.setNote(ALEXA, "Leite", "Dois litros");
    s.list(ALEXA, "Alexa", BASIC, [open("a1", "Leite"), open("a2", "Pão")]);
  });

  it("só o prazo: não vai nada para a lista, que o recusaria; e só quem olha essa lista recebe a mudança", async () => {
    const told = [];
    for (const entity of [HOME, ALEXA]) s.context.itemWatchers.add({ entity, id: 1, session: { event: (_, { items }) => told.push([entity, items[0].due]) } });
    await call("update_item", ALEXA, { item: "a1", due_date: "2027-01-12" });
    s.context.itemWatchers.clear();
    assert.deepEqual([s.sent, store.dues, told], [[], { [ALEXA]: { leite: "2027-01-12" } }, [[ALEXA, "2027-01-12"]]]);
    assert.equal(store.noteFor(ALEXA, "Leite"), "Dois litros");
  });

  it("só as notas, ou o que é da lista: o prazo fica", async () => {
    await call("update_item", ALEXA, { item: "a1", description: "Três litros" });
    await call("update_item", ALEXA, { item: "a1", status: "completed" });
    assert.deepEqual([store.dues[ALEXA], store.notas[ALEXA]], [{ leite: "2027-01-10" }, { leite: "Três litros" }]);
    assert.deepEqual(s.calls("update_item"), [{ item: "a1", status: "completed", on: ALEXA }]);
  });

  it("o nome novo leva o prazo e as notas", async () => {
    await call("update_item", ALEXA, { item: "a1", rename: "Leite desnatado" });
    assert.deepEqual([store.dues[ALEXA], store.notas[ALEXA]], [{ "leite desnatado": "2027-01-10" }, { "leite desnatado": "Dois litros" }]);
  });

  it("com outra do mesmo nome na lista, a outra continua com os dela", async () => {
    s.show(ALEXA, [open("a1", "Leite"), open("a2", "Pão"), open("a3", "Leite")]);
    await call("update_item", ALEXA, { item: "a1", rename: "Leite desnatado" });
    assert.deepEqual(store.dues[ALEXA], { leite: "2027-01-10", "leite desnatado": "2027-01-10" });
  });

  it("a que ainda não apareceu na lista guarda o prazo pelo nome", async () => {
    await call("update_item", ALEXA, { item: "Queijo", due_date: "2027-01-20" });
    assert.equal(store.dueFor(ALEXA, "Queijo"), "2027-01-20");
  });

  it("outra igual criada sem prazo não tira o da que já estava", async () => {
    await call("add_item", ALEXA, { item: "Leite" });
    assert.deepEqual([store.dueFor(ALEXA, "Leite"), store.noteFor(ALEXA, "Leite")], ["2027-01-10", "Dois litros"]);
  });

  it("numa lista que veio vazia, a nova não herda o prazo nem as notas de uma que já saiu; mudar a que está lá não os tira", async () => {
    s.show(ALEXA, []);
    await call("update_item", ALEXA, { item: "Leite", status: "completed" });
    assert.deepEqual([store.dueFor(ALEXA, "Leite"), store.noteFor(ALEXA, "Leite")], ["2027-01-10", "Dois litros"]);
    await call("add_item", ALEXA, { item: "Leite" });
    assert.deepEqual([store.dueFor(ALEXA, "Leite"), store.noteFor(ALEXA, "Leite")], [null, null]);
  });
});

describe("apagar uma tarefa", () => {
  it("o que o app guardava dela sai quando ela some da lista, e não antes", async () => {
    store.setPoints(HOME, "Varrer", 10);
    s.show(HOME, [open("h1", "Varrer"), open("h2", "Podar")]);
    await call("remove_item", HOME, { item: ["h1"] });
    s.show(HOME, [open("h1", "Varrer"), open("h2", "Podar"), open("h3", "Lavar")]); // outra mudança chega antes
    assert.equal(store.pointsFor(HOME, "Varrer"), 10);
    s.show(HOME, [open("h2", "Podar"), open("h3", "Lavar")]);
    assert.equal(store.pointsFor(HOME, "Varrer"), 0);
  });

  it("a concluída que vai voltar pela repetição continua com os pontos", async () => {
    store.setPoints(HOME, "Regar", 10);
    s.show(HOME, [open("h1", "Regar"), open("h2", "Podar")]);
    s.lists.recurring.setRule({ entity_id: HOME, uid: "h1", summary: "Regar", days: 3 });
    s.show(HOME, [done("h1", "Regar"), open("h2", "Podar")]);
    await call("remove_item", HOME, { item: ["h1"] });
    s.show(HOME, [open("h2", "Podar")]);
    assert.equal(store.pointsFor(HOME, "Regar"), 10);
  });

  it("as notas e o prazo da lista que não os guarda saem com ela, também quando era a última", async () => {
    const stored = () => [store.dues[ALEXA], store.notas[ALEXA]];
    const both = (name) => (store.setDue(ALEXA, name, "2027-01-10"), store.setNote(ALEXA, name, "De antes"));
    both("Leite");
    s.show(ALEXA, [open("a1", "Leite")]);
    await call("remove_item", ALEXA, { item: ["a1"] });
    s.show(ALEXA, [open("a1", "Leite")]); // outra mudança chega antes
    s.show(ALEXA, []);
    assert.deepEqual(stored(), [undefined, undefined]);
    both("Pão"); // esta já tinha saído da lista; apagada pelo nome, junto com outra
    s.show(ALEXA, [open("a2", "Café")]);
    both("Pão");
    await call("remove_item", ALEXA, { item: ["Pão", "a2"] });
    s.show(ALEXA, []);
    assert.deepEqual(stored(), [undefined, undefined]);
  });

  it("Limpar concluídos leva as notas das concluídas, e só delas", async () => {
    store.setNote(ALEXA, "Leite", "Dois litros");
    s.show(ALEXA, [done("a1", "Leite")]);
    await call("remove_completed_items", ALEXA, {});
    s.show(ALEXA, []);
    assert.deepEqual(store.notas, {});
    store.setNote(ALEXA, "Café", "Do forte");
    s.show(ALEXA, [open("a2", "Café")]);
    await call("remove_completed_items", ALEXA, {});
    s.show(ALEXA, []); // a lista piscou
    assert.deepEqual(store.notas, { [ALEXA]: { cafe: "Do forte" } });
  });

  it("criar ou mudar uma tarefa não apaga as notas das concluídas quando a lista pisca", async () => {
    store.setNote(ALEXA, "Leite", "Dois litros");
    s.show(ALEXA, [done("a1", "Leite")]);
    await call("add_item", ALEXA, { item: "Café" });
    s.show(ALEXA, []);
    assert.equal(store.noteFor(ALEXA, "Leite"), "Dois litros");
  });
});

describe("Apagados", () => {
  const PHOTO = "00112233445566aa.jpg";
  it("guarda tudo da tarefa, com o nome da lista", async () => {
    store.setListPrefs(HOME, { name: "Nossa casa" });
    store.setExternal(HOME, "Trocar o filtro", "Eletricista");
    store.setPoints(HOME, "Trocar o filtro", 15);
    s.show(HOME, [open("h1", "Trocar o filtro", { due: "2027-01-10", description: "O da cozinha" }), open("h2", "Podar")]);
    await call("remove_item", HOME, { item: ["h1"] });
    store.setListPrefs(HOME, { name: null });
    const [{ nome, item, tinha }] = deleted();
    assert.deepEqual([nome, item, tinha.ext, tinha.points], ["Nossa casa", { summary: "Trocar o filtro", description: "O da cozinha", due: "2027-01-10", status: "needs_action" }, "Eletricista", 15]);
    await call("remove_item", HOME, { item: ["h2"] });
    assert.deepEqual([deleted()[0].nome, deleted()[0].tinha.ext], ["Casa", null]);
  });

  it("escrita de novo, sai dos Apagados a do mesmo prazo, com ou sem a hora", async () => {
    for (const due of ["2027-01-10", "2027-01-20", "2027-01-30"]) {
      s.show(HOME, [open("h1", "Ligar para a mãe", { due })]);
      await call("remove_item", HOME, { item: ["h1"] });
      s.show(HOME, []);
    }
    const days = () => deleted().map((x) => x.item.due);
    assert.deepEqual(days(), ["2027-01-30", "2027-01-20", "2027-01-10"]);
    await call("add_item", HOME, { item: "Ligar para a mãe", due_date: "2027-01-20" });
    assert.deepEqual(days(), ["2027-01-30", "2027-01-10"]);
    await call("add_item", HOME, { item: "Ligar para a mãe", due_datetime: "2027-01-10 09:00:00" });
    assert.deepEqual(days(), ["2027-01-30"]);
    await call("update_item", HOME, { item: "Ligar para a mãe", status: "completed" });
    assert.deepEqual(days(), ["2027-01-30"], "mudar uma tarefa não traz a apagada");
    await call("add_item", ALEXA, { item: "Ligar para a mãe", due_date: "2027-01-30" });
    assert.deepEqual(days(), ["2027-01-30"], "a de outra lista não é ela");
  });

  it("o anexo volta com o dia em que veio; o que nunca teve o dia continua sem", async () => {
    const back = async (meta) => {
      store.data.anexos = {};
      store.setPhotos(HOME, "Pagar a luz", [PHOTO]);
      if (meta) store.setAttachmentMeta(PHOTO, meta);
      s.show(HOME, [open("h1", "Pagar a luz")]);
      await call("remove_item", HOME, { item: ["h1"] });
      store.data.anexos = {}; // o app reabriu: o que ninguém usa saiu
      s.show(HOME, []);
      await call("add_item", HOME, { item: "Pagar a luz" });
      return store.attachmentMeta(PHOTO);
    };
    assert.deepEqual(await back({ nome: "conta.jpg", em: 1000 }), { nome: "conta.jpg", em: 1000 });
    assert.deepEqual(await back(null), {});
  });

  it("quem está na lista agora: as tarefas dela; a lista que não respondeu, nenhuma", () => {
    s.show(HOME, [open("h1", "Podar")]);
    assert.deepEqual([s.lists.tasksIn(HOME).map((i) => i.uid), s.lists.tasksIn("todo.nenhuma")], [["h1"], []]);
  });
});
