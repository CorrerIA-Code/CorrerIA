// tests/ui: o app de verdade numa página de mentira (tests/_page.mjs), com o Shadow DOM, o histórico e o teclado: o que
// o app faz depois de desenhar (o firstUpdated e o updated) e o que ele ouve na janela (o connectedCallback). O Lit não
// desenha aqui (não há navegador): o teste escreve o HTML do render() na raiz do app e liga cada @evento ao elemento dele,
// como o Lit faria, e chama o firstUpdated e o updated depois de cada desenho.
// - o F2 abre o Adicionar e a «/» abre a busca do Calendário, com o cursor nela;
// - o toque no título de um cartão fecha e abre (e o aparelho lembra); o Enter também; o de um campo de uma janela, idem,
//   com o escolhido ao lado do título fechado; os títulos ganham o ícone;
// - o Voltar do celular fecha a janela; o Ctrl + Espaço abre e fecha a Conversa;
// - ao sair da página, o app tira o que pôs na janela.
import { registerHooks } from "node:module";
import { describe, it, after } from "node:test";
import assert from "node:assert/strict";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const { newPage, Event, Element, No } = await import("../_page.mjs");
let pg = newPage({ celular: true });
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
// o <template> do svgNode (o ícone dos títulos)
Object.defineProperty(Element.prototype, "content", { get() { return this.localName === "template" ? this : undefined; } });
Object.defineProperty(No.prototype, "firstChild", { get() { return this.childNodes[0] || null; } });
// o histórico do navegador: as entradas, o Voltar e o popstate depois (um por página)
function historyLog() {
  const battery = [{ state: null }];
  let pos = 0;
  Object.assign(history, {
    state: null,
    pushState(s) {
      battery.splice(pos + 1);
      battery.push({ state: s });
      pos++;
      history.state = s;
    },
    replaceState(s) {
      battery[pos] = { state: s };
      history.state = s;
    },
    back() {
      if (pos === 0) return;
      pos--;
      history.state = battery[pos].state;
      setTimeout(() => window.dispatchEvent(new Event("popstate")), 0);
    },
    forward() {
      if (pos >= battery.length - 1) return;
      pos++;
      history.state = battery[pos].state;
      setTimeout(() => window.dispatchEvent(new Event("popstate")), 0);
    },
    go() {},
  });
}
historyLog();
const { render } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
// o keyboard-keys.js, o fold-all.js e o new-tab.js carregam uma vez (na primeira página): cada página nova recebe as funções
const { tecladoComputador: computerKeyboard, dobrarTudo: foldAll, abaNova: newTab, appsDoSite: siteApps, tagReader } = pg.win;
const waits = (ms = 0) => new Promise((r) => setTimeout(r, ms));

const openItems = [];
after(() => openItems.forEach((a) => a.isConnected && (a.remove(), a.disconnectedCallback())));
const dbg = (app) => app.renderRoot.querySelectorAll(".panel").slice(0, 4).map((c) => `${c.className} > ${c.firstElementChild && c.firstElementChild.className}`).join(" | ");

/** O app na página, ligado (connectedCallback), com a MockApi da prévia; o Lit não desenha sozinho. */
async function build() {
  for (const a of openItems.splice(0)) if (a.isConnected) (a.remove(), a.disconnectedCallback());
  pg = newPage({ celular: true }); // uma página nova: o teclado e os títulos de um app não ouvem os do outro
  Object.assign(pg.win, { tecladoComputador: computerKeyboard, dobrarTudo: foldAll, abaNova: newTab, appsDoSite: siteApps, tagReader });
  historyLog();
  const App = defs["cronologia-app"];
  const app = new App();
  app.enableUpdating = () => {}; // o Lit não desenha: o teste desenha
  Object.defineProperty(app, "updateComplete", { get: () => Promise.resolve(true), configurable: true });
  app.api = new MockApi();
  pg.doc.body.appendChild(app);
  app.connectedCallback();
  openItems.push(app);
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  // os cartões da Agora chegam um instante depois (o índice da MockApi)
  for (let i = 0; i < 150 && (render(app.render()).html.match(/class="panel /g) || []).length < 3; i++) await waits(20);
  draw(app, true);
  return app;
}

/** O render() na raiz do app, com cada @evento ligado ao elemento, e o firstUpdated (a primeira vez) e o updated. */
function draw(app, first = false, changed = []) {
  const { html, fns } = render(app.render());
  const root = app.renderRoot;
  for (const n of [...root.childNodes]) root.removeChild(n);
  pg.html(html, root);
  for (const el of root._all)
    for (const [k, v] of el._attrs) if (k.startsWith("data-on-")) el.addEventListener(k.slice(8), (e) => fns[+v].call(app, e));
  if (first) app.firstUpdated();
  app.updated(new Map(changed.map((k) => [k, undefined])));
  pg.quadros();
  return root;
}

describe("the app in a page: what it does after drawing", () => {
  it("the titles of the cards fold and unfold by a touch or Enter, and the device remembers", async () => {
    const app = await build();
    const root = app.renderRoot;
    const heads = root.querySelectorAll(".panel.fold > .fold-head");
    assert.ok(heads.length >= 2, `the cards of the Agora fold (${heads.length}): ${dbg(app)}`);
    for (const h of heads) {
      assert.equal(h.getAttribute("role"), "button");
      assert.equal(h.getAttribute("tabindex"), "-1", "out of the Tab");
      assert.equal(h.getAttribute("aria-expanded"), "true");
    }
    const h = heads[0];
    h.click();
    assert.equal(h.getAttribute("aria-expanded"), "false");
    assert.ok(h.parentElement.classList.contains("folded"));
    const key = JSON.parse(kept["cronologia-fechadas"])[0];
    assert.ok(key, "kept in the device");
    draw(app);
    const again = root.querySelectorAll(".panel.fold > .fold-head")[0];
    assert.equal(again.getAttribute("aria-expanded"), "false", "drawn again: still closed");
    const ev = pg.evento("keydown", again, { key: "Enter" });
    assert.ok(ev.defaultPrevented);
    assert.equal(again.getAttribute("aria-expanded"), "true", "Enter opens it");
    assert.deepEqual(JSON.parse(kept["cronologia-fechadas"]), []);
    pg.evento("keydown", again, { key: "a" });
    assert.equal(again.getAttribute("aria-expanded"), "true", "another key: nothing");
  });

  it("in a sheet, each field with a title folds (not the name of what is created); closed, what is chosen next to the title", async () => {
    const app = await build();
    app._openForm({});
    const root = draw(app);
    const fields = root.querySelectorAll(".sheet .field.foldable");
    assert.ok(fields.length >= 2, `the fields of the new event fold (${fields.length})`);
    assert.equal(root.querySelector(".sheet .field > .ev-title-input")?.parentElement.classList.contains("foldable") ?? false, false, "the Título does not fold");
    const lab = fields[0].querySelector(":scope > .flabel, :scope > .flabel-row");
    assert.ok(lab.querySelector("svg.lbl-ic") || lab.querySelector(".flabel > svg") || lab.querySelector("svg"), "the title has its icon");
    pg.evento("click", lab.matches(".flabel") ? lab : lab.querySelector(".flabel"));
    assert.ok(fields[0].classList.contains("shut"), "closed");
    assert.ok(JSON.parse(kept["cronologia-campos"]).length >= 1, "kept in the device");
    const title = lab.matches(".flabel") ? lab : lab.querySelector(".flabel");
    assert.ok(title.getAttribute("data-val") || title.querySelector(".fl-val"), "what is chosen, next to the title");
    pg.evento("click", lab.matches(".flabel") ? lab : lab.querySelector(".flabel"));
    assert.equal(fields[0].classList.contains("shut"), false, "open again");
  });

  it("1.221.0: a field that changed its name stays closed in the device that closed it (Repetir, Notas, Quando)", async () => {
    kept["cronologia-campos"] = JSON.stringify(["Repetir", "Nota", "Quando", "Horário"]);
    const app = await build();
    app._openForm({});
    app._setForm({ details: true });
    const closed = () => draw(app).querySelectorAll(".sheet .field.foldable.shut").map((c) => c.querySelector(".flabel").textContent.trim().replace(/\s*[·].*$/, ""));
    assert.deepEqual(closed(), ["Começa", "Horário", "Repete", "Observações"]);
    // aberto de novo, o aparelho guarda só os nomes novos
    app._toggleFold(app.renderRoot.querySelectorAll(".sheet .field.foldable.shut")[0].querySelector(".flabel"), true);
    assert.deepEqual(JSON.parse(kept["cronologia-campos"]).sort(), ["Horário", "Observaçõe", "Repete"]);
    delete kept["cronologia-campos"];
    app._closeSheet();
  });

  it("a chave e a escolha que não salvaram voltam para o que o app tem; a que salvou fica", async () => {
    const app = await build();
    app._path = "/config/opcoes";
    const root = draw(app);
    const toasts = [];
    app._showToast = (sentence) => toasts.push(sentence);
    const key = root._all.find((el) => el.getAttribute && el.getAttribute("aria-label") === "Feriados");
    assert.ok(key, "a chave está na tela");
    const { setAppPrefs } = app.api;
    const touch = async (el) => {
      el.dispatchEvent(new Event("change", { bubbles: true }));
      await waits(150);
    };
    app.api.setAppPrefs = async () => { throw new Error("sem conexão"); };
    key.checked = true;
    await touch(key);
    assert.deepEqual([key.checked, toasts], [false, ["Não consegui salvar: sem conexão"]]);
    app.api.setAppPrefs = setAppPrefs;
    key.checked = true;
    await touch(key);
    assert.deepEqual([key.checked, app._app("feriados", null)], [true, null]);
    // a escolha: volta para a opção marcada pelo app
    const options = [{ value: "", defaultSelected: false }, { value: "a", defaultSelected: true }, { value: "b", defaultSelected: false }];
    const select = { localName: "select", options, value: "b" };
    app.api.setAppPrefs = app.api.setCalendarPrefs = async () => { throw new Error("sem conexão"); };
    app._touches({ target: select });
    await app._saveAppPrefs({ default_calendar: "b" });
    assert.equal(select.value, "a");
    // mudou de novo antes da resposta: fica o último toque
    select.value = "b";
    app._touches({ target: select });
    const saving = app._saveCalPrefs("calendar.casa", { hidden: true });
    select.value = "";
    await saving;
    assert.equal(select.value, "");
    // o que não é o toque de agora não volta
    app._touches({ target: key });
    await waits(5);
    await app._saveAppPrefs({ away: null });
    assert.equal(key.checked, true);
  });

  it("F2 opens the Adicionar (the + of the bar)", async () => {
    const app = await build();
    assert.equal(app._sheet, null);
    assert.ok(app.renderRoot.querySelector(".tab.fab"), "the + of the bar");
    pg.tecla("F2");
    await waits(0);
    assert.ok(app._sheet, `the Adicionar opened (${app._sheet})`);
    app._closeSheet();
  });

  it("«/» opens the search of the Calendário, with the cursor in it; not while writing", async () => {
    const app = await build();
    const ev = pg.tecla("/");
    assert.ok(ev.defaultPrevented);
    assert.equal(app._path, "/calendario");
    assert.equal(app._mode, "lista");
    draw(app, false, ["_path"]);
    const q = app.renderRoot.querySelector("input[data-q='buscar']");
    assert.ok(q, "the search of the Lista");
    assert.equal(pg.ativo(), q, "the cursor in it");
    assert.equal(pg.tecla("/").defaultPrevented, false, "typing a / in the search");
    app._path = "";
  });

  it("the Voltar of the phone closes the sheet, and the Ctrl + Espaço opens and closes the Conversa", async () => {
    const app = await build();
    await app._openSheet("export", { cals: [], range: "12m" });
    draw(app);
    assert.equal(app._sheet, "export");
    history.back();
    await waits(5);
    assert.equal(app._sheet, null, "the Voltar closed it");
    app._ai = { ...app._ai, ready: true };
    if (app._aiOn()) {
      const ev = pg.tecla(" ", { ctrlKey: true, code: "Space" });
      assert.ok(ev.defaultPrevented);
      assert.equal(app._sheet, "chat");
      pg.tecla(" ", { ctrlKey: true, code: "Space" });
      assert.equal(app._sheet, null);
    }
  });

  it("back to the page: the time and the theme are read again; leaving the page, the app takes its listeners away", async () => {
    const app = await build();
    app._now = 0;
    pg.doc.visibilityState = "visible";
    pg.doc.dispatchEvent(new Event("visibilitychange"));
    assert.ok(app._now > 0);
    const account = (t) => pg.win._ouvintes.filter((o) => o.tipo === t).length;
    const before = account("popstate");
    app.remove();
    app.disconnectedCallback();
    assert.equal(account("popstate"), before - 1);
    assert.equal(pg.win._ouvintes.filter((o) => o.fn === app._onKey).length, 0);
  });
});
