// O leitor de código de barras na Tela cheia do CorrerIA (frontend/src/core/barcode.js): o cupom lido sem nenhum campo escolhido vai para a Conversa
// de quem está em volta; o que é digitado, não. As chaves são inventadas, com o dígito certo.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";

globalThis.location = new URL("http://casa.exemplo/?painel=1&conversa=1");
await import("./_lit.mjs");
const { BarcodeMixin } = await import("../frontend/src/core/barcode.js");

/** Uma chave de acesso com o último número certo. */
function chave(mod = "65", mes = "11", cnpj = "00000000000000") {
  const base = `3526${mes}${cnpj}${mod}001000000001100000001`.padEnd(43, "7").slice(0, 43);
  let soma = 0;
  [...base].reverse().forEach((n, i) => (soma += (n.charCodeAt(0) - 48) * (2 + (i % 8))));
  return base + (soma % 11 < 2 ? 0 : 11 - (soma % 11));
}
const CUPOM = chave();

function tela(o = {}) {
  const t = new (BarcodeMixin(class {}))();
  t.foi = [];
  t._tellParent = (...a) => t.foi.push(a);
  Object.assign(t, o);
  return t;
}
/** As teclas do leitor, uma atrás da outra; devolve quantas ele não deixou seguir. */
function bipa(t, teclas, { cada = 5, ...ev } = {}) {
  let parou = 0;
  for (const key of teclas) {
    mock.timers.tick(cada);
    t._onBipNfce({ key, target: {}, preventDefault: () => parou++, stopPropagation() {}, ...ev });
  }
  return parou;
}
beforeEach(() => mock.timers.enable({ apis: ["Date", "setTimeout"], now: 1e12 }));
afterEach(() => mock.timers.reset());

describe("o cupom lido", () => {
  it("a chave de 44 números com o Enter do leitor vai para a Conversa", () => {
    const t = tela();
    assert.equal(bipa(t, [...CUPOM, "Enter"]), 1, "o Enter não abre nada na tela");
    assert.deepEqual(t.foi, [["nfce", { texto: CUPOM }]]);
  });

  it("o leitor que não manda o Enter: vai sozinha logo depois; e o endereço do QR Code também vai", () => {
    const t = tela();
    bipa(t, [...CUPOM]);
    assert.deepEqual(t.foi, []);
    mock.timers.tick(260);
    assert.equal(t.foi.length, 1);
    const qr = "https://www.sefaz.exemplo/nfce?p=1|2|3";
    bipa(t, [...qr, "Tab"]);
    assert.deepEqual(t.foi[1], ["nfce", { texto: qr }]);
  });

  it("a chave de uma empresa com letras no CNPJ também, na nota e no endereço", () => {
    const letras = chave("65", "11", "12ABC34501DE35");
    const t = tela();
    bipa(t, [...letras, "Enter"]);
    assert.deepEqual(t.foi, [["nfce", { texto: letras }]]);
    assert.equal(t._ehCupomNfce(letras.replace(/(.{4})/g, "$1 ")), true);
    assert.equal(t._ehCupomNfce(`https://sat.exemplo/${letras}`), true);
    assert.equal(t._ehCupomNfce(letras.slice(0, 43) + ((Number(letras[43]) + 1) % 10)), false);
  });

  it("o que não é um cupom não sai da tela", () => {
    const errada = CUPOM.slice(0, 43) + ((Number(CUPOM[43]) + 1) % 10);
    for (const texto of [errada, chave("57"), chave("65", "13"), "7891000100103", "https://casa.exemplo/receita", "bom dia, tudo bem?"]) {
      const t = tela();
      bipa(t, [...texto, "Enter"]);
      mock.timers.tick(300);
      assert.deepEqual(t.foi, [], texto);
    }
    assert.equal(tela()._ehCupomNfce(`${CUPOM}\n${CUPOM}`), false);
    assert.equal(tela()._ehCupomNfce(`https://sat.exemplo/${CUPOM}`), true);
    assert.equal(tela()._ehCupomNfce(""), false);
  });
});

describe("o que é da pessoa fica com a pessoa", () => {
  it("quem digita devagar, num campo, num atalho ou com uma janela aberta não é o leitor", () => {
    const devagar = tela();
    bipa(devagar, [...CUPOM, "Enter"], { cada: 200 });
    const campo = tela();
    bipa(campo, [...CUPOM, "Enter"], { target: { closest: () => ({}) } });
    const janela = tela({ _sheet: "item" });
    bipa(janela, [...CUPOM, "Enter"]);
    for (const t of [devagar, campo, janela]) assert.deepEqual(t.foi, []);
  });

  it("uma tecla no meio que não é do leitor recomeça; o Shift das letras, não", () => {
    const t = tela();
    bipa(t, [...CUPOM.slice(0, 20), "ArrowDown", ...CUPOM.slice(20), "Enter"]);
    bipa(t, [...CUPOM.slice(0, 20)]);
    bipa(t, ["c"], { ctrlKey: true });
    bipa(t, [...CUPOM.slice(20), "Enter"]);
    assert.deepEqual(t.foi, []);
    bipa(t, ["Shift", ...CUPOM, "Enter"]);
    assert.equal(t.foi.length, 1);
    bipa(t, [..."x".repeat(501)]);
    assert.equal(t._bipBuf, "", "um texto sem fim não fica guardado");
    bipa(t, [...CUPOM.slice(0, 5)]);
    t._cam = {};
    bipa(t, ["1"]);
    assert.equal(t._bipBuf, "", "a câmera abriu no meio");
    t._cam = null;
    bipa(t, [...CUPOM.slice(0, 5)]);
    bipa(t, ["1"], { target: { closest: () => ({}) } });
    assert.equal(t._bipBuf, "");
  });
});
