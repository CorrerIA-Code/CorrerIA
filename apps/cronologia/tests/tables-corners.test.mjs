// A casa em que ninguém mexeu, as tabelas que vêm de fora e a lista de compras do EconomIA, nas beiradas.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { untouched } from "../rootfs/app/data/tables.js";
import { checkServices } from "../rootfs/app/helpers/calendar-services.js";
import { leastUsedColor, nameColors } from "../rootfs/app/helpers/colors.js";
import { Shopping } from "../rootfs/app/integrations/shopping-list.js";
import { Store } from "../rootfs/app/data/store.js";

const NOW = at(2026, 11, 3, 10, 0).getTime();
const MIN = 60000;
beforeEach(() => mock.timers.enable({ apis: ["setTimeout", "Date"], now: NOW }));
afterEach(() => mock.timers.reset());

describe("A casa em que ninguém mexeu", () => {
  const born = { version: 1, app: { de_antes: "ver", alerts: { meds: false, late: 30, caregivers: [] } }, score: { current: { key: "2026-11-02" }, entries: [], log: [], log_seq: 0 }, checks: {}, calendars: {}, sent: { a: { on: "x" } }, ids: { x: "todo.casa" } };
  it("a recém-nascida, com o que o app anota sozinho, está como nasceu", () => {
    assert.equal(untouched(born), true);
    assert.equal(untouched({}), true);
    assert.equal(untouched({ ...born, app: null, score: null }), true);
    assert.equal(untouched({ ...born, app: { alerts: { meds: false } } }), true, "sem o tempo escrito, vale o de fábrica");
    const dir = tmpDir("cronologia-tables-");
    try {
      const s = new Store(dir, makeLog());
      assert.equal(untouched(s.data), true);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });
  it("qualquer coisa que a pessoa fez já é mexer: uma opção, o aviso, um ponto, uma marca ou um calendário", () => {
    for (const [what, change] of Object.entries({
      "uma opção": { app: { ...born.app, accent: "verde" } },
      "uma opção sem os avisos": { app: { accent: "verde" } },
      "o aviso ligado": { app: { alerts: { ...born.app.alerts, meds: true } } },
      "outro tempo de atraso": { app: { alerts: { ...born.app.alerts, late: 60 } } },
      "atraso de zero": { app: { alerts: { ...born.app.alerts, late: 0 } } },
      "quem cuida": { app: { alerts: { ...born.app.alerts, caregivers: ["Ana"] } } },
      "um ponto": { score: { ...born.score, entries: [{ key: "a" }] } },
      "uma marca": { checks: { a: { at: "x" } } },
      "o nome de um calendário": { calendars: { "calendar.casa": { name: "Casa" } } },
    })) assert.equal(untouched({ ...born, ...change }), false, what);
  });
});

describe("As tabelas que vêm de fora", () => {
  const good = (calendarios = [["google", "Google", "calendar"]], videochamadas = ["zoom"]) => ({ calendarios, videochamadas });
  const CALENDARS = /os nomes d/, CALLS = /chamada de vídeo/;
  it("os calendários: de um a duzentos, cada um com o id, o nome e o ícone", () => {
    const row = (...r) => good([r]);
    for (const ok of [good(), good(Array(200).fill(["google", "Google", "calendar"])), row("ab", "Ab", "ab"), row("google", "x".repeat(60), "calendar")]) checkServices(ok);
    for (const bad of [null, good("texto"), good({ length: 1 }), good([]), good(Array(201).fill(["google", "Google", "calendar"])), good([null]), good(["abc"]), row("google", "Google"), row("google", "Google", "calendar", "a mais"), row("Google!", "Google", "calendar"), row("google", "G", "calendar"), row("google", " Google", "calendar"), row("google", "x".repeat(61), "calendar"), row("google", 77, "calendar"), row("google", "Google", "Ícone")]) assert.throws(() => checkServices(bad), CALENDARS);
  });
  it("as chamadas de vídeo: de uma a duzentas, em minúsculas", () => {
    for (const ok of [["zo"], Array(200).fill("zoom"), ["x".repeat(60)]]) checkServices(good(undefined, ok));
    for (const bad of ["zoom", { length: 1 }, [], Array(201).fill("zoom"), ["Zoom"], ["z"], ["zoom "], [7], ["x".repeat(61)], null]) assert.throws(() => checkServices({ ...good(), videochamadas: bad }), CALLS);
  });
});

describe("As cores", () => {
  it("quem não é da casa fica com a primeira que ninguém usa, também sem a lista das pessoas", () => {
    const people = [{ nome: "Ana", cor: "turquesa" }, null, { nome: "Beto" }];
    assert.deepEqual([...nameColors(["Todos", "Ana"], people)], [["Ana", "turquesa"], ["Todos", "rosa"]]);
    assert.deepEqual([...nameColors(["Todos"], null)], [["Todos", "turquesa"]]);
  });
  it("a pessoa nova recebe a cor menos usada", () => {
    const ORDER = ["turquesa", "rosa", "laranja", "lilas", "verde", "azul", "ouro", "coral", "menta", "indigo", "vermelho", "grafite"];
    assert.equal(leastUsedColor([]), "turquesa");
    assert.equal(leastUsedColor(["turquesa", "de fora"]), "rosa");
    assert.equal(leastUsedColor(ORDER), "turquesa");
    assert.equal(leastUsedColor([...ORDER, "turquesa"]), "rosa");
  });
});

describe("A lista de compras do EconomIA", () => {
  let dir;
  beforeEach(() => (dir = tmpDir("cronologia-shopping-")));
  afterEach(() => fs.rmSync(dir, { recursive: true, force: true }));
  const shop = (more = {}) => {
    const t = { asked: [], log: makeLog(), changes: 0, answer: async () => ({ na_lista: true }) };
    t.list = new Shopping({ shareDir: dir, log: t.log, onChange: () => t.changes++ });
    t.list.info = () => ({});
    t.list.pedir = async (_method, query) => (t.asked.push(decodeURIComponent(query.slice(6))), t.answer());
    return Object.assign(t, more);
  };
  it("pergunta de cada nome uma vez a cada dez minutos", async () => {
    const t = shop();
    await t.list.olha(["Cálcio", "Cálcio"]);
    mock.timers.setTime(NOW + 10 * MIN - 1);
    await t.list.olha(["Cálcio"]);
    assert.deepEqual(t.asked, ["Cálcio"]);
    mock.timers.setTime(NOW + 10 * MIN);
    await t.list.olha(["Cálcio"]);
    assert.deepEqual([t.asked, t.changes], [["Cálcio", "Cálcio"], 1]);
  });
  it("sem o EconomIA, ou sem nome nenhum, não pergunta nada", async () => {
    const t = shop();
    await t.list.olha([]);
    t.list.info = () => null;
    await t.list.olha(["Cálcio"]);
    assert.deepEqual(t.asked, []);
  });
  it("fora do ar: o registro diz uma vez, e de novo se o motivo muda", async () => {
    const t = shop();
    t.answer = async () => Promise.reject(new Error("fora do ar"));
    await t.list.olha(["Cálcio", "Ferro"]);
    assert.equal(t.log.lines.length, 1);
    t.answer = async () => Promise.reject(new Error("sem senha"));
    mock.timers.setTime(NOW + 10 * MIN);
    await t.list.olha(["Cálcio"]);
    assert.equal(t.log.lines.length, 2);
  });
  it("o motivo que o EconomIA dá só é mostrado quando ele recusa o pedido", async () => {
    fs.mkdirSync(path.join(dir, "economia"));
    fs.writeFileSync(path.join(dir, "economia", "integracao.json"), JSON.stringify({ app: "economia", url: "http://economia:8099", ip_url: "", chave: "k".repeat(40), compras: "/api/integracao/compras", compras_de: ["CronologIA"] }));
    const original = globalThis.fetch;
    const say = async (status, body) => {
      globalThis.fetch = async () => new Response(JSON.stringify(body), { status });
      return new Shopping({ shareDir: dir, log: makeLog() }).pedir("GET", "?nome=x").then(() => "", (err) => err.message);
    };
    try {
      assert.equal(await say(400, { erro: "Escreva o nome." }), "Escreva o nome.");
      assert.notEqual(await say(500, { erro: "Traceback na linha 3" }), "Traceback na linha 3");
      assert.match(await say(400, {}), /não aceitou o pedido/);
    } finally {
      globalThis.fetch = original;
    }
  });
});
