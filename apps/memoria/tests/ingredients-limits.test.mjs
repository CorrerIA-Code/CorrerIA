// O que uma receita pede para comprar (services/ingredients.js), nos cantos: o grupo sem quantidade, a linha em branco no meio, o nome de duas letras; e o
// limite do Gemini Notebook que vem da tabela (services/service-limits.js). Receitas inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { purchaseName, sheetItems } from "../rootfs/app/services/ingredients.js";
import { checkTable } from "../rootfs/app/services/service-limits.js";

const names = (...rows) => sheetItems(rows.join("\n")).map((i) => i.nome);

describe("os ingredientes de uma folha", () => {
  it("um nome de duas letras é um produto; de uma, não", () => {
    assert.deepEqual([purchaseName("1 kg de pó"), purchaseName("2 kg de x")], ["Pó", "2 kg de x"]);
    assert.deepEqual(names("☐ Pó", "☐ x", "☐ Chá"), ["Pó", "Chá"]);
  });

  it("a linha em branco depois do título não acaba a lista, mesmo sem quantidade nenhuma", () => {
    assert.deepEqual(names("Salada", "Ingredientes", "", "Alface", "Tomate"), ["Alface", "Tomate"]);
  });

  it("o nome de um grupo não é um ingrediente, com ou sem quantidade embaixo", () => {
    assert.deepEqual(names("Bolo", "Ingredientes", "Massa:", "Farinha", "Ovos"), ["Farinha", "Ovos"]);
    assert.deepEqual(names("Bolo", "Ingredientes", "2 ovos", "", "Cobertura:", "1 xícara de leite"), ["Ovos", "Leite"]);
    assert.deepEqual(names("Bolo", "Ingredientes", "2 ovos", "", "Cobertura:", "Açúcar", "1 xícara de leite"), ["Ovos", "Açúcar", "Leite"]);
  });

  it("depois de uma linha em branco, só continua o que é mesmo um ingrediente", () => {
    assert.deepEqual(names("Bolo", "Ingredientes", "- ovos", "", "- leite"), ["Ovos", "Leite"]);
    for (const end of ["Sirva com sorvete", "40 minutos no forno", "8 porções"]) assert.deepEqual(names("Bolo", "Ingredientes", "2 ovos", "", end), ["Ovos"], end);
  });

  it("sem o título Ingredientes, uma linha só com quantidade não faz uma receita", () => {
    assert.deepEqual(names("1 kg de café"), []);
    assert.deepEqual(names("1 kg de café", "2 litros de leite"), ["Café", "Leite"]);
  });
});

it("o limite do Gemini Notebook vale de 50 mil a 20 milhões de bytes, com os dois", () => {
  const ok = (texto_bytes) => {
    try {
      checkTable({ notebook: { texto_bytes } });
      return true;
    } catch {
      return false;
    }
  };
  assert.deepEqual([49999, 50000, 20000000, 20000001, 60000.5, "60000", null].map(ok), [false, true, true, false, false, false, false]);
  for (const none of [null, {}, { notebook: null }]) assert.throws(() => checkTable(none), /notebook\.texto_bytes/);
});
