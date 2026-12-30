// A Ordem dos cartões do Relatório, na tela e no PDF.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import { render, fire } from "./_lit.mjs"; // antes do lit: o _lit.mjs põe o HTMLElement de mentira
import { html } from "../frontend/vendor/lit-all.min.js";
import { REPORT_CARDS, renderReportOrder } from "../frontend/src/screens/charts.js";
import { aboutPage } from "../frontend/src/shared/about.js";
import { ICONS } from "../frontend/src/helpers/icons.js";
import { CARDS_OF_REPORT, reportCards } from "../rootfs/app/services/chart-data.js";
import { annotations, parts, reportHtml, reportPdf } from "../rootfs/app/reports/report.js";
import { Store, normalize } from "../rootfs/app/data/store.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";
import { close, enable } from "./_server.mjs";
import { home } from "./fixtures/home.mjs";

after(close);
const NOW = new Date(2026, 11, 25, 10, 0).getTime();
const ALL = ["resumo", "parados", "habito", "checklists", "ritmo", "pessoas", "blocos"];
const with_ = (app) => ({ ...home(NOW), app: { ...home(NOW).app, ...app } });
/** O relatório da casa inventada, como [resumo] [parados+habito…] [blocos]. */
const done = (app, order) => parts(annotations(with_(app), { now: NOW, ordem: order })).map((p) => (p.numeros ? "resumo" : p.graficos ? p.graficos.map((c) => c.id).join("+") : p.blocos ? "blocos" : p.frase));

describe("1.129.0 a ordem do Relatório", () => {
  it("os cartões: os dos Gráficos, com o nome e o ícone deles, e no fim os blocos", () => {
    assert.deepEqual(CARDS_OF_REPORT, ALL);
    assert.deepEqual(REPORT_CARDS.map((c) => c.titulo), ["Resumo", "Blocos parados", "Hábito de escrita", "Itens sem marcar há muito tempo", "Ritmo de escrita", "Quem escreve", "Blocos e folhas"]);
    for (const c of REPORT_CARDS) assert.ok(ICONS[c.ic], `o ícone ${c.ic} existe`);
  });
  it("sem nada guardado, a de sempre; a guardada primeiro, um cartão novo no fim, e os escondidos fora", () => {
    assert.deepEqual(reportCards({}), ALL);
    assert.deepEqual(reportCards(), ALL);
    assert.deepEqual(reportCards({ relatorio_ordem: ["blocos", "velho", "ritmo", "blocos"], relatorio_ocultos: ["habito"] }), ["blocos", "ritmo", "resumo", "parados", "checklists", "pessoas"]);
    // o que a tela pede vale na hora, sem esperar o ajuste ser gravado
    assert.deepEqual(reportCards({ relatorio_ordem: ["ritmo"] }, ["blocos", "blocos", "x", "resumo"]), ["blocos", "resumo"]);
    assert.deepEqual(reportCards({}, [""]), []);
  });
  it("os gráficos seguidos ficam lado a lado; os blocos podem ir para o começo ou para o meio", () => {
    assert.deepEqual(done({}), ["resumo", "parados+habito+checklists+ritmo+pessoas", "blocos"]);
    assert.deepEqual(done({ relatorio_ordem: ["blocos", "ritmo", "resumo"] }), ["blocos", "ritmo", "resumo", "parados+habito+checklists+pessoas"]);
    assert.deepEqual(done({ relatorio_ordem: ["ritmo", "resumo"], relatorio_ocultos: ["resumo", "blocos"] }), ["ritmo+parados+habito+checklists+pessoas"]);
    assert.deepEqual(done({ owners_off: true }, ["pessoas", "habito"]), ["habito"], "sem o Controle por pessoa, sem o Quem escreve");
  });
  it("tudo escondido: a frase diz onde mostrar; sem bloco nenhum, a de sempre", () => {
    assert.deepEqual(done({ relatorio_ocultos: ALL }), ["Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões."]);
    assert.deepEqual(done({}, []), ["Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões."]);
    assert.deepEqual(parts(annotations({ blocks: [], pages: [] }, { now: NOW, ordem: [] })), [{ frase: "O relatório aparece quando houver folhas escritas." }]);
  });
  it("a tela e o PDF saem na mesma ordem e sem os escondidos", () => {
    const rep = annotations(with_({ relatorio_ordem: ["ritmo", "blocos", "resumo"], relatorio_ocultos: ["habito", "parados"] }), { now: NOW });
    const onScreen = [...reportHtml(rep, { parte: true }).matchAll(/<section class="g" data-g="(\w+)"|<div class="(overview)"|<section class="(block-item)"/g)].map((m) => m[1] || m[2] || m[3]);
    assert.deepEqual(onScreen, ["ritmo", "block-item", "block-item", "block-item", "block-item", "overview", "checklists", "pessoas"]);
    const pdf = reportPdf(rep).toString("latin1");
    const where = ["Ritmo de escrita", "Mercado", "Ideias soltas", "Parados", "Itens sem marcar", "Quem escreve"].map((t) => pdf.indexOf(`(${t}`));
    assert.ok(where.every((n, i) => n > (i ? where[i - 1] : 0)), `o PDF na ordem (${where})`);
    assert.ok(!pdf.includes("bito de escrita)") && !pdf.includes("(Blocos parados)"), "sem os escondidos");
    assert.ok(reportPdf(annotations(home(NOW), { now: NOW, ordem: [] })).toString("latin1").includes("(Todos os cart\\365es est\\343o escondidos."), "tudo escondido: a frase também no PDF");
  });
  it("o PDF abre outra página quando os números não cabem no fim da de antes", () => {
    const sheets = Array.from({ length: 60 }, (_, i) => ({ id: `f${i}`, block: "mercado0001", text: `Folha ${i}`, times: [], created: NOW + i, updated: NOW + i }));
    const fullScreen = home(NOW);
    for (let n = 1; n <= sheets.length; n += 3) {
      const rep = annotations({ ...fullScreen, pages: sheets.slice(0, n) }, { now: NOW, bloco: "mercado0001", ordem: ["blocos", "resumo"] });
      for (const [, y] of reportPdf(rep).toString("latin1").matchAll(/[\d.]+ ([\d.]+) Td \(Parados\) Tj/g)) assert.ok(Number(y) > 64, `os números acima do rodapé (${n} folhas: ${y})`);
    }
  });
});

describe("1.129.0 a janela da Ordem dos cartões do Relatório", () => {
  const icon = (n) => html`<i data-ic=${n}></i>`;
  const host = (app = {}) => ({
    saved: [],
    _app: (k, d) => (app[k] === undefined ? d : app[k]),
    _ownersOn: () => app.owners_off !== true,
    _saveSettings(c) {
      this.saved.push(c);
      Object.assign(app, c.app);
    },
    _sheetHead: (t) => html`<h3>${t}</h3>`,
    _switch: (on, label, ev) => html`<input type="checkbox" aria-label=${label} .checked=${on} @change=${ev} />`,
  });
  const rows = (h) => [...render(renderReportOrder(h, icon)).html.matchAll(/data-card="([^"]+)"/g)].map((m) => m[1]);
  it("uma linha por cartão, com a frase dela, e guarda à parte dos Gráficos", () => {
    const h = host({ charts_order: ["ritmo"], charts_hidden: ["habito"] });
    assert.deepEqual(rows(h), ALL, "a ordem dos Gráficos não mexe nesta");
    assert.match(render(renderReportOrder(h, icon)).html, /<p class="sheet-note top">A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa\.<\/p>/);
    fire(renderReportOrder(h, icon), "Mostrar Blocos e folhas", "change", { target: { checked: false } });
    assert.deepEqual(h.saved.at(-1), { app: { relatorio_ocultos: ["blocos"] } });
    fire(renderReportOrder(h, icon), "Mostrar Blocos e folhas", "change", { target: { checked: true } });
    assert.deepEqual(h.saved.at(-1), { app: { relatorio_ocultos: null } });
    assert.deepEqual(rows(host({ owners_off: true })), ALL.filter((id) => id !== "pessoas"));
  });
  it("o Voltar à ordem de sempre só vale com uma ordem própria", () => {
    assert.match(render(renderReportOrder(host(), icon)).html, /<div class="sheet-actions"><button type="button" class="btn outline" disabled/);
    const h = host({ relatorio_ordem: ["blocos"] });
    assert.deepEqual(rows(h).slice(0, 2), ["blocos", "resumo"]);
    fire(renderReportOrder(h, icon), "Voltar à ordem de sempre");
    assert.deepEqual(h.saved.at(-1), { app: { relatorio_ordem: null } });
  });
});

describe("1.129.0 o servidor", () => {
  it("guarda a ordem e os escondidos do Relatório, e um backup importado leva os dois junto", () => {
    const store = new Store(tmpDir(), fakeLog());
    store.saveSettings({ app: { relatorio_ordem: ["blocos", "resumo"], relatorio_ocultos: ["habito"] } });
    const back = normalize(JSON.parse(JSON.stringify(store.data))).app;
    assert.deepEqual([back.relatorio_ordem, back.relatorio_ocultos], [["blocos", "resumo"], ["habito"]]);
    store.saveSettings({ app: { relatorio_ordem: null, relatorio_ocultos: null } });
    assert.deepEqual([store.data.app.relatorio_ordem, store.data.app.relatorio_ocultos], [undefined, undefined]);
    store.flush();
  });
  it("o relatório sai na ordem guardada ou na que a tela pede; as Novidades da versão, do CHANGELOG.md", async () => {
    const s = await enable(with_({ relatorio_ordem: ["ritmo"], relatorio_ocultos: ["resumo"] }));
    const cardList = async (q = "") => [...(await (await fetch(`${s.url}/relatorio?parte=1${q}`)).text()).matchAll(/data-g="(\w+)"|<div class="(overview)"/g)].map((m) => m[1] || m[2]);
    assert.deepEqual(await cardList(), ["ritmo", "parados", "habito", "checklists", "pessoas"]);
    assert.deepEqual(await cardList("&ordem=habito,resumo"), ["habito", "overview"]);
    assert.deepEqual(await cardList("&ordem="), []);
    const pdf = await (await fetch(`${s.url}/relatorio.pdf?ordem=habito`)).arrayBuffer();
    assert.match(Buffer.from(pdf).toString("latin1"), /bito de escrita\) Tj/);
    const ana = await s.tela("u-ana");
    const { versoes: versions } = await ana("novidades");
    assert.match(versions[0].versao, /^\d+\.\d+\.\d+$/);
    assert.ok(versions[0].itens.length);
  });
});

describe("1.129.0 as Novidades da versão, no Sobre", () => {
  it("a de agora à vista, as de antes numa linha que dobra; sem elas, sem o cartão", () => {
    const about = (newsItems) => render(aboutPage({ app: "MemorIA", version: "1.2.0", novidades: newsItems })).html;
    for (const nothingVal of [undefined, null, []]) assert.doesNotMatch(about(nothingVal), /about-news/);
    const v = (version, ...items) => ({ versao: version, itens: items });
    const so = about([v("1.2.0", "**Salvar**: fica à vista.")]);
    assert.match(so, /Novidades da versão<\/h2>/);
    assert.match(so.split(/<!--[^>]*-->/).join(""), /Versão 1\.2\.0<\/h3>[\s\S]*<li><b>Salvar<\/b>: fica à vista\.<\/li>/);
    assert.doesNotMatch(so, /Versões anteriores/, "só uma: nada para dobrar");
    assert.match(about([v("1.2.0", "a"), v("1.1.0", "b")]), /class="news-before is-closed"[\s\S]*Versões anteriores[\s\S]*Versão 1\.1\.0/);
  });
});
