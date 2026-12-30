// CronologIA 1.250.0: as contas do Achar um horário livre e a mensagem do Mandar. Pessoas, compromissos e endereços inventados.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { schedules, dialogsText, freeList } from "../rootfs/app/services/free-time.js";
import { calendarLink, mapLink, message, whenText } from "../rootfs/app/services/send-invite.js";
import { cleanChat, chatInstructions } from "../rootfs/app/ai/chat.js";

const at = (d, h = 0, mi = 0) => new Date(2026, 10, d, h, mi); // novembro de 2026: o dia 2 é segunda
const ev = (d, h, until, title = "Reunião") => ({ inicio: at(d, h), fim: at(d, until), diaTodo: false, titulo: title });
const day = (d, days, title) => ({ inicio: at(d), fim: at(d + days), diaTodo: true, titulo: title });
const says = (l) => l.map((x) => `${x.inicio.getDate()} ${String(x.inicio.getHours()).padStart(2, "0")}:${String(x.inicio.getMinutes()).padStart(2, "0")}–${x.fim.getHours()}`);

describe("o horário livre", () => {
  it("o que está livre em cada dia, das 8h às 22h: os compromissos juntos, o que passou e a parte do dia", () => {
    const events = [ev(2, 9, 11), ev(2, 10, 12), ev(2, 19, 23), ev(3, 6, 8)];
    let l = freeList({ eventos: events, de: at(2, 15), ate: at(4) });
    assert.deepEqual(l.map((x) => dialogsText(x.janelas)), ["08:00–09:00, 12:00–19:00", "08:00–22:00"]);
    l = freeList({ eventos: events, de: at(2), ate: at(3), agora: at(2, 13, 10) });
    assert.equal(dialogsText(l[0].janelas), "13:10–19:00");
    l = freeList({ eventos: events, de: at(2), ate: at(3), parte: "manha" });
    assert.equal(dialogsText(l[0].janelas), "05:00–09:00", "a manhã da casa: o treino das 6h entra");
    assert.equal(dialogsText(freeList({ eventos: [ev(2, 8, 22)], de: at(2), ate: at(3) })[0].janelas), "", "o dia cheio");
    assert.equal(dialogsText([[600, 620]]), "", "vinte minutos não contam");
  });

  it("a viagem ocupa os dias dela; o aniversário vai junto; ninguém em casa, nenhum horário", () => {
    const events = [day(2, 3, "Viagem"), day(5, 1, "Aniversário da Carla"), { inicio: at(5, 22), fim: at(6, 9), diaTodo: false, titulo: "Plantão" }];
    const l = freeList({ eventos: events, de: at(2), ate: at(8), fora: (d) => d.getDate() === 7 });
    assert.deepEqual(l.map((x) => [x.dia.getDate(), dialogsText(x.janelas), x.junto]), [[2, "", []], [3, "", []], [4, "", []], [5, "08:00–22:00", ["Aniversário da Carla"]], [6, "09:00–22:00", []], [7, "", []]]);
  });

  it("um horário por dia, do mais perto para o mais longe; depois, o segundo de cada dia", () => {
    const l = schedules({ eventos: [ev(6, 18, 20)], de: at(5), ate: at(9), minutos: 60 });
    // quinta e sexta, de noite; sábado e domingo, de manhã; o segundo, duas horas ou mais longe do primeiro
    assert.deepEqual(says(l), ["5 19:00–20", "6 20:00–21", "7 10:00–11", "8 10:00–11", "5 17:00–18", "6 17:00–18", "7 08:00–9", "8 08:00–9"]);
    assert.deepEqual(says(schedules({ eventos: [], de: at(5), ate: at(6), minutos: 90, parte: "tarde" })), ["5 14:00–15", "5 12:00–13"]);
    assert.deepEqual(schedules({ eventos: [], de: at(5), ate: at(6), minutos: 300, parte: "noite" }), [], "não cabe na noite");
    assert.deepEqual(says(schedules({ eventos: [], de: at(5), ate: at(6), minutos: 240, parte: "noite" })), ["5 18:00–22"]);
    assert.deepEqual(says(schedules({ eventos: [], de: at(5), ate: at(6), minutos: 60, parte: "manha", agora: at(5, 9, 20) })), ["5 09:30–10"], "de meia em meia hora, a partir de agora");
  });

  it("na Conversa, os horários livres já vão calculados", () => {
    const c = cleanChat({ messages: [{ role: "user", text: "quando dá para jantar todo mundo?" }], context: { livres: [{ data: "2026-11-05", livre: "08:00–22:00" }, { data: "2026-11-06", livre: "" }, { data: "ontem" }] } });
    assert.deepEqual(c.context.livres, [{ data: "2026-11-05", livre: "08:00–22:00" }, { data: "2026-11-06", livre: "" }]);
    const t = chatInstructions(c, at(2, 10));
    assert.match(t, /Horários em que ninguém da casa tem nada na agenda.*\n {2}- 2026-11-05: 08:00–22:00\n {2}- 2026-11-06: nada livre/);
    assert.ok(!chatInstructions(cleanChat({ messages: [{ role: "user", text: "oi" }] }), at(2)).includes("Horários em que"));
  });
});

describe("a mensagem do Mandar", () => {
  const now = at(2, 10);
  it("o dia e a hora por extenso", () => {
    const q = (start, end, allDay = false) => whenText({ inicio: start, fim: end, diaTodo: allDay }, now);
    assert.equal(q(at(7, 15), at(7, 18)), "Sábado, 7 de novembro, das 15:00 às 18:00");
    assert.equal(q(at(7, 22), at(8, 2)), "Sábado, 7 de novembro, das 22:00 às 02:00");
    assert.equal(q(at(7, 15), at(7, 15)), "Sábado, 7 de novembro, às 15:00");
    assert.equal(q(at(7, 8), at(9, 18)), "De sábado, 7 de novembro, às 08:00, até segunda, 9 de novembro, às 18:00");
    assert.equal(q(at(7), at(8), true), "Sábado, 7 de novembro");
    assert.equal(q(at(7), at(10), true), "De sábado, 7 de novembro, até segunda, 9 de novembro");
    assert.equal(whenText({ inicio: new Date(2027, 0, 9, 15), fim: new Date(2027, 0, 9, 18), diaTodo: false }, now), "Sábado, 9 de janeiro de 2027, das 15:00 às 18:00");
  });

  it("o mapa e o link que põe na agenda de quem recebe", () => {
    const e = { titulo: "Aniversário do Davi", inicio: new Date("2026-11-07T18:00:00Z"), fim: new Date("2026-11-07T21:00:00Z"), diaTodo: false, local: "Rua das Flores, 12" };
    const u = new URL(calendarLink({ ...e, notas: "x".repeat(400) }));
    assert.deepEqual([u.origin, u.searchParams.get("action"), u.searchParams.get("text"), u.searchParams.get("dates"), u.searchParams.get("location"), u.searchParams.get("details").length], ["https://calendar.google.com", "TEMPLATE", "Aniversário do Davi", "20261107T180000Z/20261107T210000Z", "Rua das Flores, 12", 300]);
    assert.equal(new URL(calendarLink({ titulo: "Feira", inicio: at(7), fim: at(8), diaTodo: true })).searchParams.get("dates"), "20261107/20261108");
    assert.equal(new URL(calendarLink({ ...e, fim: e.inicio })).searchParams.get("dates"), "20261107T180000Z/20261107T190000Z", "sem o fim, uma hora");
    assert.equal(mapLink("Rua das Flores, 12"), "https://www.google.com/maps/search/?api=1&query=Rua+das+Flores%2C+12");
    const m = message({ ...e, titulo: "Aniversário *do* Davi", inicio: at(7, 15), fim: at(7, 18), notas: "Levar\nroupa de banho" }, now).split("\n\n");
    assert.deepEqual(m.slice(0, 3), ["*Aniversário do Davi*\nSábado, 7 de novembro, das 15:00 às 18:00\nRua das Flores, 12", "Levar\nroupa de banho", `Mapa: ${mapLink("Rua das Flores, 12")}`]);
    assert.match(m[3], /^Para pôr na sua agenda: https:\/\/calendar\.google\.com\/calendar\/render\?action=TEMPLATE&text=/);
    assert.equal(message({ titulo: " ", inicio: at(7), fim: at(8), diaTodo: true }, now).split("\n\n")[0], "*Compromisso*\nSábado, 7 de novembro");
  });
});
