// O Ctrl+V na Conversa (frontend/src/shared/chat.js, igual nos três apps em Lit). A foto e o PDF colados vão como os do clipe; o texto colado vai para a caixa.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { pastedChat } from "../frontend/src/shared/chat.js";

const ev = (files, words = "") => ({ prevented: 0, clipboardData: { files, getData: (kind) => (kind === "text/plain" ? words : "") }, preventDefault() { this.prevented++; } });

test("a foto e o PDF colados vão como os do clipe; o texto, para a caixa", () => {
  const photo = { name: "image.png", type: "image/png" };
  const pdf = { name: "nota.pdf", type: "application/pdf" };
  const xls = { name: "a.xlsx", type: "application/vnd.ms-excel" };
  const so = ev([]);
  assert.equal(pastedChat(so), null, "só um texto: nada a pegar");
  assert.equal(so.prevented, 0, "o texto segue para a caixa");
  assert.equal(pastedChat(ev([xls])), null, "nem foto nem PDF: nada");
  assert.equal(pastedChat(null), null);
  const two = ev([photo, xls, pdf]);
  assert.deepEqual(pastedChat(two), [photo, pdf]);
  assert.equal(two.prevented, 1);
});

test("as células copiadas de uma planilha, que vêm também como imagem, entram como texto", () => {
  const photo = { name: "image.png", type: "image/png" };
  const cells = ev([photo], "Arroz\t2\r\nFeijão\t1\r\n");
  assert.equal(pastedChat(cells), null);
  assert.equal(cells.prevented, 0, "o texto segue para a caixa");
  assert.deepEqual(pastedChat(ev([photo], " \n")), [photo], "só espaço não é texto");
  // alguns aparelhos põem o nome do arquivo copiado como texto: o que se quer é o arquivo
  const pdf = { name: "conta de luz.pdf", type: "application/pdf" };
  assert.deepEqual(pastedChat(ev([pdf], "conta de luz.pdf")), [pdf]);
  assert.deepEqual(pastedChat(ev([pdf, photo], "/Users/ana/conta de luz.pdf\n/Users/ana/image.png")), [pdf, photo]);
  assert.equal(pastedChat(ev([pdf], "conta de luz.pdf chegou hoje")), null);
});

test("a Conversa ouve o colar só aberta, livre e sem gravar", () => {
  const src = readFileSync(new URL("../frontend/src/screens/chat-panel.js", import.meta.url), "utf8");
  assert.match(src, /document\.addEventListener\?\.\("paste", this\._colar\)/);
  assert.match(src, /if \(this\._sheet !== "chat" \|\| c\.busy \|\| c\.rec\) return;/);
  assert.match(src, /if \(l\) this\._chatAddFiles\(l\);/);
});

test("o F3 de novo fecha a Conversa, pelo X dela; fechada, o F3 é do keyboard-keys.js (abre)", () => {
  const src = readFileSync(new URL("../frontend/src/screens/chat-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
  assert.match(src, /document\.addEventListener\?\.\("keydown", this\._f3\)/);
  assert.match(src, /onClose: \(\) => this\._closeSheet\(\),/, "o X da Conversa: o mesmo _closeSheet");
  const i = src.indexOf("this._f3 = (ev) => {");
  const f3 = new Function("ev", src.slice(src.indexOf("{", i) + 1, src.indexOf("\n        };\n", i)));
  let didClose = 0;
  const app = (sheet) => ({ _sheet: sheet, _closeSheet() { didClose++; this._sheet = null; } });
  const keyName = (o = {}) => ({ key: "F3", feito: 0, preventDefault() { this.feito++; }, stopPropagation() { this.feito++; }, ...o });
  const c = app("chat");
  for (const o of [{ key: "F2" }, { shiftKey: true }, { ctrlKey: true }, { altKey: true }, { metaKey: true }, { repeat: true }, { defaultPrevented: true }]) {
    const e = keyName(o);
    f3.call(c, e);
    assert.equal(e.feito, 0, JSON.stringify(o));
  }
  const e = keyName();
  f3.call(c, e);
  assert.deepEqual([didClose, e.feito, c._sheet], [1, 2, null], "aberta: fecha, e a tecla para aí");
  const another = keyName();
  f3.call(app("import"), another);
  f3.call(app(null), another);
  assert.deepEqual([didClose, another.feito], [1, 0], "outra janela ou nenhuma: nada aqui");
});
