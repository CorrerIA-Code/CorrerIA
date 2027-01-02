// O servidor de pé: o que ele faz com o que o Home Assistant e os outros módulos avisam, e com um pedido que chega com o Home Assistant fora.
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { startStack, waitFor } from "./harness.mjs";

const CAL = "calendar.casa";
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

describe("O servidor de pé", () => {
  let stack, c;
  before(async () => {
    stack = await startStack({ env: { CRONOLOGIA_ACESSO_MS: "60" } });
    c = await stack.client();
  });
  after(() => stack && stack.stop());

  it("quem perde um módulo para de ver o que é dele na hora, e a tela só é avisada quando isso muda", async () => {
    const home = await stack.home(c);
    await waitFor(() => home.latest, { what: "o índice" });
    await pause(600); // o índice do começo se assenta
    const before = home.count;
    await pause(400);
    assert.equal(home.count, before, "nada mudou, nada chega");
    const dir = path.join(stack.dirs.share, "odisseia");
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, "acesso.json"), JSON.stringify({ todos: false, quem: [] }));
    await waitFor(() => home.count > before, { what: "o índice sem o OdisseIA" });
    await pause(400);
    assert.equal(home.count, before + 1);
  });

  it("os preparativos pedem o ResolvIA e a opção deles", async () => {
    const event = { summary: "Viagem à praia", start: "2027-03-01", end: "2027-03-02" };
    await c.call("calendar/event/create", { entity_id: CAL, event });
    const { uid } = await waitFor(async () => (await stack.events(CAL, 0, 900)).find((e) => e.summary === event.summary), { what: "a viagem" });
    const create = () => c.call("cronologia/preparos/criar", { entity_id: CAL, uid, nome: "Viagem", tarefas: [{ titulo: "Fazer a mala", antes: 1 }], lista: "todo.casa" });
    const off = await create().then(() => "", (err) => err.message);
    await c.call("cronologia/prefs/set_app", { prefs: { preparar_on: true } });
    const on = await create().then(() => "", (err) => err.message);
    await c.call("cronologia/prefs/set_app", { prefs: { resolvia_on: false } });
    const alone = await create().then(() => "", (err) => err.message);
    await c.call("cronologia/prefs/set_app", { prefs: { resolvia_on: true } });
    assert.match(off, /^Ligue o Preparar festas e viagens/);
    assert.deepEqual([on === off, alone], [false, off]);
  });

  it("a lista de tarefas que mudou de nome leva a opção; a que saiu, ou outro aviso, não", async () => {
    await c.call("cronologia/prefs/set_app", { prefs: { todo_hidden: ["todo.velha"] } });
    const hidden = () => (stack.guardado().app.todo_hidden || [])[0];
    await waitFor(() => hidden() === "todo.velha", { what: "a lista escondida" });
    await stack.fire("entity_registry_updated", { action: "remove", entity_id: "todo.outra", old_entity_id: "todo.velha" });
    await stack.fire("entity_registry_updated", { action: "update", entity_id: "todo.velha", old_entity_id: "todo.velha" });
    await stack.fire("entity_registry_updated", { action: "update", entity_id: "todo.velha" });
    await stack.fire("entity_registry_updated", { action: "update", entity_id: "todo.nova", old_entity_id: "todo.velha" });
    await waitFor(() => hidden() === "todo.nova", { what: "o nome novo" });
    assert.equal(stack.app.lines.filter((l) => l.includes(" agora é ")).length, 1);
  });

  it("os sensores de quem os desligou com o módulo fechado saem quando ele abre; o da IA sai com o Usar IA desligado", async () => {
    const has = async (id) => (await stack.state(id)).status === 200;
    await c.call("cronologia/prefs/set_app", { prefs: { sensors_on: true } });
    const AI = "sensor.cronologia_ia_hoje";
    await waitFor(() => has(AI), { what: "o sensor da IA" });
    const MEDS = "sensor.cronologia_remedios_hoje";
    await waitFor(() => has(MEDS), { what: "o sensor dos remédios" });
    await stack.reabrirApp((data) => {
      data.app.ai_off = true;
    });
    await waitFor(async () => !(await has(AI)), { what: "o da IA fora" });
    await stack.reabrirApp((data) => {
      delete data.app.ai_off;
    });
    c = await stack.client();
    await c.call("cronologia/prefs/set_app", { prefs: { sensors_on: true } });
    await waitFor(() => has(AI), { what: "o da IA de volta" });
    await stack.reabrirApp((data) => {
      data.app.sensors_on = null;
    });
    await waitFor(async () => !(await has(MEDS)) && !(await has(AI)), { what: "sem sensores" });
    c = await stack.client();
  });

  it("com o Home Assistant fora, criar falha na hora, e ele de volta não cria sozinho", async () => {
    await stack.derrubarHa();
    const event = { summary: "Criado sem conexão", start: "2027-03-05", end: "2027-03-06" };
    const started = Date.now();
    await assert.rejects(c.call("calendar/event/create", { entity_id: CAL, event }), { message: "Sem conexão com o Home Assistant. Tente de novo." });
    await assert.rejects(c.call("cronologia/todo/add", { entity_id: "todo.casa", task: { summary: "Tarefa sem conexão" } }), { message: "Sem conexão com o Home Assistant. Tente de novo." });
    assert.ok(Date.now() - started < 4000, "sem esperar a volta");
    await stack.levantarHa();
    await pause(500);
    assert.deepEqual((await stack.events(CAL, 0, 900)).filter((e) => e.summary === event.summary), []);
    assert.doesNotMatch(JSON.stringify(await stack.todoItems("todo.casa")), /Tarefa sem conexão/);
  });
});
