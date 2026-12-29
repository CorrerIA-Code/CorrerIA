// A moldura do app (shared/lit/shell.js): a marca, a barra lateral que recolhe, o alto das janelas, os avisos, a confirmação, as abas que não cabem e
// o Atalho no celular. O mesmo teste nos três apps.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { render, text, click, fire, labels } from "./_lit.mjs";
import { aparelho } from "./_screen.mjs";

const { APP } = await import("../frontend/src/core/app.js");
const { ShellBase, confirmIc } = await import("../frontend/src/shared/shell.js");

class Moldura extends ShellBase(class {}) {
  constructor(o = {}) {
    super();
    this.foi = [];
    this.opcoes = {};
    this.campos = {};
    this.renderRoot = { querySelector: (s) => this.campos[s] || null };
    this.updateComplete = Promise.resolve();
    Object.assign(this, o);
  }
  _app(k, d) {
    return this.opcoes[k] ?? d;
  }
  _goTab(caminho) {
    this.foi.push(["foi para", caminho]);
  }
  _fechar() {
    this.foi.push(["fechou"]);
  }
  _guardaLado(curto) {
    this.foi.push(["guardou", curto]);
  }
  toggleAttribute(nome, sim) {
    this.foi.push([nome, sim]);
  }
}

describe("a marca e a barra lateral", () => {
  it("a marca diz o nome do app e leva ao Agora", () => {
    const m = new Moldura();
    assert.equal(text(m._marca("brand")).replace(" ", ""), APP.nome);
    assert.equal(text(m._marca("side-brand", true)), "", "com a barra recolhida, só o desenho");
    assert.match(render(m._marca("brand")).html, /<svg class="app-ic"/);
    click(m._marca("brand"), `${APP.nome}: ir para o Agora`, {});
    assert.deepEqual(m.foi, [["foi para", ""]]);
  });

  it("recolher a barra: o aparelho lembra, e o botão passa a abrir", async () => {
    const m = new Moldura();
    let medidas = 0;
    globalThis.dispatchEvent = (ev) => (ev.type === "resize" ? medidas++ : 0);
    click(m._dobraLado(), "Recolher o menu");
    assert.deepEqual(m.foi, [["guardou", true], ["lado-curto", true]]);
    await Promise.resolve();
    assert.equal(medidas, 1, "quem mede a largura mede de novo");
    click(m._dobraLado(), "Abrir o menu");
    assert.deepEqual(m.foi.at(-1), ["lado-curto", false]);
  });
});

describe("o alto dos cartões e das janelas", () => {
  it("o cartão: o título e, quando há, a frase", () => {
    const m = new Moldura();
    assert.equal(text(m._secHead("mic", "Falar", "Quem ouve.")), "Falar Quem ouve.");
    assert.equal(text(m._secHead("mic", "Falar")), "Falar");
  });

  it("a janela: o Voltar só num passo, e o Fechar sempre", () => {
    const m = new Moldura();
    assert.deepEqual(labels(m._sheetHead("Backups", null, "archive")), ["Fechar"]);
    click(m._sheetHead("Falar", () => m.foi.push(["voltou"])), "Voltar");
    click(m._sheetHead("Falar"), "Fechar");
    assert.deepEqual(m.foi, [["voltou"], ["fechou"]]);
  });

  it("a chave diz o nome e avisa quando muda", () => {
    const m = new Moldura();
    let ligada = null;
    const v = m._switch(true, "Usar IA", (e) => (ligada = e.target.checked));
    assert.match(render(v).html, /role="switch" checked="true"/);
    fire(v, "Usar IA", "change", { target: { checked: false } });
    assert.equal(ligada, false);
  });

  it("o pé do Mais: o nome, a versão e o que o app é", () => {
    assert.equal(text(new Moldura({ _version: "9.8.7" })._renderFoot()).replace(" IA", "IA"), `${APP.nome} v9.8.7 · ${APP.lema}`);
  });
});

describe("os avisos", () => {
  beforeEach(() => mock.timers.enable({ apis: ["setTimeout"] }));
  afterEach(() => mock.timers.reset());

  it("o aviso aparece e sai sozinho; um novo toma o lugar do de antes", () => {
    const m = new Moldura();
    m._showToast("Salvo");
    assert.equal(text(m._renderToast()), "Salvo");
    for (let i = 0; i < 10; i++) mock.timers.tick(200);
    m._showToast("Apagado");
    for (let i = 0; i < 5; i++) mock.timers.tick(200);
    assert.equal(text(m._renderToast()), "Apagado", "o tempo do primeiro não tira o segundo");
    for (let i = 0; i < 20; i++) mock.timers.tick(200);
    assert.equal(m._toast, null);
    assert.equal(text(m._renderToast()), "");
  });

  it("o Desfazer some com o aviso e desfaz", () => {
    const m = new Moldura({ _sheet: "x" });
    m._showToast("Folha apagada", { label: "Desfazer", run: () => m.foi.push(["desfez"]) });
    assert.match(render(m._renderToast()).html, /class="toast has-sheet"/, "com uma janela aberta, fica acima dela");
    click(m._renderToast(), "Desfazer");
    assert.deepEqual([m._toast, m.foi], [null, [["desfez"]]]);
    m._showToast("Criado", { label: "Ver", run() {} });
    assert.deepEqual(labels(m._renderToast()), ["Ver"]);
  });

  it("a vibração vai para o celular, quando dá", () => {
    const m = new Moldura();
    m._haptic("light");
    m.env = { haptic: (t) => m.foi.push([t]) };
    m._haptic("success");
    assert.deepEqual(m.foi, [["success"]]);
  });
});

describe("a confirmação", () => {
  it("o que vai acontecer, o Cancelar e o botão com o que ele faz; o de apagar, em vermelho", () => {
    const m = new Moldura();
    m._form = { title: "Apagar tudo?", text: "Uma cópia fica guardada.", label: "Apagar tudo", run: () => m.foi.push(["apagou"]) };
    assert.equal(text(m._renderConfirm()), "Apagar tudo? Uma cópia fica guardada. Cancelar Apagar tudo");
    assert.match(render(m._renderConfirm()).html, /class="btn danger"/);
    click(m._renderConfirm(), "Apagar tudo");
    click(m._renderConfirm(), "Cancelar");
    assert.deepEqual(m.foi, [["apagou"], ["fechou"]]);
  });

  it("andando, o botão diz o que faz, e nenhum dos dois aceita outro toque", () => {
    const m = new Moldura();
    m._form = { title: "Restaurar?", text: "x", label: "Restaurar", andando: "Restaurando…", run() {} };
    const { html } = render(m._renderConfirm());
    assert.match(text(html), /Cancelar Restaurando…$/);
    assert.match(html, /class="btn primary" disabled/);
    assert.match(html, /class="btn outline" disabled/);
  });

  it("o ícone vem do que o botão diz", () => {
    const icones = { "Apagar tudo": "trash", Restaurar: "archive-restore", Importar: "upload", "Limpar concluídos": "brush-cleaning", Desligar: "toggle-right", "Pular hoje": "skip-forward", Entendi: "circle-alert" };
    for (const [nome, ic] of Object.entries(icones)) assert.equal(confirmIc(nome), ic, nome);
    assert.equal(confirmIc(), "circle-alert");
  });
});

describe("as abas que não cabem", () => {
  const abas = (o) => {
    const classes = new Set();
    return { classes, el: { scrollLeft: 0, clientWidth: 300, scrollWidth: 500, parentElement: { classList: { toggle: (c, sim) => (sim ? classes.add(c) : classes.delete(c)) } }, querySelectorAll: () => ["b1", "b2"], ...o } };
  };
  it("a ponta de onde há mais fica marcada; no meio, as duas; cabendo, nenhuma", () => {
    const m = new Moldura();
    m._markTabs(); // sem abas na tela
    const { el, classes } = abas();
    m.campos[".tabs-wrap > .more-tabs"] = el;
    m._markTabs();
    assert.deepEqual([...classes], ["tem-dir"]);
    el.scrollLeft = 100;
    m._markTabs();
    assert.deepEqual([...classes].sort(), ["tem-dir", "tem-esq"]);
    el.scrollLeft = 200;
    m._markTabs();
    assert.deepEqual([...classes], ["tem-esq"]);
    Object.assign(el, { scrollLeft: 0, scrollWidth: 300 });
    m._markTabs();
    assert.deepEqual([...classes], []);
  });

  it("a largura das abas é acompanhada (a letra do app chega depois), e a das de antes é largada", () => {
    const olhos = [];
    globalThis.ResizeObserver = class {
      constructor(fn) {
        Object.assign(this, { fn, vistos: [], largou: false });
        olhos.push(this);
      }
      observe(x) {
        this.vistos.push(x);
      }
      disconnect() {
        this.largou = true;
      }
    };
    try {
      const m = new Moldura();
      const a = abas({ scrollWidth: 300 });
      m.campos[".tabs-wrap > .more-tabs"] = a.el;
      m._markTabs();
      m._markTabs();
      assert.equal(olhos.length, 1);
      assert.deepEqual(olhos[0].vistos, [a.el, "b1", "b2"]);
      a.el.scrollWidth = 400;
      olhos[0].fn();
      assert.deepEqual([...a.classes], ["tem-dir"]);
      m.campos[".tabs-wrap > .more-tabs"] = abas().el;
      m._markTabs();
      assert.deepEqual([olhos.length, olhos[0].largou], [2, true]);
    } finally {
      delete globalThis.ResizeObserver;
    }
  });
});

describe("o Atalho no celular", () => {
  const comAtalho = () => {
    const m = new Moldura({ _atalho: "/painel-inventado" });
    m._showToast = (t) => m.foi.push([t]);
    m.campos[`#${APP.prefixo}-atalho`] = { value: "/painel-inventado", focus: () => m.foi.push(["foco"]), select: () => m.foi.push(["marcou"]) };
    return m;
  };

  it("só dentro do Home Assistant; o caminho e como usar", () => {
    assert.equal(text(new Moldura()._renderShortcut()), "");
    const v = comAtalho()._renderShortcut();
    assert.match(text(v), new RegExp(`Atalho no celular Um ícone na tela inicial do celular que abre o ${APP.nome} direto\\..*Atalho fixado`));
    assert.match(render(v).html, /value="\/painel-inventado"/);
    let marcou = 0;
    render(v).fns[0]({ target: { select: () => marcou++ } });
    assert.equal(marcou, 1, "tocar no caminho marca o texto");
  });

  it("Copiar: copia e diz; sem https, deixa o texto marcado e diz como", async () => {
    const m = comAtalho();
    const copiado = [];
    aparelho({ clipboard: { writeText: async (t) => copiado.push(t) } });
    await click(m._renderShortcut(), "Copiar");
    assert.deepEqual([copiado, m.foi], [["/painel-inventado"], [["Caminho copiado"]]]);
    const s = comAtalho();
    aparelho();
    await click(s._renderShortcut(), "Copiar");
    assert.deepEqual(s.foi, [["foco"], ["marcou"], ["Toque e segure no texto para copiar"]]);
  });
});

it("a data com a hora, quem usa a tela e o que vem ligado de início", () => {
  const m = new Moldura();
  assert.equal(m._dateTime(new Date(2026, 1, 5, 8, 3).getTime()), "05/02/2026 às 08:03");
  assert.equal(m._me(), "", "um tablet da casa não é ninguém");
  m._user = { person: "Ana" };
  assert.equal(m._me(), "Ana");
  assert.deepEqual([m._accentDaily(), m._aiOn()], [true, true]);
  m.opcoes = { accent_daily: false, ai_off: true };
  assert.deepEqual([m._accentDaily(), m._aiOn()], [false, false]);
});
