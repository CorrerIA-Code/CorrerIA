// Os cantos dos modelos e do Agora: 1 ponto, a dose da meia-noite, o dia da saída e o da volta, o Feito em parte de dias atrás, o que fica anotado como
// aberto, a ordem das rotinas e tudo o que a lista de Mais › Rotinas leva. Com o relógio parado numa quarta-feira. Casa inventada.
import { at, isoLocal, addDaysYmd } from "./helpers.mjs";
import { describe, it, afterEach } from "node:test";
import assert from "node:assert/strict";
import {
  buildIndex, occurrenceKey, buildDescription, parseKind, useDayParts, periodInfo, isSmallHours, maintSkip, cleanAway, sameThing, waitDevice, oncePast, recreatedFrom, oneMoreTime,
  awayOn, partIdOf, fromAnother, partsRest, medsList, personCalendar,
} from "../rootfs/app/services/kinds.js";

const NOW = at(2026, 11, 4, 14).getTime();
const TODAY = "2026-11-04";
const CAL = "calendar.casa";
const day = (n) => addDaysYmd(TODAY, n);
const ev = (summary, start, end, k, raw = {}) => ({ cal: CAL, raw: { uid: `u-${summary}`, summary, start, end, description: buildDescription(k), ...raw } });
/** O dia todo, n dias depois de hoje. */
const allDay = (summary, n, k, raw) => ev(summary, day(n), day(n + 1), k, raw);
/** Uma hora a partir de h, n dias depois de hoje. */
const timed = (summary, n, h, k, raw) => ev(summary, isoLocal(at(2026, 11, 4 + n, h)), isoLocal(at(2026, 11, 4 + n, h + 1)), k, raw);
const keyOf = (o) => occurrenceKey(o.cal, o.raw);
const when = (n, h = 10, m = 0) => at(2026, 11, 4 + n, h, m).toISOString();
const index = (occurrences, more = {}) => buildIndex({ occurrences, now: NOW, ...more });
const ROUTINE = { kind: "rotina", points: 5 };
const MED = { kind: "remedio", dose: "1 comprimido", who: "Ana" };
const DAILY = { rrule: "FREQ=DAILY" };

describe("o que vai escrito no evento", () => {
  it("1 ponto é 1 ponto, na rotina e na manutenção, e 1 km também vai", () => {
    assert.equal(parseKind(buildDescription({ kind: "rotina", points: 1 })).points, 1);
    const m = parseKind(buildDescription({ kind: "manutencao", every: { n: 1, unit: "anos" }, points: 1, km: 1, carro: "Fusca" }));
    assert.deepEqual([m.points, m.km, m.carro], [1, 1, "Fusca"]);
  });
  it("o resto de uma rotina de 1 ponto é 1", () => {
    assert.deepEqual([partsRest(1, null), partsRest(0, null), partsRest(10, { list: [{ points: 4 }, { points: 1 }] })], [1, 0, 5]);
  });
});

describe("as partes do dia que a casa mudou", () => {
  afterEach(() => useDayParts(null));
  it("a hora de sempre que já é da parte seguinte não vale: vale a que começa a parte", () => {
    useDayParts({ manha: "05:00", tarde: "09:00", noite: "22:00" });
    assert.equal(periodInfo("manha").at, "05:00");
    assert.deepEqual(periodInfo("noite").span, ["22:00", "23:59"], "nunca um evento sem duração, ou que acaba antes de começar");
  });
  it("na hora em que a manhã começa já não é madrugada", () => {
    useDayParts({ manha: "05:00", tarde: "12:00", noite: "18:00" });
    assert.deepEqual([isSmallHours("04:59"), isSmallHours("05:00")], [true, false]);
  });
});

describe("pular uma manutenção", () => {
  it("a seguinte cai bem hoje: vai para um intervalo depois de hoje", () => {
    const k = { kind: "manutencao", every: { n: 7, unit: "dias" } };
    const skip = (n) => maintSkip(allDay("Filtro", n, k).raw, parseKind(buildDescription(k)), new Date(NOW)).start;
    assert.deepEqual([skip(-7), skip(-6)], [day(7), day(1)]);
  });
});

describe("os dias fora", () => {
  it("um dia só vale, e até um ano; datas que não existem, ou escritas de outro jeito, não", () => {
    assert.deepEqual(cleanAway({ from: TODAY, to: TODAY }), { from: TODAY, to: TODAY });
    assert.ok(cleanAway({ from: "2026-01-01", to: addDaysYmd("2026-01-01", 366) }));
    assert.equal(cleanAway({ from: "2026-01-01", to: addDaysYmd("2026-01-01", 367) }), null);
    for (const bad of ["2026-1-5", "2026-13-05", "2026-02-31", "", 20260105]) {
      assert.equal(cleanAway({ from: bad, to: "2027-01-05" }), null, `de ${bad}`);
      assert.equal(cleanAway({ from: "2025-12-20", to: bad }), null, `até ${bad}`);
    }
  });
  it("o dia da saída e o da volta contam; a véspera e o dia seguinte, não", () => {
    const away = { from: day(1), to: day(3) };
    assert.deepEqual([0, 1, 2, 3, 4].map((n) => awayOn(away, day(n))), [false, true, true, true, false]);
  });
  it("a que venceu no último dia fora conta o atraso a partir da volta", () => {
    const k = { ...ROUTINE, after: { n: 3, unit: "dias" } };
    const late = (n) => index([allDay("Regar", n, k)], { away: { from: day(-10), to: day(-3) } }).routines[0].late;
    assert.deepEqual([late(-3), late(-4), late(-2), late(-1)], [2, 2, 2, 1]);
  });
});

describe("duas coisas iguais", () => {
  it("dois compromissos do mesmo nome e hora com observações diferentes não são o mesmo", () => {
    const e = (description, more) => ({ summary: "Consulta", start: `${TODAY}T09:00:00-03:00`, description, ...more });
    assert.equal(sameThing(e("Levar os exames"), e("Levar a carteirinha")), false);
    assert.equal(sameThing(e("Levar os exames"), e("Levar os exames")), true);
    assert.equal(sameThing(e("", { start: TODAY }), e("", { start: `${TODAY}T00:00:00-03:00` })), false, "o dia todo não é a meia-noite");
  });
  it("a cópia só é cópia pelos dias em que foi feita: duas rotinas com dias diferentes aparecem as duas", () => {
    const of = (uid, n, history) => allDay("Aspirar", n, { ...ROUTINE, after: { n: 3, unit: "dias" }, history }, { uid });
    const shown = (...l) => index(l).routines.map((r) => r.uid).sort();
    assert.deepEqual(shown(of("a", -2, ["2026-10-01"]), of("b", -1, ["2026-10-20"])), ["a", "b"]);
    assert.deepEqual(shown(of("a", -2, ["2026-10-01"]), of("b", -1, ["2026-10-20", "2026-10-01"])), ["b"]);
    // os 8 dias que o histórico guarda: o de antes de todos é cópia; o que cai entre o último e o penúltimo, não
    const eight = ["2026-10-30", "2026-10-27", "2026-10-24", "2026-10-21", "2026-10-18", "2026-10-15", "2026-10-12", "2026-10-05"];
    assert.deepEqual(shown(of("a", -2, ["2026-10-08"]), of("b", -1, eight)), ["a", "b"]);
    assert.deepEqual(shown(of("a", -2, ["2026-10-02"]), of("b", -1, eight)), ["b"]);
  });
  it("a manutenção que o Google criou de novo é reconhecida pelo dia em que foi feita; uma rotina do mesmo nome, não", () => {
    const c = { kind: "manutencao", moved: { recreated: true, summary: "Filtro", cal: CAL, day: TODAY, who: "Ana", next: day(30) } };
    const raw = { uid: "novo", summary: "Filtro", start: day(30) };
    assert.equal(recreatedFrom(c, CAL, raw, { kind: "manutencao", who: "Ana", history: [TODAY] }), true);
    assert.equal(recreatedFrom(c, CAL, raw, { kind: "rotina", who: "Ana", after: { n: 30, unit: "dias" }, history: [TODAY] }), false);
  });
  it("a parte de outra rotina do mesmo nome: outro evento e outra pessoa, ou outro lugar", () => {
    const [mine, sameEvent, samePerson, other] = [{ de: "c|1", quem: "ana|" }, { de: "c|1", quem: "beto|" }, { de: "c|2", quem: "ana|" }, { de: "c|2", quem: "beto|" }];
    assert.deepEqual([mine, sameEvent, samePerson, other].map((p) => fromAnother(p, mine)), [false, false, false, true]);
  });
  it("a parte da «Só uma vez» fica na vez dela; a da que volta depois de feita, no nome", () => {
    const raw = { uid: "u1", summary: "Armário" };
    assert.equal(partIdOf(CAL, raw, { kind: "rotina" }, "chave"), "chave");
    assert.equal(partIdOf(CAL, raw, { kind: "rotina", after: { n: 3, unit: "dias" } }, "chave"), `${CAL}|name:Armário`);
  });
});

describe("a rotina que espera um aparelho", () => {
  it("só no dia em que ele terminou; a de uma data só, daquele dia em diante", () => {
    const k = { espera: [TODAY] };
    assert.deepEqual([-1, 0, 1].map((n) => waitDevice(k, day(n))), [true, false, true]);
    assert.deepEqual([-1, 0, 1].map((n) => waitDevice(k, day(n), true)), [false, false, true]);
    assert.equal(waitDevice({}, TODAY), false);
  });
});

describe("a marca de outra vez", () => {
  it("nos 15 primeiros minutos ainda é a mesma; depois, outra", () => {
    const c = (min) => ({ moved: { day: day(-1) }, at: new Date(NOW - min * 60000).toISOString() });
    assert.deepEqual([14, 15.5, 60].map((m) => oneMoreTime(c(m), NOW)), [false, true, true]);
  });
});

describe("a «Só uma vez» que ficou para trás", () => {
  const old = allDay("Armário", -2, ROUTINE);
  const past = (o, more) => oncePast({ occurrences: [o], now: NOW, ...more }).get(o.raw);
  it("a de hoje ainda não é de antes, também quando se pede a que está em curso", () => {
    assert.equal(past(allDay("Hoje", 0, ROUTINE), { emCurso: true }), undefined);
    assert.equal(past(ev("Obra", day(-1), day(2), ROUTINE), { emCurso: true }), true);
  });
  it("o resto de uma parte de ontem está por fazer; a parte feita hoje aparece feita, e a feita ontem não volta", () => {
    const key = keyOf(old);
    const parts = { [key]: { done: 0.5, list: [] } };
    assert.equal(past(old, { checks: { [key]: { part: {}, at: when(-1) } }, parts }), true);
    assert.equal(past(old, { checks: { [key]: { part: {}, at: when(0) } }, parts }), false);
    assert.equal(past(old, { checks: { [key]: { at: when(-1) } }, parts }), undefined);
    assert.equal(past(old, { checks: { [key]: { part: {}, at: when(-1) } } }), undefined, "sem a parte guardada, não há resto");
  });
});

describe("o Agora: os remédios", () => {
  it("a dose da meia-noite de amanhã não é de hoje, e a de hoje é; na hora certa, é agora", () => {
    const ix = index([timed("Amanhã", 1, 0, MED), timed("Hoje", 0, 0, MED), timed("Já", 0, 14, MED)]);
    assert.deepEqual(ix.meds.map((m) => [m.summary, m.state]), [["Hoje", "atrasado"], ["Já", "agora"]]);
  });
});

describe("o Agora: as rotinas", () => {
  it("a pulada hoje que volta amanhã aparece pulada", () => {
    const o = allDay("Regar", 1, { ...ROUTINE, after: { n: 1, unit: "dias" } });
    const mark = { skipped: true, at: when(0), moved: { cal: CAL, uid: o.raw.uid, day: TODAY } };
    assert.deepEqual(index([o], { checks: { "calendar.casa|x|y": mark } }).routines.map((r) => r.done), [mark]);
  });
  it("com duas marcas do mesmo evento hoje, vale a última", () => {
    const o = allDay("Regar", 3, { ...ROUTINE, after: { n: 3, unit: "dias" } });
    const mark = (h, by) => ({ at: when(0, h), by, moved: { cal: CAL, uid: o.raw.uid, day: TODAY } });
    const ix = index([o], { checks: { "c|meio": mark(10, "Beto"), "c|tarde": mark(12, "Ana"), "c|cedo": mark(8, "Davi") } });
    assert.deepEqual(ix.routines.map((r) => [r.key, r.done.by]), [["c|tarde", "Ana"]]);
  });
  it("o resto de um Feito em parte continua por fazer por uma semana, com os pontos e quem já fez", () => {
    const shown = (n) => {
      const o = allDay("Garagem", n, { ...ROUTINE, points: 10 }, { ...DAILY, recurrence_id: day(n) });
      const key = keyOf(o);
      const parts = { [key]: { done: 0.6, list: [{ points: 2, by: "Ana" }, { points: 4, by: "Beto" }] } };
      return index([o], { checks: { [key]: { part: {}, by: "Ana", at: when(n) } }, parts }).routines;
    };
    for (const n of [-2, -7]) {
      const [r] = shown(n);
      assert.deepEqual([r.done, r.yesterday, r.part], [null, true, { done: 0.6, points: 6, by: ["Ana", "Beto"] }], String(n));
    }
    assert.deepEqual(shown(-8), []);
  });
  it("os cômodos e os equipamentos vão na linha", () => {
    const [r] = index([allDay("Limpar", 0, { ...ROUTINE, rooms: ["Sala", "Quarto"], equips: ["Aspirador"] }, DAILY)]).routines;
    assert.deepEqual([r.rooms, r.equips], [["Sala", "Quarto"], ["Aspirador"]]);
  });
  it("as atrasadas primeiro, mesmo por um dia só; depois as do dia todo, e as com hora pela hora", () => {
    const ix = index([timed("Com hora, 16h", 0, 16, ROUTINE, DAILY), timed("Com hora, 9h", 0, 9, ROUTINE, DAILY), allDay("Dia todo", 0, ROUTINE, DAILY), timed("Atrasada", -1, 9, { ...ROUTINE, after: { n: 2, unit: "dias" } }), timed("De ontem", -1, 8, ROUTINE, DAILY), allDay("Em dia", 0, { ...ROUTINE, after: { n: 2, unit: "dias" } })]);
    assert.deepEqual(ix.routines.map((r) => r.summary), ["De ontem", "Atrasada", "Dia todo", "Em dia", "Com hora, 9h", "Com hora, 16h"]);
  });
  it("uma rotina que reveza, sem as vezes contadas, não derruba o Agora", () => {
    const [r] = index([allDay("Louça", 0, { ...ROUTINE, reveza: ["Ana", "Beto"] }, DAILY)]).routines;
    assert.deepEqual([r.summary, r.who], ["Louça", ""]);
  });
});

describe("o que fica anotado como aberto", () => {
  it("com mais de 70 dias, a «Só uma vez» e a conta por fazer; antes disso, ou a que se repete, não", () => {
    const abertas = (o, more) => Object.keys(index([o], more).abertas).length;
    const BILL = { kind: "conta", value: 100 };
    for (const k of [ROUTINE, BILL]) assert.deepEqual([-75, -65, -1].map((n) => abertas(allDay("X", n, k))), [1, 0, 0], k.kind);
    const o = allDay("X", -75, ROUTINE);
    assert.equal(abertas(o, { checks: { [keyOf(o)]: { at: when(0) } } }), 0, "a feita hoje");
    const rest = allDay("X", -75, ROUTINE, { ...DAILY, recurrence_id: day(-75) });
    assert.equal(abertas(rest), 0, "a que se repete");
  });
});

describe("a lista de Mais › Rotinas", () => {
  it("a de todo dia mostra a próxima vez, que é a de hoje e não a de ontem", () => {
    const ix = index([allDay("Louça", -1, ROUTINE, DAILY), allDay("Louça", 0, ROUTINE, DAILY), allDay("Louça", 1, ROUTINE, DAILY)]);
    assert.deepEqual(ix.catalog.map((r) => [r.next, r.late]), [[TODAY, false]]);
  });
  it("cada linha leva tudo o que a janela edita", () => {
    const of = (k) => index([allDay("X", 1, k)]).catalog[0];
    const r = of({ ...ROUTINE, points: 7, after: { n: 2, unit: "semanas" }, rooms: ["Sala", "Quarto"], equips: ["Aspirador", "Rodo"], skipHolidays: true, period: "noite" });
    assert.deepEqual([r.points, r.after, r.room, r.rooms, r.equip, r.equips, r.skipHolidays, r.period], [7, { n: 2, unit: "semanas" }, "Sala", ["Sala", "Quarto"], "Aspirador", ["Aspirador", "Rodo"], true, "noite"]);
    const m = of({ kind: "manutencao", every: { n: 1, unit: "anos" }, km: 10000, carro: "Fusca", kmFeita: 42000 });
    assert.deepEqual([m.every, m.km, m.carro, m.kmFeita], [{ n: 1, unit: "anos" }, 10000, "Fusca", 42000]);
  });
  it("a de uma vez só não se junta com uma série do mesmo nome que já tem fim", () => {
    const ix = index([allDay("Louça", 0, ROUTINE, { rrule: "FREQ=DAILY;UNTIL=20261110", uid: "serie" }), allDay("Louça", 3, ROUTINE, { uid: "uma-vez" }), allDay("Zelar", 1, ROUTINE)]);
    assert.deepEqual(ix.catalog.map((r) => r.uid), ["serie", "uma-vez", "u-Zelar"]);
  });
  it("do mesmo nome, pela próxima data, e no mesmo dia pela hora", () => {
    const ix = index([timed("Louça", 2, 8, ROUTINE, { uid: "c" }), timed("Louça", 1, 20, ROUTINE, { uid: "b" }), timed("Louça", 1, 9, ROUTINE, { uid: "a" })]);
    assert.deepEqual(ix.catalog.map((r) => r.uid), ["a", "b", "c"]);
  });
  it("os remédios para o EconomIA: a dose é a da primeira linha que diz uma", () => {
    const c = (dose) => ({ kind: "remedio", summary: "Cálcio", dose });
    assert.deepEqual(medsList([c(""), c("1 comprimido"), c("2 comprimidos")]), [{ nome: "Cálcio", dose: "1 comprimido", vezes: 3 }]);
  });
});

describe("o calendário da pessoa", () => {
  it("um nome de duas letras também acha o dele", () => {
    const cals = [{ id: "calendar.casa", name: "Casa" }, { id: "calendar.jo", name: "Agenda da Jô" }];
    assert.deepEqual(personCalendar("Jô", {}, cals), { id: "calendar.jo", auto: true });
    assert.equal(personCalendar("J", {}, cals), null);
  });
});
