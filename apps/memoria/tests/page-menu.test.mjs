// A janela do ⋯ da folha (frontend/src/screens/edit-page.js), sem navegador, com o salvar de verdade (core/save.js) e a pergunta de quem fecha sem
// salvar (shared/unsaved-changes.js): o Salvar que falha, a resposta que demora, as opções tocadas com um horário por salvar e o mudar de bloco.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, fire, text } from "./_lit.mjs";
import { server, with_ } from "./_screen.mjs";

const { EditPage } = await import("../frontend/src/screens/edit-page.js");
const { EditBlock } = await import("../frontend/src/screens/edit-block.js");
const { SaveMixin } = await import("../frontend/src/core/save.js");
const { StoreMixin } = await import("../frontend/src/shared/unsaved-changes.js");
const waits = () => new Promise((ok) => setImmediate(ok));
const refused = () => Object.assign(new Error("Sem conexão com o MemorIA"), { code: "disconnected" });

const CASA = { id: "casa", name: "Casa" };
const TRAB = { id: "trab", name: "Trabalho" };
const sheet = (id, text, block = "casa") => ({ id, block, text, times: [], created: Number(id.slice(1)), updated: 1 });

class Notebook extends with_(EditPage, SaveMixin, StoreMixin) {
  constructor(responses = {}) {
    super();
    this.api = server(responses).api;
    this._online = true;
    this._data = { blocks: [CASA, TRAB], pages: [sheet("p1", "☐ Pão\n☑ Leite"), sheet("p2", "outra")], wifi: {} };
    for (const p of this._data.pages) this._confirms(p);
    this._pad = { block: "casa", page: "p1" };
    this.outras = [];
    for (const n of ["_openWifi", "_openLinkSheet", "_openSheetVersions"]) this[n] = (id) => void this.outras.push([n, id]);
  }
  _storeSave(name) {
    return { pagemenu: "_savePageMenu", new: "_saveNew" }[name] || null;
  }
  // como na tela: a janela que abre guarda como o formulário estava
  _openSheet(name, form) {
    super._openSheet(name, form);
    this._storeOpened();
  }
  _page(id) {
    return this._data.pages.find((p) => p.id === id);
  }
  _pagesOf(b) {
    return this._data.pages.filter((p) => p.block === b).sort((x, y) => x.created - y.created);
  }
  _blocks() {
    return this._data.blocks;
  }
  _block(id) {
    return this._data.blocks.find((b) => b.id === id);
  }
  _putPage(p) {
    this._data = { ...this._data, pages: this._data.pages.map((x) => (x.id === p.id ? p : x)) };
  }
  _hasTodo() {
    return false;
  }
  _hasShopping() {
    return false;
  }
  _cv() {
    return "";
  }
  _view() {
    return { name: "block", id: this._pad.block };
  }
  _timePicker() {
    return "";
  }
  _durPick() {
    return "";
  }
  _tick() {}
  get janela() {
    return this._renderPageMenu();
  }
  async abre(change = {}) {
    await this._openPageMenu();
    this._setForm(change);
  }
}

describe("o Salvar da janela da folha", () => {
  it("sem conexão, não diz que salvou: a janela fica aberta com o horário escolhido, e o Salvar de novo grava", async () => {
    let up = false;
    const sent = [];
    const c = new Notebook({ savePage: (p) => (sent.push(p), up ? { ...sheet("p1", "☐ Pão\n☑ Leite"), ...p, updated: 2 } : Promise.reject(refused())) });
    await c.abre({ times: ["07:00"], dur: 60 });
    await click(c.janela, "Salvar");
    assert.deepEqual([c.toasts, c._sheet, c._form.times], [["Não consegui salvar: Sem conexão com o MemorIA"], "pagemenu", ["07:00"]]);
    assert.deepEqual(c._page("p1").times, [], "a folha segue sem o horário");
    up = true;
    await click(c.janela, "Salvar");
    assert.deepEqual([c.toasts.at(-1), c._sheet, c._page("p1").times, sent.length], ["Folha salva", null, ["07:00"], 2]);
  });

  it("dois toques no Salvar gravam uma vez, e a resposta que demora não fecha a janela que abriu depois", async () => {
    let answers;
    const sent = [];
    const c = new Notebook({ savePage: (p) => (sent.push(p), new Promise((ok) => (answers = () => ok({ ...sheet("p1", "☐ Pão\n☑ Leite"), ...p, updated: 2 })))) });
    await c.abre({ times: ["07:00"] });
    const saving = c._savePageMenu();
    c._savePageMenu();
    await waits();
    assert.equal(sent.length, 1);
    c._leaveDiscard();
    c._openSheet("new", { step: "text", text: "escrevendo outra folha" });
    answers();
    await saving;
    assert.deepEqual([c._sheet, c._form.text, c.toasts], ["new", "escrevendo outra folha", []]);
  });
});

describe("as opções da janela da folha", () => {
  it("com um horário escolhido e não salvo, perguntam antes de fechar a janela; sem nada por salvar, abrem direto", async () => {
    const c = new Notebook({ savePage: (p) => ({ ...sheet("p1", "☐ Pão\n☑ Leite"), ...p, updated: 2 }) });
    await c.abre({ times: ["07:00"] });
    for (const name of ["Adicionar link", "Copiar texto", "Versões desta folha", "Wi-Fi da visita", "Limpar marcados"]) {
      c._leaving = false;
      await click(c.janela, new RegExp(`^${name}`));
      assert.deepEqual([c._leaving, c._sheet, c._form.times, c.toasts], [true, "pagemenu", ["07:00"], []], name);
    }
    assert.match(text(c._renderLeave()), /Salvar as mudanças\?/);
    assert.deepEqual([c.outras, c._page("p1").text], [[], "☐ Pão\n☑ Leite"]);
    await click(c._renderLeave(), "Salvar");
    assert.deepEqual([c._page("p1").times, c._sheet, c.toasts], [["07:00"], null, ["Folha salva"]]);
    await c.abre();
    click(c.janela, /^Adicionar link/);
    click(c.janela, /^Wi-Fi da visita/);
    assert.deepEqual(c.outras, [["_openLinkSheet", "p1"], ["_openWifi", "p1"]]);
  });
});

describe("mudar a folha de bloco", () => {
  it("sem conexão, ela volta para a tela; mas quem já foi para outro bloco continua nele", async () => {
    let refuses;
    const c = new Notebook({ savePage: () => new Promise((ok, no) => (refuses = () => no(refused()))) });
    const moves = async (meanwhile) => {
      await c.abre({ block: "trab" });
      const goes = click(c.janela, "Salvar");
      assert.deepEqual(c._pad, { block: "casa", page: "p2" }, "a do lado aparece");
      meanwhile();
      await waits();
      refuses();
      await goes;
      assert.equal(c._page("p1").block, "casa");
      return c._pad;
    };
    assert.deepEqual(await moves(() => {}), { block: "casa", page: "p1" });
    const elsewhere = { block: "trab", page: "new" };
    assert.equal(await moves(() => (c._pad = elsewhere)), elsewhere);
  });
});

describe("o horário digitado sem o ✓", () => {
  // a janela com o Digitar o horário aberto e isto escrito nele
  const typed = (value) => {
    const sent = [];
    const api = { savePage: (p) => (sent.push(p), { ...sheet("p1", "x"), ...p, updated: 2 }), saveBlock: (b) => (sent.push(b), { ...CASA, ...b }) };
    const c = new (class extends EditBlock(Notebook) {
      _cursorNo() {}
      _loadPeople() {}
      _shelfCat() {}
      _cat() {}
      _roomsOn() {}
      _equipsOn() {}
      _dialogSaved() {}
      _onEvent() {}
    })(api);
    const types = () => {
      const view = c._timePicker(() => {}, "Horário");
      fire(view, "Hora", "change", { target: { value: "digitar" } });
      if (value) fire(c._timePicker(() => {}, "Horário"), "Horário", "input", { target: { value } });
    };
    return { c, sent, types };
  };

  it("o Salvar da folha e o do bloco o levam junto", async () => {
    const { c, sent, types } = typed("0710");
    await c.abre({ times: ["19:00"] });
    types();
    await c._savePageMenu();
    assert.deepEqual([sent.at(-1).times, c.toasts, c._sheet], [["07:10", "19:00"], ["Folha salva"], null]);
    c._openBlockSheet(CASA);
    assert.equal(c._tpTyping, "", "a janela abre sem o campo de digitar");
    types();
    await c._saveBlockSheet();
    assert.deepEqual([sent.at(-1).times, c._sheet], [["07:10"], null]);
  });

  it("o que não é um horário: o aviso, e a janela fica; o campo em branco não atrapalha", async () => {
    const { c, sent, types } = typed("99");
    await c.abre({ times: ["19:00"] });
    types();
    await c._savePageMenu();
    assert.deepEqual([sent, c.toasts, c._sheet], [[], ["Escreva o horário, como 07:10"], "pagemenu"]);
    const empty = typed("");
    await empty.c.abre({ times: ["19:00"] });
    empty.types();
    await empty.c._savePageMenu();
    assert.deepEqual(empty.sent.at(-1).times, ["19:00"]);
  });
});
