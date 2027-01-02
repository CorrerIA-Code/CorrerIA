// services/lists.js: as listas do Home Assistant como o servidor as vê (as que respondem, as de cada um, as de compras), o que acontece quando uma muda, e a
// que trocou de endereço. Casa inventada.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { done, open, openServer } from "./_server.mjs";
import { flushPromises, local } from "./_helpers.mjs";

const HOME = "todo.casa";
const ALEXA = "todo.alexa";
const ALERTS = "todo.alertas";
const s = await openServer();
const { context: c, store, lists } = s;
const clock = { now: Date.now() };
lists.recurring.now = () => clock.now;

beforeEach(() => {
  for (const id of [...c.todoStates.keys()]) lists.setTodoState(id, null);
  lists.syncItemSubs();
  store.data.prefs = { lists: {}, app: {} };
  Object.assign(store.data, { points: {}, rules: {}, dues: {}, notas: {}, quem: {}, ids: {} });
  s.list(HOME, "Casa", 127, [open("h1", "Varrer"), open("h2", "Podar")]);
  s.list(ALEXA, "Alexa", 7, [open("a1", "Pagar a luz"), open("a2", "Leite")]);
  s.sent.length = 0;
});

describe("as listas para o aviso e para as ferramentas", () => {
  const info = (id) => lists.dueLists().get(id);

  it("com o nome da casa, o que aceita e quem ficou com cada tarefa; sem nome, o endereço", () => {
    store.setListPrefs(HOME, { name: "Nossa casa", color: "azul" });
    store.putInTasks("quem", [{ entity_id: HOME, summary: "Varrer", valor: "Beto" }]);
    lists.setTodoState("todo.nova", { entity_id: "todo.nova", state: "0", attributes: {} });
    assert.deepEqual(info(HOME), { name: "Nossa casa", features: 127, prefs: { name: "Nossa casa", color: "azul" }, quem: null });
    assert.deepEqual([info(ALEXA).name, info("todo.nova")], ["Alexa", { name: "todo.nova", features: 0, prefs: {}, quem: null }]);
    store.data.prefs.app.dividir_on = true;
    assert.deepEqual([info(HOME).quem, info(ALEXA).quem], [{ varrer: "Beto" }, undefined]);
    lists.setTodoState("todo.nova", null);
  });

  it("o dono da lista só vale com o De quem é ligado", () => {
    store.setListPrefs(HOME, { owner: "Ana" });
    assert.equal(info(HOME).prefs.owner, "");
    store.data.prefs.app.owners_on = true;
    assert.equal(info(HOME).prefs.owner, "Ana");
  });

  it("a que não responde fica de fora, e o aviso do dia espera por ela", () => {
    const missing = () => lists.dueAlert.missing().map((l) => l.name);
    assert.deepEqual(missing(), []);
    for (const state of ["unavailable", "unknown"]) {
      s.state("todo.trabalho", "Trabalho", undefined, state);
      assert.deepEqual([[...lists.dueLists().keys()], missing()], [[HOME, ALEXA], ["Trabalho"]], state);
    }
    s.state("todo.trabalho", "Trabalho", 127, "2"); // respondeu, mas as tarefas ainda não vieram
    assert.deepEqual(missing(), ["Trabalho"]);
    lists.syncItemSubs();
    s.show("todo.trabalho", []); // vazia, com duas pendentes contadas: ainda abrindo
    assert.deepEqual(missing(), ["Trabalho"]);
    store.setListPrefs("todo.trabalho", { hidden: true });
    assert.deepEqual(missing(), [], "a oculta não avisa");
    store.setListPrefs("todo.trabalho", { hidden: false, dates_info: true });
    assert.deepEqual(missing(), [], "a de datas que são só informação também não");
  });

  it("a lista de compras: a do carrinho, ou a que o nome diz; outro ícone manda mais que o nome", async () => {
    s.state("todo.feira", "Feira", 127);
    s.state("todo.farmacia", "Farmácia", 127, "unavailable");
    s.state("todo.mercado", "Mercado", 127, "unknown");
    store.setListPrefs(HOME, { icon: "shopping-cart" });
    store.setListPrefs("todo.mercado", { icon: "car" });
    const rows = Object.fromEntries((await lists.toolLists()).map((l) => [l.id, [l.compras, l.unavailable]]));
    assert.deepEqual(rows, { [HOME]: [true, false], [ALEXA]: [false, false], "todo.feira": [true, false], "todo.farmacia": [false, true], "todo.mercado": [false, true] });
  });

  it("o nome do aparelho sai da frente do nome da lista, e o Home Assistant é perguntado uma vez só", async () => {
    s.answers["config/entity_registry/list_for_display"] = { entities: [{ ei: "todo.eco", di: "d1", en: "Lista de tarefas" }, { ei: HOME }] };
    s.answers["config/device_registry/list"] = [{ id: "d1", name: "Echo Dot", name_by_user: "Alexa da sala" }, { id: "d2", name: "Lâmpada" }];
    s.state("todo.eco", "Alexa da sala tarefas", 7);
    lists.registryState.cache = null;
    lists.registries.at = 0;
    s.sent.length = 0;
    for (let k = 0; k < 2; k++) assert.equal((await lists.lookOfLists()).get("todo.eco").name, "Tarefas");
    for (let k = 0; k < 2; k++) assert.deepEqual((await lists.registry()).devices, { d1: { id: "d1", name: "Echo Dot", name_by_user: "Alexa da sala" } });
    assert.equal(s.sent.filter((m) => m.type === "config/device_registry/list").length, 2, "uma vez para os nomes, outra para a tela");
  });
});

describe("criar uma lista no Home Assistant", () => {
  const create = async (t, regs) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    let asked = 0;
    s.answers["config/entity_registry/list"] = () => regs(++asked);
    t.mock.method(globalThis, "fetch", async (url) => Response.json(String(url).endsWith("/flow") ? { flow_id: "f1" } : { type: "create_entry", result: { entry_id: "e1" } }));
    let id;
    const made = lists.createList("Viagem").then((x) => (id = x));
    for (let k = 0; k < 40 && id === undefined; k++) {
      await flushPromises();
      t.mock.timers.tick(300);
    }
    if (id === undefined) return ["não acabou", asked];
    return [await made, asked];
  };
  it("espera ela aparecer, e desiste depois de 10 vezes", async (t) => {
    assert.deepEqual(await create(t, (n) => (n < 3 ? [] : [{ config_entry_id: "e1", entity_id: "todo.viagem" }])), ["todo.viagem", 3]);
  });
  it("a que não aparece não segura a resposta para sempre", async (t) => {
    assert.deepEqual(await create(t, () => []), ["", 10]);
  });
});

describe("uma lista que muda", () => {
  it("o nome trocado no Home Assistant chega aos outros módulos na hora", () => {
    s.presence.publishPresence();
    s.state(HOME, "Lar", 127, "2");
    assert.equal(s.published().listas.find((l) => l.id === HOME).nome, "Lar");
  });

  it("a que escreve as próprias datas não ganha o prazo do app; a que parou de escrever, ganha", () => {
    const takes = () => !!c.todoStates.get(ALERTS).attributes.resolvia_prazo;
    s.list(ALERTS, "Alertas", 7, [open("x1", "Luz do banheiro", { due: "2026-12-01" })]);
    assert.equal(takes(), false);
    s.show(ALERTS, [open("x2", "Sensor da porta")]);
    assert.equal(takes(), true);
    assert.equal(!!c.todoStates.get(ALEXA).attributes.resolvia_prazo, true);
  });

  it("sem resposta, as tarefas não perdem há quanto tempo estão na lista", () => {
    const since = structuredClone(c.ages.all()[HOME]);
    assert.deepEqual(Object.keys(since), ["h1", "h2"]);
    for (const state of ["unavailable", "unknown"]) {
      s.state(HOME, "Casa", 127, state);
      s.show(HOME, []);
      assert.deepEqual(c.ages.all()[HOME], since, state);
    }
  });

  it("a repetição fixa conta do prazo que o app guardava, e não do dia em que foi feita", () => {
    clock.now = local(2027, 1, 2, 10).getTime();
    store.setDue(ALEXA, "Pagar a luz", "2027-01-10");
    s.show(ALEXA, [open("a1", "Pagar a luz"), open("a2", "Leite")]);
    lists.recurring.setRule({ entity_id: ALEXA, uid: "a1", summary: "Pagar a luz", tipo: "mes", dia: 10 });
    s.show(ALEXA, [done("a1", "Pagar a luz"), open("a2", "Leite")]);
    assert.equal(Object.values(store.rules)[0].next_due, "2027-02-10");
  });

  it("a rotina que o CronologIA pôs na lista, feita em qualquer tela, avisa o CronologIA", async (t) => {
    t.mock.method(c.scoreboard, "ofCronologia", (id, uid) => (uid === "h2" ? { tipo: "rotina" } : null));
    s.show(HOME, [done("h1", "Varrer"), done("h2", "Podar")]);
    await flushPromises();
    assert.deepEqual(s.sent.filter((m) => m.type === "fire_event").map((m) => [m.event_data.acao, m.event_data.chave]), [["feita", `espelho|${HOME}|h2`]]);
  });
});

describe("quem está na casa e os lugares", () => {
  const zone = (id, name) => ({ entity_id: `zone.${id}`, state: "0", attributes: { friendly_name: name } });
  const states = [...["casa", "alexa"].map((id) => ({ entity_id: `todo.${id}`, state: "2", attributes: { friendly_name: id, supported_features: 127 } })), { entity_id: "person.ana", state: "home", attributes: { friendly_name: "Ana", user_id: "u-ana" } }];

  it("a pessoa fica conhecida; o lugar apagado no mapa sai", async () => {
    s.answers.get_states = [...states, zone("mercado", "Mercado"), zone("escola", "Escola")];
    await lists.loadStates();
    assert.deepEqual([s.snapshots.userPerson("u-ana"), s.alerts.arrive.lista().map((z) => z.nome)], ["Ana", ["Escola", "Mercado"]]);
    s.answers.get_states = [...states, zone("mercado", "Mercado")];
    await lists.loadStates();
    assert.deepEqual(s.alerts.arrive.lista().map((z) => z.nome), ["Mercado"]);
  });
});

describe("a lista que trocou de endereço com o ResolvIA fechado", () => {
  it("o que era dela vai junto; a que foi apagada e a que o Home Assistant não registra ficam como estão", async () => {
    store.data.ids = { r1: "todo.antiga", r2: ALEXA, r9: "todo.apagada" };
    for (const id of ["todo.antiga", ALEXA, "todo.apagada"]) store.setPoints(id, "Varrer", 10);
    s.answers["config/entity_registry/get_entries"] = { [HOME]: { id: "r1" }, [ALEXA]: { id: "r2" }, "todo.sem_registro": null };
    s.suggest = (await import("../rootfs/app/services/suggest-run.js")).suggestion;
    s.suggest.last = null;
    await lists.checkIds();
    assert.deepEqual(Object.keys(store.points).sort(), [ALEXA, "todo.apagada", HOME].sort());
    assert.deepEqual(s.said.of("warn").filter((m) => m.startsWith("Registro das listas")), []);
  });

  it("a sugestão da IA segue a tarefa para o endereço novo", () => {
    s.suggest.last = { at: 1, picks: [{ key: `${HOME}|h1`, why: "Parada há um mês" }, { key: `${ALEXA}|a1`, why: "" }] };
    lists.replaceIds({ [HOME]: "todo.lar" });
    assert.deepEqual(s.suggest.last.picks.map((p) => p.key), ["todo.lar|h1", `${ALEXA}|a1`]);
  });
});

describe("as tarefas que o CronologIA levou", () => {
  it("só a repetição delas sai: a da outra com o mesmo nome e a que ainda espera a tarefa ficam", () => {
    const rule = (id, uid, match) => ({ id, entity_id: HOME, uid, match, summary: match || "Regar", days: 2 });
    store.data.rules = Object.fromEntries([rule("r1", "h1", null), rule("r2", "h2", null), rule("r3", null, "Regar"), rule("r4", null, "Lavar")].map((r) => [r.id, r]));
    assert.equal(lists.removeRepeats({ entity_id: HOME, uids: ["h1"] }, ["Regar"]), 2);
    assert.deepEqual(Object.keys(store.rules), ["r2", "r4"]);
  });
});
