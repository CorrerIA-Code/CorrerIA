// A agenda e a lista de tarefas guardadas no site, com as regras das do Home Assistant.
import assert from "node:assert/strict";
import { test } from "node:test";
import { Agenda, comFuso, parede } from "../app/lib/calendar.js";
import { Lista } from "../app/lib/todo-list.js";

process.env.TZ = "America/Sao_Paulo";
const d = (t) => parede(t);
const nova = (...evs) => {
  const a = new Agenda();
  return [a, ...evs.map((e) => a.criar(e))];
};
const dias = (a, de = "2026-12-01", ate = "2027-03-01") => a.entre(d(de), d(ate)).map((e) => `${e.start.slice(0, 16)} ${e.summary}`);
const aula = { summary: "Aula", dtstart: "2026-12-07T19:00:00", dtend: "2026-12-07T20:00:00", rrule: "FREQ=WEEKLY;BYDAY=MO;COUNT=6" };

test("as datas: com fuso, sem fuso e o dia todo", () => {
  assert.equal(d("2026-12-28T22:00:00Z").toISOString(), "2026-12-28T19:00:00.000Z", "a hora da parede da casa");
  assert.equal(d("2026-12-28T19:00:00-03:00").toISOString(), "2026-12-28T19:00:00.000Z");
  assert.equal(d("2026-12-28 19:00").toISOString(), "2026-12-28T19:00:00.000Z");
  assert.equal(comFuso("2026-12-28T19:00:00"), "2026-12-28T19:00:00-03:00");
  assert.equal(comFuso("2026-12-28"), "2026-12-28");
  for (const x of ["", null, "amanhã", "2026-02-30", "2026-13-01T10:00:00", "2026-12-28T19:00:00-99:99"]) assert.equal(d(x), null, String(x));
});

test("um compromisso: criar, ler, mudar e apagar", () => {
  const [a, uid] = nova({ summary: "Dentista", dtstart: "2026-12-28T14:00:00", dtend: "2026-12-28T15:00:00-03:00", location: "Centro" });
  assert.deepEqual(a.entre(d("2026-12-28"), d("2026-12-29")), [{ start: "2026-12-28T14:00:00-03:00", end: "2026-12-28T15:00:00-03:00", summary: "Dentista", description: null, location: "Centro", uid, recurrence_id: null, rrule: null, all_day: false }]);
  assert.deepEqual([dias(a, "2026-12-28T15:00:00", "2026-12-29").length, dias(a, "2026-12-27", "2026-12-28T14:00:00").length], [0, 0], "o que só encosta no período não entra");
  a.mudar(uid, { summary: "Dentista da Ana", dtstart: "2026-12-29", dtend: "2026-12-30" });
  assert.deepEqual(a.entre(d("2026-12-01"), d("2026-12-31")).map((e) => [e.start, e.end, e.all_day, e.location]), [["2026-12-29", "2026-12-30", true, "Centro"]]);
  a.apagar(uid);
  assert.deepEqual(a.eventos, {});
  assert.throws(() => a.apagar(uid), { codigo: "not_found" });
  assert.throws(() => a.mudar("toString", {}), { codigo: "not_found" });
});

test("o que não vale é recusado", () => {
  const a = new Agenda(), certo = { summary: "X", dtstart: "2026-12-28T14:00:00", dtend: "2026-12-28T15:00:00" };
  for (const x of [{ summary: " " }, { dtstart: "ontem" }, { dtend: "2026-12-28" }, { dtend: "2026-12-28T13:00:00" }, { dtstart: "2026-12-28", dtend: "2026-12-28" }, { rrule: "FREQ=HOURLY" }]) assert.throws(() => a.criar({ ...certo, ...x }), { codigo: "invalid_format" }, JSON.stringify(x));
  assert.deepEqual(a.eventos, {});
});

test("só uma vez do que se repete: tirar e mudar", () => {
  const [a, uid] = nova(aula);
  const l = a.entre(d("2026-12-01"), d("2027-03-01"));
  assert.deepEqual([l.length, l[1].recurrence_id, l[1].rrule, new Set(l.map((e) => e.uid)).size], [6, "20261214T190000", aula.rrule, 1]);
  a.apagar(uid, "20261214T190000");
  a.mudar(uid, { summary: "Aula no parque", dtstart: "2026-12-22T09:00:00", dtend: "2026-12-22T10:00:00", rrule: "" }, "20261221T190000", false);
  assert.deepEqual(dias(a).slice(0, 3), ["2026-12-07T19:00 Aula", "2026-12-22T09:00 Aula no parque", "2026-12-28T19:00 Aula"]);
  const solta = a.entre(d("2026-12-22"), d("2026-12-23"))[0];
  assert.deepEqual([solta.recurrence_id, solta.rrule, solta.uid], ["20261221T190000", null, uid]);
  a.mudar(uid, { location: "Parque" }, "20261221T190000");
  assert.equal(a.entre(d("2026-12-22"), d("2026-12-23"))[0].summary, "Aula no parque", "mudar de novo guarda o que já tinha mudado");
  // a série vai para as 18:00: a vez tirada continua tirada, e a mudada, mudada
  a.mudar(uid, { ...aula, dtstart: "2026-12-07T18:00:00", dtend: "2026-12-07T19:00:00" });
  assert.deepEqual(dias(a).slice(0, 3), ["2026-12-07T18:00 Aula", "2026-12-22T09:00 Aula no parque", "2026-12-28T18:00 Aula"]);
  a.apagar(uid, "20261221T180000");
  assert.equal(dias(a).length, 4);
  for (const x of ["20261214", "abc", "20261214T190000x"]) assert.throws(() => a.apagar(uid, x), { codigo: "not_found" });
  a.mudar(uid, { rrule: "" });
  assert.deepEqual(dias(a), ["2026-12-07T18:00 Aula"], "sem a repetição, fica só a primeira");
  assert.throws(() => a.apagar(uid, "20261207T180000"), { codigo: "not_found" });
});

test("daquela vez em diante: apagar e mudar", () => {
  const [a, uid] = nova(aula);
  a.apagar(uid, "20261214T190000");
  a.apagar(uid, "20270104T190000");
  const outro = a.mudar(uid, { summary: "Aula nova", dtstart: "2026-12-28T20:00:00", dtend: "2026-12-28T21:00:00", rrule: aula.rrule }, "20261228T190000", true);
  assert.notEqual(outro, uid);
  assert.deepEqual(dias(a), ["2026-12-07T19:00 Aula", "2026-12-21T19:00 Aula", "2026-12-28T20:00 Aula nova", "2027-01-11T20:00 Aula nova"], "das 6 vezes, as 3 que faltavam, sem a que já estava tirada");
  a.apagar(outro, "20270111T200000", true);
  assert.equal(dias(a).length, 3);
  a.apagar(outro, "20261228T200000", true);
  assert.deepEqual(Object.keys(a.eventos), [uid], "da primeira em diante é tudo");
  assert.equal(a.mudar(uid, { summary: "Aula 2" }, "20261207T190000", true), uid);
  assert.deepEqual(dias(a), ["2026-12-07T19:00 Aula 2", "2026-12-21T19:00 Aula 2"]);
  a.apagar(uid, "20261207T190000");
  a.apagar(uid, "20261221T190000");
  assert.deepEqual(a.eventos, {}, "tirada a última vez, o compromisso acaba");
});

test("o que dura mais de um dia, e o próximo", () => {
  const [a, , viagem] = nova({ summary: "Banho", dtstart: "2026-01-05T08:00:00", dtend: "2026-01-05T09:00:00", rrule: "FREQ=DAILY" }, { summary: "Viagem", dtstart: "2026-12-26", dtend: "2026-12-30" });
  assert.deepEqual(dias(a, "2026-12-28T10:00:00", "2026-12-29T00:00:00"), ["2026-12-26 Viagem"]);
  assert.deepEqual([a.proximo(d("2026-12-20T08:30:00")).start, a.proximo(d("2026-12-20T09:00:00")).start], ["2026-12-20T08:00:00-03:00", "2026-12-21T08:00:00-03:00"]);
  assert.equal(a.proximo(d("2026-12-28T10:00:00")).uid, viagem);
  const [b, uid] = nova({ ...aula, rrule: "FREQ=WEEKLY;COUNT=3" });
  b.apagar(uid, "20261207T190000");
  b.mudar(uid, { summary: "Mudada" }, "20261214T190000");
  assert.equal(b.proximo(d("2026-12-01")).summary, "Mudada");
  assert.equal(b.proximo(d("2026-12-15")).summary, "Aula");
  assert.equal(b.proximo(d("2027-01-15")), null);
});

test("a lista de tarefas: pôr, mudar, mover e tirar", () => {
  const l = new Lista(), nomes = () => l.ler().map((x) => x.summary);
  const pao = l.por({ item: "Pão", due_date: "2026-12-28", description: "Integral" }), leite = l.por({ item: "Leite", due_datetime: "2026-12-28 19:00:00" }), ovo = l.por({ item: "Ovo" });
  assert.deepEqual(l.ler(), [
    { summary: "Pão", uid: pao, status: "needs_action", due: "2026-12-28", description: "Integral" },
    { summary: "Leite", uid: leite, status: "needs_action", due: "2026-12-28T19:00:00-03:00" },
    { summary: "Ovo", uid: ovo, status: "needs_action" },
  ]);
  l.mudar({ item: pao, status: "completed", due_date: null, description: null });
  l.mudar({ item: "Leite", rename: "Leite de aveia" });
  assert.deepEqual([l.abertos, l.ler(["completed"])], [2, [{ summary: "Pão", uid: pao, status: "completed" }]]);
  l.mover(ovo);
  l.mover(pao, ovo);
  l.mover(pao, pao);
  assert.deepEqual(nomes(), ["Ovo", "Pão", "Leite de aveia"]);
  for (const x of [{ item: "Sal" }, { item: ovo, rename: " " }, { item: ovo, status: "talvez" }, { item: ovo, due_date: "logo" }]) assert.throws(() => l.mudar(x), /./, JSON.stringify(x));
  assert.throws(() => l.por({}), { codigo: "invalid_format" });
  assert.throws(() => l.tirar(["Ovo", "Sal"]), { codigo: "not_found" });
  assert.throws(() => l.mover(ovo, "sal"), { codigo: "not_found" });
  assert.equal(l.itens.length, 3, "recusado, nada muda");
  l.tirarFeitos();
  l.tirar("Ovo");
  assert.deepEqual(nomes(), ["Leite de aveia"]);
});
