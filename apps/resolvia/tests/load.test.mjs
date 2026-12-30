// Pedir ao servidor e guardar o de uma tarefa (frontend/src/core/load.js): a resposta, a falta dela e o que a tela diz.
import "./_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { loadInto, renamedFrom, saveTask } from "../frontend/src/core/load.js";

const screen = (callWS, server = {}) => ({ hass: { resolvia: server, callWS }, draws: 0, said: [], requestUpdate() { this.draws++; }, _showToast(msg) { this.said.push(msg); } });

describe("loadInto: what a part of the screen shows", () => {
  it("hands over the answer and draws", async () => {
    const asked = [];
    const s = screen(async (m) => (asked.push(m), { ext: 1 }));
    await loadInto(s, "resolvia/x/get", (r) => (s.got = r), () => assert.fail());
    assert.deepEqual([s.got, s.draws, asked], [{ ext: 1 }, 1, [{ type: "resolvia/x/get" }]]);
  });

  it("without an answer, what was there stays, and it draws", async () => {
    const s = screen(async () => { throw new Error("fora do ar"); });
    await loadInto(s, "resolvia/x/get", () => assert.fail(), () => (s.got = "antes"));
    assert.deepEqual([s.got, s.draws, s.said], ["antes", 1, []]);
  });

  it("without the server of the app, nothing", async () => {
    for (const s of [screen(() => assert.fail(), null), { hass: null, requestUpdate: () => assert.fail() }]) await loadInto(s, "x", () => assert.fail(), () => assert.fail());
  });
});

describe("saveTask: something of a task", () => {
  it("sends, hands over the answer, draws and says it went", async () => {
    const s = screen(async (m) => ({ back: m.summary }));
    assert.equal(await saveTask(s, { type: "x", summary: "Pão" }, (r) => (s.got = r.back), "o lugar"), true);
    assert.deepEqual([s.got, s.draws], ["Pão", 1]);
  });

  it("did not go: says so, and nothing changes", async () => {
    const s = screen(async () => { throw new Error("x"); });
    assert.equal(await saveTask(s, { type: "x" }, () => assert.fail(), "o lugar"), false);
    assert.equal(s.draws, 0);
    assert.equal(s.said.length, 1);
    assert.match(String(s.said[0]), /Não consegui guardar o lugar\./);
    assert.equal(await saveTask(screen(() => assert.fail(), null), {}, () => assert.fail(), "x"), false, "sem o servidor");
  });

  it("the old name goes along only when there is one", () => {
    assert.deepEqual([renamedFrom(null), renamedFrom("Pão")], [{}, { previous_summary: "Pão" }]);
  });
});
