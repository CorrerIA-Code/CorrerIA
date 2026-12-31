// A Receita da internet na tela: a chave, o passo da Nova folha, a espera, o erro, e a foto que entra ao adicionar.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, controls, text } from "./_lit.mjs";

const { html } = await import("../frontend/vendor/lit-all.min.js");
const { sitePhoto, INTERNET_RECIPE, RecipeMixin } = await import("../frontend/src/screens/recipe.js");

const { NavigationMixin } = await import("../frontend/src/core/navigation.js");

class End { _createFromText(...a) { this.pedidos.push(["cria", ...a, this._form && this._form.foto]); } }
let looseItems;
function screen(o = {}) {
  const t = new (RecipeMixin(End))();
  return Object.assign(t, {
    avisos: [], pedidos: [], _opcoes: { receita_on: true }, _sheet: "new", _form: { step: "pick", target: "b1", images: [] }, _importToken: 0,
    _app: (k, d) => (k in t._opcoes ? t._opcoes[k] : d), _setForm: (f) => (t._form = { ...t._form, ...f }), _stepEnter: () => t.pedidos.push(["passo"]), _cursorNo: (q) => t.pedidos.push(["cursor", q]),
    _refuse: (c) => (t._missing = c), _haptic() {}, _showToast: (x) => t.avisos.push(x), _sheetHead: (n) => html`<h3>${n}</h3>`, _secHead: (ic, n) => html`<h2>${n}</h2>`, _saveSettings: (s) => t.pedidos.push(["opcoes", s]),
    _switch: (on, label, ev) => html`<button aria-label=${label} aria-checked=${String(on)} @click=${() => ev({ target: { checked: !on } })}></button>`,
    api: { receita: async (u) => (t.pedidos.push(["receita", u]), t.comes ? t.comes() : { texto: "Bolo\n\n**Ingredientes**\n- ovo", foto: null, passos: 1 }), mandaFoto: async () => { if (t.semFoto) throw new Error("grande"); return { id: "foto000001" }; } },
    ...o,
  });
}
const PHOTO = { mime: "image/png", data: Buffer.from("png").toString("base64") };
beforeEach(() => {
  looseItems = [];
  URL.createObjectURL = () => "blob:x";
  URL.revokeObjectURL = (u) => looseItems.push(u);
  globalThis.createImageBitmap = async () => ({ width: 3200, height: 1600, close() {} });
  globalThis.FileReader = class { readAsDataURL() { this.result = "data:;base64,AAAA"; queueMicrotask(() => this.onload()); } };
  globalThis.document = { createElement: () => ({ getContext: () => ({ drawImage() {} }), toBlob(ok) { ok(new Blob(["jpg"], { type: "image/jpeg" })); } }) };
});

describe("a chave", () => {
  it("desligada de início, em Opções › Nova folha", () => {
    const t = screen({ _opcoes: {} });
    assert.equal(t._hasRecipe(), false);
    assert.match(text(t._renderNewOptions()), /^Nova folha Receita da internet Cole o link, e a folha sai com a foto/);
    click(t._renderNewOptions(), INTERNET_RECIPE);
    t._opcoes.receita_on = true;
    click(t._renderNewOptions(), INTERNET_RECIPE);
    assert.deepEqual(t.pedidos, [["opcoes", { app: { receita_on: true } }], ["opcoes", { app: { receita_on: null } }]]);
  });
});

describe("o passo", () => {
  it("abre com o cursor no link; vazio, pede o link", async () => {
    const t = screen();
    t._openRecipe();
    assert.deepEqual([t._form.step, t.pedidos.map((p) => p[0]).join()], ["receita", "passo,cursor"]);
    click(t._renderRecipeStep(() => {}), "Buscar");
    assert.equal(t._missing, "url");
    assert.match(text(t._renderRecipeStep(() => {})), /Cole o link da receita\./);
    const field = controls(t._renderRecipeStep(() => {})).find((c) => c.tag === "textarea");
    field.on.input({ target: { value: "a.exemplo/bolo" } });
    assert.equal(t._form.url, "a.exemplo/bolo");
    let hasStopped = 0;
    const enter = { key: "Enter", preventDefault: () => (hasStopped += 1) };
    await controls(t._renderRecipeStep(() => {})).find((c) => c.tag === "textarea").on.keydown(enter);
    await controls(t._renderRecipeStep(() => {})).find((c) => c.tag === "textarea").on.keydown({ key: "a" });
    assert.equal(hasStopped, 1);
    assert.deepEqual(t.pedidos.at(-1), ["receita", "a.exemplo/bolo"]);
  });
  it("o Colar traz o link; sem poder ler, diz como", async () => {
    const t = screen();
    Object.defineProperty(globalThis, "navigator", { configurable: true, value: { clipboard: { readText: async () => " https://a.exemplo/bolo\n" } } });
    await t._pastesRecipe();
    assert.equal(t._form.url, "https://a.exemplo/bolo");
    navigator.clipboard.readText = async () => "";
    await t._pastesRecipe();
    assert.deepEqual(t.avisos, ["Toque e segure no campo para colar"]);
    click(t._renderRecipeStep(() => {}), "Colar");
  });
});

describe("a busca", () => {
  it("chega à Revisar folha com o texto, a foto e o que faltou", async () => {
    const t = screen();
    t._form.url = " a.exemplo/bolo ";
    t.comes = () => (assert.equal(t._form.step, "loading"), { texto: "Bolo", foto: PHOTO, passos: 0, provider: "IA da casa" });
    await t._searchRecipe();
    assert.deepEqual([t._form.step, t._form.receita, t._form.result, t._form.provider, t._form.foto.url, t._form.foto.blob.type], ["review", true, "Bolo", "IA da casa", "blob:x", "image/jpeg"]);
    assert.match(t._form.note, /não trouxe o modo de preparo/);
    delete t.comes;
    await t._searchRecipe();
    assert.deepEqual([t._form.note, t._form.foto, t._form.provider], [null, null, null]);
  });
  it("o erro volta ao campo, com o link; cancelada, nada muda", async () => {
    const t = screen();
    t._form.url = "a.exemplo";
    t.comes = () => { throw new Error("Este site não deixa."); };
    await t._searchRecipe();
    assert.deepEqual([t._form.step, t._form.url, t._form.error], ["receita", "a.exemplo", "Este site não deixa."]);
    assert.match(text(t._renderRecipeStep(() => {})), /Este site não deixa\./);
    t.comes = () => { throw new Error(""); };
    await t._searchRecipe();
    assert.match(t._form.error, /Tente de novo/);
    for (const comes of [() => ({ texto: "Bolo", foto: PHOTO, passos: 1 }), () => ({ texto: "Bolo", foto: null, passos: 1 }), () => { throw new Error("x"); }]) {
      t.comes = () => { t._importToken = 0; return comes(); };
      await t._searchRecipe();
      assert.equal(t._form.step, "loading");
    }
    assert.deepEqual(looseItems, ["blob:x"], "a foto que não serviu é solta");
  });
  it("a foto que o aparelho não abre fica de fora", async () => {
    assert.equal(await sitePhoto(null), null);
    assert.equal(await sitePhoto({ mime: "image/png", data: "%" }), null);
    globalThis.createImageBitmap = async () => { throw new Error("avif"); };
    assert.equal(await sitePhoto({ ...PHOTO, mime: "image/avif" }), null);
  });
});

describe("adicionar", () => {
  const with_ = (o) => screen({ _form: { step: "review", target: "b1", foto: { url: "blob:x", blob: new Blob(["j"]) } }, ...o });
  it("a foto vai para o servidor e a marca entra embaixo do nome", async () => {
    const t = with_();
    await t._createsWithPhoto("Bolo\nRende 8 porções ", true);
    assert.deepEqual(t.pedidos, [["cria", "Bolo\n[Foto foto000001]\nRende 8 porções", true, null]]);
    assert.deepEqual([looseItems, t.avisos, t._form.busy], [["blob:x"], [], false]);
  });
  it("sem a foto, a folha vai assim mesmo e o aviso diz; dois toques, uma folha; fechada no meio, nenhuma", async () => {
    const t = with_({ semFoto: true });
    await Promise.all([t._createsWithPhoto("Bolo", false), t._createsWithPhoto("Bolo", false)]);
    assert.deepEqual(t.pedidos, [["cria", "Bolo", false, null]]);
    assert.deepEqual(t.avisos, ["A folha foi criada, mas a foto não foi guardada."]);
    const f = with_();
    const goes = f._createsWithPhoto("Bolo", false);
    f._sheet = null;
    await goes;
    assert.deepEqual(f.pedidos, []);
  });
  it("fechar e Salvar enquanto a foto sobe: a folha sai uma vez, com a foto; e voltar para as opções não deixa o Adicionar preso", async () => {
    const saves = NavigationMixin(class {}).prototype._saveNew;
    const t = with_();
    t._newText = () => "Bolo";
    const goes = t._createsWithPhoto("Bolo", false);
    saves.call(t);
    await goes;
    assert.deepEqual(t.pedidos, [["cria", "Bolo\n[Foto foto000001]", false, null]]);
  });
});
