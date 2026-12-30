// MemorIA 1.119.0: os Gráficos e o Relatório no padrão das outras telas.
// - O Filtros dos Gráficos é o de Blocos e de Folhas: o cartão, o De quem é com as pessoas na cor delas, o Incluir
//   arquivados; fechado, o que vale ao lado do nome.
// - Sem folha nenhuma, um cartão só, com o Adicionar; os filtros que não deixam folha dizem isso e têm o botão que resolve.
// - Os números do Resumo: em 320 px a palavra não quebra no meio e a linha não termina com um vão.
// - O Relatório: o Filtros com a Categoria e o Bloco, cada um com o título e o ícone; o título da tela uma vez só; os meses
//   com letra minúscula; o fundo das barras sem o azulado.
// Uma casa inventada (Ana e Beto). Os métodos da tela saem do memoria-app.js, como estão no arquivo.
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import { render, text, controls, click, labels } from "./_lit.mjs"; // antes do lit: o _lit.mjs põe o HTMLElement de mentira
import { html, nothing } from "../frontend/vendor/lit-all.min.js";
import { renderMemoryCharts, chartsStyles } from "../frontend/src/screens/charts.js";
import { closedTop } from "../frontend/src/shared/search.js";
import * as util from "../frontend/src/helpers/util.js";
import { sameName } from "../rootfs/app/services/schedule.js";
import { annotations, reportHtml, reportPdf } from "../rootfs/app/reports/report.js";
import { reportCards, CARDS_OF_REPORT } from "../rootfs/app/services/chart-data.js";

const read = (p) => fs.readFileSync(new URL(`../${p}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const APP = read("frontend/src/core/memoria-app.js");
const NOW = new Date(2026, 11, 15, 10, 0).getTime();
const DAY = 86400000;
const icon = (n, c = "") => html`<i data-ic=${n} class=${c}></i>`;
const kept = new Map();
const local = { get: (k) => kept.get(k) ?? null, set: (k, v) => kept.set(k, v) };
const USA = { html, nothing, icon, sameName, closedTop, reportCards, local, hasSheet: util.hasSheet, again: (t) => html`<p>${t}</p>`, REPORT_FOLD_KEY: "memoria.relatorio.filtros", colorById: (id) => ({ id }), colorVars: (c) => `--c:${c.id}` };
/** Um método da classe da tela, como está no arquivo. */
function method(name) {
  const i = APP.indexOf(`\n  ${name}(`);
  assert.ok(i > 0, name);
  return new Function(...Object.keys(USA), `return ({${APP.slice(i + 1, APP.indexOf("\n  }\n", i) + 4)}}).${name};`)(...Object.values(USA));
}
beforeEach(() => kept.clear());

const block = (id, name, owner = "", extra = {}) => ({ id, name, color: "rosa", owner, periods: [], times: [], order: 0, created: NOW - 90 * DAY, updated: NOW - DAY, ...extra });
const sheet = (id, block, txt, days = 1) => ({ id, block, text: txt, times: [], order: 0, created: NOW - days * DAY, updated: NOW - days * DAY });
const HOME = () => ({
  blocks: [block("b1", "Receitas", "Ana"), block("b2", "Treino", "Beto"), block("b3", "Mercado"), block("b4", "Antigo", "Ana", { archived: NOW - DAY })],
  pages: [sheet("p1", "b1", "Bolo"), sheet("p2", "b2", "Supino"), sheet("p3", "b2", "Remada"), sheet("p4", "b3", "Arroz"), sheet("p5", "b4", "Velha", 40)],
  app: {},
});
/** A tela, com os métodos de verdade que o alto e as telas vazias usam. */
function screen(data = HOME(), extra = {}) {
  const t = {
    _data: data, _now: NOW, desenhos: 0, foi: [], _more: false,
    _app(k, d) { return this._data.app[k] ?? d; },
    _ownersOn() { return this._data.app.owners_off !== true; },
    _me: () => "Beto",
    _personColor: (n) => (n === "Ana" ? "--c:#f472a6" : ""),
    _allBlocks() { return this._data.blocks; },
    _renderHead: (name) => html`<h1 class="page-title">${name}</h1>`,
    _secHead: (ic, name, lead) => html`<div class="more-head"><h2>${name}</h2></div>${lead ? html`<p>${lead}</p>` : ""}`,
    _sideOn: () => false,
    _dataFailedToOpen: () => false,
    _manages: () => true,
    _haptic() {},
    _goTab(v) { this.foi.push(v); },
    _openNew() { this.foi.push("adicionar"); },
    _openBlockSheet(b) { this.foi.push(b ? "bloco" : "novo bloco"); },
    _pickImport() { this.foi.push("importar"); },
    _openPage() {}, _setArchived() {}, _openSheet() {},
    requestUpdate() { this.desenhos++; },
    ...extra,
  };
  for (const n of ["_blank", "_renderFilters", "_whoField", "_renderArchivedToggle", "_noBlocks"]) t[n] = method(n);
  return t;
}
const charts = (t) => renderMemoryCharts(t, icon);
const readData = (t) => text(charts(t));
/** Os botões de um grupo do Filtros: [o ícone (ou o pontinho), o nome, ligado]. */
const choices = (v) => [...render(v).html.matchAll(/<button class="pick([^"]*)"[^>]*>([\s\S]*?)<\/button>/g)].map(([, c, b]) => [(/data-ic="([^"]+)"/.exec(b) || [0, /class="dot"/.test(b) ? "pontinho" : ""])[1], text(b), /\bon\b/.test(c)]);

describe("1.119.0: alguma folha escrita na casa", () => {
  it("só conta a folha com texto", () => {
    assert.deepEqual([null, {}, { pages: [] }, { pages: [{ text: "" }, { text: " \n" }, {}] }, { pages: [{ text: "" }, { text: "Bolo" }] }].map(util.hasSheet), [false, false, false, false, true]);
  });
});

describe("1.119.0: o Filtros dos Gráficos é o de Blocos e de Folhas", () => {
  it("no cartão das listas, com o De quem é: quem usa primeiro, as outras pessoas, o Da casa e o Todos no fim", () => {
    const h = render(charts(screen())).html;
    assert.match(h, /<div class="panel upper-list"><button type="button" class="filters-label" id="filtros"/);
    assert.match(h, /<span class="flabel" id="filter-who"><i data-ic="user-round" class="lbl-ic"><\/i>De quem é<\/span><div class="chip-row who-filter" role="radiogroup"/);
    assert.deepEqual(choices(charts(screen())), [["user-round", "Beto", false], ["pontinho", "Ana", false], ["house", "Da casa", false], ["users", "Todos", true], ["archive", "Incluir arquivados", false]]);
    assert.ok(!/graf-chip|graf-filtros|graf-arq/.test(h + chartsStyles.cssText), "sem os botões e a chave de antes");
  });
  it("a escolha vale na hora: os números são os daquela pessoa", () => {
    const t = screen();
    assert.match(readData(t), /3 blocos · 4 folhas/);
    click(charts(t), "Beto");
    assert.deepEqual([t._grafWho, t.desenhos], ["Beto", 1]);
    assert.match(readData(t), /1 bloco · 2 folhas/);
    assert.deepEqual(choices(charts(t)).filter((x) => x[2]).map((x) => x[1]), ["Beto"]);
    click(charts(t), "Da casa");
    assert.match(readData(t), /1 bloco · 1 folha/);
    click(charts(t), "Todos");
    click(charts(t), "Incluir arquivados");
    assert.match(readData(t), /4 blocos · 5 folhas/);
    click(charts(t), "Incluir arquivados");
    assert.equal(t._grafArq, false);
  });
  it("fechado, o que vale fica ao lado do nome", () => {
    kept.set("memoria.graficos.filtros", true);
    const val = (t) => (/<span class="filters-val">([^<]*)</.exec(render(charts(t)).html) || [])[1];
    const t = screen();
    assert.equal(val(t), "· Todos");
    assert.deepEqual(choices(charts(t)), []);
    Object.assign(t, { _grafWho: "__casa__", _grafArq: true });
    assert.equal(val(t), "· Da casa, Com arquivados");
    t._grafWho = "Ana";
    assert.equal(val(t), "· Ana, Com arquivados");
    const noOwner = screen({ ...HOME(), app: { owners_off: true } });
    assert.equal(val(noOwner), "· Todos os blocos");
  });
  it("só o que há para filtrar: sem dono e sem arquivado, sem o Filtros; a escolha que deixou de existir não vale escondida", () => {
    const c = HOME();
    c.blocks = c.blocks.filter((b) => !b.archived).map((b) => ({ ...b, owner: "" }));
    assert.ok(!/upper-list/.test(render(charts(screen(c))).html));
    // só o Incluir arquivados, sem o Controle por pessoa
    assert.deepEqual(choices(charts(screen({ ...HOME(), app: { owners_off: true } }))).map((x) => x[1]), ["Incluir arquivados"]);
    // a pessoa que ficou sem bloco e o Incluir arquivados sem nenhum arquivado
    const t = screen(c, { _grafWho: "Ana", _grafArq: true });
    assert.match(readData(t), /3 blocos · 4 folhas/);
  });
});

describe("1.119.0: os Gráficos sem folha", () => {
  it("a casa sem folha nenhuma: um cartão só, com o Adicionar (nem o Filtros, nem a Ordem dos cartões)", () => {
    const t = screen({ ...HOME(), pages: [sheet("p1", "b1", "  ")] });
    const v = charts(t);
    assert.equal(text(v), "Gráficos Nenhuma folha Os gráficos aparecem quando houver folhas escritas. Ver blocos Adicionar");
    assert.equal((render(v).html.match(/class="panel/g) || []).length, 1);
    click(v, "Adicionar");
    click(v, "Ver blocos");
    assert.deepEqual(t.foi, ["adicionar", "/blocos"]);
  });
  it("sem bloco nenhum: o Importar backup e o Novo bloco, como no Agora", () => {
    const t = screen({ blocks: [], pages: [], app: {} });
    assert.deepEqual(labels(charts(t)), ["Importar backup", "Novo bloco"]);
    click(charts(t), "Novo bloco");
    assert.deepEqual(t.foi, ["novo bloco"]);
  });
  it("os filtros que não deixam folha: a frase e o Limpar filtros", () => {
    const c = HOME();
    c.pages = c.pages.filter((p) => p.block !== "b3");
    const t = screen(c, { _grafWho: "__casa__" });
    const v = charts(t);
    assert.match(text(v), /Nenhuma folha com esses filtros\. Limpar filtros$/);
    assert.ok(!/chart-grid|now-order/.test(render(v).html));
    click(v, "Limpar filtros");
    assert.deepEqual([t._grafWho, t._grafArq], ["*", false]);
    assert.match(readData(t), /3 blocos · 3 folhas/);
  });
  it("as folhas só em blocos arquivados: o Incluir arquivados", () => {
    const c = HOME();
    c.pages = c.pages.filter((p) => p.block === "b4");
    const t = screen(c);
    const v = charts(t);
    assert.match(text(v), /As folhas escritas estão em blocos arquivados\. Incluir arquivados$/);
    controls(v).filter((x) => x.text === "Incluir arquivados").at(-1).on.click();
    assert.equal(t._grafArq, true);
    assert.match(readData(t), /4 blocos · 1 folha/);
  });
  it("em Blocos e em Folhas, o mesmo botão continua a mudar o que o aparelho guarda", () => {
    const t = screen();
    click(t._noBlocks("Nenhum bloco com esses filtros.", "Limpar filtros", "x", { "memoria.who": "*", "memoria.cat": "" }), "Limpar filtros");
    assert.deepEqual([...kept], [["memoria.who", "*"], ["memoria.cat", ""]]);
    assert.equal(t.desenhos, 1);
  });
});

/** As regras de um seletor num CSS, juntas. */
const ruleDef = (css, sel) => [...css.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((m) => m[1].split(",").some((s) => s.trim() === sel)).map((m) => m[2]).join(" ");

describe("1.119.0: os números do Resumo em 320 px", () => {
  const REL = read("rootfs/app/reports/report.js");
  it("onde o nome não cabe ao lado do ícone, ele vai para a linha de baixo; a palavra não quebra no meio", () => {
    const g = chartsStyles.cssText;
    assert.doesNotMatch(ruleDef(g, ".chart-kpi > .chart-kpi-t"), /overflow-wrap/);
    assert.match(ruleDef(g, ".chart-kpi"), /container: kpi \/ inline-size/);
    assert.match(g, /@container kpi \(max-width: 115\.98px\) \{\s*\.chart-kpi > \.chart-kpi-t \{\s*grid-column: 1 \/ -1;\s*grid-row: 2;/);
    assert.match(REL, /\.overview div\{container:kpi\/inline-size;/);
    assert.match(REL, /@container kpi \(max-width:115\.98px\)\{\.overview \.rt\{grid-column:1\/-1;grid-row:2\}\.overview b\{grid-row:3\}\.overview small\{grid-row:4\}\}/);
    assert.doesNotMatch(REL.split("\n").find((l) => l.startsWith(".overview .rt{")), /overflow-wrap/);
  });
  it("em duas colunas, o número que sobra ocupa a linha", () => {
    assert.match(chartsStyles.cssText, /\.chart-kpis > :last-child:nth-child\(odd\) \{\s*grid-column: 1 \/ -1;/);
    assert.match(REL, /\.overview div:last-child:nth-child\(odd\)\{grid-column:1\/-1\}/);
  });
});

describe("1.119.0: a tela do Relatório", () => {
  const ESC = { categorias: [{ id: "c1", nome: "Casa" }], sem: true, categoria: "", blocos: [{ id: "b1", nome: "Receitas" }, { id: "b4", nome: "Antigo", arquivado: true }], bloco: "", pdf: "anotacoes.pdf" };
  const report = (extra = {}, data = HOME()) => {
    const t = screen(data, { api: {}, _repEscolhas: ESC, _repHtml: "<p>oi</p>", _repChoose(k, v) { this.foi.push([k, v]); }, _downloadPdf() { this.foi.push("pdf"); }, _haptic() {}, _cat: (id) => (id === "c1" ? { id, color: "azul" } : undefined), _cv: () => "--c:x", ...extra });
    t._renderReport = method("_renderReport");
    return t;
  };
  it("o Filtros com a Categoria e o Bloco, cada um com o título e o ícone; o Baixar PDF fora da dobra", () => {
    const t = report();
    const h = render(t._renderReport()).html;
    assert.match(h, /<div class="rep-tools">\s*<div class="panel upper-list">/);
    assert.match(h, /class="filters"[\s\S]*<\/div><\/div>\s*<[^>]*class="btn[^>]*>[\s\S]*?Baixar PDF/, "1.121.1: o Baixar PDF fora do cartão");
    const fields = [...h.matchAll(/<div class="field"><span class="flabel" id="?([\w-]+)"?><i data-ic="([^"]+)" class="lbl-ic"><\/i>([^<]+)<\/span><div class="chip-row grid" role="radiogroup" aria-labelledby="?([\w-]+)/g)].map((m) => m.slice(1, 5));
    assert.deepEqual(fields, [["rep-cat", "tag", "Categoria", "rep-cat"], ["rep-bloco", "notebook", "Bloco", "rep-bloco"]]);
    assert.ok(!/<select/.test(h), "1.127.0: todas as opções à vista, em botões");
    assert.ok(h.indexOf('class="filters"') < h.indexOf("Baixar PDF") && h.indexOf("Baixar PDF") < h.indexOf("<rel-corpo"));
    const plays = (name) => controls(t._renderReport()).find((c) => c.text === name).on.click();
    plays("Receitas");
    plays("Sem categoria");
    assert.deepEqual(t.foi, [["bloco", "b1"], ["categoria", "sem"]]);
  });
  it("fechado, o que está escolhido ao lado do nome, e o Baixar PDF continua à vista", () => {
    kept.set("memoria.relatorio.filtros", true);
    const val = (e) => {
      const v = report({ _repEscolhas: { ...ESC, ...e } })._renderReport();
      assert.deepEqual([/radiogroup/.test(render(v).html), labels(v).includes("Baixar PDF")], [false, true]);
      return /<span class="filters-val">([^<]*)</.exec(render(v).html)[1];
    };
    assert.deepEqual([{}, { categoria: "c1" }, { categoria: "c1", bloco: "b1" }, { categoria: "sem" }, { bloco: "b4" }].map(val), ["· Todos os blocos", "· Casa", "· Casa, Receitas", "· Sem categoria", "· Antigo"]);
  });
  it("sem categorias, só o Bloco; enquanto o relatório não chega, só o Baixar PDF", () => {
    assert.match(render(report({ _repEscolhas: { ...ESC, categorias: [] } })._renderReport()).html, /<div class="filters"[^>]*>\s*<div class="field"><span class="flabel" id="?rep-bloco"?><i data-ic="notebook"/);
    const h = render(report({ _repEscolhas: null })._renderReport()).html;
    assert.ok(!/upper-list|filters-label|radiogroup/.test(h) && /Baixar PDF/.test(h));
  });
  it("1.129.5: com todos os cartões escondidos na Ordem dos cartões, o Baixar PDF fica desligado; com um à vista, não", () => {
    const nothingVal = report({}, { ...HOME(), app: { relatorio_ocultos: CARDS_OF_REPORT } })._renderReport();
    assert.match(render(nothingVal).html, /<button type="button" class="btn primary" disabled(="")?><i data-ic="download"/);
    assert.ok(!labels(nothingVal).includes("Baixar PDF"), "o toque não baixa nada");
    const one = report({}, { ...HOME(), app: { relatorio_ocultos: CARDS_OF_REPORT.slice(1) } })._renderReport();
    assert.ok(labels(one).includes("Baixar PDF"));
  });
  it("a casa sem folha nenhuma: quando o relatório aparece e o Adicionar", () => {
    const t = report({}, { ...HOME(), pages: [] });
    assert.equal(text(t._renderReport()), "Relatório Nenhuma folha O relatório aparece quando houver folhas escritas. Ver blocos Adicionar");
    assert.deepEqual(labels(report({}, { blocks: [], pages: [], app: {} })._renderReport()), ["Importar backup", "Novo bloco"]);
  });
  it("1.120.0: com os dados que não abriram, o cartão no lugar do relatório e dos Gráficos, sem o Baixar PDF (parecia uma casa vazia)", () => {
    const BAD = { _dataFailedToOpen: () => true, _cardData: () => html`<div class="panel">Os dados não abriram</div>` };
    // a casa que não abriu chega vazia; a folha escrita agora não fica guardada, e o relatório só com ela não é o da casa
    for (const data of [{ blocks: [], pages: [], app: {} }, HOME()]) {
      const rel = report(BAD, data)._renderReport();
      const gra = charts(screen(data, BAD));
      assert.deepEqual([text(rel), text(gra)], ["Relatório Os dados não abriram", "Gráficos Os dados não abriram"]);
      assert.deepEqual([labels(rel), labels(gra)], [[], []]);
    }
  });
  it("1.120.0: quem não administra não importa: sem bloco nenhum, só o Novo bloco", () => {
    assert.deepEqual(labels(charts(screen({ blocks: [], pages: [], app: {} }, { _manages: () => false }))), ["Novo bloco"]);
  });
});

describe("1.119.0: o relatório que o servidor faz", () => {
  const home = () => ({ blocks: HOME().blocks, pages: HOME().pages, categories: [], settings: { app: {} } });
  const rep = () => annotations(home(), { now: NOW });
  it("dentro do app, sem o título Relatório outra vez; na página e no PDF, com ele", () => {
    const part = reportHtml(rep(), { parte: true, tema: "claro" });
    assert.ok(part.includes('<header class="header">') && !part.includes("<h1"));
    assert.match(reportHtml(rep()), /<h1>Relatório<\/h1>/);
    assert.match(reportHtml(rep(), { parte: true }), /<h2 class="heading">Relatório<\/h2>/, "na tela do módulo, que já tem o h1 dela");
    assert.match(reportPdf(rep()).toString("latin1"), /\(Relat\\363rio\)/);
  });
  it("os meses com letra minúscula, na tela e no PDF", () => {
    const h = reportHtml(rep(), { parte: true, tema: "claro" });
    assert.match(h, /<small>dez<\/small>/);
    assert.doesNotMatch(/\.cols small\{[^}]*\}/.exec(h)[0], /uppercase/);
    const pdf = reportPdf(rep()).toString("latin1");
    assert.ok(/\(dez\)/.test(pdf) && !/\(DEZ\)/.test(pdf));
  });
  it("o fundo das barras é o texto bem claro, como nos Gráficos, sem o azulado", () => {
    for (const h of [reportHtml(rep(), { parte: true, tema: "claro" }), reportHtml(rep(), { parte: true, tema: "escuro" }), reportHtml(rep())]) {
      const usages = [...h.matchAll(/--rule-line-2:([^;]+);/g)].map((m) => m[1]);
      assert.ok(usages.length >= 1 && usages.every((v) => v === "color-mix(in srgb,var(--fg) 8%,transparent)"), usages.join(" | "));
    }
    // no PDF, o mesmo cinza, já misturado com o branco do papel (0,925 0,929 0,929), no lugar do #eef1f4
    const pdf = reportPdf(rep()).toString("latin1");
    assert.ok(!/0\.933 0\.945 0\.957/.test(pdf));
  });
  it("a casa vazia: quando o relatório aparece; só com arquivados, onde escolher", () => {
    const empty = annotations({ blocks: [], pages: [], categories: [], settings: { app: {} } }, { now: NOW });
    assert.match(reportHtml(empty), /<p class="empty-text">O relatório aparece quando houver folhas escritas\.<\/p>/);
    assert.match(reportPdf(empty).toString("latin1"), /\(O relat\\363rio aparece quando houver folhas escritas\.\)/);
    const c = home();
    c.blocks = c.blocks.filter((b) => b.archived);
    assert.match(reportHtml(annotations(c, { now: NOW })), /Só blocos arquivados: escolha um no alto\./);
  });
});
