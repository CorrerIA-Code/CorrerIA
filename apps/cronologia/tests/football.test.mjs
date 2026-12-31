// Os jogos do time (integrations/football.js e ai/football-tool.js): o que vem da football-data.org, de quanto em quanto se pergunta, o limite, a chave, a falta
// de resposta e a ferramenta. O serviço é de mentira, com a forma da documentação do v4; os times são inventados.
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { Football, NAMES, cleanChoice, cleanLeagues, cleanMatch } from "../rootfs/app/integrations/football.js";
import { footballText, matchText } from "../rootfs/app/ai/outside-tools.js";
import { itemList } from "../rootfs/app/ai/definitions.js";

const KEY = "0123456789abcdef0123456789abcdef";
const HOUR = 3600000;
const NOW = Date.parse("2027-01-09T12:00:00Z");
const TEAM = { id: 11, nome: "Time Azul", liga: "BSA" };
const team = (id, name) => ({ id, name: `${name} Futebol Clube`, shortName: name, tla: name.slice(-3).toUpperCase(), crest: `https://crests.football-data.org/${id}.png` });
const match = (id, utcDate, over = {}) => ({
  area: { id: 2032, name: "Brazil", code: "BRA", flag: null }, competition: { id: 2013, name: "Campeonato Brasileiro Série A", code: "BSA", type: "LEAGUE", emblem: null },
  id, utcDate, status: "TIMED", matchday: 1, stage: "REGULAR_SEASON", group: null, homeTeam: team(11, "Time Azul"), awayTeam: team(12, "Time Verde"),
  score: { winner: null, duration: "REGULAR", fullTime: { home: null, away: null }, halfTime: { home: null, away: null } }, ...over,
});
const scored = (home, away, status = "FINISHED") => ({ status, score: { winner: "HOME_TEAM", duration: "REGULAR", fullTime: { home, away }, halfTime: { home: 0, away: 0 } } });

let dir, asked, answer, settings, warned, changes;
const reply = (status, body, headers = {}) => new Response(JSON.stringify(body), { status, headers });
const make = () => new Football({ dir, settings: () => settings, log: { warn: (m) => warned.push(m) }, onChange: () => (changes += 1), base: "http://football", fetchFn: async (url, o) => (asked.push([url, o.headers["X-Auth-Token"]]), answer(url)) });

beforeEach(() => {
  dir = fs.mkdtempSync(path.join(os.tmpdir(), "football-"));
  [asked, warned, changes, settings] = [[], [], 0, { on: true, team: TEAM }];
  answer = (url) => (url.includes("/teams/11/matches") ? reply(200, { filters: {}, resultSet: { count: 1 }, matches: [match(1, "2027-01-09T19:00:00Z")] }) : reply(200, { count: 2, teams: [team(12, "Time Verde"), team(11, "Time Azul"), { id: "x" }] }));
});

describe("um jogo da resposta", () => {
  it("o campeonato com o nome daqui, os times, a hora e o placar", () => {
    assert.deepEqual(cleanMatch(match(1, "2027-01-09T19:00:00Z")), { id: 1, quando: Date.parse("2027-01-09T19:00:00Z"), hora: true, campeonato: "Brasileirão", casa: "Time Azul", fora: "Time Verde", situacao: "vai", placar: null });
    assert.deepEqual([cleanMatch(match(1, "2027-01-09T19:00:00Z", scored(2, 1))).placar, cleanMatch(match(1, "2027-01-09T19:00:00Z", scored(1, 0, "IN_PLAY"))).situacao], [[2, 1], "agora"]);
  });
  it("sem o horário certo ou adiado, no dia todo; o cancelado e o que veio pela metade ficam de fora", () => {
    assert.equal(cleanMatch(match(1, "2027-01-09T00:00:00Z", { status: "SCHEDULED" })).hora, false);
    const dayOf = (utc, status) => new Date(cleanMatch(match(1, utc, { status })).quando).getDate();
    assert.deepEqual([dayOf("2027-01-09T00:00:00Z", "SCHEDULED"), dayOf("2027-01-09T00:00:00Z", "TIMED"), dayOf("2027-01-09T00:30:00Z", "SCHEDULED")], [9, 8, 8], "sem a hora confirmada, vale o dia escrito (saía no dia 8)");
    assert.deepEqual([cleanMatch(match(1, "2027-01-09T19:00:00Z", { status: "POSTPONED" }))].map((m) => [m.situacao, m.hora]), [["adiado", false]]);
    for (const bad of [null, match(1, "2027-01-09T19:00:00Z", { status: "CANCELLED" }), match(1, "ontem"), match("1", "2027-01-09T19:00:00Z"), match(1, "2027-01-09T19:00:00Z", { awayTeam: { id: null, name: null } })]) assert.equal(cleanMatch(bad), null);
    assert.equal(cleanMatch(match(1, "2027-01-09T19:00:00Z", { competition: { code: "XX", name: "Copa de Teste" } })).campeonato, "Copa de Teste");
  });
  it("o time escolhido, de qualquer campeonato com um código que valha", () => {
    assert.deepEqual(cleanChoice({ ...TEAM, escudo: "x" }), TEAM);
    for (const bad of [null, {}, { ...TEAM, liga: "<b>" }, { ...TEAM, liga: "" }, { ...TEAM, id: "11" }, { ...TEAM, nome: " " }]) assert.equal(cleanChoice(bad), null);
  });
});

describe("a chave", () => {
  it("testada antes de guardar, só o fim volta, e só o dono do arquivo lê", async () => {
    const f = make();
    await assert.rejects(f.saveKey("abc"), /parece incompleta/);
    answer = () => reply(403, { message: "Your API token is invalid.", errorCode: 400 });
    await assert.rejects(f.saveKey(KEY), /não aceitou a chave/);
    assert.equal(f.state().chave, "");
    answer = (url) => (url.includes("/matches") ? reply(200, { matches: [] }) : reply(200, { teams: [] }));
    const st = await f.saveKey(` ${KEY}\n`);
    assert.equal(st.chave, "••••cdef");
    assert.equal(asked.at(-1)[1], KEY);
    assert.ok(!JSON.stringify(st).includes(KEY));
    if (process.platform !== "win32") assert.equal(fs.statSync(path.join(dir, "segredos.json")).mode & 0o777, 0o600);
    fs.writeFileSync(path.join(dir, "segredos.json"), JSON.stringify({ airlabs: { key: "x" }, football: { key: KEY } }));
    await f.saveKey("");
    assert.deepEqual([f.state().chave, JSON.parse(fs.readFileSync(path.join(dir, "segredos.json"), "utf8"))], ["", { airlabs: { key: "x" } }], "a dos voos fica");
    assert.deepEqual(f.index(), { on: false, jogos: [] });
  });
});

describe("os campeonatos", () => {
  const league = (code, name, area = "Brazil", over = {}) => ({ id: 1, code, name, area: { id: 2032, name: area, code: "BRA" }, type: "LEAGUE", plan: "TIER_ONE", ...over });
  const PLAN = { count: 3, competitions: [league("CLI", "Copa Inventada", "South America"), league("PL", "Premier League", "England"), league("BSA", "Campeonato Brasileiro Série A")] };
  const NEW = "Copa Inventada · South America";
  const withKey = () => {
    fs.writeFileSync(path.join(dir, "segredos.json"), JSON.stringify({ football: { key: KEY } }));
    return make();
  };
  const plan = (body = PLAN, headers = { "X-Authenticated-Client": "Ana" }) => (answer = (url) => (url.includes("/competitions/") && !url.includes("/teams") ? reply(200, body, headers) : reply(200, { teams: [team(11, "Time Azul")], matches: [] })));

  it("os conhecidos com o nome daqui e na ordem de sempre; o novo, com o de lá e o lugar", () => {
    assert.deepEqual(cleanLeagues(PLAN), [{ codigo: "BSA", nome: "Brasileirão" }, { codigo: "PL", nome: "Campeonato Inglês" }, { codigo: "CLI", nome: NEW }]);
    assert.deepEqual(cleanLeagues({ competitions: [null, league("<b>", "x"), league("AA", " "), league("BB", "Sem lugar", "", { area: null }), league("BB", "De novo")] }), [{ codigo: "BB", nome: "De novo · Brazil" }]);
    for (const bad of [null, {}, { competitions: 3 }]) assert.deepEqual(cleanLeagues(bad), []);
  });
  it("vem com a chave, vale um dia e fica guardada; sem resposta, a de antes", async () => {
    plan();
    const f = make();
    assert.deepEqual(Object.values((await f.saveKey(KEY)).ligas), ["Brasileirão", "Campeonato Inglês", NEW]);
    const before = asked.length;
    await f.refreshLeagues();
    assert.equal(asked.length, before, "a de hoje já veio");
    assert.deepEqual(Object.keys(make().state().ligas), ["BSA", "PL", "CLI"], "depois de reiniciar");
    answer = () => reply(500, {});
    const tomorrow = Date.now() + 25 * HOUR;
    await f.refreshLeagues(tomorrow);
    await f.refreshLeagues(tomorrow + 60000);
    assert.deepEqual([asked.length, Object.keys(f.state().ligas).length], [before + 1, 3], "espera antes de tentar de novo");
  });
  it("antes de ler a lista, os que têm nome daqui", () => {
    assert.deepEqual([withKey().state().ligas, withKey().state().saiu], [NAMES, ""]);
  });
  it("o campeonato do time que saiu do plano continua na lista, e o cartão diz", async () => {
    plan({ competitions: [league("PL", "Premier League", "England")] });
    const f = withKey();
    await f.refreshLeagues();
    const st = f.state();
    assert.deepEqual([st.saiu, st.ligas], ["Brasileirão", { PL: "Campeonato Inglês", BSA: "Brasileirão" }]);
    answer = () => reply(403, { message: "The resource you are looking for is restricted. Please check your subscription.", errorCode: 403 });
    await assert.rejects(f.listTeams("BSA"), /não está no plano da sua chave/);
    settings = { on: true, team: { ...TEAM, liga: "PL" } };
    assert.equal(f.state().saiu, "");
  });
  it("uma chave que não vale, com a lista inteira na resposta, não é guardada", async () => {
    plan(PLAN, { "X-Authenticated-Client": "anonymous" });
    const f = make();
    await assert.rejects(f.saveKey(KEY), /não aceitou a chave/);
    assert.equal(f.state().chave, "");
  });
});

describe("os jogos", () => {
  const withKey = () => {
    fs.writeFileSync(path.join(dir, "segredos.json"), JSON.stringify({ football: { key: KEY } }));
    return make();
  };
  it("pergunta de 6 em 6 horas; no dia do jogo, de 10 em 10 minutos até acabar", async () => {
    const f = withKey();
    await f.tick(NOW);
    assert.match(asked[0][0], /\/teams\/11\/matches\?dateFrom=2026-12-26&dateTo=2027-04-09&limit=100$/);
    assert.deepEqual([f.index().time, f.index().jogos.length, f.state().jogos], ["Time Azul", 1, 1]);
    await f.tick(NOW + 5 * HOUR);
    assert.equal(asked.length, 1);
    await f.tick(NOW + 6 * HOUR);
    await f.tick(NOW + 7 * HOUR + 60000);
    assert.equal(asked.length, 3, "o jogo começou");
    answer = () => reply(200, { matches: [match(1, "2027-01-09T19:00:00Z", scored(2, 1))] });
    await f.tick(NOW + 7 * HOUR + 12 * 60000);
    assert.deepEqual(f.index().jogos[0].placar, [2, 1]);
    await f.tick(NOW + 7 * HOUR + 40 * 60000);
    assert.equal(asked.length, 4, "acabou: volta ao de sempre");
    assert.deepEqual(withKey().index(), f.index(), "guardado para o próximo início");
  });
  it("sem resposta ou no limite, ficam os de antes, e espera", async () => {
    const f = withKey();
    await f.tick(NOW);
    answer = () => reply(429, { message: "You reached your request limit." }, { "X-RequestCounter-Reset": "40" });
    await f.tick(NOW + 6 * HOUR);
    assert.match(f.state().erro, /pediu um tempo/);
    await f.tick(NOW + 6 * HOUR + 30000);
    assert.equal(asked.length, 2, "espera o que ela pediu");
    answer = () => {
      throw new Error("rede");
    };
    await f.tick(NOW + 6 * HOUR + 41000);
    await f.tick(NOW + 6 * HOUR + 60000);
    assert.deepEqual([asked.length, f.index().jogos.length, warned.length], [3, 1, 2]);
    assert.ok(!warned.join().includes(KEY));
  });
  it("outro time ou desligado: nada do de antes", async () => {
    const f = withKey();
    await f.tick(NOW);
    settings = { on: true, team: { ...TEAM, id: 12, nome: "Time Verde" } };
    assert.deepEqual(f.index(), { on: true, time: "Time Verde", jogos: [] });
    settings = { on: false, team: TEAM };
    assert.deepEqual(f.index(), { on: false, jogos: [] });
    await f.changed();
    assert.equal(asked.length, 1, "desligado, não pergunta");
  });
  it("os times de um campeonato, em ordem, uma vez por dia", async () => {
    const f = withKey();
    assert.deepEqual(await f.listTeams("BSA"), [{ id: 11, nome: "Time Azul" }, { id: 12, nome: "Time Verde" }]);
    await f.listTeams("BSA");
    assert.equal(asked.length, 1);
    await assert.rejects(f.listTeams("CLI"), /Escolha um campeonato da lista/);
  });
});

describe("a ferramenta jogos_do_time", () => {
  const m = (over) => ({ id: 1, quando: new Date(2027, 0, 9, 16).getTime(), hora: true, campeonato: "Brasileirão", casa: "Time Azul", fora: "Time Verde", situacao: "vai", placar: null, ...over });
  it("os próximos, o de agora e os últimos placares", () => {
    const text = footballText({ on: true, time: "Time Azul", jogos: [m({ situacao: "acabou", placar: [2, 1] }), m({ situacao: "agora", placar: [0, 0] }), m(), m({ situacao: "adiado", hora: false }), m({ hora: false })] }, { quantos: 2 });
    assert.equal(text, "Agora:\n- sábado, 09/01/2027, às 16:00: Time Azul 0 x 0 Time Verde (Brasileirão), jogando agora\nPróximos jogos do Time Azul:\n- sábado, 09/01/2027, às 16:00: Time Azul x Time Verde (Brasileirão)\n- adiado: Time Azul x Time Verde (Brasileirão)\nÚltimos placares:\n- sábado, 09/01/2027, às 16:00: Time Azul 2 x 1 Time Verde (Brasileirão)");
    assert.match(matchText(m({ hora: false })), /sem horário/);
    assert.equal(footballText({ on: true, time: "Time Azul", jogos: [] }), "Nenhum jogo do Time Azul nos próximos 90 dias.");
  });
  it("desligado, some da lista e diz onde ligar", () => {
    assert.throws(() => footballText({ on: false, jogos: [] }), /Integrações › Futebol/);
    assert.throws(() => footballText(null), /desligados/);
    const has = (on) => itemList(on).some((f) => f.nome === "jogos_do_time");
    assert.deepEqual([has({ futebol: true }), has({ futebol: false })], [true, false]);
  });
});
