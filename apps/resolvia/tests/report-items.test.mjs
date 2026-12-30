// A tela do Relatório tem o Mostrar o que falta (o do InventarIA), desligado de início e guardado no aparelho; a parte da tela e o PDF pedem itens=1 ou
// itens=0.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const read = (f) => readFileSync(new URL(`../frontend/src/${f}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const app = read("resolvia-panel.js");
const css = read("styles.js").replace(/\s+/g, " ");
const body = (name) => {
  const i = app.indexOf(`  ${name}(`);
  assert.ok(i > 0, name);
  return app.slice(i, app.indexOf("\n  }\n", i));
};

describe("o Mostrar o que falta do Relatório", () => {
  it("guardado no aparelho, desligado de início", () => {
    assert.match(app, /const REP_ITEMS_KEY = "resolvia\.relatorioItens";/);
    assert.match(body("_repItems"), /store\.get\(REP_ITEMS_KEY, false\) === true/);
    assert.match(body("_setRepItems"), /store\.set\(REP_ITEMS_KEY, !!on\)/);
  });
  it("a parte da tela e o PDF dizem itens=1 ou itens=0", () => {
    assert.match(body("_repQuery"), /q\.set\("itens", this\._repItems\(\) \? "1" : "0"\)/);
  });
  it("a chave fica entre a lista e o Baixar PDF, com o ícone e o nome", () => {
    const r = body("_renderReport");
    const i = r.indexOf('role="radiogroup"'), j = r.indexOf('class="btn outline rep-sw"'), k = r.indexOf("Baixar PDF</");
    assert.ok(i > 0 && j > i && k > j, "a lista, o Mostrar o que falta e o Baixar PDF");
    assert.match(r, /<span class="rep-sw-l">\$\{icon\("list"\)\}<span>Mostrar o que falta<\/span><\/span>/);
    assert.match(r, /role="switch" \.checked=\$\{this\._repItems\(\)\} @change=\$\{\(e\) => this\._setRepItems\(e\.target\.checked\)\} aria-label="Mostrar o que falta"/);
  });
  it("o CSS: o nome à esquerda e a chave à direita; a chave embaixo das listas, e o Baixar PDF fora, à direita", () => {
    assert.match(css, /\.rep-tools \.btn\.rep-sw \{ justify-content: space-between;/);
    assert.match(css, /\.rep-filter \{ display: grid; grid-template-columns: minmax\(0, 1fr\); gap: 18px; \}/);
    assert.ok(css.includes("@media (min-width: 1000px) { .rep-tools > .btn { justify-self: end; width: 280px; } }"), "o Baixar PDF com 280 px, à direita");
  });
  it("2.177.1: as escolhas no Filtros, que fecha pelo título, e o Baixar PDF fora do cartão", () => {
    const r = body("_renderReport").replace(/\s+/g, " ");
    assert.match(app, /const REP_FILTERS_KEY = "resolvia-relatorio-filtros-fechado";/);
    assert.match(r, /const shut = closedTop\(store\.get\(REP_FILTERS_KEY\)\);/);
    assert.match(r, /<div class="rep-tools"> <div class="panel upper-list"> <button type="button" class="filters-label" id="rep-filters" tabindex="-1" aria-expanded=\$\{shut \? "false" : "true"\}/);
    const card = r.slice(r.indexOf('<div class="panel upper-list">'), r.indexOf("${nothingVal"));
    assert.ok(card.includes('aria-labelledby="rep-items"') && !card.includes("<select") && card.includes("Mostrar o que falta") && !card.includes("Baixar PDF"), "a lista e o Mostrar o que falta dentro; o Baixar PDF fora");
    assert.doesNotMatch(css, /\.rep-tools \{[^}]*max-width/, "sem o limite da largura");
  });
});
