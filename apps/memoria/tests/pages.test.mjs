// A tela Folhas, sem navegador. Uma casa inventada.
import { render, text, click, controls } from "./_lit.mjs"; // antes do lit: o _lit.mjs põe o HTMLElement de mentira
import { describe, it, beforeEach, mock } from "node:test";
import assert from "node:assert/strict";
import { html } from "../frontend/vendor/lit-all.min.js";

const kept = new Map();
globalThis.localStorage = { getItem: (k) => (kept.has(k) ? kept.get(k) : null), setItem: (k, v) => kept.set(k, String(v)), removeItem: (k) => kept.delete(k) };
const stashes = (o) => Object.entries(o).forEach(([k, v]) => kept.set(k, JSON.stringify(v)));
beforeEach(() => kept.clear());
window.addEventListener ??= () => {};
window.removeEventListener ??= () => {};

const { SheetsMixin, BATCH_SIZE, sheetsOf, cashRows, nameOf, search, excerptOf } = await import("../frontend/src/screens/pages.js");

const NOW = new Date(2026, 11, 24, 12, 0).getTime();
const HOUR = 3600e3;
const sheet = (id, block, herText, hourList) => ({ id, block, text: herText, times: [], created: NOW - hourList * HOUR, updated: NOW - hourList * HOUR });
const BLOCKS = [
  { id: "treino", name: "Treino", color: "azul", category: "", owner: "Beto" },
  { id: "mercado", name: "Mercado", color: "verde", category: "casa" },
  { id: "diario", name: "Diário", color: "lilas", category: "pessoal", owner: "Ana" },
  { id: "viagem", name: "Viagem", color: "ouro", category: "pessoal", archived: NOW - 900 * HOUR },
];
const SHEETS = [
  sheet("f1", "mercado", "Lista da semana\n☐ Leite\n☐ Pão de forma", 5),
  sheet("f2", "diario", "Domingo\nAlmoço com a família", 60),
  sheet("f3", "treino", "Peito e tríceps", 1),
  sheet("f4", "viagem", "Roteiro de Gramado", 0),
  sheet("f5", "diario", "", 30),
];

/** O app de mentira: o que a tela pede a ele, com as folhas e os blocos dados. */
class Home extends SheetsMixin(class {
  connectedCallback() {}
  disconnectedCallback() {}
}) {
  constructor(data = {}) {
    super();
    this._data = { blocks: BLOCKS, pages: SHEETS, ...data };
    this._query = "";
    this._now = NOW;
    this._dark = false;
    this.desenhos = 0;
    this.aberta = null;
    this.updateComplete = Promise.resolve();
    this.renderRoot = null;
  }
  requestUpdate() { this.desenhos++; }
  _allBlocks() { return this._data.blocks; }
  _block(id) { return this._data.blocks.find((b) => b.id === id); }
  _pagesOf(id) { return this._data.pages.filter((p) => p.block === id); }
  _shelfWho(k) { return JSON.parse(kept.get(k) || '"*"'); }
  _watchedItems(who, file) { return this._allBlocks().filter((b) => (file || !b.archived) && (who === "*" || !b.owner || b.owner === who)); }
  _cat(id) { return this._cats().find((c) => c.id === id) || null; }
  _cats() { return [{ id: "casa", name: "Casa", color: "verde" }, { id: "pessoal", name: "Pessoal", color: "lilas" }]; }
  _catsOn() { return true; }
  _catsFilter() { return this._cats(); }
  _chosenCat(k) { return JSON.parse(kept.get(k) || '""'); }
  _whoOn() { return true; }
  _invGroupBy() { return []; }
  _shelfGroups(blocks, how) {
    const names = how === "cat" ? [...this._cats().map((c) => [c.id, c.name, c.color]), ["", "Sem categoria"]] : [["Ana", "Ana"], ["Beto", "Beto"], ["", "De todos"]];
    return names.map(([k, name, color]) => ({ k, nome: name, ic: "tag", cor: color, blocks: blocks.filter((b) => ((how === "cat" ? b.category : b.owner) || "") === k) })).filter((g) => g.blocks.length);
  }
  _cv(b) { return `--c:${b.color}`; }
  _haptic() {}
  _renderHead(t) { return html`<h1>${t}</h1>`; }
  _blank(ic, title, sentence, first) { return html`<h2>${title}</h2>${sentence}${first ? html`<button @click=${() => {}}>Novo bloco</button>` : ""}`; }
  _searchNothing(a, b, clean) { return html`<p>Nada com esse nome. Tente outra palavra.</p><button aria-label="Limpar embaixo" @click=${clean}>Limpar</button>`; }
  _noBlocks(sentence, label, ic, keys) { return html`<p>${sentence}</p><button @click=${() => stashes(keys)}>${label}</button>`; }
  _filtersVal(who) { return who === "*" ? "" : who; }
  _renderFilters(id, k, isValid, body) { return html`<p>Filtros · ${isValid}</p>${body}`; }
  _renderWhoChips() { return ""; }
  _renderCatChips() { return ""; }
  _renderArchivedToggle(on, change) { return html`<button aria-label="A chave dos arquivados" @click=${change}>Incluir arquivados</button>`; }
  _foldsGroup(k, id) { stashes({ [k]: [id] }); }
  _openPage(block, page) { this.aberta = [block, page]; }
  /** As linhas desenhadas: [id da folha, o que se lê nela]. */
  linhas() { return controls(this._renderSearch()).filter((c) => /class="row block-row page-sheet"/.test(c.attrs)).map((c) => [/data-folha="([^"]*)"/.exec(c.attrs)[1], c.text]); }
  ids() { return this.linhas().map(([id]) => id); }
}
const manyList = (n) => Array.from({ length: n }, (_, i) => sheet(`m${i}`, ["mercado", "diario"][i % 2], `Folha ${i}`, i));

describe("o nome de uma folha", () => {
  const p = (t) => ({ text: t });
  it("é a primeira linha escrita, como se lê: o link pelo nome, sem os códigos do negrito", () => {
    assert.equal(nameOf(p("\n  \n**Feira** de  sábado\nTomate")), "Feira de sábado");
    assert.equal(nameOf(p("[Receita da vó](https://www.exemplo.com.br/1)\nCenoura")), "Receita da vó");
    assert.equal(nameOf(p("☐ Leite\n☐ Pão")), "☐ Leite");
    assert.equal(nameOf(p("")), "");
    assert.equal(nameOf({}), "");
  });
  it("sai inteiro, sem «…»; de um parágrafo comprido, a primeira frase, e o resto vai embaixo", () => {
    const long = "O pedreiro vem na segunda de manhã ver o vazamento da pia e trocar o registro do banheiro de cima";
    assert.equal(nameOf(p(long)), long);
    assert.equal(excerptOf(p(`${long}\nPagar em dinheiro`), ""), "", "sem busca, o resto da folha não aparece");
    const dictation = p("Consulta com o Dr. João na terça às nove da manhã. Levar os exames, a carteirinha e a lista dos remédios que a Ana toma hoje, e perguntar se a dose da noite muda.\nRua das Flores, 10");
    assert.equal(nameOf(dictation), "Consulta com o Dr. João na terça às nove da manhã.");
    assert.match(excerptOf(dictation, ""), /^Levar os exames.*se a dose da noite muda\.$/);
    const without = p(Array.from({ length: 60 }, (_, i) => `palavra${i}`).join(" "));
    assert.ok(nameOf(without).length <= 150 && /^palavra0 .*palavra\d+$/.test(nameOf(without)), "sem ponto, termina no fim de uma palavra");
    assert.equal(`${nameOf(without)} ${excerptOf(without, "")}`.slice(0, 200), without.text.slice(0, 200), "nada se perde entre os dois");
    assert.equal(nameOf(p("x".repeat(400))).length, 150);
  });
});

describe("o trecho com o que se procura", () => {
  const p = { text: `Mercado da semana\n${Array.from({ length: 30 }, (_, i) => `item número ${i}`).join("\n")}\nComprar ração do Rex no sábado\nFim` };
  it("começa numa palavra inteira perto dela, com as linhas separadas por « · »", () => {
    const t = excerptOf(p, "racao rex");
    assert.match(t, /^…\S+ .*item número 29 · Comprar ração do Rex no sábado · Fim$/);
    assert.ok(t.indexOf("ração") < 60, t);
  });
  it("o que só está no nome da folha ou do bloco: o que vem depois do nome", () => {
    assert.match(excerptOf(p, "semana"), /^item número 0 · item número 1 · /);
    assert.match(excerptOf(p, "outra coisa"), /^item número 0 · /);
    assert.equal(excerptOf({ text: "Só o nome" }, "nome"), "");
  });
});

describe("a ordem e a busca", () => {
  it("da que mudou por último para a mais antiga, e as dos arquivados no fim", () => {
    const c = new Home();
    assert.deepEqual(sheetsOf(BLOCKS, (b) => c._pagesOf(b.id)).map((f) => f.p.id), ["f3", "f1", "f5", "f2", "f4"]);
  });
  it("todas as palavras, em qualquer ordem, sem acento; antes a frase, depois as palavras e, por último, com o nome do bloco", () => {
    const b = { id: "x", name: "Mercado" }, file = { id: "y", name: "Casa", archived: 1 };
    const everyOne = [
      { b, p: { id: "nome", text: "Leite" } },
      { b, p: { id: "palavras", text: "Leite do mercado" } },
      { b, p: { id: "frase", text: "O mercado LEITE" } },
      { b, p: { id: "nada", text: "Pão" } },
      { b: file, p: { id: "arquivada", text: "mercado leite" } },
    ];
    const found = (q) => search(everyOne, q).map((f) => f.p.id);
    assert.deepEqual(found("mercado leite"), ["frase", "palavras", "nome", "arquivada"]);
    assert.deepEqual(found(" LEITE   mercado"), ["palavras", "frase", "nome", "arquivada"]);
    assert.deepEqual(found("pao"), ["nada"]);
    assert.deepEqual(found("mercado"), ["palavras", "frase", "arquivada", "nome", "nada"].filter((x) => x !== "arquivada").concat("arquivada"), "o nome do bloco traz as folhas dele");
    assert.deepEqual(found("queijo"), []);
    assert.equal(search(everyOne, "  "), everyOne);
  });
});

describe("a tela", () => {
  it("uma linha por folha: a primeira linha, o bloco e o dia; as dos arquivados, só com o Incluir arquivados", () => {
    const c = new Home();
    assert.deepEqual(c.linhas(), [
      ["f3", "Peito e tríceps Treino · hoje, 11:00"],
      ["f1", "Lista da semana Mercado · hoje, 07:00"],
      ["f5", "Folha em branco Diário · ontem, 06:00"],
      ["f2", "Domingo Diário · ter, 22 dez"],
    ]);
    assert.match(text(c._renderSearch()), /4 folhas Folhas 4 folhas/, "a contagem e o cartão com o nome do que ele tem");
    click(c._renderSearch(), /A chave dos arquivados/);
    assert.deepEqual(c.linhas().at(-1), ["f4", "Roteiro de Gramado Viagem · hoje, 12:00 · arquivado"]);
  });
  it("cada folha uma vez só, com uma, vinte, vinte e uma ou duzentas", () => {
    for (const n of [1, 19, 20, 21, 40, 199, 200]) {
      const ids = new Home({ pages: manyList(n) }).ids();
      assert.deepEqual(ids, manyList(n).map((p) => p.id), `${n} folhas`);
    }
  });
  it("procurando: quantas achou, o trecho e a marca; nada achado, a frase e o Limpar", () => {
    const c = new Home();
    c._query = "pao";
    assert.match(text(c._renderSearch()), /1 folha encontrada/);
    assert.deepEqual(c.linhas(), [["f1", "Lista da semana ☐ Leite · ☐ Pão de forma Mercado · hoje, 07:00"]]);
    assert.match(render(c._renderSearch()).html, /☐ <mark>Pão<\/mark> de forma/);
    c._query = "queijo";
    assert.match(text(c._renderSearch()), /Nada com esse nome\. Tente outra palavra\./);
    click(c._renderSearch(), /Limpar embaixo/);
    assert.equal(c._query, "");
  });
  it("sem folha: por falta de bloco, por falta de folha, todas arquivadas e pelos filtros", () => {
    const le = (data) => text(new Home(data)._renderSearch());
    assert.match(le({ blocks: [], pages: [] }), /Nenhuma folha Cada folha fica dentro de um bloco\. Crie o primeiro\. Novo bloco/);
    assert.match(le({ pages: [] }), /Nenhuma folha Toque em Adicionar para escrever a primeira\.$/);
    const file = new Home({ pages: [SHEETS[3]] });
    assert.match(text(file._renderSearch()), /Todas as folhas estão em blocos arquivados\./);
    controls(file._renderSearch()).findLast((x) => x.text === "Incluir arquivados").on.click();
    assert.deepEqual(file.ids(), ["f4"]);
    stashes({ "memoria.buscar.pessoa": "Beto", "memoria.buscar.categoria": "pessoal", "memoria.buscar.arquivados": false });
    const c = new Home();
    assert.match(text(c._renderSearch()), /Nenhuma folha com esses filtros\./);
    click(c._renderSearch(), "Limpar filtros");
    assert.equal(c.ids().length, 4);
  });
  it("o Filtros vale para as folhas: as do bloco da categoria e as de quem foi escolhido (com as de todos)", () => {
    const c = new Home();
    stashes({ "memoria.buscar.categoria": "pessoal" });
    assert.deepEqual(c.ids(), ["f5", "f2"]);
    stashes({ "memoria.buscar.categoria": "sem" });
    assert.deepEqual(c.ids(), ["f3"]);
    stashes({ "memoria.buscar.categoria": "", "memoria.buscar.pessoa": "Ana" });
    assert.deepEqual(c.ids(), ["f1", "f5", "f2"]);
    assert.match(text(c._renderSearch()), /Filtros · Ana/);
  });
  it("o Agrupar por começa no Nenhum, com as mais novas da casa em cima, e guarda a escolha", () => {
    const c = new Home();
    assert.match(render(c._renderSearch()).html, /class="on" role="radio" aria-checked="true"[^>]*><svg\/?[\s\S]*?<span>Nenhum<\/span>/);
    click(c._renderSearch(), "Categoria");
    const titleList = () => [...render(c._renderSearch()).html.matchAll(/<b>([^<]*)<\/b><span class="grp-n">([^<]*)</g)].map((m) => `${m[1]}: ${m[2]}`);
    assert.deepEqual(titleList(), ["Casa: 1 folha", "Pessoal: 2 folhas", "Sem categoria: 1 folha"]);
    assert.deepEqual(c.ids(), ["f1", "f5", "f2", "f3"], "em cada grupo, da mais nova para a mais antiga");
    click(c._renderSearch(), "Pessoal 2 folhas"); // o título fecha o grupo
    assert.deepEqual(c.ids(), ["f1", "f3"]);
    assert.match(text(c._renderSearch()), /4 folhas/, "a contagem de cima é a de todas, também com um grupo fechado");
  });
  it("tocar abre a folha no bloco dela; só o que se procurou segue marcado nela", () => {
    const c = new Home();
    const plays = (q) => {
      c._query = q;
      const row = controls(c._renderSearch()).find((x) => /data-folha="f1"/.test(x.attrs));
      row.on.click({ currentTarget: { getBoundingClientRect: () => ({ top: 300 }) } });
      return [c.aberta, c._achada];
    };
    assert.deepEqual(plays(""), [["mercado", "f1"], ""]);
    assert.deepEqual(plays("leite"), [["mercado", "f1"], "f1"]);
  });
  it("o Voltar da folha: a linha dela no mesmo lugar da tela", async () => {
    const c = new Home();
    const scrolled = [];
    const main = { scrollBy: (o) => scrolled.push(o.top) };
    let row = { getBoundingClientRect: () => ({ top: 900 }) };
    c.renderRoot = { querySelector: (s) => (s === "main" ? main : s === '.page-sheet[data-folha="f1"]' ? row : null) };
    await c._sheetsInPlace();
    assert.deepEqual(scrolled, [], "sem ter aberto nenhuma");
    c._openNotebookPage(BLOCKS[1], SHEETS[0], "", { getBoundingClientRect: () => ({ top: 260 }) });
    const boards = [];
    globalThis.requestAnimationFrame = (f) => boards.push(f);
    await c._sheetsInPlace();
    await c._sheetsInPlace();
    assert.deepEqual(scrolled, [640], "uma vez só");
    row = { getBoundingClientRect: () => ({ top: 266 }) }; // as de cima, já desenhadas, têm outra altura
    while (boards.length) boards.shift()();
    assert.deepEqual(scrolled, [640, 640], "e de novo com a altura de verdade");
    c._openNotebookPage(BLOCKS[1], SHEETS[0], "", { getBoundingClientRect: () => ({ top: 260 }) });
    row = null; // foi apagada
    await c._sheetsInPlace();
    assert.deepEqual([scrolled.length, boards.length], [2, 0]);
  });
});

describe("com milhares de folhas", () => {
  /** A marca das que faltam, na tela desenhada: [ate, de] de cada lista. */
  const stillMissing = (c) => [...render(c._renderSearch()).html.matchAll(/<div class="remaining" data-ate="(\d+)" data-de="(\d+)">/g)].map((m) => [+m[1], +m[2]]);
  const everyOne = (n) => manyList(n).map((p) => p.id);
  /** A marca de uma lista como a tela a dá: onde está (top), a lista dela e o que vem depois. */
  const brand = ([until, src], top, group = ":-", after = null) => ({ dataset: { ate: String(until), de: String(src) }, closest: () => ({ dataset: { grupo: group }, nextElementSibling: null }), nextElementSibling: after, getBoundingClientRect: () => ({ top }) });
  const withScreen = (c) => {
    c.renderRoot = { querySelector: () => ({ getBoundingClientRect: () => ({ top: 0 }), scrollBy() {} }), querySelectorAll: () => [] };
    return c;
  };
  globalThis.CSS ??= { supports: () => true };

  it("as linhas à vista: as primeiras da tela, as alcançadas e as do fim; um grupo aberto nunca fica só com o título", () => {
    const g = (id, n, closed = false) => ({ id, fechado: closed, folhas: { length: n } });
    assert.deepEqual(cashRows([g("a", 1234)]), [[BATCH_SIZE, 1234]]);
    assert.deepEqual(cashRows([g("a", 150), g("b", 300), g("c", 500), g("d", 9), g("e", 40, true)]), [[150, 150], [50, 300], [20, 500], [9, 9], [0, 0]]);
    assert.deepEqual(cashRows([g("a", 1000)], { a: [400, 1000] }), [[400, 1000]]);
    assert.deepEqual(cashRows([g("a", 1000)], { a: [200, 800] }), [[200, 800]]);
    assert.deepEqual(cashRows([g("a", 1000)], { a: [800, 800] }), [[1000, 1000]], "as duas pontas se encontraram: inteira");
    assert.deepEqual(cashRows([g("a", 90)], { a: [400, 1000] }), [[90, 90]], "a lista encolheu");
  });
  it("desenha 200, conta todas, e o resto entra de 200 em 200 quando chega perto, sem repetir nem pular nenhuma", () => {
    const c = withScreen(new Home({ pages: manyList(1234) }));
    assert.match(text(c._renderSearch()), /1\.234 folhas Folhas 1\.234 folhas/);
    assert.deepEqual([c.ids(), stillMissing(c)], [everyOne(1234).slice(0, 200), [[200, 1234]]]);
    for (const n of [400, 600, 800, 1000, 1200]) {
      c._sheetsNearby([brand(stillMissing(c)[0], 1500)]);
      assert.deepEqual([c.ids(), stillMissing(c)], [everyOne(1234).slice(0, n), [[n, 1234]]]);
    }
    c._sheetsNearby([brand(stillMissing(c)[0], 1500)]);
    assert.deepEqual([c.ids(), stillMissing(c)], [everyOne(1234), []], "acabou: não há mais o que vigiar");
    assert.ok(c.desenhos >= 6);
  });
  it("outra busca, outro filtro ou outro agrupamento recomeça do alto; escrever numa folha, não", () => {
    const c = withScreen(new Home({ pages: manyList(900) }));
    c._sheetsNearby([brand((c.ids(), stillMissing(c)[0]), 1500)]);
    assert.equal(c.ids().length, 400);
    c._data = { ...c._data, pages: c._data.pages.map((p) => (p.id === "m3" ? { ...p, text: "Folha mudada" } : p)) };
    assert.equal(c.ids().length, 400);
    c._query = "folha";
    assert.equal(c.ids().length, 200);
  });
  it("o End vai à última de todas, e quem sobe encontra as de antes", async () => {
    const c = withScreen(new Home({ pages: manyList(1234) }));
    c.ids();
    const focusedOnes = [];
    const likeTheScreen = () => {
      const f = stillMissing(c)[0];
      const itemList = { querySelector: () => f && brand(f, 5000, ":-", f[1] < 1234 ? { firstElementChild: null } : null) };
      const rows = c.ids().map((id) => ({ id, focus: () => focusedOnes.push(id) }));
      c.renderRoot = { activeElement: { matches: (s) => s === ".page-sheet" }, querySelector: () => ({ getBoundingClientRect: () => ({ top: 0 }) }), querySelectorAll: (s) => (s === ".page-sheet" ? rows : [itemList]) };
    };
    likeTheScreen();
    Object.defineProperty(c, "updateComplete", { get: () => (likeTheScreen(), Promise.resolve()) });
    const keyName = (key) => ({ key, parado: 0, preventDefault() { this.parado++; }, stopImmediatePropagation() { this.parado++; } });
    const arrow = keyName("ArrowDown");
    await c._sheetsEnd(arrow);
    assert.deepEqual([arrow.parado, focusedOnes], [0, []], "as outras teclas são do keyboard-keys.js");
    const end = keyName("End");
    await c._sheetsEnd(end);
    assert.deepEqual([end.parado, focusedOnes], [2, ["m1233"]]);
    assert.deepEqual(stillMissing(c), [[200, 1200]]);
    assert.deepEqual(c.ids(), [...everyOne(1234).slice(0, 200), ...everyOne(1234).slice(1200)]);
    await c._sheetsEnd(keyName("End"));
    assert.deepEqual(stillMissing(c), [[200, 1200]], "outro End não traz mais");
    c._sheetsNearby([brand([200, 1200], -900, ":-", { firstElementChild: { getBoundingClientRect: () => ({ top: 40 }) } })]);
    assert.deepEqual(stillMissing(c), [[200, 1000]], "de baixo para cima, entram as de antes das que já se veem");
    for (let i = 0; i < 4; i++) c._sheetsNearby([brand(stillMissing(c)[0], -900)]);
    assert.deepEqual([c.ids(), stillMissing(c)], [everyOne(1234), []]);
  });
  it("com a lista inteira na tela, o End é o do keyboard-keys.js", async () => {
    const c = new Home();
    c.renderRoot = { activeElement: { matches: () => true }, querySelectorAll: () => [{ querySelector: () => null }] };
    const e = { key: "End", preventDefault() { assert.fail(); }, stopImmediatePropagation() { assert.fail(); } };
    await c._sheetsEnd(e);
    c.renderRoot = { activeElement: { matches: () => false } }; // o foco noutro lugar
    await c._sheetsEnd(e);
    c.renderRoot = null;
    await c._sheetsEnd(e);
  });
  it("sem o overflow-anchor (o Safari), o que entra em cima não empurra a tela", async () => {
    const real = CSS.supports;
    CSS.supports = () => false;
    try {
      const c = new Home({ pages: manyList(1234) });
      c.ids();
      const scrolled = [];
      let top = 40;
      c.renderRoot = { querySelector: () => ({ getBoundingClientRect: () => ({ top: 0 }), scrollBy: (o) => scrolled.push(o.top) }) };
      c._sheetsNearby([brand([200, 1200], -900, ":-", { firstElementChild: { getBoundingClientRect: () => ({ top: top }) } })]);
      top = 13040;
      await c.updateComplete;
      await null;
      assert.deepEqual(scrolled, [13000]);
      c._sheetsNearby([brand([200, 1000], 1500)]);
      await null;
      assert.deepEqual(scrolled, [13000], "o que entra embaixo não mexe em nada");
    } finally {
      CSS.supports = real;
    }
  });
  it("só vigia enquanto falta alguma, dentro do que rola e com folga", () => {
    const c = new Home({ pages: manyList(1234) });
    c.ids();
    const watchmen = [];
    globalThis.IntersectionObserver = class {
      constructor(calls, op) { Object.assign(this, { chama: calls, op, vistos: [] }); watchmen.push(this); }
      observe(el) { this.vistos.push(el); }
      disconnect() { this.parou = true; }
    };
    const f = brand([200, 1234], 1500);
    let na = [f];
    const main = { getBoundingClientRect: () => ({ top: 0 }) };
    c.renderRoot = { querySelector: () => main, querySelectorAll: () => na };
    c._sheetsWatch();
    assert.deepEqual([watchmen[0].vistos, watchmen[0].op], [[f], { root: main, rootMargin: "1600px 0px" }]);
    watchmen[0].chama([{ isIntersecting: false, target: f }]);
    assert.equal(c.ids().length, 200);
    watchmen[0].chama([{ isIntersecting: true, target: f }]);
    assert.equal(c.ids().length, 400);
    na = [];
    c._sheetsWatch();
    assert.deepEqual([watchmen.length, watchmen[0].parou, c._folhasOlho], [1, true, null]);
  });
  it("a mesma lista enquanto nada muda, e o texto é lido antes da primeira letra do Procurar, aos poucos", () => {
    mock.timers.enable({ apis: ["setTimeout"] });
    try {
      let readItems = 0;
      const pages = manyList(700).map((p) => ({ ...p, get text() { readItems++; return "Leite"; } }));
      const c = new Home({ pages });
      const seenItems = c._watchedItems("*");
      const single = c._screenSheets(seenItems, "");
      assert.equal(c._screenSheets(c._watchedItems("*"), ""), single);
      assert.equal(readItems, 0, "abrir a tela não lê o texto de todas");
      mock.timers.tick(20);
      assert.equal(readItems, 300);
      mock.timers.tick(20);
      mock.timers.tick(20);
      mock.timers.tick(20);
      assert.equal(readItems, 700);
      assert.equal(c._screenSheets(seenItems, "leite").length, 700);
      assert.equal(c._screenSheets(seenItems, "lei").length, 700);
      assert.equal(readItems, 700, "a busca usa o que já foi lido");
      c._data = { ...c._data };
      assert.notEqual(c._screenSheets(seenItems, ""), single, "os dados mudaram: outra lista");
      c.disconnectedCallback();
      mock.timers.tick(100);
    } finally {
      mock.timers.reset();
    }
  });
  it("a tecla é ouvida enquanto a tela existe", () => {
    const listens = [];
    const before = [window.addEventListener, window.removeEventListener];
    window.addEventListener = (...a) => listens.push(["liga", ...a]);
    window.removeEventListener = (...a) => listens.push(["desliga", ...a]);
    try {
      const c = new Home();
      c.connectedCallback();
      c.disconnectedCallback();
      assert.deepEqual(listens.map((x) => [x[0], x[1], x[3]]), [["liga", "keydown", true], ["desliga", "keydown", true]]);
      assert.equal(listens[0][2], listens[1][2]);
    } finally {
      [window.addEventListener, window.removeEventListener] = before;
    }
  });
});