// As contas do Relatório, nas beiradas: o primeiro e o último dia que contam, a ordem das listas, o que vem do histórico e as frases.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { at, isoLocal } from "./helpers.mjs";
import { MAX_REPORT_DAYS, cronologiaReportData, homeLate, lateByRoom, mixWhite, rangeFromKey, roomsOfKind, sentenceOfPoints } from "../rootfs/app/reports/report.js";

const NOW = at(2026, 11, 2, 14, 0).getTime();
const HOME = "calendar.casa";
const ANA = "calendar.ana";
// as marcações ficam 120 dias, contando hoje: 2 de novembro é o dia 306 do ano, e o 187 é 6 de julho
const FIRST = "2026-07-06";
const DAY_BEFORE = "2026-07-05";
const local = (day, hour) => `${day}T${hour}:00`;
const ev = (summary, day, hour, more = {}) => ({ uid: summary, summary, start: local(day, hour), end: local(day, `${String(Number(hour.slice(0, 2)) + 1).padStart(2, "0")}:00`), ...more });
const report = (o) => cronologiaReportData({ agora: NOW, hoje: "2026-11-02", startYmd: "2026-11-01", endYmd: "2026-11-30", dias: 30, ...o });
const cal = (events, more = {}) => ({ entity_id: HOME, name: "Casa", color: "azul", events, ...more });

describe("O período", () => {
  const custom = (start, end) => (({ startYmd, endYmd, dias }) => [startYmd, endYmd, dias])(rangeFromKey("outro", new Date(NOW), { inicio: start, fim: end }));
  it("um dia só vale, e o contrário cai nos 30 dias", () => {
    assert.deepEqual(custom("2026-10-05", "2026-10-05"), ["2026-10-05", "2026-10-05", 1]);
    assert.notEqual(custom("2026-10-06", "2026-10-05")[1], "2026-10-05");
  });
  it("dez anos inteiros cabem; um dia a mais é cortado no começo", () => {
    assert.equal(MAX_REPORT_DAYS, 3660);
    // de 2016-10-27 a 2026-11-04 são 3660 dias: dez anos (3652, com três dias 29) e mais 8
    assert.equal(custom("2016-10-27", "2026-11-04")[0], "2016-10-27");
    assert.equal(custom("2016-10-26", "2026-11-04")[0], "2016-10-27");
  });
  it("a cor clareada: 16% dela sobre o branco", () => {
    assert.equal(mixWhite("#62B5FF", 0.16).toLowerCase(), "#e6f3ff");
    assert.equal(mixWhite("#000000", 0.5).toLowerCase(), "#808080");
  });
});

describe("Os compromissos", () => {
  it("o mesmo compromisso, fora de ordem: de quando a quando, com a hora e o local de quem tem", () => {
    const { compromissos: [a] } = report({ calendars: [cal([ev("Aula", "2026-11-10", "18:00"), ev("Aula", "2026-11-01", "09:00", { location: "Escola" }), ev("Aula", "2026-11-20", "18:00", { location: "Outra" })])] });
    assert.deepEqual([a.quando, a.local, a.total, a.realizados, a.porVir], ["de 01/11 a 20/11", "Escola", 3, 1, 2]);
  });
  it("uma vez só: o dia e a hora; o de dia inteiro diz isso", () => {
    const { compromissos } = report({ calendars: [cal([ev("Consulta", "2026-11-05", "08:30"), { uid: "f", summary: "Feira", start: "2026-11-06", end: "2026-11-07" }, { uid: "g", summary: "Viagem", start: local("2026-11-07", "00:00"), end: local("2026-11-08", "00:00"), all_day: true }])] });
    assert.deepEqual(compromissos.map((c) => [c.nome, c.quando, c.local]), [["Consulta", "05/11 · 08:30", ""], ["Feira", "06/11 · Dia inteiro", ""], ["Viagem", "07/11 · Dia inteiro", ""]]);
  });
  it("o que acaba agora já aconteceu; o que acaba daqui a um minuto, ainda não", () => {
    const until = (ms) => report({ calendars: [cal([{ uid: "x", summary: "Reunião", start: local("2026-11-02", "13:00"), end: isoLocal(new Date(NOW + ms)) }])] }).resumo.eventosRealizados;
    assert.deepEqual([until(0), until(60000)], [1, 0]);
  });
  it("a ordem: o que mais se repete, depois o que vem antes, depois o nome", () => {
    const list = [ev("Zumba", "2026-11-05", "10:00"), ev("Natação", "2026-11-05", "08:00"), ev("Dentista", "2026-11-03", "08:00"), ev("Yoga", "2026-11-09", "08:00"), ev("Yoga", "2026-11-08", "08:00")];
    assert.deepEqual(report({ calendars: [cal(list)] }).compromissos.map((c) => c.nome), ["Yoga", "Dentista", "Natação", "Zumba"]);
  });
  it("a cor escolhida fora da paleta vale como está", () => {
    assert.equal(report({ calendars: [cal([ev("Aula", "2026-11-05", "10:00")], { color: "#123456" })] }).compromissos[0].cor.toUpperCase(), "#123456");
  });
});

describe("As rotinas e os remédios", () => {
  const routine = (name, days, desc = "") => days.map((d) => ({ uid: name, summary: name, start: d, end: d, description: `#rotina${desc}` }));
  it("a ordem das rotinas: a de mais vezes, a que mais falta, e o nome", () => {
    const events = [...routine("Pia", ["2026-11-01"]), ...routine("Chão", ["2026-11-01"]), ...routine("Banheiro", ["2026-11-01", "2026-11-09"]), ...routine("Vidros", ["2026-10-31", "2026-11-01"])];
    const { rotinas } = report({ calendars: [cal(events)], startYmd: "2026-10-30" });
    assert.deepEqual(rotinas.map((r) => [r.nome, r.previstas, r.porVir]), [["Vidros", 2, 0], ["Banheiro", 1, 1], ["Chão", 1, 0], ["Pia", 1, 0]]);
  });
  it("a ordem dos remédios: o menos tomado, o de mais doses, o nome, e no fim o que ainda não começou", () => {
    const dose = (name, day, hour) => ({ uid: `${name}`, summary: name, start: local(day, hour), end: local(day, hour), description: "#remedio\nQuem: Ana" });
    const events = [dose("Zinco", "2026-11-01", "08:00"), dose("Cálcio", "2026-11-01", "08:00"), dose("Ferro", "2026-11-01", "20:00"), dose("Ferro", "2026-11-01", "08:00"), dose("Amoxicilina", "2026-11-20", "08:00"), dose("Dipirona", "2026-11-01", "09:00"), { uid: "B", summary: "Bula", start: "2026-11-01", end: "2026-11-02", description: "#remedio\nQuem: Ana" }];
    const checks = { [`${HOME}|Dipirona|${local("2026-11-01", "09:00")}`]: { at: new Date(at(2026, 11, 1, 9, 5)).toISOString(), by: "Ana", kind: "remedio" } };
    const { remedios } = report({ calendars: [cal(events)], checks });
    assert.deepEqual(remedios.map((m) => [m.nome, m.pct]), [["Ferro", 0], ["Bula", 0], ["Cálcio", 0], ["Zinco", 0], ["Dipirona", 100], ["Amoxicilina", null]]);
    assert.deepEqual(remedios[0].horarios, ["08:00", "20:00"]);
    assert.deepEqual(remedios[1].horarios, [], "dia inteiro não é horário");
  });
  it("a rotina de hoje sem período ainda pode ser feita: não conta como falta", () => {
    const { resumo } = report({ calendars: [cal(routine("Louça", ["2026-11-01", "2026-11-02", "2026-11-03"]))] });
    assert.deepEqual([resumo.rotinasTotal, resumo.rotinasPorVir], [1, 2]);
  });
});

describe("O que se marcou e mudou de dia", () => {
  const moved = (day, more = {}) => ({ at: `${day}T12:00:00.000Z`, by: "Ana", kind: "rotina", moved: { cal: HOME, uid: "u1", start: day, end: day, day, summary: "Filtro" }, ...more });
  const catalog = [
    { kind: "manutencao", cal: HOME, uid: "u1", summary: "Filtro", who: "Davi", rooms: ["Garagem"] },
    { kind: "rotina", cal: ANA, uid: "u1", summary: "Filtro", who: "Davi", rooms: ["Quarto"] },
    { kind: "rotina", cal: HOME, uid: "u7", summary: "Outra", who: "Davi", rooms: ["Sala"] },
    { kind: "rotina", cal: HOME, uid: "u9", summary: "FILTRO", who: "Beto", rooms: ["Varanda"] },
    { kind: "rotina", cal: HOME, uid: "u1", summary: "Filtro novo", who: "Ana", rooms: ["Cozinha"] },
  ];
  it("conta no primeiro dia das marcações, e não no de antes", () => {
    const made = (day) => report({ calendars: [cal([])], checks: { [`${HOME}|u1|${day}`]: moved(day) }, startYmd: "2026-06-01" }).resumo.rotinasFeitas;
    assert.deepEqual([made(FIRST), made(DAY_BEFORE)], [1, 0]);
  });
  it("o cômodo e a pessoa são os do próprio evento; do recriado, os do que tem o mesmo nome", () => {
    const check = { [`${HOME}|u1|2026-11-01`]: moved("2026-11-01") };
    const row = (list) => (({ comodos, quem }) => [comodos, quem])(report({ calendars: [cal([])], checks: check, ix: { catalog: list } }).rotinas[0]);
    assert.deepEqual(row(catalog), [["Cozinha"], "Ana"]);
    assert.deepEqual(row(catalog.slice(0, 4)), [["Varanda"], "Beto"]);
    assert.deepEqual(row(catalog.slice(0, 3)), [[], ""]);
  });
  it("a manutenção de antes, pelo «Feito em»: do primeiro dia das marcações até hoje, e só no período", () => {
    const count = (history, startYmd = "2026-06-01") => report({ calendars: [cal([])], startYmd, ix: { maint: [{ cal: HOME, uid: "m", summary: "Trocar o filtro", history }] } }).resumo.rotinasFeitas;
    assert.equal(count([FIRST]), 1);
    assert.equal(count([DAY_BEFORE]), 0);
    assert.equal(count(["2026-11-02"]), 1);
    assert.equal(count(["2026-11-03"]), 0);
    assert.equal(count(["2026-10-15"], "2026-11-01"), 0, "fora do período");
  });
});

describe("O que vem do histórico", () => {
  const day = (e, f, t, a, p) => ({ [HOME]: { e, f, pes: {}, d: { t, a, p, min: 0 } } });
  const historico = { versao: 1, desde: "2026-06-10", fechado: "2026-11-01", dias: { "2026-06-10": day(4, 3, 5, 2, 1), [DAY_BEFORE]: day(1, 1, 1, 0, 0), [FIRST]: day(50, 50, 50, 0, 0) }, meses: {} };
  const old = (startYmd, endYmd, more = {}) => report({ calendars: [cal([])], startYmd, endYmd, historico, ...more });

  it("os dias de antes das marcações somam: a dose atrasada foi tomada, a esquecida não", () => {
    const { resumo: r } = old("2026-06-10", "2026-11-30");
    assert.deepEqual([r.rotinasTotal, r.rotinasFeitas, r.remediosTotal, r.remediosTomados], [5, 4, 9, 8]);
  });
  it("as listas dizem desde quando contam só quando o período pega os dois lados", () => {
    const lists = (a, b) => old(a, b).periodo.listas;
    assert.equal(lists("2026-06-10", "2026-11-30"), "06/07/2026");
    assert.equal(lists("2026-06-10", FIRST), "06/07/2026");
    assert.equal(lists(FIRST, "2026-11-30"), "");
    assert.equal(lists("2026-06-10", DAY_BEFORE), "");
  });
  it("sem marca nenhuma no período, diz que não tem; com o último dia, diz desde quando", () => {
    const only = { versao: 1, desde: "", fechado: "", dias: {}, meses: {} };
    assert.match(old("2026-06-01", DAY_BEFORE, { historico: only }).notas[0], /não tem as marcas das rotinas e dos remédios desse período/);
    assert.match(old("2026-06-01", FIRST, { historico: only }).notas[0], /contam desde 06\/07\/2026/);
    assert.deepEqual(old(FIRST, "2026-11-30", { historico: only }).notas, []);
    assert.deepEqual(old("2026-06-10", "2026-11-30").notas, [], "o histórico começa no primeiro dia pedido");
  });
});

describe("Os pontos", () => {
  const entry = (who, points, title = "Louça") => ({ at: new Date(at(2026, 11, 1, 10)).toISOString(), who, points, title });
  it("um ponto ou zero não é demérito; um a menos é", () => {
    const r = report({ calendars: [], scoreOn: true, score: { entries: [entry("Ana", 1), entry("Ana", 0), entry("Beto", -1, "Toalha")] } });
    assert.deepEqual([r.demeritos, r.resumo.demeritosTotal, r.resumo.pontosTotal], [[{ nome: "Toalha", vezes: 1 }], 1, 0]);
  });
  it("a frase: zero não é negativo, e cinco pontos de diferença ainda é disputa apertada", () => {
    const say = (a, b) => sentenceOfPoints([{ nome: "Ana", pontos: a }, { nome: "Beto", pontos: b }]).frase;
    assert.match(say(3, 0), /^Disputa apertada: Ana com 3 e Beto com 0/);
    assert.match(say(3, -1), /^Beto ficou negativo/);
    assert.match(say(20, 15), /^Disputa apertada/);
    assert.match(say(20, 14), /^Ana está na frente, com 20 pontos; Beto tem 14/);
    assert.match(say(100, 90), /^Disputa apertada/, "ou um décimo do primeiro");
    assert.match(say(100, 89), /^Ana está na frente/);
  });
});

describe("As atrasadas por cômodo", () => {
  const late = (name, rooms, more = {}) => ({ kind: "rotina", cal: HOME, summary: name, late: 1, rooms, ...more });
  const ix = (routines, maint = []) => ({ catalog: [{ kind: "rotina", cal: HOME, rooms: ["Sala"] }], routines, maint });
  it("os cômodos em ordem de quanto falta e de nome, e o sem cômodo no fim, mesmo com mais", () => {
    const r = lateByRoom(ix([late("a", []), late("b", []), late("c", []), late("d", ["Sala"]), late("e", ["Quarto"]), late("f", ["Cozinha"]), late("g", ["Cozinha"])]), { agora: NOW });
    assert.deepEqual(r.comodos.map((c) => [c.nome, c.total]), [["Cozinha", 2], ["Quarto", 1], ["Sala", 1], ["Sem cômodo", 3]]);
    assert.match(r.frase, /^Cozinha: 2 de 7 atrasadas\./);
  });
  it("a de hoje, sem atraso, não entra", () => {
    assert.deepEqual(homeLate(ix([late("a", ["Sala"], { late: 0 })]), NOW), []);
    assert.equal(homeLate(ix([late("a", ["Sala"], { late: 0, yesterday: true }), late("b", ["Sala"])]), NOW).length, 2);
  });
  it("o cômodo de uma rotina: o da lista dela ou, sem ela, o da descrição", () => {
    assert.deepEqual(roomsOfKind({ rooms: [], room: "", description: "#rotina\nCômodo: Quarto" }), ["Quarto"]);
    assert.deepEqual(roomsOfKind({ room: "Sala", description: "#rotina" }), ["Sala"]);
  });
});
