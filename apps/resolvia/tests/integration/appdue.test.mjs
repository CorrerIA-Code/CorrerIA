// Prazo no ResolvIA. A list whose integration takes no date (here the Alexa Shopping list of the fake Home Assistant: create, delete, update) gets
// deadlines kept by the app, by the name of the task: the screen sees the date features on, the date never reaches Home Assistant (which refuses
// it), the items come with it, a rename takes it along, a task done shows none and has it back when it is opened again, and the other apps keep
// writing to Home Assistant only what it takes.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { Stack, waitFor, items } from "./_harness.mjs";

const SHOP = "todo.notas_da_assistente_shopping_list";
const HOME = "todo.casa";
const svc = (service, service_data, entity_id = SHOP) => ({ domain: "todo", service, service_data, target: { entity_id } });

let stack;
let c;
before(async () => {
  stack = await new Stack().start();
  c = await stack.client({ "x-remote-user-id": "user-ana", "x-remote-user-display-name": "Ana Souza" });
});
after(() => stack && stack.stop());

const byName = async (summary) => (await items(c, SHOP)).find((i) => i.summary === summary);
// what the app saved (it writes a moment after a change)
const saved = () => {
  try {
    return stack.guardado().dues || {};
  } catch {
    return {};
  }
};
const savedIs = (want, what) => waitFor(() => JSON.stringify(saved()[SHOP]) === JSON.stringify(want), { what });

describe("Prazo no ResolvIA: the lists that take no date", () => {
  it("the screen sees the date features on, only in those lists", async () => {
    const b = await c.call("resolvia/bootstrap");
    const shop = b.states[SHOP].attributes;
    assert.equal(shop.supported_features & 48, 48, "date and time");
    assert.equal(shop.resolvia_prazo, true);
    assert.equal(b.states[HOME].attributes.resolvia_prazo, undefined, "a list with dates of its own: as it is");
    assert.equal(b.states[HOME].attributes.supported_features, 127);
  });

  it("a new task with a deadline: Home Assistant gets it without the date, the app keeps it", async () => {
    const sub = await c.subscribe("todo/item/subscribe", { entity_id: SHOP });
    await c.call("call_service", svc("add_item", { item: "Pilhas AA", due_date: "2026-12-01" }));
    const it = await waitFor(() => byName("Pilhas AA"), { what: "the new item" });
    assert.equal(it.due, "2026-12-01", "the item comes with the deadline of the app");
    await savedIs({ "pilhas aa": "2026-12-01" }, "saved by the app");
    await waitFor(() => sub.events.some((e) => (e.items || []).some((i) => i.summary === "Pilhas AA" && i.due === "2026-12-01")), { what: "the screen sees it" });
    assert.deepEqual(stack.presence().prazos_app, { [SHOP]: { "pilhas aa": "2026-12-01" } }, "for the CronologIA");
    assert.ok(stack.presence().sem_prazo.includes(SHOP), "the other apps still write to Home Assistant only what it takes");
    assert.equal(stack.presence().listas.find((l) => l.id === SHOP).prazo, false);
  });

  it("only the date changes (no call to Home Assistant), with a time; a rename takes it along", async () => {
    const it = await byName("Pilhas AA");
    await c.call("call_service", svc("update_item", { item: it.uid, due_datetime: "2026-12-02 15:00:00" }));
    assert.equal((await byName("Pilhas AA")).due, "2026-12-02T15:00:00");
    await c.call("call_service", svc("update_item", { item: it.uid, rename: "Pilhas AAA" }));
    await waitFor(async () => (await byName("Pilhas AAA")) && true, { what: "renamed" });
    assert.equal((await byName("Pilhas AAA")).due, "2026-12-02T15:00:00");
    await savedIs({ "pilhas aaa": "2026-12-02T15:00:00" }, "saved with the new name");
    await c.call("call_service", svc("update_item", { item: it.uid, due_date: null }));
    assert.equal((await byName("Pilhas AAA")).due, undefined, "Sem prazo");
    await c.call("call_service", svc("update_item", { item: it.uid, due_date: "2026-12-05" }));
    assert.equal((await byName("Pilhas AAA")).due, "2026-12-05");
  });

  // The deadline and the notes went to the new name before Home Assistant said yes: refused, or with it away, the task stayed with the old name and
  // without them
  it("2.177.0: a rename that did not go leaves the deadline and the notes where they were", async () => {
    const it = await byName("Pilhas AAA");
    const fromHere = () => [saved()[SHOP], (stack.guardado().notas || {})[SHOP]];
    await c.call("call_service", svc("update_item", { item: it.uid, description: "Duas cartelas" }));
    const was = [{ "pilhas aaa": "2026-12-05" }, { "pilhas aaa": "Duas cartelas" }];
    await waitFor(() => JSON.stringify(fromHere()) === JSON.stringify(was), { what: "saved" });
    // Home Assistant refuses it (a task that is not there), with the name of one that is
    await assert.rejects(c.call("call_service", svc("update_item", { item: "Nada com este nome", rename: "Pilhas AAA" })));
    assert.deepEqual([(await byName("Pilhas AAA")).due, (await byName("Pilhas AAA")).description], ["2026-12-05", "Duas cartelas"]);
    const priceDrops = stack.app.count(/Disconnected from Home Assistant/);
    await stack.fake.stop();
    await waitFor(() => stack.app.count(/Disconnected from Home Assistant/) > priceDrops, { what: "the app sees it go away" });
    await assert.rejects(c.call("call_service", svc("update_item", { item: it.uid, rename: "Pilhas palito" })), { code: "disconnected" });
    await new Promise((r) => setTimeout(r, 600));
    assert.deepEqual(fromHere(), was);
    // the fake starts again with its first lists: the task comes back
    const readItems = stack.app.count(/listas de tarefas encontradas/);
    await stack.startFake();
    await waitFor(() => stack.app.count(/listas de tarefas encontradas/) > readItems, { what: "the app reads the lists again", timeout: 20_000 });
    await c.call("call_service", svc("add_item", { item: "Pilhas AAA", due_date: "2026-12-05" }));
    await waitFor(async () => ((await byName("Pilhas AAA")) || {}).due === "2026-12-05", { what: "the task again" });
  });

  // Until then the task opened again came back without its deadline: Concluir and Desfazer lost it, and in the lists with dates of their own Home
  // Assistant keeps it
  it("2.176.0: a task done shows no deadline; opened again (the Desfazer), it has it back", async () => {
    const sub = await c.subscribe("todo/item/subscribe", { entity_id: SHOP });
    const onScreen = () => ((sub.events.at(-1) || {}).items || []).find((i) => i.summary === "Pilhas AAA") || {};
    const it = await byName("Pilhas AAA");
    await c.call("call_service", svc("update_item", { item: it.uid, status: "completed" }));
    await waitFor(() => !saved()[SHOP], { what: "the deadline goes" });
    assert.equal((await byName("Pilhas AAA")).due, undefined);
    await waitFor(() => JSON.stringify(stack.presence().prazos_app) === "{}", { what: "out of the file of the other apps" });
    await c.call("call_service", svc("update_item", { item: it.uid, status: "needs_action" }));
    await waitFor(() => onScreen().status === "needs_action" && onScreen().due === "2026-12-05", { what: "the screen has it back" });
    assert.equal((await byName("Pilhas AAA")).due, "2026-12-05");
    await savedIs({ "pilhas aaa": "2026-12-05" }, "saved again");
    await c.call("call_service", svc("remove_item", { item: [it.uid] }));
    await waitFor(async () => !(await byName("Pilhas AAA")), { what: "deleted" });
  });

  // Com a lista vazia, nada tirava o prazo da apagada: a de mesmo nome, escrita depois, já nascia atrasada
  it("apagada a única tarefa da lista, a de mesmo nome escrita depois não vem com o prazo nem as notas dela", async () => {
    const ONLY = "todo.so_uma";
    await stack.addList({ entity_id: ONLY, name: "Só uma", features: 15 });
    const all = () => items(c, ONLY);
    await waitFor(async () => ((await c.call("resolvia/bootstrap")).states[ONLY] || { attributes: {} }).attributes.resolvia_prazo === true, { what: "a lista com os prazos do app" });
    const bill = { item: "Pagar o boleto", due_date: "2026-12-10", description: "Na agência" };
    for (const who of ["o app", "outro aparelho"]) {
      await c.call("call_service", svc("add_item", bill, ONLY));
      const it = await waitFor(async () => (await all()).find((i) => i.due && i.description), { what: "a primeira, com o prazo e as notas" });
      if (who === "o app") await c.call("call_service", svc("remove_item", { item: [it.uid] }, ONLY));
      else await stack.servico("remove_item", { item: [it.uid] }, ONLY);
      await waitFor(async () => !(await all()).length, { what: "a lista vazia" });
      await c.call("call_service", svc("add_item", { item: "pagar o boleto" }, ONLY));
      const [again] = await waitFor(async () => ((await all()).length ? all() : null), { what: "a de depois" });
      assert.deepEqual([again.due, again.description], [undefined, undefined], `apagada por ${who}`);
      await c.call("call_service", svc("remove_item", { item: [again.uid] }, ONLY));
      await waitFor(async () => !(await all()).length, { what: "a lista vazia de novo" });
    }
    await stack.removeList(ONLY);
  });

  // A integração que cai por um instante manda a lista vazia: o prazo só sai da que o app apagou mesmo
  it("apagada uma de duas com o mesmo nome, ou recusado o apagar, a lista vazia por um instante não tira o prazo da que ficou", async () => {
    // features: 15, a que deixa apagar; 5, a que não deixa. Nenhuma guarda datas
    for (const [id, features] of [["todo.repetidas", 15], ["todo.sem_apagar", 5]]) {
      await stack.addList({ entity_id: id, name: "Repetidas", features });
      await waitFor(async () => ((await c.call("resolvia/bootstrap")).states[id] || { attributes: {} }).attributes.resolvia_prazo === true, { what: "a lista com os prazos do app" });
      for (let n = 0; n < 2; n++) await c.call("call_service", svc("add_item", { item: "Leite", due_date: "2026-12-10" }, id));
      const [first] = await waitFor(async () => ((await items(c, id)).length === 2 ? items(c, id) : null), { what: "as duas" });
      const remove = c.call("call_service", svc("remove_item", { item: [first.uid] }, id));
      if (features === 15) await remove;
      else await assert.rejects(remove);
      const left = features === 15 ? 1 : 2;
      await waitFor(async () => (await items(c, id)).length === left, { what: "as que ficam" });
      await stack.blinkList(id);
      assert.deepEqual((await items(c, id)).map((i) => i.due), Array(left).fill("2026-12-10"), id);
      await c.call("call_service", svc("update_item", { item: "Leite", due_date: null }, id));
      await waitFor(() => !saved()[id], { what: "sem o prazo, para os testes de baixo" });
      await stack.removeList(id);
    }
  });

  // A fixa feita antes do prazo voltava com o mesmo prazo: o app apagava o prazo antes da conta
  it("2.175.0: a fixed task done before its deadline comes back with the next one, in the Alexa and in the Shopping list", async () => {
    const SHOPPING = "todo.compras_da_casa";
    await stack.addList({ entity_id: SHOPPING, name: "Lista de compras", features: 15 });
    const day = (n) => {
      const d = new Date();
      const t = new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
      return { ymd: `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`, sem: t.getDay() };
    };
    const fromHere3 = day(3);
    const ruleList = await c.subscribe("resolvia/recurring/subscribe");
    const ruleDef = (name) => (ruleList.events.at(-1) ? ruleList.events.at(-1).rules : []).find((r) => r.summary === name);
    for (const [id, name] of [[SHOP, "Levar o reciclável"], [SHOPPING, "Repor o filtro"]]) {
      const finds = async () => (await items(c, id)).find((i) => i.summary === name);
      await waitFor(async () => ((await c.call("resolvia/bootstrap")).states[id] || { attributes: {} }).attributes.resolvia_prazo === true, { what: `${id} com os prazos do app` });
      await c.call("call_service", svc("add_item", { item: name, due_datetime: `${fromHere3.ymd} 08:00:00` }, id));
      const it = await waitFor(async () => ((await finds()) || {}).due && finds(), { what: "the item with its deadline" });
      await c.call("resolvia/recurring/set", { entity_id: id, uid: it.uid, summary: name, tipo: "semana", dias: [fromHere3.sem] });
      await c.call("call_service", svc("update_item", { item: it.uid, status: "completed" }, id));
      const r = await waitFor(() => (ruleDef(name) || {}).completed_at && ruleDef(name), { what: "the rule knows it was done" });
      assert.equal(r.next_due, day(10).ymd, `${id}: a week after its deadline, not the same day again`);
      assert.equal(r.due_time, `${fromHere3.ymd}T08:00:00`, "with its time");
      await c.call("resolvia/recurring/set", { entity_id: id, uid: it.uid, summary: name, days: null });
      await c.call("call_service", svc("remove_item", { item: [it.uid] }, id));
    }
    await stack.removeList(SHOPPING);
  });

  it("a list with dates of its own keeps writing them in Home Assistant", async () => {
    await c.call("call_service", svc("add_item", { item: "Trocar a lâmpada", due_date: "2026-12-03" }, HOME));
    assert.equal((await items(c, HOME)).find((i) => i.summary === "Trocar a lâmpada").due, "2026-12-03");
    assert.equal(saved()[HOME], undefined);
  });

  it("2.59.0: the other apps send the deadline of a new task in resolvia_comodo (prazo), and know which lists take it", async () => {
    const p = stack.presence();
    assert.ok(p.com_prazo_app.includes(SHOP) && !p.com_prazo_app.includes(HOME), "for the CronologIA");
    assert.equal(p.listas.find((l) => l.id === SHOP).prazo_app, true, "for the InventarIA");
    assert.equal(p.listas.find((l) => l.id === HOME).prazo_app, undefined);
    await c.call("call_service", svc("add_item", { item: "Sabão em pó" }));
    await stack.fire("resolvia_comodo", { entity_id: SHOP, tarefa: "Sabão em pó", prazo: "2026-12-12T09:00:00", origem: "CronologIA" });
    await waitFor(async () => ((await byName("Sabão em pó")) || {}).due === "2026-12-12T09:00:00", { what: "the deadline from the event" });
    await stack.fire("resolvia_comodo", { entity_id: HOME, tarefa: "Trocar a lâmpada", prazo: "2026-12-20", origem: "InventarIA" });
    await new Promise((r) => setTimeout(r, 300));
    assert.equal(saved()[HOME], undefined, "a list with dates of its own: the date is in Home Assistant, not here");
    await c.call("resolvia/prefs/set_list", { entity_id: SHOP, prefs: { dates_info: true } });
    await waitFor(() => !stack.presence().com_prazo_app.includes(SHOP) && !stack.presence().listas.find((l) => l.id === SHOP).prazo_app, { what: "Prazos off on the list" });
    await c.call("resolvia/prefs/set_list", { entity_id: SHOP, prefs: { dates_info: null } });
  });

  it("the deadlines go with Começar do zero and survive a restart", async () => {
    await c.call("call_service", svc("add_item", { item: "Detergente", due_date: "2026-12-10" }));
    await stack.restartApp();
    c = await stack.client({ "x-remote-user-id": "u-ana" }); // administra: apaga tudo
    assert.equal((await waitFor(() => byName("Detergente"), { what: "after the restart" })).due, "2026-12-10");
    const out = await c.call("resolvia/data/erase", { confirm: true });
    assert.equal(out.dues, 2, "Sabão em pó and Detergente");
    // Começar do zero takes the items out too
    await waitFor(async () => !(await byName("Detergente")), { what: "the item gone with its deadline" });
  });
});
