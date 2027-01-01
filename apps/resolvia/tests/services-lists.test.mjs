// services/lists.js com o servidor de verdade por perto (o store, as repetições e as idades), sem o Home Assistant: o que chega de uma lista.
import { it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { tmpDir } from "./_helpers.mjs";

const dir = tmpDir();
Object.assign(process.env, { DATA_DIR: path.join(dir, "data"), SHARE_DIR: path.join(dir, "share") });
fs.mkdirSync(process.env.DATA_DIR, { recursive: true });
await import("../rootfs/app/services/wiring.js"); // na ordem do server.js
const { appSend, setTodoState, syncItemSubs, recurring, repeatMap, returnMap, forgetTaken } = await import("../rootfs/app/services/lists.js");
const { ha, ages, store, stored } = await import("../rootfs/app/services/context.js");

const subs = [];
ha.subscribe = (msg, onEvent) => (subs.push({ msg, onEvent }), { unsubscribe() {} });
ha.send = async () => ({});
const state = (n) => ({ entity_id: "todo.casa", state: String(n), attributes: { friendly_name: "Casa", supported_features: 127 } });

it("a lista que volta vazia com o Home Assistant reiniciando não perde a repetição nem desde quando a tarefa espera", () => {
  setTodoState("todo.casa", state(1));
  syncItemSubs();
  const items = [{ uid: "u1", summary: "Regar as plantas", status: "needs_action" }];
  subs[0].onEvent({ items });
  recurring.setRule({ entity_id: "todo.casa", uid: "u1", summary: "Regar as plantas", days: 7 });
  const since = Date.now() - 40 * 86400000;
  ages.all()["todo.casa"].u1 = since;
  subs[0].onEvent({ items: [] });
  subs[0].onEvent({ items });
  assert.deepEqual([Object.keys(recurring.rules).length, ages.all()["todo.casa"].u1], [1, since]);
  // apagada de verdade: a contagem do Home Assistant chega antes
  setTodoState("todo.casa", state(0));
  subs[0].onEvent({ items: [] });
  assert.deepEqual([Object.keys(recurring.rules).length, ages.all()["todo.casa"]], [0, undefined]);
});

it("o que o CronologIA lê das repetições: de quantos em quantos dias, e o dia em que cada uma feita volta; pausadas, nada", () => {
  const open = (uid, summary) => ({ uid, summary, status: "needs_action" });
  const items = [open("dia", "Louça"), open("sem", "Lixo reciclável"), open("mes", "Pagar a luz"), open("fixa", "Regar"), open("nada", "Varrer")];
  setTodoState("todo.casa", state(5));
  subs[0].onEvent({ items });
  const rule = (uid, how) => recurring.setRule({ entity_id: "todo.casa", uid, summary: items.find((i) => i.uid === uid).summary, ...how });
  rule("dia", { days: 1 });
  rule("sem", { tipo: "semana", dias: [1, 4] });
  rule("mes", { tipo: "mes", dia: 10 });
  rule("fixa", { days: 3 });
  recurring.setRule({ entity_id: "todo.casa", summary: "Ainda não está na lista", days: 2 });
  assert.deepEqual(repeatMap(), { "todo.casa": { dia: 1, sem: 4, mes: 30, fixa: 3 } });
  assert.deepEqual(returnMap(), {}, "por fazer: o prazo dela diz");

  recurring.now = () => new Date(2026, 10, 2, 9).getTime(); // segunda, 2 de novembro
  subs[0].onEvent({ items: items.map((i) => (["fixa", "mes"].includes(i.uid) ? { ...i, status: "completed" } : i)) });
  // a do mês volta no dia seguinte, já com o prazo do dia 10: é o dia 10 que vale
  assert.deepEqual(returnMap(), { "todo.casa": { fixa: "2026-11-05", mes: "2026-11-10" } });

  store.setAppPrefs({ repeat_on: false });
  assert.deepEqual([repeatMap(), returnMap()], [{}, {}]);
  store.setAppPrefs({ repeat_on: true });
  recurring.clearAll();
});

it("o CronologIA levou uma tarefa: a repetição dela sai, e a outra de mesmo nome fica com a sua e com os pontos", () => {
  const items = [{ uid: "a", summary: "Lavar o carro", status: "needs_action" }, { uid: "b", summary: "lavar o carro", status: "needs_action" }, { uid: "c", summary: "Varrer", status: "needs_action" }];
  setTodoState("todo.casa", state(3));
  subs[0].onEvent({ items });
  for (const i of items) recurring.setRule({ entity_id: "todo.casa", uid: i.uid, summary: i.summary, days: 7 });
  store.setPoints("todo.casa", "Lavar o carro", 10);
  store.setPoints("todo.casa", "Varrer", 5);
  const left = () => [Object.values(recurring.rules).map((r) => r.uid).sort(), store.pointsFor("todo.casa", "Lavar o carro"), store.pointsFor("todo.casa", "Varrer")];
  forgetTaken({ entity_id: "todo.outra", uids: ["a"], tarefas: ["Lavar o carro"] });
  assert.deepEqual(left(), [["a", "b", "c"], 10, 5], "de outra lista");
  forgetTaken({ entity_id: "todo.casa", uids: ["a"], tarefas: ["Lavar o carro"] });
  assert.deepEqual(left(), [["b", "c"], 10, 5]);
  subs[0].onEvent({ items: items.slice(1) });
  forgetTaken({ entity_id: "todo.casa", uids: ["b"], tarefas: ["lavar o carro"] });
  assert.deepEqual(left(), [["c"], 0, 5], "a última leva os pontos");
});

const remove = (item, more = {}) => appSend({ type: "call_service", domain: "todo", service: "remove_item", service_data: { item }, target: { entity_id: "todo.casa" }, ...more });

it("apagar guarda nos Apagados a certa, pelo uid ou pelo nome, com o que era dela e quantas iguais ficaram", async () => {
  const items = [["a", "Pilhas"], ["b", "pilhas"], ["c", "Varrer"], ["d", "Lavar"]].map(([uid, summary]) => ({ uid, summary, status: "needs_action" }));
  setTodoState("todo.casa", state(4));
  subs[0].onEvent({ items });
  recurring.setRule({ entity_id: "todo.casa", uid: "c", summary: "Varrer", days: 7 });
  store.setPoints("todo.casa", "Varrer", 5);
  store.setPoints("todo.casa", "Pilhas", 3);
  const kept = () => stored.itens.map((x) => [x.lista, x.item.summary, x.outras || 0, x.tinha.points, x.tinha.regra]);
  await remove(["a"]);
  assert.deepEqual(kept(), [["todo.casa", "Pilhas", 1, 3, null]]);
  await remove("Varrer");
  assert.deepEqual(kept()[0], ["todo.casa", "Varrer", 0, 5, { days: 7 }]);
  recurring.clearAll();
  subs[0].onEvent({ items: items.slice(1).filter((i) => i.uid !== "c") });
  assert.deepEqual(["Varrer", "Pilhas"].map((n) => store.pointsFor("todo.casa", n)), [0, 3], "os pontos da apagada saem; os da outra de mesmo nome ficam");
  await remove(["não está na lista"]);
  await remove(["d"], { fica: true }); // mudou de lista
  ha.send = async () => { throw new Error("recusado"); };
  await assert.rejects(remove(["d"]), /recusado/);
  ha.send = async () => ({});
  assert.equal(kept().length, 2, "a que não estava, a que só mudou de lista e a que o Home Assistant recusou não entram");
  stored.zerar();
});

it("a lista que aceita prazo e não aceita notas: apagada a única tarefa, a próxima de mesmo nome não nasce com as notas dela", async () => {
  const open = { uid: "x1", summary: "Ligar para a escola", status: "needs_action" };
  setTodoState("todo.casa", { ...state(1), attributes: { friendly_name: "Casa", supported_features: 127 - 64 } });
  subs[0].onEvent({ items: [open] });
  store.setNote("todo.casa", "Ligar para a escola", "Perguntar da reunião");
  await remove(["x1"]);
  setTodoState("todo.casa", { ...state(0), attributes: { friendly_name: "Casa", supported_features: 127 - 64 } });
  subs[0].onEvent({ items: [] });
  assert.equal(store.noteFor("todo.casa", "Ligar para a escola"), null);
});

it("a conta do dia 10, paga no dia 2: volta já amanhã, com o prazo; sem controlar prazos, ou com as datas da lista só como informação, volta no dia 10", () => {
  recurring.now = () => new Date(2026, 10, 2, 9).getTime();
  const comesBack = () => {
    const open = { uid: "luz", summary: "Pagar a luz", status: "needs_action" };
    setTodoState("todo.casa", state(1));
    subs[0].onEvent({ items: [open] });
    const r = recurring.setRule({ entity_id: "todo.casa", uid: "luz", summary: "Pagar a luz", tipo: "mes", dia: 10 });
    subs[0].onEvent({ items: [{ ...open, status: "completed" }] });
    const at = new Date(r.reopen_at);
    recurring.clearAll();
    return [at.getMonth() + 1, at.getDate(), r.next_due];
  };
  assert.deepEqual(comesBack(), [11, 3, "2026-11-10"]);
  store.setAppPrefs({ due_off: true });
  assert.deepEqual(comesBack(), [11, 10, "2026-11-10"]);
  store.setAppPrefs({ due_off: null });
  store.setListPrefs("todo.casa", { dates_info: true });
  assert.deepEqual(comesBack(), [11, 10, "2026-11-10"]);
  store.setListPrefs("todo.casa", { dates_info: null });
  assert.deepEqual(comesBack(), [11, 3, "2026-11-10"]);
});
