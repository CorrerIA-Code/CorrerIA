// The .ics export of the server (helpers/events.js) and the .ics reader of the import
// screen (frontend/src/screens/calendar/ics.js), each on its own and one through the other.
import { at } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { toHAEvent, normalizeApiEvent, toICS, icsTimezone, cleanEvent, cleanExceptions } from "../rootfs/app/helpers/events.js";
import { parseICS } from "../frontend/src/screens/calendar/ics.js";

const ics = (...lines) => ["BEGIN:VCALENDAR", "VERSION:2.0", ...lines, "END:VCALENDAR", ""].join("\r\n");
const vevent = (...lines) => ["BEGIN:VEVENT", ...lines, "END:VEVENT"];

describe("lib/events: toHAEvent / normalizeApiEvent", () => {
  it("toHAEvent writes dtstart/dtend and keeps the rest", () => {
    assert.deepEqual(toHAEvent({ start: "2026-11-02", end: "2026-11-03", summary: "x", rrule: "FREQ=DAILY" }), { summary: "x", rrule: "FREQ=DAILY", dtstart: "2026-11-02", dtend: "2026-11-03" });
  });
  it("normalizeApiEvent: REST {dateTime}/{date} to the subscribe shape", () => {
    assert.deepEqual(normalizeApiEvent({ start: { dateTime: "2026-11-02T09:00:00-03:00" }, end: { dateTime: "2026-11-02T10:00:00-03:00" }, summary: "Pilates", uid: "u", recurrence_id: "r", rrule: "FREQ=WEEKLY", location: "Studio", description: "d", status: "CONFIRMED", other: 1 }), {
      start: "2026-11-02T09:00:00-03:00",
      end: "2026-11-02T10:00:00-03:00",
      summary: "Pilates",
      all_day: false,
      description: "d",
      location: "Studio",
      uid: "u",
      recurrence_id: "r",
      rrule: "FREQ=WEEKLY",
      status: "CONFIRMED",
    });
    assert.deepEqual(normalizeApiEvent({ start: { date: "2026-11-02" }, end: { date: "2026-11-03" } }), { start: "2026-11-02", end: "2026-11-03", summary: "", all_day: true });
    // already flat strings
    assert.equal(normalizeApiEvent({ start: "2026-11-02", end: "2026-11-03" }).all_day, true);
    assert.equal(normalizeApiEvent({ start: "2026-11-02T09:00:00Z", end: "2026-11-02T10:00:00Z" }).all_day, false);
    assert.deepEqual(normalizeApiEvent({}), { start: null, end: null, summary: "", all_day: false });
  });
});

describe("lib/events: toICS", () => {
  const unfold = (text) => text.replace(/\r\n /g, "");
  it("calendar header, timed events in UTC, all-day as DATE, escaped text", () => {
    const text = toICS([
      {
        entity_id: "calendar.pessoal",
        name: "Pessoal",
        events: [
          { uid: "u1", summary: "Dentista; sala 302, 3º", start: "2026-11-05T15:00:00-03:00", end: "2026-11-05T16:00:00-03:00", location: "Rua A, 10", description: "Levar\\cartão\nChegar cedo" },
          { summary: "Aniversário", start: "2026-11-07", end: "2026-11-08", all_day: true },
          { summary: "Sem fim", start: "2026-11-07" },
        ],
      },
    ]);
    assert.ok(text.endsWith("\r\n"));
    const lines = unfold(text).split("\r\n");
    assert.deepEqual(lines.slice(0, 6), ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CronologIA//Home Assistant//PT-BR", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:Pessoal"]);
    assert.ok(lines.includes("UID:u1"));
    assert.ok(lines.includes("DTSTART:20261105T180000Z"));
    assert.ok(lines.includes("DTEND:20261105T190000Z"));
    assert.ok(lines.includes("SUMMARY:Dentista\\; sala 302\\, 3º"));
    assert.ok(lines.includes("LOCATION:Rua A\\, 10"));
    assert.ok(lines.includes("DESCRIPTION:Levar\\\\cartão\\nChegar cedo"));
    assert.ok(lines.includes("DTSTART;VALUE=DATE:20261107"));
    assert.ok(lines.includes("DTEND;VALUE=DATE:20261108"));
    assert.ok(lines.includes("UID:calendar.pessoal-2026-11-07-Aniversário"), "a uid made up when the event has none");
    assert.equal(lines.filter((l) => l === "BEGIN:VEVENT").length, 2, "events without an end are skipped");
    assert.ok(!lines.some((l) => l.startsWith("CATEGORIES")), "one calendar: no categories");
    assert.match(text, /DTSTAMP:\d{8}T\d{6}Z/);
  });
  it("several calendars get CATEGORIES and the app name; each event keeps its UID, and the same UID twice gets a number", () => {
    const text = unfold(
      toICS([
        { entity_id: "calendar.a", name: "Casa", events: [1, 2].map((d) => ({ uid: "rep", recurrence_id: `2026110${d}`, summary: "Lixo", start: `2026-11-0${d}`, end: `2026-11-0${d + 1}`, all_day: true })) },
        { entity_id: "calendar.b", name: "Trabalho, SP", events: [{ uid: "w", summary: "Daily", start: "2026-11-02T09:30:00-03:00", end: "2026-11-02T09:45:00-03:00" }] },
      ]),
    );
    assert.match(text, /X-WR-CALNAME:CronologIA\r\n/);
    assert.match(text, /UID:rep\r\n/);
    assert.match(text, /UID:rep-2\r\n/);
    assert.match(text, /CATEGORIES:Casa\r\n/);
    assert.match(text, /CATEGORIES:Trabalho\\, SP\r\n/);
  });
  it("folds lines at 75 octets without splitting a multi-byte character", () => {
    const long = "Ção ".repeat(60) + "fim";
    const text = toICS([{ entity_id: "c", name: "x", events: [{ uid: "u", summary: long, start: "2026-11-02", end: "2026-11-03", all_day: true }] }]);
    for (const line of text.split("\r\n")) assert.ok(Buffer.byteLength(line, "utf8") <= 75, `${Buffer.byteLength(line)}: ${line}`);
    assert.ok(text.includes("\r\n "), "it was folded");
    assert.ok(!text.includes("�"));
    assert.ok(unfold(text).includes(`SUMMARY:${long}`));
  });
});

describe("frontend/ics: parseICS", () => {
  it("a timed event in UTC (Z) becomes local time", () => {
    const [e] = parseICS(ics(...vevent("SUMMARY:Reunião", "DTSTART:20261105T180000Z", "DTEND:20261105T193000Z")));
    assert.deepEqual(e, { title: "Reunião", date: "2026-11-05", start: "15:00", end: "16:30", end_date: "", location: "", notes: "", repeat: "", rrule: "" });
  });
  it("TZID: the wall time of that zone, converted to the device's", () => {
    const [ny] = parseICS(ics(...vevent("SUMMARY:NY", "DTSTART;TZID=America/New_York:20260115T090000", "DTEND;TZID=America/New_York:20260115T100000")));
    // January: New York is UTC-5, São Paulo UTC-3
    assert.equal(ny.date, "2026-01-15");
    assert.equal(ny.start, "11:00");
    assert.equal(ny.end, "12:00");
    const [summer] = parseICS(ics(...vevent("SUMMARY:NY", 'DTSTART;TZID="America/New_York":20260715T090000', "DTEND;TZID=America/New_York:20260715T100000")));
    assert.equal(summer.start, "10:00", "DST in New York (UTC-4), quoted TZID");
    const [lisbon] = parseICS(ics(...vevent("SUMMARY:L", "DTSTART;TZID=Europe/Lisbon:20261102T230000", "DTEND;TZID=Europe/Lisbon:20261103T003000")));
    assert.deepEqual([lisbon.date, lisbon.start, lisbon.end, lisbon.end_date], ["2026-11-02", "20:00", "21:30", ""]);
  });
  it("o fuso com o nome do Windows, do convite do Outlook: vale o que o arquivo descreve", () => {
    const eastern = [
      "BEGIN:VTIMEZONE", "TZID:Eastern Standard Time",
      "BEGIN:STANDARD", "DTSTART:16010101T020000", "TZOFFSETFROM:-0400", "TZOFFSETTO:-0500", "RRULE:FREQ=YEARLY;INTERVAL=1;BYDAY=1SU;BYMONTH=11", "END:STANDARD",
      "BEGIN:DAYLIGHT", "DTSTART:16010101T020000", "TZOFFSETFROM:-0500", "TZOFFSETTO:-0400", "RRULE:FREQ=YEARLY;INTERVAL=1;BYDAY=2SU;BYMONTH=3", "END:DAYLIGHT",
      "END:VTIMEZONE",
    ];
    const at = (day, zone = eastern, name = "Eastern Standard Time") => parseICS(ics(...zone, ...vevent("SUMMARY:Reunião", `DTSTART;TZID=${name}:${day}`, `DURATION:PT1H`)))[0];
    // em Nova York, o horário de verão de 2026 vai de 8/3 a 1/11, às 2h
    for (const [day, start] of [["20260115T100000", "12:00"], ["20260307T100000", "12:00"], ["20260309T100000", "11:00"], ["20260715T100000", "11:00"], ["20261031T100000", "11:00"], ["20261102T100000", "12:00"]]) assert.deepEqual([at(day).start, at(day).date.replace(/-/g, "")], [start, day.slice(0, 8)], day);
    assert.equal(at("20260115T100000").end, "13:00");
    // entre aspas, sem horário de verão, e no último domingo (a Europa)
    const fixed = (name, to) => ["BEGIN:VTIMEZONE", `TZID:${name}`, "BEGIN:STANDARD", "DTSTART:16010101T000000", `TZOFFSETFROM:${to}`, `TZOFFSETTO:${to}`, "END:STANDARD", "END:VTIMEZONE"];
    assert.equal(at("20260115T100000", fixed("India Standard Time", "+0530"), '"India Standard Time"').start, "01:30");
    const europe = [
      "BEGIN:VTIMEZONE", "TZID:Romance Standard Time",
      "BEGIN:STANDARD", "DTSTART:16010101T030000", "TZOFFSETFROM:+0200", "TZOFFSETTO:+0100", "RRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=10", "END:STANDARD",
      "BEGIN:DAYLIGHT", "DTSTART:16010101T020000", "TZOFFSETFROM:+0100", "TZOFFSETTO:+0200", "RRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=3", "END:DAYLIGHT",
      "END:VTIMEZONE",
    ];
    assert.deepEqual([at("20260328T120000", europe, "Romance Standard Time").start, at("20260330T120000", europe, "Romance Standard Time").start], ["08:00", "07:00"]);
    // a mudança por dia do mês, a que já acabou, e a data antes da primeira parte
    const other = [
      "BEGIN:VTIMEZONE", "TZID:Meu fuso",
      "BEGIN:STANDARD", "DTSTART:20200101T000000", "TZOFFSETFROM:-0100", "TZOFFSETTO:-0200", "END:STANDARD",
      "BEGIN:DAYLIGHT", "DTSTART:20210310T000000", "TZOFFSETFROM:-0200", "TZOFFSETTO:-0100", "RRULE:FREQ=YEARLY;BYMONTH=3;BYMONTHDAY=8,9,10,11,12,13,14;BYDAY=SU;UNTIL=20230101T000000", "END:DAYLIGHT",
      "BEGIN:STANDARD", "DTSTART:20211101T000000", "TZOFFSETFROM:-0100", "TZOFFSETTO:-0200", "RRULE:FREQ=YEARLY;UNTIL=20230101T000000", "END:STANDARD",
      "BEGIN:STANDARD", "TZOFFSETTO:lixo", "END:STANDARD",
      "END:VTIMEZONE",
    ];
    const mine = (day) => at(day, other, "Meu fuso").start;
    assert.deepEqual(["20190601T100000", "20200601T100000", "20210601T100000", "20211201T100000", "20260601T100000"].map(mine), ["08:00", "09:00", "08:00", "09:00", "09:00"]);
  });
  it("an unknown TZID or no zone at all is read as the device's local time (floating)", () => {
    const [a] = parseICS(ics(...vevent("SUMMARY:A", "DTSTART;TZID=Mars/Olympus:20261105T090000", "DTEND;TZID=Mars/Olympus:20261105T100000")));
    assert.equal(a.start, "09:00");
    const [b] = parseICS(ics(...vevent("SUMMARY:B", "DTSTART:20261105T0900", "DTEND:20261105T1000")));
    assert.equal(b.start, "09:00");
    assert.equal(b.end, "10:00");
  });
  it("all-day: the end is exclusive; several days give end_date", () => {
    const [one, three] = parseICS(ics(...vevent("SUMMARY:Um", "DTSTART;VALUE=DATE:20261107", "DTEND;VALUE=DATE:20261108"), ...vevent("SUMMARY:Três", "DTSTART;VALUE=DATE:20261107", "DTEND;VALUE=DATE:20261110")));
    assert.deepEqual([one.date, one.start, one.end_date], ["2026-11-07", "", ""]);
    assert.deepEqual([three.date, three.end_date], ["2026-11-07", "2026-11-09"]);
    const [bare] = parseICS(ics(...vevent("SUMMARY:Só data", "DTSTART:20261107")));
    assert.deepEqual([bare.date, bare.start, bare.end], ["2026-11-07", "", ""]);
  });
  it("DURATION instead of DTEND; a timed event over midnight has end_date", () => {
    const [d] = parseICS(ics(...vevent("SUMMARY:D", "DTSTART:20261105T220000", "DURATION:PT1H30M")));
    assert.deepEqual([d.start, d.end, d.end_date], ["22:00", "23:30", ""]);
    const [n] = parseICS(ics(...vevent("SUMMARY:N", "DTSTART:20261105T230000", "DURATION:PT2H")));
    assert.deepEqual([n.end, n.end_date], ["01:00", "2026-11-06"]);
    const [w] = parseICS(ics(...vevent("SUMMARY:W", "DTSTART;VALUE=DATE:20261102", "DURATION:P1W")));
    assert.equal(w.end_date, "2026-11-08");
    const [z] = parseICS(ics(...vevent("SUMMARY:Z", "DTSTART:20261105T100000", "DTEND:20261105T100000")));
    assert.equal(z.end, "", "an end that is not after the start is dropped");
  });
  it("folded lines (space or tab) and escaped characters", () => {
    const [e] = parseICS(ics(...vevent("SUMMARY:Consulta com a", "  Dra. Ana", "DESCRIPTION:Linha 1\\nLinha 2\\N", "\tcontinua\\, com vírgula\\; e ponto-e-vírgula \\\\ barra", "LOCATION:Av. Brasil\\, 1200", "DTSTART:20261105T140000Z", "DTEND:20261105T150000Z")));
    assert.equal(e.title, "Consulta com a Dra. Ana");
    assert.equal(e.notes, "Linha 1\nLinha 2\ncontinua, com vírgula; e ponto-e-vírgula \\ barra");
    assert.equal(e.location, "Av. Brasil, 1200");
  });
  it("LF line ends and lower-case property names work", () => {
    const text = "BEGIN:VCALENDAR\nBEGIN:VEVENT\nsummary:Minúsculo\ndtstart:20261105T140000Z\ndtend:20261105T150000Z\nEND:VEVENT\nEND:VCALENDAR\n";
    const [e] = parseICS(text);
    assert.equal(e.title, "Minúsculo");
    assert.equal(e.start, "11:00");
  });
  it("RRULE: kept only for the frequencies the app can repeat", () => {
    const [w, h] = parseICS(ics(...vevent("SUMMARY:W", "DTSTART:20261105T140000Z", "DTEND:20261105T150000Z", "RRULE:FREQ=WEEKLY;BYDAY=TH;COUNT=10"), ...vevent("SUMMARY:H", "DTSTART:20261105T140000Z", "DTEND:20261105T150000Z", "RRULE:FREQ=HOURLY")));
    assert.equal(w.rrule, "FREQ=WEEKLY;BYDAY=TH;COUNT=10");
    assert.equal(h.rrule, "");
  });
  it("skips cancelled events and events without a start; a changed day whose series is not in the file is an event; ignores VALARM", () => {
    const events = parseICS(
      ics(
        ...vevent("SUMMARY:Cancelado", "STATUS:CANCELLED", "DTSTART:20261105T140000Z"),
        ...vevent("SUMMARY:Exceção", "RECURRENCE-ID:20261105T140000Z", "DTSTART:20261105T150000Z"),
        ...vevent("SUMMARY:Sem início"),
        ...vevent("SUMMARY:Com alarme", "DTSTART:20261105T140000Z", "DTEND:20261105T150000Z", "BEGIN:VALARM", "TRIGGER:-PT15M", "DESCRIPTION:Lembrete do alarme", "SUMMARY:alarme", "END:VALARM", "LOCATION:Depois do alarme"),
        ...vevent("DTSTART:20261106T140000Z"),
      ),
    );
    assert.deepEqual(
      events.map((e) => e.title),
      ["Com alarme", "Compromisso", "Exceção"],
    );
    assert.equal(events[0].notes, "", "the alarm's description is not the event's");
    assert.equal(events[0].location, "Depois do alarme");
  });
  it("parameters before the value (LANGUAGE) are skipped", () => {
    const [e] = parseICS(ics(...vevent("SUMMARY;LANGUAGE=pt-BR:Consulta", "DESCRIPTION;LANGUAGE=pt-BR:Levar exames", "DTSTART:20261105T140000Z")));
    assert.equal(e.title, "Consulta");
    assert.equal(e.notes, "Levar exames");
  });
  it("a quoted parameter value may contain ':' (RFC 5545 §3.1)", () => {
    const [e] = parseICS(ics(...vevent("SUMMARY:Consulta", 'LOCATION;ALTREP="https://maps.example/?q=1":Clínica Sorriso', "DTSTART:20261105T140000Z")));
    assert.equal(e.location, "Clínica Sorriso");
  });
  it("long notes come whole, and trimmed", () => {
    const [e] = parseICS(ics(...vevent("SUMMARY:  Longo  ", `DESCRIPTION:  ${"x".repeat(5000)}`, "DTSTART:20261105T140000Z")));
    assert.equal(e.title, "Longo");
    assert.equal(e.notes.length, 5000);
  });
  it("nothing in, nothing out", () => {
    assert.deepEqual(parseICS(""), []);
    assert.deepEqual(parseICS("BEGIN:VCALENDAR\r\nEND:VCALENDAR"), []);
  });
});

describe("export -> import round trip", () => {
  it("what the server exports, the import screen reads back the same", () => {
    const source = [
      { uid: "a", summary: "Consulta, Dra. Ana; sala 2", start: "2026-11-05T15:00:00-03:00", end: "2026-11-05T16:15:00-03:00", location: "Clínica \\ Centro", description: "#remédio\nDose: 1\nTomar com água" },
      { uid: "b", summary: "Viagem", start: "2026-12-20", end: "2026-12-27", all_day: true },
      { uid: "c", summary: "Plantão", start: "2026-11-06T22:00:00-03:00", end: "2026-11-07T06:00:00-03:00" },
      { uid: "d", summary: "Longo ".repeat(30).trim(), start: "2026-11-08T08:00:00-03:00", end: "2026-11-08T09:00:00-03:00", description: "ç".repeat(200) },
    ];
    const back = parseICS(toICS([{ entity_id: "calendar.x", name: "X", events: source }]));
    assert.deepEqual(back, [
      { title: "Consulta, Dra. Ana; sala 2", date: "2026-11-05", start: "15:00", end: "16:15", end_date: "", location: "Clínica \\ Centro", notes: "#remédio\nDose: 1\nTomar com água", repeat: "", rrule: "", uid: "a" },
      { title: "Viagem", date: "2026-12-20", start: "", end: "", end_date: "2026-12-26", location: "", notes: "", repeat: "", rrule: "", uid: "b" },
      { title: "Plantão", date: "2026-11-06", start: "22:00", end: "06:00", end_date: "2026-11-07", location: "", notes: "", repeat: "", rrule: "", uid: "c" },
      { title: source[3].summary, date: "2026-11-08", start: "08:00", end: "09:00", end_date: "", location: "", notes: "ç".repeat(200), repeat: "", rrule: "", uid: "d" },
    ]);
    assert.equal(at(2026, 11, 5).getTimezoneOffset(), 180);
  });
  it("an escaped backslash before an 'n' is a backslash, not a line break", () => {
    // RFC 5545: "\\" is a backslash, "\n" a line break. "C:\novos" is exported as "C:\\novos".
    const text = ics(...vevent("SUMMARY:Pasta", "DESCRIPTION:Arquivos em C:\\\\novos\\\\notas", "DTSTART:20261105T140000Z"));
    assert.equal(parseICS(text)[0].notes, "Arquivos em C:\\novos\\notas");
    const back = parseICS(toICS([{ entity_id: "c", name: "x", events: [{ uid: "u", summary: "S", start: "2026-11-02", end: "2026-11-03", all_day: true, description: "C:\\novos\\notas" }] }]));
    assert.equal(back[0].notes, "C:\\novos\\notas");
  });
});

// O que se repete vai uma vez só no .ics, com a regra e as exceções, e volta igual (antes, cada dia ia como um evento solto, e a rotina de todo dia
// voltava como dezenas de rotinas)
describe("o .ics por séries", () => {
  const rows = (text) => text.replace(/\r\n /g, "").split("\r\n");
  const week = { uid: "lixo", summary: "Tirar o lixo", start: "2026-12-07T22:00:00-03:00", end: "2026-12-07T22:15:00-03:00", description: "#rotina", rrule: "FREQ=WEEKLY;BYDAY=MO,TH", fora: ["2026-12-14"], mudadas: [{ de: "2026-12-17", summary: "Tirar o lixo", start: "2026-12-18T07:00:00-03:00", end: "2026-12-18T07:15:00-03:00", location: "Fundos" }] };
  const daily = { uid: "louca", summary: "Louça", start: "2026-12-01", end: "2026-12-02", rrule: "FREQ=DAILY;UNTIL=20261231", fora: ["2026-12-05"] };
  const home = [{ entity_id: "calendar.casa", name: "Casa", series: [week, daily] }];
  it("a regra, os dias tirados e o mudado, com a hora no fuso da casa", () => {
    const l = rows(toICS(home, { fuso: "America/Sao_Paulo" }));
    assert.equal(l.filter((x) => x === "BEGIN:VEVENT").length, 3);
    for (const x of ["TZID:America/Sao_Paulo", "DTSTART;TZID=America/Sao_Paulo:20261207T220000", "DTEND;TZID=America/Sao_Paulo:20261207T221500", "RRULE:FREQ=WEEKLY;BYDAY=MO,TH", "EXDATE;TZID=America/Sao_Paulo:20261214T220000", "RECURRENCE-ID;TZID=America/Sao_Paulo:20261217T220000", "DTSTART:20261218T100000Z"]) assert.ok(l.includes(x), x);
    for (const x of ["DTSTART;VALUE=DATE:20261201", "RRULE:FREQ=DAILY;UNTIL=20261231", "EXDATE;VALUE=DATE:20261205"]) assert.ok(l.includes(x), x);
    assert.equal(l.filter((x) => x === "UID:lixo").length, 2, "o dia mudado tem o uid da série");
    assert.ok(l.indexOf("BEGIN:VTIMEZONE") < l.indexOf("BEGIN:VEVENT"));
  });
  it("as vezes lidas do Home Assistant viram uma série; sem nada com hora que se repete, o arquivo não leva o fuso", () => {
    const events = [1, 2, 3].map((d) => ({ uid: "louca", recurrence_id: `2026120${d}`, summary: "Louça", start: `2026-12-0${d}`, end: `2026-12-0${d + 1}`, rrule: "FREQ=DAILY" }));
    const l = rows(toICS([{ entity_id: "calendar.casa", name: "Casa", events }]));
    assert.equal(l.filter((x) => x === "BEGIN:VEVENT").length, 1);
    assert.ok(l.includes("RRULE:FREQ=DAILY"));
    assert.ok(!l.includes("BEGIN:VTIMEZONE"));
  });
  it("na volta, a mesma série: uma entrada, com os dias tirados e o mudado", () => {
    const [a, b, ...rest] = parseICS(toICS(home, { fuso: "America/Sao_Paulo" }));
    assert.equal(rest.length, 0);
    assert.deepEqual(a, { title: "Tirar o lixo", date: "2026-12-07", start: "22:00", end: "22:15", end_date: "", location: "", notes: "#rotina", repeat: "", rrule: "FREQ=WEEKLY;BYDAY=MO,TH", uid: "lixo", fora: ["2026-12-14"], mudadas: [{ de: "2026-12-17", title: "Tirar o lixo", date: "2026-12-18", start: "07:00", end: "07:15", end_date: "", location: "Fundos", notes: "", repeat: "", rrule: "" }] });
    assert.deepEqual([b.uid, b.rrule, b.fora, "mudadas" in b], ["louca", "FREQ=DAILY;UNTIL=20261231", ["2026-12-05"], false]);
    assert.deepEqual(parseICS(toICS(home, { fuso: "Fuso que o navegador não conhece" })).map((e) => e.start), ["22:00", ""], "sem conhecer o fuso, vale a hora daqui");
  });
  it("de outra agenda: vários dias num EXDATE, e o dia cancelado sai da série", () => {
    const [e] = parseICS(
      ics(
        ...vevent("UID:x", "RECURRENCE-ID:20261109T120000Z", "STATUS:CANCELLED", "SUMMARY:Aula", "DTSTART:20261109T120000Z"),
        ...vevent("UID:x", "SUMMARY:Aula", "DTSTART:20261102T120000Z", "DTEND:20261102T130000Z", "RRULE:FREQ=WEEKLY", "EXDATE:20261116T120000Z,20261123T120000Z,errado"),
      ),
    );
    assert.deepEqual(e.fora, ["2026-11-16", "2026-11-23", "2026-11-09"]);
    assert.equal(e.mudadas, undefined);
  });
  it("o fuso com horário de verão: cada mudança na hora que valia antes; sem ele, uma parte só", () => {
    const without = icsTimezone("America/Sao_Paulo", () => 180, Date.UTC(2026, 11, 24));
    assert.deepEqual(without, ["BEGIN:VTIMEZONE", "TZID:America/Sao_Paulo", "BEGIN:STANDARD", "DTSTART:19700101T000000", "TZOFFSETFROM:-0300", "TZOFFSETTO:-0300", "END:STANDARD", "END:VTIMEZONE"]);
    // Nova York, só em 2027: 14/03 às 2h (-0500 → -0400) e 07/11 às 2h (-0400 → -0500)
    const [summertime, winter] = [Date.UTC(2027, 2, 14, 7), Date.UTC(2027, 10, 7, 6)];
    const ny = icsTimezone("America/New_York", (ms) => (ms >= summertime && ms < winter ? 240 : 300), Date.UTC(2026, 11, 24));
    assert.deepEqual(ny.slice(7, 17), ["BEGIN:DAYLIGHT", "DTSTART:20270314T020000", "TZOFFSETFROM:-0500", "TZOFFSETTO:-0400", "END:DAYLIGHT", "BEGIN:STANDARD", "DTSTART:20271107T020000", "TZOFFSETFROM:-0400", "TZOFFSETTO:-0500", "END:STANDARD"]);
    assert.equal(ny[2], "BEGIN:STANDARD");
    const inSummer = icsTimezone("X", (ms) => (ms < Date.UTC(2027, 1, 1) ? -120 : -60), Date.UTC(2026, 11, 24));
    assert.deepEqual(inSummer.slice(2, 6), ["BEGIN:DAYLIGHT", "DTSTART:19700101T000000", "TZOFFSETFROM:+0200", "TZOFFSETTO:+0200"]);
  });
  it("cleanEvent e cleanExcecoes: só os campos do calendário, e só os dias que valem", () => {
    assert.deepEqual(cleanEvent({ start: "2026-12-01", end: "2026-12-02", summary: "x", uid: "u", location: "", description: "d".repeat(9000) }), { start: "2026-12-01", end: "2026-12-02", summary: "x", description: "d".repeat(8000) });
    for (const bad of [null, "x", { summary: "x" }, { summary: 3, start: "a", end: "b" }]) assert.throws(() => cleanEvent(bad), { code: "invalid_format" });
    const m = { de: "2026-12-03", summary: "x", start: "2026-12-04", end: "2026-12-05", rrule: "FREQ=DAILY" };
    assert.deepEqual(cleanExceptions({ fora: ["2026-12-02", "ontem", 3], mudadas: [m, null, { ...m, de: "x" }] }), { fora: ["2026-12-02"], mudadas: [{ de: "2026-12-03", summary: "x", start: "2026-12-04", end: "2026-12-05" }] });
    assert.equal(cleanExceptions({ fora: [], mudadas: "x" }), null);
    assert.equal(cleanExceptions({}), null);
  });
});

// Os caminhos que faltavam
describe("parseICS: os caminhos que faltavam", () => {
  it("a linha sem dois pontos fica de fora; a data que não vale tira o evento; a duração ruim ou negativa fica sem fim", () => {
    const evs = parseICS(
      ics(
        ...vevent("SUMMARY:Reunião", "UMA LINHA SEM DOIS PONTOS", "DTSTART:20261220T100000", "DURATION:-PT1H"),
        ...vevent("SUMMARY:Sem data", "DTSTART:amanhã"),
        ...vevent("SUMMARY:Duração ruim", "DTSTART:20261221T100000", "DURATION:uma hora"),
      ),
    );
    assert.deepEqual(evs.map((e) => [e.title, e.start, e.end]), [["Reunião", "10:00", ""], ["Duração ruim", "10:00", ""]]);
  });
});

