// A Receita da internet na tela: a chave, o passo da Nova folha, a espera, o erro, e a foto que entra ao adicionar.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, controls, text } from "./_lit.mjs";

const { html } = await import("../frontend/vendor/lit-all.min.js");
const { fotoDoSite, RECEITA_DA_INTERNET, ReceitaMixin } = await import("../frontend/src/screens/receita.js");

class Fim { _createFromText(...a) { this.pedidos.push(["cria", ...a, this._form && this._form.foto]); } }
let soltas;
function tela(o = {}) {
  const t = new (ReceitaMixin(Fim))();
  return Object.assign(t, {
    avisos: [], pedidos: [], _opcoes: { receita_on: true }, _sheet: "new", _form: { step: "pick", target: "b1", images: [] }, _importToken: 0,
    _app: (k, d) => (k in t._opcoes ? t._opcoes[k] : d), _setForm: (f) => (t._form = { ...t._form, ...f }), _passoEntra: () => t.pedidos.push(["passo"]), _cursorNo: (q) => t.pedidos.push(["cursor", q]),
    _recusar: (c) => (t._falta = c), _haptic() {}, _showToast: (x) => t.avisos.push(x), _sheetHead: (n) => html`<h3>${n}</h3>`, _secHead: (ic, n) => html`<h2>${n}</h2>`, _saveSettings: (s) => t.pedidos.push(["opcoes", s]),
    _switch: (on, rotulo, ev) => html`<button aria-label=${rotulo} aria-checked=${String(on)} @click=${() => ev({ target: { checked: !on } })}></button>`,
    api: { receita: async (u) => (t.pedidos.push(["receita", u]), t.vem ? t.vem() : { texto: "Bolo\n\n**Ingredientes**\n- ovo", foto: null, passos: 1 }), mandaFoto: async () => { if (t.semFoto) throw new Error("grande"); return { id: "foto000001" }; } },
    ...o,
  });
}
const FOTO = { mime: "image/png", data: Buffer.from("png").toString("base64") };
beforeEach(() => {
  soltas = [];
  URL.createObjectURL = () => "blob:x";
  URL.revokeObjectURL = (u) => soltas.push(u);
  globalThis.createImageBitmap = async () => ({ width: 3200, height: 1600, close() {} });
  globalThis.FileReader = class { readAsDataURL() { this.result = "data:;base64,AAAA"; queueMicrotask(() => this.onload()); } };
  globalThis.document = { createElement: () => ({ getContext: () => ({ drawImage() {} }), toBlob(ok) { ok(new Blob(["jpg"], { type: "image/jpeg" })); } }) };
});

describe("a chave", () => {
  it("desligada de início, em Opções › Nova folha", () => {
    const t = tela({ _opcoes: {} });
    assert.equal(t._temReceita(), false);
    assert.match(text(t._renderOpcoesNova()), /^Nova folha Receita da internet Cole o link, e a folha sai com a foto/);
    click(t._renderOpcoesNova(), RECEITA_DA_INTERNET);
    t._opcoes.receita_on = true;
    click(t._renderOpcoesNova(), RECEITA_DA_INTERNET);
    assert.deepEqual(t.pedidos, [["opcoes", { app: { receita_on: true } }], ["opcoes", { app: { receita_on: null } }]]);
  });
});

describe("o passo", () => {
  it("abre com o cursor no link; vazio, pede o link", async () => {
    const t = tela();
    t._abreReceita();
    assert.deepEqual([t._form.step, t.pedidos.map((p) => p[0]).join()], ["receita", "passo,cursor"]);
    click(t._renderPassoReceita(() => {}), "Buscar");
    assert.equal(t._falta, "url");
    assert.match(text(t._renderPassoReceita(() => {})), /Cole o link da receita\./);
    const campo = controls(t._renderPassoReceita(() => {})).find((c) => c.tag === "textarea");
    campo.on.input({ target: { value: "a.exemplo/bolo" } });
    assert.equal(t._form.url, "a.exemplo/bolo");
    let parou = 0;
    const enter = { key: "Enter", preventDefault: () => (parou += 1) };
    await controls(t._renderPassoReceita(() => {})).find((c) => c.tag === "textarea").on.keydown(enter);
    await controls(t._renderPassoReceita(() => {})).find((c) => c.tag === "textarea").on.keydown({ key: "a" });
    assert.equal(parou, 1);
    assert.deepEqual(t.pedidos.at(-1), ["receita", "a.exemplo/bolo"]);
  });
  it("o Colar traz o link; sem poder ler, diz como", async () => {
    const t = tela();
    Object.defineProperty(globalThis, "navigator", { configurable: true, value: { clipboard: { readText: async () => " https://a.exemplo/bolo\n" } } });
    await t._colaReceita();
    assert.equal(t._form.url, "https://a.exemplo/bolo");
    navigator.clipboard.readText = async () => "";
    await t._colaReceita();
    assert.deepEqual(t.avisos, ["Toque e segure no campo para colar"]);
    click(t._renderPassoReceita(() => {}), "Colar");
  });
});

describe("a busca", () => {
  it("chega à Revisar folha com o texto, a foto e o que faltou", async () => {
    const t = tela();
    t._form.url = " a.exemplo/bolo ";
    t.vem = () => (assert.equal(t._form.step, "loading"), { texto: "Bolo", foto: FOTO, passos: 0, provider: "IA da casa" });
    await t._buscaReceita();
    assert.deepEqual([t._form.step, t._form.receita, t._form.result, t._form.provider, t._form.foto.url, t._form.foto.blob.type], ["review", true, "Bolo", "IA da casa", "blob:x", "image/jpeg"]);
    assert.match(t._form.note, /não trouxe o modo de preparo/);
    delete t.vem;
    await t._buscaReceita();
    assert.deepEqual([t._form.note, t._form.foto, t._form.provider], [null, null, null]);
  });
  it("o erro volta ao campo, com o link; cancelada, nada muda", async () => {
    const t = tela();
    t._form.url = "a.exemplo";
    t.vem = () => { throw new Error("Este site não deixa."); };
    await t._buscaReceita();
    assert.deepEqual([t._form.step, t._form.url, t._form.error], ["receita", "a.exemplo", "Este site não deixa."]);
    assert.match(text(t._renderPassoReceita(() => {})), /Este site não deixa\./);
    t.vem = () => { throw new Error(""); };
    await t._buscaReceita();
    assert.match(t._form.error, /Tente de novo/);
    for (const vem of [() => ({ texto: "Bolo", foto: FOTO, passos: 1 }), () => ({ texto: "Bolo", foto: null, passos: 1 }), () => { throw new Error("x"); }]) {
      t.vem = () => { t._importToken = 0; return vem(); };
      await t._buscaReceita();
      assert.equal(t._form.step, "loading");
    }
    assert.deepEqual(soltas, ["blob:x"], "a foto que não serviu é solta");
  });
  it("a foto que o aparelho não abre fica de fora", async () => {
    assert.equal(await fotoDoSite(null), null);
    assert.equal(await fotoDoSite({ mime: "image/png", data: "%" }), null);
    globalThis.createImageBitmap = async () => { throw new Error("avif"); };
    assert.equal(await fotoDoSite({ ...FOTO, mime: "image/avif" }), null);
  });
});

describe("adicionar", () => {
  const com = (o) => tela({ _form: { step: "review", target: "b1", foto: { url: "blob:x", blob: new Blob(["j"]) } }, ...o });
  it("a foto vai para o servidor e a marca entra embaixo do nome", async () => {
    const t = com();
    await t._criaComFoto("Bolo\nRende 8 porções ", true);
    assert.deepEqual(t.pedidos, [["cria", "Bolo\n[Foto foto000001]\nRende 8 porções", true, null]]);
    assert.deepEqual([soltas, t.avisos, t._form.busy], [["blob:x"], [], false]);
  });
  it("sem a foto, a folha vai assim mesmo e o aviso diz; dois toques, uma folha; fechada no meio, nenhuma", async () => {
    const t = com({ semFoto: true });
    await Promise.all([t._criaComFoto("Bolo", false), t._criaComFoto("Bolo", false)]);
    assert.deepEqual(t.pedidos, [["cria", "Bolo", false, null]]);
    assert.deepEqual(t.avisos, ["A folha foi criada, mas a foto não foi guardada."]);
    const f = com();
    const vai = f._criaComFoto("Bolo", false);
    f._sheet = null;
    await vai;
    assert.deepEqual(f.pedidos, []);
  });
});
