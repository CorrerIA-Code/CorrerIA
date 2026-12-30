// No computador, os dois cartões como a Rotina da casa, na largura toda e em duas colunas
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");

describe("1.181.0: os Avisos do GerencIA e as Tarefas em duas colunas", () => {
  it("na largura toda da grade do Agora, as linhas em duas colunas e a linha fina em pé entre elas", () => {
    const css = read("frontend/src/styles/styles.js");
    assert.match(css, /\.now-grid > \.panel\.gerencia-notices,\s*\.now-grid > \.panel\.everyone \{\s*grid-column: 1 \/ -1;/);
    // A linha em pé dos avisos é um traço reto (o::after), não o box-shadow do aviso de cantos redondos
    assert.match(css, /\.now-grid \.panel\.gerencia-notices > \.bill:nth-child\(odd of \.bill\)::after \{[^}]*background: var\(--rv-line\);/);
    assert.match(css, /\.now-grid \.panel\.everyone > \.chore:not\(\.sem\):nth-child\(odd of \.chore:not\(\.sem\)\),\s*\.now-grid \.panel\.everyone > \.chore\.sem:nth-child\(odd of \.chore\.sem\) \{\s*box-shadow: inset -1px 0 0 var\(--rv-line\);/);
    assert.doesNotMatch(css, /\.now-grid\.solo \.panel\.gerencia-notices/, "a regra de um cartão só saiu: vale sempre");
    // só no computador: as regras ficam dentro do bloco de 1000 px
    const block = css.lastIndexOf("@media (min-width: 1000px)", css.indexOf(".now-grid > .panel.gerencia-notices"));
    assert.ok(block > 0);
  });
  it("as tarefas sem prazo com a classe sem (começam de novo na esquerda depois do título delas)", () => {
    assert.match(read("frontend/src/screens/routines/tasks.js"), /<div class="chore todo \$\{t\.done \? "done" : ""\} \$\{t\.overdue \? "late" : ""\} \$\{t\.undated \? "sem" : ""\}" data-resultado>/);
  });
});
