// Os cantos das Mais puladas e das Esquecidas: o primeiro e o último dia da janela de 90, o que não conta (férias e feriado), as duas rotinas do mesmo
// nome e os limites de 80% e de 2 vezes. Com o relógio parado num domingo. Contado à mão; rotinas e pessoas inventadas.
import { at, addDaysYmd } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { forgottenRoutines, daysOf } from "../rootfs/app/services/forgotten.js";
import { occurrenceKey, buildDescription } from "../rootfs/app/services/kinds.js";

const TODAY = "2026-12-13";
const NOW = at(2026, 12, 13, 10).getTime();
const CAL = "calendar.casa";
const day = (n) => addDaysYmd(TODAY, n);
const descr = (k = {}) => buildDescription({ kind: "rotina", who: "Ana", ...k });
const one = (summary, n, { uid = `u-${summary}`, rrule = "FREQ=DAILY", k } = {}) => ({ cal: CAL, raw: { uid, summary, start: day(n), end: day(n + 1), rrule, ...(rrule ? { recurrence_id: day(n).replaceAll("-", "") } : {}), description: descr(k) } });
/** A série de n em n dias, de `from` a `to` dias de hoje. */
const series = (summary, from, to, step = 1, more) => Array.from({ length: Math.floor((to - from) / step) + 1 }, (_, i) => one(summary, from + i * step, more));
/** A que volta depois de feita: um evento só, no dia n. */
const back = (summary, n, k, uid) => one(summary, n, { uid, rrule: null, k: { after: { n: 1, unit: "semanas" }, ...k } });
const keyAt = (occs, n) => occurrenceKey(CAL, occs.find((o) => o.raw.start === day(n)).raw);
const done = (n, more) => ({ at: at(2026, 12, 13 + n, 12).toISOString(), by: "Beto", kind: "rotina", ...more });
const skip = (n, more) => done(n, { skipped: true, ...more });
const marks = (occs, ns, mark) => Object.fromEntries(ns.map((n) => [keyAt(occs, n), mark(n)]));
const range = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => a + i);
const calc = (occurrences, checks = {}, more) => forgottenRoutines({ occurrences, checks, now: NOW, ...more });

describe("de quantos em quantos dias", () => {
  it("a que volta 1 dia, 1 semana ou 1 mês depois de feita também tem uma frequência", () => {
    assert.deepEqual(["dias", "semanas", "meses"].map((unit) => daysOf({ after: { n: 1, unit } })), [1, 7, 30]);
  });
});

describe("os limites", () => {
  it("2 vezes a frequência sem fazer já é esquecida; um dia antes, não", () => {
    // a que volta 1 semana depois de feita: feita há 14 dias, e há 13
    const of = (n) => calc([back("Regar", n + 7, { history: [day(n)] })]).esquecidas.map((x) => [x.nome, x.razao, x.dias]);
    assert.deepEqual(of(-14), [["Regar", 2, 14]]);
    assert.deepEqual(of(-13), []);
  });
  it("80% das vezes já é das mais puladas; 79,6%, não", () => {
    const occs = series("Louça", -60, 1);
    // 40 puladas de 50 (80%), e 39 de 49 (79,59%)
    const of = (jumps) => calc(occs, { ...marks(occs, range(-50, -51 + jumps), skip), ...marks(occs, range(-10, -1), done) }).puladas.map((x) => [x.puladas, x.vezes, x.taxa]);
    assert.deepEqual(of(40), [[40, 50, 80]]);
    assert.deepEqual(of(39), []);
  });
  it("a janela tem 90 dias com o de hoje: o primeiro conta, e o de antes, não", () => {
    const occs = series("Louça", -100, 1);
    const skipped = (ns) => calc(occs, marks(occs, ns, skip)).puladas.map((x) => x.puladas);
    assert.deepEqual([skipped([-89, -5]), skipped([-90, -5])], [[2], []]);
    // 8 puladas e 2 feitas: 80%; com a do dia de antes da janela, 8 de 9
    const rate = (n) => calc(occs, { ...marks(occs, range(-20, -13), skip), ...marks(occs, [n, -3], done) }).puladas.map((x) => x.taxa);
    assert.deepEqual([rate(-89), rate(-90)], [[80], [88]]);
  });
  it("a feita hoje entra na conta de quantas vezes foi feita", () => {
    const occs = series("Louça", -20, 1);
    const [x] = calc(occs, { ...marks(occs, range(-9, -2), skip), ...marks(occs, [0], done) }).puladas;
    assert.deepEqual([x.feitas, x.vezes, x.feita], [1, 9, TODAY]);
  });
  it("as de mesma conta vão pela ordem do nome", () => {
    const names = ["Varrer", "Aspirar", "Louça"];
    const all = names.map((n) => series(n, -20, 1));
    const checks = Object.assign({}, ...all.map((occs) => marks(occs, [-3, -2], skip)));
    assert.deepEqual(calc(all.flat(), checks).puladas.map((x) => x.nome), ["Aspirar", "Louça", "Varrer"]);
  });
});

describe("os dias que não contam", () => {
  it("a vez das férias, pulada depois delas, não conta como pulada", () => {
    const occs = series("Louça", -30, 1);
    const away = { from: day(-12), to: day(-8) };
    // a marca foi feita na volta, no dia -7
    const late = Object.fromEntries([-9, -8].map((n) => [keyAt(occs, n), skip(-7)]));
    assert.deepEqual(calc(occs, late, { away }).puladas, []);
    assert.deepEqual(calc(occs, late).puladas.map((x) => x.puladas), [2], "sem as férias, contaria");
  });
  it("na que volta depois de feita, só contam as feitas dentro da janela e fora das férias, com a de hoje", () => {
    const skips = (o) => Object.fromEntries([-40, -30, -20, -10].map((n) => [`${CAL}|${o.raw.uid}|${n}`, skip(n, { moved: { cal: CAL, uid: o.raw.uid, start: day(n), day: day(n) } })]));
    const rate = (history, away) => {
      const o = back("Regar", 3, { history });
      return calc([o], skips(o), { away }).puladas.map((x) => [x.puladas, x.vezes, x.feita]);
    };
    assert.deepEqual(rate([TODAY]), [[4, 5, TODAY]]);
    assert.deepEqual(rate([day(-60), day(-50)]), [], "4 de 6");
    assert.deepEqual(rate([day(-89)]), [[4, 5, day(-89)]], "o primeiro dia da janela conta");
    assert.deepEqual(rate([day(-60), day(-90), day(-95)]), [[4, 5, day(-60)]], "as de antes dela, não");
    assert.deepEqual(rate([day(-60), day(-50)], { from: day(-52), to: day(-48) }), [[4, 5, day(-50)]], "nem a das férias");
  });
  it("uma pulada sem dizer de onde o evento saiu não derruba a lista", () => {
    const o = back("Regar", 3, {});
    const checks = { [`${CAL}|${o.raw.uid}|a`]: skip(-5), [`${CAL}|${o.raw.uid}|b`]: skip(-2) };
    assert.deepEqual(calc([o], checks).puladas.map((x) => x.puladas), [2]);
  });
});

describe("duas rotinas do mesmo nome, da mesma pessoa", () => {
  const counted = (a, b) => calc([...a, ...b], marks(a, [-7, -14], skip)).puladas.map((x) => x.puladas);
  it("a da manhã e a da noite são duas", () => {
    const of = (period) => series("Cachorro", -21, 7, 7, { uid: `u-${period}`, rrule: "FREQ=WEEKLY", k: { period } });
    const [a, b] = [of("manha"), of("noite")];
    const { puladas, esquecidas } = calc([...a, ...b], { ...marks(a, [-7, -14], skip), ...marks(b, [-7, -14], done) });
    assert.deepEqual([puladas.map((x) => [x.uid, x.taxa]), esquecidas.map((x) => x.uid)], [[["u-manha", 100]], ["u-manha"]]);
  });
  it("a de segunda e a de quinta, com regras diferentes, também", () => {
    const of = (uid, from, BYDAY) => series("Lixo", from, from + 28, 7, { uid, rrule: `FREQ=WEEKLY;BYDAY=${BYDAY}` });
    assert.deepEqual(counted(of("u-dom", -21, "SU"), of("u-seg", -20, "MO")), [2]);
    const [a, b] = [of("u-dom", -21, "SU"), of("u-seg", -20, "MO")];
    const all = calc([...a, ...b], { ...marks(a, [-7, -14], skip), ...marks(b, [-6, -13], done) });
    assert.deepEqual(all.puladas.map((x) => [x.uid, x.taxa]), [["u-dom", 100]]);
  });
  it("e as duas que voltam depois de feitas, cada uma pelo evento dela", () => {
    const [a, b] = [back("Regar", -20, { history: [day(-27)] }, "u-a"), back("Regar", 5, { history: [day(-2)] }, "u-b")];
    assert.deepEqual(calc([a, b]).esquecidas.map((x) => [x.uid, x.dias]), [["u-a", 27]]);
  });
});
