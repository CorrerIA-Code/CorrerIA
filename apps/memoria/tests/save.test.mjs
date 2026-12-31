// As folhas na tela (frontend/src/core/save.js): duas telas de mentira (Ana e Beto) e o caderno de verdade (data/store.js) no meio,
// com a rede na mão (o pedido que chega e a resposta que se perde). O que se escreve nunca some: a mesma folha em dois
// aparelhos, a folha ou o bloco apagado no outro, a conexão que cai, o app que fecha, o texto maior que uma folha.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import "./_lit.mjs"; // antes da tela: o wifi.js usa o Lit
import { tmpDir, fakeLog } from "./_helpers.mjs";
import { Store } from "../rootfs/app/data/store.js";
import { checkOf } from "../rootfs/app/helpers/writing.js";
import { byCreated } from "../frontend/src/helpers/util.js";
import { UNSAVED_KEY, SaveMixin, ALL_SWAPPED } from "../frontend/src/core/save.js";
import { WifiMixin } from "../frontend/src/screens/wifi.js";

const appSrc = readFileSync(new URL("../frontend/src/core/memoria-app.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
/** Um método da classe da tela, como está no arquivo (`  nome(args) {` até o `  }` dele). */
function method(head, names = {}) {
  const i = appSrc.indexOf(`\n  ${head} {\n`);
  assert.ok(i > 0, head);
  const body = appSrc.slice(i + 1, appSrc.indexOf("\n  }\n", i) + 4);
  const o = new Function(...Object.keys(names), `return ({${body}});`)(...Object.values(names));
  return Object.values(o)[0];
}
const phone = (m) => ({ getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) });
const clone = (x) => (x === undefined ? x : JSON.parse(JSON.stringify(x)));
const back = () => new Promise((r) => setImmediate(r));

/** O que uma tela tem fora do save.js: os dados, o caderno aberto e o editor (um só, como no celular). */
class Base {
  constructor() {
    this.ditos = []; // os avisos: [texto, o botão]
    this.abriu = [];
    this._online = true;
    this._path = "";
    this._pad = null;
    this._sheet = null;
    this._form = null;
    this._editing = null;
    this.largo = false; // o caderno aberto em duas páginas
    const screen = this;
    this.ta = {
      value: "",
      selectionStart: 0,
      selectionEnd: 0,
      scrollTop: 0,
      dataset: {},
      foco: false,
      matches: (s) => s === "textarea.ink",
      focus() {
        this.foco = true;
      },
      setSelectionRange(a, b) {
        this.selectionStart = a;
        this.selectionEnd = b;
      },
    };
    this.renderRoot = {
      get activeElement() {
        return screen.ta.foco ? screen.ta : null;
      },
      querySelector: () => screen.ta,
    };
  }
  /** A tela se redesenha: o editor mostra a folha aberta (com outro texto, o cursor vai para o fim, como no navegador). */
  get updateComplete() {
    return Promise.resolve().then(() => {
      const p = this._pad && this._page(this._pad.page);
      const t = p ? p.text : "";
      if (this.ta.value !== t) Object.assign(this.ta, { value: t, selectionStart: t.length, selectionEnd: t.length });
    });
  }
  _page(id) {
    return this._data.pages.find((p) => p.id === id);
  }
  _pagesOf(b) {
    return this._data.pages.filter((p) => p.block === b).sort(byCreated);
  }
  _blocks() {
    return this._data.blocks.filter((b) => !b.archived);
  }
  _block(id) {
    return this._data.blocks.find((b) => b.id === id);
  }
  _mine(b) {
    return !b.owner || b.owner === "Ana";
  }
  _putPage(p) {
    const otherOnes = this._data.pages.filter((x) => x.id !== p.id);
    this._data = { ...this._data, pages: [...otherOnes, p] };
  }
  _removePage(id) {
    this._data = { ...this._data, pages: this._data.pages.filter((p) => p.id !== id) };
  }
  _putBlock(b) {
    this._data = { ...this._data, blocks: [...this._data.blocks.filter((x) => x.id !== b.id), b] };
  }
  _view() {
    const m = /^\/bloco\/(\w+)$/.exec(this._path);
    return m ? { name: "block", id: m[1] } : this._path === "/blocos" ? { name: "shelf" } : { name: "now" };
  }
  _spread() {
    return this.largo;
  }
  _absOf(ta, n) {
    return n;
  }
  _setPad(pad) {
    const src = this._pad;
    this._pad = pad;
    if (src) this._leave(src);
  }
  async _openPage(block, page) {
    this.abriu.push([block, page]);
    this._path = `/bloco/${block}`;
    this._pad = { block, page };
  }
  _go(path) {
    this._path = path;
    this._enterView();
  }
  _enterView() {
    const v = this._view();
    if (v.name === "shelf") this._pad = null;
    else if (v.name === "now") this._pad = this._blocks().length ? { block: this._blocks()[0].id, page: "new" } : null;
  }
  _closeSheet() {
    this._sheet = null;
    this._form = null;
  }
  _showToast(text, action = null) {
    this.ditos.push([text, action]);
  }
  _scrollToCaret() {}
  _haptic() {}
  _tick() {}
}

class Screen extends WifiMixin(SaveMixin(Base)) {
  constructor(home, name, device = new Map()) {
    super();
    this.nome = name;
    this.aparelho = device; // o que fica guardado no celular dela
    this.chegando = []; // o que o servidor mandou para esta tela, na ordem (um WebSocket só)
    this.pedidos = new Set();
    this._data = home.dados();
    for (const p of this._data.pages) this._confirms(p);
    this.api = home.api(this);
    home.telas.push(this);
  }
  abre(block, page) {
    this._path = `/bloco/${block}`;
    this._pad = { block, page };
    return this.updateComplete;
  }
  /** A pessoa toca na letra `pos` da folha aberta (sem dizer, no fim) e escreve. */
  async escreve(text, pos = null) {
    await this.updateComplete;
    const { ta } = this;
    ta.foco = true;
    this._editing = this._pad.page;
    if (pos != null) ta.setSelectionRange(pos, pos);
    const [a, b] = [ta.selectionStart, ta.selectionEnd];
    ta.value = ta.value.slice(0, a) + text + ta.value.slice(b);
    ta.setSelectionRange(a + text.length, a + text.length);
    this._onInkText(ta.value);
  }
  /** O texto do editor, com o cursor em |. */
  async cursor() {
    await this.updateComplete;
    await back();
    return `${this.ta.value.slice(0, this.ta.selectionStart)}|${this.ta.value.slice(this.ta.selectionStart)}`;
  }
  get aviso() {
    return this.ditos.length ? this.ditos.at(-1)[0] : "";
  }
}
for (const name of ["_storesHere", "_forgetsHere", "_sendStored"]) {
  const how = Screen.prototype[name];
  Screen.prototype[name] = function (...args) {
    globalThis.localStorage = phone(this.aparelho);
    return how.apply(this, args);
  };
}
Screen.prototype._onEvent = method("_onEvent(ev)", { fold: (s) => s, checkOf });
Screen.prototype._applyReset = method("_applyReset(data)", { ALL_SWAPPED });

/** A casa: o caderno de verdade e a rede. Como no server.js, primeiro a resposta de quem pediu, depois o evento para todas. */
class Home {
  constructor() {
    this.store = new Store(tmpDir(), fakeLog());
    this.store.replaceAll({ version: 1, periods: this.store.data.periods, app: {}, categories: [], blocks: [], pages: [] });
    this.telas = [];
    this.noAr = null; // uma lista: os pedidos ficam no ar até o teste os levar (leva) ou a conexão cair (cai)
  }
  dados() {
    return clone({ blocks: this.store.data.blocks, pages: this.store.data.pages, marks: this.store.data.marks || {}, wifi: this.store.data.wifi, categories: [] });
  }
  bloco(name, ...sheets) {
    const b = this.store.saveBlock({ name });
    return [b.id, ...sheets.map((text, i) => this.store.savePage({ block: b.id, text, created: 1000 + i }).id)];
  }
  textos(block) {
    return this.store.data.pages.filter((p) => p.block === block).sort(byCreated).map((p) => p.text);
  }
  evento(ev) {
    for (const t of this.telas) if (t._online) t._onEvent(clone(ev));
  }
  /** O que o servidor manda a uma tela chega uma coisa de cada vez, na ordem em que ele mandou. */
  async manda(screen, fn) {
    screen.chegando.push(fn);
    if (screen.chegando.length > 1) return;
    while (screen.chegando.length) {
      await back();
      if (screen.chegando.length) screen.chegando[0]();
      await back();
      screen.chegando.shift();
    }
  }
  pede(screen, fn, event) {
    return new Promise((ok, no) => {
      const p = {
        chega: () => {
          if (p.foi) return;
          p.foi = true;
          const end = (f, x) => () => (screen.pedidos.delete(p), f(x));
          try {
            const r = fn();
            this.manda(screen, end(ok, clone(r)));
            const ev = clone(event(r));
            for (const t of this.telas) if (t._online) this.manda(t, () => t._onEvent(clone(ev)));
          } catch (err) {
            this.manda(screen, end(no, Object.assign(new Error(err.message), { code: err.code, page: clone(err.page) })));
          }
        },
        cai: () => no(Object.assign(new Error("Sem conexão com o MemorIA"), { code: "disconnected" })),
      };
      screen.pedidos.add(p);
      if (this.noAr) this.noAr.push(p);
      else back().then(p.chega);
    });
  }
  /** O que estava no ar chega ao servidor, na ordem. */
  async takesAll() {
    const l = this.noAr;
    this.noAr = null;
    for (const p of l) p.chega();
    await settles();
  }
  api(screen) {
    const { store } = this;
    return {
      savePage: (page) => this.pede(screen, () => store.savePage(clone(page)), (p) => ({ kind: "page", page: p })),
      checkLine: (id, n, text, done) => this.pede(screen, () => store.checkLine(id, n, text, done), (p) => ({ kind: "page", page: p })),
      deletePage: (id) => this.pede(screen, () => store.deletePage(id), () => ({ kind: "page_deleted", id })),
      saveBlock: (block) => this.pede(screen, () => store.saveBlock(clone(block)), (b) => ({ kind: "block", block: b })),
      markLine: (id, at, line, on) => this.pede(screen, () => store.markLine(id, at, line, on), (marks) => ({ kind: "marks", id, marks })),
      saveWifi: (id, wifi) => this.pede(screen, () => store.saveWifi(id, clone(wifi)), (w) => ({ kind: "wifi", id, wifi: w })),
    };
  }
  /** A conexão da tela cai: o que estava no ar é recusado, e a tela fica sabendo. */
  async cai(screen) {
    this.noAr = null;
    screen.chegando.length = 0;
    for (const p of screen.pedidos) p.cai();
    screen.pedidos.clear();
    screen._online = false;
    screen._noServer();
    await back();
  }
  /** E volta: os dados são lidos de novo, e o que faltava vai (o _boot(true) da tela). */
  async reenables(screen) {
    screen._online = true;
    screen._receives(this.dados(), [...screen._gone]);
    for (const [id, s] of screen._saving) if (s.dirty) screen._flushSave(id);
    await settles();
  }
}

/** O tempo passa (o salvar espera 0,6 s) e a rede leva o que houver. */
async function settles() {
  for (let i = 0; i < 6; i++) {
    mock.timers.tick(700);
    for (let k = 0; k < 6; k++) await back();
  }
}

beforeEach(() => mock.timers.enable({ apis: ["setTimeout"] }));
afterEach(() => mock.timers.reset());
const kept = (screen) => JSON.parse(screen.aparelho.get(UNSAVED_KEY) || "{}");

/** Ana e Beto com a mesma folha aberta. */
async function couple(text, ...more) {
  const home = new Home();
  const [block, sheet] = home.bloco("Compras", text, ...more);
  const [ana, beto] = [new Screen(home, "Ana"), new Screen(home, "Beto")];
  await ana.abre(block, sheet);
  await beto.abre(block, sheet);
  return { casa: home, bloco: block, folha: sheet, ana, beto };
}

describe("a mesma folha em dois aparelhos (ME-F02)", () => {
  it("cada um marca caixas da lista ao mesmo tempo: todas ficam marcadas, em uma folha só", async () => {
    const { casa: home, bloco: block, folha: sheet, ana, beto } = await couple("☐ Pão\n☐ Leite\n☐ Ovos\n☐ Café");
    ana._tickLine(sheet, 0);
    beto._tickLine(sheet, 1);
    ana._tickLine(sheet, 2);
    beto._tickLine(sheet, 3);
    assert.equal(ana._page(sheet).text, "☑ Pão\n☐ Leite\n☑ Ovos\n☐ Café", "na tela, na hora");
    await settles();
    assert.deepEqual(home.textos(block), ["☑ Pão\n☑ Leite\n☑ Ovos\n☑ Café"]);
    for (const t of [ana, beto]) {
      assert.equal(t._page(sheet).text, "☑ Pão\n☑ Leite\n☑ Ovos\n☑ Café", t.nome);
      assert.deepEqual([t.ditos, t._saving.size], [[], 0]);
    }
    assert.deepEqual([kept(ana), kept(beto)], [{}, {}]);
  });

  it("os dois escrevem em linhas diferentes: as duas ficam, e o cursor de cada um não sai do lugar", async () => {
    const { casa: home, bloco: block, ana, beto } = await couple("Compras\n☐ Pão\n☐ Leite");
    await ana.escreve(" francês", 13);
    await beto.escreve(" integral");
    await settles();
    await ana.escreve(" fresco");
    await settles();
    assert.deepEqual(home.textos(block), ["Compras\n☐ Pão francês fresco\n☐ Leite integral"]);
    assert.equal(await ana.cursor(), "Compras\n☐ Pão francês fresco|\n☐ Leite integral");
    assert.equal(await beto.cursor(), "Compras\n☐ Pão francês fresco\n☐ Leite integral|");
    assert.deepEqual([ana.ditos, beto.ditos], [[], []]);
  });

  it("a resposta demora e a pessoa continua escrevendo: junta com o que veio nela", async () => {
    const { casa: home, bloco: block, ana, beto } = await couple("a\nb");
    await beto.escreve("\ndo Beto");
    await settles();
    home.noAr = [];
    ana._data = { ...ana._data, pages: ana._data.pages.map((p) => ({ ...p, text: "a\nb" })) }; // o evento do Beto não chegou à Ana
    ana._base.forEach((v, id) => ana._base.set(id, 1000));
    ana._before.forEach((v, id) => ana._before.set(id, "a\nb"));
    await ana.updateComplete;
    await ana.escreve("na", 1);
    mock.timers.tick(700);
    await ana.escreve("!");
    await home.takesAll();
    await settles();
    assert.deepEqual(home.textos(block), ["ana!\nb\ndo Beto"]);
    assert.equal(await ana.cursor(), "ana!|\nb\ndo Beto");
  });

  it("no caderno aberto em duas páginas, quem põe o cursor é a medida das páginas", async () => {
    const { folha: sheet, ana, beto } = await couple("a\nb");
    ana.largo = true;
    await ana.escreve("", 3);
    await beto.escreve("cima\n", 0);
    await settles();
    assert.equal(ana._page(sheet).text, "cima\na\nb");
    assert.equal(ana._caretAbs, 8);
  });

  it("a mesma linha: as duas versões ficam, e quem continua escrevendo não faz outra cópia", async () => {
    const { casa: home, bloco: block, folha: sheet, ana, beto } = await couple("Jantar: ");
    await ana.escreve("pizza");
    await beto.escreve("lasanha");
    await settles();
    assert.deepEqual(home.textos(block), ["Jantar: pizza", "Jantar: lasanha"]);
    assert.equal(beto.aviso, "Esta folha mudou em outro aparelho. Sua versão virou uma folha nova.");
    assert.notEqual(beto._pad.page, sheet, "o Beto continua na dele");
    assert.equal(await beto.cursor(), "Jantar: lasanha|");
    await beto.escreve(" de queijo");
    await settles();
    await ana.escreve(" doce");
    await settles();
    assert.deepEqual(home.textos(block), ["Jantar: pizza doce", "Jantar: lasanha de queijo"]);
    assert.equal(beto.ditos.length, 1);
    // o botão do aviso mostra a outra
    const [, action] = beto.ditos[0];
    assert.equal(action.label, "Ver a outra");
    action.run();
    assert.deepEqual(beto.abriu.at(-1), [block, sheet]);
    assert.deepEqual(ana.ditos, []);
  });

  it("fora da folha, o aviso do conflito leva para a cópia", async () => {
    const { casa: home, bloco: block, folha: sheet, ana, beto } = await couple("Jantar: ");
    await ana.escreve("pizza");
    await beto.escreve("lasanha");
    beto._path = "/blocos";
    await settles();
    const [text, action] = beto.ditos[0];
    assert.equal(text, "Esta folha mudou em outro aparelho. Sua versão virou uma folha nova.");
    assert.equal(action.label, "Ver");
    action.run();
    assert.equal(beto._page(beto.abriu.at(-1)[1]).text, "Jantar: lasanha");
    assert.equal(beto._page(sheet).text, "Jantar: pizza");
    assert.equal(home.textos(block).length, 2);
  });

  it("a linha da caixa mudou no outro aparelho: a tela mostra como ela está e diz para marcar de novo", async () => {
    const { casa: home, bloco: block, folha: sheet, ana, beto } = await couple("☐ Pão\n☐ Leite");
    home.noAr = [];
    beto._tickLine(sheet, 0);
    home.store.savePage({ id: sheet, text: "☐ Bolo\n☐ Leite" });
    await home.takesAll();
    await settles();
    assert.equal(beto._page(sheet).text, "☐ Bolo\n☐ Leite");
    assert.equal(beto.aviso, "Esta linha mudou em outro aparelho. Marque de novo.");
    assert.deepEqual([home.textos(block), ana.ditos], [["☐ Bolo\n☐ Leite"], []]);
  });

  it("escrever e logo marcar uma caixa: vai tudo junto, no mesmo salvar", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("☐ Pão\n☐ Leite");
    await ana.escreve(" integral");
    ana._tickLine(sheet, 0);
    await settles();
    home.noAr = [];
    await ana.escreve("!");
    mock.timers.tick(700); // o texto no ar
    ana._tickLine(sheet, 1);
    assert.equal(home.noAr.length, 1);
    await home.takesAll();
    await settles();
    assert.deepEqual(home.textos(block), ["☑ Pão\n☑ Leite integral!"]);
    ana._tickLine(sheet, 9); // nem existe
    ana._tickLine("naoexiste1", 0);
    assert.equal(ana._saving.size, 0);
  });

  it("chega de lá só um horário novo, com o texto daqui por salvar: o horário entra, e o texto vai", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Remédios");
    await ana.escreve(" da Ana");
    home.evento({ kind: "page", page: { ...home.store.savePage({ id: sheet, times: ["07:00"] }) } });
    assert.deepEqual(ana._page(sheet).times, ["07:00"]);
    await settles();
    assert.deepEqual([home.textos(block), home.store.page(sheet).times], [["Remédios da Ana"], ["07:00"]]);
    assert.equal((await ana._savePageMeta(sheet, { times: ["08:00"] })).times[0], "08:00");
    assert.equal(ana.ditos.length, 0);
  });
});

describe("a folha ou o bloco apagado em outro aparelho (ME-F05)", () => {
  it("com algo escrito aqui: vira uma folha nova do mesmo bloco, e a pessoa continua nela", async () => {
    const { casa: home, bloco: block, folha: sheet, ana, beto } = await couple("Lista", "outra folha");
    await ana.escreve(" da Ana");
    beto._deletePage(sheet);
    await back();
    await back();
    await back();
    assert.equal(ana.aviso, "Esta folha foi apagada em outro aparelho. O que você escreveu virou uma folha nova.");
    assert.equal(await ana.cursor(), "Lista da Ana|");
    await ana.escreve("!");
    await settles();
    assert.deepEqual(home.textos(block), ["outra folha", "Lista da Ana!"]);
    assert.equal(ana.ditos.length, 1);
  });

  it("o salvar que já ia saindo encontra a folha apagada: o texto também vira uma folha nova", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Lista", "outra");
    home.noAr = [];
    await ana.escreve(" da Ana");
    mock.timers.tick(700);
    home.store.deletePage(sheet); // e o evento dela não chegou aqui
    await home.takesAll();
    await settles();
    assert.deepEqual(home.textos(block), ["outra", "Lista da Ana"]);
    assert.match(ana.aviso, /^Esta folha foi apagada em outro aparelho\. O que você escreveu/);
  });

  it("sem nada por salvar, só o aviso; só uma caixa marcada também; a folha em branco sai calada", async () => {
    const { casa: home, bloco: block, folha: sheet, ana, beto } = await couple("☐ Pão", "outra");
    beto._deletePage(sheet);
    await settles();
    assert.deepEqual(ana.ditos.map((d) => d[0]), ["Esta folha foi apagada em outro aparelho."]);
    assert.equal(ana._page(ana._pad.page).text, "outra");
    const [, b2] = home.bloco("Casa", "☐ Luz");
    const eva = new Screen(home, "Eva");
    await eva.abre(home.store.page(b2).block, b2);
    home.noAr = [];
    eva._tickLine(b2, 0);
    home.store.deletePage(b2);
    eva._onEvent({ kind: "page_deleted", id: b2 });
    await home.takesAll();
    await settles();
    assert.deepEqual(eva.ditos.map((d) => d[0]), ["Esta folha foi apagada em outro aparelho."]);
    const white = home.store.savePage({ block: block, text: "" });
    home.evento({ kind: "page", page: white });
    await eva.abre(block, white.id);
    home.store.deletePage(white.id);
    home.evento({ kind: "page_deleted", id: white.id });
    assert.equal(eva.ditos.length, 1);
  });

  it("o bloco inteiro: o que foi escrito vai para o primeiro bloco da pessoa; quem só olhava volta para Blocos", async () => {
    const { casa: home, bloco: block, ana, beto } = await couple("Lista");
    home.store.saveBlock({ name: "Do Beto", owner: "Beto" });
    const homeB = home.store.saveBlock({ name: "Casa" });
    for (const b of home.store.data.blocks) home.evento({ kind: "block", block: b });
    await ana.escreve(" da Ana");
    ana._sheet = "block";
    ana._form = { id: block };
    home.store.deleteBlock(block);
    home.evento({ kind: "block_deleted", id: block });
    assert.equal(ana._sheet, null, "os ajustes do bloco que saiu fecham");
    await settles();
    assert.deepEqual(home.textos(homeB.id), ["Lista da Ana"]);
    assert.equal(ana.aviso, "Este bloco foi apagado em outro aparelho. O que você escreveu virou uma folha nova.");
    assert.deepEqual([ana._pad.block, ana._path], [homeB.id, `/bloco/${homeB.id}`]);
    assert.deepEqual([beto.aviso, beto._path], ["Este bloco foi apagado em outro aparelho.", "/blocos"]);
  });

  it("era o único bloco: nasce outro com o nome dele; sem dar para criar, o texto fica guardado no aparelho", async () => {
    const { casa: home, bloco: block, ana } = await couple("Lista");
    await ana.escreve(" da Ana");
    home.store.deleteBlock(block);
    home.evento({ kind: "block_deleted", id: block });
    await settles();
    const newItem = home.store.data.blocks[0];
    assert.equal(newItem.name, "Compras");
    assert.deepEqual(home.textos(newItem.id), ["Lista da Ana"]);
    const b = await couple("Outra");
    await b.ana.escreve(" folha");
    b.casa.store.deleteBlock(b.bloco);
    b.casa.noAr = [];
    b.ana._onEvent({ kind: "block_deleted", id: b.bloco });
    await b.casa.cai(b.ana);
    assert.deepEqual(Object.values(kept(b.ana)).map((g) => g.text), ["Outra folha"]);
  });

  it("um backup restaurado no meio: o texto não salvo vira uma folha nova", async () => {
    const { casa: home, bloco: block, ana, beto } = await couple("Lista");
    const backup = home.dados();
    await ana.escreve(" da Ana");
    home.store.replaceAll({ ...clone(home.store.data), ...backup });
    home.evento({ kind: "reset", data: home.dados() });
    await settles();
    assert.deepEqual(home.textos(block), ["Lista", "Lista da Ana"]);
    assert.equal(ana.aviso, "Os dados do MemorIA foram trocados em outro aparelho. O que você escreveu virou uma folha nova.");
    assert.deepEqual(beto.ditos, []);
  });

  it("apagar daqui um bloco não faz cópia nenhuma; o Desfazer traz as folhas e as marcas", async () => {
    const { casa: home, bloco: block, folha: sheet, ana, beto } = await couple("☐ Pão", "outra");
    await ana.escreve(" francês");
    await ana._flushSave(sheet);
    home.store.markLine(sheet, "2026-12-24T09:00", "Pão francês", true);
    home.store.deleteBlock(block);
    ana._removeBlock(block, true);
    home.evento({ kind: "block_deleted", id: block });
    await settles();
    assert.deepEqual([ana.ditos, home.store.data.pages.length, ana._path], [[], 0, "/blocos"]);
    const back = home.store.restaurar(block);
    home.evento({ kind: "block_restored", ...back });
    for (const t of [ana, beto]) {
      assert.deepEqual(t._pagesOf(block).map((p) => p.text), ["☐ Pão francês", "outra"], t.nome);
      assert.deepEqual(t._data.marks[sheet].lines, ["Pão francês"]);
    }
    await ana.abre(block, sheet);
    await ana.escreve("!");
    await settles();
    assert.deepEqual(home.textos(block), ["☐ Pão francês!", "outra"]);
    assert.throws(() => home.store.restaurar(block), /Não dá mais para trazer de volta/);
  });
});

describe("a conexão cai (ME-F07, ME-F09 e ME-C01)", () => {
  it("a folha chegou e só a resposta se perdeu: na volta, uma folha só, com o que foi escrito depois", async () => {
    const { casa: home, bloco: block, ana } = await couple("Lista");
    home.noAr = [];
    await ana.escreve(" da Ana");
    mock.timers.tick(700);
    home.noAr[0].chega();
    await home.cai(ana);
    await ana.escreve(" e do Beto"); // na mesma linha, sem conexão
    await settles();
    assert.deepEqual(Object.values(kept(ana)).map((g) => [g.text, g.antes, g.foi]), [["Lista da Ana e do Beto", "Lista", "Lista da Ana"]]);
    await home.reenables(ana);
    assert.deepEqual(home.textos(block), ["Lista da Ana e do Beto"]);
    assert.deepEqual([ana.ditos, kept(ana), ana._saving.size], [[], {}, 0]);
  });

  it("nada vai enquanto os dados não forem lidos de novo", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Lista");
    await home.cai(ana);
    ana._online = true; // a conexão voltou, e a leitura ainda não
    await ana.escreve("!");
    await settles();
    assert.deepEqual(home.textos(block), ["Lista"]);
    ana._tickLine(sheet, 0);
    await home.reenables(ana);
    assert.deepEqual(home.textos(block), ["Lista!"]);
  });

  it("sem conexão, e o app fecha: na próxima vez que abre, o texto vai e se junta com o que mudou no outro aparelho", async () => {
    const { casa: home, bloco: block, folha: sheet, ana, beto } = await couple("Lista\n☐ Pão");
    await home.cai(ana);
    await ana.escreve(" francês");
    ana._pad = { block: block, page: "new" };
    ana.ta.value = "";
    await ana.escreve("escrita no ônibus");
    home.telas = [beto];
    await beto.escreve("Compras da ", 0);
    await settles();
    assert.equal(Object.keys(kept(ana)).length, 2);
    const again = new Screen(home, "Ana", ana.aparelho);
    again._receives(home.dados());
    again._sendStored();
    assert.equal(again._page(sheet).text, "Lista\n☐ Pão francês", "já na tela");
    again._sendStored(); // de novo, com elas saindo: nada em dobro
    await settles();
    assert.deepEqual(home.textos(block), ["Compras da Lista\n☐ Pão francês", "escrita no ônibus"]);
    assert.deepEqual([kept(again), again.ditos], [{}, []]);
  });

  it("ao abrir de novo: a folha foi apagada no meio, o bloco também, ou o que ficou guardado já não serve", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Lista", "fica");
    const [other, b2] = home.bloco("Casa", "Luz");
    const g = (text, more = {}) => ({ block: block, text, times: [], dur: 0, created: 5, base: 1000, antes: "Lista", ...more });
    home.store.deletePage(sheet);
    const device = new Map([[UNSAVED_KEY, JSON.stringify({ [sheet]: g("Lista da Ana"), folhadobloco: g("Luz e gás", { block: "blocoquesaiu" }), [b2]: g("Luz", { block: other }), quebrada1: null, branca00001: g("  ") })]]);
    const eva = new Screen(home, "Eva", device);
    eva._receives(home.dados());
    eva._sendStored();
    await settles();
    assert.deepEqual(home.textos(block).sort(), ["Lista da Ana", "Luz e gás", "fica"]);
    assert.deepEqual(eva.ditos.map((d) => d[0]), [
      "Esta folha foi apagada em outro aparelho. O que você escreveu virou uma folha nova.",
      "Este bloco foi apagado em outro aparelho. O que você escreveu virou uma folha nova.",
    ]);
    assert.deepEqual([kept(eva), home.textos(other)], [{}, ["Luz"]]);
    device.set(UNSAVED_KEY, "não é JSON");
    eva._sendStored();
    device.set(UNSAVED_KEY, "7");
    eva._sendStored();
    assert.equal(ana.ditos.length, 0);
  });

  it("num aparelho de duas pessoas, cada uma envia só o que escreveu", async () => {
    const home = new Home();
    const [shared, list] = home.bloco("Compras", "Lista\nPão");
    const [own, diary] = home.bloco("Diário", "Dia 1");
    const device = new Map();
    /** O app aberto com o login dela; o Beto não vê o Diário. */
    const opens = async (name, sees = () => true) => {
      const screen = new Screen(home, name, device);
      screen._user = { id: `u-${name.toLowerCase()}`, name };
      const { blocks, pages, ...rest } = home.dados();
      screen._receives({ ...rest, blocks: blocks.filter((b) => sees(b.id)), pages: pages.filter((p) => sees(p.block)) });
      screen._sendStored();
      await settles();
      return screen;
    };
    const beto = () => opens("Beto", (id) => id !== own);
    const ana = await opens("Ana");
    await home.cai(ana);
    await ana.abre(own, diary);
    await ana.escreve(" e a noite");
    ana._pad = { block: own, page: "new" };
    ana.ta.value = "";
    await ana.escreve("Dia 2");
    await ana.abre(shared, list);
    await ana.escreve(" da Ana", 5);
    home.telas = [];
    const his = await beto();
    assert.deepEqual([home.textos(shared), home.textos(own), his.ditos], [["Lista\nPão"], ["Dia 1"], []], "o dela não sai com o login dele");
    await home.cai(his);
    await his.abre(shared, list);
    await his.escreve(" integral");
    home.telas = [];
    await opens("Ana");
    assert.deepEqual([home.textos(shared), home.textos(own)], [["Lista da Ana\nPão"], ["Dia 1 e a noite", "Dia 2"]]);
    await beto();
    assert.deepEqual([home.textos(shared), device.size], [["Lista da Ana\nPão integral"], 0]);
  });

  it("o que uma versão de antes guardou sem dizer de quem é espera quem vê a folha", async () => {
    const home = new Home();
    const [shared, list] = home.bloco("Compras", "Lista");
    const [own, diary] = home.bloco("Diário", "Dia 1");
    const g = (block, text, antes) => ({ block, text, times: [], dur: 0, created: 5, base: 1000, antes });
    const device = new Map([[UNSAVED_KEY, JSON.stringify({ [list]: g(shared, "Lista nova", "Lista"), [diary]: g(own, "Dia 1 inteiro", "Dia 1"), quebrada1: null })]]);
    for (const [name, sees, texts] of [["Beto", [shared], ["Lista nova", "Dia 1"]], ["Ana", [shared, own], ["Lista nova", "Dia 1 inteiro"]]]) {
      const screen = new Screen(home, name, device);
      screen._user = { id: `u-${name}` };
      const { blocks, pages, ...rest } = home.dados();
      screen._receives({ ...rest, blocks: blocks.filter((b) => sees.includes(b.id)), pages: pages.filter((p) => sees.includes(p.block)) });
      screen._sendStored();
      await settles();
      assert.deepEqual([...home.textos(shared), ...home.textos(own), ...screen.ditos], texts, name);
      home.telas = [];
    }
    assert.equal(device.size, 0);
  });

  it("a folha nova chegou lá com o começo, e o resto ficou no aparelho: vai para a mesma folha", async () => {
    const home = new Home();
    const [block] = home.bloco("Compras");
    home.store.savePage({ id: "folhanova001", block: block, text: "Lista\nmais do Beto", created: 5 });
    const device = new Map([[UNSAVED_KEY, JSON.stringify({ folhanova001: { block: block, text: "Lista\nda Ana", times: [], dur: 0, created: 5, foi: "Lista" } })]]);
    const ana = new Screen(home, "Ana", device);
    ana._receives(home.dados());
    ana._sendStored();
    await settles();
    assert.deepEqual(home.textos(block), ["Lista\nmais do Beto\nda Ana"]);
  });

  it("na volta, a folha aberta não existe mais (com e sem texto por salvar), nem o bloco da folha nova", async () => {
    const { casa: home, bloco: block, folha: sheet, ana, beto } = await couple("Lista", "fica");
    await home.cai(ana);
    await home.cai(beto);
    await ana.escreve(" da Ana");
    const [b3] = home.bloco("Some");
    beto._putBlock(clone(home.store.block(b3)));
    home.store.deletePage(sheet);
    await home.reenables(ana);
    assert.deepEqual(home.textos(block), ["fica", "Lista da Ana"]);
    assert.equal(ana._page(ana._pad.page).text, "Lista da Ana");
    beto._putPage({ id: "novadobeto01", block: b3, text: "do Beto", times: [], created: 9, updated: 9 });
    beto._queueSave("novadobeto01");
    home.store.deleteBlock(b3);
    await home.reenables(beto);
    assert.deepEqual(beto.ditos.map((d) => d[0]), ["Este bloco foi apagado em outro aparelho. O que você escreveu virou uma folha nova.", "Esta folha foi apagada em outro aparelho."]);
    assert.equal(beto._page(beto._pad.page).block, block);
    assert.ok(home.textos(block).includes("do Beto"));
  });

  it("apagar sem conexão: a folha fica, e a tela diz; o pedido que não chega também a traz de volta", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Lista", "outra");
    home.noAr = [];
    assert.equal(ana._deletePage(sheet), true);
    assert.equal(ana._page(sheet), undefined);
    await home.cai(ana);
    assert.equal(ana._page(sheet).text, "Lista");
    assert.equal(ana.aviso, "Sem conexão: a folha não foi apagada");
    assert.equal(ana._deletePage(sheet), false);
    assert.equal(ana.ditos.length, 2);
    assert.ok(ana._page(sheet));
    await home.reenables(ana);
    assert.deepEqual(home.textos(block), ["Lista", "outra"]);
    await ana.abre(block, sheet);
    await ana.escreve("!"); // e continua dela
    await settles();
    assert.deepEqual(home.textos(block), ["Lista!", "outra"]);
  });

  it("apagar com o texto ainda no ar: espera ele chegar e apaga; se o apagar falha, ela volta com o texto", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Lista", "outra");
    home.noAr = [];
    await ana.escreve("!");
    mock.timers.tick(700);
    ana._deletePage(sheet);
    await home.takesAll();
    await settles();
    assert.deepEqual(home.textos(block), ["outra"]);
    // uma folha nova que não chegou: nada a apagar lá
    await ana.abre(block, "new");
    ana.ta.value = "";
    home.noAr = [];
    await ana.escreve("nem chegou");
    mock.timers.tick(700);
    ana._deletePage(ana._pad.page);
    await home.cai(ana);
    await home.reenables(ana);
    assert.deepEqual([home.textos(block), ana.ditos], [["outra"], []]);
    // o servidor recusa o apagar: a folha volta, com o que estava escrito
    const another = home.store.data.pages[0].id;
    await ana.abre(block, another);
    await ana.escreve(" folha");
    const { deletePage } = ana.api;
    ana.api.deletePage = async () => {
      throw new Error("disco cheio");
    };
    ana._deletePage(another);
    await settles();
    ana.api.deletePage = deletePage;
    assert.equal(ana.aviso, "Não consegui apagar a folha: disco cheio");
    assert.deepEqual(home.textos(block), ["outra folha"]);
  });

  it("a folha em branco, ao sair dela, sai calada (sem conexão, fica, sem aviso)", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Lista", "outra");
    await ana.abre(block, home.store.data.pages[1].id);
    ana._onInkText("");
    await home.cai(ana);
    ana._setPad({ block: block, page: sheet });
    assert.equal(ana._pagesOf(block).length, 2);
    await home.reenables(ana);
    ana._setPad({ block: block, page: home.store.data.pages[1].id });
    ana._setPad({ block: block, page: "new" });
    ana._setPad({ block: block, page: sheet });
    await settles();
    assert.deepEqual([home.textos(block), ana.ditos], [["Lista"], []]);
    ana._leave({ block: block, page: "jasaiu00001" });
    await ana.escreve("!");
    ana._leave(ana._pad); // com texto por salvar: vai já
    await back();
    await back();
    await back();
    assert.deepEqual(home.textos(block), ["Lista!"]);
  });

  it("o servidor recusa o texto por outro motivo: ele continua guardado aqui, e a tela diz", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Lista");
    const { savePage } = ana.api;
    ana.api.savePage = async () => {
      throw Object.assign(new Error("disco cheio"), { code: "unknown" });
    };
    await ana.escreve("!");
    await settles();
    assert.equal(ana.aviso, "Não consegui salvar a folha: disco cheio");
    assert.equal(kept(ana)[sheet].text, "Lista!");
    assert.equal(await ana._savePageMeta(sheet, { times: ["07:00"], dur: 60 }), null);
    assert.deepEqual([ana._page(sheet).times, ana._page(sheet).dur, ana.aviso], [[], undefined, "Não consegui salvar: disco cheio"]);
    ana.api.savePage = savePage;
    await ana.escreve("!");
    await settles();
    assert.deepEqual([home.textos(block), kept(ana)], [["Lista!!"], {}]);
  });

  it("os horários e o bloco de uma folha que nem chegou ao servidor vão com ela", async () => {
    const { casa: home, bloco: block, ana } = await couple("Lista");
    const other = home.store.saveBlock({ name: "Casa" }).id;
    ana._putBlock(clone(home.store.block(other)));
    await home.cai(ana);
    await ana.abre(block, "new");
    await ana.escreve("no ônibus");
    const id = ana._pad.page;
    assert.equal((await ana._savePageMeta(id, { times: ["18:00"], dur: 30 })).id, id);
    await ana._savePageMeta(id, { block: other });
    await home.reenables(ana);
    const p = home.store.page(id);
    assert.deepEqual([p.text, p.times, p.dur, p.block], ["no ônibus", ["18:00"], 30, other]);
    assert.equal(await ana._savePageMeta("naoexiste01", {}), null);
    // com conexão, a folha nova ainda por salvar vai antes dos horários
    await ana.abre(block, "new");
    ana.ta.value = "";
    await ana.escreve("agora");
    const saved = await ana._savePageMeta(ana._pad.page, { times: ["19:00"] });
    assert.deepEqual([saved.text, saved.times], ["agora", ["19:00"]]);
  });
});

describe("o Desfazer da folha apagada (ME-F01)", () => {
  it("ela volta inteira: o texto, os horários, o Fica no Agora, o lugar no bloco e o que estava marcado", async () => {
    const { casa: home, folha: sheet, ana, beto } = await couple("☐ Pão\n☐ Leite", "outra");
    home.evento({ kind: "page", page: home.store.savePage({ id: sheet, times: ["07:00", "19:00"], dur: 60 }) });
    home.evento({ kind: "marks", id: sheet, marks: home.store.markLine(sheet, "2026-12-24T07:00", "Pão", true) });
    const before = clone(home.store.page(sheet));
    const backup = { ...ana._page(sheet) };
    ana._deletePage(sheet);
    await settles();
    assert.equal(home.store.page(sheet), undefined);
    assert.equal(home.store.data.marks[sheet], undefined);
    await Promise.all([ana._undoDelete(backup), settles()]);
    await settles();
    const after = home.store.page(sheet);
    for (const k of ["id", "block", "text", "times", "dur", "created"]) assert.deepEqual(after[k], before[k], k);
    assert.deepEqual(home.store.data.marks[sheet], { at: "2026-12-24T07:00", lines: ["Pão"] });
    assert.deepEqual([ana._pad.page, beto._page(sheet).dur, ana.ditos.length], [sheet, 60, 0]);
  });

  it("o que a pessoa escreveu sobre uma foto volta com a folha, e o Procurar acha de novo; na cópia de uma folha apagada em outro aparelho também", async () => {
    const { casa: home, folha: sheet, ana, beto } = await couple("Quadro\n[Foto ab12cd3h]", "outra");
    home.evento({ kind: "page", page: home.store.saveFoto(sheet, "ab12cd3h", "Quadro de luz, disjuntor do chuveiro") });
    const backup = { ...ana._page(sheet) };
    ana._deletePage(sheet);
    await settles();
    await Promise.all([ana._undoDelete(backup), settles()]);
    await settles();
    const said = { ab12cd3h: "Quadro de luz, disjuntor do chuveiro" };
    assert.deepEqual([home.store.page(sheet).fotos, ana._page(sheet).fotos, beto._page(sheet).fotos], [said, said, said]);
    await ana.escreve(" novo", 6);
    beto._deletePage(sheet);
    await settles();
    const copy = home.store.data.pages.find((p) => p.text === "Quadro novo\n[Foto ab12cd3h]");
    assert.deepEqual(copy.fotos, said);
  });

  it("tocado já em outro bloco, a folha volta para o lugar dela, e a que está à vista não troca", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Lista", "outra");
    const [work, meeting] = home.bloco("Trabalho", "Reunião");
    home.evento({ kind: "block", block: home.store.block(work) });
    home.evento({ kind: "page", page: home.store.page(meeting) });
    const backup = { ...ana._page(sheet) };
    ana._deletePage(sheet);
    await ana.abre(work, meeting);
    await Promise.all([ana._undoDelete(backup), settles()]);
    assert.deepEqual([ana._pad, home.textos(block)], [{ block: work, page: meeting }, ["Lista", "outra"]]);
  });

  it("apagada no celular e trazida dos Apagados no computador com o celular bloqueado: ela aparece quando ele volta", async () => {
    const { casa: home, bloco: block, folha: sheet, ana, beto } = await couple("Lista", "outra");
    ana._deletePage(sheet);
    await settles();
    await home.cai(ana);
    home.evento({ kind: "block_restored", ...home.store.restaurar(sheet) });
    assert.equal(beto._page(sheet).text, "Lista");
    await home.reenables(ana);
    assert.deepEqual(ana._pagesOf(block).map((p) => p.text), ["Lista", "outra"]);
    // e continua seguindo o que muda nela; uma apagada que ninguém trouxe não volta
    home.evento({ kind: "page", page: home.store.savePage({ id: sheet, text: "Lista nova" }) });
    assert.equal(ana._page(sheet).text, "Lista nova");
    ana._deletePage(sheet);
    await settles();
    await home.cai(ana);
    await home.reenables(ana);
    assert.deepEqual(ana._pagesOf(block).map((p) => p.text), ["outra"]);
    // a leitura pedida antes de o servidor apagar ainda a traz: ela segue fora
    const before = home.dados();
    const other = ana._pagesOf(block)[0].id;
    ana._deletePage(other);
    await settles();
    ana._receives(before, []);
    assert.equal(ana._page(other), undefined);
  });

  it("com o texto ainda no ar, o Desfazer cancela o apagar", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Lista");
    home.noAr = [];
    await ana.escreve("!");
    mock.timers.tick(700);
    const backup = { ...ana._page(sheet) };
    ana._deletePage(sheet);
    ana._undoDelete(backup);
    await home.takesAll();
    await settles();
    assert.deepEqual([home.textos(block), ana._page(sheet).text], [["Lista!"], "Lista!"]);
  });

  it("e o apagar que falha depois do Desfazer não mexe nela", async () => {
    const { casa: home, folha: sheet, ana } = await couple("Lista", "outra");
    home.noAr = [];
    const backup = { ...ana._page(sheet) };
    ana._deletePage(sheet);
    ana._undoDelete(backup);
    await home.cai(ana);
    await home.reenables(ana);
    assert.equal(ana._page(sheet).text, "Lista");
    assert.equal(ana.ditos.length, 0);
  });
});

describe("um texto maior que uma folha (ME-F06)", () => {
  const long = Array.from({ length: 12000 }, (_, i) => `linha ${i}`).join("\n"); // umas 130 mil letras
  it("colado, segue em folhas novas logo depois, sem perder uma linha; o cursor vai junto", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Começo\n", "a folha seguinte");
    await ana.escreve(long);
    assert.equal(ana.aviso, "O texto não cabe numa folha só: ficou em 3 folhas seguidas.");
    assert.match(await ana.cursor(), /linha 11999\|$/);
    await settles();
    const texts = home.textos(block);
    assert.equal(texts.length, 4);
    assert.equal(texts[0].split("\n")[0], "Começo");
    assert.deepEqual(texts.slice(1, 3).map((t) => t.length <= 50000 && /^linha \d+\n/.test(t)), [true, true]);
    assert.notEqual(ana._pad.page, sheet);
    // as partes ficam entre a folha e a seguinte (que é de um instante depois), e nada some
    const everyOne = texts.join("\n").split("\n");
    for (let i = 0; i < 12000; i += 97) assert.ok(everyOne.includes(`linha ${i}`), String(i));
    assert.equal(everyOne.length, 12002);
    assert.deepEqual([kept(ana), ana._saving.size, ana.ditos.length], [{}, 0, 1]);
  });

  it("com o cursor no começo, a pessoa fica na primeira parte; sem ninguém escrevendo, a folha aberta não muda", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple(long.slice(0, 49990));
    await ana.escreve("mais de dez letras\n", 0);
    assert.equal(ana._pad.page, sheet);
    assert.match(await ana.cursor(), /^mais de dez letras\n\|linha 0\n/);
    ana.ta.foco = false;
    ana._putPage({ ...ana._page(sheet), text: long });
    ana._queueSave(sheet, 0);
    await settles();
    assert.equal(ana._pad.page, sheet);
    assert.equal(home.textos(block).length, 4);
  });

  it("sem conexão, as partes também ficam guardadas no aparelho", async () => {
    const { casa: home, bloco: block, ana } = await couple("");
    await home.cai(ana);
    await ana.escreve(long);
    assert.equal(Object.keys(kept(ana)).length, 3);
    await home.reenables(ana);
    assert.equal(home.textos(block).join("\n"), long);
  });
});

describe("o que a página não deixa", () => {
  it("sem o localStorage (navegação anônima), escrever e salvar continuam", async () => {
    const { casa: home, bloco: block, ana } = await couple("Lista");
    const isBlocked = () => {
      throw new Error("bloqueado");
    };
    ana.aparelho = { get: isBlocked, set: isBlocked, delete: isBlocked };
    await ana.escreve("!");
    ana._sendStored();
    await settles();
    assert.deepEqual(home.textos(block), ["Lista!"]);
  });

  it("sem caderno aberto, ou só com espaços numa folha nova, nada nasce; a folha que saiu dos dados não é salva", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await couple("Lista");
    ana._pad = null;
    ana._onInkText("nada");
    ana._pad = { block: block, page: "new" };
    ana._editing = "new";
    ana._onInkText("   ");
    assert.equal(ana._data.pages.length, 1);
    ana._onInkText("nova");
    assert.equal(ana._editing, ana._pad.page);
    ana._removePage(ana._pad.page);
    ana._queueSave(sheet);
    await settles();
    await ana._flushSave("semnada0001");
    ana._removeBlock("naoexiste01");
    assert.deepEqual(home.textos(block), ["Lista"]);
    ana.renderRoot = null;
    assert.equal(ana._inkFocused(), null);
  });
});

describe("1.137.0: o Wi-Fi da visita na tela", () => {
  const WIFI = { rede: "Casa Aurora Visitas", senha: "cafe-quente" };
  /** A folha da Ana e do Beto com o Wi-Fi nela. */
  const withWifi = async (text = "Para a visita") => {
    const d = await couple(text, "outra");
    d.casa.evento({ kind: "wifi", id: d.folha, wifi: d.casa.store.saveWifi(d.folha, WIFI) });
    return d;
  };

  it("chega nas duas telas, muda e sai", async () => {
    const { casa: home, folha: sheet, ana, beto } = await withWifi();
    assert.deepEqual([ana._wifiOf(sheet), beto._wifiOf(sheet), ana._wifiOf("naoexiste01")], [WIFI, WIFI, undefined]);
    home.evento({ kind: "wifi", id: sheet, wifi: null });
    assert.deepEqual([ana._data.wifi, beto._wifiOf(sheet)], [{}, undefined]);
    const blank = new Screen(home, "Ana");
    blank._data = null;
    assert.equal(blank._wifiOf(sheet), undefined, "antes de os dados chegarem");
  });

  it("a folha apagada leva a senha embora; o Desfazer devolve o Wi-Fi", async () => {
    const { casa: home, folha: sheet, ana, beto } = await withWifi();
    const backup = { ...ana._page(sheet) };
    ana._senhaVista = sheet;
    ana._deletePage(sheet);
    await settles();
    assert.deepEqual([home.store.data.wifi, ana._data.wifi, beto._data.wifi, ana._senhaVista], [{}, {}, {}, ""]);
    ana._undoDelete(backup, WIFI);
    await settles();
    assert.deepEqual([home.store.data.wifi, beto._wifiOf(sheet), ana.ditos], [{ [sheet]: WIFI }, WIFI, []]);
    assert.deepEqual(home.store.data.marks, {});
  });

  it("o apagar que o servidor não atende deixa o Wi-Fi na folha", async () => {
    const { casa: home, folha: sheet, ana } = await withWifi();
    home.noAr = [];
    ana._deletePage(sheet);
    assert.equal(ana._wifiOf(sheet), undefined);
    await home.cai(ana);
    assert.deepEqual([ana._page(sheet).text, ana._wifiOf(sheet)], ["Para a visita", WIFI]);
  });

  it("a folha só com o Wi-Fi não é uma folha em branco: ao sair, fica", async () => {
    const { casa: home, bloco: block, folha: sheet, ana } = await withWifi("");
    assert.equal(ana._isBlank(ana._page(sheet)), false);
    ana._leave(ana._pad);
    await settles();
    assert.deepEqual([home.textos(block), home.store.data.wifi], [["", "outra"], { [sheet]: WIFI }]);
    home.evento({ kind: "wifi", id: sheet, wifi: home.store.saveWifi(sheet, null) });
    assert.equal(ana._isBlank(ana._page(sheet)), true);
    ana._leave(ana._pad);
    await settles();
    assert.deepEqual(home.textos(block), ["outra"]);
  });

  it("o bloco apagado tira o Wi-Fi das folhas dele; o que volta de outro aparelho traz o que veio no aviso", async () => {
    const { casa: home, bloco: blockRow, folha: sheet, ana } = await withWifi();
    const [block, pages] = [home.store.block(blockRow), home.store.data.pages.filter((p) => p.block === blockRow)];
    ana._removeBlock(blockRow, false);
    assert.deepEqual([ana._data.wifi, ana._data.pages], [{}, []]);
    ana._restoreBlock(clone({ block, pages, marks: {}, wifi: { [sheet]: WIFI } }));
    assert.deepEqual([ana._wifiOf(sheet), ana._data.pages.length], [WIFI, 2]);
    ana._restoreBlock(clone({ block, pages }));
    assert.deepEqual(ana._wifiOf(sheet), WIFI, "sem o Wi-Fi no aviso, o daqui fica");
  });

  it("o Wi-Fi que o servidor não quis de volta é dito", async () => {
    const { casa: home, folha: sheet, ana } = await withWifi();
    home.noAr = [];
    ana._restoreWifi({ [sheet]: WIFI, naoexiste01: WIFI });
    await home.cai(ana);
    assert.match(ana.aviso, /^O Wi-Fi não voltou: Sem conexão/);
  });
});
