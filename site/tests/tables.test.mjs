// As tabelas do site. A dos serviços de avisos dos navegadores: o que entra, o que é recusado, a nova que chega sem reiniciar e a cópia do site igual à de shared/.
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { TABLE, checkPushServices } from "../app/lib/push-services.js";
import { TABLE as VERSIONS, checkApiVersions } from "../app/lib/api-versions.js";
import { createTables, keepFresh } from "../app/lib/tables.js";

const read = (name) => fs.readFileSync(new URL(`../${name}`, import.meta.url), "utf8").replaceAll("\r", "");
const BUNDLED = JSON.parse(read(`app/tables/${TABLE}.json`));
const withRow = (row, data = structuredClone(BUNDLED.data)) => (data.servicos.push(row), data);

/** answer: o que o GitHub responde pela tabela which; pelas outras, a que veio com o site. */
function open(t, answer, which = TABLE) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "tabelas-")), log = [], asked = [];
  t.after(() => fs.rmSync(folder, { recursive: true, force: true }));
  const clock = { now: Date.parse("2027-01-02T12:00:00Z") };
  const get = async (url) => {
    if (!url.endsWith(`/${which}.json`)) return reply(JSON.parse(read(`app/tables/${path.basename(url)}`)));
    asked.push(url);
    return answer();
  };
  return { folder, log, asked, clock, tables: createTables(folder, (...x) => log.push(x.join(" ")), { get, clock: () => clock.now }) };
}
const reply = (table) => ({ ok: true, status: 200, text: async () => JSON.stringify(table) });

test("os quatro navegadores de hoje, e mais ninguém", (t) => {
  const { tables } = open(t, () => reply(BUNDLED));
  for (const host of ["fcm.googleapis.com", "updates.push.services.mozilla.com", "push.services.mozilla.com", "wns2-par02p.notify.windows.com", "web.push.apple.com"]) assert.ok(tables.isPushService(host), host);
  for (const host of ["", "googleapis.com", "x.fcm.googleapis.com", "maupush.apple.com", "push.apple.com.exemplo.net", "fcm.googleapis.com.", "127.0.0.1", "windows.com"]) assert.ok(!tables.isPushService(host), host);
});

test("um servidor novo só entra dentro do domínio de um navegador conhecido", () => {
  for (const row of [{ dono: "google", servidor: "push.google.com" }, { dono: "mozilla", servidor: "avisos.mozilla.com", abaixo: true }]) checkPushServices(withRow(row));
  for (const row of [
    { dono: "google", servidor: "push.exemplo.com" }, { dono: "google", servidor: "googleapis.com" }, { dono: "google", servidor: "maugoogleapis.com" }, { dono: "google", servidor: "googleapis.com.exemplo.net" }, { dono: "apple", servidor: "push.mozilla.com" },
    { dono: "exemplo", servidor: "push.exemplo.com" }, { dono: "toString", servidor: "x.google.com" }, { dono: "google", servidor: "https://x.google.com" }, { dono: "google", servidor: "x.google.com:80" }, { dono: "google", servidor: "*.google.com" },
    { dono: "google", servidor: "X.google.com" }, { dono: "google", servidor: 3 }, { dono: "google" }, { dono: "google", servidor: "x.google.com", abaixo: "sim" }, null, "x.google.com",
  ]) assert.throws(() => checkPushServices(withRow(row)), JSON.stringify(row));
  for (const data of [null, [], {}, { servicos: "x" }, { servicos: [] }, { servicos: BUNDLED.data.servicos.slice(1) }, { servicos: Array(21).fill(BUNDLED.data.servicos[0]) }]) assert.throws(() => checkPushServices(data));
});

test("a tabela nova vale sem reiniciar; a ruim e a que não veio deixam a de antes", async (t) => {
  let table = { ...BUNDLED, updated: "2027-01-01", data: withRow({ dono: "google", servidor: "push.google.com" }) };
  const c = open(t, () => reply(table));
  assert.ok(!c.tables.isPushService("push.google.com"));
  assert.deepEqual(await c.tables.refresh(), { changed: [TABLE], failed: [] });
  assert.ok(c.tables.isPushService("push.google.com"));
  assert.ok(fs.existsSync(path.join(c.folder, "tabelas", `${TABLE}.json`)));
  assert.deepEqual(await c.tables.refresh(), { changed: [], failed: [] }, "uma vez por dia");
  assert.equal(c.asked.length, 1);
  c.clock.now += 24 * 3600000;
  table = { ...table, updated: "2027-01-02", data: withRow({ dono: "google", servidor: "push.exemplo.com" }) };
  assert.deepEqual((await c.tables.refresh()).failed, [TABLE]);
  assert.ok(c.tables.isPushService("push.google.com") && !c.tables.isPushService("push.exemplo.com"));
  assert.match(c.log.at(-1), /fica a de 2027-01-01/);
  assert.ok(createTables(c.folder, () => {}, { clock: () => c.clock.now }).isPushService("push.google.com"), "depois de reiniciar, a baixada continua");
  fs.writeFileSync(path.join(c.folder, "tabelas", `${TABLE}.json`), "{");
  assert.ok(createTables(c.folder, () => {}).isPushService("fcm.googleapis.com"), "a cópia estragada não derruba o site");
});

test("o site confere a tabela ao ligar", async (t) => {
  const c = open(t, () => ({ ok: false, status: 404 })), timer = keepFresh(c.tables);
  t.after(() => clearInterval(timer));
  await new Promise((ok) => setTimeout(ok, 20));
  assert.equal(c.asked.length, 1);
  assert.ok(c.asked[0].endsWith(`/${TABLE}.json`));
});

test("a versão da API de cada conta de fora vem da tabela", async (t) => {
  const bundled = JSON.parse(read(`app/tables/${VERSIONS}.json`)), data = { ...bundled.data, google_calendar: "v4", microsoft_graph: "v2.0" };
  const c = open(t, () => reply({ ...bundled, updated: "2027-01-01", data }), VERSIONS);
  assert.deepEqual([c.tables.apiVersion("google_calendar"), c.tables.apiVersion("google_tasks"), c.tables.apiVersion("microsoft_graph")], ["v3", "v1", "v1.0"]);
  await c.tables.refresh();
  assert.deepEqual([c.tables.apiVersion("google_calendar"), c.tables.apiVersion("microsoft_graph")], ["v4", "v2.0"], "sem reiniciar");
  for (const bad of ["", "3", "v3beta", "v3/x", "v3\n", "https://exemplo.org", 3, null]) assert.throws(() => checkApiVersions({ ...bundled.data, google_tasks: bad }), String(bad));
  for (const bad of [null, [], {}]) assert.throws(() => checkApiVersions(bad));
});

test("as cópias do site são iguais às de shared/", () => {
  for (const [ours, theirs] of [["app/lib/live-tables.js", "../shared/node/live-tables.js"], [`app/tables/${TABLE}.json`, `../shared/tables/${TABLE}.json`], [`app/tables/${VERSIONS}.json`, `../shared/tables/${VERSIONS}.json`]]) assert.equal(read(ours), read(theirs), "rode o tools/sync_shared.py");
});
