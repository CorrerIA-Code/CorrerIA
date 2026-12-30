// Os espaçamentos do Resumo do Relatório e dos Gráficos: os dos cartões e dos campos seguem o padrão.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const read = (f) => readFileSync(new URL(`../frontend/src/${f}`, import.meta.url), "utf8").replace(/\s+/g, " ");

describe("1.179.0: os vãos", () => {
  it("o Extrato de um período: 14 px até a linha, 18 px até o Procurar", () => {
    assert.match(read("cal-styles.js"), /\.plog-result \{ display: flex; align-items: center; gap: 10px; padding: 4px 0 14px; margin-bottom: 18px; border-bottom: 1px solid var\(--rv-line\); \}/);
  });
  it("o Resumo (Relatório e Gráficos) com 18 px embaixo; o título do campo do Filtros a 7 px", () => {
    const g = read("charts-report.js");
    assert.match(g, /\.g-panel \{ padding-bottom: 14px; \}/);
    assert.match(g, /\.g-panel > \.g-kpis:last-child \{ margin-bottom: 4px; \}/);
    assert.match(g, /\.g-filters \.field \{ margin: 14px 0 0; gap: 7px; \}/);
    assert.match(g, /<div class="panel g-panel g-full" id="cr-resumo">/); // Na grade dos outros, na largura toda
  });
  it("o Filtros dos Gráficos é o cartão do alto das listas, com a linha que fecha", () => {
    const g = read("charts-report.js");
    assert.match(g, /<div class="panel upper-list g-filters" id="cg-filtros">/);
    assert.match(g, /class="grouping-l filters-l" id="cg-filters-l" tabindex="-1"/);
    assert.match(g, /<span class="grouping-val">· \$\{valFilters\}<\/span>/);
    assert.doesNotMatch(g, /_secHead\("sliders-horizontal", "Filtros"\)/);
  });
  it("o fechado fica no aparelho; na primeira vez, fechado só no celular", async () => {
    const { installDom } = await import("./_dom.mjs");
    installDom();
    const { graphFiltersClosed, closeGraphFilters, GRAPH_FILTERS_CLOSED } = await import("../frontend/src/screens/reports/charts.js");
    const m = new Map();
    const store = { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, v) };
    const screen = globalThis.matchMedia;
    globalThis.matchMedia = () => ({ matches: true });
    assert.equal(graphFiltersClosed(store), false, "no computador, aberto de início");
    globalThis.matchMedia = screen;
    assert.equal(graphFiltersClosed(store), true, "no celular, fechado de início");
    let n = 0;
    closeGraphFilters(true, { requestUpdate: () => n++ }, store);
    assert.equal(m.get(GRAPH_FILTERS_CLOSED), "true");
    assert.equal(graphFiltersClosed(store), true);
    assert.equal(n, 1);
    closeGraphFilters(false, null, store);
    assert.equal(graphFiltersClosed(store), false);
    m.set(GRAPH_FILTERS_CLOSED, "{estragado");
    assert.equal(graphFiltersClosed(store), true, "o guardado estragado: como na primeira vez");
    closeGraphFilters(true, null, { setItem: () => { throw new Error("cheio"); } });
    assert.equal(graphFiltersClosed(null), true, "sem o aparelho: como na primeira vez");
  });
  it("o Relatório: o Período no cartão do Filtros e o Baixar PDF embaixo dele", () => {
    const g = read("charts-report.js");
    assert.match(g, /\.rep-tools \{ display: grid; grid-template-columns: minmax\(0, 1fr\); gap: 18px; margin: 0 0 18px; \}/);
    assert.match(read("styles.js"), /@media \(min-width: 1000px\) \{ \.rep-tools > \.btn \{ justify-self: end; width: 280px; \} \}/, "1.222.2: o Baixar PDF com 280 px, à direita");
    assert.doesNotMatch(g, /rep-sw|\.sw3|rep-pdf\.par/, "1.180.0: sem as chaves");
    assert.doesNotMatch(g, /minmax\(200px, 280px\)/, "sem o limite de 280 px");
  });
});
