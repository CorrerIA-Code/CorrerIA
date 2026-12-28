// No computador, a tela na largura toda ao lado da barra lateral, como a Conversa do CorrerIA; nada de largura máxima.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const css = readFileSync(new URL("../frontend/src/styles/styles.js", import.meta.url), "utf8").replace(/\s+/g, " ");

describe("1.159.0: a tela na largura toda no computador", () => {
  it("sem a largura máxima de antes", () => {
    assert.match(css, /@media \(min-width: 1000px\) \{ \/\* 1\.159\.0[^*]*\*\/ \.page \{ max-width: none; padding: 28px 40px 72px; \}/);
    assert.doesNotMatch(css, /\.page \{ max-width: 1040px/);
  });
});
