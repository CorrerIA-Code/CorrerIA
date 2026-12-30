// frontend/src/components/photos.js, as fotos na tarefa: os botões Tirar foto e Escolher fotos do campo (e da linha da Nova tarefa),
// as que estão sendo enviadas, o servidor que responde sem as fotos ou recusa sem motivo, o seletor sem nada escolhido e
// a câmera sem fotos (fora o frontend-photos.test.mjs).
import "./_lit.mjs";
import { describe, it, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { text, click, render, fakeHass, hostOf } from "./_lit.mjs";
import { PhotosMixin, MAX_PHOTOS } from "../frontend/src/components/photos.js";

const A = "0123456789abcdef.jpg";
const Panel = hostOf(PhotosMixin);
const dashboard = (answers = {}) => {
  const p = new Panel(fakeHass(answers));
  p._photos = {};
  p.hass.resolvia = { photoUrl: (f) => `api/photo/${f}` };
  p._form = {};
  return p;
};

describe("fotos: os botões do campo", () => {
  it("Tirar foto abre a câmera do app; sem ela, o seletor com a câmera; Escolher arquivo, o seletor (no campo e na linha da Nova tarefa)", () => {
    for (const inline of [false, true]) {
      const p = dashboard();
      const done = [];
      p._camOk = () => true;
      p._openCamera = (o) => done.push(["camera", o]);
      p._taskPhotoInput = (cam) => done.push(["seletor", !!cam]);
      const v = p._renderPhotosField({ photos: [] }, { inline });
      click(v, "Tirar foto");
      click(v, "Escolher arquivo");
      p._camOk = () => false;
      click(v, "Tirar foto");
      assert.deepEqual(done, [["camera", { fotos: true }], ["seletor", false], ["seletor", true]], inline ? "na linha" : "no campo");
    }
  });

  it("as que estão sendo enviadas aparecem girando e contam no limite de 6", () => {
    const p = dashboard();
    const v = p._renderPhotosField({ photos: [A], photosBusy: 5 });
    assert.equal((render(v).html.match(/aria-label="Enviando"/g) || []).length, 5);
    assert.match(render(v).html, /class="pick" disabled/, "cheio: os botões param");
    assert.match(text(p._renderPhotosField({ photos: [A] })), /^Anexos \(1\) Tirar foto Escolher arquivo/);
    assert.match(text(p._renderPhotosField({ photos: [] })), /^Anexos Tirar foto/);
  });

  it("a tarefa com um anexo diz 1 anexo", () => {
    const p = dashboard();
    p._photos = { "todo.casa": { "regar as plantas": [A] } };
    assert.match(render(p._renderPhotoTag("todo.casa", { summary: "Regar as plantas" })).html, /title="1 anexo"/);
  });
});

describe("fotos: o servidor", () => {
  it("responde sem as fotos: nenhuma; fora do app, nada é pedido", async () => {
    const p = dashboard({ "resolvia/photos/get": {}, "resolvia/photos/set": {} });
    p._photos = undefined;
    await p._loadPhotos();
    assert.deepEqual(p._photos, {});
    await p._setTaskPhotos("todo.casa", "Regar", [A]);
    assert.deepEqual(p._photos, {});
    const outside = dashboard();
    outside.hass.resolvia = undefined;
    await outside._setTaskPhotos("todo.casa", "Regar", [A]);
    assert.deepEqual(outside.hass.calls, []);
  });

  it("a leitura que falha sem nada lido antes: nenhuma; a gravação recusada sem motivo: o aviso de sempre", async () => {
    const p = dashboard({ "resolvia/photos/get": new Error("caiu"), "resolvia/photos/set": new Error("") });
    p._photos = undefined;
    await p._loadPhotos();
    assert.deepEqual(p._photos, {});
    await p._setTaskPhotos("todo.casa", "Regar", [A]);
    assert.deepEqual(p.toasts, ["Não consegui guardar os anexos. Tente de novo."]);
  });
});

describe("fotos: escolher e mandar", () => {
  const stale = {};
  beforeEach(() => Object.assign(stale, { Image: globalThis.Image, document: globalThis.document, create: URL.createObjectURL, revoke: URL.revokeObjectURL, fetch: globalThis.fetch }));
  afterEach(() => {
    globalThis.Image = stale.Image;
    globalThis.document = stale.document;
    URL.createObjectURL = stale.create;
    URL.revokeObjectURL = stale.revoke;
    globalThis.fetch = stale.fetch;
  });
  const openingPhoto = () => {
    globalThis.Image = class {
      set src(v) {
        this.naturalWidth = 800;
        this.naturalHeight = 600;
        queueMicrotask(() => this.onload());
      }
    };
    globalThis.document = { createElement: () => ({ getContext: () => ({ fillRect() {}, drawImage() {} }), toBlob: (cb) => cb({ type: "image/jpeg" }) }) };
    URL.createObjectURL = () => "blob:x";
    URL.revokeObjectURL = () => {};
  };

  it("o seletor sem nada escolhido: o campo volta vazio e nada é mandado", async () => {
    const p = dashboard();
    const input = { files: undefined, value: "C:\\fakepath\\foto.jpg" };
    await p._addPhotos({ target: input });
    assert.equal(input.value, "");
    assert.equal(p._form.photosBusy, undefined);
  });

  it("uma foto sem o tipo conta como foto; a que falha sem motivo diz que não guardou", async () => {
    openingPhoto();
    const p = dashboard();
    p.hass.resolvia.uploadPhoto = async () => {
      throw new Error("");
    };
    await p._addPhotoFiles([{ name: "foto" }]);
    assert.deepEqual(p.toasts, ["Não consegui guardar o arquivo. Tente de novo."]);
    assert.equal(p._form.photosBusy, 0, "terminou de enviar");
  });

  // A foto ia para o outro item aberto no meio do envio
  it("a janela trocada no meio do envio: a foto não vai para o outro item, e a conta dele não muda", async () => {
    openingPhoto();
    const p = dashboard();
    p.hass.resolvia.uploadPhoto = async () => {
      p._form = { photos: [] }; // outra janela aberta enquanto mandava
      return A;
    };
    await p._addPhotoFiles([{ type: "image/jpeg" }]);
    assert.deepEqual([p._form.photos, p._form.photosBusy], [[], undefined]);
  });

  it("2.175.0: com outra janela por cima (Ler mensagem ou foto), a foto vai para o item que ficou embaixo", async () => {
    openingPhoto();
    const p = dashboard();
    p.hass.resolvia.uploadPhoto = async () => {
      p._parentSheet = { sheet: "item", form: p._form };
      p._form = { step: "pick", photos: ["outra"] };
      return A;
    };
    await p._addPhotoFiles([{ type: "image/jpeg" }]);
    assert.deepEqual([p._form.photos, p._parentSheet.form.photos, p._parentSheet.form.photosBusy], [["outra"], [A], 0]);
  });

  it("a câmera sem fotos não manda nada; a foto da câmera sem endereço é ignorada", async () => {
    const p = dashboard();
    await p._addTaskShots(undefined);
    globalThis.fetch = async () => {
      throw new Error("sumiu");
    };
    const revokedList = [];
    URL.revokeObjectURL = (u) => revokedList.push(u);
    await p._addTaskShots([{}]);
    assert.deepEqual([revokedList, p._form.photosBusy], [[], undefined]);
  });

  it("o seletor feito na hora: sem nada escolhido, sai da página e nada é mandado", () => {
    const done = [];
    globalThis.document = {
      createElement: () => {
        const el = { style: {}, on: {}, attrs: {}, files: null, removed: 0, addEventListener(t, fn) { this.on[t] = fn; }, setAttribute(k, v) { this.attrs[k] = v; }, click() {}, remove() { this.removed++; } };
        done.push(el);
        return el;
      },
      body: { appendChild() {} },
    };
    const p = dashboard();
    let sentList = null;
    p._addPhotoFiles = (l) => (sentList = l);
    p._taskPhotoInput();
    assert.equal(done[0].multiple, true, "fora do app do Android, várias de uma vez");
    done[0].on.change();
    assert.deepEqual([done[0].removed, sentList], [1, []]);
    assert.equal(MAX_PHOTOS, 6);
  });
});
