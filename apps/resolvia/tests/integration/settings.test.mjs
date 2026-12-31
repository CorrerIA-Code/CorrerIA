// What is off calls nothing outside and says so to the CorrerIA. The holidays of the BrasilAPI only with Controlar prazos and a repetition in
// Somente dias úteis; Falar with Usar IA off is refused before anything goes out; the correria.json carries the recursos.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Stack, waitFor, items } from "./_harness.mjs";
import { httpServer } from "../_helpers.mjs";

let stack;
let c;
let brasilapi;
let github;
const LAW = JSON.parse(fs.readFileSync(new URL("../../rootfs/app/tables/consumer-law.json", import.meta.url), "utf8"));
const HOLIDAYS = JSON.parse(fs.readFileSync(new URL("../../rootfs/app/tables/holidays.json", import.meta.url), "utf8"));
const AI_ERRORS = JSON.parse(fs.readFileSync(new URL("../../rootfs/app/tables/ai-errors.json", import.meta.url), "utf8"));
const API_VERSIONS = JSON.parse(fs.readFileSync(new URL("../../rootfs/app/tables/api-versions.json", import.meta.url), "utf8"));
const LIMITS = JSON.parse(fs.readFileSync(new URL("../../rootfs/app/tables/service-limits.json", import.meta.url), "utf8"));
const PHONES = JSON.parse(fs.readFileSync(new URL("../../rootfs/app/tables/phone-codes.json", import.meta.url), "utf8"));
const ADDRESSES = JSON.parse(fs.readFileSync(new URL("../../rootfs/app/tables/service-addresses.json", import.meta.url), "utf8"));
const year = new Date().getFullYear();

before(async () => {
  brasilapi = await httpServer((req, res) => res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify([{ date: `${year}-12-25`, name: "Natal", type: "national" }])));
  github = await httpServer((req, res) => {
    const { data } = HOLIDAYS;
    if (req.url.endsWith("/ai-errors.json")) return res.writeHead(200).end(JSON.stringify(AI_ERRORS));
    if (req.url.endsWith("/api-versions.json")) return res.writeHead(200).end(JSON.stringify(API_VERSIONS));
    if (req.url.endsWith("/service-limits.json")) return res.writeHead(200).end(JSON.stringify(LIMITS));
    if (req.url.endsWith("/phone-codes.json")) return res.writeHead(200).end(JSON.stringify(PHONES));
    if (req.url.endsWith("/service-addresses.json")) return res.writeHead(200).end(JSON.stringify(ADDRESSES));
    if (req.url.endsWith("/consumer-law.json")) return res.writeHead(200).end(JSON.stringify({ ...LAW, updated: "2026-12-31", data: { ...LAW.data, reclamar_duravel: 120 } }));
    res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify({ ...HOLIDAYS, updated: "2026-12-31", data: { ...data, fixos: [...data.fixos, { dia: "07-02", nome: "Feriado novo", desde: 2027 }] } }));
  });
  stack = new Stack({ appEnv: { TABELAS_URL: `${github.url}/tables`, BRASILAPI_URL: `${brasilapi.url}/api`, RESOLVIA_FERIADOS_MS: "150" } });
  await stack.start();
  c = await stack.client();
});
after(async () => {
  if (stack) await stack.stop();
  if (brasilapi) await brasilapi.close();
  if (github) await github.close();
});

const set = (prefs) => c.call("resolvia/prefs/set_app", { prefs });
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

describe("the holidays of the BrasilAPI (2.160.0)", () => {
  it("no repetition in Somente dias úteis: no request (the app counts them itself)", async () => {
    await pause(700);
    assert.equal(brasilapi.requests.length, 0);
  });

  it("Controlar prazos off: a repetition in dias úteis asks nothing either", async () => {
    await set({ due_off: true });
    const cloth = (await items(c, "todo.casa")).find((i) => i.summary === "Passar pano na casa");
    await c.call("resolvia/recurring/set", { entity_id: "todo.casa", uid: cloth.uid, summary: cloth.summary, days: 7, uteis: true });
    await pause(500);
    assert.equal(brasilapi.requests.length, 0);
  });

  it("Controlar prazos back on, with that repetition: the holidays come", async () => {
    await set({ due_off: null });
    await waitFor(() => brasilapi.requests.length > 0, { what: "the BrasilAPI request" });
    assert.match(brasilapi.requests[0].url, new RegExp(`^/api/feriados/v1/${year}$`));
  });
});

describe("Dados › Tabelas: the dates for when the BrasilAPI does not answer", () => {
  it("the screen gets the table, and Atualizar agora brings the new one", async () => {
    const boot = await c.call("resolvia/bootstrap");
    assert.deepEqual(boot.tables, [{ nome: "Feriados nacionais", conferida: HOLIDAYS.updated, fonte: HOLIDAYS.source }]);
    assert.deepEqual(boot.holidayRules, HOLIDAYS.data);
    const got = await c.call("resolvia/tables/refresh");
    assert.deepEqual([got.changed, got.failed, got.tables[0].conferida], [["Feriados nacionais", "Prazos do Código do Consumidor"], 0, "2026-12-31"]);
    assert.deepEqual([boot.consumerLaw, got.consumerLaw.reclamar_duravel], [LAW.data, 120]);
    assert.equal(got.holidayRules.fixos.at(-1).nome, "Feriado novo");
    assert.deepEqual(github.requests.map((r) => r.url), ["/tables/holidays.json", "/tables/consumer-law.json", "/tables/phone-codes.json", "/tables/ai-errors.json", "/tables/service-limits.json", "/tables/api-versions.json", "/tables/service-addresses.json"]);
  });
  it("without a repetition in Somente dias úteis, no card", async () => {
    await set({ due_off: true });
    assert.deepEqual((await c.call("resolvia/bootstrap")).tables, []);
    await set({ consertos_on: true });
    assert.deepEqual((await c.call("resolvia/bootstrap")).tables, [{ nome: "Prazos do Código do Consumidor", conferida: "2026-12-31", fonte: LAW.source }], "com o Quem consertou ligado, a da lei");
    await set({ consertos_on: null });
    await set({ due_off: null });
  });
});

describe("Falar with Usar IA off (2.160.0)", () => {
  it("409 ai_off, and nothing goes to the speech-to-text", async () => {
    await set({ ai_off: true });
    const res = await fetch(`${stack.appUrl}/api/voice`, { method: "POST", body: Buffer.alloc(32000) });
    assert.equal(res.status, 409);
    assert.deepEqual(await res.json(), { error: "A IA está desligada. Ligue em Mais › Configurações › Integrações › Usar IA.", code: "ai_off" });
    assert.equal(stack.fake.count(/stt|speech/i), 0);
    await set({ ai_off: null });
  });
});

describe("the recursos in correria.json (2.160.0)", () => {
  const file = () => path.join(stack.dirs.share, "resolvia", "correria.json");
  const features = () => JSON.parse(fs.readFileSync(file(), "utf8")).recursos;
  it("what is on, written again when a switch changes", async () => {
    await set({ correria_on: true });
    assert.deepEqual(features(), { prazos: true, pontos: false, responsaveis: false, externos: true, ia: true, anexos: true });
    await set({ points_on: true, owners_on: true });
    assert.deepEqual(features(), { prazos: true, pontos: true, responsaveis: true, externos: true, ia: true, anexos: true });
    await set({ due_off: true, ai_off: true });
    assert.deepEqual(features(), { prazos: false, pontos: true, responsaveis: true, externos: true, ia: false, anexos: true });
    await set({ ext_off: true });
    assert.equal(features().externos, false, "only Serviços externos changed");
    await set({ correria_on: null });
    assert.equal(fs.existsSync(file()), false, "off: no file");
  });
});
