// O que os três apps em Lit pedem igual ao servidor (shared/lit/connection.js, o ApiBase), por uma conexão de mentira: o tipo de cada pedido e o que
// vai nele, quem ouve a conexão cair e voltar, e o que a pessoa largou sem salvar. O mesmo teste nos três apps.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import "./_lit.mjs";

const { APP } = await import("../frontend/src/core/app.js");
globalThis.location = new URL("https://casa.exemplo/api/hassio_ingress/xyz/");
let ws;
globalThis.WebSocket = class {
  constructor(url) {
    Object.assign(this, { url, mandados: [] });
    ws = this;
  }
  send(t) {
    this.mandados.push(JSON.parse(t));
  }
  diz(o) {
    this.onmessage({ data: JSON.stringify(o) });
  }
};
const { ApiBase } = await import("../frontend/src/shared/connection.js");

beforeEach(() => mock.timers.enable({ apis: ["setTimeout"] }));
afterEach(() => mock.timers.reset());

describe("os pedidos", () => {
  it("cada um com o nome dele neste app, e a resposta volta para quem pediu", async () => {
    const api = new ApiBase();
    assert.equal(ws.url, "wss://casa.exemplo/api/hassio_ingress/xyz/ws");
    ws.onopen();
    const cases = [
      [() => api.bootstrap(), "bootstrap"],
      [() => api.dadosEntendi(), "dados/entendi"],
      [() => api.memoriaIa("add", { texto: "A Ana acorda às 6" }), "memoria_ia/add", { texto: "A Ana acorda às 6" }],
      [() => api.memoriaIa("get"), "memoria_ia/get"],
      [() => api.novidades(), "novidades"],
      [() => api.aiStatus(), "ai/status"],
      [() => api.voiceStatus(), "voice/status"],
      [() => api.voiceStatus(true), "voice/status", { fresh: true }],
      [() => api.apagados(), "apagados/list"],
      [() => api.versions(), "versions/list"],
      [() => api.restoreVersion("v1.json"), "versions/restore", { name: "v1.json" }],
      [() => api.backups(), "backups/list"],
      [() => api.createBackup(), "backups/create"],
      [() => api.restoreBackup("b.zip"), "backups/restore", { name: "b.zip" }],
    ];
    for (const [asks, kind, data = {}] of cases) {
      const comes = asks();
      const { id, ...msg } = ws.mandados.at(-1);
      assert.deepEqual(msg, { type: `${APP.chave}/${kind}`, ...data });
      ws.diz({ type: "result", id, success: true, result: { veio: kind } });
      assert.deepEqual(await comes, { veio: kind });
    }
  });

  it("o Quem abre este app vai por HTTP: sem nada, só lê; com o que mudou, grava", async () => {
    const requests = [];
    mock.method(globalThis, "fetch", async (url, o) => (requests.push([String(url), o.method || "GET", o.body]), { ok: true, json: async () => ({ todos: true }) }));
    const api = new ApiBase();
    assert.deepEqual(await api.acesso(), { todos: true });
    await api.acesso({ todos: false });
    mock.restoreAll();
    const where = "https://casa.exemplo/api/hassio_ingress/xyz/api/acesso";
    assert.deepEqual(requests, [[where, "GET", undefined], [where, "POST", '{"todos":false}']]);
  });

  it("o que a pessoa largou antes de a conexão abrir não vai depois; o resto vai", async () => {
    const api = new ApiBase();
    const save = api.call("salvar", { nome: "Casa" });
    const read = api.call("ler");
    api.conn.larga(["salvar"]);
    await assert.rejects(save, { code: "largado" });
    ws.onopen();
    assert.deepEqual(ws.mandados.map((m) => m.type), ["ler"]);
    ws.diz({ type: "result", id: ws.mandados[0].id, success: true, result: 1 });
    assert.equal(await read, 1);
  });
});

it("quem ouve a conexão: caiu, voltou, o Home Assistant que sai e volta, e os dados que não abriram", () => {
  mock.method(globalThis, "fetch", async () => ({ ok: true, json: async () => ({}) }));
  const api = new ApiBase();
  const heard = [];
  api.onStatus((s) => heard.push(["conexão", s]));
  api.onHa((s) => heard.push(["casa", s]));
  api.onDados((d) => heard.push(["dados", d]));
  api.onReconnect(() => heard.push(["voltou"]));
  ws.onopen();
  ws.diz({ type: "dados", nao_abriu: "2026-11-20", falha: false });
  ws.diz({ type: "ha", up: false });
  mock.timers.tick(3000);
  ws.diz({ type: "ha", up: true });
  ws.onclose();
  mock.timers.tick(1000);
  ws.onopen();
  mock.restoreAll();
  assert.deepEqual(heard, [
    ["dados", null],
    ["conexão", true],
    ["dados", { voltou: undefined, nao_abriu: "2026-11-20", falha: false }],
    ["casa", false],
    ["casa", true],
    ["conexão", false],
    ["dados", null],
    ["conexão", true],
    ["voltou"],
  ]);
});
