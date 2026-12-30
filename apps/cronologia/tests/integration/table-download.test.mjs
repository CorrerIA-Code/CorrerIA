// As tabelas que mudam por fora descem em toda casa, mesmo sem nenhuma opção com linha em Dados › Tabelas: a página do passo a passo do Outlook e as
// palavras dos erros da IA não dependem de opção nenhuma.
import { after, before, describe, it } from "node:test";
import fs from "node:fs";
import http from "node:http";
import { startStack, waitFor } from "./harness.mjs";

const read = (name) => JSON.parse(fs.readFileSync(new URL(`../../rootfs/app/tables/${name}`, import.meta.url), "utf8"));

describe("as tabelas, numa casa sem nenhuma opção ligada", () => {
  let github, stack;
  const requests = [];
  before(async () => {
    github = http.createServer((req, res) => (requests.push(req.url), res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify({ ...read(req.url.split("/").pop()), updated: "2026-12-31" }))));
    await new Promise((ok) => github.listen(0, "127.0.0.1", ok));
    stack = await startStack({ data: { app: { feriados: false } }, env: { TABELAS_URL: `http://127.0.0.1:${github.address().port}/tables`, CRONOLOGIA_TABELAS_MS: "100" } });
  });
  after(async () => {
    if (stack) await stack.stop();
    await new Promise((ok) => github.close(ok));
  });
  it("a dos endereços e a dos erros da IA são pedidas", async () => {
    await waitFor(() => ["service-addresses", "ai-errors"].every((name) => requests.includes(`/tables/${name}.json`)), { what: "as duas tabelas" });
  });
});
