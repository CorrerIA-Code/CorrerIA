// A foto aberta em tamanho grande não contava para o Voltar do celular nem para o Esc: o Voltar fechava a janela de trás e a foto ficava na frente.
// Agora ela tem a entrada dela no histórico: o Voltar, o Esc e o Fechar fecham só a foto, e o foco vai para o Fechar e volta para a miniatura. E o
// «Anexo apagado» só quando foi apagado.
import "./_lit.mjs";
import { describe, it, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { fire, click, controls, render, text, fakeHass, hostOf } from "./_lit.mjs";
import { PhotosMixin } from "../frontend/src/components/photos.js";

const A = "0123456789abcdef.jpg";
const B = "fedcba9876543210.jpg";
const Panel = hostOf(PhotosMixin);

/** A tela com a janela Editar aberta e um histórico como o do navegador (o back tira a entrada e a tela ouve o popstate). */
function screen(answers = {}) {
  const p = new Panel(fakeHass(answers));
  p.hass.resolvia = { photoUrl: (f) => `api/photo/${f}` };
  p._sheet = "item";
  p._form = { photos: [A, B], photosOrig: [A, B], photosAt: { list: "todo.casa", summary: "Trocar o chuveiro" } };
  p.foco = [];
  const target = (name) => ({ isConnected: true, focus: () => p.foco.push(name) });
  p.updateComplete = Promise.resolve();
  p.renderRoot = { querySelector: (s) => (s === ".photo-view .photo-close" ? target("Fechar") : null) };
  p.passou = 0; // o que o resto do _onPopState ouviu
  const battery = [{}, { rvSheet: true }];
  globalThis.history = {
    get state() {
      return battery.at(-1);
    },
    pushState: (s) => battery.push(s),
    back() {
      battery.pop();
      if (!p._photoPop()) p.passou++;
    },
  };
  p.pilha = battery;
  p.abre = async () => {
    click(p._renderPhotosField(p._form), "Abrir a foto 1", { currentTarget: target("miniatura") });
    await 0;
    await 0;
  };
  return p;
}
const step = () => new Promise((r) => setImmediate(r));

describe("2.175.0: a foto grande e o Voltar (RE-T03)", () => {
  let before;
  beforeEach(() => (before = globalThis.history));
  afterEach(() => (before === undefined ? delete globalThis.history : (globalThis.history = before)));

  it("o Voltar do celular fecha só a foto: a janela de baixo fica, com o histórico dela", async () => {
    const p = screen();
    await p.abre();
    assert.deepEqual([p._photoView, p.pilha.at(-1)], [A, { rvSheet: true, rvFoto: true }]);
    assert.deepEqual(p.foco, ["Fechar"]);
    history.back();
    await step();
    assert.deepEqual([p._photoView, p._sheet, p.passou, p.pilha.at(-1)], [null, "item", 0, { rvSheet: true }]);
    assert.deepEqual(p.foco, ["Fechar", "miniatura"]);
    // o Voltar seguinte é o da janela
    history.back();
    assert.equal(p.passou, 1);
  });

  it("o Fechar e o Esc também tiram a entrada, e a janela não ouve nada; outra tecla não fecha", async () => {
    for (const closes of [(p) => click(p._renderPhotoView(), "Fechar"), (p) => fire(p._renderPhotoView(), "Foto", "keydown", { key: "Escape" })]) {
      const p = screen();
      await p.abre();
      fire(p._renderPhotoView(), "Foto", "keydown", { key: "Tab" });
      assert.equal(p._photoView, A);
      closes(p);
      await step();
      assert.deepEqual([p._photoView, p._sheet, p.passou, p.pilha.length], [null, "item", 0, 2]);
      assert.equal(p.foco.at(-1), "miniatura");
    }
  });

  it("a miniatura que saiu da tela não recebe o foco; sem o histórico, o Fechar basta", async () => {
    const p = screen();
    globalThis.history = {
      get state() {
        throw new Error("sem histórico");
      },
      pushState() {
        throw new Error("sem histórico");
      },
    };
    p._openPhoto(A);
    assert.equal(p._photoView, A);
    p._closePhoto();
    p._closePhoto(); // já fechada: nada
    await step();
    assert.deepEqual([p._photoView, p.foco], [null, ["Fechar"]], "sem miniatura, o foco não vai a lugar nenhum");
    const q = screen();
    q._fotoDe = null;
    delete q.updateComplete;
    q._openPhoto(A);
    q._closePhoto();
    assert.equal(q._photoView, null);
  });

  it("o painel pergunta à foto primeiro, e o teclado do computador fica dentro dela", () => {
    const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8");
    assert.match(src, /_onPopState\(\) \{\r?\n\s+if \(this\._photoPop\(\)\) return;/);
    assert.match(src, /tecladoComputador\([^;]*\.photo-view/);
    const v = screen();
    v._photoView = A;
    assert.match(controls(v._renderPhotoView())[0].attrs, /role="dialog" aria-modal="true" aria-label="Foto" tabindex="-1"/);
  });
});

describe("2.177.0 (RE-T38): a foto grande que não vem", () => {
  const before = globalThis.fetch;
  afterEach(() => (globalThis.fetch = before));
  /** A foto aberta, e o que aparece no lugar dela depois do erro da imagem (r: a resposta do servidor ou o erro da rede). */
  const opened = async (r) => {
    const requests = [];
    globalThis.fetch = async (url, o) => {
      requests.push([url, o.method]);
      if (r instanceof Error) throw r;
      return r;
    };
    const p = screen();
    await p.abre();
    assert.match(render(p._renderPhotoView()).html, /<img src="api\/photo\/0123456789abcdef\.jpg"/);
    controls(p._renderPhotoView()).find((c) => c.tag === "img").on.error();
    await step();
    assert.deepEqual(requests, [[`api/photo/${A}`, "HEAD"]]);
    return p;
  };

  it("apagada do servidor: diz que não está mais guardada, no lugar do ícone quebrado", async () => {
    const p = await opened({ status: 404 });
    const v = p._renderPhotoView();
    assert.equal(text(v), "Esta foto não está mais guardada.");
    assert.doesNotMatch(render(v).html, /<img/);
    // a outra foto abre do começo
    click(v, "Fechar");
    await step();
    p._openPhoto(B);
    assert.match(render(p._renderPhotoView()).html, /<img src="api\/photo\/fedcba9876543210\.jpg"/);
  });

  it("sem a rede ou com o servidor fora: a frase de cada caso, e não a de apagada", async () => {
    assert.equal(text((await opened(new TypeError("Failed to fetch")))._renderPhotoView()), "Sem conexão com o Home Assistant. Tente de novo.");
    assert.equal(text((await opened({ status: 502 }))._renderPhotoView()), "Não consegui abrir a foto. Tente de novo.");
  });

  it("a resposta de uma foto que a pessoa já fechou não aparece na outra", async () => {
    let release;
    globalThis.fetch = () => new Promise((ok) => (release = ok));
    const p = screen();
    await p.abre();
    const waits = p._photoDidNotOpen(A);
    p._photoView = B;
    release({ status: 404 });
    await waits;
    assert.equal(p._fotoNao, "");
  });
});

describe("2.175.0: o Anexo apagado só quando foi", () => {
  it("sem dar certo, o anexo volta para a janela, com o motivo; com outra janela aberta, ela não muda", async () => {
    const p = screen({ "resolvia/photos/set": new Error("O disco está cheio.") });
    await p._deleteAttachment(A);
    assert.deepEqual([p._form.photos, p._form.photosOrig, p.toasts], [[A, B], [A, B], ["Não consegui guardar os anexos. O disco está cheio."]]);
    const q = screen({ "resolvia/photos/set": () => ((q._form = { photos: ["outra"] }), Promise.reject(new Error("O disco está cheio."))) });
    await q._deleteAttachment(A);
    assert.deepEqual([q._form.photos, q.toasts], [["outra"], ["Não consegui guardar os anexos. O disco está cheio."]]);
    const r = screen({ "resolvia/photos/set": { photos: {} } });
    await r._deleteAttachment(A);
    assert.deepEqual([r._form.photos, r._form.photosOrig, r.toasts], [[B], [B], ["Anexo apagado"]]);
  });
});
