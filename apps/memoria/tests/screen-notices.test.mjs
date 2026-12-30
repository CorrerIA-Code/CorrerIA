// Na tela (frontend/src), sem navegador: os avisos de baixo. Uma casa inventada. (O cartão dos dados que não abriram, para quem administra e para
// quem não: data-notice.test.mjs.)
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { newPage } from "./_page.mjs";

newPage(); // o Lit procura o document quando carrega
const { failedMsg, noticeTime } = await import("../frontend/src/helpers/util.js");

describe("1.120.0: o que não deu certo, no aviso de baixo", () => {
  it("o limite da casa é a frase do servidor sozinha; o resto diz o que era e o porquê", () => {
    const limit = Object.assign(new Error("Você já tem 200 blocos, o máximo. Apague um arquivado para criar outro."), { code: "limite" });
    assert.equal(failedMsg("Não consegui salvar o bloco", limit), limit.message);
    assert.equal(failedMsg("Não consegui salvar o bloco", new Error("nome precisa ser texto")), "Não consegui salvar o bloco: nome precisa ser texto");
  });

  it("a frase comprida fica o tempo de ler", () => {
    assert.deepEqual([noticeTime("Bloco salvo"), noticeTime("Bloco apagado", true)], [2600, 5000]);
    assert.equal(noticeTime("Não consegui conferir quem administra. Espere um pouco e tente de novo."), 71 * 55);
    assert.equal(noticeTime("x".repeat(300)), 8000);
  });

  it("criar o bloco, a folha e o Desfazer passam por ele", () => {
    const src = ["memoria-app.js", "save.js"].map((f) => readFileSync(new URL(`../frontend/src/${f}`, import.meta.url), "utf8")).join("");
    for (const whatItIs of ["Não consegui salvar o bloco", "Não consegui salvar a folha", "Não consegui desfazer"]) assert.ok(src.includes(`failedMsg("${whatItIs}"`), whatItIs);
  });
});
