// frontend/src/shared/search.js (igual nos três apps em Lit): a busca rápida no alto das listas e das Configurações: o campo com «Procurar» dentro, o
// X só com algo escrito, o Esc que limpa, a frase da busca vazia e os cartões das Configurações que não casam escondidos. Os cartões numa página de
// mentira (tests/_page.mjs).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { newPage, draw, buttonsOf } from "./_page.mjs";

newPage(); // o Lit procura o document quando carrega
const { html } = await import("../frontend/vendor/lit-all.min.js");
const { SearchMixin, fold, searchStyles, highlightSearch, HIGHLIGHT_MS } = await import("../frontend/src/shared/search.js");
const { ICONS } = await import("../frontend/src/helpers/icons.js");
const { NavigationMixin } = await import("../frontend/src/core/navigation.js");

const Panel = SearchMixin(class {});
const Settings = NavigationMixin(Panel);
const field = (p, k = "itens", ph = "Procurar tarefa", ...rest) => p._searchField(k, ph, ...rest);
const brands = (view) => draw(view).html;
/** O handler de um evento do campo de busca. */
const ofField = (view, event) => buttonsOf(view, event).find((c) => c.tag === "input").fn;

describe("busca: o texto e o que casa", () => {
  it("dobra: sem acento, minúsculo e os espaços juntos; nada vira vazio", () => {
    assert.equal(fold("  Ação   da  CASA "), "acao da casa");
    assert.equal(fold(null), "");
    assert.equal(fold(undefined), "");
    assert.equal(fold(12), "12");
  });

  it("sem nada escrito, tudo casa; escrito, procura em todos os textos juntos", () => {
    const p = new Panel();
    assert.equal(p._searching("itens"), false, "sem a busca");
    assert.equal(p._matches("itens", "qualquer"), true);
    p._search = { itens: "   " };
    assert.equal(p._searching("itens"), false, "só espaços não é busca");
    p._search = { itens: "LÂMPADA  da sala" };
    assert.equal(p._searching("itens"), true);
    assert.equal(p._matches("itens", "Trocar a lâmpada", "da Sala"), true, "nos textos juntos, sem acento nem maiúscula");
    assert.equal(p._matches("itens", "Trocar a lâmpada da cozinha"), false);
    // As palavras em qualquer ordem e lugar; faltando uma, não casa
    p._search = { itens: "sala lampada" };
    assert.equal(p._matches("itens", "Trocar a lâmpada", "da Sala"), true, "noutra ordem");
    assert.equal(p._matches("itens", "Trocar a lâmpada"), false, "falta a sala");
    assert.equal(p._searching("listas"), false, "cada chave é uma busca");
  });
});

describe("busca: o campo", () => {
  it("«Procurar» dentro, o nome no aria-label; o X só com algo escrito; escrever guarda na chave", () => {
    const p = new Panel();
    let h = brands(field(p));
    assert.match(h, /placeholder="Procurar" aria-label="Procurar tarefa"/);
    assert.match(h, /id="search-itens" type="search"/);
    assert.doesNotMatch(h, /search-x/, "vazio: sem o X");
    assert.doesNotMatch(h, /search-line/, "sem o que vai ao lado, só o campo");
    ofField(field(p), "input")({ target: { value: "pão" } });
    assert.deepEqual(p._search, { itens: "pão" });
    h = brands(field(p));
    assert.match(h, /value="pão"/);
    const x = buttonsOf(field(p)).find((b) => b.aria === "Limpar a busca");
    assert.ok(x, "com texto, o X");
    x.fn();
    assert.deepEqual(p._search, {}, "o X limpa");
    ofField(field(p, "listas", "Procurar lista"), "input")({ target: { value: "casa" } });
    ofField(field(p), "input")({ target: { value: "x" } });
    assert.deepEqual(p._search, { listas: "casa", itens: "x" }, "cada lista com a sua busca");
  });

  it("o Esc com algo escrito limpa e não fecha a janela; vazio, o Esc segue para a janela", () => {
    const p = new Panel();
    p._search = { listas: "casa", itens: "x" };
    let hasStopped = 0;
    const keyName = (k, key) => ofField(field(p, k, "Procurar"), "keydown")({ key, stopPropagation: () => hasStopped++ });
    keyName("listas", "Escape");
    assert.deepEqual([p._search, hasStopped], [{ itens: "x" }, 1], "só a busca dela sai");
    keyName("listas", "Escape");
    keyName("itens", "Enter");
    assert.deepEqual([p._search, hasStopped], [{ itens: "x" }, 1]);
  });

  it("o que vai ao lado fica na mesma linha; a busca sem resultado diz o que fazer, só procurando e quando pedido", () => {
    const p = new Panel();
    const side = html`<button class="fold-all-button"></button>`;
    assert.match(brands(p._searchField("config", "Procurar nas configurações", true, side)), /<div class="search-line"><div class="search-quick">.*<button class="fold-all-button"><\/button><\/div>/s);
    assert.doesNotMatch(brands(p._searchField("config", "x", true)), /search-nothing/, "sem nada escrito, sem o aviso");
    p._search = { config: "tema", itens: "pão" };
    assert.match(brands(p._searchField("config", "x", true)), /class="search-nothing" role="status"[^>]*><p>Nada com esse nome\. Tente outra palavra\.<\/p>/);
    assert.doesNotMatch(brands(p._searchField("config", "x")), /search-nothing/, "sem o nada, sem o aviso");
  });

  it("o Limpar embaixo da frase: tira só a busca dela, ou o que a tela pedir", () => {
    const p = new Panel();
    p._search = { config: "tema", itens: "pão" };
    buttonsOf(p._searchNothing("config")).find((b) => /Limpar/.test(b.texto || b.text || "")).fn();
    assert.deepEqual(p._search, { itens: "pão" });
    let didClean = 0;
    buttonsOf(p._searchNothing("", "", () => didClean++)).find((b) => /Limpar/.test(b.texto || b.text || "")).fn();
    assert.equal(didClean, 1);
    assert.match(brands(p._searchNothing("config", "config-nothing")), /id="config-nothing"[^>]* hidden/, "a das Configurações começa escondida: quem mostra é a tela");
  });

  it("ao sair da tela, a busca acaba; sem busca, nada muda", () => {
    const p = new Panel();
    p._searchLeft();
    assert.equal(p._search, undefined);
    p._search = {};
    const before = p._search;
    p._searchLeft();
    assert.equal(p._search, before, "vazia: fica a mesma");
    p._search = { itens: "x" };
    p._searchLeft();
    assert.deepEqual(p._search, {});
    p._search = undefined;
    p._searchClear("itens");
    assert.deepEqual(p._search, {}, "limpar sem busca não quebra");
    p._search = undefined;
    ofField(field(p), "input")({ target: { value: "a" } });
    assert.deepEqual(p._search, { itens: "a" }, "a primeira letra, sem busca antes");
  });

  it("um ícone que falta não quebra o campo", () => {
    const p = new Panel();
    const stored = { search: ICONS.search, star: ICONS.star };
    try {
      delete ICONS.search;
      delete ICONS.star;
      assert.match(brands(field(p)), /type="search"/);
    } finally {
      for (const [k, v] of Object.entries(stored)) if (v !== undefined) ICONS[k] = v;
    }
  });
});

describe("busca: os cartões das Configurações", () => {
  it("esconde os que não casam (só os de fora: um cartão dentro de outro vai com ele) e diz se algum ficou", () => {
    const pg = newPage();
    const root = pg.html(`<div class="page">
      <section class="panel" id="tema"><h2>Tema</h2><p>Sistema, Claro e Escuro</p><div class="panel" id="dentro">Cor do dia</div></section>
      <section class="panel" id="dados"><h2>Dados</h2><p>Criar backup</p></section></div>`);
    const outside = (id) => root.querySelector(`#${id}`).hasAttribute("data-search-outside");
    const p = new Panel();
    p._search = { config: "TEMA" };
    assert.equal(p._searchCards(root, "config"), true);
    assert.deepEqual([outside("tema"), outside("dados"), outside("dentro")], [false, true, false]);
    p._search = { config: "cor do dia" };
    assert.equal(p._searchCards(root, "config"), true, "o de dentro casa: o de fora fica");
    assert.deepEqual([outside("tema"), outside("dados")], [false, true]);
    p._search = { config: "escuro tema" };
    assert.equal(p._searchCards(root, "config"), true, "2.175.0: as palavras em qualquer ordem");
    assert.deepEqual([outside("tema"), outside("dados")], [false, true]);
    p._search = { config: "nada disso" };
    assert.equal(p._searchCards(root, "config"), false, "nenhum ficou");
    assert.deepEqual([outside("tema"), outside("dados")], [true, true]);
    p._search = {};
    assert.equal(p._searchCards(root, "config"), true, "sem busca, todos voltam");
    assert.deepEqual([outside("tema"), outside("dados")], [false, false]);
    assert.equal(p._searchCards(pg.html("<div></div>"), "config"), false, "sem cartões");
  });

  it("quem procura por «item» acha o que a tela chama de tarefa, e o contrário não muda", () => {
    const pg = newPage();
    const root = pg.html(`<div><section class="panel" id="pontos">Cada tarefa pode valer pontos</section>
      <section class="panel" id="compras">Um item da lista de compras</section><section class="panel" id="tema">Tema</section></div>`);
    const seen = () => [...root.querySelectorAll(".panel")].filter((c) => !c.hasAttribute("data-search-outside")).map((c) => c.id);
    const p = new Settings();
    for (const [asked, ids] of [["item", ["pontos", "compras"]], ["Itens", ["pontos"]], ["cada item", ["pontos"]], ["tarefa", ["pontos"]], ["itemizar", []]]) {
      p._search = { config: asked };
      assert.deepEqual([p._searchCards(root, "config"), seen()], [ids.length > 0, ids], asked);
    }
    p._search = {};
    assert.deepEqual([p._searchCards(root, "config"), seen().length], [true, 3], "sem busca, todos");
  });

  it("o estilo esconde o que não casa e tira o X do próprio campo (o app desenha o dele)", () => {
    assert.match(searchStyles, /\[data-search-outside\] \{ display: none !important; \}/);
    assert.match(searchStyles, /::-webkit-search-cancel-button \{ display: none; \}/);
    assert.match(searchStyles, /::highlight\(search-quick\)/);
  });

  it("realcarBusca é o do keyboard-keys.js; sem ele, nada", () => {
    newPage();
    const before = window.realcarBusca;
    try {
      delete window.realcarBusca;
      assert.equal(highlightSearch({}, "acao"), 0);
      const seenItems = [];
      window.realcarBusca = (...a) => (seenItems.push(a), 3);
      assert.equal(highlightSearch("raiz", "acao", "outro"), 3);
      assert.deepEqual(seenItems, [["raiz", "acao", "outro"]]);
    } finally {
      if (before === undefined) delete window.realcarBusca;
      else window.realcarBusca = before;
    }
  });

  it("_highlightLater: espera a tela parar de mudar; o termo do Buscar ou o da busca rápida; sem termo, tira uma vez", async () => {
    newPage();
    const before = window.realcarBusca;
    const seenItems = [];
    window.realcarBusca = (root, searchTerm) => (seenItems.push([root, searchTerm]), 1);
    try {
      const p = new Panel();
      p.renderRoot = "raiz";
      p._highlightLater("");
      assert.deepEqual(seenItems, [], "sem termo e nada marcado: nada");
      p._search = { itens: "  ", listas: "Leite" };
      p._highlightLater();
      p._highlightLater();
      assert.deepEqual(seenItems, [], "espera");
      await new Promise((r) => setTimeout(r, HIGHLIGHT_MS + 30));
      assert.deepEqual(seenItems, [["raiz", "Leite"]], "uma vez, com a busca rápida que tem algo");
      p._highlightLater("café");
      await new Promise((r) => setTimeout(r, HIGHLIGHT_MS + 30));
      assert.deepEqual(seenItems.at(-1), ["raiz", "café"], "o do Buscar vem primeiro");
      p._search = {};
      p._highlightLater("");
      assert.deepEqual(seenItems.at(-1), [null, ""], "sem termo: tira a marca na hora");
      const n = seenItems.length;
      p._highlightLater("");
      assert.equal(seenItems.length, n, "e só uma vez");
      p._highlightLater("x");
      p._searchLeft();
      await new Promise((r) => setTimeout(r, HIGHLIGHT_MS + 30));
      assert.deepEqual(seenItems.at(-1), [null, ""], "trocar de tela cancela a que esperava");
    } finally {
      if (before === undefined) delete window.realcarBusca;
      else window.realcarBusca = before;
    }
  });
});
