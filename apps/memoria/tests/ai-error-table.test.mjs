// As palavras que dizem por que a IA recusou vêm da tabela do GitHub também no MemorIA: baixada ao ligar, com Usar IA ligado, e guardada para o próximo início.
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { close, enable } from "./_server.mjs";

const TABLE = JSON.parse(fs.readFileSync(new URL("../rootfs/app/tables/ai-errors.json", import.meta.url), "utf8"));
const NEW = { ...TABLE, updated: "2026-12-31" };

describe("a tabela dos erros da IA", () => {
  let github;
  let address;
  const requests = [];
  before(async () => {
    github = http.createServer((req, res) => (requests.push(req.url), res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify(NEW))));
    await new Promise((ok) => github.listen(0, "127.0.0.1", ok));
    address = `http://127.0.0.1:${github.address().port}/tables`;
  });
  after(async () => {
    await close();
    await new Promise((ok) => github.close(ok));
  });
  const start = (data) => enable(data, { env: { TABELAS_URL: address, MEMORIA_TABELAS_MS: "100" } });

  it("com Usar IA desligado, nada é pedido", async () => {
    await start({ blocks: [], pages: [], app: { ai_off: true } });
    await new Promise((ok) => setTimeout(ok, 900));
    assert.deepEqual(requests, []);
  });
  it("com Usar IA ligado, a mais nova desce e fica guardada", async () => {
    const { dir } = await start({ blocks: [], pages: [] });
    const saved = path.join(dir, "tabelas", "ai-errors.json");
    for (let i = 0; i < 60 && !fs.existsSync(saved); i++) await new Promise((ok) => setTimeout(ok, 100));
    assert.equal(JSON.parse(fs.readFileSync(saved, "utf8")).updated, "2026-12-31");
    assert.deepEqual(requests, ["/tables/ai-errors.json", "/tables/service-limits.json"]);
  });
});
