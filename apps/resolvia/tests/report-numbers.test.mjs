// reports/report.js: os números do Relatório e dos gráficos dele no limite de cada conta (o dia, o empate, o zero, a linha que dobra). Casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { cardList, charts, foldTop, listLooks, NO_CARDS, pendingIssues, reportHtml } from "../rootfs/app/reports/report.js";
import { trends } from "../rootfs/app/services/trends.js";
import { local } from "./_helpers.mjs";

const NOW = local(2026, 11, 7, 17, 0).getTime();
const task = (summary, due) => ({ uid: summary, summary, status: "needs_action", due });
const list = (id, name, due = true) => ({ id: `todo.${id}`, name, hidden: false, due });
/** O relatório de listas {nome: [tarefas]}. */
const report = (all, { extra, due = true } = {}) => {
  const lists = Object.keys(all).map((name, k) => list(`l${k}`, name, due));
  return pendingIssues({ lists, items: new Map(Object.values(all).map((tasks, k) => [`todo.l${k}`, tasks])), now: NOW, ...(extra ? { extra } : {}) });
};
const some = (n) => Array.from({ length: n }, (_, k) => task(`T${k}`));
/** O histórico de Mais › Gráficos, de um mapa {dia: {p, a, c, f}} e das conclusões. */
const history = (days, doneList = []) => trends({ hist: { inicio: Object.keys(days)[0], dias: Object.fromEntries(Object.entries(days).map(([d, x]) => [d, { l: { "todo.l0": x }, q: {} }])), feitas: doneList }, ids: ["todo.l0"], now: NOW });
const card = (html, title) => html.split('<section class="g">').find((x) => x.includes(`</span>${title}</h3>`)) || "";

describe("Relatório: cada tarefa no prazo certo", () => {
  it("hoje, os próximos 7 dias contando hoje, e o que vem depois", () => {
    const rep = report({ Casa: [task("ontem", "2026-11-06"), task("hoje", "2026-11-07"), task("amanhã", "2026-11-08"), task("em 6", "2026-11-13"), task("em 7", "2026-11-14"), task("sem")] });
    assert.deepEqual(Object.fromEntries(rep.sections[0].rows.map((r) => [r.title, r.part])), { ontem: "late", hoje: "today", amanhã: "week", "em 6": "week", "em 7": "later", sem: "none" });
    assert.deepEqual([rep.total, rep.late, rep.today, rep.undated], [6, 1, 1, 1]);
  });

  it("todas no mesmo caso: Por prazo não aparece", () => {
    assert.equal(charts(report({ Casa: [task("a", "2026-11-06"), task("b", "2026-11-05")] })).due, null);
  });
});

describe("Relatório: as linhas dos gráficos", () => {
  it("da maior para a menor; no empate, a ordem das listas; a vazia fica de fora", () => {
    const g = charts(report({ Casa: some(2), Jardim: some(5), Vazia: [], Mercado: some(2), Escola: some(3) }));
    assert.deepEqual(g.lists.rows.map((r) => [r.name, r.n]), [["Jardim", 5], ["Escola", 3], ["Casa", 2], ["Mercado", 2]]);
  });

  it("sete cabem todas; com oito, seis e quantas ficaram", () => {
    const rows = (n) => Array.from({ length: n }, (_, k) => ({ name: `L${k}`, n: 10 - k }));
    assert.deepEqual([7, 8].map((n) => ((f) => [f.shown.length, f.more, f.moreN])(foldTop(rows(n)))), [[7, 0, 0], [6, 2, 4 + 3]]);
  });

  it("a barra repartida vem com duas partes, e nunca nos cômodos, em que uma tarefa conta em dois", () => {
    const html = reportHtml(report({ Casa: some(3), Jardim: some(1) }, { extra: (_, i) => ({ T0: { rooms: ["Sala", "Cozinha"], roomIds: ["s", "c"] } })[i.uid] || {} }));
    assert.match(card(html, "Por lista"), /<div class="split" role="img" aria-label="Por lista: Casa 3, Jardim 1">/);
    assert.doesNotMatch(card(html, "Por cômodo"), /class="split"/);
  });

  it("as repetidas: o total de cada uma, e a barra só com o que houve", () => {
    const rep = report({ Casa: some(1) });
    const did = (r, ok, k) => ({ em: NOW - k * 1000, l: "todo.l0", u: r, r, n: r, ...(ok === null ? {} : { ok }) });
    rep.tend = history({ "2026-11-07": { p: 1 } }, [did("Regar", false, 1), did("Regar", false, 2), did("Regar", null, 3), did("Varrer", true, 4), did("Varrer", true, 5), did("Varrer", true, 6), did("Varrer", false, 7)]);
    assert.deepEqual(charts(rep).repetidas.rows.map((r) => [r.name, r.n, r.sub]), [["Regar", 3, "2 atrasados · 1 sem prazo"], ["Varrer", 4, "3 em dia · 1 atrasado"]]);
    const bars = [...card(reportHtml(rep), "Repetidos: em dia × atrasados").matchAll(/width:(\d+)%;background:var\(--(ok|late)\)/g)].map((m) => [m[2], Number(m[1])]);
    assert.deepEqual(bars, [["ok", 0], ["late", 67], ["ok", 75], ["late", 25]]);
  });
});

describe("Relatório: os gráficos do histórico", () => {
  it("a linha das atrasadas anda um tanto igual por dia, também na virada do mês, com a maior no alto", () => {
    const rep = report({ Casa: some(1) });
    const serie = [["2027-02-27", 0], ["2027-02-28", 1], ["2027-03-01", 2]].map(([dia, n]) => ({ dia, n }));
    rep.tend = history({ "2026-11-07": { p: 1 } });
    Object.assign(rep.tend.atrasadas, { serie, pronto: true });
    const html = card(reportHtml(rep), "Atrasados ao longo do tempo");
    assert.match(html, /<polyline class="dash" points="0\.0,87\.0 150\.0,45\.0 300\.0,3\.0"\/>/);
    assert.match(html, /<span class="max">2<\/span>/);
  });

  it("as colunas de criados e concluídos têm a altura de cada número, e a de uma só ainda aparece", () => {
    const rep = report({ Casa: some(1) });
    rep.tend = history(Object.fromEntries(Array.from({ length: 14 }, (_, k) => [`2026-10-${String(25 + k).padStart(2, "0")}`, {}]).slice(0, 7)));
    Object.assign(rep.tend.semanas, { pronto: true, serie: [{ de: "2026-10-25", ate: "2026-10-31", criadas: 50, feitas: 25 }, { de: "2026-11-01", ate: "2026-11-07", criadas: 1, feitas: 0 }] });
    const html = card(reportHtml(rep), "Criados × concluídos por semana");
    assert.deepEqual([...html.matchAll(/height:(\d+)%/g)].map((m) => Number(m[1])), [100, 50, 4, 0]);
    assert.match(html, /Criados <b>51<\/b>.*Concluídos <b>25<\/b>/);
  });
});

describe("Relatório: o que aparece", () => {
  it("com o único cartão escondido, diz onde mostrar de novo", () => {
    const rep = report({ Casa: [] });
    assert.deepEqual([cardList(rep).escondidos, cardList(rep, { ocultos: ["todo.l0"] })], [false, { blocos: [], escondidos: true }]);
    assert.ok(reportHtml(rep, { ocultos: ["todo.l0"] }).includes(NO_CARDS));
  });

  it("o nome do aparelho só sai da frente de quem o tem; as listas vêm por aparelho e depois pelo nome, e a cor segue essa ordem", () => {
    const states = new Map([["todo.b", "Zelo da casa"], ["todo.a", "Echo compras"], ["todo.c", "Lista da sala"], ["todo.d", "Aniversários"]].map(([id, name]) => [id, { attributes: { friendly_name: name } }]));
    const looks = listLooks({ states, entities: [{ ei: "todo.a", di: "e" }, { ei: "todo.c", di: "e" }, { ei: "todo.b", di: null }], devices: [{ id: "e", name: "Echo" }] });
    assert.deepEqual([...looks.values()].map((l) => [l.name, l.color]), [["Aniversários", "#FF5A4F"], ["Zelo da casa", "#FF8A65"], ["Compras", "#FF77A9"], ["Lista da sala", "#FFA23E"]]);
  });
});
