// Os passos do Ler agora de uma etiqueta de encostar (frontend/src/shared/tag-reader.js), com o aplicativo do Android de mentira.
import { test } from "node:test";
import assert from "node:assert/strict";
import { novaPagina } from "./_pagina.mjs";

novaPagina();
await import("../frontend/src/shared/tag-reader.js");
const { tagReader } = window;
const CODE = "etiqueta-de-teste-000a";
const later = () => new Promise((ok) => setTimeout(ok, 0));

/** O aplicativo: asked, o que a tela pediu; answer(r) responde o pedido mais novo. */
function app() {
  const listeners = new Set();
  Object.assign(document, { hidden: false, addEventListener: (_, f) => listeners.add(f), removeEventListener: (_, f) => listeners.delete(f) });
  const phone = { asked: [], cancelled: 0, settings: 0, answer: null, listeners, comeBack: () => listeners.forEach((f) => f()) };
  window.CorreriaNfc = {
    read: (d) => (phone.asked.push(d), new Promise((ok) => (phone.answer = (r) => (ok(r), later())))),
    cancel: () => phone.cancelled++,
    openSettings: () => phone.settings++,
  };
  return phone;
}

test("fora do aplicativo, ou num aplicativo de antes, a tela diz o que falta", () => {
  assert.equal(tagReader.available(), false);
  assert.equal(tagReader.needsApp(), "Para usar, abra no aplicativo CorrerIA do Android.");
  window.CorreriaApp = {};
  assert.equal(tagReader.needsApp(), "Atualize o aplicativo CorrerIA deste celular para usar.");
  app();
  assert.equal(tagReader.available(), true);
});

test("encostou, veio o código; com nenhuma em 1 minuto, vem vazio", async () => {
  const phone = app();
  const r = tagReader.start({ known: [CODE] });
  assert.deepEqual([r.step.button, phone.asked], [undefined, [{ known: [CODE], replace: false }]]);
  await phone.answer({ codigo: CODE });
  assert.equal(await r.done, CODE);
  assert.equal(phone.listeners.size, 0, "nada fica ouvindo a página");
  const none = tagReader.start();
  await phone.answer({});
  assert.equal(await none.done, "");
});

test("a que já tem outra coisa pergunta antes de gravar", async () => {
  const phone = app();
  let changes = 0;
  const r = tagReader.start({ change: () => changes++ });
  await phone.answer({ estado: "outra" });
  assert.equal(r.step.button, "Gravar por cima");
  r.press();
  assert.match(r.step.hint, /de novo na mesma etiqueta/);
  assert.deepEqual(phone.asked.at(-1), { known: [], replace: true });
  await phone.answer({ codigo: CODE });
  assert.deepEqual([await r.done, changes], [CODE, 2]);
});

test("com o NFC desligado, leva ao ajuste e lê quando a pessoa volta", async () => {
  const phone = app();
  const r = tagReader.start();
  phone.comeBack();
  assert.equal(phone.asked.length, 1, "voltar à página no meio da leitura não pede de novo");
  await phone.answer({ estado: "desligado" });
  assert.equal(r.step.button, "Ligar o NFC");
  r.press();
  document.hidden = true;
  phone.comeBack();
  assert.deepEqual([phone.settings, phone.asked.length], [1, 1]);
  document.hidden = false;
  phone.comeBack();
  assert.deepEqual([phone.asked.length, r.step.button], [2, undefined]);
  await phone.answer({ codigo: CODE });
  assert.equal(await r.done, CODE);
});

test("desistir, um celular sem NFC e o erro do aplicativo", async () => {
  const phone = app();
  const r = tagReader.start();
  r.cancel();
  r.cancel();
  await phone.answer({ codigo: CODE });
  assert.deepEqual([await r.done, phone.cancelled], [null, 1], "o que chega depois não vale");
  const without = tagReader.start();
  phone.answer({ estado: "sem-nfc" });
  await assert.rejects(without.done, /^Error: Este celular não tem NFC\.$/);
  const failed = tagReader.start();
  phone.answer({ erro: "A etiqueta saiu antes da hora." });
  await assert.rejects(failed.done, /saiu antes da hora/);
});
