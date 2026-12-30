// Mudanças sem salvar. e o Voltar volta para a entrada da janela com o history.forward.
import { describe, it, mock, afterEach } from "node:test";
import assert from "node:assert/strict";
import { newPage, textOf, buttonsOf } from "./_page.mjs";

newPage(); // o Lit procura o document quando carrega
const { StoreMixin, storeStyles } = await import("../frontend/src/shared/unsaved-changes.js");
const { ICONS } = await import("../frontend/src/helpers/icons.js");

/** O app de mentira: as janelas «form» (com Salvar, o _save) e «sobre» (sem); o que fechou e o que salvou. */
class Base {
  constructor() {
    this._sheet = null;
    this._form = null;
    this.updates = 0;
    this.fechou = 0;
    this.salvou = 0;
  }
  requestUpdate() {
    this.updates++;
  }
  _closeSheet() {
    this._sheet = null;
    this.fechou++;
  }
  _storeSave(sheet) {
    return { form: "_save", conta: "_naoExiste" }[sheet] || "";
  }
  async _save() {
    this.salvou++;
    this._closeSheet();
  }
  abrir(sheet, form) {
    this._sheet = sheet;
    this._form = form;
    this._storeOpened();
  }
}
const App = StoreMixin(Base);
const newItem = () => {
  const p = newPage();
  return { p, app: new App() };
};
const question = (app) => textOf(app._renderLeave());
const tap = (app, name) => buttonsOf(app._renderLeave()).find((b) => b.texto === name).fn();

afterEach(() => mock.timers.reset());

describe("guarda: o X, o Cancelar e o toque fora da janela", () => {
  it("sem mudança, fecha direto; com mudança, a pergunta «Salvar as mudanças?»", () => {
    const { app } = newItem();
    app.abrir("form", { title: "Dentista", when: "10:00" });
    assert.equal(app._hasChanged(), false);
    app._requestClose();
    assert.equal(app.fechou, 1);
    app.abrir("form", { title: "Dentista", when: "10:00" });
    app._form = { ...app._form, title: "Dentista às 15h" };
    assert.equal(app._hasChanged(), true);
    app._requestClose();
    assert.equal(app.fechou, 1, "não fechou");
    assert.equal(app._sheet, "form");
    assert.equal(question(app), "Salvar as mudanças? Você mudou e não salvou. Descartar Salvar");
    assert.deepEqual(buttonsOf(app._renderLeave()).map((b) => b.classe), ["leave-backdrop", "leave-discard", "leave-save"], "o fundo e os dois botões");
  });

  it("um ícone que falta não quebra a pergunta", () => {
    const { app } = newItem();
    const stored = { "circle-alert": ICONS["circle-alert"], star: ICONS.star };
    try {
      delete ICONS["circle-alert"];
      delete ICONS.star;
      app.abrir("form", { title: "A" });
      app._form = { title: "B" };
      app._requestClose();
      assert.match(question(app), /^Salvar as mudanças\?/);
    } finally {
      for (const [k, v] of Object.entries(stored)) if (v !== undefined) ICONS[k] = v;
    }
  });

  it("o que é só da tela (a busca, o carregando, o erro, o passo, o aberto) não conta como mudança", () => {
    const { app } = newItem();
    app.abrir("form", { title: "A", catQ: "", busy: false, err: "", step: "pick", moreOpen: false, shut: false, loading: false });
    app._form = { ...app._form, catQ: "bal", busy: true, err: "Falhou", step: "read", moreOpen: true, shut: true, loading: true, aberto: true };
    assert.equal(app._hasChanged(), false);
    app._requestClose();
    assert.equal(app.fechou, 1);
  });

  it("uma janela sem Salvar (ou sem formulário) não pergunta; outra janela aberta depois também não", () => {
    const { app } = newItem();
    app.abrir("sobre", { a: 1 });
    assert.equal(app._stores, null);
    app._form = { a: 2 };
    app._requestClose();
    assert.equal(app.fechou, 1);
    app.abrir("form", null);
    assert.equal(app._stores, null);
    app._sheet = null;
    app._storeOpened();
    assert.equal(app._stores, null);
    app.abrir("form", { title: "A" });
    app._sheet = "outra";
    app._form = { title: "B" };
    assert.equal(app._hasChanged(), false, "o que mudou é de outra janela");
    app._sheet = "form";
    app._form = null;
    assert.equal(app._hasChanged(), false);
  });

  it("Descartar fecha sem salvar; Salvar salva (o método da janela)", async () => {
    const { app } = newItem();
    app.abrir("form", { title: "A" });
    app._form = { title: "B" };
    app._requestClose();
    tap(app, "Descartar");
    assert.deepEqual([app.fechou, app.salvou, app._leaving, app._stores], [1, 0, false, null]);
    app.abrir("form", { title: "A" });
    app._form = { title: "B" };
    app._requestClose();
    await tap(app, "Salvar");
    assert.deepEqual([app.fechou, app.salvou, app._leaving], [2, 1, false]);
  });

  it("Salvar numa janela cujo método não existe: só fecha a pergunta", async () => {
    const { app } = newItem();
    app.abrir("conta", { valor: 10 });
    app._form = { valor: 12 };
    app._requestClose();
    await app._leaveSave();
    assert.deepEqual([app._leaving, app.salvou, app._sheet], [false, 0, "conta"]);
  });

  it("o toque fora da pergunta continua editando; dentro dela, nada", () => {
    const { app } = newItem();
    app.abrir("form", { title: "A" });
    app._form = { title: "B" };
    app._requestClose();
    const background = buttonsOf(app._renderLeave())[0];
    const inside = {};
    background.fn({ target: inside, currentTarget: {} });
    assert.equal(app._leaving, true, "um toque na caixa da pergunta");
    const el = {};
    background.fn({ target: el, currentTarget: el });
    assert.equal(app._leaving, false);
    assert.equal(app._sheet, "form", "a janela continua aberta, com o que foi escrito");
    assert.deepEqual(app._form, { title: "B" });
  });

  it("sem pergunta aberta (ou sem mudança), nada é desenhado", () => {
    const { app } = newItem();
    assert.equal(question(app), "");
    app.abrir("form", { title: "A" });
    app._leaving = true;
    assert.equal(question(app), "", "a pergunta só com mudança");
  });
});

describe("guarda: o Voltar do celular", () => {
  it("sem mudança, o app fecha a janela (false)", () => {
    const { p, app } = newItem();
    app.abrir("form", { title: "A" });
    assert.equal(app._storesPop(), false);
    assert.equal(p.win.history.avancos, 0);
  });

  it("com mudança: a pergunta, e o app volta para a entrada da janela (forward); o popstate do forward não fecha", () => {
    const { p, app } = newItem();
    app.abrir("form", { title: "A" });
    app._form = { title: "B" };
    assert.equal(app._storesPop(), true, "a janela fica");
    assert.equal(p.win.history.avancos, 1, "o forward, que não cria entrada nova");
    assert.equal(app._leaving, true);
    assert.match(question(app), /Salvar as mudanças\?/);
    assert.equal(app._storesPop(), true, "o popstate do próprio forward");
    assert.equal(app._leaving, true, "a pergunta continua");
    assert.equal(p.win.history.avancos, 1);
  });

  it("o Voltar de novo, com a pergunta aberta, fecha a janela sem salvar", () => {
    const { app } = newItem();
    app.abrir("form", { title: "A" });
    app._form = { title: "B" };
    app._requestClose();
    assert.equal(app._storesPop(), false, "o app fecha a janela");
    assert.deepEqual([app._leaving, app._stores, app.salvou], [false, null, 0]);
  });

  it("o forward que não volta (o navegador não avisou): depois de 0,8 s, o próximo Voltar conta de novo", () => {
    mock.timers.enable({ apis: ["setTimeout"] });
    const { app } = newItem();
    app.abrir("form", { title: "A" });
    app._form = { title: "B" };
    app._storesPop();
    const before = app.updates;
    mock.timers.tick(800);
    assert.equal(app._guardaPula, false);
    assert.equal(app.updates, before + 1);
    assert.equal(app._storesPop(), false, "a pergunta já estava aberta: o Voltar fecha");
  });

  it("o popstate do forward chega antes dos 0,8 s: o tempo passa sem mexer", () => {
    mock.timers.enable({ apis: ["setTimeout"] });
    const { app } = newItem();
    app.abrir("form", { title: "A" });
    app._form = { title: "B" };
    app._storesPop();
    app._storesPop();
    const before = app.updates;
    mock.timers.tick(800);
    assert.equal(app.updates, before);
  });
});

it("guarda: o Descartar em vermelho e o Salvar no verde da ação principal", () => {
  assert.match(storeStyles, /\.leave-discard \{[^}]*color: var\(--rv-late\)/);
  assert.match(storeStyles, /\.leave-save \{[^}]*background: var\(--action, #1a7f37\)[^}]*color: #fff/);
});
