// Tudo o que a tela pede existe no servidor. Cada função do api.js é chamada com valores inventados: o nome do pedido (ou o caminho, nos que vão por
// HTTP) tem de estar no server.js, com o que a tela manda.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import "./_lit.mjs";

const { Api } = await import("../frontend/src/api/api.js");
const server = readFileSync(new URL("../rootfs/app/server.js", import.meta.url), "utf8");

/** Um Api sem conexão: o que ele pede fica em `pedidos`. */
function noNetwork(t) {
  const requests = [];
  const api = Object.create(Api.prototype);
  api.conn = {
    sendMessagePromise: async (m) => (requests.push(m), { ok: true }),
    subscribeMessage: (cb, m) => (requests.push(m), () => {}),
  };
  const before = { location: globalThis.location, fetch: globalThis.fetch };
  globalThis.location = { href: "https://casa.exemplo/api/hassio_ingress/abc/" };
  globalThis.fetch = async (url, o) => (requests.push({ caminho: new URL(url).pathname.split("/abc/")[1], ...o }), new Response('{"ok":true}', { status: 200 }));
  t.after(() => Object.assign(globalThis, before));
  return { api, pedidos: requests };
}

test("cada pedido da tela pela conexão tem quem responda no servidor", async (t) => {
  const { api, pedidos: requests } = noNetwork(t);
  const calls = {
    bootstrap: [], novidades: [], subscribe: [() => {}], savePage: [{ id: "p1" }], checkLine: ["p1", 2, "Leite", true, "x"], gravarComecar: ["b1"], gravarEscrever: ["g1"], gravarApagar: ["g1"],
    deletePage: ["p1"], saveBlock: [{ id: "b1" }], markLine: ["p1", "2026-12-27T08:00", "Leite", true], saveWifi: ["p1", null], descreveFoto: ["p1", "ab12cd3h", "Portão"], deleteBlock: ["b1"], restoreBlock: ["b1"], apagados: [],
    voltaApagado: ["a1"], versoesDaFolha: ["p1"], voltarFolha: ["p1", "2026-12-27T08:00"], people: [], saveCategory: [{ id: "c1" }], deleteCategory: ["c1"], aiStatus: [], historico: [],
    notebook: [], notebookMandar: ["b1"], cardapioDia: ["b1", 1, null], cardapioVencendo: [], comprasSaber: [["leite"]], comprasPor: [["leite"]], comprasTirar: [["leite"]], aiUsage: [],
    chat: [[], {}], saveSettings: [{ app: {} }], versions: [], restoreVersion: ["v1"], backups: [], createBackup: [], restoreBackup: ["b.zip"], eraseAll: [],
  };
  for (const [name, args] of Object.entries(calls)) await api[name](...args);
  for (const fresh of [false, true]) {
    await api.rooms(fresh);
    await api.voiceStatus(fresh);
  }
  assert.equal(requests.length, Object.keys(calls).length + 4);
  for (const p of requests) assert.ok(server.includes(`"${p.type}"`), `${p.type} não existe no server.js`);
  const src = (kind) => requests.find((p) => p.type === kind);
  assert.deepEqual(src("memoria/page/check"), { type: "memoria/page/check", page_id: "p1", n: 2, text: "Leite", done: true, foi: "x" });
  assert.deepEqual(src("memoria/cardapio/dia"), { type: "memoria/cardapio/dia", block_id: "b1", dia: 1, escolha: null });
  assert.deepEqual(src("memoria/compras/por"), { type: "memoria/compras/por", nomes: ["leite"] });
});

test("e os que levam um arquivo, a voz ou um link vão por HTTP, num caminho que o servidor atende", async (t) => {
  const { api, pedidos: requests } = noNetwork(t);
  await api.gravarSom("g1", 0, new Uint8Array(4));
  await api.voiceText(new Int16Array(4));
  await api.chat([], {}, [{ name: "a.png" }]);
  await api.importFile({ name: "Bloco da casa.docx" });
  await api.importTexts([{ nome: "a.txt", texto: "Leite" }]);
  await api.mandaFoto(new Blob(["x"]));
  await api.receita("https://receitas.exemplo/bolo");
  await api.extract({ text: "Leite" });
  assert.deepEqual(requests.map((p) => p.caminho), ["api/gravar", "api/voice", "api/chat", "api/import", "api/import", "api/foto", "api/receita", "api/extract"]);
  for (const p of requests) {
    assert.equal(p.method, "POST");
    assert.ok(server.includes(`/${p.caminho}"`), `${p.caminho} não existe no server.js`);
  }
  assert.equal(requests[3].headers["x-file-name"], "Bloco%20da%20casa.docx");
  assert.deepEqual(JSON.parse(requests[6].body), { url: "https://receitas.exemplo/bolo" });
});

test("os endereços que a tela abre ficam dentro do app", (t) => {
  const { api } = noNetwork(t);
  const base = "https://casa.exemplo/api/hassio_ingress/abc/";
  assert.equal(api.wifiPdfUrl("p 1"), base + "wifi.pdf?folha=p%201");
  assert.equal(api.reportUrl("de=2026-12-01"), base + "relatorio?de=2026-12-01");
  assert.equal(api.exportUrl("json"), base + "api/export/json");
  assert.equal(api.fotoUrl("f1"), "foto/f1");
});
