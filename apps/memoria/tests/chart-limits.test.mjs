// Os limites das contas dos Gráficos: o dia exato em que um bloco fica parado, quais semanas contam, a hora em que um bloco abriu sozinho e o que sobra
// de um histórico estragado. Os blocos, as folhas e as pessoas são inventados, e o dia de hoje é sempre sábado, 26/12/2026, meio-dia.
import test from "node:test";
import assert from "node:assert/strict";
import { memoriaChartStats, memoryCards, memoryNumbers, memoriaIndicators, reminders7Days, itemKey, histOk, lastWrite, lastWrittenDay } from "../rootfs/app/services/chart-data.js";

const DAY = 86400000;
const NOW = new Date(2026, 11, 26, 12).getTime();
/** Há tantos dias, nesta hora. */
const ago = (days, hour = 12, min = 0) => new Date(2026, 11, 26 - days, hour, min).getTime();
const ymd = (days) => {
  const d = new Date(ago(days));
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
const block = (id, more = {}) => ({ id, name: `Bloco ${id}`, color: "azul", ...more });
const page = (id, blockId, more = {}) => ({ id, block: blockId, text: "Folha", ...more });
const stats = (blocks, pages = [], opts = {}, more = {}) => memoriaChartStats({ blocks, pages, app: {}, ...more }, { now: NOW, ...opts });
const names = (rows) => rows.map((r) => r.nome);

test("o código de um item é o FNV-1a do texto", () => {
  // os valores publicados com o algoritmo para «a» e «foobar»
  assert.equal(itemKey("p1", "a"), `p1:${(0xe40c292c).toString(36)}`);
  assert.equal(itemKey("p1", "foobar"), `p1:${(0xbf9cf968).toString(36)}`);
});

test("um histórico estragado fica só com o que serve", () => {
  const good = ["2026-12-01", "b1"];
  const h = histOk({ edicoes: [good, [5], "x"], marcas: [good, [5], "x", { 0: "2026-12-01" }], checks: null });
  assert.deepEqual([h.edicoes, h.marcas, h.checks], [[good], [good], {}]);
  assert.deepEqual(histOk({ checks: "x" }).checks, {});
  assert.deepEqual(histOk({ checks: { a: 1 } }).checks, { a: 1 });
});

test("a última escrita de um bloco: a folha mudada, a criada ou o próprio bloco", () => {
  assert.equal(lastWrite({ updated: 9 }, [{ created: 100 }, { updated: 50 }]), 100);
  assert.equal(lastWrite({ created: 7 }, []), 7);
  assert.equal(lastWrite({}, []), 0);
});

test("a escrita de um bloco que já saiu conta quando não há filtro de pessoa", () => {
  const hist = { edicoes: [[ymd(2), "apagado", "Ana", 1]] };
  for (const [opts, day] of [[{}, ymd(2)], [{ who: "Ana" }, ""], [{ who: "Ana", ownersOn: false }, ymd(2)], [{ who: "" }, ymd(2)], [{ blocos: new Set(["b1"]) }, ""]]) {
    assert.equal(stats([block("b1")], [], { hist, ...opts }).habito.ultimoDia, day, JSON.stringify(opts));
  }
});

test("quando um bloco fica parado, e quando fica em vermelho", () => {
  const blocks = [9, 10, 20, 21].map((d) => block(`d${d}`, { parado: 10, updated: NOW - d * DAY }));
  const r = stats([...blocks, block("z", { parado: 10, updated: NOW - 21 * DAY, color: "" }), block("a", { parado: 10, updated: NOW - 21 * DAY })]).parados;
  assert.deepEqual(r.map((p) => [p.nome, p.dias, p.ruim, p.cor]), [
    ["Bloco a", 21, true, "azul"], ["Bloco d21", 21, true, "azul"], ["Bloco z", 21, true, "lilas"], ["Bloco d20", 20, false, "azul"], ["Bloco d10", 10, false, "azul"],
  ]);
});

test("os dias escritos: a data que falta não é de 1970, e cada semana tem sete dias", () => {
  const h = stats([block("b1")], [page("p1", "b1", { created: ago(0), updated: 0 })], { hist: { edicoes: [[ymd(6), "b1", "", 2], [ymd(7), "b1", "", 3], [ymd(13), "b1", "", 4], [ymd(14), "b1", "", 50]] } }).habito;
  assert.deepEqual([h.semana, h.semanaAntes], [1 + 2, 3 + 4]);
  assert.deepEqual(h.porMes, { "2026-12": 60 });
});

/** Quantas vezes o bloco abriu sozinho sem nada escrito (null: menos de sete). */
const openings = (b, { pages = [], hist, marks, now } = {}) => {
  const r = stats([{ id: "b1", name: "Bloco b1", ...b }], pages, { hist, ...(now ? { now } : {}) }, { marks }).semEscrita;
  return r.length ? r[0].vezes : null;
};

test("quantas vezes um bloco abriu sozinho sem ninguém escrever", () => {
  // aberto ao meio-dia; escrito há 7 dias, ao meio-dia em ponto: conta do dia seguinte até agora, ao meio-dia
  assert.equal(openings({ times: ["12:00"], created: ago(7) }), 7);
  assert.equal(openings({ times: ["12:00"], created: ago(6) }), null, "seis vezes ainda é pouco");
  // o que se escreveu num dia vale até o fim dele: à meia-noite já abriu de novo
  assert.equal(openings({ times: ["00:00"], created: ago(300) }, { hist: { edicoes: [[ymd(7), "b1", "Ana", 1]] } }), 7);
  assert.equal(openings({ times: ["00:00"], created: ago(300) }, { hist: { marcas: [[ymd(8), "b1"]] } }), 8);
  // a hora e o minuto de verdade: escrito à 1h30, abriu às 2h; escrito às 11h20, abriu às 11h30
  assert.equal(openings({ times: ["02:00"], created: ago(7, 1, 30) }), 8);
  assert.equal(openings({ times: ["11:30"], created: ago(7, 11, 20) }), 8);
  // o bloco é mais novo que a folha que veio para ele
  assert.equal(openings({ times: ["12:00"], created: ago(3) }, { pages: [page("p1", "b1", { updated: ago(20) })] }), null);
  // no máximo os 400 dias seguintes à última escrita
  assert.equal(openings({ times: ["12:00"], created: ago(500) }), 400);
});

test("o marcado no Agora conta como uso, e a marca estragada não", () => {
  const pages = [page("p1", "b1", { updated: ago(20) })];
  const b = { times: ["12:00"], created: ago(20) };
  assert.equal(openings(b, { pages, marks: { p1: { at: `${ymd(3)}T13:00` } } }), null);
  for (const marks of [{ p1: null }, { p1: { at: "lixo" } }, { p1: {} }, { outra: { at: `${ymd(3)}T13:00` } }]) assert.equal(openings(b, { pages, marks }), 20, JSON.stringify(marks));
});

test("os que mais abriram sem escrita vêm antes, com a cor de cada um", () => {
  const r = stats([block("c", { times: ["12:00"], created: ago(8), color: "" }), block("b", { times: ["12:00"], created: ago(8) }), block("a", { times: ["12:00"], created: ago(9) })]).semEscrita;
  assert.deepEqual(r.map((x) => [x.nome, x.vezes, x.cor]), [["Bloco a", 9, "azul"], ["Bloco b", 8, "azul"], ["Bloco c", 8, "lilas"]]);
});

const open = (days, name = "Comprar") => page(`p${days}${name}`, "b1", { text: `☐ ${name}`, created: ago(days) });

test("há quanto tempo cada item está aberto", () => {
  const st = stats([block("b1", { color: "" })], [open(29, "Pão"), open(30, "Leite"), page("p9", "b1", { text: "☐ Ovos", created: ago(50), updated: ago(3) })]);
  assert.deepEqual(st.abertos.map((x) => [x.texto, x.dias, x.cor]), [["Leite", 30, "lilas"], ["Pão", 29, "lilas"], ["Ovos", 3, "lilas"]]);
  assert.equal(st.resumo.itensVelhos, 1);
  assert.equal(stats([block("b1")], [open(3)]).abertos[0].cor, "azul");
});

test("os itens do cartão: os de uma semana ou mais, oito de cada vez", () => {
  const card = (pages) => memoryCards(stats([block("b1")], pages)).find((c) => c.id === "checklists");
  const nine = card([...[30, 29, 28, 27, 26, 25, 24, 23, 7].map((d) => open(d)), open(6)]);
  assert.deepEqual([nine.linhas.length, nine.mais], [8, 1]);
  assert.deepEqual(nine.linhas.slice(0, 2).map((l) => [l.valor, l.ruim]), [[30, true], [29, false]]);
  assert.deepEqual(card([open(7), open(6)]).linhas.map((l) => l.valor), [7]);
  assert.match(card([open(7)]).sub, /^Há mais tempo: /);
  assert.doesNotMatch(card([open(6)]).sub, /^Há mais tempo: /);
});

test("o mês de uma folha é o em que ela nasceu", () => {
  const born = new Date(2026, 9, 5).getTime();
  const pages = [page("p1", "b1", { created: born, updated: NOW }), page("p2", "b1", { updated: new Date(2026, 10, 5).getTime() }), page("p3", "b1")];
  const counts = { "2026-10": 1, "2026-11": 1, "2026-12": 0 };
  assert.deepEqual(Object.fromEntries(stats([block("b1")], pages).ritmo.slice(3).map((m) => [m.ym, m.folhas])), counts);
  const monthly = memoriaIndicators({ blocks: [block("b1")], pages, app: {} }, null, { now: NOW }).mensal;
  assert.deepEqual(Object.fromEntries(monthly.slice(-3).map((m) => [m.mes, m.folhas_novas])), counts);
});

/** As folhas de cada um dos quatro meses de antes (julho a outubro) e as de novembro. */
const pace = (before, past) => {
  const pages = [...before.flatMap((n, m) => Array.from({ length: n }, () => new Date(2026, 6 + m, 10).getTime())), ...Array.from({ length: past }, () => new Date(2026, 10, 10).getTime())];
  const c = memoryCards(stats([block("b1")], pages.map((created, i) => page(`p${i}`, "b1", { created })))).find((x) => x.id === "ritmo");
  return [c.sinal, c.sub];
};

test("o ritmo do mês passado contra a média de antes", () => {
  assert.deepEqual(pace([1, 1, 1, 0], 0), ["neutro", "Folhas novas por mês"]);
  assert.deepEqual(pace([1, 1, 1, 1], 0), ["ruim", "nov: menos da metade da média (1 por mês)"]);
  assert.deepEqual(pace([2, 2, 2, 2], 2), ["bom", "nov: na média ou acima (2 por mês)"]);
  assert.deepEqual(pace([2, 2, 2, 2], 1), ["neutro", "nov: abaixo da média (2 por mês)"]);
  assert.deepEqual(pace([3, 3, 3, 3], 1), ["ruim", "nov: menos da metade da média (3 por mês)"]);
});

const since = ymd(60);
const wrote = (...rows) => ({ desde: since, edicoes: rows.map(([days, who, n]) => [ymd(days), "b1", who, n]) });
const who = (hist, blocks = [block("b1")]) => memoryCards(stats(blocks, [], { hist })).find((c) => c.id === "pessoas");

test("quem escreve: oito semanas, e quem escreveu mais vem antes", () => {
  const p = stats([block("b1")], [], { hist: wrote([0, "Ana", 1], [55, "Ana", 2], [56, "Ana", 40], [3, "Caio", 5], [3, "Beto", 5]) }).pessoas;
  assert.deepEqual(names(p), ["Beto", "Caio", "Ana"]);
  assert.deepEqual(p[2].semanas, [2, 0, 0, 0, 0, 0, 0, 1]);
});

test("com quatorze dias de histórico, o Quem escreve aparece", () => {
  for (const [days, waits] of [[13, true], [14, false]]) assert.equal(stats([block("b1")], [], { hist: { desde: ymd(days) } }).juntando, waits, days);
});

test("o que o Quem escreve diz", () => {
  assert.equal(who(wrote([3, "Ana", 2], [40, "Ana", 4])).sinal, "neutro", "a metade em ponto ainda não é queda");
  assert.match(who(wrote([3, "Ana", 1], [40, "Ana", 4])).sub, /^A escrita caiu: /);
  assert.deepEqual(who(wrote([3, "Ana", 1], [40, "Ana", 3])).sinal, "neutro", "três de antes é pouco para falar em queda");
  assert.equal(who(wrote([3, "Ana", 2], [3, "Beto", 2], [40, "Ana", 4])).sinal, "bom", "o mesmo de antes");
});

test("os números do alto", () => {
  const of = (r) => Object.fromEntries(memoryNumbers({ resumo: { parados: 0, paradosMais: "", semEscrever: 0, itensVelhos: 0, ...r } }).map((n) => [n.id, n]));
  for (const n of [0, 1]) assert.deepEqual([of({ parados: n }).parados.ruim, of({ itensVelhos: n }).itens.ruim], [n > 0, n > 0]);
  for (const [days, note, bad] of [[13, "desde a última folha", false], [14, "diário parado", true], [null, "nenhuma folha", false]]) {
    const x = of({ semEscrever: days }).sem_escrever;
    assert.deepEqual([x.nota, x.ruim], [note, bad], String(days));
  }
});

test("o diário parado começa no décimo quarto dia", () => {
  for (const [days, sign] of [[13, "bom"], [14, "ruim"]]) {
    const data = { blocks: [block("b1")], pages: [page("p1", "b1", { created: ago(days) })], app: {} };
    const card = memoryCards(memoriaChartStats(data, { now: NOW })).find((c) => c.id === "habito");
    assert.deepEqual([card.sinal, card.sub.startsWith("Diário parado")], [sign, sign === "ruim"], String(days));
    assert.equal(memoriaIndicators(data, null, { now: NOW }).itens.find((i) => i.id === "dias_sem_escrever").sinal, sign);
  }
});

test("o último dia escrito, também só com a data em que a folha nasceu", () => {
  assert.equal(lastWrittenDay({ pages: [page("p1", "b1", { created: ago(2) }), page("p2", "b1", { updated: ago(4) })] }), ymd(2));
});

test("o lembrete deste minuto ainda é de hoje", () => {
  const of = (time) => reminders7Days({ blocks: [block("b1", { times: [time] })] }, NOW);
  assert.deepEqual(of("12:00"), { valor: 7, porDia: 1, proximos: [{ bloco: "Bloco b1", hora: "12:00", amanha: false }] });
  assert.deepEqual(of("11:59"), { valor: 6, porDia: 1, proximos: [{ bloco: "Bloco b1", hora: "11:59", amanha: true }] });
});

test("os indicadores só falam das pessoas quando alguém escreveu", () => {
  const data = { blocks: [block("b1")], pages: [], app: {} };
  const ask = (hist, app = {}) => memoriaIndicators({ ...data, app }, hist, { now: NOW, graficos: true });
  assert.equal("pessoas" in ask(null), false);
  assert.equal("pessoas" in ask(wrote([3, "Ana", 1])), true);
  assert.equal("pessoas" in ask(wrote([3, "Ana", 1]), { owners_off: true }), false);
  // sem nada a dizer no cartão, a nota é a frase de quando ele está vazio
  assert.equal(ask({ desde: since }).graficos.find((g) => g.id === "pessoas").nota, "Ninguém escreveu nas últimas 8 semanas.");
});
