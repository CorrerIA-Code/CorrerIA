// As tabelas do site. A dos serviços de avisos dos navegadores: o que entra, o que é recusado, a nova que chega sem reiniciar e a cópia do site igual à de shared/.
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { TABLE, checkPushServices } from "../app/lib/push-services.js";
import { TABLE as VERSIONS, apiVersion, checkApiVersions, useApiVersions } from "../app/lib/api-versions.js";
import { findCity, readWeather } from "../app/lib/weather.js";
import { TABLE as ERRORS, checkServiceErrors, refusalGroup, useServiceErrors } from "../app/lib/service-errors.js";
import { createTables, keepFresh } from "../app/lib/tables.js";
import { WEATHER, ZONES, checkWeather, checkZones, fromWeatherApi, useWeather, useZones, windowsZone } from "../app/lib/outside-lists.js";
import { TABLE as SIZES, checkPageSizes, perPage, usePageSizes } from "../app/lib/page-sizes.js";

const read = (name) => fs.readFileSync(new URL(`../${name}`, import.meta.url), "utf8").replaceAll("\r", "");
const BUNDLED = JSON.parse(read(`app/tables/${TABLE}.json`));
const withRow = (row, data = structuredClone(BUNDLED.data)) => (data.servicos.push(row), data);

/** answer: o que o GitHub responde pela tabela which; pelas outras, a que veio com o site. */
function open(t, answer, which = TABLE) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "tabelas-")), log = [], asked = [];
  t.after(() => fs.rmSync(folder, { recursive: true, force: true }));
  const clock = { now: Date.parse("2099-01-02T12:00:00Z") }; // longe: a tabela nova é sempre mais nova que a que veio com o site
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
  let table = { ...BUNDLED, updated: "2099-01-01", data: withRow({ dono: "google", servidor: "push.google.com" }) };
  const c = open(t, () => reply(table));
  assert.ok(!c.tables.isPushService("push.google.com"));
  assert.deepEqual(await c.tables.refresh(), { changed: [TABLE], failed: [] });
  assert.ok(c.tables.isPushService("push.google.com"));
  assert.ok(fs.existsSync(path.join(c.folder, "tabelas", `${TABLE}.json`)));
  assert.deepEqual(await c.tables.refresh(), { changed: [], failed: [] }, "uma vez por dia");
  assert.equal(c.asked.length, 1);
  c.clock.now += 24 * 3600000;
  table = { ...table, updated: "2099-01-02", data: withRow({ dono: "google", servidor: "push.exemplo.com" }) };
  assert.deepEqual((await c.tables.refresh()).failed, [TABLE]);
  assert.ok(c.tables.isPushService("push.google.com") && !c.tables.isPushService("push.exemplo.com"));
  assert.match(c.log.at(-1), /fica a de 2099-01-01/);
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

test("a versão da API de cada serviço de fora vem da tabela", async (t) => {
  const bundled = JSON.parse(read(`app/tables/${VERSIONS}.json`));
  const data = { ...bundled.data, google_calendar: "v4", microsoft_graph: "v2.0", open_meteo: "v2", open_meteo_geocoding: "v3", openweather: "3.0", weatherapi: "v5" };
  const c = open(t, () => reply({ ...bundled, updated: "2099-01-01", data }), VERSIONS);
  const versions = () => ["google_calendar", "google_tasks", "microsoft_graph"].map(apiVersion);
  t.after(() => useApiVersions(bundled.data));
  assert.deepEqual(versions(), ["v3", "v1", "v1.0"]);
  await c.tables.refresh();
  assert.deepEqual(versions(), ["v4", "v1", "v2.0"], "sem reiniciar");
  const asked = [], buscar = async (url) => (asked.push(String(url).split("?")[0]), new Response("{}", { status: 503 }));
  for (const source of ["open-meteo", "openweather", "weatherapi"]) await assert.rejects(readWeather(source, { lat: -23.5, lon: -46.6, chave: "k", buscar }));
  await assert.rejects(findCity("Campinas", { buscar }));
  assert.deepEqual(asked, ["https://api.open-meteo.com/v2/forecast", "https://api.openweathermap.org/data/3.0/weather", "https://api.openweathermap.org/data/3.0/forecast", "https://api.weatherapi.com/v5/forecast.json",
    "https://geocoding-api.open-meteo.com/v3/search"]);
});

test("uma versão estranha na tabela não entra", async (t) => {
  const bundled = JSON.parse(read(`app/tables/${VERSIONS}.json`)), check = checkApiVersions(["google_tasks", "openweather"]);
  for (const bad of ["", "3", "v3beta", "v3/x", "v3\n", "https://exemplo.org", 3, null]) assert.throws(() => check({ ...bundled.data, google_tasks: bad }), String(bad));
  for (const bad of ["v2.5", "2.5@exemplo.org", "", 2.5]) assert.throws(() => check({ ...bundled.data, openweather: bad }), String(bad));
  for (const bad of [null, [], {}]) assert.throws(() => check(bad));
  const c = open(t, () => reply({ ...bundled, updated: "2099-01-01", data: { ...bundled.data, weatherapi: "v1@exemplo.org/v1" } }), VERSIONS);
  assert.deepEqual((await c.tables.refresh()).failed, [VERSIONS]);
  assert.equal(apiVersion("weatherapi"), bundled.data.weatherapi, "fica a que veio com o site");
});

test("os motivos de recusa do Google vêm da tabela", async (t) => {
  const bundled = JSON.parse(read(`app/tables/${ERRORS}.json`)), google = bundled.data.google;
  const c = open(t, () => reply({ ...bundled, updated: "2099-01-01", data: { ...bundled.data, google: { ...google, limite: ["motivoNovo"] } } }), ERRORS);
  t.after(() => useServiceErrors(bundled.data));
  const groups = () => [{ errors: [{ reason: "quotaExceeded" }] }, { errors: [{ reason: "motivoNovo" }] }, { status: "SERVICE_DISABLED" }, { details: [null, { reason: "ACCESS_TOKEN_SCOPE_INSUFFICIENT" }] }, { code: 403 }, {}].map(refusalGroup);
  assert.deepEqual(groups(), ["limite", "", "desligada", "permissao", "", ""]);
  await c.tables.refresh();
  assert.deepEqual(groups(), ["", "limite", "desligada", "permissao", "", ""], "sem reiniciar");
  for (const bad of [[], "x", null, ["a b"], ["<b>"], [7]]) assert.throws(() => checkServiceErrors({ google: { ...google, permissao: bad } }), JSON.stringify(bad));
  for (const bad of [null, {}, { google: null }]) assert.throws(() => checkServiceErrors(bad));
});

test("as cópias do site são iguais às de shared/", () => {
  for (const [ours, theirs] of [["app/lib/live-tables.js", "../shared/node/live-tables.js"], ["app/lib/api-versions.js", "../shared/node/api-versions.js"], [`app/tables/${TABLE}.json`, `../shared/tables/${TABLE}.json`], [`app/tables/${VERSIONS}.json`, `../shared/tables/${VERSIONS}.json`], [`app/tables/${ERRORS}.json`, `../shared/tables/${ERRORS}.json`]]) assert.equal(read(ours), read(theirs), "rode o tools/sync_shared.py");
});

test("os fusos do Windows e os códigos do WeatherAPI: o que a tabela diz vale na hora, e a errada não entra", async (t) => {
  const zones = JSON.parse(read(`app/tables/${ZONES}.json`)), weather = JSON.parse(read(`app/tables/${WEATHER}.json`));
  t.after(() => (useZones(zones.data), useWeather(weather.data)));
  assert.deepEqual([fromWeatherApi(1117), fromWeatherApi(1301), fromWeatherApi("constructor")], ["snowy", "cloudy", "cloudy"], "o que ninguém conhece não vira chuva");
  const newOne = structuredClone(weather);
  Object.assign(newOne, { updated: "2099-01-02" }).data.weatherapi["1301"] = "hail";
  const { tables, clock } = open(t, () => reply(newOne), WEATHER);
  clock.now += 25 * 3600000;
  await tables.refresh();
  assert.equal(fromWeatherApi(1301), "hail");
  for (const data of [null, {}, { weatherapi: {} }, { weatherapi: { ...weather.data.weatherapi, 1000: "sol" } }, { weatherapi: { ...weather.data.weatherapi, x: "sunny" } }]) assert.throws(() => checkWeather(data), JSON.stringify(data).slice(0, 60));
  const { "America/Sao_Paulo": sp, ...without } = zones.data.fusos;
  assert.equal(sp, windowsZone("America/Sao_Paulo"));
  for (const data of [null, {}, { fusos: without }, { fusos: { ...zones.data.fusos, "A B": "X Time" } }, { fusos: { ...zones.data.fusos, "Lugar/Novo": "<b>" } }, { fusos: { ...zones.data.fusos, "Lugar/Novo": 3 } }]) assert.throws(() => checkZones(data));
});

test("quantos itens pedir por página do Google e do Outlook: o que a tabela diz vale na hora, e a errada não entra", async (t) => {
  const limits = JSON.parse(read(`app/tables/${SIZES}.json`));
  t.after(() => usePageSizes(limits.data));
  const newOne = structuredClone(limits);
  Object.assign(newOne, { updated: "2099-01-02" }).data.por_pagina.google_agenda_inteira = 1000;
  const { tables, clock } = open(t, () => reply(newOne), SIZES);
  assert.equal(perPage("google_agenda_inteira"), 2500);
  clock.now += 25 * 3600000;
  await tables.refresh();
  assert.equal(perPage("google_agenda_inteira"), 1000);
  for (const data of [null, {}, { por_pagina: {} }, { por_pagina: { ...limits.data.por_pagina, outlook_agenda: 0 } }, { por_pagina: { ...limits.data.por_pagina, google_tarefas: "100" } }]) assert.throws(() => checkPageSizes(data));
});
