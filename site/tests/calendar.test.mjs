// A agenda e a lista de tarefas guardadas no site, com as regras das do Home Assistant.
import assert from "node:assert/strict";
import { test } from "node:test";
import { Calendar, withTimeZone, wall } from "../app/lib/calendar.js";
import { ItemList } from "../app/lib/todo-list.js";

process.env.TZ = "America/Sao_Paulo";
const d = (t) => wall(t);
const newOne = (...evs) => {
  const a = new Calendar();
  return [a, ...evs.map((e) => a.criar(e))];
};
const days = (a, src = "2026-12-01", until = "2027-03-01") => a.between(d(src), d(until)).map((e) => `${e.start.slice(0, 16)} ${e.summary}`);
const lesson = { summary: "Aula", dtstart: "2026-12-07T19:00:00", dtend: "2026-12-07T20:00:00", rrule: "FREQ=WEEKLY;BYDAY=MO;COUNT=6" };

test("as datas: com fuso, sem fuso e o dia todo", () => {
  assert.equal(d("2026-12-28T22:00:00Z").toISOString(), "2026-12-28T19:00:00.000Z", "a hora da parede da casa");
  assert.equal(d("2026-12-28T19:00:00-03:00").toISOString(), "2026-12-28T19:00:00.000Z");
  assert.equal(d("2026-12-28 19:00").toISOString(), "2026-12-28T19:00:00.000Z");
  assert.equal(withTimeZone("2026-12-28T19:00:00"), "2026-12-28T19:00:00-03:00");
  assert.equal(withTimeZone("2026-12-28"), "2026-12-28");
  for (const x of ["", null, "amanhã", "2026-02-30", "2026-13-01T10:00:00", "2026-12-28T19:00:00-99:99"]) assert.equal(d(x), null, String(x));
});

test("um compromisso: criar, ler, mudar e apagar", () => {
  const [a, uid] = newOne({ summary: "Dentista", dtstart: "2026-12-28T14:00:00", dtend: "2026-12-28T15:00:00-03:00", location: "Centro" });
  assert.deepEqual(a.between(d("2026-12-28"), d("2026-12-29")), [{ start: "2026-12-28T14:00:00-03:00", end: "2026-12-28T15:00:00-03:00", summary: "Dentista", description: null, location: "Centro", uid, recurrence_id: null, rrule: null, all_day: false }]);
  assert.deepEqual([days(a, "2026-12-28T15:00:00", "2026-12-29").length, days(a, "2026-12-27", "2026-12-28T14:00:00").length], [0, 0], "o que só encosta no período não entra");
  a.mudar(uid, { summary: "Dentista da Ana", dtstart: "2026-12-29", dtend: "2026-12-30" });
  assert.deepEqual(a.between(d("2026-12-01"), d("2026-12-31")).map((e) => [e.start, e.end, e.all_day, e.location]), [["2026-12-29", "2026-12-30", true, "Centro"]]);
  a.apagar(uid);
  assert.deepEqual(a.eventos, {});
  assert.throws(() => a.apagar(uid), { codigo: "not_found" });
  assert.throws(() => a.mudar("toString", {}), { codigo: "not_found" });
});

test("o que não vale é recusado", () => {
  const a = new Calendar(), correct = { summary: "X", dtstart: "2026-12-28T14:00:00", dtend: "2026-12-28T15:00:00" };
  for (const x of [{ summary: " " }, { dtstart: "ontem" }, { dtend: "2026-12-28" }, { dtend: "2026-12-28T13:00:00" }, { dtstart: "2026-12-28", dtend: "2026-12-28" }, { rrule: "FREQ=HOURLY" }]) assert.throws(() => a.criar({ ...correct, ...x }), { codigo: "invalid_format" }, JSON.stringify(x));
  assert.deepEqual(a.eventos, {});
});

test("só uma vez do que se repete: tirar e mudar", () => {
  const [a, uid] = newOne(lesson);
  const l = a.between(d("2026-12-01"), d("2027-03-01"));
  assert.deepEqual([l.length, l[1].recurrence_id, l[1].rrule, new Set(l.map((e) => e.uid)).size], [6, "20261214T190000", lesson.rrule, 1]);
  a.apagar(uid, "20261214T190000");
  a.mudar(uid, { summary: "Aula no parque", dtstart: "2026-12-22T09:00:00", dtend: "2026-12-22T10:00:00", rrule: "" }, "20261221T190000", false);
  assert.deepEqual(days(a).slice(0, 3), ["2026-12-07T19:00 Aula", "2026-12-22T09:00 Aula no parque", "2026-12-28T19:00 Aula"]);
  const release = a.between(d("2026-12-22"), d("2026-12-23"))[0];
  assert.deepEqual([release.recurrence_id, release.rrule, release.uid], ["20261221T190000", null, uid]);
  a.mudar(uid, { location: "Parque" }, "20261221T190000");
  assert.equal(a.between(d("2026-12-22"), d("2026-12-23"))[0].summary, "Aula no parque", "mudar de novo guarda o que já tinha mudado");
  // a série vai para as 18:00: a vez tirada continua tirada, e a mudada, mudada
  a.mudar(uid, { ...lesson, dtstart: "2026-12-07T18:00:00", dtend: "2026-12-07T19:00:00" });
  assert.deepEqual(days(a).slice(0, 3), ["2026-12-07T18:00 Aula", "2026-12-22T09:00 Aula no parque", "2026-12-28T18:00 Aula"]);
  a.apagar(uid, "20261221T180000");
  assert.equal(days(a).length, 4);
  for (const x of ["20261214", "abc", "20261214T190000x"]) assert.throws(() => a.apagar(uid, x), { codigo: "not_found" });
  a.mudar(uid, { rrule: "" });
  assert.deepEqual(days(a), ["2026-12-07T18:00 Aula"], "sem a repetição, fica só a primeira");
  assert.throws(() => a.apagar(uid, "20261207T180000"), { codigo: "not_found" });
});

test("daquela vez em diante: apagar e mudar", () => {
  const [a, uid] = newOne(lesson);
  a.apagar(uid, "20261214T190000");
  a.apagar(uid, "20270104T190000");
  const other = a.mudar(uid, { summary: "Aula nova", dtstart: "2026-12-28T20:00:00", dtend: "2026-12-28T21:00:00", rrule: lesson.rrule }, "20261228T190000", true);
  assert.notEqual(other, uid);
  assert.deepEqual(days(a), ["2026-12-07T19:00 Aula", "2026-12-21T19:00 Aula", "2026-12-28T20:00 Aula nova", "2027-01-11T20:00 Aula nova"], "das 6 vezes, as 3 que faltavam, sem a que já estava tirada");
  a.apagar(other, "20270111T200000", true);
  assert.equal(days(a).length, 3);
  a.apagar(other, "20261228T200000", true);
  assert.deepEqual(Object.keys(a.eventos), [uid], "da primeira em diante é tudo");
  assert.equal(a.mudar(uid, { summary: "Aula 2" }, "20261207T190000", true), uid);
  assert.deepEqual(days(a), ["2026-12-07T19:00 Aula 2", "2026-12-21T19:00 Aula 2"]);
  a.apagar(uid, "20261207T190000");
  a.apagar(uid, "20261221T190000");
  assert.deepEqual(a.eventos, {}, "tirada a última vez, o compromisso acaba");
});

test("daquela vez em diante, numa que já tinha sido mudada sozinha: ela leva o que se escreveu agora", () => {
  const swim = (day) => ({ summary: "Natação", dtstart: `${day}T20:00:00`, dtend: `${day}T21:00:00`, rrule: "FREQ=WEEKLY;BYDAY=MO;COUNT=6" });
  const alone = (day) => ({ summary: "Aula na sala 2", dtstart: `${day}T18:00:00`, dtend: `${day}T19:00:00` });
  const [a, uid] = newOne(lesson);
  a.mudar(uid, alone("2026-12-14"), "20261214T190000", false);
  a.mudar(uid, alone("2026-12-28"), "20261228T190000", false);
  a.mudar(uid, swim("2026-12-14"), "20261214T190000", true);
  assert.deepEqual(days(a, "2026-12-01", "2026-12-30"), ["2026-12-07T19:00 Aula", "2026-12-14T20:00 Natação", "2026-12-21T20:00 Natação", "2026-12-28T18:00 Aula na sala 2"], "a outra, mudada sozinha, continua dela");
  const [b, first] = newOne(lesson);
  b.mudar(first, alone("2026-12-07"), "20261207T190000", false);
  b.mudar(first, swim("2026-12-07"), "20261207T190000", true);
  assert.deepEqual(days(b, "2026-12-01", "2026-12-20"), ["2026-12-07T20:00 Natação", "2026-12-14T20:00 Natação"], "também na primeira da série");
});

test("o que dura mais de um dia, e o próximo", () => {
  const [a, , journey] = newOne({ summary: "Banho", dtstart: "2026-01-05T08:00:00", dtend: "2026-01-05T09:00:00", rrule: "FREQ=DAILY" }, { summary: "Viagem", dtstart: "2026-12-26", dtend: "2026-12-30" });
  assert.deepEqual(days(a, "2026-12-28T10:00:00", "2026-12-29T00:00:00"), ["2026-12-26 Viagem"]);
  assert.deepEqual([a.proximo(d("2026-12-20T08:30:00")).start, a.proximo(d("2026-12-20T09:00:00")).start], ["2026-12-20T08:00:00-03:00", "2026-12-21T08:00:00-03:00"]);
  assert.equal(a.proximo(d("2026-12-28T10:00:00")).uid, journey);
  const [b, uid] = newOne({ ...lesson, rrule: "FREQ=WEEKLY;COUNT=3" });
  b.apagar(uid, "20261207T190000");
  b.mudar(uid, { summary: "Mudada" }, "20261214T190000");
  assert.equal(b.proximo(d("2026-12-01")).summary, "Mudada");
  assert.equal(b.proximo(d("2026-12-15")).summary, "Aula");
  assert.equal(b.proximo(d("2027-01-15")), null);
});

test("a lista de tarefas: pôr, mudar, mover e tirar", () => {
  const l = new ItemList(), names = () => l.ler().map((x) => x.summary);
  const bread = l.por({ item: "Pão", due_date: "2026-12-28", description: "Integral" }), milk = l.por({ item: "Leite", due_datetime: "2026-12-28 19:00:00" }), egg = l.por({ item: "Ovo" });
  assert.deepEqual(l.ler(), [
    { summary: "Pão", uid: bread, status: "needs_action", due: "2026-12-28", description: "Integral" },
    { summary: "Leite", uid: milk, status: "needs_action", due: "2026-12-28T19:00:00-03:00" },
    { summary: "Ovo", uid: egg, status: "needs_action" },
  ]);
  l.mudar({ item: bread, status: "completed", due_date: null, description: null });
  l.mudar({ item: "Leite", rename: "Leite de aveia" });
  assert.deepEqual([l.abertos, l.ler(["completed"])], [2, [{ summary: "Pão", uid: bread, status: "completed" }]]);
  l.mover(egg);
  l.mover(bread, egg);
  l.mover(bread, bread);
  assert.deepEqual(names(), ["Ovo", "Pão", "Leite de aveia"]);
  for (const x of [{ item: "Sal" }, { item: egg, rename: " " }, { item: egg, status: "talvez" }, { item: egg, due_date: "logo" }]) assert.throws(() => l.mudar(x), /./, JSON.stringify(x));
  assert.throws(() => l.por({}), { codigo: "invalid_format" });
  assert.throws(() => l.tirar(["Ovo", "Sal"]), { codigo: "not_found" });
  assert.throws(() => l.mover(egg, "sal"), { codigo: "not_found" });
  assert.equal(l.itens.length, 3, "recusado, nada muda");
  l.tirarFeitos();
  l.tirar("Ovo");
  assert.deepEqual(names(), ["Leite de aveia"]);
});
