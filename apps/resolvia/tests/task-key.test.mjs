// A chave de uma tarefa nos mapas gravados (helpers/task-key.js), a mesma no servidor e na tela: se ela mudar, a casa perde os pontos, as fotos e os cômodos.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { taskKey } from "../rootfs/app/helpers/task-key.js";

describe("taskKey: how a task is known in the saved maps", () => {
  it("ignores accents, case and extra spaces", () => {
    const expected = { "Lavar a Louça": "lavar a louca", "  PÃO   de\tqueijo ": "pao de queijo", "  Limpar   GELADEIRA ": "limpar geladeira", Ação: "acao", Ç: "c", "🛒 Compras do mês": "🛒 compras do mes", "Ärger Über Öl": "arger uber ol" };
    for (const [name, key] of Object.entries(expected)) assert.equal(taskKey(name), key);
  });

  it("has at most 255 characters, and nothing is an empty key", () => {
    assert.equal(taskKey("x".repeat(300)), "x".repeat(255));
    for (const nothing of ["", null, undefined]) assert.equal(taskKey(nothing), "");
    assert.equal(taskKey(12), "12");
  });
});
