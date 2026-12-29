// A janela da foto e o cartão Opções › Procurar (frontend/src/components/photos.js), sem navegador: o que há na foto, o Corrigir, as folhas que
// faltam ler, tirar e desfazer. Uma casa inventada. O desenho e as medidas estão no photo_check.py.
import { render, text, click, controls, fire, hostOf } from "./_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { marcaDaFoto } from "../rootfs/app/helpers/links.js";

const { FotosMixin } = await import("../frontend/src/components/photos.js");
const { html } = await import("../frontend/vendor/lit-all.min.js");
const [A, B] = ["ab12cd3h", "ab12cd3v"];

class Casa extends hostOf(FotosMixin) {
  constructor(app = { fotos_ia: 1 }) {
    super();
    const p = (id, block, t, mais) => ({ id, block, text: t, times: [], created: 1, updated: 1, ...mais });
    this._data = {
      app,
      blocks: [{ id: "casa", name: "Casa" }, { id: "meu", name: "Meu", so: "u-ana" }],
      pages: [p("p1", "casa", `Luz ${marcaDaFoto(A)}`, { fotos: { [A]: "Quadro de luz" } }), p("p2", "casa", marcaDaFoto(B)), p("p3", "meu", marcaDaFoto("ab12cd3q"))],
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
  _showToast(t, acao) { this.avisos.push(t); this.acao = acao; }
  _secHead(ic, titulo) { return html`<h2>${titulo}</h2>`; }
  _switch(on, label, fn) { return html`<input type="checkbox" aria-label=${label} .checked=${on} @change=${fn} />`; }
  async _saveSettings({ app }) {
    this.pedidos.push(app);
    if (this.recusa) return false;
    this._data.app = { ...this._data.app, ...app };
    return true;
  }
}
const abre = (casa, id) => ((casa._foto = { id }), () => casa._renderFoto());

describe("a foto aberta", () => {
  it("mostra o que há nela; o Corrigir muda, e o Esc desiste só da correção", async () => {
    const c = new Casa();
    const v = abre(c, A);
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
    const c = new Casa();
    const v = abre(c, B);
    assert.ok(controls(v()).some((x) => x.text === "O que há na foto"));
    c._data.app = {};
    assert.equal(controls(v()).some((x) => x.text === "O que há na foto"), false);
    c.cheia = true;
    assert.equal(controls(v()).some((x) => x.text === "Tirar da folha"), false);
    c._foto = { id: B, falta: true };
    assert.match(text(v()), /não está mais guardada/);
  });

  it("o que não salvou diz por quê, e o texto fica no campo", async () => {
    const c = new Casa();
    c.api.descreveFoto = async () => { throw new Error("Esta folha foi apagada em outro aparelho"); };
    c._foto = { id: A, texto: "Portão" };
    await c._salvaDito();
    assert.deepEqual([c.avisos, c._foto.texto], [["Não consegui salvar: Esta folha foi apagada em outro aparelho"], "Portão"]);
  });
});

describe("Opções › Procurar", () => {
  it("a chave, quantas faltam (sem as do Só eu vejo) e o Ler as de antes", async () => {
    const c = new Casa({});
    const v = () => c._renderOpcoesProcurar();
    assert.equal(controls(v()).length, 1, "desligada, só a chave");
    fire(v(), "Procurar nas fotos", "change", { target: { checked: true } });
    assert.deepEqual(c.pedidos, [{ fotos_ia: true }]);
    assert.equal(c._fotosSemDito(), 1);
    await click(v(), "Ler a foto de antes");
    assert.deepEqual(c.pedidos.at(-1), { fotos_ia: "antes" });
    assert.match(text(v()), /Lendo as fotos: falta 1\./);
    c._data.pages.push({ id: "p4", block: "casa", text: marcaDaFoto("ab12cd4h") });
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
    const c = new Casa();
    c.recusa = true;
    await click(c._renderOpcoesProcurar(), "Ler a foto de antes");
    assert.doesNotMatch(text(c._renderOpcoesProcurar()), /Lendo as fotos/);
    assert.ok(controls(c._renderOpcoesProcurar()).some((x) => x.text === "Ler a foto de antes"));
  });
});

describe("tirar a foto da folha", () => {
  it("ela sai do texto, a janela fecha, e o Desfazer a traz de volta", async () => {
    const c = new Casa();
    const salvas = [];
    Object.assign(c, { _popEntry: async () => {}, _queueSave: (id) => salvas.push(id), _haptic() {}, _voltaTexto: (...a) => (c.voltou = a) });
    const antes = c._page("p1").text;
    await click(abre(c, A)(), "Tirar da folha");
    assert.equal(c._foto, null);
    assert.equal(c._page("p1").text.trim(), "Luz");
    assert.deepEqual([salvas, c.avisos, c.acao.label], [["p1"], ["Foto tirada da folha"], "Desfazer"]);
    c.acao.run();
    assert.deepEqual(c.voltou.slice(0, 2), ["p1", antes]);
  });

  it("a folha que saiu em outro aparelho: a janela só fecha", async () => {
    const c = new Casa();
    c._popEntry = async () => {};
    const v = abre(c, A);
    c._data = { ...c._data, pages: [] };
    await c._tiraFotoDaFolha();
    assert.deepEqual([c._foto, c.avisos, v().strings], [null, [], undefined]);
  });

  it("um toque na foto fecha; nos botões dela, não; as setas não mexem na folha de trás", async () => {
    const c = new Casa();
    c._popEntry = async () => {};
    const v = abre(c, A);
    let parou = 0;
    const ev = { stopPropagation: () => parou++ };
    fire(v(), "Foto", "keydown", { key: "ArrowLeft", ...ev });
    fire(v(), "Foto", "keydown", { key: "a", ...ev });
    assert.equal(parou, 1);
    click(v(), "Fechar", ev);
    assert.deepEqual([c._foto, parou], [null, 2]);
    abre(c, A);
    click(v(), "Foto");
    assert.equal(c._foto, null);
  });
});

describe("pôr fotos na folha", () => {
  const { URL: Endereco } = globalThis;
  const foto = (nome) => ({ url: `blob:${nome}`, blob: { nome } });
  const casa = () => {
    const c = new Casa();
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

  it("a da câmera entra onde está o cursor", () => {
    const c = casa();
    assert.deepEqual(c._tirarFotoDaFolha(), { folha: { block: "casa", page: "p1", pos: 3 } });
    assert.equal(c.fechou, true, "o teclado desce");
    c._inkReady = () => null;
    assert.equal(c._lugarDaFoto().pos, Infinity, "sem o cursor, no fim");
  });

  it("guarda, põe as marcas e diz o que não foi", async (t) => {
    t.mock.method(Endereco, "revokeObjectURL", () => {});
    const c = casa();
    await c._poeFotosNaFolha([foto("ab12cd31"), foto("ab12cd32")], { block: "casa", page: "p1", pos: Infinity });
    assert.match(c._page("p1").text, /ab12cd31[^]*ab12cd32/);
    assert.deepEqual([c.salvas, c.avisos], [["p1"], ["2 fotos na folha"]]);
    c._pad = { block: "casa", page: "new" };
    await c._poeFotosNaFolha([foto("ab12cd33"), foto("ruim"), foto("ab12cd34")], { block: "casa", page: "new", pos: 0 });
    assert.match(c._page(c._pad.page).text, /ab12cd33/, "a folha nova nasce com a foto");
    assert.equal(c.avisos.at(-1), "Não consegui guardar a foto: sem espaço");
    await c._poeFotosNaFolha([foto("ab12cd35")], { block: "casa", page: "sumiu", pos: 0 });
    assert.equal(c.avisos.at(-1), "A folha foi apagada enquanto a foto chegava.");
  });

  it("escolher do aparelho: várias de uma vez, e cancelar não deixa nada", async (t) => {
    t.mock.method(Endereco, "revokeObjectURL", () => {});
    t.mock.method(Endereco, "createObjectURL", () => "blob:x");
    const antes = [globalThis.document, globalThis.FileReader];
    const campo = { style: {}, on: {}, tirado: 0, addEventListener(k, f) { this.on[k] = f; }, remove() { this.tirado++; }, click() {} };
    globalThis.document = { createElement: () => campo, body: { appendChild() {} } };
    globalThis.FileReader = class { readAsDataURL() { this.result = "data:,x"; this.onload(); } };
    try {
      const c = casa();
      c._escolherFotoDaFolha();
      assert.equal(campo.multiple, true);
      campo.on.cancel();
      campo.files = [];
      await campo.on.change();
      assert.deepEqual([campo.tirado, c.avisos], [2, []]);
      campo.files = [{ nome: "ab12cd36", type: "image/png" }];
      await campo.on.change();
      assert.match(c._page("p1").text, /ab12cd36/);
      assert.deepEqual(c.avisos, ["Preparando a foto…", "Foto na folha"]);
    } finally {
      [globalThis.document, globalThis.FileReader] = antes;
    }
  });

  it("a foto na folha abre, e fechar devolve o foco", async () => {
    const c = casa();
    const v = () => c._fotoNaFolha(A, 4, true);
    let foco = 0;
    const alvo = { classList: { contains: () => false }, isConnected: true, focus: () => foco++ };
    const nela = { currentTarget: alvo, stopPropagation() {} };
    click(v(), "Abrir a foto", nela);
    await null;
    assert.equal(c._foto.id, A);
    c._popEntry = async (k) => c.pedidos.push(k);
    await c._fechaFoto();
    await c._fechaFoto();
    assert.deepEqual([c._foto, foco, c.pedidos], [null, 1, ["rvFoto"]]);
    c.cheia = true;
    c._abreFoto({ ...nela, currentTarget: { classList: { contains: () => true } } }, A);
    assert.equal(c._foto, null, "a que falta, na Tela cheia, não abre");
  });
});

describe("a Aparência", () => {
  it("a cor do dia e o tema", async () => {
    const { colorOfDay, themePicker } = await import("../frontend/src/shared/look.js");
    const cores = [{ id: "grafite" }, { id: "azul" }, { id: "verde" }];
    const dia = (d) => colorOfDay(cores, new Date(2026, 11, d)).id;
    assert.notEqual(dia(1), dia(2));
    assert.equal(dia(1), dia(3));
    let tema = "";
    const v = themePicker({ theme: "dark", onTheme: (t) => (tema = t), icon: () => "" });
    click(v, "Claro");
    assert.equal(tema, "light");
  });
});
