// Os cartões e os campos que fecham pelo título (shared/lit/folds.js e o components/folds.js de cada app): o que fecha, o que o aparelho lembra e o que
// o campo fechado mostra. O mesmo teste no ResolvIA e no MemorIA (o CronologIA tem o dele).
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { novaPagina } from "./_pagina.mjs";
import { APP_NOME } from "./_source.mjs";

novaPagina();
const { APP } = await import("../frontend/src/core/app.js");
const { FoldsMixin } = await import("../frontend/src/components/folds.js");
const { foldKeyOf } = await import("../frontend/src/shared/folds.js");

let guardado = {};
let cheio = false;
globalThis.localStorage = {
  getItem: (k) => {
    if (cheio) throw new Error("janela anônima");
    return guardado[k] ?? null;
  },
  setItem: (k, v) => {
    if (cheio) throw new Error("janela anônima");
    guardado[k] = v;
  },
};
const CARTOES = `${APP.chave}-fechadas`;
const CAMPOS = `${APP.chave}-campos`;
beforeEach(() => ((guardado = {}), (cheio = false)));

/** A tela com esse HTML. */
function tela(html) {
  const p = novaPagina();
  const ordem = [];
  p.win.semPular = { segurar: (t) => ordem.push(["segurou", t]), acertar: () => ordem.push(["acertou"]) };
  p.html(html);
  const t = new (FoldsMixin(class {}))();
  Object.assign(t, { renderRoot: p.doc.body, vibrou: [], _haptic: (x) => t.vibrou.push(x), ordem, $: (s) => p.doc.body.querySelector(s) });
  t._applyFolds();
  t._applyFieldFolds();
  return t;
}
const cartao = (titulo, extra = "") => `<div class="panel" ${extra}><div class="mais-head"><h2>${titulo}</h2></div><p>dentro</p></div>`;
const campo = (titulo, dentro, extra = "") => `<div class="field" ${extra}><span class="flabel">${titulo}</span>${dentro}</div>`;
const fechado = (el) => el.classList.contains("fechada") || el.classList.contains("shut");

describe("os cartões", () => {
  it("cada um com título fecha com um toque nele, e o aparelho lembra", () => {
    const t = tela(cartao("Exportar") + cartao("Apagados", 'id="apagados"') + '<div class="panel" id="solto"><p>sem título</p></div>');
    const [exportar] = t.renderRoot.children;
    const titulo = exportar.querySelector(".mais-head");
    assert.deepEqual([titulo.getAttribute("role"), titulo.getAttribute("aria-expanded"), titulo.getAttribute("tabindex")], ["button", "true", "-1"]);
    t._toggleFold(titulo);
    assert.equal(fechado(exportar), true);
    assert.equal(titulo.getAttribute("aria-expanded"), "false");
    assert.deepEqual(t.ordem, [["segurou", titulo], ["acertou"]], "o título tocado não sai do lugar na tela");
    assert.deepEqual(t.vibrou, ["light"]);
    t._toggleFold(t.$("#apagados .mais-head"));
    assert.deepEqual(JSON.parse(guardado[CARTOES]), ["Exportar", "apagados"], "pelo id ou, sem ele, pelo título");
    assert.equal(t.$("#solto").classList.contains("dobra"), false);
    const depois = tela(cartao("Exportar") + cartao("Importar"));
    assert.deepEqual([...depois.renderRoot.children].map(fechado), [true, false], "abrindo o app de novo");
    depois._toggleFold(depois.$(".mais-head"));
    assert.equal(fechado(depois.$(".panel")), false);
    assert.deepEqual(JSON.parse(guardado[CARTOES]), ["apagados"]);
  });

  it("o que começa fechado abre com um toque; procurando, fica aberto", () => {
    const t = tela(cartao("Inativas", "data-inicio-fechado") + cartao("Ocultas", "data-inicio-fechado").replace('class="panel"', 'class="panel buscando"'));
    const [inativas, ocultas] = t.renderRoot.children;
    assert.deepEqual([fechado(inativas), fechado(ocultas)], [true, false]);
    t._toggleFold(inativas.querySelector(".mais-head"));
    assert.equal(fechado(inativas), false);
  });

  it("numa janela anônima, vale só por agora; o que o aparelho guardou estragado não derruba", () => {
    cheio = true;
    const t = tela(cartao("Exportar"));
    t._toggleFold(t.$(".mais-head"));
    assert.equal(fechado(t.$(".panel")), true);
    cheio = false;
    guardado = { [CARTOES]: "{", [CAMPOS]: "{" };
    const o = tela(cartao("Exportar") + `<div class="sheet">${campo("Lista", '<div class="chip-row"></div>')}</div>`);
    assert.equal(fechado(o.$(".panel")), false);
    assert.equal(fechado(o.$(".field")), false);
  });

  it("um cartão sem nada que o identifique não fecha", () => {
    assert.equal(foldKeyOf(null), "");
    const t = tela('<div class="panel"><div class="mais-head"></div></div><div class="panel" data-card="hoje"><div class="mais-head"></div></div>');
    t._toggleFold(t.$(".mais-head"));
    assert.equal(guardado[CARTOES], undefined);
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
  const LISTA = campo("Lista", '<div class="chip-row"><button class="on">Casa</button><button>Mercado</button></div>');
  it("os de escolha fecham pelo título, e o fechado mostra o que está escolhido; os de escrever, não", () => {
    const t = tela(`<div class="sheet">${LISTA}${campo("Nome", '<input value="Café" />')}</div>`);
    const [lista, nome] = t.$(".sheet").children;
    assert.deepEqual([lista, nome].map((f) => f.classList.contains("dobravel")), [true, false]);
    const titulo = lista.querySelector(".flabel");
    t._toggleField(titulo);
    assert.equal(fechado(lista), true);
    assert.deepEqual([titulo.getAttribute("aria-expanded"), titulo.getAttribute("data-val")], ["false", "Casa"]);
    assert.deepEqual(JSON.parse(guardado[CAMPOS]).length, 1);
    assert.equal(fechado(tela(`<div class="sheet">${LISTA}</div>`).$(".field")), true, "na próxima janela, continua fechado");
    t._toggleField(titulo);
    assert.equal(fechado(lista), false);
    assert.deepEqual(JSON.parse(guardado[CAMPOS]), []);
  });

  it("os que só este app tem também fecham", () => {
    const [titulo, dentro] = { resolvia: ["Ícone", '<div class="icon-grid"></div>'], memoria: ["Papel", '<div class="papers"></div>'] }[APP_NOME];
    const t = tela(`<div class="sheet">${campo(titulo, dentro)}</div>`);
    assert.equal(t.$(".field").classList.contains("dobravel"), true);
  });

  it("o mesmo campo com um e com vários (Cômodo, Cômodos) é um só", () => {
    const um = { resolvia: ["Cômodo", "Cômodos"], memoria: ["Cômodo", "Cômodos"] }[APP_NOME].map((t) => campo(t, '<div class="chip-row"></div>', 'data-chave="Cômodo"'));
    const t = tela(`<div class="sheet">${um[0]}</div>`);
    t._toggleField(t.$(".flabel"));
    assert.equal(fechado(tela(`<div class="sheet">${um[1]}</div>`).$(".field")), true);
  });

  it("o que foi fechado com o nome de antes continua fechado", { skip: APP_NOME !== "resolvia" }, () => {
    guardado[CAMPOS] = '["Repetir","Lista"]';
    const t = tela(`<div class="sheet">${campo("Repete", '<div class="chip-row"></div>')}${campo("Prazo", '<div class="chip-row"></div>')}</div>`);
    assert.deepEqual([...t.$(".sheet").children].map(fechado), [true, false]);
  });

  it("sem título ou numa janela anônima, nada quebra", () => {
    cheio = true;
    const t = tela(`<div class="sheet"><div class="field"><div class="chip-row"></div></div>${campo("", '<div class="chip-row"></div>')}${LISTA}</div>`);
    const [sem, vazio, lista] = t.$(".sheet").children;
    assert.deepEqual([sem, vazio].map((f) => f.classList.contains("dobravel")), [false, false]);
    t._toggleField(vazio.querySelector(".flabel"));
    assert.deepEqual(t.vibrou, []);
    t._toggleField(lista.querySelector(".flabel"));
    assert.equal(fechado(lista), true);
  });
});
