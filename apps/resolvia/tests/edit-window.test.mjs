// tests: ResolvIA 2.140.0, a janela de uma tarefa pelo endereço: <tela>/?novo=item&janela=1&editar=<uid ou nome>&lista=<todo.x> abre a janela Editar
// da tarefa num quadro, e o InventarIA recebe o salvo depois de gravar (ou de apagar) e o fechou sem mudança.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { dashboard, screenOf } from "./_panel.mjs";
import { newDialogRequest, DialogMixin } from "../frontend/src/core/window-only.js";

const SCREEN = "https://casa.local:8123/api/hassio_ingress/Tk3n-Ab_12345";
const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");

describe("2.140.0: o endereço da janela de uma tarefa", () => {
  it("editar e lista juntos; o uid ou o nome, até 255 letras", () => {
    assert.deepEqual(newDialogRequest(`${SCREEN}/?novo=item&janela=1&editar=abc-123&lista=todo.casa`), {
      tipo: "item",
      janela: true,
      editar: "abc-123",
      lista: "todo.casa",
    });
    const name = encodeURIComponent("Trocar o filtro da geladeira");
    assert.equal(newDialogRequest(`${SCREEN}/?novo=item&janela=1&editar=${name}&lista=todo.casa`).editar, "Trocar o filtro da geladeira");
    assert.equal(newDialogRequest(`${SCREEN}/?novo=item&janela=1&editar=${"x".repeat(300)}&lista=todo.casa`).editar.length, 255);
  });
  it("sem a lista, com uma lista que não é todo.*, ou sem o editar: a janela de sempre", () => {
    for (const q of ["editar=abc", "editar=abc&lista=calendar.casa", "editar=abc&lista=todo.Casa%20X", "editar=%20&lista=todo.casa"]) {
      const p = newDialogRequest(`${SCREEN}/?novo=item&janela=1&${q}`);
      assert.equal(p.editar, undefined, q);
      assert.equal(p.lista, undefined, q);
    }
  });
  it("o _dialogRead guarda a tarefa e a lista", () => {
    const App = DialogMixin(class {});
    const app = new App();
    const win = { location: new URL(`${SCREEN}/?novo=item&janela=1&editar=abc&lista=todo.casa`), history: {}, addEventListener() {} };
    app._dialogRead(win);
    assert.deepEqual([app._dialog.editar, app._dialog.lista], ["abc", "todo.casa"]);
    app._dialogRead({ ...win, location: new URL(`${SCREEN}/?novo=item&janela=1`) });
    assert.deepEqual([app._dialog.editar, app._dialog.lista], ["", ""]);
  });
});

describe("2.140.0: a tarefa da janela", () => {
  const m = /_dialogTask\(l, key\) \{([\s\S]*?)\n  \}/.exec(src);
  assert.ok(m, "o _dialogTask");
  const find = new Function("l", "key", m[1]);
  const l = {
    items: [
      { uid: "u1", summary: "Lavar", status: "completed" },
      { uid: "u2", summary: "Lavar", status: "needs_action" },
      { uid: "u3", summary: "Secar", status: "needs_action" },
    ],
  };
  it("pelo uid, pelo nome (só as abertas) ou nada", () => {
    assert.equal(find(l, "u3").uid, "u3");
    assert.equal(find(l, "Lavar").uid, "u2");
    assert.equal(find(l, "u1"), null, "a resolvida não abre");
    assert.equal(find(l, "Passar"), null);
    assert.equal(find(null, "u3"), null);
    assert.equal(find({}, "u3"), null);
  });
  it("o _newOpen abre a janela Editar dela; o _newReady espera os itens da lista", () => {
    assert.match(src, /if \(this\._dialog && this\._dialog\.editar\) \{\s*const l = this\._list\(this\._dialog\.lista\);\s*const it = this\._dialogTask\(l, this\._dialog\.editar\);\s*if \(it && has\(l\.features, F\.UPDATE\)\) this\._openEdit\(l, it\);\s*return;/);
    assert.match(src, /this\._dialog\.editar && this\.hass && !\(this\._list\(this\._dialog\.lista\) \|\| \{\}\)\.items; i\+\+\)/);
  });
  it("sem a tarefa, a janela vazia diz o porquê", () => {
    assert.match(src, /const edit = !!this\._dialog\.editar;/);
    assert.match(src, /edit \? "Essa tarefa não está mais aberta nessa lista\."/);
  });
  // A janela não fecha antes de gravar; o que não foi fica nela, com o motivo (save.js)
  it("salvar e apagar: o salvo depois de gravar; sem dar certo, a janela com o que foi escrito", async () => {
    const opens = (ok) => {
      const t = dashboard();
      t.hass = {
        states: { "todo.casa": { state: "1", attributes: { friendly_name: "Casa", supported_features: 127 } } },
        entities: {},
        devices: {},
        resolvia: {},
        callWS: async () => ({ lists: {}, app: {} }),
        callService: async (_, s) => {
          t.janela.push(`${s}${t._sheet ? " com a janela aberta" : ""}`);
          if (!ok) throw new Error("Não foi desta vez");
        },
      };
      t._setItems("todo.casa", [{ uid: "u1", summary: "Trocar a lâmpada", status: "needs_action" }]);
      t.edits("todo.casa", "Trocar a lâmpada");
      return t;
    };
    let t = opens(true);
    t._setForm({ summary: "Trocar a lâmpada da sala" });
    await t._saveItem();
    assert.deepEqual([t.janela, t._sheet], [["salvando", "update_item com a janela aberta", "salvo: Trocar a lâmpada da sala"], null]);
    t = opens(false);
    t._setForm({ summary: "Trocar a lâmpada da sala" });
    await t._saveItem();
    assert.deepEqual([t.janela.at(-1), t._sheet, t._form.summary, t.aviso], ["não foi", "item", "Trocar a lâmpada da sala", "Não foi desta vez"]);
    t = opens(true);
    await t._deleteItem();
    assert.deepEqual(t.janela, ["salvando", "remove_item", "salvo: Trocar a lâmpada"], "o salvando antes de fechar");
    t = opens(false);
    let back = null;
    t._dialogSaved = (ok, name, again) => ((back = again), false);
    await t._deleteItem();
    assert.equal(t._sheet, null);
    back(); // a janela aberta por outro app abre de novo o Editar
    assert.deepEqual([t._sheet, t._form.summary], ["item", "Trocar a lâmpada"]);
  });
});

describe("2.196.0: a tarefa pelo caminho (/tarefa/<id>, o Procurar do CorrerIA)", () => {
  const opens = async (id, change = () => {}) => {
    const p = screenOf({ "todo.casa": { nome: "Casa", itens: [{ uid: "u1", summary: "Lavar: roupa" }, { uid: "", summary: "Secar" }, { uid: "u3", summary: "Passar", status: "completed" }] } }, { mais: ["_taskByPath"] });
    const wasDone = [];
    Object.assign(p, { _newReady: async () => {}, _openTask: (l, i) => wasDone.push([l.id, i.summary]) });
    change(p);
    await p._taskByPath(id);
    return [wasDone, p.toasts];
  };
  it("abre como o toque nela, pelo uid ou, sem ele, pelo nome; a concluída também", async () => {
    assert.deepEqual(await opens("todo.casa:u1"), [[["todo.casa", "Lavar: roupa"]], []]);
    assert.deepEqual(await opens("todo.casa:Lavar: roupa"), [[["todo.casa", "Lavar: roupa"]], []]);
    assert.deepEqual(await opens("todo.casa:Secar"), [[["todo.casa", "Secar"]], []]);
    assert.deepEqual(await opens("todo.casa:u3"), [[["todo.casa", "Passar"]], []]);
  });
  it("a que não existe mais (a tarefa, a lista ou um id que não é um): um aviso, e a tela fica", async () => {
    for (const id of ["todo.casa:u9", "todo.outra:u1", "u1"]) assert.deepEqual(await opens(id), [[], ["Esta tarefa não existe mais."]], id);
  });
  it("espera os itens da lista; sem eles, diz que não deu", async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    const goes = async (change) => {
      const r = opens("todo.casa:u1", change);
      for (let i = 0; i < 90; i++) await new Promise((ok) => setImmediate(ok)).then(() => t.mock.timers.tick(100));
      return r;
    };
    const afternoon = (p) => {
      const items = p._items.get("todo.casa");
      p._items.delete("todo.casa");
      return items;
    };
    assert.deepEqual(await goes((p) => { const items = afternoon(p); setTimeout(() => p._setItems("todo.casa", items), 1000); }), [[["todo.casa", "Lavar: roupa"]], []]);
    assert.deepEqual(await goes(afternoon), [[], ["Não consegui abrir a tarefa. Tente de novo."]]);
  });
});
