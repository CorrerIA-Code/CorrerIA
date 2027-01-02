// integrations/sensors.js: a ordem do que os sensores dizem, e o que se manda ao Home Assistant quando ele recusa, quando a casa não tem um e com a opção
// desligada. Casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { SENSOR_IDS, sensorStates, TaskSensors } from "../rootfs/app/integrations/sensors.js";
import { fakeLog, local } from "./_helpers.mjs";

const NOW = local(2026, 11, 6, 8, 30);
const task = (summary, due) => ({ uid: summary, summary, due, status: "needs_action" });
const LISTS = new Map([["todo.casa", { name: "Casa", features: 1 | 16 | 32, prefs: {} }]]);

/** Os sensores ligados a um Home Assistant que responde status; asked: os pedidos. */
function sensors(t, { rest = "http://ha", token = "x", enabled = true, status = () => 200 } = {}) {
  const asked = [];
  t.mock.method(globalThis, "fetch", async (url, { method = "GET" } = {}) => {
    asked.push(`${method} ${url.replace("http://ha/states/", "")}`);
    return new Response(null, { status: status(method) });
  });
  const on = { now: enabled };
  const s = new TaskSensors({ rest, token, log: fakeLog(), enabled: () => on.now, lists: () => LISTS, items: new Map([["todo.casa", [task("Varrer", "2026-11-06")]]]), dueOn: () => false });
  return { s, asked, on, take: () => asked.splice(0) };
}

describe("a ordem das tarefas nos sensores", () => {
  const order = (...tasks) => {
    const all = sensorStates(LISTS, new Map([["todo.casa", tasks]]), { now: NOW });
    return ["sensor.resolvia_atrasados", "sensor.resolvia_vence_hoje"].map((id) => all[id].attributes.tarefas.map((x) => x.tarefa));
  };
  it("as atrasadas pelo prazo, e depois pelo nome", () => {
    assert.deepEqual(order(task("Podar", "2026-11-04"), task("Aspirar", "2026-11-05"), task("Lavar", "2026-11-04"))[0], ["Lavar", "Podar", "Aspirar"]);
  });
  it("as de hoje pela hora, depois as sem hora, e no empate pelo nome", () => {
    assert.deepEqual(order(task("Varrer", "2026-11-06"), task("Dentista", "2026-11-06T15:00:00"), task("Aspirar", "2026-11-06"), task("Banco", "2026-11-06T09:00:00"), task("Almoço", "2026-11-06T15:00:00"))[1], ["Banco", "Almoço", "Dentista", "Aspirar", "Varrer"]);
  });
});

describe("os sensores e o Home Assistant", () => {
  it("numa casa sem Home Assistant, ou com os sensores desligados, nada se pede", async (t) => {
    for (const off of [{ rest: "" }, { token: "" }, { enabled: false }]) {
      const { s, asked } = sensors(t, off);
      await s.publish(NOW);
      assert.equal(await s.check(), false);
      if (!("enabled" in off)) await s.remove();
      assert.deepEqual(asked, [], JSON.stringify(off));
    }
  });

  it("desligados depois de mandar, não se conferem mais", async (t) => {
    const { s, on, take } = sensors(t);
    await s.publish(NOW);
    assert.ok(take().length);
    on.now = false;
    assert.equal(await s.check(), false);
    assert.deepEqual(take(), []);
  });

  it("o que saiu é apagado uma vez; com o Home Assistant recusando, de novo na vez seguinte", async (t) => {
    let answer = 500;
    const { s, take } = sensors(t, { status: (method) => (method === "DELETE" ? answer : 200) });
    const removed = async () => {
      await s.publish(NOW);
      return take().filter((x) => x.startsWith("DELETE"));
    };
    const gone = ["DELETE sensor.resolvia_atrasados", "DELETE sensor.resolvia_vence_hoje"];
    const first = await removed();
    assert.ok(gone.every((x) => first.includes(x)), first.join());
    assert.deepEqual(await removed(), first, "recusou: tenta de novo");
    answer = 404;
    assert.deepEqual(await removed(), first, "não existia: pronto");
    assert.deepEqual(await removed(), []);
  });

  it("desligar apaga todos", async (t) => {
    const { s, take } = sensors(t);
    await s.remove();
    assert.deepEqual(take(), SENSOR_IDS.map((id) => `DELETE ${id}`));
  });
});
