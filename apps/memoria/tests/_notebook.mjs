// O MemorIA na tela, para os testes das janelas e da folha (não é um arquivo de teste): as telas de verdade, o caderno do servidor de verdade
// (data/store.js) do outro lado da rede, o histórico do navegador e os campos da folha. Uma casa inventada, no dia 12/05/2026.
//
//   stopClock();                           o relógio do arquivo: 8 h, e só anda com o mock.timers.tick
//   const c = await openNotebook({ blocks, pages, app }, "/bloco/treino");
//   c.server.fails = offline();            os pedidos seguintes voltam com este erro
//   c.server.sent                          o que a tela pediu: [["saveBlock", {…}]…]; c.server.store, o que ficou guardado
//   await c.redraws();                     a tela se desenha de novo: os campos ficam com o texto da folha
//   c.ink(), c.ink("r")                    o campo da folha (na página da direita do caderno aberto): type, press, focus, blur
//   c.fakes[".pad"] = …                    o que a tela acha quando mede as partes dela
import { beforeEach, afterEach, mock } from "node:test";
import { controls } from "./_lit.mjs";
import { with_ } from "./_screen.mjs";
import { tmpDir, fakeLog } from "./_helpers.mjs";
import { Store } from "../rootfs/app/data/store.js";

const { html, nothing } = await import("../frontend/vendor/lit-all.min.js");
const { StoreMixin } = await import("../frontend/src/shared/unsaved-changes.js");
const { SearchMixin } = await import("../frontend/src/shared/search.js");
const { SaveMixin } = await import("../frontend/src/core/save.js");
const { WifiMixin } = await import("../frontend/src/screens/wifi.js");
const { InkMixin } = await import("../frontend/src/components/ink.js");
const { EditPage } = await import("../frontend/src/screens/edit-page.js");
const { EditBlock } = await import("../frontend/src/screens/edit-block.js");
const { NavigationMixin } = await import("../frontend/src/core/navigation.js");
const { NotebookPaper } = await import("../frontend/src/screens/notebook-paper.js");
const { BlocksCore } = await import("../frontend/src/core/blocks.js");
const { MealPlanMixin } = await import("../frontend/src/screens/week-menu.js");

const LINE = 32; // a altura de uma linha da folha, em px
export const at = (hour, minute = 0) => new Date(2026, 4, 12, hour, minute).getTime();
export const stopClock = (hour = 8) => {
  beforeEach(() => mock.timers.enable({ apis: ["Date", "setTimeout", "setInterval"], now: at(hour) }));
  afterEach(() => mock.timers.reset());
};
/** Os pedidos e os avisos que estão no ar chegam. */
export const settle = async () => {
  for (let i = 0; i < 4; i++) await new Promise((ok) => setImmediate(ok));
};
export const offline = () => Object.assign(new Error("Sem conexão com o MemorIA"), { code: "disconnected" });
const clone = (x) => (x === undefined ? x : JSON.parse(JSON.stringify(x)));

/** O servidor, com a rede no meio: o que vai e o que volta são cópias, como no JSON. */
function connect(store) {
  const server = { store, sent: [], fails: null };
  const routes = {
    deletePage: (id) => void store.deletePage(id),
    restoreBlock: (id) => store.restaurar(id),
    cardapioDia: (id, day, x) => store.saveCardapio(id, day, x),
    saveBlock: ({ so, ...b }) => store.saveBlock(so === undefined ? b : { ...b, so: so ? "login-da-ana" : "" }), // de quem é o login, só o servidor diz
    deleteCategory(id) {
      const r = store.removeCategory(id);
      return r.inativa ? { inativa: true, category: r.category } : { blocks: r.blocks };
    },
  };
  for (const name of ["savePage", "checkLine", "markLine", "saveWifi", "deleteBlock", "saveCategory", "saveSettings"]) routes[name] = (...args) => store[name](...args);
  server.api = {};
  for (const [name, run] of Object.entries(routes)) {
    server.api[name] = async (...args) => {
      server.sent.push([name, ...clone(args)]);
      if (server.fails) throw server.fails;
      return clone(run(...clone(args)));
    };
  }
  return server;
}

/** O histórico do navegador, com as entradas; o Voltar chega à tela um instante depois (o popstate). */
function browserHistory(path, onPop) {
  return {
    entries: path ? [{}, { rvDepth: 1, rvPath: path }] : [{}],
    index: path ? 1 : 0,
    get state() {
      return this.entries[this.index];
    },
    pushState(state) {
      this.entries = [...this.entries.slice(0, ++this.index), state];
    },
    replaceState(state) {
      this.entries[this.index] = state;
    },
    go(n) {
      setImmediate(() => {
        if (!this.entries[this.index + n]) return;
        this.index += n;
        onPop();
      });
    },
    back() {
      this.go(-1);
    },
    forward() {
      this.go(1);
    },
  };
}

/** O campo da folha: o que a pessoa faz nele chega ao que a tela desenhou. */
const inkField = (screen, part) => ({
  dataset: { part },
  value: "",
  selectionStart: 0,
  selectionEnd: 0,
  scrollTop: 0,
  clientHeight: 320,
  clientWidth: 300,
  on: {},
  get scrollHeight() {
    return this.value.split("\n").length * LINE;
  },
  matches: (selector) => selector.startsWith("textarea.ink"),
  focus() {
    if (screen.renderRoot.activeElement === this) return;
    screen.renderRoot.activeElement?.blur();
    screen.renderRoot.activeElement = this;
    this.on.focus?.({ target: this });
  },
  blur() {
    if (screen.renderRoot.activeElement !== this) return;
    screen.renderRoot.activeElement = null;
    this.on.blur?.({ target: this });
  },
  setSelectionRange(start, end) {
    Object.assign(this, { selectionStart: start, selectionEnd: end });
  },
  dispatchEvent(event) {
    this.on[event.type]?.({ target: this });
  },
  /** Escreve no lugar do cursor. */
  type(text) {
    const start = this.selectionStart;
    this.value = this.value.slice(0, start) + text + this.value.slice(this.selectionEnd);
    this.setSelectionRange(start + text.length, start + text.length);
    this.on.input({ target: this });
  },
  /** Aperta uma tecla; devolve se a tela cuidou dela (senão, é o navegador). */
  press(key, more = {}) {
    let handled = false;
    this.on.keydown({ key, target: this, preventDefault: () => (handled = true), ...more });
    return handled;
  },
  /** O Enter do teclado, também o do celular. */
  enter() {
    let handled = false;
    this.on.beforeinput({ inputType: "insertLineBreak", target: this, preventDefault: () => (handled = true) });
    if (!handled) this.type("\n");
  },
});

/** Um elemento que o navegador cria para medir: a linha em que ele ficou diz a altura. */
function measuringElement() {
  return {
    style: {},
    textContent: "",
    appendChild(child) {
      child.above = this;
    },
    get offsetTop() {
      return (this.above.textContent.split("\n").length - 1) * LINE;
    },
    remove() {},
  };
}

class Notebook extends with_(StoreMixin, SearchMixin, SaveMixin, WifiMixin, InkMixin, EditPage, EditBlock, NavigationMixin, NotebookPaper, BlocksCore, MealPlanMixin) {
  constructor(server) {
    super();
    Object.assign(this, { server, api: server.api, fakes: {}, fields: {}, attributes: new Set(), opened: [] });
    this._online = true;
    this._path = "";
    this._now = Date.now();
    this._cache = { data: null, pages: new Map(), schedule: [] };
    this._user = { name: "Ana", person: "Ana", login: true };
    this._people = ["Ana", "Beto"];
    this._ai = { ready: true };
    this._slotKey = null;
    this._editing = null;
    const css = new Map();
    this.style = { css, setProperty: (k, v) => css.set(k, v), removeProperty: (k) => css.delete(k) };
    this.renderRoot = {
      activeElement: null,
      appendChild() {},
      querySelector: (selector) => this.fakes[selector] || this._fieldsFor(selector)[0] || null,
      querySelectorAll: (selector) => this.fakes[selector] || this._fieldsFor(selector),
    };
    // as telas e as janelas que não são as destes testes: só o pedido de abrir
    for (const name of ["_openSheetVersions", "_openMake", "_openShoppingList", "_openCamera", "_openNew", "_openMealPlan"]) this[name] = (...args) => void this.opened.push([name, ...args]);
  }
  set updateComplete(value) {}
  get updateComplete() {
    return Promise.resolve().then(() => this._redraw());
  }
  requestUpdate() {
    super.requestUpdate();
    this.stale = true;
  }
  async redraws() {
    do await this.updateComplete;
    while (this.stale);
    await settle();
  }
  ink(part = this.fields.l ? "l" : "") {
    return this.fields[part];
  }
  _fieldsFor(selector) {
    if (!selector.includes("textarea.ink") || (selector.includes(".spread") && !this._spread())) return [];
    const part = /data-part="(\w)"/.exec(selector);
    return part ? [this.fields[part[1]]].filter(Boolean) : Object.values(this.fields);
  }
  /** O que o navegador faz com a tela desenhada: os campos que ficam, o texto de cada um, e o que o memoria-app.js confere depois. */
  _redraw() {
    this.stale = false;
    const { name } = this._view();
    const shown = ["now", "block"].includes(name) && this._pad && this._block(this._pad.block);
    const drawn = shown ? controls(this._renderPad({ tall: name === "block" })).filter((c) => c.tag === "textarea") : [];
    const page = shown && this._page(this._pad.page);
    const spread = shown && this._spread() ? this._splitOf(page, false) : null;
    const before = this.fields;
    this.fields = {};
    for (const c of drawn) {
      const part = /data-part="(\w*)"/.exec(c.attrs)[1];
      const field = before[part] || inkField(this, part);
      const text = spread ? (part === "r" ? spread.right : spread.left) : page ? page.text : "";
      if (field.value !== text) Object.assign(field, { value: text, selectionStart: text.length, selectionEnd: text.length });
      field.on = c.on;
      this.fields[part] = field;
    }
    if (!Object.values(this.fields).includes(this.renderRoot.activeElement)) this.renderRoot.activeElement = null;
    this._overSync();
    this._fitPad();
    this._measureSplit();
    this._writingLeft();
  }
  toggleAttribute(name, on) {
    this.attributes[on ? "add" : "delete"](name);
  }
  /** A janela que está aberta. */
  get dialog() {
    const views = { block: "_renderBlockSheet", category: "_renderCategorySheet", pagemenu: "_renderPageMenu", link: "_renderLinkSheet", confirm: "_renderConfirm", cardapio: "_renderMealPlan", cardapiodia: "_renderMealPlanDay" };
    return this[views[this._sheet]]();
  }
  /** O último aviso com botão: o texto, e o toque no botão dele. */
  async undo() {
    await this.undos.at(-1).run();
    await settle();
  }

  // ------------------------------------------------------------ o que é de telas que estes testes não abrem
  _fullOn() {
    return !!this._full;
  }
  _setFull(on) {
    this._full = on;
  }
  _renderHead(title, status) {
    return html`<h1>${title}</h1>${status ? html`<p class="status">${status.text}${status.extra || nothing}</p>` : nothing}`;
  }
  _openedOther() {
    this._storeOpened();
    this._showToast("Adicionado. Pode adicionar o próximo.");
  }
  _shelfCat() {
    return this.shelfCat || "";
  }
  _catTitle(b) {
    return (this._cat(b.category) || {}).name || "";
  }
  _newOwner() {
    return "";
  }
  _pendingRecordings() {
    return this.recordings || 0;
  }
  _otherPop() {
    return false;
  }
  _dataFailedToOpen() {
    return !!this.dataFailed;
  }
  _cardData() {
    return html`<p>Os dados não abriram</p>`;
  }
  _hasTodo() {
    return !!this.hasTodo;
  }
  _hasShopping() {
    return !!this.hasShopping;
  }
  _photoInSheet(id) {
    return html`<img alt="Foto ${id}" />`;
  }
}
for (const name of ["_dialogSaved", "_searchLeft", "_releaseImages", "_stopVoice", "_chatStop", "_wrote", "_renderTodayInNow", "_renderBlockMealPlan", "_renderChatBtn", "_renderMicBtn", "_renderAddTop", "_onCursor"]) Notebook.prototype[name] = () => nothing;

/** A casa aberta na tela: o que falta em cada bloco e em cada folha fica como num novo. */
export async function openNotebook({ blocks = [], pages = [], categories = [], ...data } = {}, path = "") {
  const store = new Store(tmpDir(), fakeLog());
  const base = { periods: [], times: [], color: "azul", paper: "pautado" };
  store.replaceAll({
    version: 1,
    ...data,
    categories: categories.map((c, i) => ({ color: "grafite", order: i, created: i + 1, ...c })),
    blocks: blocks.map((b, i) => ({ ...base, order: i, created: i + 1, ...b })),
    pages: pages.map((p, i) => ({ times: [], created: i + 1, updated: i + 1, ...p })),
  });
  const c = new Notebook(connect(store));
  globalThis.history = browserHistory(path, () => c._onPopState());
  globalThis.matchMedia = () => ({ matches: false });
  globalThis.getComputedStyle = () => ({ paddingTop: "0px", paddingBottom: "0px", lineHeight: `${LINE}px` });
  globalThis.document.createElement = measuringElement;
  const kept = new Map();
  globalThis.localStorage = { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => void kept.set(k, String(v)), removeItem: (k) => void kept.delete(k) };
  c._receives(clone(store.data));
  c._path = path;
  c._enterView();
  c._tick();
  await c.redraws();
  return c;
}
