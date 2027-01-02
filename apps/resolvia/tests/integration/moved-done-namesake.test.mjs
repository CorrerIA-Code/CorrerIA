// A concluída que muda para uma lista onde já há outra com o mesmo nome, e a que alguém reabriu antes de mudar (services/moved-done.js). Tarefas inventadas.
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { items, Stack, waitFor } from "./_harness.mjs";

const HOME = "todo.casa";
const GOOGLE = "todo.google_tasks";

let stack, c;
before(async () => {
  stack = await new Stack({ fakeEnv: { FAKE_HA_EXTRA: "1" } }).start();
  c = await stack.client({ "x-remote-user-id": "u-ana", "x-remote-user-name": "ana" });
});
after(() => stack && stack.stop());

const service = (name, entity_id, service_data, more = {}) => c.call("call_service", { domain: "todo", service: name, service_data, target: { entity_id }, ...more });
const named = async (id, summary) => (await items(c, id)).filter((i) => i.summary === summary);
async function made(id, summary) {
  await service("add_item", id, { item: summary });
  return (await named(id, summary))[0].uid;
}

describe("mudar de lista uma tarefa concluída", () => {
  it("a que já estava lá com o mesmo nome continua pendente; concluída, só a que chegou", async () => {
    const there = await made(GOOGLE, "Comprar gás");
    const old = await made(HOME, "Comprar gás");
    await service("update_item", HOME, { item: old, status: "completed" });
    await service("add_item", GOOGLE, { item: "Comprar gás" }, { feita: { entity_id: HOME, uid: old } });
    const now = await named(GOOGLE, "Comprar gás");
    assert.equal(now.length, 2);
    assert.equal(now.find((i) => i.uid === there).status, "needs_action");
    assert.equal(now.find((i) => i.uid !== there).status, "completed");
  });

  it("a que alguém reabriu no meio do caminho chega pendente", async () => {
    const old = await made(HOME, "Lavar o portão");
    await waitFor(async () => (await named(HOME, "Lavar o portão"))[0].status === "needs_action", { what: "a tarefa na lista" });
    await service("add_item", GOOGLE, { item: "Lavar o portão" }, { feita: { entity_id: HOME, uid: old } });
    assert.equal((await named(GOOGLE, "Lavar o portão"))[0].status, "needs_action");
  });
});
