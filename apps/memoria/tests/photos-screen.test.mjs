// A janela da foto e o cartão Opções › Procurar (frontend/src/components/photos.js), sem navegador: o que há na foto, o Corrigir, as folhas que
// faltam ler, tirar e desfazer. Uma casa inventada. O desenho e as medidas estão no photo_check.py.
import { render, text, click, controls, fire, hostOf } from "./_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { photoMark, photosOf } from "../rootfs/app/helpers/links.js";

const { PhotosMixin } = await import("../frontend/src/components/photos.js");
const { SaveMixin } = await import("../frontend/src/core/save.js");
const { html } = await import("../frontend/vendor/lit-all.min.js");
const [A, B] = ["ab12cd3h", "ab12cd3v"];

class Home extends hostOf(PhotosMixin) {
  constructor(app = { fotos_ia: 1 }) {
    super();
    const p = (id, block, t, more) => ({ id, block, text: t, times: [], created: 1, updated: 1, ...more });
    this._data = {
      app,
      blocks: [{ id: "casa", name: "Casa" }, { id: "meu", name: "Meu", so: "u-ana" }],
      pages: [p("p1", "casa", `Luz ${photoMark(A)}`, { fotos: { [A]: "Quadro de luz" } }), p("p2", "casa", photoMark(B)), p("p3", "meu", photoMark("ab12cd3q"))],
    };
    this._pad = { block: "casa", page: "p1" };
    this.ia = { ready: true, images: true };
    this.avisos = [];
    this.pedidos = [];
    this.focos = 0;
    this.renderRoot = { querySelector: () => ({ focus: () => this.focos++ }) };
    this.updateComplete = Promise.resolve();
    this.api = { fotoUrl: (id) => `foto/${id}`, descreveFoto: async (...a) => (this.pedidos.push(a), { fotos: { [a[1]]: a[2] } }) };
  }
  requestUpdate() {}
  _page(id) { return this._data.pages.find((p) => p.id === id); }
  _putPage(p) { this._data = { ...this._data, pages: this._data.pages.map((x) => (x.id === p.id ? p : x)) }; }
  _app(k, d) { return this._data.app[k] ?? d; }
  _aiOn() { return !this._app("ai_off", false); }
  _aiEff() { return this.ia; }
  _fullOn() { return !!this.cheia; }
  _showToast(t, action) { this.avisos.push(t); this.acao = action; }
  _secHead(ic, title) { return html`<h2>${title}</h2>`; }
  _switch(on, label, fn) { return html`<input type="checkbox" aria-label=${label} .checked=${on} @change=${fn} />`; }
  async _saveSettings({ app }) {
    this.pedidos.push(app);
    if (this.recusa) return false;
    this._data.app = { ...this._data.app, ...app };
    return true;
  }
}
const opens = (home, id) => ((home._foto = { id }), () => home._renderPhoto());

describe("a foto aberta", () => {
  it("mostra o que há nela; o Corrigir muda, e o Esc desiste só da correção", async () => {
    const c = new Home();
    const v = opens(c, A);
    assert.match(text(v()), /Quadro de luz/);
    click(v(), "Corrigir");
    await null;
    assert.equal(c.focos, 1);
    assert.equal(controls(v()).some((x) => x.text === "Tirar da folha"), false, "escrevendo, só Cancelar e Salvar");
    fire(v(), "O que há na foto", "input", { target: { value: "Portão novo" } });
    fire(v(), "Foto", "keydown", { key: "Escape", stopPropagation() {} });
    assert.equal(c._foto.texto, null);
    click(v(), "Corrigir");
    fire(v(), "O que há na foto", "input", { target: { value: "Portão novo" } });
    await click(v(), "Salvar");
    assert.deepEqual([c.pedidos, c._page("p1").fotos, c.avisos], [[["p1", A, "Portão novo"]], { [A]: "Portão novo" }, ["Salvo"]]);
    assert.match(text(v()), /Portão novo/);
    click(v(), "Corrigir");
    click(v(), "Cancelar");
    assert.equal(c._foto.texto, null);
  });

  it("sem descrição, o convite para escrever só com a chave ligada; na Tela cheia, só a foto", () => {
    const c = new Home();
    const v = opens(c, B);
    assert.ok(controls(v()).some((x) => x.text === "O que há na foto"));
    c._data.app = {};
    assert.equal(controls(v()).some((x) => x.text === "O que há na foto"), false);
    c.cheia = true;
    assert.equal(controls(v()).some((x) => x.text === "Tirar da folha"), false);
    c._foto = { id: B, falta: true };
    assert.match(text(v()), /não está mais guardada/);
  });

  it("o que não salvou diz por quê, e o texto fica no campo", async () => {
    const c = new Home();
    c.api.descreveFoto = async () => { throw new Error("Esta folha foi apagada em outro aparelho"); };
    c._foto = { id: A, texto: "Portão" };
    await c._saveSaid();
    assert.deepEqual([c.avisos, c._foto.texto], [["Não consegui salvar: Esta folha foi apagada em outro aparelho"], "Portão"]);
  });
});

describe("Opções › Procurar", () => {
  it("a chave, quantas faltam (sem as do Só eu vejo) e o Ler as de antes", async () => {
    const c = new Home({});
    const v = () => c._renderSearchOptions();
    assert.equal(controls(v()).length, 1, "desligada, só a chave");
    fire(v(), "Procurar nas fotos", "change", { target: { checked: true } });
    assert.deepEqual(c.pedidos, [{ fotos_ia: true }]);
    assert.equal(c._photosWithoutWords(), 1);
    await click(v(), "Ler a foto de antes");
    assert.deepEqual(c.pedidos.at(-1), { fotos_ia: "antes" });
    assert.match(text(v()), /Lendo as fotos: falta 1\./);
    c._data.pages.push({ id: "p4", block: "casa", text: photoMark("ab12cd4h") });
    assert.match(text(v()), /faltam 2\./);
    c._lendoFotos = false;
    assert.ok(controls(v()).some((x) => x.text === "Ler as 2 fotos de antes"));
    c.ia = { ready: true, images: false, reason: "Ollama não lê fotos." };
    assert.match(text(v()), /Ollama não lê fotos\./);
    assert.equal(controls(v()).length, 1);
    fire(v(), "Procurar nas fotos", "change", { target: { checked: false } });
    assert.deepEqual(c.pedidos.at(-1), { fotos_ia: null });
    c._data.app.ai_off = true;
    assert.equal(render(v()).html, "", "sem a IA, o cartão não aparece");
  });
});

describe("Ler as de antes que não foi guardado", () => {
  it("o botão volta: nada está sendo lido", async () => {
    const c = new Home();
    c.recusa = true;
    await click(c._renderSearchOptions(), "Ler a foto de antes");
    assert.doesNotMatch(text(c._renderSearchOptions()), /Lendo as fotos/);
    assert.ok(controls(c._renderSearchOptions()).some((x) => x.text === "Ler a foto de antes"));
  });
});

describe("tirar a foto da folha", () => {
  it("ela sai do texto, a janela fecha, e o Desfazer a traz de volta", async () => {
    const c = new Home();
    const saved = [];
    Object.assign(c, { _popEntry: async () => {}, _queueSave: (id) => saved.push(id), _haptic() {}, _restoreText: (...a) => (c.voltou = a) });
    const before = c._page("p1").text;
    await click(opens(c, A)(), "Tirar da folha");
    assert.equal(c._foto, null);
    assert.equal(c._page("p1").text.trim(), "Luz");
    assert.deepEqual([saved, c.avisos, c.acao.label], [["p1"], ["Foto tirada da folha"], "Desfazer"]);
    c.acao.run();
    assert.deepEqual(c.voltou.slice(0, 2), ["p1", before]);
  });

  it("a folha que saiu em outro aparelho: a janela só fecha", async () => {
    const c = new Home();
    c._popEntry = async () => {};
    const v = opens(c, A);
    c._data = { ...c._data, pages: [] };
    await c._removeSheetPhoto();
    assert.deepEqual([c._foto, c.avisos, v().strings], [null, [], undefined]);
  });

  it("um toque na foto fecha; nos botões dela, não; as setas não mexem na folha de trás", async () => {
    const c = new Home();
    c._popEntry = async () => {};
    const v = opens(c, A);
    let hasStopped = 0;
    const ev = { stopPropagation: () => hasStopped++ };
    fire(v(), "Foto", "keydown", { key: "ArrowLeft", ...ev });
    fire(v(), "Foto", "keydown", { key: "a", ...ev });
    assert.equal(hasStopped, 1);
    click(v(), "Fechar", ev);
    assert.deepEqual([c._foto, hasStopped], [null, 2]);
    opens(c, A);
    click(v(), "Foto");
    assert.equal(c._foto, null);
  });
});

describe("pôr fotos na folha", () => {
  const { URL: Address } = globalThis;
  const photo = (name) => ({ url: `blob:${name}`, blob: { nome: name } });
  const home = () => {
    const c = new Home();
    c.salvas = [];
    c._pad = { block: "casa", page: "p1" };
    c._inkReady = () => ({ selectionStart: 3 });
    c._absOf = (ta, n) => n;
    c._inkDone = () => (c.fechou = true);
    c._isHaAndroid = () => false;
    c._block = (id) => c._data.blocks.find((b) => b.id === id);
    c._queueSave = (id) => c.salvas.push(id);
    c._haptic = () => {};
    c._openCamera = (o) => o;
    c._putPage = (p) => { c._data = { ...c._data, pages: [...c._data.pages.filter((x) => x.id !== p.id), p] }; };
    c.api.mandaFoto = async (b) => { if (b.nome === "ruim") throw new Error("sem espaço"); return { id: b.nome }; };
    return c;
  };

  /** O Escolher foto com estes arquivos: o campo do navegador, pronto para o change. */
  const choose = (t, c, names) => {
    const before = [globalThis.document, globalThis.FileReader];
    t.after(() => ([globalThis.document, globalThis.FileReader] = before));
    t.mock.method(Address, "createObjectURL", () => "blob:x");
    const field = { style: {}, on: {}, addEventListener(k, f) { this.on[k] = f; }, remove() {}, click() {} };
    globalThis.document = { createElement: () => field, body: { appendChild() {} } };
    globalThis.FileReader = class { readAsDataURL() { this.result = "data:,x"; this.onload(); } };
    field.files = names.map((nome) => ({ nome, type: "image/png" }));
    c._chooseSheetPhoto();
    return field;
  };

  it("a da câmera entra onde está o cursor", () => {
    const c = home();
    assert.deepEqual(c._deleteSheetPhoto(), { folha: { block: "casa", page: "p1", pos: 3 } });
    assert.equal(c.fechou, true, "o teclado desce");
    c._inkReady = () => null;
    assert.equal(c._photoPlace().pos, Infinity, "sem o cursor, no fim");
  });

  it("guarda, põe as marcas e diz o que não foi", async (t) => {
    t.mock.method(Address, "revokeObjectURL", () => {});
    const c = home();
    await c._putPhotosOnSheet([photo("ab12cd31"), photo("ab12cd32")], { block: "casa", page: "p1", pos: Infinity });
    assert.match(c._page("p1").text, /ab12cd31[^]*ab12cd32/);
    assert.deepEqual([c.salvas, c.avisos], [["p1"], ["2 fotos na folha"]]);
    c._pad = { block: "casa", page: "new" };
    await c._putPhotosOnSheet([photo("ab12cd33"), photo("ruim"), photo("ab12cd34")], { block: "casa", page: "new", pos: 0 });
    assert.match(c._page(c._pad.page).text, /ab12cd33/, "a folha nova nasce com a foto");
    assert.equal(c.avisos.at(-1), "Não consegui guardar a foto: sem espaço");
    await c._putPhotosOnSheet([photo("ab12cd35")], { block: "casa", page: "sumiu", pos: 0 });
    assert.equal(c.avisos.at(-1), "A folha foi apagada enquanto a foto chegava.");
  });

  it("mais de 6 de uma vez: todas na mesma folha, na ordem em que foram escolhidas, também numa folha nova", async (t) => {
    t.mock.method(Address, "revokeObjectURL", () => {});
    const names = Array.from({ length: 14 }, (_, i) => `ab12c${String(i).padStart(2, "0")}h`);
    for (const page of ["p1", "new"]) {
      const c = home();
      c._pad = { block: "casa", page };
      const before = c._data.pages.length;
      const field = choose(t, c, names);
      await field.on.change();
      const text_ = c._page(c._pad.page).text;
      assert.deepEqual(photosOf(text_).filter((id) => names.includes(id)), names, page);
      assert.deepEqual([c._data.pages.length - before, c.avisos.at(-1)], [page === "new" ? 1 : 0, "14 fotos na folha"], page);
    }
  });

  it("quem escreve a legenda na folha nova enquanto a foto chega: a foto entra nessa folha, e não em outra", async (t) => {
    t.mock.method(Address, "revokeObjectURL", () => {});
    const c = home();
    c._pad = { block: "casa", page: "new" };
    c._inkReady = () => ({ selectionStart: 0 });
    let arrives;
    c.api.mandaFoto = () => new Promise((ok) => (arrives = () => ok({ id: "ab12cd3h" })));
    const place = c._deleteSheetPhoto().folha;
    const goes = c._putPhotosOnSheet([photo("ab12cd3h")], place);
    SaveMixin(class {}).prototype._onInkText.call(c, "Quadro de luz novo");
    const id = c._pad.page;
    arrives();
    await goes;
    assert.equal(c._page(id).text, `Quadro de luz novo\n${photoMark("ab12cd3h")}`);
    assert.deepEqual([c._pad.page, c._data.pages.length], [id, 4]);
  });

  it("escolher do aparelho: várias de uma vez, e cancelar não deixa nada", async (t) => {
    t.mock.method(Address, "revokeObjectURL", () => {});
    t.mock.method(Address, "createObjectURL", () => "blob:x");
    const before = [globalThis.document, globalThis.FileReader];
    const field = { style: {}, on: {}, tirado: 0, addEventListener(k, f) { this.on[k] = f; }, remove() { this.tirado++; }, click() {} };
    globalThis.document = { createElement: () => field, body: { appendChild() {} } };
    globalThis.FileReader = class { readAsDataURL() { this.result = "data:,x"; this.onload(); } };
    try {
      const c = home();
      c._chooseSheetPhoto();
      assert.equal(field.multiple, true);
      field.on.cancel();
      field.files = [];
      await field.on.change();
      assert.deepEqual([field.tirado, c.avisos], [2, []]);
      field.files = [{ nome: "ab12cd36", type: "image/png" }];
      await field.on.change();
      assert.match(c._page("p1").text, /ab12cd36/);
      assert.deepEqual(c.avisos, ["Preparando a foto…", "Foto na folha"]);
    } finally {
      [globalThis.document, globalThis.FileReader] = before;
    }
  });

  it("a foto na folha abre, e fechar devolve o foco", async () => {
    const c = home();
    const v = () => c._photoInSheet(A, 4, true);
    let focus = 0;
    const target = { classList: { contains: () => false }, isConnected: true, focus: () => focus++ };
    const inItF = { currentTarget: target, stopPropagation() {} };
    click(v(), "Abrir a foto", inItF);
    await null;
    assert.equal(c._foto.id, A);
    c._popEntry = async (k) => c.pedidos.push(k);
    await c._closesPhoto();
    await c._closesPhoto();
    assert.deepEqual([c._foto, focus, c.pedidos], [null, 1, ["rvFoto"]]);
    c.cheia = true;
    c._opensPhoto({ ...inItF, currentTarget: { classList: { contains: () => true } } }, A);
    assert.equal(c._foto, null, "a que falta, na Tela cheia, não abre");
  });
});

describe("a Aparência", () => {
  it("a cor do dia e o tema", async () => {
    const { colorOfDay, themePicker } = await import("../frontend/src/shared/look.js");
    const colors = [{ id: "grafite" }, { id: "azul" }, { id: "verde" }];
    const day = (d) => colorOfDay(colors, new Date(2026, 11, d)).id;
    assert.notEqual(day(1), day(2));
    assert.equal(day(1), day(3));
    let themeName = "";
    const v = themePicker({ theme: "dark", onTheme: (t) => (themeName = t), icon: () => "" });
    click(v, "Claro");
    assert.equal(themeName, "light");
  });
});
