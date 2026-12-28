// «Dividir as tarefas» com o servidor de verdade: quem está em casa, a divisão guardada, o aviso com a parte de cada um, a tarefa que volta sem
// ninguém e a ferramenta do CorrerIA. Pessoas e tarefas inventadas.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { Stack, waitFor } from "./_harness.mjs";

const CASA = "todo.casa";
let stack, c;
before(async () => {
  stack = await new Stack({}).start();
  c = await stack.client();
});
after(async () => {
  if (stack) await stack.stop();
});
const avisos = async () => (await (await fetch(`${stack.haUrl}/dev/notifications`)).json()).filter((n) => /A sua parte/.test(n.title));

describe("Dividir as tarefas", () => {
  it("as pessoas da casa, com o celular e onde estão", async () => {
    const p = await c.call("resolvia/dividir/pessoas");
    assert.ok(p.length >= 2, JSON.stringify(p));
    for (const x of p) assert.deepEqual([typeof x.name, typeof x.phone, [true, false, null].includes(x.home)], ["string", "boolean", true]);
  });

  it("grava de uma vez e as outras telas ficam sabendo", async () => {
    const tela = await c.subscribe("resolvia/data/subscribe");
    const [a, b] = (await c.call("resolvia/dividir/pessoas")).map((x) => x.name);
    const r = await c.call("resolvia/dividir", { avisar: true, itens: [{ entity_id: CASA, summary: "Pagar conta de luz", quem: a }, { entity_id: CASA, summary: "Trocar filtro do ar", quem: b }] });
    assert.deepEqual(r.quem, { [CASA]: { "pagar conta de luz": a, "trocar filtro do ar": b } });
    assert.deepEqual(r.falhou, []);
    const [um, dois] = await waitFor(async () => ((x) => x.length === 2 && x)(await avisos()), { what: "um aviso para cada pessoa" });
    assert.equal(um.title, "ResolvIA · 🧹 A sua parte: 1 tarefa");
    assert.deepEqual([um.message, dois.message], ["• Pagar conta de luz", "• Trocar filtro do ar"]);
    await waitFor(() => tela.events.length, { what: "as telas abertas ficam sabendo" });
    await assert.rejects(c.call("resolvia/dividir", { itens: [] }));
    await c.call("resolvia/dividir", { avisar: false, itens: [{ entity_id: CASA, summary: "Pagar conta de luz", quem: b }] });
    assert.equal((await avisos()).length, 2, "sem o Avisar no celular, nenhum aviso");
  });
});
