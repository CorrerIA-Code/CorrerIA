// Os cantos do histórico dos gráficos: o dia que falta fechar, o que vale numa cópia que volta, o período de um dia só, as 2 semanas exatas, as
// porcentagens no limite da frase e o que o CorrerIA recebe. Contado à mão; pessoas inventadas.
import { addDaysYmd, makeLog } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { History, historyCharts, indicators, daysSummary, markDay, wholeNames } from "../rootfs/app/data/history.js";
import { homeYear } from "../rootfs/app/services/year.js";
import { buildDescription } from "../rootfs/app/services/kinds.js";

const CAL = "calendar.casa";
const TODAY = "2026-12-02";
const day = (n, from = TODAY) => addDaysYmd(from, n);
const ana = (r, m = 0) => ({ Ana: { r, m } });
const reg = (f, e = f, pes = {}, [t = 0, a = 0, p = 0, min = 0] = []) => ({ e, f, pes, d: { t, a, p, min } });
/** Um histórico: {dia: registro}, com o contador de cada mês. */
function history(days, more = {}) {
  const keys = Object.keys(days).sort();
  const meses = {};
  for (const [d, r] of Object.entries(days)) (meses[d.slice(0, 7)] ||= { [CAL]: reg(0) })[CAL] = r;
  return { versao: 1, desde: keys[0] || "", fechado: keys.at(-1) || "", dias: Object.fromEntries(Object.entries(days).map(([d, r]) => [d, { [CAL]: r }])), meses, ...more };
}
const every = (from, to, r) => Object.fromEntries(Array.from({ length: to - from + 1 }, (_, i) => [day(from + i), r]));
function bank(kept = null) {
  const b = { aoRefazer: [], saved: [], lerSe: () => kept, gravar: (_, v) => void b.saved.push(structuredClone(v)) };
  return b;
}
const open = (kept, options = {}) => {
  const b = bank(kept);
  return { b, h: new History({ banco: b, log: makeLog(), options: () => options }) };
};

describe("fechar os dias", () => {
  it("falta só o dia de ontem: é ele que fecha; em dia, nada", () => {
    assert.deepEqual(open(history({ [day(-2)]: reg(1) })).h.falta(TODAY), [day(-1), day(-1)]);
    assert.equal(open(history({ [day(-1)]: reg(1) })).h.falta(TODAY), null);
  });
  it("o dia que passou do prazo sai, e o histórico passa a começar no seguinte, todo dia", () => {
    const { h } = open(history(every(-401, -2, reg(1))), { historico_dias: 400 });
    h.fechar({ [day(-1)]: { [CAL]: reg(1) } }, day(-1), day(-1));
    const { desde, fechado, dias } = h.ler();
    assert.deepEqual([desde, fechado, Object.keys(dias).length, Object.keys(dias).sort()[0]], [day(-400), day(-1), 400, day(-400)]);
  });
  it("o banco refeito recebe o que está na memória; sem nada lido, nada é gravado por cima", () => {
    const { b, h } = open(history({ [day(-1)]: reg(1) }));
    b.aoRefazer.forEach((f) => f());
    assert.deepEqual(b.saved, []);
    h.ler();
    b.aoRefazer.forEach((f) => f());
    assert.deepEqual(b.saved.map((x) => x.fechado), [day(-1)]);
  });
  it("a cópia que volta vale do primeiro ao último dia dela, também nos dias em que ela não tem nada", () => {
    const { h } = open(history(every(-10, -1, reg(1))));
    h.restaurar({ ...history({ [day(-6)]: reg(7) }), desde: day(-8), fechado: day(-4) });
    assert.deepEqual(Object.keys(h.ler().dias).sort(), [-10, -9, -6, -3, -2, -1].map((n) => day(n)));
  });
});

describe("o que conta em cada dia", () => {
  const ROUTINE = { kind: "rotina", points: 5, after: { n: 3, unit: "dias" } };
  const moved = (start, done) => ({ cal: CAL, uid: "u1", start, day: done });
  const count = (checks, calendars = [{ entity_id: CAL, events: [] }]) => daysSummary({ calendars, checks, desde: day(-60), ate: day(-1) });
  it("feita até 30 dias depois de vencer, é do dia em que vencia; 31, do dia em que foi feita", () => {
    assert.equal(markDay("c|u|x", { moved: moved(day(-40), day(-10)) }), day(-40));
    assert.equal(markDay("c|u|x", { moved: moved(day(-41), day(-10)) }), day(-10));
  });
  it("a feita que mudou de dia conta; a pulada, não, nem a de um calendário que não está na conta", () => {
    const mark = (more) => ({ kind: "rotina", by: "Ana", at: `${day(-5)}T12:00:00-03:00`, moved: moved(day(-5), day(-5)), ...more });
    assert.deepEqual(count({ [`${CAL}|u1|a`]: mark() })[day(-5)][CAL], reg(1, 1, ana(1)));
    assert.deepEqual(count({ [`${CAL}|u1|a`]: mark({ skipped: true }) }), {});
    assert.deepEqual(count({ "calendar.outro|u1|a": mark({ moved: { ...moved(day(-5), day(-5)), cal: "calendar.outro" } }) }), {});
  });
  it("a rotina do calendário, por fazer, é esperada e não feita", () => {
    const events = [{ uid: "u1", summary: "Regar", start: day(-5), end: day(-4), description: buildDescription(ROUTINE) }];
    assert.deepEqual(count({}, [{ entity_id: CAL, events }])[day(-5)][CAL], reg(0, 1));
  });
});

describe("os nomes que uma versão antiga cortou", () => {
  const long = "Ana Carolina de Albuquerque Montenegro Filha";
  const cut = long.slice(0, 40).trim();
  it("voltam inteiros, também com o nome em vários dias; dois que começam igual ficam como estão", () => {
    const h = (...names) => ({ dias: Object.fromEntries(names.map((n, i) => [day(-i), { [CAL]: { pes: { [n]: { r: 1, m: 0 } } } }])), meses: {} });
    assert.equal(wholeNames(h(long, long, cut))(cut), long);
    assert.equal(wholeNames(h(long, `${cut}ho`))(cut), cut);
  });
});

describe("os gráficos", () => {
  const charts = (h, from, to, more = {}) => historyCharts(h, { inicio: from, fim: to, hoje: TODAY, ...more });
  const people = (a, b) => reg(a + b, a + b, { Ana: { r: a, m: 0 }, Beto: { r: b, m: 0 } });

  it("um período de um dia só mostra esse dia", () => {
    const h = history(every(-20, -1, people(2, 1)));
    const g = charts(h, day(-1), day(-1));
    assert.deepEqual([g.quemFaz.pessoas.map((p) => p.total), g.quemFaz.serie.length, g.doses.dias.length], [[2, 1], 1, 1]);
  });
  it("com 14 dias o gráfico aparece; com 13, diz quanto falta", () => {
    const of = (n) => charts(history(every(-n, -1, people(2, 1))), day(-n), day(-1)).quemFaz;
    assert.deepEqual([of(14).ainda, of(13).ainda], [false, true]);
    assert.match(of(13).frase, /Até agora, 13 dias\./);
  });
  it("quem mais fez vem primeiro, e no empate, pelo nome", () => {
    const r = reg(9, 9, { Davi: { r: 2, m: 0 }, Beto: { r: 3, m: 2 }, Ana: { r: 1, m: 1 } });
    const g = charts(history(every(-20, -1, r)), day(-20), day(-1));
    assert.deepEqual(g.quemFaz.pessoas.map((p) => p.nome), ["Beto", "Ana", "Davi"]);
  });
  it("com 70% a casa está pesando para um; com menos, está bem dividido", () => {
    const of = (a, b) => charts(history(every(-20, -1, people(a, b))), day(-20), day(-1)).quemFaz;
    assert.deepEqual([of(7, 3).sinal, of(69, 31).sinal], ["ruim", "bom"]);
    assert.match(of(7, 3).frase, /pesando para Ana/);
  });
  it("uma dose atrasada em cada dez ainda não é notícia ruim; mais que isso, é", () => {
    const of = (t, a) => charts(history(every(-20, -1, reg(0, 0, {}, [t, a, 0, a * 40]))), day(-20), day(-1)).doses.sinal;
    assert.deepEqual([of(9, 1), of(8, 1)], ["neutro", "ruim"]);
  });
  it("mais de 100 dias, por mês: no máximo 13 colunas, e o mês que só tem o dia 31 também entra", () => {
    const h = history(every(-500, -1, people(1, 1)));
    const months = (from) => charts(h, from, "2026-11-30").quemFaz.serie.map((b) => [b.rotulo, b.de]);
    assert.deepEqual(months("2026-07-31"), [["jul", "2026-07-31"], ["ago", "2026-08-01"], ["set", "2026-09-01"], ["out", "2026-10-01"], ["nov", "2026-11-01"]]);
    assert.deepEqual([months("2025-10-01").length, months("2025-10-01")[0]], [13, ["nov", "2025-11-01"]]);
  });
  it("o mês contra o de antes: até 2 pontos de diferença é «como»; e «como» com 80% é bom", () => {
    const of = (before, now) => {
      const { mensal } = charts(history({ "2026-10-10": reg(before, 100), "2026-11-30": reg(now, 100) }, { desde: "2026-10-01", fechado: "2026-12-01" }), "2026-10-01", "2026-12-01");
      return [/melhor/.test(mensal.frase) ? "melhor" : /pior/.test(mensal.frase) ? "pior" : "como", mensal.sinal];
    };
    assert.deepEqual([of(50, 52), of(50, 53), of(50, 48), of(50, 47)], [["como", "neutro"], ["melhor", "bom"], ["como", "neutro"], ["pior", "ruim"]]);
    assert.deepEqual([of(80, 80), of(79, 79)], [["como", "bom"], ["como", "neutro"]]);
  });
});

describe("os indicadores para o CorrerIA", () => {
  const items = (h, more = {}) => Object.fromEntries(indicators({ hoje: TODAY, h, ...more }).itens.map((i) => [i.id, i]));
  const done = (f, e, d) => history(every(-20, -1, reg(f, e, {}, d)));
  it("80% do esperado é bom, 60% ainda não é ruim, 59% é", () => {
    assert.deepEqual([[80, 100], [79, 100], [60, 100], [59, 100]].map(([f, e]) => items(done(f, e)).feito_esperado.sinal), ["bom", "neutro", "neutro", "ruim"]);
  });
  it("com 14 dias de histórico não diz mais que está juntando dados", () => {
    const of = (n) => items(history(every(-n, -1, reg(1)))).feito_esperado.detalhe;
    assert.deepEqual([of(14), of(13)], ["14 de 14", "13 de 13 (juntando dados: 13 dias de histórico)"]);
  });
  it("uma dose com atraso em cada dez é neutro; mais que isso, ruim", () => {
    const of = (t, a) => items(done(0, 0, [t, a, 0, 40 * a])).doses_atrasadas.sinal;
    assert.deepEqual([of(9, 1), of(8, 1), of(9, 0)], ["neutro", "ruim", "bom"]);
  });
  it("a rotina com um dia de atraso conta; as contas, de hoje até o 14º dia", () => {
    const bill = (n, more) => ({ due: day(n), value: 10, ...more });
    const ix = { routines: [{ late: 1 }, { late: 0 }, { late: 3, done: {} }], bills: [bill(0), bill(14), bill(15), bill(-1, { overdue: true }), bill(3, { paid: {} })] };
    const i = items(history({}), { ix });
    assert.deepEqual([i.rotinas_atrasadas.valor, i.contas_14_dias.valor, i.contas_14_dias.detalhe, i.contas_atrasadas.valor], [1, 2, "R$ 20,00", 1]);
  });
});

describe("o que a casa fez no ano", () => {
  const now = new Date(2026, 11, 2, 12);
  it("sem histórico nenhum, a página abre vazia", () => {
    const y = homeYear({ h: null, ano: 2026, now });
    assert.deepEqual([y.feito.n, y.pessoas, y.meses, y.mais], [0, {}, {}, []]);
  });
  it("quem fez tantas rotinas quanto manutenções também entra, com a soma", () => {
    assert.deepEqual(homeYear({ h: history({ "2026-10-10": reg(4, 4, { Ana: { r: 2, m: 2 }, Todos: { r: 1, m: 0 } }) }), ano: 2026, now }).pessoas, { Ana: 4 });
  });
  it("o calendário que não responde só aparece no ano em que falta algum dia", () => {
    const h = history({ "2025-12-31": reg(1), "2026-11-20": reg(1) });
    const says = (ano, more) => homeYear({ h: { ...h, ...more }, ano, now, parado: "o calendário Casa não respondeu" }).mais.some((m) => /não respondeu/.test(m));
    assert.deepEqual([says(2026), says(2025), says(2026, { fechado: "2026-12-01" })], [true, false, false]);
  });
});
