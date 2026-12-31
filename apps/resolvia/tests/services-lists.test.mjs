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
const { setTodoState, syncItemSubs, recurring } = await import("../rootfs/app/services/lists.js");
const { ha, ages } = await import("../rootfs/app/services/context.js");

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
