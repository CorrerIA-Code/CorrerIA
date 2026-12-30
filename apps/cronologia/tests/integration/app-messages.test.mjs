// Integração: o que um app manda ao outro com ele fechado (shared/app-messages.js), no servidor de verdade contra o Home Assistant de mentira. O ResolvIA
// aqui é o arquivo dele em share (recados.json) e os eventos que ele dispara.
import { startStack, day, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const LIST = "todo.shopping_list";
const CAL = "calendar.casa";
let stack;
let c;
let h;
let n = 0;

const file = (app) => path.join(stack.dirs.share, app, "recados.json");
const read = (f) => JSON.parse(fs.readFileSync(f, "utf8"));
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
/** O ResolvIA guarda um recado (há `min` minutos) e devolve os dados do evento dele. */
function resolviaStores(data, min = 0) {
  const { recados: messagesLeft = [] } = fs.existsSync(file("resolvia")) ? read(file("resolvia")) : {};
  const id = `${Date.now().toString(36)}-${String(++n).padStart(8, "0")}`;
  fs.writeFileSync(file("resolvia"), JSON.stringify({ app: "resolvia", recados: [...messagesLeft, { id, em: Date.now() - min * 60000, evento: "cronologia_pontos", dados: data }] }));
  return { ...data, recado: id };
}
const pointList = (who) => h.latest.score.entries.filter((e) => e.who === who).reduce((a, e) => a + e.points, 0);
const fired = (type) => stack.fake.lines.filter((l) => l.startsWith(`fired ${type} `)).map((l) => JSON.parse(l.slice(`fired ${type} `.length)));
const open = async (prefs = null) => {
  c = await stack.client();
  if (prefs) await c.call("cronologia/prefs/set_app", { prefs });
  h = await stack.home(c);
  await h.wait((x) => x.score.enabled && x.todos.lists.length === 4, "a agenda aberta", 30000);
};
const carried = async (name) => (await stack.todoItems(LIST)).find((i) => i.summary === name && /\[cr:/.test(i.description || ""));

before(async () => {
  // uma casa que já usava: numa instalação nova, a rotina de uma vez de antes de hoje não volta (o uma_vez do store.js)
  stack = await startStack({ data: { uma_vez: day(-7) }, share: { "resolvia/integracao.json": { app: "ResolvIA", versao: "2.185.5", gravado_em: new Date().toISOString(), pontos: { "todo.casa": { "passar pano na casa": 15 } } } } });
  await open({ score: { enabled: true, participants: ["Davi", "Aurora"] }, mirror: { maint_list: null, routine_list: LIST } });
  for (const [summary, dayDate] of [["Lavar a caixa", 0], ["Buscar o documento", -3]])
    await stack.fromOutside("calendar/event/create", { entity_id: CAL, event: { summary, dtstart: day(dayDate), dtend: day(dayDate + 1), description: "#rotina\nQuem faz: Davi\nPontos: 10" } });
  await waitFor(async () => (await carried("Lavar a caixa")) && (await carried("Buscar o documento")), { what: "as rotinas na lista", timeout: 40000 });
});
after(async () => {
  if (stack) await stack.stop();
});

describe("a rotina de uma vez que ficou para trás", () => {
  it("segue atrasada no Agora e na lista do ResolvIA, com a data dela, e não sai enquanto não for feita", async () => {
    const r = h.latest.routines.find((x) => x.summary === "Buscar o documento");
    assert.deepEqual([r.late, r.yesterday, r.done], [3, false, null]);
    const t = await carried("Buscar o documento");
    assert.deepEqual([t.status, t.due], ["needs_action", day(-3)]);
  });
});

describe("os pontos dados com a agenda fechada", () => {
  const task = { acao: "somar", chave: `resolvia|todo.casa|todo-1|${day(0)}`, quem: "Aurora", pontos: 15, titulo: "Passar pano na casa" };

  it("contam quando ela abre: os da tarefa e os da rotina levada, com quem fez", async () => {
    const { uid } = await carried("Lavar a caixa");
    await stack.reabrirApp(async () => {
      // esta versão já está aqui há uma hora (o teste acabou de instalar): o de antes da instalação não conta
      const done = path.join(stack.dirs.data, "recados.json");
      fs.writeFileSync(done, JSON.stringify({ ...read(done), desde: Date.now() - 3600000 }));
      await stack.todoChange(LIST, "update_item", { item: uid, status: "completed" });
      resolviaStores(task, 3);
      resolviaStores({ acao: "somar", chave: `espelho|${LIST}|${uid}`, quem: "Davi" }, 2);
      resolviaStores({ acao: "trocar", chave: `espelho|${LIST}|${uid}`, quem: "Aurora" }, 1);
    });
    await open();
    await h.wait(() => pointList("Aurora") === 25, "os pontos da Aurora", 30000);
    assert.equal(pointList("Davi"), 0);
    assert.equal(h.latest.routines.find((r) => r.summary === "Lavar a caixa").done.by, "Aurora");
    assert.equal(h.latest.score.log.find((l) => l.key === task.chave).via, "ResolvIA");
  });
  it("uma vez só: nem pelo evento que chega depois, nem ao reabrir, nem depois de desfeitos na agenda", async () => {
    const last = read(file("resolvia")).recados[0];
    await stack.fire("cronologia_pontos", { ...task, recado: last.id });
    await c.call("cronologia/todo/set", { entity_id: "todo.casa", uid: "todo-1", done: false });
    await h.wait(() => pointList("Aurora") === 10, "desfeito na agenda");
    await stack.reabrirApp();
    await open();
    await waits(1500);
    assert.deepEqual([pointList("Aurora"), pointList("Davi")], [10, 0]);
  });
  it("com os dois abertos, conta na hora: o de agora, com o recado, e o de um ResolvIA de antes, sem", async () => {
    await stack.fire("cronologia_pontos", resolviaStores({ ...task, pontos: 5 }));
    await h.wait(() => pointList("Aurora") === 15, "com o recado");
    // (o recado já conta como feito: se a luz cair agora, os pontos dele estão gravados)
    assert.equal(stack.guardado().score.entries.find((e) => e.key === task.chave).points, 5);
    await stack.fire("cronologia_pontos", { ...task, acao: "desfazer" });
    await h.wait(() => pointList("Aurora") === 10, "sem o recado");
  });
});

describe("o que a agenda manda", () => {
  it("fica guardado antes do evento, com o mesmo id; e o ResolvIA fica sabendo que ela guarda", async () => {
    await c.call("cronologia/todo/add", { entity_id: "todo.casa", task: { summary: "Limpar o filtro", room: "cozinha" } });
    const { recado: messageLeft, ...ev } = await waitFor(() => fired("resolvia_comodo").find((e) => e.tarefa === "Limpar o filtro"), { what: "resolvia_comodo" });
    assert.deepEqual(ev, { entity_id: "todo.casa", tarefa: "Limpar o filtro", origem: "CronologIA", comodo: "cozinha" });
    const g = read(file("cronologia")).recados.at(-1);
    assert.deepEqual([g.id, g.evento, g.dados], [messageLeft, "resolvia_comodo", ev]);
    assert.equal(read(path.join(stack.dirs.share, "cronologia", "integracao.json")).recados, true);
  });
  it("não vai no backup; o Começar do zero tira o que esperava, dos dois lados", async () => {
    const zip = await fetch(`${stack.url}/api/export?format=json`).then((r) => r.text());
    assert.equal(/Limpar o filtro|recados/.test(zip), false);
    resolviaStores({ acao: "somar", chave: `resolvia|todo.casa|todo-3|${day(0)}`, quem: "Davi", pontos: 9, titulo: "x" }, 1);
    await c.call("cronologia/data/reset", {}, { timeout: 60000 });
    assert.deepEqual(read(file("cronologia")).recados, []);
    await stack.reabrirApp();
    await waits(1000);
    const data = stack.guardado();
    assert.deepEqual(data.score.entries, []);
  });
});
