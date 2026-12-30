// As escolhas e o Baixar PDF num cartão, na largura toda dele.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const read = (f) => readFileSync(new URL(`../frontend/src/${f}`, import.meta.url), "utf8").replace(/\s+/g, " ");

describe("1.98.1: o Relatório na largura toda", () => {
  it("as escolhas num cartão", () => {
    // O cartão do Filtros de Blocos (.alto-lista), com o mesmo respiro. Só o Filtros no cartão, e o Baixar PDF embaixo dele
    assert.match(read("memoria-app.js"), /<div class="rep-tools"> \$\{esc \? html`<div class="panel alto-lista">\$\{filters\}<\/div>` : nothing\}/);
    assert.match(read("styles.js"), /\.rep-tools > \.panel\.alto-lista \{ margin: 0; \}/);
  });
  it("sem o limite da largura", () => {
    const css = read("styles.js");
    assert.match(css, /\.rep-tools \{ display: grid; grid-template-columns: minmax\(0, 1fr\); gap: 18px; \}/);
    // Os grupos de botões, um em cada linha
    assert.match(css, /\.rep-tools \.filtros \{ display: grid; grid-template-columns: minmax\(0, 1fr\); gap: 18px; \}/, "um grupo por linha, na largura toda");
    assert.match(css, /@media \(min-width: 1000px\) \{ \.rep-tools > \.btn \{ justify-self: end; width: 280px; \} \}/, "o Baixar PDF com 280 px, à direita");
    assert.doesNotMatch(css, /\.rep-tools \{[^}]*max-width/);
  });
});
