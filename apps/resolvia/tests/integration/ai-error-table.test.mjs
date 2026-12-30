// The words that say why the AI refused come from the table on GitHub with Usar IA on, even with no other table in use (no holiday, no repair): it has no line in the card Tabelas.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { Stack, waitFor } from "./_harness.mjs";
import { httpServer } from "../_helpers.mjs";

const read = (name) => JSON.parse(fs.readFileSync(new URL(`../../rootfs/app/tables/${name}`, import.meta.url), "utf8"));

describe("the table of the AI errors", () => {
  let github, stack;
  before(async () => {
    github = await httpServer((req, res) => res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify({ ...read(req.url.split("/").pop()), updated: "2026-12-31" })));
    stack = new Stack({ appEnv: { TABELAS_URL: `${github.url}/tables`, RESOLVIA_TABELAS_MS: "150" } });
    await stack.start();
  });
  after(async () => {
    if (stack) await stack.stop();
    if (github) await github.close();
  });
  it("is asked for with nothing else in use, and never shows in the card nor in the notice", async () => {
    await waitFor(() => github.requests.some((r) => r.url === "/tables/ai-errors.json"), { what: "the table of the AI errors" });
    const c = await stack.client();
    assert.deepEqual((await c.call("resolvia/bootstrap")).tables, []);
    assert.deepEqual((await c.call("resolvia/tables/refresh")).changed.filter((name) => typeof name !== "string"), []);
  });
});
