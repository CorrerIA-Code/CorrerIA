// ResolvIA: a janela não leva a cor da lista; a cor fica nos botões das listas, no destino de cada item lido e nas amostras e ícones do
// Personalizar, cada um com o seu style. O tests/e2e/rv_agora.py confere as cores de verdade, na janela aberta.
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { describe, it } from "node:test";

const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");

describe("2.165.10: a cor da lista só no botão, a janela com a cor do app", () => {
  it("a janela (.sheet) sem a cor da lista escolhida", () => {
    const janela = /<div class="sheet [^\n]*role="dialog"[^\n]*>/.exec(src)[0];
    assert.doesNotMatch(janela, /_sheetStyle|--rv-accent|colorVars/, janela);
    assert.ok(!src.includes("_sheetStyle()"), "o _sheetStyle saiu");
  });
  it("o que mostra a lista continua na cor dela, com o seu style", () => {
    assert.match(src, /<button class="pick list \$\{f\.target === t\.id \? "on" : ""\}" style=\$\{colorVars\(t\.color, this\._dark\)\}/);
    assert.match(src, /<label class="imp-dest" style=\$\{colorVars\(dest\.color, this\._dark\)\}>/);
    assert.match(src, /<div class="icon-grid" style=\$\{colorVars\(color, this\._dark\)\}>/);
    // As cores em botões com o nome (o colorPicker do look.js), cada um com a sua
    assert.match(src, /\$\{colorPicker\(\{ palette: PALETTE, value: color\.none \? "" : color\.id, rotulo: "Cor"/);
  });
});
