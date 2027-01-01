// O Alterar vários blocos (frontend/src/screens/selection.js) com o caderno do servidor do outro lado: o Desfazer, também quando a rede cai no meio.
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { click, hostOf } from "./_lit.mjs";
import { tmpDir, fakeLog } from "./_helpers.mjs";
import { Store } from "../rootfs/app/data/store.js";

const { SelectionMixin } = await import("../frontend/src/screens/selection.js");

class Shelf extends hostOf(SelectionMixin) {
  constructor() {
    super();
    this.store = new Store(tmpDir("memoria-sel-"), fakeLog());
    this.fits = Infinity; // quantos ainda gravam antes de a rede cair
    this._data = { blocks: [] };
    this.api = {
      saveBlock: async (b) => {
        if (this.fits-- <= 0) throw new Error("Sem conexão. Tente de novo.");
        return structuredClone(this.store.saveBlock(b));
      },
    };
  }
  _block(id) { return this._data.blocks.find((b) => b.id === id); }
  _putBlock(b) { this._data.blocks = [...this._data.blocks.filter((x) => x.id !== b.id), b]; }
  _cats() { return this.store.data.categories; }
  _catsOn() { return true; }
  _ownersOn() { return true; }
  _whoNames() { return ["Ana", "Beto"]; }
  _personColor() { return ""; }
  _cv() { return ""; }
  _selEnd() { this._sel = null; }
}

describe("Alterar vários blocos", () => {
  let t, ids, home, trip;
  const categories = () => ids.map((id) => t.store.block(id).category || "");
  const apply = async () => {
    t._openBulk(t._data.blocks);
    t._setForm({ category: trip.id });
    click(t._renderBulkSheet(), "Aplicar");
    await new Promise((ok) => setImmediate(ok));
  };
  beforeEach(() => {
    t = new Shelf();
    home = t.store.saveCategory({ name: "Casa" });
    trip = t.store.saveCategory({ name: "Viagem" });
    ids = ["Malas", "Passeios", "Compras"].map((name, i) => {
      const b = t.store.saveBlock({ name, ...(i ? {} : { category: home.id }) });
      t._putBlock(structuredClone(b));
      return b.id;
    });
    t._sel = new Set(ids);
  });

  it("todos mudam, a seleção acaba e o Desfazer devolve cada um ao que era", async () => {
    await apply();
    assert.deepEqual([categories(), t.toasts, t._sel], [[trip.id, trip.id, trip.id], ["3 blocos alterados"], null]);
    await t.undos.at(-1).run();
    assert.deepEqual(categories(), [home.id, "", ""]);
  });

  it("parou no meio: diz quantos mudaram, e o Desfazer volta só esses; a seleção fica para tentar o resto", async () => {
    t.fits = 2;
    await apply();
    assert.deepEqual(categories(), [trip.id, trip.id, ""]);
    assert.deepEqual([t.toasts, t.undos.at(-1)?.label, t._sel.size], [["2 de 3 blocos alterados. Não consegui o resto: Sem conexão. Tente de novo."], "Desfazer", 3]);
    t.fits = Infinity;
    await t.undos.at(-1).run();
    assert.deepEqual(categories(), [home.id, "", ""]);
    // de novo, agora inteiro
    await apply();
    assert.deepEqual([categories(), t.toasts.at(-1)], [[trip.id, trip.id, trip.id], "3 blocos alterados"]);
  });

  it("nenhum mudou: só o motivo, sem Desfazer; e o Desfazer que falha diz por quê", async () => {
    t.fits = 0;
    await apply();
    assert.deepEqual([t.toasts, t.undos], [["Não consegui alterar: Sem conexão. Tente de novo."], [null]]);
    t.fits = Infinity;
    await apply();
    t.fits = 0;
    await t.undos.at(-1).run();
    assert.equal(t.toasts.at(-1), "Não consegui desfazer: Sem conexão. Tente de novo.");
  });
});
