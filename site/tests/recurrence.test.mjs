// As repetições de um compromisso. O recurrence.js foi conferido também com 10 mil regras sorteadas, contra um segundo programa que olha dia por dia.
import assert from "node:assert/strict";
import { test } from "node:test";
import { readRule, times } from "../app/lib/recurrence.js";

const days = (start, ruleDef, end = "2100-01-01T00:00:00", n = 50) => {
  const l = [];
  for (const d of times(new Date(`${start}Z`), ruleDef, Date.parse(`${end}Z`))) if (l.push(d.toISOString().slice(0, 16)) >= n) break;
  return l;
};
const so = (l) => l.map((x) => x.slice(0, 10));

test("as repetições do dia a dia", () => {
  assert.deepEqual(days("2026-12-28T19:00:00", "FREQ=WEEKLY;BYDAY=MO,FR;COUNT=4"), ["2026-12-28T19:00", "2027-01-01T19:00", "2027-01-04T19:00", "2027-01-08T19:00"]);
  assert.deepEqual(so(days("2026-12-28T08:00:00", "RRULE:FREQ=DAILY;INTERVAL=3", "2027-01-06T00:00:00")), ["2026-12-28", "2026-12-31", "2027-01-03"]);
  assert.deepEqual(so(days("2026-12-30T08:00:00", "FREQ=WEEKLY;INTERVAL=2;COUNT=3")), ["2026-12-30", "2027-01-13", "2027-01-27"]);
  assert.deepEqual(so(days("2027-01-29T08:00:00", "FREQ=MONTHLY;BYDAY=-1FR;COUNT=3")), ["2027-01-29", "2027-02-26", "2027-03-26"], "a última sexta do mês");
  assert.deepEqual(so(days("2027-01-01T08:00:00", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=5;COUNT=3")), ["2027-01-07", "2027-02-05", "2027-03-05"], "o quinto dia útil");
  assert.deepEqual(so(days("2026-05-10T00:00:00", "FREQ=YEARLY;BYMONTH=5;BYDAY=2SU;COUNT=3")), ["2026-05-10", "2027-05-09", "2028-05-14"], "o dia das mães");
  assert.deepEqual(so(days("2026-01-31T08:00:00", "FREQ=MONTHLY;BYMONTHDAY=-1;COUNT=3")), ["2026-01-31", "2026-02-28", "2026-03-31"], "o último dia do mês");
});

test("um dia que não existe no mês é pulado", () => {
  assert.deepEqual(so(days("2026-01-31T08:00:00", "FREQ=MONTHLY;COUNT=3")), ["2026-01-31", "2026-03-31", "2026-05-31"]);
  assert.deepEqual(so(days("2024-02-29T08:00:00", "FREQ=YEARLY;COUNT=2")), ["2024-02-29", "2028-02-29"]);
  assert.deepEqual(days("2026-01-01T08:00:00", "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=30"), [], "e o que nunca existe acaba");
});

test("o fim: a data, a data com hora e a hora de Greenwich", () => {
  assert.equal(days("2026-12-28T19:00:00", "FREQ=DAILY;UNTIL=20261230").length, 3, "o dia inteiro do fim conta");
  assert.equal(days("2026-12-28T19:00:00", "FREQ=DAILY;UNTIL=20261230T185959").length, 2);
  const end = new Date(2026, 11, 30, 19, 0, 0).toISOString().replace(/[-:]|\.000/g, ""); // às 19:00 da casa
  assert.equal(days("2026-12-28T19:00:00", `FREQ=DAILY;UNTIL=${end}`).length, 3);
  assert.equal(days("2026-12-28T19:00:00", "FREQ=DAILY", "2026-12-29T19:00:00").length, 2, "o fim pedido por quem pergunta");
});

test("o que não é uma repetição", () => {
  for (const x of ["", null, "FREQ=HOURLY", "FREQ=WEEKLY;BYDAY=XX", "FREQ=DAILY;UNTIL=amanhã"]) assert.equal(readRule(x), null, String(x));
  assert.deepEqual(days("2026-12-28T19:00:00", "qualquer coisa"), []);
});
