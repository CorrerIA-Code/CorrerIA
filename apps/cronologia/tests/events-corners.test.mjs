// Os cantos de um evento e do .ics: o que falta nele, a série com só um dia tirado ou só um mudado, o fuso com o horário de verão de um ano atrás e a hora
// da casa no arquivo.
import "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { cleanEvent, cleanExceptions, normalizeApiEvent, icsTimezone, toICS } from "../rootfs/app/helpers/events.js";

const EV = { summary: "Dentista", start: "2026-12-02T09:00:00-03:00", end: "2026-12-02T10:00:00-03:00" };

describe("um evento", () => {
  it("sem o título, o começo ou o fim, não serve", () => {
    assert.deepEqual(cleanEvent(EV), EV);
    for (const k of ["summary", "start", "end"]) assert.throws(() => cleanEvent({ ...EV, [k]: "" }), { code: "invalid_format" }, k);
  });
  it("a série com só um dia tirado, ou só um mudado, leva o que tem", () => {
    const changed = { de: "2026-12-04", ...EV };
    assert.deepEqual(cleanExceptions({ fora: ["2026-12-03"] }), { fora: ["2026-12-03"], mudadas: [] });
    assert.deepEqual(cleanExceptions({ mudadas: [changed] }), { fora: [], mudadas: [changed] });
    assert.equal(cleanExceptions({ fora: [], mudadas: [] }), null);
  });
  it("com a hora não é o dia todo, mesmo que o calendário mande o dia junto", () => {
    const of = (start) => normalizeApiEvent({ start, end: start, summary: "x" }).all_day;
    assert.deepEqual([of({ date: "2026-12-02" }), of({ dateTime: EV.start }), of({ date: "2026-12-02", dateTime: EV.start }), of("2026-12-02"), of(EV.start)], [true, false, false, true, false]);
  });
});

describe("o .ics", () => {
  it("o horário de verão de um ano atrás também vai", () => {
    const [starts, ends] = [Date.UTC(2026, 2, 8, 7), Date.UTC(2026, 10, 1, 6)]; // Nova York, 2026
    const now = Date.UTC(2026, 11, 2);
    const zone = icsTimezone("America/New_York", (ms) => (ms >= starts && ms < ends ? 240 : 300), now);
    assert.equal(zone.filter((l) => l.startsWith("BEGIN:DAYLIGHT")).length, 1);
    assert.ok(zone.includes("DTSTART:20260308T020000") && zone.includes("DTSTART:20261101T020000"), zone.join("\n"));
  });
  it("o que se repete vai na hora da casa, com o nome do fuso dela", () => {
    const text = toICS([{ entity_id: "calendar.casa", name: "Casa", events: [{ uid: "u1", ...EV, rrule: "FREQ=DAILY" }] }]);
    assert.match(text, /DTSTART;TZID=America\/Sao_Paulo:20261202T090000/);
  });
});
