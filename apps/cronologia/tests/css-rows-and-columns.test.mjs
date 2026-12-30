// CronologIA 1.182.0: as linhas e as colunas no CSS, com dados inventados.
// - a linha em pé dos Avisos do GerencIA é um traço reto (::after).
// - nas Tarefas, a linha deitada entre as linhas, além da linha em pé.
// - a grade das Pessoas sem o vão entre as linhas: a linha vai até o final.
// - o Para pontuar hoje, as Rotinas futuras (cada dia) e as seções de Mais › Rotinas em duas colunas no computador.
// - o span inline de uma escolha não quebra a .choice-line: os três botões cabem numa linha só.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");
/** O bloco que começa no último `@media (min-width: 1000px)` antes do seletor. */
const insideComputer = (css, sel) => {
  const i = css.indexOf(sel);
  assert.ok(i > 0, `${sel} está no CSS`);
  const m = css.lastIndexOf("@media (min-width: 1000px)", i);
  assert.ok(m > 0 && css.lastIndexOf("@media", i) === m, `${sel} só no computador`);
};

describe("1.182.0: as linhas e as duas colunas", () => {
  it("os Avisos do GerencIA: um traço reto do lado de fora do aviso da esquerda, também na margem", () => {
    const css = read("frontend/src/styles/styles.js");
    assert.match(css, /\.now-grid \.panel\.gerencia-notices > \.bill \{\s*position: relative;/);
    assert.match(css, /\.now-grid \.panel\.gerencia-notices > \.bill:nth-child\(odd of \.bill\) \{\s*margin-right: 0;\s*padding-right: 20px;/);
    assert.match(css, /\.now-grid \.panel\.gerencia-notices > \.bill:nth-child\(odd of \.bill\)::after \{\s*content: "";\s*position: absolute;\s*top: -2px;\s*bottom: -2px;\s*right: 0;\s*width: 1px;\s*background: var\(--rv-line\);/);
    assert.doesNotMatch(css, /\.gerencia-notices > \.bill:nth-child\(odd of \.bill\) \{\s*box-shadow/);
    insideComputer(css, ".now-grid .panel.gerencia-notices > .bill:nth-child(odd of .bill)::after");
  });

  it("as Tarefas: a linha deitada entre as linhas, menos nas duas primeiras de cada parte", () => {
    const css = read("frontend/src/styles/styles.js");
    assert.match(css, /\.now-grid \.panel\.everyone > \.chore \{\s*border-top: 1px solid var\(--rv-line\);/);
    assert.match(css, /\.now-grid \.panel\.everyone > \.chore:not\(\.sem\):nth-child\(-n \+ 2 of \.chore:not\(\.sem\)\),\s*\.now-grid \.panel\.everyone > \.chore\.sem:nth-child\(-n \+ 2 of \.chore\.sem\) \{\s*border-top: 0;/);
    insideComputer(css, ".now-grid .panel.everyone > .chore {");
  });

  it("as Pessoas e pets: a grade sem o vão entre as linhas (a linha em pé vai de cima até o fim)", () => {
    const css = read("frontend/src/styles/cal-styles.js");
    assert.match(css, /#pessoas > \.people-field \{\s*display: grid;\s*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);\s*column-gap: 0;[\s\S]*?row-gap: 0;/);
  });

  it("o Para pontuar hoje, as Rotinas futuras e as seções de Mais › Rotinas em duas colunas, só no computador", () => {
    const css = read("frontend/src/styles/cal-styles.js");
    assert.match(css, /\.panel\.chores\.score-today,\s*\.panel\.chores\.score-future \.future-list,\s*\.panel\.cat-sec \{\s*display: grid;\s*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);/);
    assert.match(css, /\.panel\.chores\.score-today > :not\(\.chore\),\s*\.panel\.cat-sec > :not\(\.cat-line\) \{\s*grid-column: 1 \/ -1;/);
    assert.match(css, /\.panel\.chores\.score-future \.future-list > \.chore:nth-child\(odd of \.chore\),\s*\.panel\.cat-sec > \.cat-line:nth-child\(odd of \.cat-line\) \{\s*box-shadow: inset -1px 0 0 var\(--rv-line\);/);
    insideComputer(css, ".panel.chores.score-today,");
    // cada dia das Rotinas futuras é uma lista (o dia em cima, na largura toda)
    assert.match(read("frontend/src/screens/score/rewards.js"), /<p class="future-day">[\s\S]*?<div class="future-list">/);
  });

  it("uma escolha com o span inline cabe na linha só (o .sc-linha do no-clipping.js)", () => {
    assert.match(read("frontend/src/styles/styles.js"), /\.seg\.seg-grid\.choice-line > button \{\s*grid-column: auto !important;/);
  });
});
