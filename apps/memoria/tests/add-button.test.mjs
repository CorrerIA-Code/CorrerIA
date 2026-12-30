// O botão do alto e o + da barra mostram só Adicionar; o nome (aria-label) começa por ele, como o addButton do CorrerIA, e o title diz o que
// ele cria naquela tela.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const src = readFileSync(new URL("../frontend/src/core/memoria-app.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");

/** Um método do app, para rodar com um this de mentira. */
function method(subscription) {
  const i = src.indexOf(`  ${subscription} {`);
  assert.ok(i > 0, subscription);
  const body = src.slice(src.indexOf("{", i) + 1, src.indexOf("\n  }\n", i));
  const args = subscription.slice(subscription.indexOf("(") + 1, subscription.lastIndexOf(")"));
  return new Function(...args.split(",").map((a) => a.trim()).filter(Boolean), body);
}

describe("1.108.4: o Adicionar do alto se chama sempre Adicionar", () => {
  const addLabel = method("_addLabel(view)");
  const addText = method("_addButtonLabel(view)");
  const t = { _addLabel: (v) => addLabel.call(t, v) };

  it("o nome começa por Adicionar; com uma coisa só, ela vem depois, em minúsculas", () => {
    assert.equal(addText.call(t, { name: "shelf" }), "Adicionar: novo bloco");
    assert.equal(addText.call(t, { name: "categorias" }), "Adicionar: nova categoria");
    assert.equal(addText.call(t, { name: "now" }), "Adicionar");
    assert.equal(addText.call(t, { name: "block", id: "ideias" }), "Adicionar");
    assert.equal(addLabel.call(t, { name: "shelf" }), "Novo bloco");
  });

  it("na tela, o botão do alto diz só Adicionar; o + da barra, só o ícone; os dois com o nome e o title", () => {
    const i = src.indexOf("  _renderAddTop() {");
    const top = src.slice(i, src.indexOf("\n  }\n", i));
    assert.match(top, /<button class="btn new-button add-top" aria-label=\$\{this\._addButtonLabel\(v\)\} title=\$\{this\._addLabel\(v\)\} @click=\$\{\(\) => this\._addHere\(v\)\}>\$\{icon\("plus"\)\}Adicionar<\/button>/);
    assert.match(src, /<button class="tab fab" @click=\$\{\(\) => this\._addHere\(view\)\} aria-label=\$\{this\._addButtonLabel\(view\)\} title=\$\{this\._addLabel\(view\)\}>\n\s*<span class="pill">\$\{icon\("plus"\)\}<\/span>/);
  });
});
