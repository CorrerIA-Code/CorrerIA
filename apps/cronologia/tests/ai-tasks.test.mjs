// CronologIA: o task_name de cada pedido à IA é «CronologIA: » e o nome do tipo no Uso da IA (TAREFAS, no ai/ai.js), o mesmo do
// frontend/src/helpers/usage-names.js, que a tela mostra.
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { describe, it } from "node:test";
import { TAREFAS, tarefa } from "../rootfs/app/ai/ai.js";
import { USO_NOMES } from "../frontend/src/helpers/usage-names.js";

const src = readFileSync(new URL("../rootfs/app/ai/ai.js", import.meta.url), "utf8");

describe("1.209.1: o nome de cada pedido à IA", () => {
  it("os nomes do servidor são os da tela", () => {
    assert.deepEqual(TAREFAS, USO_NOMES);
    assert.equal(tarefa("conversa"), "CronologIA: Conversa por chat");
    assert.equal(tarefa("outro"), "CronologIA: Ler mensagem colada", "um tipo sem nome: o da mensagem");
  });

  it("todo pedido usa o tarefa(), sem nome solto", () => {
    const nomes = [...src.matchAll(/task_name: ([^,]+),/g)].map((m) => m[1]);
    assert.deepEqual(nomes, ["this.tarefa(kind)"], "um caminho só");
    assert.match(src, /super\(\{[^\n]*, tarefa, /, "o tarefa() deste app");
    const tipos = [...src.matchAll(/(?:kind: |_le\([^"\n]*)"(\w+)"/g)].map((m) => m[1]);
    assert.deepEqual(tipos.filter((t) => !TAREFAS[t]), []);
    assert.ok(tipos.length >= 2, `${tipos}`);
  });

  it("cada nome cabe inteiro no Uso da IA do CorrerIA", () => {
    for (const nome of Object.values(TAREFAS)) {
      // o CorrerIA tira a pontuação, corta depois de 40 letras e tira o nome próprio depois de «de», «do», «na»…
      assert.ok(nome.replace(/[^\p{L}\p{N} ]/gu, "").length <= 40, nome);
      assert.doesNotMatch(nome, /\s(?:de|da|do|das|dos|na|no|em)\s+\p{Lu}/u, nome);
    }
  });
});
