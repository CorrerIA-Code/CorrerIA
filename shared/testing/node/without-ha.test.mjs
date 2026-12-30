// O app sem o Home Assistant (shared/ha.js, igual nos três apps em Lit): o pedido de uma tela desiste em 8 s com uma frase
// clara, o trabalho do app espera o quanto for, e as telas abertas ouvem quando ele cai e quando volta. Antes, a tarefa
// concluída sem ele sumia da lista e ninguém dizia nada. O mesmo arquivo nos três.
import { describe, it, mock, afterEach } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";

const { HAClient, HA_DOWN, SCREEN_WAIT, screenRequest } = await import("../rootfs/app/shared/ha.js");

afterEach(() => mock.timers.reset());
const breathingRoom = async () => {
  for (let i = 0; i < 20; i++) await Promise.resolve();
};

/** O cliente com uma conexão de mentira: liga() (o Home Assistant responde) e cai(). */
function client({ ligado: isEnabled = true } = {}) {
  mock.timers.enable({ apis: ["setTimeout"] });
  const notices = [];
  const c = new HAClient("ws://ha/api/websocket", "tok", { info() {}, error() {}, debug() {}, warn: (m) => notices.push(m) });
  c._scheduleReconnect = () => {};
  const turnsOn = () => {
    c.ws = { send: (t) => trips.push(JSON.parse(t)), close: () => c._onClose() };
    c._onMessage({ type: "auth_ok", ha_version: "2026.12.1" });
  };
  const trips = [];
  if (isEnabled) turnsOn();
  return { c, avisos: notices, idas: trips, liga: turnsOn, cai: () => c._onClose(), tipos: () => trips.map((m) => m.type) };
}

/** Uma tela aberta: o websocket dela, com o que ouviu. */
class Screen extends EventEmitter {
  ouviu = [];
  send(text) {
    this.ouviu.push(JSON.parse(text));
  }
}

describe("sem o Home Assistant: o pedido de uma tela", () => {
  it("desiste em 8 s com a frase para a pessoa e não vai depois; o trabalho do app espera ele voltar", async () => {
    const { c, liga: turnsOn, tipos: kinds } = client({ ligado: false });
    let failure = null;
    screenRequest(() => c.send({ type: "concluir" })).catch((err) => (failure = err));
    c.send({ type: "trabalho" });
    await breathingRoom();
    mock.timers.tick(SCREEN_WAIT - 1);
    await breathingRoom();
    assert.equal(failure, null);
    mock.timers.tick(1);
    await breathingRoom();
    assert.deepEqual([failure.code, failure.message], ["ha_fora", HA_DOWN]);
    assert.equal(HA_DOWN, "O Home Assistant não respondeu. Espere um pouco e tente de novo.");
    mock.timers.tick(3600000);
    turnsOn();
    await breathingRoom();
    assert.deepEqual(kinds(), ["trabalho"], "o que a tela ouviu como falha não vai depois");
  });

  it("uma queda curta não se nota: o pedido vai quando ele volta", async () => {
    const { c, cai: falls, liga: turnsOn, tipos: kinds, idas: trips } = client();
    falls();
    const p = screenRequest(() => c.send({ type: "adicionar" }));
    await breathingRoom();
    mock.timers.tick(3000);
    turnsOn();
    await breathingRoom();
    assert.deepEqual(kinds(), ["adicionar"]);
    c._onMessage({ id: trips[0].id, type: "result", success: true, result: "ok" });
    assert.equal(await p, "ok");
    mock.timers.tick(SCREEN_WAIT); // o limite que não venceu não recusa mais nada
  });

  it("o que segue por trás depois da resposta espera como o trabalho do app", async () => {
    const { c, liga: turnsOn, tipos: kinds } = client({ ligado: false });
    let failure = null;
    const response = await screenRequest(async () => {
      setTimeout(() => c.send({ type: "depois" }).catch((err) => (failure = err)), 10);
      return "salvo";
    });
    assert.equal(response, "salvo");
    mock.timers.tick(10);
    await breathingRoom();
    mock.timers.tick(60000);
    await breathingRoom();
    assert.equal(failure, null);
    turnsOn();
    await breathingRoom();
    assert.deepEqual(kinds(), ["depois"]);
  });

  it("a abertura da tela espera o quanto for (0); um limite pedido vale também fora de um pedido", async () => {
    const { c, liga: turnsOn } = client({ ligado: false });
    let didOpen = false;
    screenRequest(() => c.whenReady(0)).then(() => (didOpen = true));
    const doImport = c.whenReady(SCREEN_WAIT);
    mock.timers.tick(SCREEN_WAIT);
    await assert.rejects(doImport, { code: "ha_fora", message: HA_DOWN });
    mock.timers.tick(600000);
    await breathingRoom();
    assert.equal(didOpen, false);
    turnsOn();
    await breathingRoom();
    assert.equal(didOpen, true);
    await c.whenReady(1);
  });

  it("sem resposta no tempo e com a conexão perdida: a mesma frase; o que foi pedido fica no registro", async () => {
    const { c, avisos: notices, cai: falls } = client();
    const slow = c.sendNow({ type: "lento" }, 5000);
    mock.timers.tick(5000);
    await assert.rejects(slow, { code: "timeout", message: HA_DOWN });
    assert.match(notices[0], /\(lento\)/);
    const lost = c.sendNow({ type: "x" });
    falls();
    await assert.rejects(lost, { code: "disconnected", message: HA_DOWN });
    await assert.rejects(c.sendNow({ type: "x" }), { code: "disconnected", message: HA_DOWN });
  });
});

describe("sem o Home Assistant: as telas abertas", () => {
  it("ouvem quando ele cai e quando volta; a que abre sem ele ouve na hora; a que fechou, nada", () => {
    const { c, cai: falls, liga: turnsOn } = client();
    const ana = new Screen();
    const beto = new Screen();
    c.avisar(ana);
    c.avisar(beto);
    assert.deepEqual(ana.ouviu, [], "com ele, nada a dizer");
    falls();
    assert.deepEqual(ana.ouviu, [{ type: "ha", up: false }]);
    beto.emit("close");
    const newOne = new Screen();
    c.avisar(newOne);
    assert.deepEqual(newOne.ouviu, [{ type: "ha", up: false }]);
    falls(); // caiu de novo antes de voltar: já foi dito
    turnsOn();
    assert.deepEqual(ana.ouviu, [{ type: "ha", up: false }, { type: "ha", up: true }]);
    assert.deepEqual(newOne.ouviu.at(-1), { type: "ha", up: true });
    assert.deepEqual(beto.ouviu, [{ type: "ha", up: false }]);
  });
});
