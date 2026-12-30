// O leitor de código de barras na Tela cheia do CorrerIA (frontend/src/core/barcode.js): o cupom lido sem nenhum campo escolhido vai para a Conversa
// de quem está em volta; o que é digitado, não. As chaves são inventadas, com o dígito certo.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";

globalThis.location = new URL("http://casa.exemplo/?painel=1&conversa=1");
await import("./_lit.mjs");
const { BarcodeMixin } = await import("../frontend/src/core/barcode.js");

/** Uma chave de acesso com o último número certo. */
function key(mod = "65", month = "11", cnpj = "00000000000000") {
  const base = `3526${month}${cnpj}${mod}001000000001100000001`.padEnd(43, "7").slice(0, 43);
  let total = 0;
  [...base].reverse().forEach((n, i) => (total += (n.charCodeAt(0) - 48) * (2 + (i % 8))));
  return base + (total % 11 < 2 ? 0 : 11 - (total % 11));
}
const COUPON = key();

function screen(o = {}) {
  const t = new (BarcodeMixin(class {}))();
  t.foi = [];
  t._tellParent = (...a) => t.foi.push(a);
  Object.assign(t, o);
  return t;
}
/** As teclas do leitor, uma atrás da outra; devolve quantas ele não deixou seguir. */
function beeps(t, keyNames, { cada: each = 5, ...ev } = {}) {
  let hasStopped = 0;
  for (const key of keyNames) {
    mock.timers.tick(each);
    t._onBipNfce({ key, target: {}, preventDefault: () => hasStopped++, stopPropagation() {}, ...ev });
  }
  return hasStopped;
}
beforeEach(() => mock.timers.enable({ apis: ["Date", "setTimeout"], now: 1e12 }));
afterEach(() => mock.timers.reset());

describe("o cupom lido", () => {
  it("a chave de 44 números com o Enter do leitor vai para a Conversa", () => {
    const t = screen();
    assert.equal(beeps(t, [...COUPON, "Enter"]), 1, "o Enter não abre nada na tela");
    assert.deepEqual(t.foi, [["nfce", { texto: COUPON }]]);
  });

  it("o leitor que não manda o Enter: vai sozinha logo depois; e o endereço do QR Code também vai", () => {
    const t = screen();
    beeps(t, [...COUPON]);
    assert.deepEqual(t.foi, []);
    mock.timers.tick(260);
    assert.equal(t.foi.length, 1);
    const qr = "https://www.sefaz.exemplo/nfce?p=1|2|3";
    beeps(t, [...qr, "Tab"]);
    assert.deepEqual(t.foi[1], ["nfce", { texto: qr }]);
  });

  it("a chave de uma empresa com letras no CNPJ também, na nota e no endereço", () => {
    const letters = key("65", "11", "12ABC34501DE35");
    const t = screen();
    beeps(t, [...letters, "Enter"]);
    assert.deepEqual(t.foi, [["nfce", { texto: letters }]]);
    assert.equal(t._isNfceCoupon(letters.replace(/(.{4})/g, "$1 ")), true);
    assert.equal(t._isNfceCoupon(`https://sat.exemplo/${letters}`), true);
    assert.equal(t._isNfceCoupon(letters.slice(0, 43) + ((Number(letters[43]) + 1) % 10)), false);
  });

  it("o que não é um cupom não sai da tela", () => {
    const wrong = COUPON.slice(0, 43) + ((Number(COUPON[43]) + 1) % 10);
    for (const text of [wrong, key("57"), key("65", "13"), "7891000100103", "https://casa.exemplo/receita", "bom dia, tudo bem?"]) {
      const t = screen();
      beeps(t, [...text, "Enter"]);
      mock.timers.tick(300);
      assert.deepEqual(t.foi, [], text);
    }
    assert.equal(screen()._isNfceCoupon(`${COUPON}\n${COUPON}`), false);
    assert.equal(screen()._isNfceCoupon(`https://sat.exemplo/${COUPON}`), true);
    assert.equal(screen()._isNfceCoupon(""), false);
  });
});

describe("o que é da pessoa fica com a pessoa", () => {
  it("quem digita devagar, num campo, num atalho ou com uma janela aberta não é o leitor", () => {
    const slowly = screen();
    beeps(slowly, [...COUPON, "Enter"], { cada: 200 });
    const field = screen();
    beeps(field, [...COUPON, "Enter"], { target: { closest: () => ({}) } });
    const dialog = screen({ _sheet: "item" });
    beeps(dialog, [...COUPON, "Enter"]);
    for (const t of [slowly, field, dialog]) assert.deepEqual(t.foi, []);
  });

  it("uma tecla no meio que não é do leitor recomeça; o Shift das letras, não", () => {
    const t = screen();
    beeps(t, [...COUPON.slice(0, 20), "ArrowDown", ...COUPON.slice(20), "Enter"]);
    beeps(t, [...COUPON.slice(0, 20)]);
    beeps(t, ["c"], { ctrlKey: true });
    beeps(t, [...COUPON.slice(20), "Enter"]);
    assert.deepEqual(t.foi, []);
    beeps(t, ["Shift", ...COUPON, "Enter"]);
    assert.equal(t.foi.length, 1);
    beeps(t, [..."x".repeat(501)]);
    assert.equal(t._bipBuf, "", "um texto sem fim não fica guardado");
    beeps(t, [...COUPON.slice(0, 5)]);
    t._cam = {};
    beeps(t, ["1"]);
    assert.equal(t._bipBuf, "", "a câmera abriu no meio");
    t._cam = null;
    beeps(t, [...COUPON.slice(0, 5)]);
    beeps(t, ["1"], { target: { closest: () => ({}) } });
    assert.equal(t._bipBuf, "");
  });
});
