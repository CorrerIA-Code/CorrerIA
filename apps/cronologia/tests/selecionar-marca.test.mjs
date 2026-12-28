// No Selecionar de Mais › Rotinas, a marca de cada linha (.sel-mark) é o primeiro filho do botão, antes do ícone (.tile). No lugar da seta, o lápis
// fora do botão, só fora da seleção.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const src = readFileSync(new URL("../frontend/src/screens/routines/models.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");

describe("Selecionar: a marca de cada linha à esquerda (1.157.0)", () => {
  it("a .sel-mark vem antes do .tile, e o lápis só sem a seleção", () => {
    const i = src.indexOf('<button class="row cat-row');
    assert.ok(i > 0, "a linha do catálogo");
    const fim = src.indexOf("</button>", i);
    const linha = src.slice(i, fim);
    const marca = linha.indexOf('class="sel-mark ');
    const tile = linha.indexOf('class="tile"');
    assert.ok(marca > 0 && tile > 0 && marca < tile, "a marca antes do ícone");
    assert.doesNotMatch(linha, /chevron-right/, "sem a seta dentro da linha");
    assert.match(src, /const lapis = !sel && c\.uid && this\._canEdit\(c\.cal\)/, "o lápis só fora da seleção");
  });
});
