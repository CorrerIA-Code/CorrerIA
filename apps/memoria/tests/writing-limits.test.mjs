// As regras de escrever e de procurar (helpers/writing.js), nos cantos: a folha achada pelo bloco ou pela foto, a caixa repetida mais perto, o texto
// repartido que começa por uma quebra e a foto na primeira linha em branco. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { photoExcerpt, putPhotos, setCheck, sheetRank, splitText } from "../rootfs/app/helpers/writing.js";

const [BEACH, CAKE] = ["ab12cd3h", "ef45gh6v"];

describe("procurar", () => {
  it("o quanto a folha tem do que se procura: a frase, todas as palavras, só com o nome do bloco, ou não tem", () => {
    const rank = (q) => sheetRank({ text: "Leite integral\nPão de forma" }, "Mercado", q);
    assert.deepEqual(["pão de forma", "forma leite", "mercado leite", "mercado queijo", "mercado"].map(rank), [3, 2, 1, 0, 1]);
    assert.equal(sheetRank({ text: "  " }, "Mercado", "mercado"), 0, "a folha em branco não aparece pelo nome do bloco");
  });

  it("achada pela foto, mostra a foto que tem a palavra que falta no texto, também quando ela é a primeira", () => {
    const page = { text: `Férias na praia\n[Foto ${BEACH}] [Foto ${CAKE}]`, fotos: { [BEACH]: "A praia vazia de manhã", [CAKE]: "Bolo de fubá na mesa" } };
    assert.equal(photoExcerpt(page, "praia bolo"), "Na foto: Bolo de fubá na mesa");
    assert.equal(photoExcerpt(page, "bolo"), "Na foto: Bolo de fubá na mesa");
    assert.equal(photoExcerpt(page, "praia"), "", "o texto já tem");
    assert.equal(photoExcerpt(page, "serra"), "");
  });
});

it("marcar a caixa de um texto que se repete na lista: a mais perto de onde a pessoa tocou", () => {
  const list = (...marked) => ["☐ Leite", "Padaria", "Feira", "☐ Leite", "Açougue", "Farmácia", "☐ Leite"].map((l, i) => (marked.includes(i) ? l.replace("☐", "☑") : l)).join("\n");
  for (const [touched, box] of [[0, 0], [1, 0], [2, 3], [3, 3], [5, 6], [6, 6], [20, 6]]) assert.equal(setCheck(list(), touched, "Leite", true), list(box), `tocou na linha ${touched}`);
});

it("um texto comprido que começa por uma linha vazia ou por um espaço: nenhum pedaço sai vazio, e nenhuma letra se perde", () => {
  assert.deepEqual(splitText("\naaaa bbbb cccc", 10).map((p) => p.texto), ["\naaaa bbbb", "cccc"]);
  assert.deepEqual(splitText(" aaaaaaaaaaaaa", 10).map((p) => p.texto), [" aaaaaaaaa", "aaaa"]);
  assert.deepEqual(splitText("aaaa\nbbbb\ncccc", 10).map((p) => [p.de, p.texto]), [[0, "aaaa\nbbbb"], [10, "cccc"]]);
});

it("a foto posta na primeira linha, em branco, fica nela, e o que está embaixo não sai do lugar", () => {
  assert.equal(putPhotos("\nBolo", 0, [CAKE]), `[Foto ${CAKE}]\nBolo`);
  assert.equal(putPhotos("Bolo\n\nfim", 5, [CAKE]), `Bolo\n[Foto ${CAKE}]\nfim`);
  assert.equal(putPhotos("Bolo", 2, [CAKE]), `Bolo\n[Foto ${CAKE}]`);
});
