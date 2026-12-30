// MemorIA: o relatório que não carrega diz o porquê, com o Tentar de novo embaixo, e abre sozinho quando a conexão volta. Antes, sem conexão, cada
// desenho da tela pedia o relatório outra vez, sem parar.
import { describe, it, afterEach } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { newPage } from "./_page.mjs";

newPage(); // o lit procura o navegador quando carrega
const { didNotCome } = await import("../frontend/src/shared/search.js");
const { hasSheet } = await import("../frontend/src/helpers/util.js");
const { noSentence } = await import("../frontend/src/api/api.js");

const src = readFileSync(new URL("../frontend/src/core/memoria-app.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
/** Um método da classe do app, para rodar com um this de mentira. */
const method = (name, uses = {}) => {
  const i = src.indexOf(`\n  ${name}(`);
  assert.ok(i > 0, name);
  return new Function(...Object.keys(uses), `return function ${src.slice(i + 3, src.indexOf("\n  }\n", i) + 4)}`)(...Object.values(uses));
};
const occasion = () => new Promise((r) => setImmediate(r));
const previousFetch = globalThis.fetch;
afterEach(() => (globalThis.fetch = previousFetch));

/** A tela do relatório, com o que o servidor responde a cada pedido. */
function screen(responses) {
  const t = {
    pedidos: 0,
    desenhos: 0,
    nome: "relatorio",
    ruim: false, // os dados não abriram
    _dataFailedToOpen: () => t.ruim,
    _data: { pages: [{ id: "p1", text: "Bolo de fubá" }] },
    _view: () => ({ name: t.nome }),
    _repQuery: () => "parte=1",
    requestUpdate: () => t.desenhos++,
    api: { reportUrl: (k) => `relatorio?${k}` },
    _repEmojis() {},
    _repLoad: method("_repLoad", { didNotCome, hasSheet, noSentence, partData: () => ({ escolhas: null, faltam: [] }) }),
    _repeatAgain: method("_repeatAgain"),
    _cameBack: method("_cameBack"),
  };
  globalThis.fetch = async () => {
    const r = responses[Math.min(t.pedidos++, responses.length - 1)];
    if (r instanceof Error) throw r;
    return { ok: r.ok !== false, status: r.ok === false ? r.status || 502 : 200, text: async () => r.texto };
  };
  return t;
}
const NO_NETWORK = new TypeError("Failed to fetch");

describe("o relatório que não carrega", () => {
  it("sem conexão: a frase, um pedido só, e o Tentar de novo pede outra vez", async () => {
    const t = screen([NO_NETWORK, { texto: "<main>pronto</main>" }]);
    t._repLoad();
    await occasion();
    assert.equal(t._repErro, "Sem conexão com o Home Assistant.");
    for (let i = 0; i < 5; i++) t._repLoad(); // cada desenho da tela passa por aqui
    await occasion();
    assert.equal(t.pedidos, 1);
    t._repeatAgain();
    assert.equal(t._repErro, "");
    t._repLoad();
    await occasion();
    assert.equal(t.pedidos, 2);
    assert.equal(t._repHtml, "<main>pronto</main>");
    assert.equal(t._repErro, "");
  });

  it("o app parado diz que ele não respondeu", async () => {
    const t = screen([{ ok: false, texto: "" }]);
    t._repLoad();
    await occasion();
    assert.equal(t._repErro, "O MemorIA não respondeu.");
  });

  it("1.121.0: a sessão do Home Assistant que acabou diz isso, e não que o app parou", async () => {
    for (const status of [401, 403]) {
      const t = screen([{ ok: false, status, texto: "" }]);
      t._repLoad();
      await occasion();
      assert.equal(t._repErro, "A sessão do Home Assistant expirou. Recarregue a página.");
    }
  });

  it("a conexão voltou: só o que tinha falhado abre de novo", async () => {
    const t = screen([NO_NETWORK, { texto: "ok" }]);
    t._repLoad();
    await occasion();
    t._cameBack();
    t._repLoad();
    await occasion();
    assert.equal(t.pedidos, 2);
    assert.equal(t._repHtml, "ok");
    const before = t.desenhos;
    t._cameBack();
    t._repLoad();
    assert.equal(t.pedidos, 2, "com o relatório na tela, nada é pedido");
    assert.equal(t.desenhos, before);
  });

  it("1.119.0: na casa sem folha nenhuma, nada é pedido; com a primeira, o relatório vem", async () => {
    const t = screen([{ texto: "<main>com a folha</main>" }]);
    t._data = { pages: [{ id: "p1", text: " " }] };
    t._repLoad();
    await occasion();
    assert.deepEqual([t.pedidos, t._repHtml], [0, undefined]);
    t._data = { pages: [{ id: "p1", text: "Bolo de fubá" }] };
    t._repLoad();
    t._repLoad();
    await occasion();
    assert.deepEqual([t.pedidos, t._repHtml], [1, "<main>com a folha</main>"]);
  });

  it("1.120.0: com os dados que não abriram, nada é pedido; restaurados, o relatório vem", async () => {
    const t = screen([{ texto: "<main>de volta</main>" }]);
    t.ruim = true;
    t._repLoad();
    await occasion();
    assert.equal(t.pedidos, 0);
    t.ruim = false;
    t._repLoad();
    await occasion();
    assert.deepEqual([t.pedidos, t._repHtml], [1, "<main>de volta</main>"]);
  });

  it("sair da tela esquece o erro; a tela mostra o cartão no lugar do relatório", async () => {
    const t = screen([NO_NETWORK]);
    t._repLoad();
    await occasion();
    t.nome = "agora";
    t._repLoad();
    assert.equal(t._repErro, "");
    assert.match(src, /\$\{this\._repErro\s+\? again\(this\._repErro, \(\) => this\._repeatAgain\(\)\)\s+: html`<rel-corpo /);
  });

  it("os Gráficos: o histórico que não veio é pedido de novo quando a conexão volta", async () => {
    let failure = true;
    const t = screen([]);
    t.nome = "graficos";
    t._histLoad = method("_histLoad");
    t.api = { historico: async () => { t.pedidos++; if (failure) throw new Error("caiu"); return { dias: 1 }; } };
    t._histLoad();
    await occasion();
    t._histLoad();
    assert.equal(t.pedidos, 1, "com a tela aberta, um pedido só");
    failure = false;
    t._cameBack();
    t._histLoad();
    await occasion();
    assert.equal(t.pedidos, 2);
    assert.deepEqual(t._hist, { dias: 1 });
    t._cameBack();
    t._histLoad();
    assert.equal(t.pedidos, 2, "já veio: nada é pedido");
  });

  it("a volta da conexão: a do Home Assistant e a do aparelho", () => {
    assert.match(src, /_onHa\(up\) \{[\s\S]{0,120}?this\._cameBack\(\);/);
    assert.match(src, /if \(again\) \{[\s\S]{0,140}?this\._cameBack\(\);/);
  });
});
