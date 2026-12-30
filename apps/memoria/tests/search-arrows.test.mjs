// MemorIA: as listas de cada busca, marcadas para o keyboard-keys.js: o cartão (data-resultados) e a linha (data-resultado). Em todas, o primeiro botão da
// linha é o que abre o bloco, a folha ou a categoria; o lápis vem depois.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const read = (f) => readFileSync(new URL(`../frontend/src/${f}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const src = read("memoria-app.js");
const has = (...excerpts) => excerpts.forEach((t) => assert.ok(src.includes(t), t));

describe("as listas que as setas percorrem a partir da busca", () => {
  it("a lateral do computador", () => has('<div class="side-lists" data-resultados>', '<button class="side-list" data-resultado '));

  it("os blocos: as capas, a lista e os arquivados", () => {
    has('<div class="shelf" data-resultados>', '<div class="capa" data-resultado ', '<button class="row block-row arch-row" data-resultado ');
    assert.equal(src.match(/<div class="panel shelf-list"[^>]*/g).filter((t) => !t.includes("data-resultados")).length, 0, "toda lista de blocos");
    assert.equal(src.match(/<div class="bl-linha"[^>]*/g).filter((t) => !t.includes("data-resultado")).length, 0, "toda linha de bloco");
    assert.match(src, /<button class="row block-row selr \$\{on \? "on" : ""\}" data-resultado /, "também no Selecionar");
  });

  it("as folhas e as Categorias", () => {
    has('<button class="row cat-row" data-resultado ', 'id="cats-ativas" data-resultados>', 'id="cats-inativas" data-inicio-fechado data-resultados>');
    const sheets = read("pages.js");
    for (const t of ['<div class="panel shelf-list" data-resultados>', '<button class="row block-row folha" data-resultado ']) assert.ok(sheets.includes(t), t);
  });

  it("o lápis vem depois do que abre", () => {
    for (const name of ["_renderCovers", "_renderShelfList"]) {
      const i = src.indexOf(`\n  ${name}(`);
      const m = src.slice(i, src.indexOf("\n  }\n", i));
      assert.ok(m.indexOf("_pencil(") > m.indexOf("data-resultado "), name);
    }
  });
});
