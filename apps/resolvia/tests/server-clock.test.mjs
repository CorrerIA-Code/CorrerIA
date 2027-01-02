// server.js: de quanto em quanto tempo o servidor faz cada coisa, e o que ele faz quando o Home Assistant liga ou conta uma mudança.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import { open, openServer } from "./_server.mjs";
import { AGAIN } from "../rootfs/app/shared/retry.js";
import { houseDial } from "../rootfs/app/shared/phone-codes.js";
import { flushPromises } from "./_helpers.mjs";

const SEC = 1000;
const MIN = 60 * SEC;
const HOUR = 60 * MIN;
const zone = process.env.TZ;
after(() => void (process.env.TZ = zone));

const s = await openServer({ whole: true });
const times = (name, every) => s.timers.filter((t) => t.every === every && String(t.fn).includes(name)).map((t) => t.ms);
const ready = async () => {
  s.ha.emit("ready");
  for (let k = 0; k < 5; k++) await flushPromises();
};

describe("o relógio do servidor", () => {
  it("cada coisa no seu tempo", () => {
    assert.deepEqual(
      Object.fromEntries(["messagesLeft.conferir", "function publishPresence", "access.conferir", "holidaysApi.atualizar", "tablesInUse", "taskSensors.publish", "taskSensors.check", "correria.publish", "function adoptOwners", "dueAlert.tick", "remember.tick", "arrive.tick", "snapshotNow", "autoBackup", "store.dailyBackup"].map((n) => [n, times(n, true)])),
      {
        "messagesLeft.conferir": [MIN],
        "function publishPresence": [15 * MIN],
        "access.conferir": [MIN],
        "holidaysApi.atualizar": [6 * HOUR],
        tablesInUse: [HOUR],
        "taskSensors.publish": [15 * MIN],
        "taskSensors.check": [5 * MIN],
        "correria.publish": [15 * MIN],
        "function adoptOwners": [MIN],
        "dueAlert.tick": [MIN],
        "remember.tick": [MIN],
        "arrive.tick": [MIN],
        snapshotNow: [15 * MIN],
        autoBackup: [HOUR],
        "store.dailyBackup": [HOUR],
      },
    );
    assert.deepEqual(["holidaysApi.atualizar", "tablesInUse", "autoBackup"].map((n) => times(n, false)), [[20 * SEC], [MIN], [MIN]], "a primeira vez, pouco depois de abrir");
  });

  it("um backup de centenas de MB numa ligação lenta tem uma hora para descer", () => {
    assert.equal(s.servers[0].requestTimeout, HOUR);
  });

  it("os sensores que o Home Assistant esqueceu voltam, e o da IA só com ele ligado", async (t) => {
    const { usage } = s.context;
    const published = [];
    let [gone, on] = [false, false];
    t.mock.method(usage, "publish", async () => void published.push("IA"));
    t.mock.method(usage, "enabled", () => on);
    t.mock.method(s.wiring.taskSensors, "check", async () => gone);
    const check = s.timers.find((t) => String(t.fn).includes("taskSensors.check"));
    for ([gone, on] of [[false, true], [true, false], [true, true]]) {
      check.fn();
      await flushPromises();
      assert.deepEqual(published, gone && on ? ["IA"] : [], `sumiu: ${gone}, ligado: ${on}`);
    }
  });
});

describe("o Home Assistant ligou", () => {
  it("a lista que ele recusou na primeira leitura vem na outra, 5 segundos depois", async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    let refuses = 1;
    s.answers.get_states = () => {
      if (refuses-- > 0) throw new Error("ainda abrindo");
      return [{ entity_id: "todo.casa", state: "1", attributes: { friendly_name: "Casa", supported_features: 127 } }];
    };
    await ready();
    assert.equal(s.context.todoStates.size, 0);
    t.mock.timers.tick(AGAIN[0]);
    for (let k = 0; k < 5; k++) await flushPromises();
    assert.deepEqual([...s.context.todoStates.keys()], ["todo.casa"]);
  });

  it("o fuso e o país são os dele; sem dizer, ficam os de antes", async () => {
    s.answers.get_config = { time_zone: "America/Manaus", country: "PT" };
    await ready();
    assert.deepEqual([process.env.TZ, houseDial()], ["America/Manaus", "351"]);
    s.answers.get_config = {};
    await ready();
    assert.deepEqual([process.env.TZ, houseDial()], ["America/Manaus", "55"]);
  });

  it("o sensor da IA que sobrou de antes sai uma vez, e só com os sensores desligados", async () => {
    const removed = () => s.rest.filter((r) => r.method === "DELETE").length;
    const { usage } = s.context;
    assert.equal(removed(), 1, "nas ligações de cima, uma vez só");
    await ready();
    assert.equal(removed(), 1);
    assert.equal(usage.enabled(), false);
  });

  it("a casa em que nenhuma lista tem dono abre com o De quem é como estava", () => {
    assert.equal(s.store.prefs.app.owners_on, undefined);
  });
});

describe("o que o Home Assistant conta", () => {
  it("a lista que mudou de endereço leva o nome e os pontos; outra mudança dela não mexe em nada", () => {
    s.store.setListPrefs("todo.casa", { name: "Nossa casa" });
    s.store.setPoints("todo.casa", "Varrer", 10);
    s.fire("entity_registry_updated", { action: "update", entity_id: "todo.casa" });
    s.fire("entity_registry_updated", { action: "create", entity_id: "todo.nova", old_entity_id: "todo.casa" });
    s.fire("entity_registry_updated", { action: "update", entity_id: "todo.casa", old_entity_id: "todo.casa" });
    assert.deepEqual([s.store.prefs.lists, s.said.of("info").filter((m) => m.includes("agora é"))], [{ "todo.casa": { name: "Nossa casa" } }, []]);
    s.fire("entity_registry_updated", { action: "update", entity_id: "todo.lar", old_entity_id: "todo.casa" });
    assert.deepEqual([s.store.prefs.lists, s.store.points], [{ "todo.lar": { name: "Nossa casa" } }, { "todo.lar": { varrer: 10 } }]);
  });

  it("a tarefa que o CronologIA levou perde a repetição na hora", async () => {
    s.list("todo.jardim", "Jardim", 127, [open("j1", "Regar a horta"), open("j2", "Podar")]);
    for (const [uid, summary] of [["j1", "Regar a horta"], ["j2", "Podar"]]) s.lists.recurring.setRule({ entity_id: "todo.jardim", uid, summary, days: 2 });
    assert.deepEqual(s.published().repete, { "todo.jardim": { j1: 2, j2: 2 } }, "os outros módulos já sabem da repetição");
    s.fire("resolvia_esquecer", { entity_id: "todo.jardim", uids: ["j1"], tarefas: ["Regar a horta"] });
    await flushPromises();
    assert.deepEqual(Object.values(s.store.rules).map((r) => r.summary), ["Podar"]);
  });

  it("a que ele levou com o ResolvIA fechado perde a repetição antes de a lista chegar", async () => {
    s.context.todoStates.clear();
    s.answers.get_states = () => new Promise(() => {}); // as listas ainda não vieram
    const waiting = (id, evento, dados) => ({ id: `${Date.now().toString(36)}-${id}`, em: Date.now(), evento, dados });
    s.writeShare("cronologia/recados.json", { app: "cronologia", recados: [waiting("00000001", "resolvia_comodo", { entity_id: "todo.jardim", tarefa: "Podar", uids: ["j2"] })] });
    s.alerts.messagesLeft.desde = 0;
    await ready();
    assert.equal(Object.keys(s.store.rules).length, 1, "o recado do cômodo não tira a repetição");
    s.writeShare("cronologia/recados.json", { app: "cronologia", recados: [waiting("00000002", "resolvia_esquecer", { entity_id: "todo.jardim", uids: ["j2"], tarefas: ["Podar"] })] });
    await ready();
    assert.deepEqual(s.store.rules, {});
  });
});
