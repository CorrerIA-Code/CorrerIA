// ResolvIA: o botão do alto diz só «Adicionar» e faz o mesmo que o + da barra (o _addHere: em Mais › Listas, uma lista nova); com o servidor do app,
// a janela Nova lista daqui (o Nome e a Cor); o Nova lista no fim só sem nenhuma lista. Listas inventadas.
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { taskOrItem } from "../frontend/src/helpers/util.js";
import { describe, it } from "node:test";

const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");

/** Um método do painel, para rodar com um this de mentira. */
function method(subscription) {
  const i = src.indexOf(`  ${subscription} {`);
  assert.ok(i > 0, subscription);
  const body = src.slice(src.indexOf("{", i) + 1, src.indexOf("\n  }\n", i));
  const args = subscription.slice(subscription.indexOf("(") + 1, subscription.lastIndexOf(")"));
  const f = new Function("taskOrItem", ...args.split(",").map((a) => a.trim()).filter(Boolean), body);
  return function (...a) {
    return f.call(this, taskOrItem, ...a);
  };
}

describe("2.149.0: Mais › Listas, o Adicionar do alto cria a lista", () => {
  const addHere = method("_addHere(view)");
  const newList = method("_newList()");
  const addList = method("_addList(view)");
  const fake = (admin = true, remote = true) => {
    const done = [];
    return {
      feito: done,
      _L: [{ id: "todo.compras" }], // Sem nenhuma lista, toda tela cria a primeira (list-screens.test.mjs)
      _addList(view) { return addList.call(this, view); },
      _prefsRemote: remote,
      _canNewList: () => admin,
      _openNewList: () => done.push("janela"),
      _openInHA: (p) => done.push(p),
      _openAdd: (id) => done.push(["item", id]),
      _newList() { return newList.call(this); },
    };
  };

  it("em Listas, o Adicionar abre a Nova lista do app; sem o servidor do app, a do Home Assistant", () => {
    let t = fake();
    addHere.call(t, { name: "listas" });
    assert.deepEqual(t.feito, ["janela"]);
    t = fake(true, false);
    addHere.call(t, { name: "listas" });
    assert.deepEqual(t.feito, ["/config/integrations/dashboard/add?domain=local_todo"]);
  });

  it("quem não administra, e as outras telas, adicionam um item (numa lista, nela)", () => {
    let t = fake(false);
    addHere.call(t, { name: "listas" });
    assert.deepEqual(t.feito, [["item", null]]);
    t = fake();
    addHere.call(t, { name: "list", id: "todo.compras" });
    addHere.call(t, { name: "home" });
    assert.deepEqual(t.feito, [["item", "todo.compras"], ["item", null]]);
  });

  it("o botão do alto diz só Adicionar e chama o _addHere; o Nova lista no fim só sem nenhuma lista", () => {
    const i = src.indexOf("  _renderTopActs() {");
    const top = src.slice(i, src.indexOf("\n  }\n", i));
    assert.match(top, /<button class="btn new-button sm" aria-label=\$\{this\._addButtonLabel\(this\._view\(\)\)\} title=\$\{this\._addName\(this\._view\(\)\)\} @click=\$\{\(\) => this\._addHere\(this\._view\(\)\)\}>\$\{icon\("plus"\)\}Adicionar<\/button>/);
    assert.doesNotMatch(top, /Adicionar item|Nova lista/);
    assert.match(src, /\$\{this\._L\.length \? nothing : this\._renderNewList\(\)\}/);
    assert.match(src, /<button class="tab fab" @click=\$\{\(\) => this\._addHere\(view\)\} aria-label=\$\{this\._addButtonLabel\(view\)\} title=\$\{this\._addName\(view\)\}>/);
  });

  it("o nome do botão começa por Adicionar e o title diz o que ele cria", () => {
    const addName = method("_addName(view)");
    const addLabel = method("_addButtonLabel(view)");
    const t = (admin) => { const o = { ...fake(admin), _addName: (v) => addName.call(o, v), _list: (id) => ({ id, shopping: id === "todo.compras" }) }; return o; };
    assert.equal(addName.call(t(true), { name: "listas" }), "Nova lista");
    assert.equal(addLabel.call(t(true), { name: "listas" }), "Adicionar: nova lista");
    assert.equal(addLabel.call(t(false), { name: "listas" }), "Adicionar: nova tarefa");
    assert.equal(addLabel.call(t(true), { name: "list", id: "todo.casa" }), "Adicionar: nova tarefa");
    assert.equal(addLabel.call(t(true), { name: "list", id: "todo.compras" }), "Adicionar: novo item", "na lista de compras");
    assert.equal(addName.call(t(true), { name: "home" }), "Nova tarefa");
  });
});
