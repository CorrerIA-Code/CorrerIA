// Integração: os preparativos de um compromisso contra o Home Assistant simulado: o Preparar cria as tarefas numa lista do ResolvIA com o prazo
// contado para trás, o compromisso muda de dia e os prazos mudam juntos, uma feita fica como está, apagar o compromisso pergunta das tarefas, e o
// Desfazer traz tudo. Tudo inventado.
import { startStack, day, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";

const CAL = "calendar.pessoal";
const ITEM_LIST = "todo.casa";
const T = [{ nome: "Mandar os convites", dias: 21 }, { nome: "Encomendar o bolo", dias: 7 }, { nome: "Alugar as mesas", dias: 5, fora: true }];
let stack;
let c;
let h;
const party = (n) => ({ summary: "Festa da Ana", start: `${day(n)}T15:00:00-03:00`, end: `${day(n)}T18:00:00-03:00` });
const items = async () => Object.fromEntries((await stack.todoItems(ITEM_LIST)).map((i) => [i.summary, i]));
const waits = (fn, what) => waitFor(fn, { what, timeout: 20000 });

before(async () => {
  stack = await startStack({ share: { "resolvia/integracao.json": { app: "ResolvIA", versao: "2.192.0", gravado_em: new Date().toISOString() } } });
  c = await stack.client();
  h = await stack.home(c);
  await h.wait((x) => x.todos.lists.length === 4, "as listas");
});
after(async () => {
  if (stack) await stack.stop();
});

describe("os preparativos", () => {
  let uid;
  let k;
  it("desligado, recusa; ligado, cria as tarefas com o prazo, e o modelo fica como a pessoa deixou", async () => {
    await c.call("calendar/event/create", { entity_id: CAL, event: party(20) });
    const { events } = await c.call("cronologia/events/list", { entity_id: CAL, start: `${day(19)}T00:00:00-03:00`, end: `${day(22)}T00:00:00-03:00` });
    const raw = events.find((e) => e.summary === "Festa da Ana");
    uid = raw.uid;
    k = `${CAL}|${uid}`;
    const request = { entity_id: CAL, uid, antes: raw, modelo: "festa", nome: "", tarefas: T, lista: ITEM_LIST };
    await assert.rejects(c.call("cronologia/preparos/criar", request), { code: "preparos_off" });
    await c.call("cronologia/prefs/set_app", { prefs: { resolvia_on: true, preparar_on: true } });
    await h.wait((x) => x.preparos && x.preparos.on, "ligado");
    await assert.rejects(c.call("cronologia/preparos/criar", { ...request, uid: "" }), { code: "invalid_format" });
    await assert.rejects(c.call("cronologia/preparos/criar", { ...request, lista: "todo.nada" }), { code: "invalid_format" });
    assert.deepEqual(await c.call("cronologia/preparos/criar", request), { chave: k, criadas: 2, faltam: 0 });
    const l = await items();
    assert.deepEqual([l["Mandar os convites"].due, l["Encomendar o bolo"].due, l["Alugar as mesas"]], [day(0), day(13), undefined], "nunca antes de hoje; a de fora não entra");
    assert.equal(l["Encomendar o bolo"].description, `Para Festa da Ana, em ${day(20).split("-").reverse().join("/")}.`);
    const ix = await h.wait((x) => x.preparos.feitos[k] && x.preparos.feitos[k].tarefas.every((t) => t.uid), "o app acha as tarefas na lista");
    assert.deepEqual(ix.preparos.casa.festa.tarefas, T);
    await assert.rejects(c.call("cronologia/preparos/criar", request), { code: "ja_tem" });
  });
  it("o compromisso muda de dia: a aberta muda junto, a feita fica", async () => {
    const l = await items();
    await c.call("cronologia/todo/set", { entity_id: ITEM_LIST, uid: l["Mandar os convites"].uid, done: true });
    await h.wait((x) => x.preparos.feitos[k].tarefas[0].feita, "a feita");
    await c.call("calendar/event/update", { entity_id: CAL, uid, event: party(30) });
    await waits(async () => (await items())["Encomendar o bolo"].due === day(23), "o prazo novo");
    assert.equal((await items())["Mandar os convites"].due, day(0));
    await h.wait((x) => x.preparos.feitos[k].data === day(30), "o dia novo");
  });
  it("tirar as tarefas que faltam, e desfazer", async () => {
    assert.deepEqual(await c.call("cronologia/preparos/apagar", { chave: k }), { sairam: 1 });
    const l = await items();
    assert.deepEqual(["Encomendar o bolo" in l, "Mandar os convites" in l], [false, true]);
    await h.wait((x) => !x.preparos.feitos[k], "sem os preparativos");
    await c.call("cronologia/preparos/voltar", { chave: k });
    const back = await waits(async () => ((x) => "Encomendar o bolo" in x && x)(await items()), "de volta");
    assert.equal(back["Encomendar o bolo"].due, day(23));
    await h.wait((x) => x.preparos.feitos[k] && x.preparos.feitos[k].tarefas.every((t) => t.uid), "e o app cuida delas");
  });
  it("saiu da agenda: o app pergunta das tarefas; Deixar", async () => {
    await c.call("calendar/event/delete", { entity_id: CAL, uid });
    const ix = await h.wait((x) => x.preparos.feitos[k] && x.preparos.feitos[k].sumiu, "a pergunta");
    assert.equal(ix.preparos.feitos[k].tarefas.length, 2);
    await c.call("cronologia/preparos/deixar", { chave: k });
    await h.wait((x) => !x.preparos.feitos[k], "não pergunta mais");
    assert.ok("Encomendar o bolo" in (await items()), "as tarefas ficam");
  });
  it("o modelo da casa: apagar e desfazer", async () => {
    await c.call("cronologia/preparos/modelo", { modelo: "festa", valor: null });
    await h.wait((x) => !x.preparos.casa.festa, "o original de novo");
    await c.call("cronologia/preparos/modelo", { modelo: "festa", valor: { tarefas: T } });
    await h.wait((x) => x.preparos.casa.festa, "de volta");
  });
});
