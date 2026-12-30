// O texto sem acento, nas três formas (shared/text.js).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { fold, foldKeepSpaces, foldTrim } from "../rootfs/app/shared/text.js";

describe("text without accents", () => {
  it("compares names written in different ways", () => {
    assert.equal(fold("  Pão  de\n Açúcar "), "pao de acucar");
    assert.equal(foldTrim("  Pão  de Açúcar "), "pao  de acucar");
    assert.equal(foldKeepSpaces(" Pão  de Açúcar "), " pao  de acucar ");
    assert.equal(fold("Maca\u0303"), "maca", "o til solto, como o Mac escreve");
    assert.equal(fold("ß 日本 😀 Ñ"), "ß 日本 😀 n", "o que não é acento fica");
  });

  it("nothing is an empty text", () => {
    for (const f of [fold, foldTrim, foldKeepSpaces]) for (const x of [null, undefined, "", 0, false]) assert.equal(f(x), "");
    assert.equal(fold(5), "5");
  });
});
