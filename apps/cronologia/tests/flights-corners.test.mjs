// Os voos nas beiradas: o dia que não existe, a cota do mês, o que a AirLabs recusa, o voo de ontem e de amanhã, os avisos de atraso e de portão, e de
// quanto em quanto tempo um voo é procurado. Voos e chave inventados.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { bankOf, makeLog, tmpDir } from "./helpers.mjs";
import { Flights, cleanDate } from "../rootfs/app/integrations/flights.js";

const NOON = new Date("2027-03-10T12:00:00-03:00");
const after = (ms) => new Date(NOON.getTime() + ms);
const MINUTE = 60000;
const CACHE_MINUTES = 10; // a situação de um voo que já se conhece

/** Os voos de uma casa, com uma AirLabs que responde o que `answers[rota]` disser. */
const house = ({ key = "chave-de-teste", notify = null, stored = null } = {}) => {
  const dir = tmpDir("cronologia-voos-corners-");
  const bank = bankOf(dir);
  if (stored) bank.lerSe = () => stored;
  const answers = {};
  const asked = [];
  const sent = [];
  const fetchFn = async (url) => {
    const route = new URL(url).pathname.split("/").pop();
    asked.push(route);
    const r = typeof answers[route] === "function" ? answers[route]() : answers[route] || { response: null };
    const { status = 200, ...body } = r;
    return { ok: status >= 200 && status < 300, status, json: async () => ("raw" in body ? body.raw : body) };
  };
  const flights = new Flights({ dir, banco: bank, log: makeLog(), fetchFn, notify: notify || (async (...a) => sent.push(a)) });
  if (key) flights.saveKey(key);
  return { dir, flights, answers, asked, sent, add: (data, codigo = "XX1234", more = {}) => flights.adicionar({ codigo, data, ...more }) };
};
const LIVE = { flight_iata: "XX1234", status: "scheduled", dep_iata: "AAA", arr_iata: "BBB", dep_time: "2027-03-10 18:00" };

describe("A data e a nota de um voo", () => {
  it("um dia que o mês não tem não entra", () => {
    // 31 de abril vira 1º de maio: o mês muda; 29 de fevereiro só nos anos bissextos
    for (const no of ["2027-04-31", "2027-02-29", "2027-00-10", "2027-13-01", "2027-03-00", "2027-03-32"]) assert.equal(cleanDate(no), "", no);
    for (const yes of ["2027-04-30", "2028-02-29", "2027-12-31"]) assert.equal(cleanDate(yes), yes);
  });

  it("a nota escrita fica com o voo; sem ela, vazia, e a repetição sem nota não apaga a de antes", () => {
    const { add, flights } = house();
    add("2027-03-10", "XX1234", { nota: " A Ana chega " });
    add("2027-03-11");
    add("2027-03-10");
    assert.deepEqual(flights.listItems().map((v) => [v.data, v.nota]), [["2027-03-10", "A Ana chega"], ["2027-03-11", ""]]);
  });
});

describe("O que está guardado", () => {
  it("só entram os voos com número e código, e a cota que é uma conta", () => {
    const kept = { voos: [{ id: "v1", codigo: "XX1234", data: "2027-03-10" }, { id: "v2", data: "2027-03-10" }, { codigo: "XX1", data: "2027-03-10" }, null], cota: "cheia" };
    const { flights } = house({ stored: kept });
    assert.deepEqual(flights.listItems().map((v) => v.id), ["v1"]);
    assert.equal(flights.cota(NOON), null);
    kept.cota = { mes: "2027-03", usadas: 10, limite: 1000 };
    assert.deepEqual(house({ stored: kept }).flights.cota(NOON), { mes: "2027-03", usadas: 10, limite: 1000, restam: 990, real: false });
  });

  it("um arquivo de chave que não é um objeto é como não ter chave", () => {
    for (const raw of ['["a"]', "null", '"texto"', "7", "{"]) {
      const { dir, flights } = house();
      const [file] = fs.readdirSync(dir).filter((f) => f.endsWith(".json"));
      fs.writeFileSync(path.join(dir, file), raw);
      assert.equal(flights.estado().tem_chave, false, raw);
    }
  });
});

describe("A cota da AirLabs", () => {
  it("conta uma consulta por pedido, com o limite que ela disse por último, e recomeça no mês seguinte", async () => {
    const { flights, answers } = house();
    answers.ping = { request: { key: { limits_by_month: 1000 } }, response: {} };
    await flights.testar(NOON);
    answers.ping = { response: {} }; // desta vez ela não diz o limite
    await flights.testar(NOON);
    assert.deepEqual(flights.cota(NOON), { mes: "2027-03", usadas: 2, limite: 1000, restam: 998, real: false });
    answers.ping = { request: { key: { limits_by_month: 1 } }, response: {} };
    await flights.testar(NOON);
    assert.deepEqual([flights.cota(NOON).limite, flights.cota(NOON).restam], [1, 0], "um limite de 1 também é um limite, e o que passou dele não fica negativo");
    assert.equal(flights.cota(new Date("2027-04-01T12:00:00-03:00")).usadas, 0);
  });

  it("o que ela recusa: a chave, o limite e o resto, cada um com a sua frase", async () => {
    const { flights, answers } = house();
    const AUTH = "A AirLabs recusou a chave. Confira em airlabs.co.";
    const QUOTA = "O limite de consultas da AirLabs acabou por agora.";
    for (const [answer, message] of [
      [{ status: 401 }, AUTH],
      [{ status: 403 }, AUTH],
      [{ error: { code: "unknown_api_key" } }, AUTH],
      [{ error: { code: "EXPIRED_API_KEY" } }, AUTH],
      [{ status: 429 }, QUOTA],
      [{ error: { code: "month_limit_exceeded" } }, QUOTA],
      [{ status: 500 }, "A AirLabs respondeu 500."],
      [{ error: { code: "outro", message: "Algo deu errado." } }, "Algo deu errado."],
      [{ error: { code: "outro" } }, "A AirLabs respondeu 200."],
      [{ status: 400, raw: null }, "A AirLabs respondeu 400."],
    ]) {
      answers.ping = answer;
      assert.deepEqual(await flights.testar(NOON), { ok: false, msg: message }, JSON.stringify(answer));
    }
  });
});

describe("A situação de um voo", () => {
  it("o que está no ar vale com o código, a origem ou a situação; vazio, procura na programação", async () => {
    for (const live of [{ flight_iata: "XX1234" }, { dep_iata: "AAA" }, { status: "active" }]) {
      const { flights, answers, asked } = house();
      answers.flight = { response: live };
      assert.ok(await flights.queryCode("XX1234", { agora: NOON }));
      assert.deepEqual(asked, ["flight"], JSON.stringify(live));
    }
    const { flights, answers, asked } = house();
    answers.flight = { response: { outro: 1 } };
    answers.schedules = { response: [null, "texto", { ...LIVE, status: "cancelled" }] };
    assert.equal((await flights.queryCode("XX1234", { agora: NOON })).situacao, "cancelled");
    assert.deepEqual(asked, ["flight", "schedules"]);
  });

  it("entre vários, o do dia; sem o do dia, o que não diz a hora; só de outros dias, apenas a rota", async () => {
    const { flights, answers } = house();
    const on = (dep_time, more = {}) => ({ ...LIVE, dep_time, ...more });
    const ask = () => flights.queryCode("XX1234", { data: "2027-03-11", agora: NOON });
    answers.schedules = { response: [on(undefined, { dep_gate: "sem hora" }), on("2027-03-10 18:00", { dep_gate: "ontem" }), on("2027-03-11 18:00", { dep_gate: "certo" })] };
    assert.equal((await ask()).portao_partida, "certo");
    answers.schedules = { response: [on("2027-03-10 18:00", { dep_gate: "ontem" }), on(undefined, { dep_gate: "sem hora" })] };
    assert.equal((await ask()).portao_partida, "sem hora");
    answers.schedules = { response: [on("2027-03-10 18:00", { dep_gate: "ontem", status: "cancelled" })] };
    const other = await ask();
    assert.deepEqual([other.situacao, other.origem, other.destino, other.portao_partida, other.partida_prev], ["scheduled", "AAA", "BBB", "", ""]);
  });
});

describe("Os voos que valem a consulta sozinha", () => {
  it("de ontem a amanhã; o que pousou, não; o cancelado, só enquanto ninguém soube", () => {
    const { flights } = house();
    const active = (data, situacao, avisado) => flights._activeInDialog({ data, ...(situacao ? { status: { situacao } } : {}), ...(avisado ? { avisado } : {}) }, NOON);
    assert.deepEqual(["2027-03-08", "2027-03-09", "2027-03-10", "2027-03-11", "2027-03-12"].map((d) => active(d)), [false, true, true, true, false]);
    assert.deepEqual([active("2027-03-10", "scheduled"), active("2027-03-10", "active"), active("2027-03-10", "landed"), active("2027-03-10", "cancelled"), active("2027-03-10", "cancelled", {}), active("2027-03-10", "cancelled", { cancelado: true })], [true, true, false, true, true, false]);
  });
});

describe("Os avisos no celular", () => {
  const told = async (statuses) => {
    const { flights, answers, sent, add } = house();
    const { id } = add("2027-03-10");
    for (const s of statuses) {
      answers.flight = { response: { ...LIVE, ...s } };
      await flights.refreshFlight(id, { forcar: true, agora: NOON });
    }
    return sent.map(([title, text]) => `${title} | ${text}`);
  };

  it("o atraso avisa a partir de 10 minutos, e de novo só com mais 10", async () => {
    assert.deepEqual(await told([{ dep_delayed: 9 }]), []);
    assert.deepEqual(await told([{ dep_delayed: 10 }, { dep_delayed: 19 }, { dep_delayed: 20 }]), [
      "✈️ Voo XX1234 atrasado | XX1234 (AAA → BBB) atrasou 10 min · nova partida 18:00.",
      "✈️ Voo XX1234 atrasado | XX1234 (AAA → BBB) atrasou 20 min · nova partida 18:00.",
    ]);
  });

  it("a hora é a nova, quando ela diz; sem um dos aeroportos, sem a rota", async () => {
    assert.deepEqual(await told([{ dep_delayed: 30, dep_estimated: "2027-03-10 18:30", dep_gate: "7" }]), [
      "✈️ Voo XX1234 atrasado | XX1234 (AAA → BBB) atrasou 30 min · nova partida 18:30 · Portão 7.",
      "✈️ Portão do voo XX1234 | XX1234 (AAA → BBB): embarque no Portão 7 · partida 18:30.",
    ]);
    for (const half of [{ arr_iata: "" }, { dep_iata: "" }]) assert.deepEqual(await told([{ status: "cancelled", ...half }]), ["✈️ Voo XX1234 cancelado | XX1234 aparece como cancelado."]);
    assert.deepEqual(await told([{ dep_gate: "7", dep_terminal: "2" }, { dep_gate: "7" }, { dep_gate: "9" }]), [
      "✈️ Portão do voo XX1234 | XX1234 (AAA → BBB): embarque no Terminal 2, Portão 7 · partida 18:00.",
      "✈️ Mudou o portão do voo XX1234 | XX1234 (AAA → BBB): embarque no Portão 9 · partida 18:00.",
    ]);
  });
});

describe("De quanto em quanto tempo um voo é procurado", () => {
  it("o conhecido, e o que a AirLabs ainda não conhece, cada um com a sua espera; antes dela, vale o que já se sabe", async () => {
    for (const [live, minutes] of [[LIVE, CACHE_MINUTES], [null, 60]]) {
      const { flights, answers, asked, add } = house();
      answers.flight = { response: live };
      const { id } = add("2027-03-10");
      await flights.refreshFlight(id, { agora: NOON });
      const first = asked.length;
      const wait = minutes * MINUTE;
      assert.equal((await flights.refreshFlight(id, { agora: after(wait - 1) })).cache, true);
      assert.equal(asked.length, first);
      assert.equal((await flights.refreshFlight(id, { agora: after(wait) })).cache, false);
    }
  });

  it("atualizar todos conta os que trouxeram notícia agora", async () => {
    const { flights, answers, add } = house();
    answers.flight = { response: LIVE };
    add("2027-03-10");
    assert.equal((await flights.refreshAll({ agora: NOON })).atualizados, 1);
    assert.equal((await flights.refreshAll({ agora: after(MINUTE) })).atualizados, 0, "o que ainda vale não conta");
    const unknown = house();
    unknown.add("2027-03-10");
    assert.equal((await unknown.flights.refreshAll({ agora: NOON })).atualizados, 0);
  });
});
