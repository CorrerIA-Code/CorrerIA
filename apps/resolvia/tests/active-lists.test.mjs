// ResolvIA. Listas inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import "./_lit.mjs";
import { readFileSync } from "./_source.mjs";
const { FoldsMixin } = await import("../frontend/src/components/folds.js");

const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
const css = readFileSync(new URL("../frontend/src/styles/styles.js", import.meta.url), "utf8").replace(/\s+/g, " ");

const applyFolds = FoldsMixin(class {}).prototype._applyFolds;

/** Um cartão de mentira, com o id, o título e as classes. */
function card(id, { inicio: start = false, buscando: searching = false, sobre: about = false } = {}) {
  const cls = new Set(searching ? ["buscando"] : []);
  const attrs = {};
  const head = { setAttribute: (k, v) => (attrs[k] = v), attrs };
  const card = {
    id,
    dataset: {},
    head,
    classList: { add: (c) => cls.add(c), toggle: (c, on) => (on ? cls.add(c) : cls.delete(c)), contains: (c) => cls.has(c), cls },
    hasAttribute: (n) => n === "data-inicio-fechado" && start,
    querySelector: () => null,
    closest: (s) => (about && s === ".about" ? {} : null),
  };
  head.parentElement = card;
  return card;
}
const run = (cards, closedList) => applyFolds.call({ renderRoot: { querySelectorAll: () => cards.map((c) => c.head) }, _closedCards: () => new Set(closedList) });

describe("2.153.0: Mais › Listas, os cartões Ativas e Inativas", () => {
  it("o Inativas começa fechado; guardado, abre; procurando, fica aberto; o Ativas, como os outros cartões", () => {
    const at = card("listas-ativas");
    const ina = card("listas-inativas", { inicio: true });
    run([at, ina], []);
    assert.deepEqual([at.classList.contains("fechada"), ina.classList.contains("fechada")], [false, true]);
    assert.equal(ina.head.attrs["aria-expanded"], "false");
    run([at, ina], ["listas-ativas", "listas-inativas"]);
    assert.deepEqual([at.classList.contains("fechada"), ina.classList.contains("fechada")], [true, false], "a chave guardada troca o de início");
    const didFind = card("listas-inativas", { inicio: true, buscando: true });
    run([didFind], []);
    assert.equal(didFind.classList.contains("fechada"), false, "procurando: aberto, para ver o que casou");
    run([card("")], []);
  });

  it("2.177.1: os cartões do Sobre dobram como os outros, e o fechado guardado vale", () => {
    const about = card("Por que CorrerIA?", { sobre: true });
    const other = card("falar");
    run([about, other], ["Por que CorrerIA?"]);
    assert.deepEqual([about.classList.contains("dobra"), about.classList.contains("fechada"), about.head.attrs["aria-expanded"]], [true, true, "false"]);
    assert.deepEqual([other.classList.contains("dobra"), other.head.attrs["aria-expanded"]], [true, "true"]);
  });

  it("dois cartões com o título e quantas; o Inativas só com alguma desligada; o Abrir tudo ao lado do Procurar", () => {
    const fn = src.slice(src.indexOf("  _renderListsTab() {"), src.indexOf("  _renderRulesPanels() {"));
    assert.match(fn, /<section class="panel lists-panel" id="listas-ativas" data-resultados>\s*\$\{hdr\("list-checks", "Ativas", on\.length\)\}/);
    assert.match(fn, /off\.length\s*\? html`<section class="panel lists-panel inativas \$\{searching \? "buscando" : ""\}" id="listas-inativas" data-inicio-fechado data-resultados>\$\{hdr\("eye-off", "Inativas", off\.length\)\}/);
    assert.match(fn, /this\._foldAll\("\.lists-panel > \.mais-head", this\._L\.length < 2\)/);
    assert.match(fn, /this\._searchField\("listas", "Procurar lista", !on\.length && !off\.length, fold\)/);
    assert.doesNotMatch(src, /offFold|_renderFold|inact-head/, "saiu a linha Inativas (n)");
  });
});

describe("2.153.0: Minhas listas em duas colunas, com as linhas", () => {
  it("a deitada entre uma linha e outra, a em pé no meio e, na última sozinha, a de cima até o fim", () => {
    assert.match(css, /\.panel\.grp > \.list-card \{ border-top: 1px solid var\(--rv-line\); border-bottom: 0; \}/);
    assert.match(css, /\.panel\.grp > \.list-card:nth-child\(-n \+ 2 of \.list-card\) \{ border-top: 0; \}/);
    assert.match(css, /\.panel\.grp > \.list-card:nth-child\(odd of \.list-card\) \{ padding-right: 14px; box-shadow: inset -1px 0 0 var\(--rv-line\); \}/);
    assert.match(css, /\.panel\.grp > \.list-card:nth-child\(odd of \.list-card\):nth-last-child\(1 of \.list-card\):not\(:nth-child\(1 of \.list-card\)\)::after \{ content: "";/);
    assert.match(css, /\.panel\.grp > \.list-card \{ position: relative; \}/);
    assert.doesNotMatch(css, /\.panel\.grp > \.list-card, \.panel\.grp > \.list-card:nth-child\(odd of \.list-card\) \{ border-top: 0; box-shadow: none; \}/, "saiu o sem linhas da 2.121.0");
  });
});
