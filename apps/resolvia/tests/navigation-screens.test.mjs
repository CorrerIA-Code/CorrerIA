// As telas do ResolvIA (core/navigation.js): o endereço de cada uma, as abas, o arrastar para o lado, o Voltar do celular e o fechar das janelas. O histórico é de
// mentira, com as entradas de verdade.
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import "./_lit.mjs";

const { NavigationMixin } = await import("../frontend/src/core/navigation.js");

let h, went;
beforeEach(() => {
  went = [];
  h = {
    pile: [{}],
    get state() {
      return this.pile.at(-1);
    },
    pushState(s, _t, url) {
      this.pile.push(s);
      if (url) went.push(["push", url]);
    },
    replaceState(s, _t, url) {
      this.pile[this.pile.length - 1] = s;
      if (url) went.push(["replace", url]);
    },
    go(n) {
      went.push(["go", n]);
    },
    back() {
      went.push(["back"]);
    },
  };
  globalThis.history = h;
});

const did = [];
class Shell {
  hass = { resolvia: {} };
  updateComplete = Promise.resolve();
  _inHA = () => false;
  _data = () => ({});
  _repairsOn = () => false;
  _chartsLine = () => "Atrasados e pendentes.";
  _configPath = (tab) => `/config/${tab}`;
  _searchLeft() {}
  _stopVoice() {
    did.push("voz");
  }
  _chatStop() {
    did.push("conversa");
  }
  _photoPop = () => false;
  _searching = () => true;
  _closeCamera() {
    this._cam = null;
  }
  _storesPop = () => false;
  _searchCards = () => false;
}
class Screen extends NavigationMixin(Shell) {
  constructor(path = "", more = {}) {
    super();
    did.length = 0;
    this._path = path;
    this.tops = 0;
    this.renderRoot = { querySelector: (s) => (s === "main" ? { scrollTo: () => this.tops++ } : null) };
    this._stepLeft = this._overClosed = this._subLeft = () => false;
    this._toMenu = () => did.push("menu");
    this._back = () => did.push("volta");
    Object.assign(this, more);
  }
}

describe("o endereço de cada tela", () => {
  it("as de hoje e as de antes", () => {
    const names = { "": "home", "/": "home", "/minhas-listas": "lists", "/buscar": "search", "/mais": "more", "/listas": "listas", "/graficos": "graficos", "/relatorio": "relatorio", "/consertos": "consertos", "/sobre": "sobre", "/nao-existe": "home" };
    for (const [path, name] of Object.entries(names)) assert.equal(new Screen(path)._view().name, name, path);
    assert.deepEqual(new Screen("/lista/todo.casa%20nova")._view(), { name: "list", id: "todo.casa nova" });
    assert.deepEqual([new Screen("/config")._view().tab, new Screen("/config/dados/")._view().tab], ["integracoes", "dados"]);
    for (const [old, tab] of [["/repeticoes", "opcoes"], ["/mais/repeticoes", "opcoes"], ["/mais/ia", "integracoes"], ["/mais/dados", "dados"]]) assert.deepEqual(new Screen(old)._view(), { name: "config", tab, old: `/config/${tab}` }, old);
    for (const old of ["/prazos", "/sugestoes"]) assert.deepEqual(new Screen(old)._view(), { name: "home", old: "" }, `${old}: o aviso de uma versão antiga abre o começo`);
  });
});

describe("ir para uma tela", () => {
  it("põe uma entrada e sobe a tela; trocar não põe outra", () => {
    const t = new Screen();
    t._go("/buscar");
    assert.deepEqual([t._path, h.pile.length, h.state.rvDepth, t.tops], ["/buscar", 2, 1, 1]);
    t._go("/mais", true, { rvUp: true });
    assert.deepEqual([t._path, h.pile.length, h.state], ["/mais", 2, { rvUp: true, rvDepth: 1, rvPath: "/mais" }]);
  });

  it("dentro do Home Assistant, o endereço é o do painel", () => {
    const told = [], was = [globalThis.dispatchEvent, globalThis.CustomEvent];
    globalThis.dispatchEvent = (e) => told.push(e.detail);
    globalThis.CustomEvent = class {
      constructor(type, o) {
        Object.assign(this, { type }, o);
      }
    };
    try {
      const t = new Screen("", { _inHA: () => true, panel: { url_path: "resolvia-casa" } });
      t._go("/buscar");
      t._go("/mais", true);
      delete t.panel;
      t._go("");
      assert.deepEqual(went, [["push", "/resolvia-casa/buscar"], ["replace", "/resolvia-casa/mais"], ["push", "/resolvia"]]);
      assert.deepEqual([told, t._path], [[{ replace: false }, { replace: true }, { replace: false }], ""], "quem muda a tela é o Home Assistant");
    } finally {
      [globalThis.dispatchEvent, globalThis.CustomEvent] = was;
    }
  });

  it("fecha a janela aberta e termina o Selecionar", () => {
    const t = new Screen("", { _sheet: "item", _form: {} });
    h.pile.push({ rvSheet: true });
    t._go("/buscar");
    assert.deepEqual([t._sheet, h.pile[1].rvSheet, h.pile.length], [null, false, 3]);
    const s = new Screen("/minhas-listas", { _sel: new Set(["a"]), _bsel: new Set() });
    h.pile.push({ rvSel: true, rvDepth: 1 });
    s._go("/mais");
    assert.deepEqual([s._sel, s._bsel, h.pile.length, h.state.rvSel], [null, null, 4, undefined], "a tela nova fica no lugar da entrada do Selecionar");
  });
});

describe("as abas e o arrastar para o lado", () => {
  it("de uma aba para outra, o Voltar vai sempre ao começo", () => {
    const t = new Screen();
    t._goTab("/buscar");
    assert.equal(h.pile.length, 2);
    t._goTab("/minhas-listas");
    assert.deepEqual([t._path, h.pile.length], ["/minhas-listas", 2]);
    t._goTab("");
    assert.deepEqual([went, t._afterPop], [[["go", -1]], ""]);
  });

  it("o começo tocado no começo só sobe; aberto direto noutra tela, vira o começo", () => {
    const t = new Screen();
    t._goTab("");
    assert.deepEqual([t.tops, h.pile.length], [1, 1]);
    const s = new Screen("/buscar");
    s._goTab("");
    assert.deepEqual([s._path, h.pile.length], ["", 1]);
  });

  it("numa tela do Mais", () => {
    const t = new Screen("/graficos");
    t._goTab("/mais");
    assert.deepEqual(did, ["menu"]);
    h.pile.push({ rvUp: true });
    assert.equal(t._fromMenu(), true);
    t._goTab("");
    t._goTab("/buscar");
    assert.deepEqual([went, t._afterPop], [[["go", -2], ["back"]], "/buscar"], "o menu embaixo dela sai junto");
    assert.equal(new Screen("/buscar")._fromMenu(), false);
  });

  it("para a direita, a lista volta e a tela do Mais vai ao menu; as abas não saem", () => {
    const t = new Screen("", { animate: () => {}, renderRoot: { querySelector: () => null } });
    assert.deepEqual([t._swipeOut({ name: "home" }), t._tabOrder().map(([name]) => name)], [null, ["home", "search", "lists", "more"]]);
    t._swipeOut({ name: "list" })(1);
    t._swipeOut({ name: "config" })(1);
    assert.deepEqual(did, ["volta", "menu"]);
    t._sheet = "item";
    t._onSwipeStart({});
    assert.equal(t._sw, null, "com uma janela aberta, não arrasta");
  });
});

describe("o Voltar do celular", () => {
  it("o que abriu por cima fecha primeiro, e a janela fica", () => {
    for (const [name, more] of Object.entries({ foto: { _photoPop: () => true }, microfone: { _overPop: true }, passo: { _stepLeft: () => true }, "janela de dentro": { _subLeft: () => true } })) {
      const t = new Screen("", { _sheet: "item", _form: {}, ...more });
      t._onPopState();
      assert.equal(t._sheet, "item", name);
    }
    const changed = new Screen("", { _sheet: "item", _storesPop: () => true });
    changed._onPopState();
    assert.equal(changed._sheet, "item", "com mudança, a janela pergunta antes");
  });

  it("fecha a câmera e a janela, e para a gravação", () => {
    const t = new Screen("", { _sheet: "chat", _form: {}, _cam: {} });
    t._onPopState();
    assert.deepEqual([t._cam, t._sheet, t._form, did], [null, null, null, ["voz", "conversa"]]);
  });

  it("termina o Selecionar na mesma tela, também o que tinha uma janela", () => {
    const t = new Screen("/minhas-listas", { _sel: new Set(["a"]) });
    t._onPopState();
    assert.deepEqual([t._sel, t._path], [null, "/minhas-listas"]);
    const w = new Screen("/minhas-listas", { _sheet: "lote", _form: {}, _sel: new Set(["a"]), _selPopAfter: true, _guardaPula: false });
    h.pile.push({ rvSel: true });
    w._onPopState();
    assert.deepEqual([w._sheet, w._selPop, went], [null, true, [["back"]]]);
    h.pile.pop();
    w._onPopState();
    assert.deepEqual([w._sel, w._selPop], [null, false]);
  });

  it("volta à tela da entrada, ou à aba tocada no Mais", () => {
    const t = new Screen("/graficos", { _afterPop: "/buscar" });
    h.pile = [{ rvPath: "/mais", rvDepth: 1 }];
    t._onPopState();
    assert.deepEqual([t._path, t._afterPop, h.pile.length], ["/buscar", null, 1]);
    h.pile = [{ rvPath: "/mais" }];
    t._onPopState();
    assert.equal(t._path, "/mais");
  });
});

describe("fechar uma janela", () => {
  it("tira a entrada dela e as de dentro", () => {
    for (const [state, more, back] of [[{ rvSheet: true }, {}, -1], [{ rvSheet: true, rvStep: true }, {}, -2], [{ rvSheet: true, rvSub: true, rvOver: true }, { _parentSheet: {} }, -3], [{ rvSheet: true }, { _leftover: true }, -2]]) {
      went.length = 0;
      const t = new Screen("", { _sheet: "item", _form: {}, ...more });
      h.pile.push(state);
      t._closeSheet();
      assert.deepEqual([t._sheet, went], [null, [["go", back]]], JSON.stringify(state));
    }
    const none = new Screen();
    none._closeSheet();
    assert.deepEqual(did, [], "sem janela, nada");
  });

  it("o Cancelar da janela do CronologIA é dela; numa janela de dentro, volta para a de fora", () => {
    assert.equal(new Screen("", { _sheet: "crono", _chronoClose: () => "dela" })._requestClose(), "dela");
    assert.equal(new Screen("", { _sheet: "item", _closesSub: () => "de fora" })._requestClose(), "de fora");
  });

  it("o Ler com IA da Nova tarefa abre por cima dela", () => {
    const asked = [], open = (...a) => asked.push(a);
    new Screen("", { _sheet: "item", _form: { mode: "add", target: "todo.casa" }, _openImport: open })._importFromHere(true);
    new Screen("", { _sheet: "item", _form: { mode: "edit" }, _openImport: open })._importFromHere();
    assert.deepEqual(asked, [["todo.casa", "pick", true, true], [null, "pick"]]);
  });

  it("só tira a entrada que está lá", () => {
    const t = new Screen();
    t._popEntry("rvOver");
    h.pile.push({ rvOver: true });
    t._popEntry("rvOver");
    assert.deepEqual(went, [["back"]]);
  });
});

describe("o Mais e as Configurações", () => {
  it("as linhas e as abas, só com o que existe", () => {
    const t = new Screen();
    assert.deepEqual(t._configTabs().map(([key]) => key), ["integracoes", "dados", "aparencia", "opcoes"]);
    const rows = Object.fromEntries(t._moreRows().map(([path, , , line]) => [path, line]));
    assert.equal(rows["/config"], "Integrações, dados e backup, aparência e opções.");
    assert.equal("/consertos" in rows, false);
    const less = new Screen("", { hass: {}, _data: () => null, _repairsOn: () => true });
    assert.deepEqual([less._configTabs().map(([key]) => key), less._moreRows().some(([path]) => path === "/consertos")], [["aparencia", "opcoes"], true]);
  });

  it("o mapa das telas abre a tela e a aba", async () => {
    const t = new Screen(), map = t._screenMap();
    assert.deepEqual([map.telas[0], map.abas.length, map.raiz()], [["/listas", "Listas"], 4, t.renderRoot]);
    await map.abre("/graficos");
    await map.abre("/config", "dados");
    assert.equal(t._path, "/config/dados");
  });

  it("vai à IA das Configurações com a tela de antes no Voltar, e abre o menu do Home Assistant", async () => {
    const t = new Screen("/buscar", { _sheet: "chat", _showAiSettings: () => did.push("ia"), dispatchEvent: (e) => did.push(e.type) });
    t._goAiSettings();
    await t.updateComplete;
    assert.deepEqual([t._path, h.pile.length, did.at(-1)], ["/config", 2, "ia"]);
    globalThis.CustomEvent ??= Event;
    t._toggleMenu();
    assert.equal(did.at(-1), "hass-toggle-menu");
  });

  it("a busca esconde o que não casa e diz quando nada casou", () => {
    const nothing = {}, root = { querySelectorAll: () => [] };
    const t = new Screen("/config", { _search: { config: "xyz" }, renderRoot: { querySelector: (s) => (s === "#config-nothing" ? nothing : root) } });
    t._searchConfig();
    assert.equal(nothing.hidden, false);
    t._searching = () => false;
    t._searchConfig();
    assert.equal(nothing.hidden, true);
    new Screen("/config", { renderRoot: null })._searchConfig();
  });
});
