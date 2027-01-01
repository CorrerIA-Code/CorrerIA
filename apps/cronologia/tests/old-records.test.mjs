// As marcações e os pontos de muito antes (data/old-records.js): saem dos dados de todo dia e ficam guardados para sempre, no Exportar, no backup e nas
// cópias de antes. Uma casa inventada (Ana e Beto).
import { makeLog, tmpDir } from "./helpers.mjs";
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Store } from "../rootfs/app/data/store.js";
import { appData, pointsCSV } from "../rootfs/app/data/data.js";
import { OldRecords, cleanOld } from "../rootfs/app/data/old-records.js";
import { toIsoDay } from "../rootfs/app/shared/dates.js";

const DAY = 86400000;
const NOW = new Date(2026, 11, 20, 14).getTime();
const REM = "calendar.remedios";
const iso = (n, h = 8) => new Date(new Date(NOW).getFullYear(), new Date(NOW).getMonth(), new Date(NOW).getDate() + n, h).toISOString();
const key = (n, uid = "lec") => `${REM}|${uid}|${toIsoDay(new Date(NOW + n * DAY))}T08:00:00-03:00`;
const mark = (n, by = "Ana") => ({ at: iso(n), by, kind: "remedio" });
const line = (id, n) => ({ id, at: iso(n), type: "ganhou", who: "Beto", points: 2, title: "Louça", key: `calendar.casa|louca|${n}` });
let dir;
let log;
const opens = () => new Store(dir, log);
const house = (more = {}) => {
  const checks = {};
  for (let n = -400; n < 0; n++) checks[key(n)] = mark(n);
  const at = [-900, -500, -100, -1];
  const score = { entries: at.map((n, i) => ({ key: `p${i}`, at: iso(n), who: "Beto", points: 2, title: "Louça", kind: "rotina" })), log: at.map((n, i) => line(i + 1, n)), log_seq: 4, current: { key: "2026-12-14", start: "2026-12-14", end: "2026-12-21" } };
  fs.writeFileSync(path.join(dir, "cronologia.json"), JSON.stringify({ calendars: { [REM]: { name: "Remédios" } }, app: { accent: "rosa" }, checks, score, ...more }));
};
const versions = (reason) => fs.readdirSync(path.join(dir, "versoes")).filter((f) => f.includes(reason)).map((f) => JSON.parse(fs.readFileSync(path.join(dir, "versoes", f), "utf8")));

beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "Date"], now: NOW });
  dir = tmpDir("cronologia-antigas-");
  log = makeLog();
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});

describe("as marcações de muito antes", () => {
  it("saem dos dados de todo dia depois de 120 dias e continuam guardadas, também depois de reiniciar", () => {
    house();
    const s = opens();
    assert.equal(Object.keys(s.data.checks).length, 119, "o Agora, os gráficos e o Relatório contam pelas mesmas de sempre");
    s.flush({ version: false });
    const again = opens();
    const all = { ...again.antigas.marksFrom(0), ...again.data.checks };
    assert.equal(Object.keys(all).length, 400, "nenhuma se perdeu");
    assert.deepEqual(all[key(-400)], mark(-400), "com o dia, a hora e quem deu");
    assert.equal(again.antigas.desde, "2026-08-23", "o primeiro dia com todas: uma versão de antes apagava as mais velhas");
    assert.ok(Object.keys(again.antigas.marksFrom(NOW - 150 * DAY)).length < 100, "só os meses pedidos");
  });
  it("a paga bem antes do dia conta pelo dia dela: fica com as de todo dia", () => {
    house({ checks: { [key(-100)]: mark(-130), [key(-130)]: mark(-130) } });
    assert.deepEqual(Object.keys(opens().data.checks), [key(-100)]);
  });
  it("as de um mês de fim de ano voltam quando alguém pede desde ele", () => {
    const old = `${REM}|lec|2025-12-10T08:00:00-03:00`;
    house({ checks: { [old]: { at: "2025-12-10T11:00:00.000Z", by: "Ana", kind: "remedio" } } });
    const s = opens();
    assert.deepEqual([Object.keys(s.data.checks), Object.keys(s.antigas.marksFrom(new Date(2025, 11, 1).getTime())), Object.keys(s.antigas.marksFrom(new Date(2026, 0, 1).getTime()))], [[], [old], []]);
  });
  it("sem conseguir gravar à parte, ficam onde estavam", () => {
    house();
    mock.method(OldRecords.prototype, "keep", () => { throw new Error("disco cheio"); }, { times: 1 });
    const s = opens();
    assert.equal(Object.keys(s.data.checks).length, 400);
    assert.ok(log.lines.some(([, t]) => /ficaram onde estavam: disco cheio/.test(t)));
  });
  it("vão no Exportar e no backup, e voltam no Importar", () => {
    house();
    const file = JSON.parse(JSON.stringify(appData(opens(), "1.0.0")));
    fs.rmSync(dir, { recursive: true, force: true });
    const other = opens();
    other.replaceAll(file, "antes-de-importar");
    assert.equal(Object.keys({ ...other.antigas.marksFrom(0), ...other.data.checks }).length, 400);
    assert.equal(pointsCSV(file).toString("utf8").trim().split("\r\n").length, 5, "o pontos.csv com os de sempre");
    // o backup de outra casa, de uma versão de antes: as marcações daqui não se misturam com as dele
    other.replaceAll({ app_name: "CronologIA", calendars: {}, app: {}, checks: { [key(-2)]: mark(-2) } }, "antes-de-importar");
    assert.deepEqual([Object.keys(other.antigas.marksFrom(0)).length, Object.keys(other.data.checks).length], [0, 1]);
  });
  it("a cópia que o app faz sozinho não as leva, e voltar a ela deixa as de agora; a de antes de zerar leva", () => {
    house();
    const s = opens();
    s.flush({ version: false });
    s.version("auto", false);
    const [auto] = versions("auto");
    assert.equal(auto.antigas, undefined);
    s.replaceAll(auto, "antes-de-restaurar");
    assert.equal(Object.keys(s.antigas.marksFrom(0)).length, 281);
    s.resetAll();
    assert.deepEqual([Object.keys(s.antigas.marksFrom(0)).length, s.logCount()], [0, 0]);
    const [before] = versions("antes-de-zerar");
    s.replaceAll(before, "antes-de-restaurar");
    assert.deepEqual([Object.keys(s.antigas.marksFrom(0)).length, s.logCount()], [281, 4]);
  });
  it("o evento que trocou de id leva as dele", () => {
    house();
    const s = opens();
    s.seguir(new Map([[`${REM}|lec`, { para: `${REM}|novo`, vezes: new Map() }]]));
    assert.ok(Object.keys(s.antigas.marksFrom(0)).every((k) => k.startsWith(`${REM}|novo|`)));
    const writes = mock.method(s.banco, "gravar");
    s.antigas.follow(new Map([["calendar.casa|outro", { para: "calendar.casa|x", vezes: new Map() }]]));
    assert.equal(writes.mock.callCount(), 0, "sem nada dele aqui, nada é gravado");
  });
  it("o que não é marcação nem linha fica de fora", () => {
    assert.deepEqual(cleanOld([1]), { desde: "", marcas: {}, extrato: {}, pontos: {} });
    assert.deepEqual(cleanOld({ desde: "ontem", marcas: { "2026-01": { a: mark(-1), b: 3 }, x: {} }, extrato: { "2026-01": [line(1, -1), "x"] }, pontos: { "2026-01": "x" } }), {
      desde: "",
      marcas: { "2026-01": { a: mark(-1) } },
      extrato: { "2026-01": [line(1, -1)] },
      pontos: {},
    });
  });
});

describe("o Extrato de muito antes", () => {
  it("o período antigo continua com as linhas, da mais nova para a mais velha", () => {
    house();
    const s = opens();
    assert.deepEqual(s.data.score.log.map((l) => l.id), [3, 4]);
    assert.deepEqual([s.logCount(), s.logPage(0, 10).map((l) => l.id), s.logPage(3, 1).map((l) => l.id)], [4, [4, 3, 2, 1], [2]]);
    assert.deepEqual([s.logCount(NOW - 600 * DAY, NOW - 450 * DAY), s.logPage(0, 10, NOW - 600 * DAY, NOW - 450 * DAY).map((l) => l.id)], [1, [2]]);
  });
  /** A casa só com estes pontos e estas linhas, aberta uma vez (o que é velho já foi guardado) e de novo. */
  const only = (score, checks = {}) => {
    house({ checks, score: { entries: [], log: [], log_seq: 0, ...score } });
    opens().flush({ version: false });
    return opens();
  };
  it("só as linhas que passam das 3.000, só um ponto velho ou só uma marcação velha: cada um fica guardado", () => {
    const many = Array.from({ length: 3002 }, (_, i) => ({ ...line(i + 1, -30), at: new Date(NOW - 30 * DAY + i * 60000).toISOString() }));
    const s = only({ log: many, log_seq: 3002 });
    assert.deepEqual([s.data.score.log.length, s.logCount(), s.logPage(4, 10).map((l) => l.id)], [3000, 3002, [3, 2, 1]]);
    const point = { key: "p0", at: iso(-500), who: "Beto", points: 2, title: "Louça", kind: "rotina" };
    const p = only({ entries: [point] });
    assert.deepEqual([p.data.score.entries, p.antigas.pointsFrom(NOW - 600 * DAY), p.antigas.pointsFrom(NOW - 450 * DAY)], [[], [point], []]);
    const m = only({}, { [key(-200)]: mark(-200) });
    assert.deepEqual([Object.keys(m.data.checks), m.antigas.marksFrom(0)], [[], { [key(-200)]: mark(-200) }]);
  });
  it("o mês de um ano atrás: a primeira e a última hora dele contam, as do mês seguinte não, e cada página continua a de antes", () => {
    const on = (id, ...when) => ({ ...line(id, -1), at: new Date(...when).toISOString() });
    const s = only({ log: [on(1, 2024, 11, 10, 9), on(2, 2025, 8, 30, 23, 59), on(3, 2025, 9, 1, 0, 0), on(4, 2025, 9, 31, 23, 59), on(5, 2025, 10, 1, 0, 0)], log_seq: 5 });
    const [from, to] = [new Date(2025, 9, 1).getTime(), new Date(2025, 10, 1).getTime()];
    assert.deepEqual([s.data.score.log.length, s.logCount(from, to), s.logPage(0, 10, from, to).map((l) => l.id)], [0, 2, [4, 3]]);
    assert.deepEqual([s.logPage(0, 1, from, to).map((l) => l.id), s.logPage(4, 1, from, to).map((l) => l.id), s.logPage(3, 1, from, to)], [[4], [3], []]);
    assert.equal(s.logCount(new Date(2024, 11, 1).getTime(), new Date(2025, 0, 1).getTime()), 1, "dezembro também");
  });
  it("os pontos do período de agora ficam, também num placar de dois anos", () => {
    house();
    const raw = JSON.parse(fs.readFileSync(path.join(dir, "cronologia.json"), "utf8"));
    raw.score.current = { key: toIsoDay(new Date(NOW - 700 * DAY)), start: toIsoDay(new Date(NOW - 700 * DAY)), end: "2027-12-01" };
    fs.writeFileSync(path.join(dir, "cronologia.json"), JSON.stringify(raw));
    assert.deepEqual(opens().data.score.entries.map((e) => e.key), ["p1", "p2", "p3"]);
  });
  it("gravar duas vezes o mesmo (o app fechou no meio) não repete", () => {
    house();
    const s = opens();
    s.antigas.keep({ marks: { [key(-400)]: mark(-400) }, log: [line(1, -900)], points: [] });
    assert.equal(s.logCount(), 4);
  });
});
