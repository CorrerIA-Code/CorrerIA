// Os passos dentro da tarefa, com dois celulares e o servidor de verdade: salvar, riscar, o que o outro mudou no meio, o nome e a lista que mudam,
// apagar e desfazer, a tarefa que se repete, o backup e o arquivo que o CronologIA lê. Tarefas inventadas.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { Stack, waitFor, items } from "./_harness.mjs";
import { phone, disables } from "../_panel.mjs";

const HOME = "todo.casa";
const GOOGLE = "todo.google_tasks";
let stack, c, ana, beto;
const p = (t, f = false) => ({ t, f });
const put = async (summary, steps) => {
  ana._openAdd(HOME);
  ana._setForm({ summary, passos: steps });
  await ana._saveItem();
  assert.equal(ana._sheet, null, ana.aviso);
  for (const x of [ana, beto]) await waitFor(() => x.item(HOME, summary), { what: `${summary} à vista` });
  await Promise.all([ana.leTudo(), beto.leTudo()]);
};
const stored = async (summary, id = HOME) => {
  await ana._loadSteps();
  return ana._stepsOf(id, summary);
};

before(async () => {
  stack = await new Stack({ fakeEnv: { FAKE_HA_EXTRA: "1" }, appEnv: { RESOLVIA_DAY_MS: "250" } }).start();
  c = await stack.client();
  await c.call("resolvia/prefs/set_app", { prefs: { repeat_on: true, correria_on: true } });
  [ana, beto] = [await phone(stack.appUrl, [HOME, GOOGLE]), await phone(stack.appUrl, [HOME, GOOGLE])];
  await waitFor(() => ana.item(HOME, "Passar pano na casa") && beto.item(HOME, "Passar pano na casa"), { what: "a lista nos dois" });
});
after(async () => {
  disables();
  if (stack) await stack.stop();
});

describe("os passos dentro da tarefa", () => {
  it("a Nova tarefa os leva; o Beto risca um; a Ana, com a janela aberta, põe outro: os dois valem", async () => {
    const notices = await c.subscribe("resolvia/data/subscribe");
    await put("Pintar o quarto", [p(" Comprar a tinta "), p(""), p("Lixar")]);
    assert.deepEqual(beto._stepsOf(HOME, "Pintar o quarto"), [p("Comprar a tinta"), p("Lixar")]);
    ana.edits(HOME, "Pintar o quarto");
    const n = notices.events.length;
    await beto._markStep(beto._list(HOME), "Pintar o quarto", p("Comprar a tinta"));
    await waitFor(() => notices.events.length > n, { what: "as telas abertas ficam sabendo" });
    ana._setForm({ passos: [...ana._form.passos, p("Pintar")] });
    await ana._saveItem();
    assert.deepEqual(await stored("Pintar o quarto"), [p("Comprar a tinta", true), p("Lixar"), p("Pintar")]);
    await assert.rejects(c.call("resolvia/passos/marcar", { entity_id: HOME, summary: "Pintar o quarto", passo: "Envernizar", feito: true }), { code: "gone" });
  });

  it("com outro nome e em outra lista, vão junto; apagada, saem, e o Desfazer devolve", async () => {
    ana.edits(HOME, "Pintar o quarto");
    ana._setForm({ summary: "Pintar a sala" });
    await ana._saveItem();
    assert.deepEqual([(await stored("Pintar o quarto")).length, (await stored("Pintar a sala")).length], [0, 3]);
    await waitFor(() => ana.item(HOME, "Pintar a sala"), { what: "o nome novo" });
    ana.edits(HOME, "Pintar a sala");
    ana._setForm({ target: GOOGLE });
    await ana._saveItem();
    assert.deepEqual([(await stored("Pintar a sala")).length, (await stored("Pintar a sala", GOOGLE)).filter((x) => x.f).length], [0, 1]);
    await waitFor(() => ana.item(GOOGLE, "Pintar a sala"), { what: "a tarefa na outra lista" });
    ana.edits(GOOGLE, "Pintar a sala");
    await ana._deleteItem();
    await waitFor(async () => !(await stored("Pintar a sala", GOOGLE)).length, { what: "os passos saem com ela" });
    await ana.undos.at(-1).run();
    assert.equal((await stored("Pintar a sala", GOOGLE)).length, 3);
  });

  it("a que se repete volta com eles por fazer", async () => {
    await put("Limpar o aquário", [p("Trocar a água"), p("Lavar o filtro")]);
    const { uid } = (await items(c, HOME)).find((i) => i.summary === "Limpar o aquário");
    for (const step of ["Trocar a água", "Lavar o filtro"]) await c.call("resolvia/passos/marcar", { entity_id: HOME, summary: "Limpar o aquário", passo: step, feito: true });
    await c.call("resolvia/recurring/set", { entity_id: HOME, uid, summary: "Limpar o aquário", days: 1 });
    await c.call("call_service", { domain: "todo", service: "update_item", service_data: { item: uid, status: "completed" }, target: { entity_id: HOME } });
    await stack.app.waitLine(/De volta: "Limpar o aquário"/);
    await waitFor(async () => (await stored("Limpar o aquário")).every((x) => !x.f), { what: "os passos por fazer" });
    assert.equal((await stored("Limpar o aquário")).length, 2);
  });

  it("vão no backup e voltam ao restaurar; o CronologIA lê o texto deles", async () => {
    await waitFor(() => ((stack.presence().passos || {})[HOME] || {})["limpar o aquario"], { what: "os passos no integracao.json" });
    assert.deepEqual(stack.presence().passos[HOME]["limpar o aquario"], ["Trocar a água", "Lavar o filtro"]);
    const { name } = (await c.call("resolvia/backups/create")).backup || (await c.call("resolvia/backups/list")).backups[0];
    await c.call("resolvia/passos/set", { entity_id: HOME, summary: "Limpar o aquário", passos: [] });
    assert.deepEqual(await stored("Limpar o aquário"), []);
    await c.call("resolvia/backups/restore", { name });
    assert.equal((await stored("Limpar o aquário")).length, 2);
  });
});
