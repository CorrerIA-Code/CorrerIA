// Os feriados nacionais pela conta (shared/holidays.js) e pela BrasilAPI guardada em /data (shared/holidays-api.js), com uma BrasilAPI de mentira.
import { describe, it, before, after, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import fs from "./_source.mjs";
import path from "node:path";
import { easter, computed, checkHolidays, assign, holidayRules, useHolidays, fromApiNow, ofYear, holiday, businessDay, between, upcoming } from "../rootfs/app/shared/holidays.js";
import { HolidaysApi, fromApi, yearsNeeded, RETRY_HOURS } from "../rootfs/app/shared/holidays-api.js";
import { tmpDir } from "./helpers.mjs";

describe("as datas vêm da tabela", () => {
  const table = holidayRules();
  afterEach(() => useHolidays(null));
  it("um feriado novo por lei entra sem versão nova, e sai com a tabela de antes", () => {
    assign({});
    assert.equal(holiday("2027-07-02"), "");
    useHolidays({ ...table, fixos: [...table.fixos, { dia: "07-02", nome: "Feriado novo", desde: 2027 }], da_pascoa: table.da_pascoa.slice(0, 4) });
    assert.deepEqual([holiday("2026-07-02"), holiday("2027-07-02"), holiday("2027-05-27")], ["", "Feriado novo", ""]);
    useHolidays(null);
    assert.deepEqual([holiday("2027-07-02"), holiday("2027-05-27")], ["", "Corpus Christi"]);
  });
  it("a tabela que não vale é recusada", () => {
    checkHolidays(table);
    const [first, ...rest] = table.fixos;
    for (const wrong of [null, [], {}, { ...table, fixos: rest.slice(0, 3) }, ...[{ dia: "13-01" }, { dia: "01-32" }, { nome: "" }, { nome: 1 }, { desde: "2024" }].map((x) => ({ ...table, fixos: [{ ...first, ...x }, ...rest] })),
      { ...table, da_pascoa: [{ dias: 200, nome: "Longe" }] }, { ...table, da_pascoa: [{ dias: 1.5, nome: "Meio" }] }, { ...table, da_pascoa: null }]) assert.throws(() => checkHolidays(wrong), /feriados/, JSON.stringify(wrong));
  });
});

describe("feriados pela conta", () => {
  beforeEach(() => assign({}));
  it("a Páscoa de vários anos", () => {
    const right = { 2019: "2019-04-21", 2024: "2024-03-31", 2025: "2025-04-20", 2026: "2026-04-05", 2027: "2027-03-28", 2030: "2030-04-21", 2038: "2038-04-25" };
    for (const [a, d] of Object.entries(right)) assert.equal(easter(Number(a)), d, a);
  });
  it("2026: as datas fixas e as da Páscoa, em ordem; a Consciência negra só de 2024 em diante", () => {
    const l = computed(2026);
    assert.deepEqual(Object.keys(l), ["2026-01-01", "2026-02-16", "2026-02-17", "2026-04-03", "2026-04-05", "2026-04-21", "2026-05-01", "2026-06-04", "2026-09-07", "2026-10-12", "2026-11-02", "2026-11-15", "2026-11-20", "2026-12-25"]);
    assert.equal(l["2026-06-04"], "Corpus Christi");
    assert.equal(computed(2026), l, "guardado");
    assert.equal(computed(2023)["2023-11-20"], undefined);
    assert.equal(computed(2030)["2030-04-21"], "Tiradentes", "Tiradentes vence a Páscoa no mesmo dia");
  });
  it("feriado e diaUtil, por Date ou texto; o que não é data, nada", () => {
    assert.equal(holiday("2026-11-02"), "Finados");
    assert.equal(holiday(new Date(2026, 11, 25)), "Natal");
    assert.equal(holiday("2026-11-03T10:00"), "");
    assert.equal(holiday("amanhã"), "");
    assert.equal(holiday(null), "");
    assert.equal(businessDay("2026-11-02"), false, "Finados, segunda");
    assert.equal(businessDay("2026-11-03"), true);
    assert.equal(businessDay(new Date(2026, 10, 7)), false, "sábado");
    assert.equal(businessDay(new Date(2026, 10, 8)), false, "domingo");
  });
  it("entre e proximos", () => {
    assert.deepEqual(between("2026-12-20", "2027-01-02"), [{ data: "2026-12-25", nome: "Natal" }, { data: "2027-01-01", nome: "Confraternização mundial" }]);
    assert.deepEqual(between("2026-12-20", "2026-12-01"), []);
    assert.deepEqual(between("x", "2026-12-01"), []);
    assert.deepEqual(between(undefined, undefined), []);
    assert.deepEqual(upcoming("2026-11-02", 2).map((f) => f.nome), ["Finados", "Proclamação da República"]);
    assert.equal(upcoming(new Date(2026, 11, 26), 1)[0].data, "2027-01-01");
    assert.equal(upcoming("2026-12-26", -1).length, 0);
    assert.ok(upcoming().length === 5);
  });
  it("definir: os da BrasilAPI valem no lugar da conta; o que não é uma lista de datas fica de fora", () => {
    const years = assign({ 2026: { "2026-11-02": " Dia de Finados ", "2026-11-03": "", "2025-01-01": "Outro ano", x: "y", "2026-12-25": 5 }, 2027: [], abc: {}, 2028: null, 2029: { "2029-01-01": "Ano novo" } });
    assert.deepEqual(years.sort(), [2026, 2029]);
    assert.deepEqual(ofYear(2026), { "2026-11-02": "Dia de Finados" });
    assert.equal(holiday("2026-12-25"), "", "o ano da API manda");
    assert.equal(holiday("2027-12-25"), "Natal", "o ano sem API: a conta");
    assert.deepEqual(Object.keys(fromApiNow()).sort(), ["2026", "2029"]);
    assert.deepEqual(assign("nada"), []);
    assert.deepEqual(assign(null), []);
  });
});

// ---------------------------------------------------------------- a BrasilAPI de mentira

const ITEM_LIST = (a) => [
  { date: `${a}-01-01`, name: "Confraternização mundial", type: "national" },
  { date: `${a}-04-21`, name: "Tiradentes", type: "national" },
  { date: `${a}-05-01`, name: "Dia do trabalho", type: "national" },
  { date: `${a}-09-07`, name: "Independência do Brasil", type: "national" },
  { date: `${a}-11-02`, name: "Finados", type: "national" },
  { date: `${a}-11-02`, name: "Repetido", type: "national" },
  { date: `${a}-12-25`, name: "Natal", type: "national" },
  { date: "2001-01-01", name: "De outro ano" },
  { date: `${a}-03-03` },
  null,
];

describe("a BrasilAPI (shared/holidays-api.js)", () => {
  let srv;
  let base;
  const requests = [];
  let mode = "ok";
  before(async () => {
    srv = http.createServer((req, res) => {
      requests.push({ url: req.url, ua: req.headers["user-agent"] });
      const a = Number(req.url.split("/").pop());
      if (mode === "erro" || (mode === "so2026" && a !== 2026)) return res.writeHead(500).end("{}");
      if (mode === "curta") return res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify(ITEM_LIST(a).slice(0, 2)));
      if (mode === "objeto") return res.writeHead(200, { "content-type": "application/json" }).end("{}");
      res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify(ITEM_LIST(a)));
    });
    await new Promise((r) => srv.listen(0, "127.0.0.1", r));
    base = `http://127.0.0.1:${srv.address().port}/api`;
  });
  after(() => srv.close());
  beforeEach(() => {
    requests.length = 0;
    mode = "ok";
    assign({});
  });
  const folder = () => tmpDir("cronologia-fer-");
  const logs = () => {
    const l = { info: [], warn: [] };
    return { l, log: { info: (m) => l.info.push(m), warn: (m) => l.warn.push(m) } };
  };

  it("daApi: o ano pedido, sem repetidos nem outros anos, com o nome do app no pedido", async () => {
    const l = await fromApi(2026, { base, app: "Teste" });
    assert.deepEqual(Object.keys(l), ["2026-01-01", "2026-04-21", "2026-05-01", "2026-09-07", "2026-11-02", "2026-12-25"]);
    assert.equal(l["2026-11-02"], "Finados");
    assert.equal(requests[0].url, "/api/feriados/v1/2026");
    assert.match(requests[0].ua, /^Teste\/1\.0/);
    mode = "erro";
    await assert.rejects(fromApi(2026, { base }), /BrasilAPI: 500/);
    mode = "curta";
    await assert.rejects(fromApi(2026, { base }), /não trouxe/);
    mode = "objeto";
    await assert.rejects(fromApi(2026, { base }), /não trouxe/);
  });
  it("o endereço é o da tabela de agora: mudou, o pedido seguinte já vai a ele", async () => {
    const dir = folder();
    let place = "http://127.0.0.1:9/api";
    const f = new HolidaysApi({ dir, address: () => place });
    assert.deepEqual(await f.atualizar(new Date(2026, 10, 2)), []);
    fs.rmSync(path.join(dir, "feriados.json"));
    place = base;
    assert.deepEqual(await f.atualizar(new Date(2026, 10, 2)), [2026]);
  });
  it("anosPrecisa: o ano de hoje e, em dezembro, o que vem", () => {
    assert.deepEqual(yearsNeeded(new Date(2026, 10, 2)), [2026]);
    assert.deepEqual(yearsNeeded(new Date(2026, 11, 13)), [2026, 2027]);
    assert.ok(yearsNeeded().length >= 1);
  });
  it("atualizar: busca os anos que faltam uma vez, grava em /data e põe na conta; de novo, nada", async () => {
    const dir = folder();
    const { l, log } = logs();
    const f = new HolidaysApi({ dir, log, address: () => base });
    assert.deepEqual(await f.atualizar(new Date(2026, 11, 13)), [2026, 2027]);
    assert.equal(holiday("2026-12-25"), "Natal");
    assert.equal(holiday("2026-11-20"), "", "o ano veio da API (de mentira, sem a Consciência negra)");
    assert.deepEqual(Object.keys(f.toScreen(new Date(2026, 11, 13))), ["2026", "2027"]);
    assert.match(l.info[0], /2026, 2027/);
    const c = JSON.parse(fs.readFileSync(path.join(dir, "feriados.json"), "utf8"));
    assert.ok(c.buscado_em && !c.falhou_em);
    assert.deepEqual(await f.atualizar(new Date(2026, 11, 13)), []);
    assert.equal(requests.length, 2, "um pedido por ano");
    // o app reiniciado lê o que guardou
    assign({});
    assert.deepEqual(new HolidaysApi({ dir, address: () => base }).carregar().sort(), [2026, 2027]);
  });
  it("falhou: segue com a conta, espera TENTAR_HORAS e guarda o que veio; uma busca de cada vez", async () => {
    const dir = folder();
    const { l, log } = logs();
    const f = new HolidaysApi({ dir, log, address: () => base });
    mode = "so2026";
    const [a, b] = [f.atualizar(new Date(2026, 11, 13)), f.atualizar(new Date(2026, 11, 13))];
    assert.equal(a, b, "a mesma busca");
    assert.deepEqual(await a, [2026]);
    assert.match(l.warn[0], /Feriados de 2027: BrasilAPI: 500/);
    assert.equal(holiday("2027-12-25"), "Natal", "2027 pela conta");
    mode = "ok";
    assert.deepEqual(await f.atualizar(new Date(2026, 11, 13)), [], "esperando");
    const c = JSON.parse(fs.readFileSync(path.join(dir, "feriados.json"), "utf8"));
    c.falhou_em = new Date(Date.now() - (RETRY_HOURS + 1) * 3600000).toISOString();
    fs.writeFileSync(path.join(dir, "feriados.json"), JSON.stringify(c));
    assert.deepEqual(await f.atualizar(new Date(2026, 11, 13)), [2027]);
    assert.equal(l.info.length, 2);
  });
  it("o arquivo estragado ou de outro formato: como vazio; guarda só os últimos 6 anos", async () => {
    const dir = folder();
    const file = path.join(dir, "feriados.json");
    const f = new HolidaysApi({ dir, address: () => base });
    fs.writeFileSync(file, "{nothingVal");
    assert.deepEqual(f.ler(), {});
    fs.writeFileSync(file, "[1]");
    assert.deepEqual(f.ler(), {});
    assert.deepEqual(f.carregar(), []);
    fs.writeFileSync(file, JSON.stringify({ anos: [1, 2] }));
    assert.deepEqual(await f.atualizar(new Date(2026, 5, 1)), [2026]);
    const staleList = Object.fromEntries([2018, 2019, 2020, 2021, 2022, 2023, 2024].map((a) => [a, { [`${a}-01-01`]: "Ano novo" }]));
    fs.writeFileSync(file, JSON.stringify({ anos: { ...staleList, 2026: {} } }));
    await f.atualizar(new Date(2026, 5, 1));
    assert.deepEqual(Object.keys(JSON.parse(fs.readFileSync(file, "utf8")).anos), ["2020", "2021", "2022", "2023", "2024", "2026"]);
  });
});
