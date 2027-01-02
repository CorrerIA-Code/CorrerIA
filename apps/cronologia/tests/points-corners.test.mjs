// Os cantos do placar e do revezar: o ponto que vale 1, o primeiro e o último dia do período, o empate, o período que espera os recados, e de quem é a
// vez quando alguém sai da ordem. O valor esperado é contado à mão. Pessoas inventadas.
import { at, isoLocal } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { liveHome } from "./live-house.mjs";
import { scoreEvery, winnerOf } from "../rootfs/app/services/score.js";
import { theyTakeTurns, turnNow, shiftsOf, timeOfDay } from "../rootfs/app/services/take-turns.js";
import { parseKind, buildDescription, occurrenceKey } from "../rootfs/app/services/kinds.js";
import { POINTS_MAX } from "../rootfs/app/helpers/plenty.js";

const NOW = at(2026, 12, 2, 14).getTime(); // quarta-feira; a semana vai de 30/11 a 06/12
const MIN = 60000;
let house;
let home;
let store;
const score = (more = {}) => store.setApp({ score: { enabled: true, participants: ["Ana", "Beto"], period: "semana", ...more } });
const pointsOf = (who) => store.data.score.entries.filter((e) => e.who === who).reduce((a, e) => a + e.points, 0);

beforeEach(() => {
  mock.timers.enable({ apis: ["Date"], now: NOW });
  house = liveHome();
  ({ home, store } = house);
});
afterEach(() => mock.timers.reset());

describe("o placar: as contas", () => {
  it("o máximo de cada unidade ainda vale, e um a mais, não", () => {
    for (const [unit, n] of [["dias", 365], ["semanas", 52], ["meses", 24], ["anos", 2]]) {
      assert.deepEqual(scoreEvery({ n, unit }), { n, unit });
      assert.equal(scoreEvery({ n: n + 1, unit }), null);
    }
  });
  it("uma pessoa só no placar, sem ponto nenhum: ninguém venceu", () => {
    assert.equal(winnerOf([{ name: "Ana", points: 0 }]), null);
    assert.equal(winnerOf([{ name: "Ana", points: 1 }]), "Ana");
  });
});

describe("o que o ResolvIA sabe do placar", () => {
  it("ligado com uma pessoa já vale; sem ninguém, ou desligado, não", () => {
    score({ participants: ["Ana"] });
    assert.deepEqual([home.scoreboardInfo().ativo, home.scoreboardInfo().participantes], [true, ["Ana"]]);
    score({ participants: [] });
    assert.equal(home.scoreboardInfo().ativo, false);
    score({ enabled: false });
    assert.deepEqual([home.scoreboardInfo().ativo, home.scoreboardInfo().participantes], [false, []]);
  });
});

describe("os pontos que chegam do ResolvIA", () => {
  const key = (n = 1) => `resolvia|todo.casa|t${n}|2026-12-02`;
  const send = (data, when) => home.onPoints({ chave: key(), quem: "Ana", titulo: "Lixo", ...data }, when);
  beforeEach(() => store.setApp({ resolvia_on: true }));

  it("a tarefa de 1 ponto conta, e a do máximo também; a de mais que o máximo, não", () => {
    send({ pontos: 1 });
    send({ chave: key(2), pontos: POINTS_MAX });
    send({ chave: key(3), pontos: POINTS_MAX + 1, quem: "Beto" });
    send({ chave: key(4), pontos: 0, quem: "Beto" });
    assert.deepEqual([pointsOf("Ana"), pointsOf("Beto")], [POINTS_MAX + 1, 0]);
  });
  it("o que foi feito no primeiro dia do período, com o app fechado, fica na hora em que foi feito", () => {
    store.setCurrentPeriod({ key: "2026-11-30", start: "2026-11-30", end: "2026-12-07" });
    const first = at(2026, 11, 30, 9).getTime();
    send({ chave: "resolvia|todo.casa|t1|2026-11-30", pontos: 5 }, first);
    assert.equal(store.data.score.entries[0].at, new Date(first).toISOString());
    send({ chave: "resolvia|todo.casa|t2|2026-11-29", pontos: 5 }, at(2026, 11, 29, 9).getTime());
    assert.equal(store.data.score.entries[1].at, new Date(NOW).toISOString(), "a do período fechado conta agora");
  });
  it("o desfazer e o feita de uma tarefa levada vão sem quem fez, e o somar, com", async () => {
    const got = [];
    home.mirror = { onPoints: async (...a) => void got.push(a) };
    for (const acao of ["desfazer", "feita", "somar"]) await home.onPoints({ acao, chave: "espelho|todo.casa|u1", quem: "Ana" }, NOW);
    assert.deepEqual(got.map(([action, list, uid, who]) => [action, list, uid, who]), [["desfazer", "todo.casa", "u1", ""], ["feita", "todo.casa", "u1", ""], ["somar", "todo.casa", "u1", "Ana"]]);
  });
});

describe("os pontos dados aqui", () => {
  it("a tarefa e a rotina de 1 ponto dão 1 ponto", () => {
    assert.ok(home.todoPoints("todo.casa", "t1", "Lixo", 1, true, "Ana"));
    assert.equal(home.darPontos({ key: "k1", points: 1, title: "Louça", kind: "rotina" }, "Beto"), true);
    assert.deepEqual([pointsOf("Ana"), pointsOf("Beto")], [1, 1]);
  });
  it("marcada de novo por quem não está no placar: os pontos saem, e a resposta é que ninguém ganhou", () => {
    const e = { key: "k1", points: 5, title: "Louça", kind: "rotina" };
    home.darPontos(e, "Ana");
    assert.equal(home.darPontos(e, "Davi"), false);
    assert.equal(pointsOf("Ana"), 0);
  });
  it("os extras vão até o máximo", () => {
    home.extraPoints("Ana", POINTS_MAX, "Pintou a casa");
    home.extraPoints("Beto", -POINTS_MAX, "Quebrou a casa");
    assert.deepEqual([pointsOf("Ana"), pointsOf("Beto")], [POINTS_MAX, -POINTS_MAX]);
    assert.throws(() => home.extraPoints("Ana", POINTS_MAX + 1, "Demais"), { code: "invalid_format" });
  });
  it("tirar duas linhas seguidas: as duas ainda voltam, e depois de 10 minutos, não", () => {
    for (const [key, who, points] of [["a", "Ana", 3], ["b", "Beto", 4], ["c", "Ana", 5]]) store.addPoints({ key, who, points, title: key, kind: "extra" });
    home.removePoints("a");
    mock.timers.setTime(NOW + 5 * MIN);
    home.removePoints("b");
    home.restorePoints("a");
    home.restorePoints("b");
    assert.deepEqual([pointsOf("Ana"), pointsOf("Beto")], [8, 4]);
    home.removePoints("c");
    mock.timers.setTime(NOW + 15 * MIN + 1);
    assert.throws(() => home.restorePoints("c"), { code: "not_found" });
  });
});

describe("a tela das Recompensas", () => {
  it("o ponto da meia-noite do primeiro dia está no período; o da meia-noite em que ele acaba é do próximo", () => {
    store.addPoints({ key: "antes", who: "Ana", points: 1, title: "Domingo", at: new Date(at(2026, 11, 30).getTime() - 1).toISOString() });
    store.addPoints({ key: "abre", who: "Ana", points: 2, title: "Abre", at: at(2026, 11, 30).toISOString() });
    store.addPoints({ key: "fecha", who: "Ana", points: 4, title: "Fecha", at: at(2026, 12, 7).toISOString() });
    const ix = home.scoreIndex(NOW);
    assert.deepEqual(ix.entries.map((e) => e.key), ["abre"]);
    assert.equal(ix.rows.find((r) => r.name === "Ana").points, 2);
  });
  it("o prêmio de cada pessoa, o de agora e o do próximo período", () => {
    store.setPrizes("2026-11-30", "Cinema", { Ana: "Sorvete" });
    store.setPrizes("2026-12-07", "", { Beto: "Pizza" });
    const { current, next } = home.scoreIndex(NOW);
    assert.deepEqual([current.reward, current.prizes, next.prizes], ["Cinema", { Ana: "Sorvete" }, { Beto: "Pizza" }]);
  });
});

describe("a virada do período", () => {
  // de segunda a domingo passados: 23/11 a 29/11
  const LAST = { key: "2026-11-23", start: "2026-11-23", end: "2026-11-30" };
  const given = (who, points) => store.addPoints({ key: `${who}|${points}`, who, points, title: "Louça", at: at(2026, 11, 25, 10).toISOString() });
  const closes = async () => {
    const sent = [];
    home.phonesOf = (n) => (n === "Ana" ? ["mobile_app_ana"] : []);
    home.ha.send = async (m) => void sent.push(m);
    await home.rollover();
    return sent.filter((m) => m.domain === "notify").map((m) => m.service_data.message);
  };
  beforeEach(() => store.setCurrentPeriod(LAST));

  it("o empate fica no Histórico com o prêmio que valia, e diz no celular que empatou", async () => {
    store.setPrizes(LAST.key, "Cinema", {});
    given("Ana", 5);
    given("Beto", 5);
    assert.deepEqual(await closes(), ["Empate: 5 × 5."]);
    const [h] = store.data.score.history;
    assert.deepEqual([h.winner, h.reward, h.totals], [null, "Cinema", { Ana: 5, Beto: 5 }]);
    assert.equal(home.result, null, "chegou: não fica esperando para mandar de novo");
  });
  it("a mesada de R$ 1,00 sai no aviso; a de quem não ganhou nada, não", async () => {
    store.setApp({ gerencia_on: true, score: { enabled: true, participants: ["Ana", "Beto"], period: "semana", mesada: { on: true, pessoas: { Ana: { fixo: 0, ponto: 0.2 }, Beto: { fixo: 0, ponto: 0.2 } } } } });
    given("Ana", 5);
    const [message] = await closes();
    assert.equal(message, "Ana venceu: 5 × 0. Mesada: Ana R$\u00a01,00.");
  });
  it("espera 10 minutos pelo recado do período que acabou, e não pelo de hoje nem depois disso", () => {
    const waiting = (em) => (home.recados = { esperando: () => [{ em: em.getTime() }] });
    home.abriu = NOW - 9 * MIN;
    waiting(at(2026, 11, 29, 23));
    assert.equal(home.yetToArrive("2026-11-30"), true);
    waiting(at(2026, 11, 30, 8));
    assert.equal(home.yetToArrive("2026-11-30"), false, "o do primeiro dia do período novo não segura o velho");
    waiting(at(2026, 11, 29, 23));
    home.abriu = NOW - 10 * MIN;
    assert.equal(home.yetToArrive("2026-11-30"), false);
  });
  it("trocar quando o placar fecha: o período de agora passa a ser o da escolha nova, também quando só o começo ou só o fim muda", () => {
    const month = at(2027, 1, 27, 12).getTime(); // a semana de 25/01 e o mês de janeiro acabam os dois em 01/02, uma segunda
    mock.timers.setTime(month);
    home.resetPeriod();
    assert.deepEqual(store.data.score.current, { key: "2027-01-25", start: "2027-01-25", end: "2027-02-01" });
    score({ period: "mes" });
    home.resetPeriod();
    assert.deepEqual(store.data.score.current, { key: "2027-01-01", start: "2027-01-01", end: "2027-02-01" }, "o mesmo fim, outro começo");
    score({ period: "quinzena", anchor: "2027-01-25" });
    home.resetPeriod();
    score();
    home.resetPeriod();
    assert.deepEqual(store.data.score.current, { key: "2027-01-25", start: "2027-01-25", end: "2027-02-01" }, "o mesmo começo, outro fim");
    const same = store.data.score.current;
    home.resetPeriod();
    assert.equal(store.data.score.current, same, "sem mudança, nada é gravado de novo");
  });
});

describe("de quem é a vez", () => {
  const CAL = "calendar.casa";
  const THREE = ["Ana", "Beto", "Carla"];
  const day = (n) => isoLocal(at(2026, 12, 2 + n)).slice(0, 10);
  const routine = (n, more = {}, k = {}) => {
    const raw = { uid: "louca", summary: "Louça", start: isoLocal(at(2026, 12, 2 + n, 20)), end: isoLocal(at(2026, 12, 2 + n, 21)), description: buildDescription({ kind: "rotina", points: 1, reveza: THREE, ...k }), ...more };
    return { cal: CAL, raw, k: parseKind(raw.description), key: occurrenceKey(CAL, raw), start: Date.parse(raw.start) };
  };
  const shift = (os, more = {}) => shiftsOf({ ocorrencias: os, now: NOW, ...more }).get(`${CAL}|${os[0].raw.uid}`);
  const daily = { rrule: "FREQ=DAILY" };

  it("com uma pessoa só na ordem ninguém reveza", () => {
    assert.equal(theyTakeTurns({ kind: "rotina", reveza: ["Ana"] }), false);
    assert.equal(theyTakeTurns({ kind: "rotina", reveza: ["Ana", "Beto"] }), true);
  });
  it("a primeira da ordem saiu da casa: a vez é da segunda, mesmo com o lugar guardado de antes de mudarem a ordem", () => {
    assert.equal(turnNow(THREE, { nome: "Ana", i: 2 }, ["Ana"]), "Beto");
  });
  it("saíram duas seguidas: a vez anda para a frente na ordem", () => {
    assert.equal(turnNow([...THREE, "Davi"], { nome: "Beto", i: 1 }, ["Beto", "Carla"]), "Davi");
  });
  it("as vezes fora de ordem na lista contam pelo dia", () => {
    const t = shift([routine(1, daily), routine(0, daily), routine(-1, daily)]);
    assert.deepEqual([t.de, t.ate, t.dias], [day(-1), day(0), [day(1)]]);
  });
  it("num calendário que não diz a repetição, os dias seguintes também rodam", () => {
    const t = shift([routine(0), routine(1), routine(2)]);
    assert.deepEqual([0, 1, 2].map((n) => timeOfDay(t, day(n))), THREE);
  });
  it("hoje ela espera o aparelho: a vez é da próxima que falta fazer", () => {
    const os = [routine(0, daily), routine(1, daily)];
    os.forEach((o) => (o.k = { ...o.k, espera: [] }));
    assert.deepEqual([shift(os).de, shift(os).ate], [day(1), day(1)]);
  });
  it("o resto de um Feito em parte fica por uma semana, com o sétimo dia, e não com o oitavo", () => {
    const of = (n) => shift([routine(n, daily), routine(0, daily)], { marcaDe: (o) => (o.raw.start.startsWith(day(n)) ? { part: { frac: 0.5 } } : null) }).de;
    assert.deepEqual([of(-7), of(-8)], [day(-7), day(0)]);
  });
  it("a série que ganhou outro uid segue a vez da parte mais nova", () => {
    const vezes = {
      [`${CAL}|velha`]: { nome: "Beto", i: 1, rotina: "louca", em: "2026-11-01T10:00:00Z" },
      [`${CAL}|meio`]: { nome: "Carla", i: 2, rotina: "louca", em: "2026-11-20T10:00:00Z" },
      [`${CAL}|sem-data`]: { nome: "Beto", i: 1, rotina: "louca" },
    };
    assert.equal(shift([routine(0, { ...daily, uid: "nova" })], { vezes }).vez, "Carla");
  });
});
