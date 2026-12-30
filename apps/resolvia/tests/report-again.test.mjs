// ResolvIA: o relatório que não carrega diz o porquê, com o Tentar de novo embaixo, e abre sozinho quando a conexão volta. Antes, sem conexão, cada
// desenho da tela pedia o relatório outra vez, sem parar.
import { describe, it, afterEach } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { newPage, draw, textOf, buttonsOf } from "./_page.mjs";

newPage(); // o lit procura o navegador quando carrega
const { didNotCome, again } = await import("../frontend/src/shared/search.js");
const { NoticeDataMixin } = await import("../frontend/src/shared/data-notice.js");
const { noSentence } = await import("../frontend/src/helpers/util.js");
const { html, nothing } = await import("../frontend/vendor/lit-all.min.js");

const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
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
    _view: () => ({ name: t.nome }),
    _repQuery: () => "parte=1",
    requestUpdate: () => t.desenhos++,
    _dataFailedToOpen: () => false,
    _app: (k, v) => v, // a ordem de sempre (o report-order.test.mjs)
    hass: { resolvia: { report: (k) => `relatorio?${k}` } },
    _histAgain() {},
    _repLoad: method("_repLoad", { didNotCome, noSentence, repNotice: (x) => `<p>${x}</p>` }),
    _repeatAgain: method("_repeatAgain"),
    _cameBack: method("_cameBack"),
  };
  globalThis.fetch = async () => {
    const r = responses[Math.min(t.pedidos++, responses.length - 1)];
    if (r instanceof Error) throw r;
    return { ok: r.ok !== false, status: r.status || (r.ok === false ? 502 : 200), text: async () => r.texto };
  };
  return t;
}
const NO_NETWORK = new TypeError("Failed to fetch");

/** A tela do relatório desenhada, com o aviso dos dados de verdade (data-notice.js). */
function draws(t) {
  const { _dataFailedToOpen, _manages, _cardData } = NoticeDataMixin(class {}).prototype;
  const icon = () => nothing;
  return Object.assign(t, {
    _dataFailedToOpen,
    _manages,
    _cardData,
    _secHead: (ic, title, text) => html`<h2>${title}</h2><p>${text}</p>`,
    _openBackups: () => (t.abriu = "backups"),
    _L: [{ id: "todo.casa", name: "Casa", hidden: false }],
    _noList: () => null,
    _repItems: () => false,
    _repCards: () => ({ rows: [{ id: "resumo", off: false }] }),
    _renderPageHead: (title) => html`<h1>${title}</h1>`,
    _renderReport: method("_renderReport", { html, icon, nothing, again, colorVars: () => "", nameOfDay: () => "pendencias.pdf", closedTop: () => false, store: { get: () => false }, REP_FILTERS_KEY: "filtros" }),
  });
}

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
    assert.equal(t._repErro, "O ResolvIA não respondeu.");
  });

  it("2.176.0 (RE-T36): a sessão do Home Assistant que acabou diz o que fazer", async () => {
    const t = screen([{ ok: false, status: 401, texto: "401: Unauthorized" }]);
    t._repLoad();
    await occasion();
    assert.equal(t._repErro, "A sessão do Home Assistant expirou. Recarregue a página.");
  });

  it("a conexão voltou: só o que tinha falhado abre de novo", async () => {
    const t = screen([NO_NETWORK, { texto: "ok" }]);
    t._queueLater = () => {}; // A fila de quem estava sem conexão (o queue.test.mjs)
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

  it("sair da tela esquece o erro; a tela mostra o cartão no lugar do relatório", async () => {
    const t = draws(screen([NO_NETWORK]));
    t._repLoad();
    await occasion();
    assert.match(textOf(t._renderReport()), /Baixar PDF Sem conexão com o Home Assistant\. Tentar de novo$/);
    t.nome = "agora";
    t._repLoad();
    assert.equal(t._repErro, "");
  });

  it("2.176.0: com os dados que não abriram, nada de números: o PDF desligado e o cartão que diz por quê; voltaram, abre sozinho", async () => {
    const t = draws(screen([{ texto: "<main>pronto</main>" }]));
    t._dados = { voltou: "", nao_abriu: true, falha: "" };
    t._repHtml = "<main>de antes</main>";
    t._repLoad();
    t._repLoad();
    await occasion();
    assert.equal(t.pedidos, 0, "nem pede");
    const v = t._renderReport();
    assert.match(textOf(v), /^Relatório .*Baixar PDF Os dados não abriram Não consegui abrir os dados guardados\. Nada foi apagado\. Restaure um backup ou importe um arquivo\. Ver backups$/);
    assert.match(draw(v).html, /<button class="btn primary" disabled>/);
    assert.doesNotMatch(draw(v).html, /<rel-corpo|download=|de antes/, "nem o relatório nem o endereço do PDF");
    buttonsOf(v).find((b) => b.texto === "Ver backups").fn();
    assert.equal(t.abriu, "backups");
    t._dados = { voltou: "", nao_abriu: false, falha: "" };
    t._repLoad();
    await occasion();
    assert.equal(t._repHtml, "<main>pronto</main>");
    assert.match(draw(t._renderReport()).html, /<a class="btn primary" href="relatorio\?parte=1" download="pendencias\.pdf"/);
  });

  it("a volta da conexão: a do Home Assistant e a do aparelho", () => {
    assert.match(src, /if \(before && \(\(before\.ha === false && this\.hass\.ha\) \|\| \(before\.connected === false && this\.hass\.connected\)\)\) this\._cameBack\(\);/);
  });
});
