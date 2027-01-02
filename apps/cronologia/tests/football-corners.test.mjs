// Os jogos do time, nas beiradas: o placar, o dia sem hora, de quanto em quanto se pergunta durante o jogo e quanto cada lista fica guardada.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { tmpDir } from "./helpers.mjs";
import { Football, cleanChoice, cleanLeagues, cleanMatch } from "../rootfs/app/integrations/football.js";

const MIN = 60000;
const HOUR = 60 * MIN;
const NOW = Date.parse("2027-01-09T12:00:00Z");
const GAME = Date.parse("2027-01-09T19:00:00Z");
const KEY = "0123456789abcdef0123456789abcdef";
const TEAM = { id: 11, nome: "Time Azul", liga: "BSA" };
const team = (id, name) => ({ id, name: `${name} Futebol Clube`, shortName: name });
const match = (over = {}) => ({ competition: { code: "BSA", name: "Brasileiro" }, id: 1, utcDate: new Date(GAME).toISOString(), status: "TIMED", homeTeam: team(11, "Time Azul"), awayTeam: team(12, "Time Verde"), score: { fullTime: { home: null, away: null } }, ...over });
const ended = (home, away, status = "FINISHED") => match({ status, score: { fullTime: { home, away } } });
const league = (code, name) => ({ code, name, area: { name: "Brazil" } });

let dir, asked, answer, settings;
const reply = (status, body, headers = {}) => new Response(JSON.stringify(body), { status, headers });
const make = () => new Football({ dir, settings: () => settings, log: { warn() {} }, base: "http://football", fetchFn: async (url) => (asked.push(url), answer(url)) });
beforeEach(() => {
  mock.timers.enable({ apis: ["Date"], now: NOW });
  dir = tmpDir("cronologia-football-");
  fs.writeFileSync(path.join(dir, "segredos.json"), JSON.stringify({ football: { key: KEY } }));
  [asked, settings] = [[], { on: true, team: TEAM }];
  answer = () => reply(200, { matches: [match()] });
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});
/** Os minutos, a partir de `from`, em que ele perguntou. */
const minutes = async (f, from, until, every = 1) => {
  const out = [];
  for (let m = 0; m <= until; m += every) {
    const { length } = asked;
    await f.tick(from + m * MIN);
    if (asked.length > length) out.push(m);
  }
  return out;
};

describe("Um jogo", () => {
  it("o placar de zero a zero é placar; o pela metade, o negativo e o de três números, não", () => {
    const score = (...goals) => cleanMatch(ended(...goals)).placar;
    assert.deepEqual(score(0, 0), [0, 0]);
    assert.deepEqual(score(99, 1), [99, 1]);
    for (const bad of [[2, null], [null, 1], [-1, 0], [100, 0], [1.5, 0], ["2", 1]]) assert.equal(score(...bad), null, String(bad));
    assert.equal(cleanMatch(ended(1, 0, "TIMED")).placar, null, "o que ainda vai ser");
    assert.equal(cleanMatch(ended(1, 0, "POSTPONED")).placar, null, "o adiado");
  });
  it("sem a hora confirmada, fica no mês e no dia escritos", () => {
    const d = new Date(cleanMatch(match({ utcDate: "2027-03-10T00:00:00Z", status: "SCHEDULED" })).quando);
    assert.deepEqual([d.getFullYear(), d.getMonth() + 1, d.getDate()], [2027, 3, 10]);
  });
  it("o time de número 1 também se escolhe; o de número zero não existe", () => {
    assert.equal(cleanChoice({ ...TEAM, id: 1 }).id, 1);
    assert.equal(cleanChoice({ ...TEAM, id: 0 }), null);
  });
  it("os campeonatos sem lugar certo na tela vêm em ordem de nome", () => {
    const names = cleanLeagues({ competitions: [league("ZZ", "Copa Zebra"), league("YY", "Copa Arara"), league("BSA", "Brasileiro")] }).map((l) => l.codigo);
    assert.deepEqual(names, ["BSA", "YY", "ZZ"]);
  });
});

describe("De quanto em quanto se pergunta", () => {
  it("do apito até quatro horas depois, de 10 em 10 minutos; antes e depois, não", async () => {
    const f = make();
    await f.tick(GAME - HOUR);
    asked.length = 0;
    assert.deepEqual(await minutes(f, GAME - 5 * MIN, 35), [5, 15, 25, 35]);
    assert.equal(f.isLive(GAME - 1), false);
    assert.equal(f.isLive(GAME), true);
    assert.equal(f.isLive(GAME + 4 * HOUR - 1), true);
    assert.equal(f.isLive(GAME + 4 * HOUR), false);
  });
  it("o serviço pede um tempo: espera o que ele diz, e um minuto se não diz", async () => {
    for (const [headers, wait] of [[{ "x-requestcounter-reset": "120" }, 2], [{}, 1]]) {
      const f = make();
      answer = () => reply(429, {}, headers);
      await f.tick(NOW);
      asked.length = 0;
      assert.deepEqual(await minutes(f, NOW, wait), [wait]);
    }
  });
  it("os jogos vêm em ordem de dia", async () => {
    answer = () => reply(200, { matches: [match({ id: 2, utcDate: "2027-01-20T19:00:00Z" }), match({ id: 1 })] });
    const f = make();
    await f.tick(NOW);
    assert.deepEqual(f.index().jogos.map((m) => m.id), [1, 2]);
  });
});

describe("O que fica guardado", () => {
  it("os times de um campeonato valem um dia", async () => {
    answer = () => reply(200, { teams: [team(12, "Time Verde")] });
    const f = make();
    await f.listTeams("BSA");
    mock.timers.setTime(NOW + 24 * HOUR - 1);
    await f.listTeams("BSA");
    assert.equal(asked.length, 1);
    mock.timers.setTime(NOW + 24 * HOUR);
    await f.listTeams("BSA");
    assert.equal(asked.length, 2);
  });
  it("os campeonatos da chave valem um dia; sem resposta, tenta de novo em 15 minutos", async () => {
    const f = make();
    answer = () => reply(500, {});
    await f.refreshLeagues(NOW);
    await f.refreshLeagues(NOW + 15 * MIN - 1);
    assert.equal(asked.length, 1);
    answer = () => reply(200, { competitions: [league("BSA", "Brasileiro")] }, { "x-authenticated-client": "ana" });
    await f.refreshLeagues(NOW + 15 * MIN);
    assert.equal(asked.length, 2);
    const t = NOW + 15 * MIN;
    await f.refreshLeagues(t + 24 * HOUR - 1);
    assert.equal(asked.length, 2);
    await f.refreshLeagues(t + 24 * HOUR);
    assert.equal(asked.length, 3);
  });
  it("o que estava guardado volta depois de reiniciar, sem a linha estragada", async () => {
    const f = make();
    answer = (url) => (url.includes("/matches") ? reply(200, { matches: [match()] }) : reply(200, { competitions: [league("BSA", "Brasileiro")] }, { "x-authenticated-client": "ana" }));
    await f.tick(NOW);
    await f.refreshLeagues(NOW);
    asked.length = 0;
    const again = make();
    assert.deepEqual(again.index().jogos.map((m) => m.id), [1]);
    assert.deepEqual(await minutes(again, NOW, 360, 30), [360], "o que foi lido há menos de seis horas não é lido de novo");
    await again.refreshLeagues(NOW + HOUR);
    assert.equal(asked.length, 1, "nem os campeonatos");
    assert.deepEqual(again.leagues.list.map((l) => l.codigo), ["BSA"]);
  });
});
