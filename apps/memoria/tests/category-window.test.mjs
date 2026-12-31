// A janela da categoria (frontend/src/screens/edit-block.js) com o caderno de verdade (data/store.js) no meio, sem navegador: duas pessoas mudando a
// mesma categoria ao mesmo tempo. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import "./_lit.mjs";
import { with_ } from "./_screen.mjs";
import { tmpDir, fakeLog } from "./_helpers.mjs";
import { Store } from "../rootfs/app/data/store.js";

const { EditBlock } = await import("../frontend/src/screens/edit-block.js");

describe("a janela da categoria", () => {
  it("manda só o que mudou: o nome que outra pessoa trocou com a janela aberta fica, e a cor escolhida entra", async () => {
    const store = new Store(tmpDir(), fakeLog());
    const sent = [];
    const screen = new (with_(EditBlock))({ saveCategory: (c) => (sent.push(c), store.saveCategory(c)) });
    Object.assign(screen, { _cats: () => store.data.categories, _putCategory() {}, _cursorNo() {}, _dialogSaved() {} });
    const cat = { ...store.saveCategory({ name: "Trabalho", color: "azul" }) };
    screen._openCategorySheet(cat);
    store.saveCategory({ id: cat.id, name: "Escritório" }); // de outro celular
    screen._setForm({ color: "verde" });
    await screen._saveCategorySheet();
    const now = store.category(cat.id);
    assert.deepEqual([sent, now.name, now.color, screen.toasts], [[{ id: cat.id, color: "verde" }], "Escritório", "verde", ["Categoria salva"]]);
    screen._openCategorySheet({ ...now });
    screen._setForm({ name: "Escritório novo", inactive: true });
    await screen._saveCategorySheet();
    screen._openCategorySheet(null);
    screen._setForm({ name: "Escola", color: "rosa" });
    await screen._saveCategorySheet();
    assert.deepEqual(sent.slice(1), [{ id: cat.id, name: "Escritório novo", inactive: true }, { name: "Escola", color: "rosa" }]);
  });
});
