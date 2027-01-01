// services/away-plan.js: o que deve existir com as férias, sem calendário nenhum. O resto (o calendário que falha) está no awaycal e no away-storm.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { at, isoLocal } from "./helpers.mjs";
import { compare, dayWanted, daysOut, eventOn, isAlike, isTwin, isWhole, lastOf, stretches, FOREVER } from "../rootfs/app/services/away-plan.js";

const TODAY = "2026-11-08"; // domingo
const daily = { summary: "Lavar a louça", description: "#rotina", location: "", start: "2026-11-01", end: "2026-11-02", rrule: "FREQ=DAILY" };
const weekly = { ...daily, start: isoLocal(at(2026, 11, 2, 19)), end: isoLocal(at(2026, 11, 2, 19, 30)), rrule: "FREQ=WEEKLY;BYDAY=MO,TH" };
const away = (from, to) => ({ from: `2026-11-${from}`, to: `2026-11-${to}` });
const day = (d) => `2026-11-${d}`;

describe("away-plan: o dia de um evento só", () => {
  const start = { dia: day("09"), volta: "" };
  it("dentro das férias vai para a volta; fora delas, e no passado, fica", () => {
    assert.deepEqual(dayWanted(start, away("08", "11"), TODAY), { dia: day("09"), volta: day("12") });
    assert.deepEqual(dayWanted(start, away("10", "11"), TODAY), start);
    assert.deepEqual(dayWanted(start, null, TODAY), start);
    assert.deepEqual(dayWanted({ dia: day("07"), volta: "" }, away("05", "11"), TODAY), { dia: day("07"), volta: "" }, "o de antes de hoje não muda");
    assert.deepEqual(dayWanted({ dia: day("07"), volta: day("12") }, away("05", "13"), TODAY), { dia: day("07"), volta: day("14") }, "já tinha ido: segue as férias");
  });
  it("canceladas, volta ao dia dele, ou a hoje se ele passou, e não muda mais com os dias; terminadas, o dia dele é o da volta", () => {
    const out = dayWanted(start, away("08", "11"), TODAY);
    assert.deepEqual(dayWanted(out, null, TODAY), { dia: day("09"), volta: "" });
    const late = dayWanted(out, null, day("10"));
    assert.deepEqual(late, { dia: day("10"), volta: "" });
    assert.deepEqual(dayWanted(late, null, day("14")), late);
    assert.deepEqual(dayWanted(out, away("08", "11"), day("12")), { dia: day("12"), volta: "" });
    assert.deepEqual(dayWanted(out, away("08", "11"), day("15")), { dia: day("12"), volta: "" }, "mesmo visto dias depois");
    assert.deepEqual(dayWanted(out, away("12", "14"), day("12")), { dia: day("12"), volta: day("15") }, "e outras férias o levam de novo");
  });
});

describe("away-plan: os trechos de uma série", () => {
  it("sem férias, um só; com férias, até a véspera e desde a primeira vez depois da volta; em férias, só o de depois", () => {
    assert.deepEqual(stretches(daily, null, TODAY), [{ de: TODAY, ate: FOREVER }]);
    assert.deepEqual(stretches(daily, away("10", "12"), TODAY), [{ de: TODAY, ate: day("09") }, { de: day("13"), ate: FOREVER }]);
    assert.deepEqual(stretches(daily, away("05", "12"), TODAY), [{ de: day("13"), ate: FOREVER }]);
    assert.deepEqual(stretches(weekly, away("10", "17"), TODAY), [{ de: day("09"), ate: day("09") }, { de: day("19"), ate: FOREVER }]);
    assert.deepEqual(stretches(weekly, away("10", "11"), TODAY), [{ de: day("09"), ate: FOREVER }], "nenhum dia dela nas férias: nada muda");
  });
  it("a que termina: nas férias até o fim, nada volta; o dia que a pessoa tirou não começa um trecho", () => {
    const ends = { ...daily, rrule: "FREQ=DAILY;UNTIL=20261110" };
    assert.deepEqual(stretches(ends, away("09", "12"), TODAY), [{ de: TODAY, ate: TODAY }]);
    assert.deepEqual(daysOut(ends, away("09", "12"), TODAY), [day("09"), day("10")]);
    assert.deepEqual(stretches({ ...daily, fora: [day("13")] }, away("08", "12"), TODAY), [{ de: day("14"), ate: FOREVER }]);
  });

  const check = (pieces, vacation, today = TODAY) => {
    const { missing, surplus } = compare(daily, pieces, stretches(daily, vacation, today), today);
    return { missing, surplus: surplus.map(({ piece, from }) => [piece.uid, from]) };
  };
  const first = { uid: "a", de: "2026-11-01" };
  it("marcar: falta a de depois e sobra a de antes desde o primeiro dia; com a de depois lá, só sobra", () => {
    assert.deepEqual(check([first], away("10", "12")), { missing: { de: day("13"), ate: FOREVER }, surplus: [["a", day("10")]] });
    assert.deepEqual(check([first, { uid: "b", de: day("13") }], away("10", "12")), { missing: null, surplus: [["a", day("10")]] });
    assert.deepEqual(check([{ ...first, corte: day("10") }, { uid: "b", de: day("13") }], away("10", "12")), { missing: null, surplus: [] });
  });
  it("esticar, adiantar e cancelar: o que se mandou tirar não conta, mesmo que o calendário ainda o mostre", () => {
    const pieces = [{ ...first, corte: day("10") }, { uid: "b", de: day("13") }];
    assert.deepEqual(check(pieces, away("10", "14")), { missing: { de: day("15"), ate: FOREVER }, surplus: [["b", day("13")]] });
    assert.deepEqual(check(pieces, null), { missing: { de: day("10"), ate: FOREVER }, surplus: [["b", day("13")]] });
    assert.deepEqual(check(pieces, away("08", "09")), { missing: { de: day("10"), ate: FOREVER }, surplus: [["a", TODAY], ["b", day("13")]] });
    assert.deepEqual(check([...pieces, { uid: "c", de: day("10") }], null), { missing: null, surplus: [["b", day("13")]] });
  });
  it("adiar com a de antes já cortada: os dias que voltam são um trecho que acaba na véspera", () => {
    const { missing } = check([{ ...first, corte: day("10") }, { uid: "b", de: day("13") }], away("12", "14"));
    assert.deepEqual(missing, { de: day("10"), ate: day("11") });
    const ev = eventOn(daily, daily, missing.de, missing.ate);
    assert.deepEqual([ev.start, ev.end, ev.rrule, lastOf(ev)], [day("10"), day("11"), "FREQ=DAILY;UNTIL=20261111", day("11")]);
  });
  it("o evento de um trecho: como está agora, na hora dele; o fim que a série já tinha continua", () => {
    const now = { ...weekly, summary: "Lavar tudo", start: isoLocal(at(2026, 11, 2, 20)), end: isoLocal(at(2026, 11, 2, 21)) };
    const ev = eventOn(weekly, now, day("12"));
    assert.deepEqual([ev.summary, ev.start, ev.end, ev.rrule, "location" in ev], ["Lavar tudo", isoLocal(at(2026, 11, 12, 20)), isoLocal(at(2026, 11, 12, 21)), weekly.rrule, false]);
    assert.equal(lastOf(eventOn(weekly, weekly, day("09"), day("15"))), day("12"));
    assert.equal(eventOn({ ...daily, rrule: "FREQ=DAILY;UNTIL=20261110" }, daily, day("09")).rrule, "FREQ=DAILY;UNTIL=20261110");
    assert.equal(lastOf(weekly), FOREVER);
  });
  it("a série sai inteira quando nada dela fica antes do corte", () => {
    assert.equal(isWhole(daily, { de: day("13"), corte: day("13") }), true);
    assert.equal(isWhole(daily, { de: day("13"), corte: day("15") }), false);
    assert.equal(isWhole(weekly, { de: day("10"), corte: day("12") }), true, "nenhuma vez dela entre os dois dias");
  });
});

describe("away-plan: qual evento é o que se pediu", () => {
  it("igual em tudo, menos nas linhas e nos espaços, que alguns calendários mudam", () => {
    const back = { ...daily, description: "#rotina\r\n\r\nPontos: 10 \r\n" };
    assert.equal(isTwin({ ...daily, description: "#rotina\nPontos: 10" }, back), true);
    assert.equal(isTwin(daily, { ...daily, location: "Cozinha" }), false);
    assert.equal(isTwin(daily, { ...daily, end: "2026-11-03" }), false);
  });
  it("parecido é o mesmo nome, na mesma hora e nos mesmos dias", () => {
    assert.equal(isAlike({ ...daily, description: "#rotina\nDa praia" }, daily), true);
    assert.equal(isAlike({ ...daily, rrule: "FREQ=WEEKLY" }, daily), false);
    assert.equal(isAlike({ ...daily, rrule: "" }, daily), false);
    assert.equal(isAlike({ ...daily, start: day("02") }, daily), false);
  });
});
