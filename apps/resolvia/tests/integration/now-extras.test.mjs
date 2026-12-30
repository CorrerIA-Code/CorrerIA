// Quanto tempo cada tarefa leva e as que ficaram para depois, com o servidor de verdade e a IA de mentira: guardar, o palpite, o nome novo, o que a
// IA não pisa e o Começar do zero. Tarefas inventadas.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { Stack, waitFor } from "./_harness.mjs";

const HOME = "todo.casa";
let stack, c;
before(async () => {
  stack = await new Stack({}).start();
  c = await stack.client();
});
after(async () => {
  if (stack) await stack.stop();
});

describe("o que se guarda por tarefa", () => {
  it("nada no começo; o que se põe chega às outras telas", async () => {
    assert.deepEqual(await c.call("resolvia/tarefa/get"), { tempos: {}, depois: {}, quem: {}, nao_faz: {}, folhas: {} });
    const notices = await c.subscribe("resolvia/data/subscribe");
    const r = await c.call("resolvia/tarefa/set", { campo: "tempos", itens: [{ entity_id: HOME, summary: "Pagar conta de luz", valor: { m: 5 } }] });
    assert.deepEqual(r.tempos, { [HOME]: { "pagar conta de luz": { m: 5 } } });
    await waitFor(() => notices.events.length, { what: "as telas abertas ficam sabendo" });
    await assert.rejects(c.call("resolvia/tarefa/set", { campo: "points", itens: [] }));
    await assert.rejects(c.call("resolvia/tarefa/set", { campo: "tempos", itens: [{ entity_id: "light.sala", summary: "x", valor: 5 }] }));
  });

  it("o palpite da IA só nas que não têm; o que a pessoa disse fica", async () => {
    const items = ["Pagar conta de luz", "Passar pano na casa", "Trocar filtro do ar"].map((t) => ({ key: `${HOME}|${t}`, lista: "Casa", texto: t }));
    const r = await c.call("resolvia/tarefa/tempos_ia", { itens: items });
    assert.deepEqual(r.tempos[HOME], { "pagar conta de luz": { m: 5 }, "passar pano na casa": { m: 10, ia: true }, "trocar filtro do ar": { m: 45, ia: true } });
    assert.deepEqual((await c.call("resolvia/tarefa/tempos_ia", { itens: items })).tempos, r.tempos, "de novo: nada a perguntar");
    await c.call("resolvia/prefs/set_app", { prefs: { ai_off: true } });
    await assert.rejects(c.call("resolvia/tarefa/tempos_ia", { itens: items }), /desligada/);
    await c.call("resolvia/prefs/set_app", { prefs: { ai_off: null } });
  });

  it("o backup leva e o Começar do zero apaga", async () => {
    const r = await c.call("resolvia/tarefa/set", { campo: "tempos", itens: [{ entity_id: HOME, summary: "Passar pano", previous_summary: "Passar pano na casa", valor: { m: 20 } }] });
    assert.deepEqual([r.tempos[HOME]["passar pano"], "passar pano na casa" in r.tempos[HOME]], [{ m: 20 }, false]);
    await c.call("resolvia/data/erase", {});
    assert.deepEqual(await c.call("resolvia/tarefa/get"), { tempos: {}, depois: {}, quem: {}, nao_faz: {}, folhas: {} });
  });
});
