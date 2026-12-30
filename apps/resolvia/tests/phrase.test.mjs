// Integrations/error-phrase.js, o que vai para a tela quando um pedido não dá certo e o que vai só para o registro.
import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { HomeAssistant, toScreen, HA_REFUSED, FAILED_MSG } from "../rootfs/app/integrations/error-phrase.js";
import { HA_DOWN, SCREEN_WAIT } from "../rootfs/app/shared/ha.js";

const error = (message, more = {}) => Object.assign(new Error(message), more);

describe("integrations/error-phrase.js: o que a pessoa lê", () => {
  it("a frase que o app escreveu vai como está, com o code dela", () => {
    assert.deepEqual(toScreen(error("A IA está desligada.", { code: "ai_off" })), { code: "ai_off", message: "A IA está desligada.", crua: "" });
    assert.deepEqual(toScreen(error("Falta o nome da lista.", { status: 400 })), { code: "failed", message: "Falta o nome da lista.", crua: "" }, "a de uma ferramenta não tem code");
    assert.deepEqual(toScreen(error(HA_DOWN, { code: "ha_fora" })), { code: "ha_fora", message: HA_DOWN, crua: "" });
  });
  it("o que o Home Assistant recusou: a frase da família, o code dele, e a mensagem para o registro", () => {
    const src = error("extra keys not allowed @ data['due_datetime']", { code: "invalid_format", doHA: true });
    assert.deepEqual(toScreen(src), { code: "invalid_format", message: HA_REFUSED, crua: "extra keys not allowed @ data['due_datetime']" });
    assert.deepEqual(toScreen(error("Request failed", { doHA: true })), { code: "failed", message: HA_REFUSED, crua: "Request failed" });
  });
  it("um erro do programa ou do sistema: não deu certo, e a mensagem para o registro", () => {
    assert.deepEqual(toScreen(new TypeError("x is not a function")), { code: "failed", message: FAILED_MSG, crua: "x is not a function" });
    assert.deepEqual(toScreen(error("EACCES: permission denied", { code: "EACCES" })), { code: "failed", message: FAILED_MSG, crua: "EACCES: permission denied" });
    assert.deepEqual(toScreen("sem objeto"), { code: "failed", message: FAILED_MSG, crua: "sem objeto" });
    assert.deepEqual(toScreen(null), { code: "failed", message: FAILED_MSG, crua: "null" });
  });
});

describe("integrations/error-phrase.js: a marca do que o Home Assistant recusou", () => {
  const isEnabled = () => {
    const ha = new HomeAssistant("ws://casa", "x", { info() {}, warn() {}, error() {} });
    ha.ready = true;
    ha.ws = { send() {}, close() {} };
    return ha;
  };
  it("a recusa ganha a marca, também na assinatura; a resposta certa passa", async () => {
    const ha = isEnabled();
    const a = ha.sendNow({ type: "x" });
    const b = ha.sendNow({ type: "y" });
    const s = ha.subscribe({ type: "todo/item/subscribe" }, () => {}, () => {});
    ha._onMessage({ type: "result", id: 1, success: false, error: { code: "not_found", message: "Service not found." } });
    ha._onMessage({ type: "result", id: 2, success: true, result: 7 });
    ha._onMessage({ type: "result", id: 3, success: false, error: { code: "invalid_entity_id", message: "To-do list entity not found" } });
    await assert.rejects(a, { code: "not_found", message: "Service not found.", doHA: true });
    assert.equal(await b, 7);
    await assert.rejects(s.ready, { code: "invalid_entity_id", doHA: true });
  });
  it("sem resposta, ou com a conexão caída: a frase da família, sem a marca", async () => {
    const ha = isEnabled();
    const noBrand = (code) => (e) => e.code === code && e.message === HA_DOWN && !("doHA" in e);
    await assert.rejects(ha.sendNow({ type: "x" }, 5), noBrand("timeout"));
    const p = ha.sendNow({ type: "y" });
    ha.stopped = true; // não tenta de novo
    ha._onClose();
    await assert.rejects(p, noBrand("disconnected"));
  });
});

describe("2.177.0: o pedido de uma tela que chega com o Home Assistant fora não grava quando ele volta", () => {
  const newItem = () => {
    const ha = new HomeAssistant("ws://casa", "x", { info() {}, warn() {}, error() {} });
    const were = [];
    ha.ws = { send: (t) => were.push(JSON.parse(t).type), close() {} };
    return { ha, foram: were };
  };
  const WRITES = { type: "call_service", domain: "todo", service: "add_item" };
  const answers = (ha) => {
    for (const id of [...ha.pending.keys()]) ha._onMessage({ type: "result", id, success: true, result: id });
  };
  const back = (ha) => {
    ha.ready = true;
    for (const w of ha.waiters.splice(0)) w();
  };

  it("o que grava falha na hora; o que só lê, e o serviço que devolve uma resposta, esperam a volta", async () => {
    const { ha, foram: were } = newItem();
    for (const m of [WRITES, { type: "todo/item/move" }]) await assert.rejects(ha.pedido(() => ha.send(m)), { code: "disconnected", message: HA_DOWN }, m.type);
    const reads = [{ type: "todo/item/list" }, { type: "call_service", domain: "ai_task", return_response: true }].map((m) => ha.pedido(() => ha.send(m)));
    await new Promise(setImmediate);
    assert.deepEqual(were, []);
    back(ha);
    await new Promise(setImmediate);
    assert.deepEqual(were, ["todo/item/list", "call_service"], "o que grava não vai depois");
    answers(ha);
    assert.equal((await Promise.all(reads)).length, 2);
  });

  it("o pedido que chegou com ele no ar espera uma queda curta; o que o app faz sozinho espera o quanto for preciso", async () => {
    mock.timers.enable({ apis: ["setTimeout"] });
    try {
      const { ha, foram: were } = newItem();
      ha.ready = true;
      const p = ha.pedido(async () => {
        ha.ready = false; // cai no meio
        return ha.send(WRITES);
      });
      const alone = ha.send(WRITES);
      // o trabalho que um pedido começou e segue depois da resposta também é do app
      let after;
      ha.ready = false;
      await ha.pedido(async () => {
        after = new Promise((ok) => setImmediate(() => ok(ha.send(WRITES))));
      });
      const failure = assert.rejects(p, { code: "ha_fora", message: HA_DOWN });
      await new Promise(setImmediate);
      mock.timers.tick(SCREEN_WAIT);
      await failure;
      assert.deepEqual(were, []);
      back(ha);
      await new Promise(setImmediate);
      assert.deepEqual(were, ["call_service", "call_service"]);
      answers(ha);
      assert.equal((await Promise.all([alone, after])).length, 2);
    } finally {
      mock.timers.reset();
    }
  });
});
