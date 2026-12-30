// CronologIA: a ordem dos cartões dos Gráficos e quais aparecem, nos ajustes do app (charts_order, charts_hidden). Saiu de Configurações › Opções e
// foi para o botão Ordem dos cartões no fim dos Gráficos, a janela da Agora (card-order-window.js). Uma casa inventada (Ana e Beto).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { render, fire, text, click } from "./_lit.mjs";
import { CHART_CARDS, chartsSortOrder, renderChartsOrder } from "../frontend/src/screens/reports/card-order.js";
import { renderCronologiaCharts } from "../frontend/src/screens/reports/charts.js";
import { renderCronologiaReport } from "../frontend/src/screens/reports/charts-report.js";
import { readFileSync } from "./_source.mjs";

const ALL = CHART_CARDS.map((c) => c.id);
const ic = (name) => `<i data-ic="${name}"></i>`;
const merging = { frase: "", sinal: "neutro", ainda: false };
const ST = {
  periodo: { startBr: "01/12/2026", endBr: "31/12/2026", dias: 31 },
  resumo: { total: 3, mediaDia: 0.1, eventos: 1, rotinasTotal: 1, rotinasFeitas: 1, rotinasPct: 100, remediosTotal: 1, remediosTomados: 1, remediosPct: 100, pontosTotal: 10 },
  remedios: [{ nome: "Vitamina D", quem: "Ana", dose: "1 gota", horarios: ["08:00"], tomadas: 4, previstas: 4, pct: 100 }],
  rotinas: [], compromissos: [], compromissosTotal: 0,
  pontos: [{ nome: "Beto", pontos: 10 }],
  pontosFrase: { frase: "Só Beto fez pontos: 10.", sinal: "neutro" },
  atrasadas: { frase: "Nenhuma rotina ou manutenção atrasada.", sinal: "bom", total: 0, comodos: [] },
  quemFaz: { ...merging, pessoas: [{ nome: "Ana", rotinas: 1, manutencoes: 0, total: 1, pct: 100 }], serie: [] },
  doses: { ...merging, dias: [{ dia: "2026-12-01", t: 1, a: 0, p: 0 }], t: 1, a: 0, p: 0, total: 1, media: 100 },
  mensal: { ...merging, meses: [{ mes: "2026-12", rotulo: "dez", pct: 100, dosesPct: 100 }] },
};
const host = (app = {}, extra = {}) => ({
  saved: [],
  app: { ...app },
  _desk: false,
  _grafData: ST,
  _cals: () => [],
  _scoreOn: () => true,
  _app(k, d) {
    return this.app[k] === undefined ? d : this.app[k];
  },
  _saveAppPrefs(c) {
    this.saved.push(c);
    Object.assign(this.app, c);
  },
  _cardDragStart(e, drop) {
    this.drag = drop;
  },
  _secHead: (i, t, sub = "") => `<h3>${i}:${t}:${sub}</h3>`,
  _sheetHead: (t) => `<h3>${t}</h3>`,
  _openSheet(name) {
    this.opened = name;
  },
  _renderHead: (t) => `<h1>${t}</h1>`,
  _loadReportChart() {},
  requestUpdate() {},
  ...extra,
});
const panels = (h) => [...render(renderCronologiaCharts(h, ic)).html.matchAll(/id="cg-([a-z]+)"/g)].map((m) => m[1]).filter((id) => id !== "filtros");
const rows = (h) => [...render(renderChartsOrder(h, ic)).html.matchAll(/data-card="([^"]+)"/g)].map((m) => m[1]);

describe("1.199.0 Gráficos: a ordem dos cartões", () => {
  it("sem nada guardado: a ordem de sempre, a dos Gráficos de antes", () => {
    assert.deepEqual(chartsSortOrder(null), ALL);
    assert.deepEqual(ALL, ["resumo", "quem", "doses", "mensal", "pontos", "atrasadas", "remedios", "cotas"]);
    // sem chave AirLabs, o cartão cotas fica oculto
    assert.deepEqual(panels(host()), ["resumo", "quem", "doses", "mensal", "pontos", "atrasadas", "remedios"]);
    // com chave AirLabs, o cartão cotas aparece no fim (no padrão de barras do CorrerIA)
    const withQuota = host({}, { _voos: { tem_chave: true, cota: { usadas: 12, limite: 1000, restam: 988 }, voos: [] } });
    assert.deepEqual(panels(withQuota), ALL);
    const htmlQuota = render(renderCronologiaCharts(withQuota, ic)).html;
    assert.match(htmlQuota, /Limites das integrações/);
    assert.match(htmlQuota, /Voos \(AirLabs\)/);
    assert.match(htmlQuota, /12\/1\.000/);
  });
  it("a guardada primeiro; um id que não existe mais sai; repetido, só a primeira vez; um novo, no fim", () => {
    assert.deepEqual(chartsSortOrder(["remedios", "sumiu", "remedios", "resumo"]).slice(0, 3), ["remedios", "resumo", "quem"]);
    assert.deepEqual(chartsSortOrder({}), ALL);
    assert.deepEqual(chartsSortOrder(["b", "a"], ["a", "b", "novo"]), ["b", "a", "novo"]);
  });
  it("moverGrafico: o solto vai para o lugar do outro", () => {
    assert.deepEqual(moveCard(["a", "b", "c"], "c", "a"), ["c", "a", "b"]);
    assert.deepEqual(moveCard(["a", "b"], "a", "a"), ["a", "b"]);
    assert.deepEqual(moveCard(["a", "b"], "x", "a"), ["a", "b"]);
  });
  it("os Gráficos na ordem guardada, sem os escondidos", () => {
    assert.deepEqual(panels(host({ charts_order: ["remedios", "pontos"], charts_hidden: ["resumo", "doses"] })), ["remedios", "pontos", "quem", "mensal", "atrasadas"]);
    assert.deepEqual(panels(host({ charts_hidden: ALL })), []);
  });
  it("um servidor de antes (sem o histórico): os três do histórico não aparecem, em nenhuma ordem", () => {
    const h = host({ charts_order: ["mensal", "doses", "quem"] }, { _grafData: { ...ST, quemFaz: undefined } });
    assert.deepEqual(panels(h), ["resumo", "pontos", "atrasadas", "remedios"]);
  });
  it("o Relatório segue com tudo, na ordem dele", () => {
    const r = render(renderCronologiaReport(host({ charts_hidden: ALL }, { _relData: ST }), ic)).html;
    assert.deepEqual([...r.matchAll(/id="cr-(quem|doses|mensal)"/g)].map((m) => m[1]), ["quem", "doses", "mensal"]);
  });
});

describe("1.199.2 Gráficos › Ordem dos cartões (o botão no fim da aba, a janela da Agora)", () => {
  it("o botão Ordem dos cartões no fim dos Gráficos, como o da Agora; ele abre a janela", () => {
    const h = host();
    const t = render(renderCronologiaCharts(h, ic)).html;
    assert.match(t, /<button class="add-line now-order"[^>]*>.*Ordem dos cartões<\/button>\s*<\/section>/s);
    assert.ok(t.lastIndexOf("g-grid") < t.indexOf("now-order"), "depois dos cartões");
    fire(renderCronologiaCharts(h, ic), "Ordem dos cartões");
    assert.equal(h.opened, "graficos");
  });
  it("carregando, sem o botão; todos escondidos, o botão fica para mostrar de novo", () => {
    assert.doesNotMatch(render(renderCronologiaCharts(host({}, { _grafData: null }), ic)).html, /now-order/);
    assert.match(render(renderCronologiaCharts(host({ charts_hidden: ALL }), ic)).html, /<div class="empty"><p>Todos os cartões estão escondidos\. Mostre algum em Ordem dos cartões\.<\/p><\/div><\/div>[\s\S]*now-order/);
  });
  it("a janela da Agora: o título, a frase, uma linha por cartão com a alça e a chave Mostrar", () => {
    const h = render(renderChartsOrder(host(), ic)).html;
    assert.match(h, /<h3>Ordem dos cartões<\/h3>/);
    assert.match(h, /A ordem dos Gráficos e quais cartões aparecem, para todos da casa\./);
    assert.match(h, /<ol class="now-cards">/);
    assert.deepEqual(rows(host()), ALL);
    assert.match(h, /aria-label="Arrastar Doses de remédio" title="Arrastar para mudar a ordem"/);
    assert.match(h, /aria-label="Mostrar Pontos por pessoa"/);
    assert.ok(!/Subir|Descer/.test(h));
    assert.match(h, /<\/ol>\s*<div class="sheet-actions">\s*<button class="btn outline" disabled[^>]*>[^V]*Voltar à ordem de sempre<\/button>\s*<\/div>\s*$/, "1.230.0: no pé da janela; 1.199.3: na ordem de sempre, desativado");
    const off = render(renderChartsOrder(host({ charts_hidden: ["pontos"] }), ic)).html;
    assert.match(off, /class="row nc-row off" data-card="pontos"/);
    assert.match(off, /checked="false"[^>]*aria-label="Mostrar Pontos por pessoa"/);
  });
  it("a chave Mostrar guarda e tira o escondido; sem nenhum, apaga o ajuste", () => {
    const h = host();
    fire(renderChartsOrder(h, ic), "Mostrar Pontos por pessoa", "change", { target: { checked: false } });
    assert.deepEqual(h.saved.at(-1), { charts_hidden: ["pontos"] });
    fire(renderChartsOrder(h, ic), "Mostrar Pontos por pessoa", "change", { target: { checked: true } });
    assert.deepEqual(h.saved.at(-1), { charts_hidden: null });
  });
  it("a alça usa o arrastar da Ordem dos cartões e, solto, guarda a ordem inteira", () => {
    const h = host();
    fire(renderChartsOrder(h, ic), "Arrastar Remédios", "pointerdown");
    h.drag("remedios", "resumo");
    assert.deepEqual(h.saved.at(-1).charts_order, ["remedios", "resumo", "quem", "doses", "mensal", "pontos", "atrasadas", "cotas"]);
  });
  it("com uma ordem própria (a guardada em Opções vale igual): o Voltar à ordem de sempre apaga a ordem", () => {
    const h = host({ charts_order: ["remedios"] });
    assert.deepEqual(rows(h).slice(0, 2), ["remedios", "resumo"]);
    fire(renderChartsOrder(h, ic), "Voltar à ordem de sempre");
    assert.deepEqual(h.saved.at(-1), { charts_order: null });
  });
  it("saiu de Configurações › Opções; a Agora e os Gráficos usam a mesma janela", () => {
    assert.doesNotMatch(["styles", "cal-styles", "charts", "panel", "panel-cards", "panel-lines", "panel-wide"].map((f) => readFileSync(new URL(`../frontend/src/styles/${f}.js`, import.meta.url), "utf8")).join("\n"), /g-ordem/);
    const app = readFileSync(new URL("../frontend/src/core/cronologia-app.js", import.meta.url), "utf8");
    assert.match(app, /_cardDragStart\(ev, drop = \(id, to\) => this\._dropNowCard\(id, to\)\) \{/);
    assert.match(app, /dragCard\(ev, drop\);/);
    assert.match(readFileSync(new URL("../frontend/src/shared/card-order.js", import.meta.url), "utf8"), /if \(st\.target !== index\) drop\(row\.dataset\.card, rows\[st\.target\]\.dataset\.card\);/);
    assert.doesNotMatch(app, /\$\{renderChartsOrder\(this, icon\)\}/);
    assert.match(app, /this\._sheet === "graficos"\) body = renderChartsOrder\(this, icon\)/);
    assert.match(app, /return dialogOrder\(this, icon, \{\r?\n\s+note: "A ordem do Agora e quais cartões aparecem, só para você\."/);
  });
});

import fs from "./_source.mjs";
import os from "node:os";
import path from "node:path";
import { Store } from "../rootfs/app/data/store.js";
import { moveCard } from "../frontend/src/shared/card-order.js";

describe("1.199.0 o servidor guarda a ordem e os escondidos", () => {
  it("só ids curtos, sem repetir; vazia ou inválida apaga; um backup importado leva junto", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cr-graf-"));
    const store = new Store(dir, { info() {}, warn() {}, error() {}, debug() {} });
    store.setApp({ charts_order: ["remedios", "remedios", "Resumo", 3, "resumo"], charts_hidden: ["pontos"] });
    assert.deepEqual(store.prefs.app.charts_order, ["remedios", "resumo"]);
    assert.deepEqual(store.prefs.app.charts_hidden, ["pontos"]);
    store.replaceAll(JSON.parse(JSON.stringify(store.data)), "teste");
    assert.deepEqual(store.prefs.app.charts_order, ["remedios", "resumo"], "importado (o normalize estrito)");
    store.setApp({ charts_order: "remedios", charts_hidden: [] });
    assert.equal(store.prefs.app.charts_order, undefined);
    assert.equal(store.prefs.app.charts_hidden, undefined);
    if (store.timer) clearTimeout(store.timer);
    fs.rmSync(dir, { recursive: true, force: true });
  });
});

describe("1.224.0: os Gráficos da casa nova", () => {
  const empty = (newOne) => {
    const didOpen = [];
    const h = host({}, { _newHome: () => newOne, _openKindForm: (x) => didOpen.push(x.kind) });
    h._grafData = { ...h._grafData, resumo: { ...h._grafData.resumo, total: 0 } };
    return { v: renderCronologiaCharts(h, ic), abriu: didOpen };
  };
  it("a frase e o botão que resolve, no lugar dos cartões zerados", () => {
    const { v, abriu: didOpen } = empty(true);
    assert.match(text(v), /Nada para mostrar ainda Os gráficos aparecem com a primeira rotina ou o primeiro compromisso\./);
    assert.doesNotMatch(render(v).html, /id="cg-resumo"/);
    click(v, /Nova rotina/);
    assert.deepEqual(didOpen, ["rotina"]);
  });
  it("quem já usa o app, num período sem nada, continua com o Resumo", () => {
    assert.match(render(empty(false).v).html, /id="cg-resumo"/);
  });
});
