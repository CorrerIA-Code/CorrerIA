// Os cartões e os campos que fecham pelo título (shared/lit/folds.js e o components/folds.js de cada app): o que fecha, o que o aparelho lembra e o que
// o campo fechado mostra. O mesmo teste no ResolvIA e no MemorIA (o CronologIA tem o dele).
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { newPage } from "./_page.mjs";
import { APP_NAME } from "./_source.mjs";

newPage();
const { APP } = await import("../frontend/src/core/app.js");
const { FoldsMixin } = await import("../frontend/src/components/folds.js");
const { foldKeyOf } = await import("../frontend/src/shared/folds.js");

let kept = {};
let full = false;
globalThis.localStorage = {
  getItem: (k) => {
    if (full) throw new Error("janela anônima");
    return kept[k] ?? null;
  },
  setItem: (k, v) => {
    if (full) throw new Error("janela anônima");
    kept[k] = v;
  },
};
const CARDS = `${APP.chave}-fechadas`;
const FIELDS = `${APP.chave}-campos`;
beforeEach(() => ((kept = {}), (full = false)));

/** A tela com esse HTML. */
function screen(html) {
  const p = newPage();
  const order = [];
  p.win.semPular = { segurar: (t) => order.push(["segurou", t]), acertar: () => order.push(["acertou"]) };
  p.html(html);
  const t = new (FoldsMixin(class {}))();
  Object.assign(t, { renderRoot: p.doc.body, vibrou: [], _haptic: (x) => t.vibrou.push(x), ordem: order, $: (s) => p.doc.body.querySelector(s) });
  t._applyFolds();
  t._applyFieldFolds();
  return t;
}
const card = (title, extra = "") => `<div class="panel" ${extra}><div class="mais-head"><h2>${title}</h2></div><p>dentro</p></div>`;
const field = (title, inside, extra = "") => `<div class="field" ${extra}><span class="flabel">${title}</span>${inside}</div>`;
const closed = (el) => el.classList.contains("fechada") || el.classList.contains("shut");

describe("os cartões", () => {
  it("cada um com título fecha com um toque nele, e o aparelho lembra", () => {
    const t = screen(card("Exportar") + card("Apagados", 'id="apagados"') + '<div class="panel" id="solto"><p>sem título</p></div>');
    const [exportData] = t.renderRoot.children;
    const title = exportData.querySelector(".mais-head");
    assert.deepEqual([title.getAttribute("role"), title.getAttribute("aria-expanded"), title.getAttribute("tabindex")], ["button", "true", "-1"]);
    t._toggleFold(title);
    assert.equal(closed(exportData), true);
    assert.equal(title.getAttribute("aria-expanded"), "false");
    assert.deepEqual(t.ordem, [["segurou", title], ["acertou"]], "o título tocado não sai do lugar na tela");
    assert.deepEqual(t.vibrou, ["light"]);
    t._toggleFold(t.$("#apagados .mais-head"));
    assert.deepEqual(JSON.parse(kept[CARDS]), ["Exportar", "apagados"], "pelo id ou, sem ele, pelo título");
    assert.equal(t.$("#solto").classList.contains("dobra"), false);
    const after = screen(card("Exportar") + card("Importar"));
    assert.deepEqual([...after.renderRoot.children].map(closed), [true, false], "abrindo o app de novo");
    after._toggleFold(after.$(".mais-head"));
    assert.equal(closed(after.$(".panel")), false);
    assert.deepEqual(JSON.parse(kept[CARDS]), ["apagados"]);
  });

  it("o que começa fechado abre com um toque; procurando, fica aberto", () => {
    const t = screen(card("Inativas", "data-inicio-fechado") + card("Ocultas", "data-inicio-fechado").replace('class="panel"', 'class="panel buscando"'));
    const [inactiveList, hidden] = t.renderRoot.children;
    assert.deepEqual([closed(inactiveList), closed(hidden)], [true, false]);
    t._toggleFold(inactiveList.querySelector(".mais-head"));
    assert.equal(closed(inactiveList), false);
  });

  it("numa janela anônima, vale só por agora; o que o aparelho guardou estragado não derruba", () => {
    full = true;
    const t = screen(card("Exportar"));
    t._toggleFold(t.$(".mais-head"));
    assert.equal(closed(t.$(".panel")), true);
    full = false;
    kept = { [CARDS]: "{", [FIELDS]: "{" };
    const o = screen(card("Exportar") + `<div class="sheet">${field("Lista", '<div class="chip-row"></div>')}</div>`);
    assert.equal(closed(o.$(".panel")), false);
    assert.equal(closed(o.$(".field")), false);
  });

  it("um cartão sem nada que o identifique não fecha", () => {
    assert.equal(foldKeyOf(null), "");
    const t = screen('<div class="panel"><div class="mais-head"></div></div><div class="panel" data-card="hoje"><div class="mais-head"></div></div>');
    t._toggleFold(t.$(".mais-head"));
    assert.equal(kept[CARDS], undefined);
    assert.equal(foldKeyOf(t.renderRoot.children[1]), "hoje");
  });

  it("antes do primeiro desenho, nada a fazer", () => {
    const t = new (FoldsMixin(class {}))();
    t._applyFolds();
    t.renderRoot = {};
    t._applyFieldFolds();
    assert.equal(t._fechadas, undefined);
  });
});

describe("os campos de uma janela", () => {
  const ITEM_LIST = field("Lista", '<div class="chip-row"><button class="on">Casa</button><button>Mercado</button></div>');
  it("os de escolha fecham pelo título, e o fechado mostra o que está escolhido; os de escrever, não", () => {
    const t = screen(`<div class="sheet">${ITEM_LIST}${field("Nome", '<input value="Café" />')}</div>`);
    const [itemList, name] = t.$(".sheet").children;
    assert.deepEqual([itemList, name].map((f) => f.classList.contains("dobravel")), [true, false]);
    const title = itemList.querySelector(".flabel");
    t._toggleField(title);
    assert.equal(closed(itemList), true);
    assert.deepEqual([title.getAttribute("aria-expanded"), title.getAttribute("data-val")], ["false", "Casa"]);
    assert.deepEqual(JSON.parse(kept[FIELDS]).length, 1);
    assert.equal(closed(screen(`<div class="sheet">${ITEM_LIST}</div>`).$(".field")), true, "na próxima janela, continua fechado");
    t._toggleField(title);
    assert.equal(closed(itemList), false);
    assert.deepEqual(JSON.parse(kept[FIELDS]), []);
  });

  it("os que só este app tem também fecham", () => {
    const [title, inside] = { resolvia: ["Ícone", '<div class="icon-grid"></div>'], memoria: ["Papel", '<div class="papers"></div>'] }[APP_NAME];
    const t = screen(`<div class="sheet">${field(title, inside)}</div>`);
    assert.equal(t.$(".field").classList.contains("dobravel"), true);
  });

  it("o mesmo campo com um e com vários (Cômodo, Cômodos) é um só", () => {
    const one = { resolvia: ["Cômodo", "Cômodos"], memoria: ["Cômodo", "Cômodos"] }[APP_NAME].map((t) => field(t, '<div class="chip-row"></div>', 'data-chave="Cômodo"'));
    const t = screen(`<div class="sheet">${one[0]}</div>`);
    t._toggleField(t.$(".flabel"));
    assert.equal(closed(screen(`<div class="sheet">${one[1]}</div>`).$(".field")), true);
  });

  it("o que foi fechado com o nome de antes continua fechado", { skip: APP_NAME !== "resolvia" }, () => {
    kept[FIELDS] = '["Repetir","Lista"]';
    const t = screen(`<div class="sheet">${field("Repete", '<div class="chip-row"></div>')}${field("Prazo", '<div class="chip-row"></div>')}</div>`);
    assert.deepEqual([...t.$(".sheet").children].map(closed), [true, false]);
  });

  it("sem título ou numa janela anônima, nada quebra", () => {
    full = true;
    const t = screen(`<div class="sheet"><div class="field"><div class="chip-row"></div></div>${field("", '<div class="chip-row"></div>')}${ITEM_LIST}</div>`);
    const [without, empty, itemList] = t.$(".sheet").children;
    assert.deepEqual([without, empty].map((f) => f.classList.contains("dobravel")), [false, false]);
    t._toggleField(empty.querySelector(".flabel"));
    assert.deepEqual(t.vibrou, []);
    t._toggleField(itemList.querySelector(".flabel"));
    assert.equal(closed(itemList), true);
  });
});
