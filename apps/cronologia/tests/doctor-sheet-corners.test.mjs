// A folha do médico, nas beiradas: desde quando a pessoa toma, o que está em uso e o que parou, e o desenho do PDF.
import { afterEach, beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { at, isoLocal } from "./helpers.mjs";
import { BOTTOM, LEFT, RIGHT, WIDTH, alt, drawn, forget, near, pages, said, stopPdf, texts, tidy, watchPdf } from "./pdf-layout.mjs";
import { beginnings, dosesOf, pdfSheet, sheetData } from "../rootfs/app/reports/doctor-sheet.js";
import { buildDescription } from "../rootfs/app/services/kinds.js";
import { Pdf } from "../rootfs/app/shared/pdf.js";

const CAL = "calendar.remedios";
const DAY = 86400000;
const NOW = at(2026, 11, 20, 14, 0).getTime();
const day = (n, h = 8, m = 0) => at(2026, 11, 20 + n, h, m);
const dose = (n, more = {}, h = 8, kind = {}) => ({ uid: `d${n}-${h}`, summary: "Losartana", start: isoLocal(day(n, h)), end: isoLocal(day(n, h)), description: buildDescription({ kind: "remedio", who: "Ana", dose: "50 mg", ...kind }), ...more });
const READ = NOW - 200 * DAY;
const sheet = (events, more = {}) => sheetData({ ocorrencias: dosesOf(CAL, events), checks: {}, nomeDoCal: () => "Remédios", quem: "Ana", agora: NOW, lido: READ, ...more });

describe("Desde quando", () => {
  it("só diz o começo quando há folga entre o que foi lido e a primeira dose", () => {
    // de dia em dia: a folga é de um dia, mais um
    const first = day(-10).getTime();
    const since = (read) => sheet([dose(-10), dose(-9), dose(0)].slice(0, 2).concat(dose(-8), dose(0)), { lido: read }).emUso[0].desde;
    const gap = 8 * DAY; // entre a de 12 e a de 20 de novembro
    assert.equal(since(first - gap - DAY), "", "pode ter começado antes do que se leu");
    assert.equal(since(first - gap - DAY - 1), "2026-11-10");
  });
  it("uma dose só não é começo; duas já são", () => {
    assert.equal(sheet([dose(0)]).emUso[0].desde, "");
    assert.equal(sheet([dose(-1), dose(0)]).emUso[0].desde, "2026-11-19");
  });
  it("o que começa hoje entra no gráfico das medidas, e o que começa amanhã não", () => {
    const starts = (n) => beginnings({ ocorrencias: dosesOf(CAL, [dose(n), dose(n + 1)]), nomeDoCal: () => "", quem: "Ana", lido: READ, hoje: "2026-11-20" }).map((b) => b.desde);
    assert.deepEqual([starts(0), starts(1)], [["2026-11-20"], []]);
  });
  it("sem dizer o que foi lido, vale um ano", () => {
    const events = [dose(-300), dose(-299), dose(0), dose(1)];
    assert.equal(sheetData({ ocorrencias: dosesOf(CAL, events.slice(0, 2)), checks: {}, nomeDoCal: () => "", quem: "Ana", agora: NOW, dias: 365 }).parou[0].desde, "2026-01-24");
    assert.equal(sheetData({ ocorrencias: dosesOf(CAL, [dose(-364), dose(-363)]), checks: {}, nomeDoCal: () => "", quem: "Ana", agora: NOW, dias: 365 }).parou[0].desde, "", "perto demais do começo do que se leu");
  });
});

describe("Em uso e parou", () => {
  it("a que tem dose hoje está em uso; a que acabou ontem parou", () => {
    const names = (s) => [s.emUso.map((m) => m.nome), s.parou.map((m) => m.nome)];
    assert.deepEqual(names(sheet([dose(0)])), [["Losartana"], []]);
    assert.deepEqual(names(sheet([dose(-1)])), [[], ["Losartana"]]);
  });
  it("parou no primeiro dia do período ainda aparece; um dia antes, não", () => {
    // 30 dias até 20 de novembro: desde 22 de outubro
    const s = (n) => sheet([dose(n, {}, 8)], { dias: 30 });
    assert.equal(s(-29).de, "2026-10-22");
    assert.deepEqual([s(-29).parou.length, s(-30).parou.length], [1, 0]);
  });
  it("as notas são as da dose mais nova, e os horários os de hoje em diante", () => {
    const list = [dose(3, {}, 20, { notes: "Com o jantar" }), dose(0, {}, 8, { notes: "Em jejum" }), dose(-5, {}, 12, { notes: "Antiga" })];
    const [m] = sheet(list).emUso;
    assert.deepEqual([m.notas, m.horarios], ["Com o jantar", ["08:00", "20:00"]]);
  });
  it("as doses contam do primeiro dia com marcas, e só diz isso quando ele é depois do começo do período", () => {
    const since = (marcasDesde) => sheet([dose(0), dose(-1), dose(-29)], { dias: 30, marcasDesde });
    assert.equal(since("2026-10-22").contaDesde, "");
    assert.equal(since("2026-10-23").contaDesde, "2026-10-23");
    assert.deepEqual([since("2026-10-22").emUso[0].previstas, since("2026-10-23").emUso[0].previstas], [3, 2]);
  });
});

describe("O PDF", () => {
  beforeEach(watchPdf);
  afterEach(stopPdf);
  const medicine = (more = {}) => ({ nome: "Losartana", dose: "50 mg", horarios: ["08:00", "20:00"], repete: ["todo dia"], notas: "", desde: "2026-10-01", tomadas: 9, previstas: 10, pct: 90, ...more });
  const weight = (n, v) => ({ t: "peso", v, em: day(n, 7, 30).toISOString() });
  const data = (more = {}) => ({ quem: "Ana", de: "2026-10-22", ate: "2026-11-20", dias: 30, fora: [], contaDesde: "", medidas: [], comecos: [], emUso: [], parou: [], ...more });
  const draw = (more) => pdfSheet(data(more), { now: new Date(NOW) });
  const long = "Tomar com um copo cheio de água, longe do leite e do café, e esperar meia hora antes de comer qualquer coisa; se esquecer, tomar assim que lembrar, menos perto da próxima. ";

  it("o título diz o que há na folha", () => {
    const title = (more) => (forget(), draw(more), texts().find((t) => t.size === 19).text);
    assert.equal(title({ emUso: [medicine()] }), "Remédios de Ana");
    assert.equal(title({ emUso: [medicine()], medidas: [{ t: "peso", lista: [weight(0, 70)] }] }), "Saúde de Ana");
    assert.equal(title({ medidas: [{ t: "peso", lista: [weight(0, 70)] }] }), "Medidas de Ana");
    assert.equal(title({}), "Remédios de Ana");
    assert.ok(said("Nenhum remédio em uso."));
    tidy();
  });

  it("o remédio: o nome e a conta na mesma linha, as horas e as notas embaixo, e o seguinte logo depois", () => {
    draw({ emUso: [medicine(), medicine({ nome: "Cálcio", dose: "", notas: "Em jejum", desde: "2026-12-01", tomadas: 7, pct: 70 }), medicine({ nome: "Zinco", previstas: 0 })] });
    const [name, count] = [said("Losartana · 50 mg"), said("9 de 10 doses (90%)")];
    assert.deepEqual([name.x, name.base], [LEFT, count.base]);
    near(count.x + count.w, RIGHT);
    const when = said("08:00, 20:00 · todo dia · desde 01/10/2026");
    assert.ok(when.base > name.base + 9 && when.base < name.base + 20);
    assert.ok(said("08:00, 20:00 · todo dia · começa em 01/12/2026"), "o que ainda vai começar");
    near(said("Em jejum").base - texts().find((t) => t.text.includes("começa em")).base, 13, "a nota", 1);
    near(said("Zinco · 50 mg").base - said("Cálcio").base, 14 + 2 * 13 + 12, "de um ao outro", 3.1);
    assert.ok(!texts().some((t) => t.text.includes("de 0 doses")));
    assert.ok(said("Doses tomadas: as marcadas no CronologIA no período.").base > said("Zinco · 50 mg").base + 20);
    const rule = drawn().find((m) => m.op === "line" && m.w > 400);
    near(rule.w, WIDTH);
    tidy();
  });

  it("o nome comprido desce, sem encostar na conta, e os recados de cima ficam um embaixo do outro", () => {
    draw({ fora: Array.from({ length: 14 }, (_, i) => `Calendário da escola ${i}`), contaDesde: "2026-11-01", emUso: [medicine({ nome: "Remédio de nome muito comprido, que não cabe em uma linha só do papel e por isso desce para a de baixo" })] });
    const header = drawn().find((m) => m.h === 74);
    const title = said("Em uso");
    const outside = texts().filter((t) => t.size === 10 && t.bold && t.x === LEFT && t.base < title.base);
    assert.ok(outside.length >= 2 && outside[0].text.startsWith("Falta o que está em") && outside.at(-1).text.endsWith("não respondeu."));
    outside.forEach((t, i) => assert.ok(t.base > (i ? outside[i - 1].base + 11 : header.y + header.h + 10)));
    const since = texts().find((t) => t.text.startsWith("As doses contam desde 01/11/2026"));
    assert.ok(since.base > outside.at(-1).base + 15 && since.base < title.base - 20);
    const names = texts().filter((t) => t.size === 11);
    assert.ok(names.length >= 2 && names[0].text.startsWith("Remédio de nome"));
    names.slice(1).forEach((t, i) => near(t.base - names[i].base, 14, "a linha do nome", 1));
    const count = said("9 de 10 doses (90%)");
    for (const t of names) assert.ok(t.x + t.w < count.x - 8);
    tidy();
  });

  it("cada título com a linha dele, e o que vem depois embaixo dela", () => {
    draw({ medidas: [{ t: "peso", lista: [weight(0, 70)] }] });
    const check = (title, next) => {
      const rule = drawn().find((m) => m.op === "line" && m.w > 400 && m.y > title.base);
      assert.deepEqual([rule.x, rule.h], [LEFT, 0]);
      near(rule.w, WIDTH);
      assert.ok(rule.y < title.base + 15);
      assert.ok(next.base > rule.y + 10 && next.base < rule.y + 25, next.text);
    };
    check(said("Peso (kg)"), texts().find((t) => /07:30/.test(t.text)));
    forget();
    draw({});
    check(said("Em uso"), said("Nenhum remédio em uso."));
    assert.ok(said("Doses tomadas: as marcadas no CronologIA no período.").base > said("Nenhum remédio em uso.").base + 15);
  });

  it("a conta fica verde a partir de 80%", () => {
    const fills = [];
    const original = Pdf.prototype.text;
    Pdf.prototype.text = function (x, y, text, o = {}) {
      if (/doses \(/.test(text)) fills.push(o.color);
      return original.call(this, x, y, text, o);
    };
    draw({ emUso: [medicine({ pct: 80 }), medicine({ pct: 79 })] });
    Pdf.prototype.text = original;
    assert.deepEqual(fills, ["#2E7D32", "#C62828"]);
  });

  it("as notas compridas param, e a folha diz onde está o resto", () => {
    draw({ emUso: [medicine({ notas: long.repeat(60) })] });
    assert.ok(said("(O resto está no CronologIA.)").page === 1, "uma nota sem fim não enche a folha");
    assert.equal(texts().filter((t) => t.size === 9.5 && t.x === LEFT && t.base > said("Losartana · 50 mg").base && t.base < BOTTOM).length, 1 + 40, "a hora e quarenta linhas de nota");
    forget();
    draw({ emUso: [medicine({ notas: long.repeat(6) }), medicine({ nome: "Cálcio" })] });
    const rows = texts().filter((t) => t.size === 9.5 && t.x === LEFT && t.base > 200 && t.base < said("Cálcio · 50 mg").base);
    const notes = rows.slice(rows.findIndex((r) => r.text.startsWith("Tomar")));
    assert.ok(notes.length > 5 && notes.at(-1).text.endsWith("próxima."), "a que cabe vai inteira");
    notes.slice(1).forEach((r, i) => near(r.base - notes[i].base, 13, "a linha da nota", 1));
    tidy();
  });

  it("os recados de cima, com mais de uma linha, e as páginas: nada cortado nem em cima do outro", () => {
    for (let extra = 0; extra < 14; extra++) {
      forget();
      const many = Array.from({ length: 8 + extra }, (_, i) => medicine({ nome: i % 3 ? `Remédio ${i}` : `Remédio de nome muito comprido, que não cabe em uma linha só do papel, número ${i}`, notas: i % 4 ? "" : long.repeat(1 + (extra % 3)) }));
      draw({
        fora: Array.from({ length: 9 }, (_, i) => `Calendário da escola ${i}`), contaDesde: "2026-11-01", emUso: many, parou: [medicine({ nome: "Antigo" })],
        medidas: [{ t: "peso", lista: Array.from({ length: 12 }, (_, i) => weight(i - 12, 70 + (i % 4))) }], comecos: Array.from({ length: 1 + (extra % 5) }, (_, i) => ({ nome: `Remédio ${i}`, desde: `2026-11-${10 + i}` })),
      });
      assert.ok(pages() >= 2);
      const list = drawn().filter((m) => !m.outside && m.y < BOTTOM);
      const words = list.filter((m) => m.op === "text");
      words.forEach((a, i) => {
        assert.ok(a.x >= LEFT - 0.1 && a.x + a.w <= RIGHT + 0.1, a.text);
        assert.ok(a.y >= LEFT && a.y + a.h <= BOTTOM + 1, `${a.text} no pé`);
        for (const b of words.slice(i + 1)) assert.ok(a.page !== b.page || a.x >= b.x + b.w - 0.1 || b.x >= a.x + a.w - 0.1 || a.y >= b.y + b.h - 0.1 || b.y >= a.y + a.h - 0.1, `«${a.text}» em cima de «${b.text}»`);
      });
      for (const p of [2, 3].filter((n) => n <= pages())) {
        const top = drawn().find((m) => m.outside && m.page === p && m.op === "text" && m.text === "Saúde de Ana");
        assert.ok(top.x === LEFT && top.y >= LEFT);
        const first = words.filter((m) => m.page === p).sort((a, b) => a.y - b.y)[0];
        assert.ok(first.y > top.base && first.y < top.base + 45);
      }
    }
  });

  it("o gráfico do peso: as linhas da escala, os pontos no lugar deles e a linha cinza de quem começou", () => {
    // de 70 a 73 em quatro dias: 70 embaixo, 73 em cima
    draw({ medidas: [{ t: "peso", lista: [weight(-4, 70), weight(-2, 73), weight(0, 71)] }], comecos: [{ nome: "Losartana", desde: "2026-11-18" }] });
    assert.match(alt(), /^Gráfico: Peso, 3 medidas, de 16\/11\/2026 a 20\/11\/2026$/);
    const [left, width, height] = [LEFT + 34, WIDTH - 40, 92];
    const scale = drawn().filter((m) => m.op === "line" && m.width === 0.6 && m.y < BOTTOM);
    for (const l of scale) assert.deepEqual([l.x, l.h], [left, 0]);
    for (const l of scale) near(l.w, width, "a linha da escala");
    near(Math.max(...scale.map((l) => l.y)) - Math.min(...scale.map((l) => l.y)), height, "a altura do gráfico");
    const numbers = texts().filter((t) => t.size === 8.5 && t.align === "right" && /^\d+$/.test(t.text));
    assert.equal(numbers.length, scale.length);
    numbers.forEach((t, i) => {
      assert.ok(t.x >= LEFT && t.x + t.w < left, "o número antes da linha");
      assert.ok(Math.abs((t.y + t.h / 2) - scale[i].y) < 3, "na altura dela");
    });
    const top = scale.find((_, i) => numbers[i].text === "73").y, bottom = scale.find((_, i) => numbers[i].text === "70").y;
    const dots = drawn().filter((m) => m.op === "rect" && Math.abs(m.w - 3.6) < 0.01).map((m) => [m.x + m.w / 2, m.y + m.h / 2]);
    assert.equal(dots.length, 3);
    near(dots[0][0], left);
    near(dots[1][0], left + width / 2, "dois dias de quatro: no meio");
    near(dots[2][0], left + width);
    near(dots[0][1], bottom, "70");
    near(dots[1][1], top, "73");
    near(dots[2][1], bottom - (bottom - top) / 3, "71");
    const path = drawn().find((m) => m.op === "path" && m.points.length === 3).points;
    path.forEach(([x, y], i) => (near(x, dots[i][0]), near(y, dots[i][1])));
    const mark = drawn().find((m) => m.op === "line" && m.w === 0 && m.h > 50);
    // começou ao meio-dia do dia 18: 52h30 depois da primeira, de 96 horas
    near(mark.x, left + (width * 52.5) / 96, "a linha cinza");
    assert.ok(mark.y <= top && mark.y + mark.h >= bottom);
    const [from, to] = ["16/11/2026", "20/11/2026"].map((t) => texts().filter((m) => m.text === t && m.size === 8.5).at(-1));
    assert.ok(from.x === left && from.y > bottom && from.base === to.base);
    near(to.x + to.w, left + width);
    assert.ok(said("Linha cinza em 18/11/2026: começou Losartana").base > from.base + 8);
    const cells = texts().filter((t) => /^\d\d\/11\/2026 07:30/.test(t.text));
    assert.deepEqual(cells.map((t) => t.text.replace(/\s+/g, " ")), ["20/11/2026 07:30 71 kg", "18/11/2026 07:30 73 kg", "16/11/2026 07:30 70 kg"]);
    cells.forEach((t, i) => (near(t.x, LEFT + (i * WIDTH) / 3, "em três colunas"), assert.equal(t.base, cells[0].base)));
  });

  it("os números das medidas: três por linha, uma linha embaixo da outra", () => {
    draw({ medidas: [{ t: "peso", lista: Array.from({ length: 7 }, (_, i) => weight(i - 7, 70 + i)) }] });
    const cells = texts().filter((t) => /07:30/.test(t.text));
    assert.equal(cells.length, 7);
    near(cells[3].base - cells[0].base, 15, "a linha", 1);
    assert.deepEqual([cells[3].x, cells[6].x], [cells[0].x, cells[0].x]);
    assert.equal(cells[5].base, cells[3].base);
  });
});
