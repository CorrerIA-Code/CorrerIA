// Os cantos da repetição: o dia da semana de um mês do ano, a primeira das que a regra escolhe, os dias e os meses escritos fora de ordem, o fim do mês
// da regra de todo ano, e as chaves que seguem o evento que trocou de uid. Os dias são os do calendário de parede.
import { at, isoLocal } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { seriesDays, onRightDay, endDay } from "../rootfs/app/helpers/recurrence.js";
import { seriesOf, ownerOf, timesOf, dataFollows } from "../rootfs/app/data/series.js";

describe("os dias de uma regra", () => {
  it("o segundo domingo de maio, todo ano; sem o mês, ou de outro jeito, o app não sabe contar", () => {
    assert.deepEqual(seriesDays("2026-05-10", "FREQ=YEARLY;BYMONTH=5;BYDAY=2SU;COUNT=3"), ["2026-05-10", "2027-05-09", "2028-05-14"]);
    assert.equal(seriesDays("2026-05-10", "FREQ=YEARLY;BYDAY=2SU"), null);
    assert.equal(seriesDays("2026-05-10", "FREQ=DAILY;BYMONTH=5;BYDAY=2SU"), null);
  });
  it("o primeiro dia útil de cada mês, e o segundo", () => {
    // 01/11/2026 é domingo; 01/01/2027, sexta
    const rule = (n) => `FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=${n};COUNT=3`;
    assert.deepEqual(seriesDays("2026-11-02", rule(1)), ["2026-11-02", "2026-12-01", "2027-01-01"]);
    assert.deepEqual(seriesDays("2026-11-03", rule(2)), ["2026-11-03", "2026-12-02", "2027-01-04"]);
  });
  it("os dias e os meses fora de ordem na regra vêm na ordem do calendário, e o número de vezes conta por ela", () => {
    assert.deepEqual(seriesDays("2026-11-05", "FREQ=MONTHLY;BYMONTHDAY=20,5;COUNT=3"), ["2026-11-05", "2026-11-20", "2026-12-05"]);
    assert.deepEqual(seriesDays("2026-03-10", "FREQ=YEARLY;BYMONTH=10,3;COUNT=3"), ["2026-03-10", "2026-10-10", "2027-03-10"]);
  });
  it("todo ano só muda de regra em 29 de fevereiro", () => {
    for (const day of ["2027-01-29", "2027-02-10", "2027-03-31"]) assert.equal(onRightDay("FREQ=YEARLY", day), "FREQ=YEARLY", day);
    assert.equal(onRightDay("FREQ=YEARLY", "2028-02-29"), "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=28,29;BYSETPOS=-1");
  });
  it("a regra do dia 28 não é a do fim do mês", () => {
    assert.equal(endDay("FREQ=MONTHLY;BYMONTHDAY=28;BYSETPOS=-1"), 0);
    assert.equal(endDay("FREQ=MONTHLY;BYMONTHDAY=28,29;BYSETPOS=-1"), 29);
  });
});

describe("as séries de um calendário", () => {
  it("duas regras com o mesmo uid são duas séries, cada uma com os dias dela", () => {
    const ev = (day, hour, rrule) => ({ uid: "u1", summary: "Academia", start: isoLocal(at(2026, 11, day, hour)), end: isoLocal(at(2026, 11, day, hour + 1)), rrule });
    const [until, after] = ["FREQ=DAILY;UNTIL=20261103T235959", "FREQ=DAILY"];
    const out = seriesOf([ev(2, 7, until), ev(3, 7, until), ev(4, 19, after), ev(5, 19, after)]);
    assert.deepEqual(out.map((s) => [s.start.slice(8, 13), s.rrule, s.fora]), [["02T07", until, undefined], ["04T19", after, undefined]]);
  });
  it("sem uid, a vez é achada pelo nome", () => {
    const e = { summary: "Dentista", start: "2026-11-02T09:00:00-03:00" };
    assert.equal(ownerOf(e), "Dentista");
    assert.deepEqual([...timesOf([e, { ...e, summary: "Médico" }], "Dentista")], [["2026-11-02", e.start]]);
  });
});

describe("o que o app guarda segue o evento que trocou de uid", () => {
  const CAL = "calendar.casa";
  const swaps = (times = []) => new Map([[`${CAL}|velho`, { para: `${CAL}|novo`, vezes: new Map(times) }]]);
  const data = (more) => ({ score: { entries: [], log: [] }, ...more });

  it("o que as Férias anotaram que já havia no calendário não se perde", () => {
    const d = data({ away_cal: { Ana: [{ cal: CAL, uid: "velho", pedidos: [{ havia: ["velho", "outro"] }, {}] }] } });
    dataFollows(d, swaps());
    assert.deepEqual(d.away_cal.Ana[0], { cal: CAL, uid: "novo", pedidos: [{ havia: ["novo", "outro"] }, { havia: [] }] });
  });
  it("o aviso da dose que mudou de hora guarda quando o de antes saiu", () => {
    const was = `${CAL}|velho|2026-11-02T08:00:00-03:00`;
    const now = `${CAL}|novo|2026-11-02T10:00:00-03:00`;
    const sent = (v) => dataFollows(data({ sent: { [was]: v } }), swaps([["2026-11-02", now]])).sent[now];
    assert.deepEqual(sent({ targets: ["mobile_app_ana"], on: "2026-11-02T11:00:00.000Z" }), { targets: ["mobile_app_ana"], era: [was], mudou: "2026-11-02T11:00:00.000Z" });
    assert.equal(sent({ targets: [], late: "2026-11-02T11:30:00.000Z" }).mudou, "2026-11-02T11:30:00.000Z");
  });
});
