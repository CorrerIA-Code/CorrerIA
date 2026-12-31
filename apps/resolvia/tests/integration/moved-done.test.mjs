// A tarefa concluída que muda de lista (Mover, na tela, e o mover_para da ferramenta) chega concluída: os pontos, o histórico e a repetição não contam
// de novo, e reabrir na lista nova desfaz a conclusão que ela já tinha. Tarefas inventadas.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Stack, waitFor, items } from "./_harness.mjs";
import { phone, disables } from "../_panel.mjs";

const HOME = "todo.casa";
const GOOGLE = "todo.google_tasks";
const SHOPPING = "todo.shopping_list";
const ONLY_ADDS = "todo.so_recebe"; // não deixa concluir

let stack, ana, c, rules;
before(async () => {
  stack = new Stack({ fakeEnv: { FAKE_HA_EXTRA: "1" } });
  stack.writeShare("cronologia/integracao.json", { app: "CronologIA", versao: "1.40.0", gravado_em: new Date().toISOString(), placar: { ativo: true, periodo: "semana", participantes: ["Ana"], usuarios: { "user-ana": "Ana" } } });
  await stack.start();
  await stack.addList({ entity_id: ONLY_ADDS, name: "Só recebe", features: 1 });
  c = await stack.client({ "x-remote-user-id": "user-ana", "x-remote-user-name": "ana" });
  await c.call("resolvia/prefs/set_app", { prefs: { points_on: true, correria_on: true, repeat_on: true } });
  rules = (await c.subscribe("resolvia/recurring/subscribe")).events;
  ana = await phone(stack.appUrl, [HOME, GOOGLE, SHOPPING]);
});
after(() => {
  disables();
  return stack && stack.stop();
});

const finds = async (id, summary) => (await items(c, id)).filter((i) => i.summary === summary);
const rulesOf = (summary) => rules.at(-1).rules.filter((r) => r.summary === summary);
const ruleOf = (id, uid) => rules.at(-1).rules.find((r) => r.entity_id === id && r.uid === uid);
const events = () => stack.firedEvents("cronologia_pontos");
/** Os números dos Gráficos que uma conclusão muda: as de hoje, por lista, e as criadas. */
const counted = async () => {
  const snap = await (await fetch(`${stack.appUrl}/api/export/json`)).json();
  const [day] = Object.values(snap.historico.dias).slice(-1);
  return { feitas: snap.historico.feitas.length, porLista: Object.fromEntries(Object.entries(day.l).map(([id, l]) => [id, [l.f || 0, l.c || 0]])) };
};
/** Uma tarefa feita pela Ana, com 10 pontos e a repetição a cada 3 dias. */
async function doneTask(summary, rule = { days: 3 }) {
  await c.call("call_service", { domain: "todo", service: "add_item", service_data: { item: summary }, target: { entity_id: HOME } });
  const [{ uid }] = await finds(HOME, summary);
  await c.call("resolvia/points/set", { entity_id: HOME, summary, points: 10 });
  if (rule) await c.call("resolvia/recurring/set", { entity_id: HOME, uid, summary, ...rule });
  await c.call("call_service", { domain: "todo", service: "update_item", service_data: { item: uid, status: "completed" }, target: { entity_id: HOME } });
  const { key } = await c.call("resolvia/points/done", { entity_id: HOME, uid, summary, done: true });
  if (rule) await waitFor(() => (ruleOf(HOME, uid) || {}).completed_at, { what: "a repetição agendada" });
  return { uid, key };
}
const tool = async (name, args) => {
  const { chave } = JSON.parse(fs.readFileSync(path.join(stack.dirs.share, "resolvia", "correria.json"), "utf8"));
  const res = await fetch(`${stack.appUrl}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${chave}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome: name, argumentos: args }) });
  const body = await res.json();
  return body.texto || body.error;
};

/** Na lista nova, concluída e com tudo; e reaberta lá, a conclusão, os pontos e a repetição se desfazem. */
async function arrivedDone(summary, old, before, was) {
  const [made] = await waitFor(async () => ((await finds(HOME, summary)).length === 0 ? finds(GOOGLE, summary) : null), { what: "a mudança de lista" });
  assert.equal(made.status, "completed");
  const rule = await waitFor(() => ruleOf(GOOGLE, made.uid), { what: "a repetição na lista nova" });
  assert.deepEqual([rule.completed_at, rule.reopen_at, rule.days], [was.completed_at, was.reopen_at, was.days], "volta no mesmo dia de antes");
  await waitFor(() => rulesOf(summary).length === 1, { what: "uma repetição só" });
  assert.deepEqual(await counted(), before, "nem criada nem concluída de novo");
  assert.equal((await events()).filter((e) => e.data.titulo === summary).length, 1, "os pontos, uma vez só");
  // reaberta na lista nova
  await c.call("call_service", { domain: "todo", service: "update_item", service_data: { item: made.uid, status: "needs_action" }, target: { entity_id: GOOGLE } });
  assert.equal((await c.call("resolvia/points/done", { entity_id: GOOGLE, uid: made.uid, summary, done: false })).key, old.key, "saem os pontos que ela deu");
  await waitFor(async () => (await counted()).feitas === before.feitas - 1, { what: "a conclusão desfeita" });
  assert.equal((await counted()).porLista[HOME][0], before.porLista[HOME][0] - 1);
  await waitFor(() => !ruleOf(GOOGLE, made.uid).completed_at, { what: "a repetição sem data de volta" });
  // e feita de novo, conta
  await c.call("call_service", { domain: "todo", service: "update_item", service_data: { item: made.uid, status: "completed" }, target: { entity_id: GOOGLE } });
  await waitFor(async () => (await counted()).feitas === before.feitas, { what: "a conclusão nova" });
  await waitFor(() => ruleOf(GOOGLE, made.uid).completed_at > was.completed_at, { what: "a repetição, contada de agora" });
}

describe("a concluída que muda de lista", () => {
  it("pela tela, no Editar", async () => {
    const summary = "Trocar o filtro";
    const old = await doneTask(summary);
    const was = ruleOf(HOME, old.uid);
    const done = () => (ana._items.get(HOME) || []).find((i) => i.summary === summary && i.status === "completed");
    await waitFor(done, { what: "a tarefa à vista" });
    await ana.leTudo();
    const before = await counted();
    ana._openEdit(ana._list(HOME), done());
    ana._setForm({ target: GOOGLE });
    await ana._saveItem();
    assert.equal(ana._sheet, null, ana.aviso);
    assert.equal(ana.toasts.at(-1), "Movido para Google Tasks");
    await arrivedDone(summary, old, before, was);
  });

  it("pela ferramenta", async () => {
    const summary = "Limpar a calha";
    const old = await doneTask(summary);
    const was = ruleOf(HOME, old.uid);
    const before = await counted();
    assert.match(await tool("editar_tarefa", { id: `${HOME}:${old.uid}`, mover_para: GOOGLE }), /^Movida de Casa para Google Tasks: Limpar a calha/);
    await arrivedDone(summary, old, before, was);
  });

  it("sem repetição, a da lista sem data; a que ganha a repetição na mudança conta de agora", async () => {
    const plain = await doneTask("Podar a roseira", null);
    await tool("editar_tarefa", { id: `${HOME}:${plain.uid}`, mover_para: SHOPPING });
    assert.equal((await finds(SHOPPING, "Podar a roseira"))[0].status, "completed");
    const other = await doneTask("Varrer a calçada", null);
    const from = Date.now();
    await tool("editar_tarefa", { id: `${HOME}:${other.uid}`, mover_para: SHOPPING, repetir_dias: 2 });
    const [rule] = await waitFor(() => (rulesOf("Varrer a calçada").length ? rulesOf("Varrer a calçada") : null), { what: "a repetição nova" });
    assert.ok(rule.completed_at >= from && rule.uid && rule.days === 2, JSON.stringify(rule));
  });

  it("a lista que não deixa concluir recebe pendente, e a resposta diz; a pendente chega pendente", async () => {
    const old = await doneTask("Lavar o tapete", null);
    assert.match(await tool("editar_tarefa", { id: `${HOME}:${old.uid}`, mover_para: ONLY_ADDS }), /Ela estava concluída, mas ficou pendente em Só recebe\./);
    await c.call("call_service", { domain: "todo", service: "add_item", service_data: { item: "Pintar a grade" }, target: { entity_id: HOME } });
    assert.doesNotMatch(await tool("editar_tarefa", { id: "Pintar a grade", mover_para: GOOGLE }), /ficou pendente/);
    assert.equal((await finds(GOOGLE, "Pintar a grade"))[0].status, "needs_action");
  });

  it("a que ficou pendente na lista nova: a próxima conclusão é de verdade, e conta", async () => {
    const summary = "Consertar o varal";
    const old = await doneTask(summary, null);
    const before = await counted();
    await stack.stuckList(GOOGLE);
    await tool("editar_tarefa", { id: `${HOME}:${old.uid}`, mover_para: GOOGLE });
    const [made] = await finds(GOOGLE, summary);
    assert.equal(made.status, "needs_action");
    await stack.stuckList(GOOGLE);
    const done = (status) => c.call("call_service", { domain: "todo", service: "update_item", service_data: { item: made.uid, status }, target: { entity_id: GOOGLE } });
    await done("completed");
    await waitFor(async () => (await counted()).feitas === before.feitas + 1, { what: "a conclusão nova nos Gráficos" });
    assert.notEqual((await c.call("resolvia/points/done", { entity_id: GOOGLE, uid: made.uid, summary, done: false })).key, old.key, "os pontos da de antes ficam");
  });

  it("trazida de volta com outra de mesmo nome na lista, a concluída volta concluída, e a outra fica como está", async () => {
    const summary = "Comprar gás";
    const old = await doneTask(summary, null);
    await c.call("call_service", { domain: "todo", service: "add_item", service_data: { item: summary }, target: { entity_id: HOME } });
    const pending = (await finds(HOME, summary)).find((i) => i.uid !== old.uid);
    await c.call("call_service", { domain: "todo", service: "remove_item", service_data: { item: [old.uid] }, target: { entity_id: HOME } });
    const x = await waitFor(async () => (await c.call("resolvia/apagados/list")).find((d) => d.item.summary === summary), { what: "nos Apagados" });
    await waitFor(() => (ana._items.get(HOME) || []).filter((i) => i.summary === summary).length === 1, { what: "uma só à vista" });
    assert.equal(await ana._givesBack({ id: x.id, l: ana._list(HOME), item: x.item, tinha: x.tinha }), true);
    const now = await finds(HOME, summary);
    assert.deepEqual([now.length, now.find((i) => i.uid === pending.uid).status, now.find((i) => i.uid !== pending.uid).status], [2, "needs_action", "completed"]);
  });

  it("a lista que recusa a tarefa: o motivo volta, e nada muda na de antes", async () => {
    const old = await doneTask("Vender a estante", null);
    const before = await counted();
    await assert.rejects(c.call("call_service", { domain: "todo", service: "add_item", service_data: { item: "Vender a estante" }, target: { entity_id: "todo.sem_novos" }, feita: { entity_id: HOME, uid: old.uid } }));
    assert.deepEqual([(await finds(HOME, "Vender a estante"))[0].status, await finds("todo.sem_novos", "Vender a estante"), await counted()], ["completed", [], before]);
  });

  it("um pedido torto é recusado", async () => {
    const wrong = (feita) => c.call("call_service", { domain: "todo", service: "add_item", service_data: { item: "Torta" }, target: { entity_id: GOOGLE }, feita });
    for (const x of [{ entity_id: "light.sala", uid: "u1" }, { entity_id: HOME }]) await assert.rejects(wrong(x), { code: "invalid_format" });
    // a de antes não está concluída: alguém a reabriu no meio do caminho
    await wrong({ entity_id: HOME, uid: "não existe" });
    assert.equal((await finds(GOOGLE, "Torta"))[0].status, "needs_action");
  });
});
