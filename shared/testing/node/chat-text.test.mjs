// As peças iguais da Conversa (shared/chat-text.js).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { cleanMessages, cleanText, isDate, oneLine, replyOf, whenText } from "../rootfs/app/shared/chat-text.js";

describe("the pieces of the conversation", () => {
  it("a line and a text, trimmed", () => {
    assert.equal(oneLine(" Pão |\n de  queijo ", 40), "Pão de queijo", "sem o «|», que separa as partes de uma ação");
    assert.equal(oneLine("abcdef", 3), "abc");
    assert.equal(cleanText(" um\r\ndois ", 40), "um\ndois");
    for (const f of [oneLine, cleanText]) assert.deepEqual([f(null, 5), f(0, 5)], ["", "0"]);
  });

  it("a day that exists", () => {
    for (const [value, good] of [["2026-12-30", true], ["2024-02-29", true], ["2026-02-30", false], ["30/12/2026", false], [null, false], [20261230, false]]) assert.equal(isDate(value), good, String(value));
  });

  it("the moment in words", () => {
    assert.equal(whenText(new Date(2026, 11, 30, 9, 5)), "quarta-feira, 30 de dezembro de 2026, 09:05");
  });

  it("only the last messages that say something; the last one whole", () => {
    const LONG = 9000;
    const files = [{ nome: "lista.jpg", mime: "image/jpeg" }];
    const seen = cleanMessages([{ role: "user", text: " Oi\r\n" }, { role: "ia", text: " " }, { role: "outro", text: "x" }, null, { role: "ia", text: "Olá", anexos: files }, { role: "user", text: "x".repeat(LONG) }]);
    assert.deepEqual(seen.map((m) => [m.role, m.text.length, "anexos" in m]), [["user", 2, false], ["ia", 3, false], ["user", LONG, false]]);
    const many = (n, size) => cleanMessages(Array.from({ length: n }, (_, i) => ({ role: "user", text: String(i).padEnd(size, ".") }))).map((m) => Number.parseInt(m.text, 10));
    assert.deepEqual(many(90, 3), Array.from({ length: 90 }, (_, i) => i), "short ones: the whole conversation");
    assert.deepEqual(many(40, 4000), Array.from({ length: 30 }, (_, i) => i + 10), "long ones: the oldest leave first, by size");
    assert.deepEqual(cleanMessages("x"), []);
    const [before] = cleanMessages([{ role: "user", text: "y".repeat(LONG) }, { role: "user", text: "e aí?" }]);
    assert.equal(before.text, `${"y".repeat(4000)} […]`, "one from before: the beginning, and the AI knows there is more");
    assert.throws(() => cleanMessages([{ role: "user", text: "x".repeat(60001) }]), { code: "invalid_format", message: /Mande em partes/ });
  });

  it("the answer, also when the AI sends only a text", () => {
    assert.equal(replyOf({ resposta: " Pronto. " }), "Pronto.");
    assert.equal(replyOf(" Pronto. "), "Pronto.");
    for (const whole of ["x".repeat(9000), { resposta: "x".repeat(9000) }]) assert.equal(replyOf(whole), "x".repeat(9000), "a long one comes whole, not stopped in the middle of a word");
    for (const nothing of [null, undefined, {}, { resposta: 5 }, 5]) assert.equal(replyOf(nothing), "");
  });
});
