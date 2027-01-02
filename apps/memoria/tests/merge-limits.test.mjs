// Juntar o que Ana e Beto escreveram na mesma folha (data/merge.js), nos cantos: a linha corrigida no começo, a linha repetida, a que mudou de lugar e
// a folha muito comprida. O resultado de cada caso foi escrito à mão, a partir do que cada um fez.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { doMerge } from "../rootfs/app/data/merge.js";

describe("juntar: qual linha é a outra corrigida", () => {
  for (const [name, before, ana, beto, together] of [
    ["Ana só corrigiu a primeira letra: o resto é igual, e a caixa que Beto marcou vale", "☐ leite", "☐ Leite", "☑ leite", "☑ Leite"],
    ["metade das letras iguais não é a mesma linha: o Cacau não nasce marcado", "☐ Café", "☐ Cacau", "☑ Café", null],
    ["Ana aumentou a linha e pôs embaixo outra parecida: a marca fica na mais parecida", "☐ Comprar leite", "☐ Comprar leite integral\n☐ Comprar leitoa", "☑ Comprar leite", "☑ Comprar leite integral\n☐ Comprar leitoa"],
    ["as duas igualmente parecidas: a marca fica na de cima", "☐ Leite", "☐ Leite integral\n☐ Leite de coco", "☑ Leite", "☑ Leite integral\n☐ Leite de coco"],
  ])
    it(name, () => {
      assert.equal(doMerge(before, ana, beto), together);
      assert.equal(doMerge(before, beto, ana), together, "na outra ordem");
    });
});

describe("juntar: a linha que se repete e a que mudou de lugar", () => {
  for (const [name, before, ana, beto, together] of [
    ["Ana repetiu a linha que Beto aumentou: ficam a aumentada e a repetida", "Leite", "Leite\nLeite", "Leite integral", "Leite integral\nLeite"],
    ["Ana trocou duas linhas, e a segunda ficou igual à primeira da folha", "Pão\nLeite\nOvos", "Pão\nCafé\nPão", "Pão\nLeite\nOvos\nSal", "Pão\nCafé\nPão\nSal"],
    ["Ana trocou o Arroz por três linhas, uma delas igual à que vem depois", "Arroz\nLeite", "Feijão\nLeite\nOvos\nLeite", "Arroz\nLeite\nSal", "Feijão\nLeite\nOvos\nLeite\nSal"],
    ["e o contrário: três linhas viraram uma", "Arroz\nLeite\nOvos\nLeite", "Feijão\nLeite", "Arroz\nLeite\nOvos\nLeite\nSal", "Feijão\nLeite\nSal"],
    ["Ana pôs duas em cima e mudou a última; Beto pôs uma em cima e marcou a do meio", "☐ Leite\nAlho", "Milho\nArroz\n☐ Leite\nAlho fresco", "Pão\n☑ Leite\nAlho", "Pão\nMilho\nArroz\n☑ Leite\nAlho fresco"],
    ["Ana pôs uma em cima e outra no meio; Beto marcou a primeira", "☐ Sal\n☐ Café", "Ovos\n☐ Sal\nPão\n☐ Café", "☑ Sal\n☐ Café", "Ovos\n☑ Sal\nPão\n☐ Café"],
    ["os dois puseram linhas em cima: primeiro a de quem salvou antes, depois as da Ana, na ordem dela", "Sal", "Ovos\nArroz integral\nSal", "Arroz\nSal", "Arroz\nOvos\nArroz integral\nSal"],
    ["Ana apagou os Ovos e deixou a linha vazia; Beto pôs duas vazias em cima e o Arroz embaixo", "☐ Ovos\nMilho\n", "\nMilho\n", "\n\n☐ Ovos\n☐ Arroz\nMilho\n", "\n\n\n☐ Arroz\nMilho\n"],
    ["Ana mudou o Sal e tirou a linha vazia do fim; Beto pôs uma vazia em cima", "\nSal\n", "\nSal fino", "\n\nSal\n", "\n\nSal fino"],
  ])
    it(name, () => assert.equal(doMerge(before, ana, beto), together));
});

describe("juntar: a folha muito comprida", () => {
  const list = (n) => Array.from({ length: n }, (_, i) => `item ${i + 1}`);
  /** Ana muda a primeira e a última linha e põe `more` linhas depois da primeira; Beto muda só a do meio. */
  const sheets = (n, more) => {
    const before = list(n);
    const extra = Array.from({ length: more }, (_, i) => `da Ana ${i + 1}`);
    const ana = [`${before[0]}, mudado`, ...extra, ...before.slice(1, -1), `${before.at(-1)}, mudado`];
    const half = Math.floor(n / 2);
    const beto = before.with(half, "do Beto");
    return [before, ana, beto, ana.with(half + more, "do Beto")].map((l) => l.join("\n"));
  };

  it("até 1 milhão de linhas contra linhas, as mudanças dos dois cabem juntas", () => {
    const [before, ana, beto, together] = sheets(800, 450); // 800 × 1.250 = 1 milhão, o limite
    assert.equal(doMerge(before, ana, beto), together);
  });

  it("acima disso, o meio conta como uma mudança só: o juntar não escolhe, e ficam as duas versões", () => {
    const [before, ana, beto] = sheets(1100, 1); // 1.100 × 1.101
    assert.equal(doMerge(before, ana, beto), null);
  });

  it("o começo e o fim iguais não entram na conta: uma linha nova em cima de 3 mil se junta com a que o outro mudou", () => {
    const before = list(3000);
    const beto = before.with(1500, "do Beto");
    assert.equal(doMerge(before.join("\n"), ["da Ana", ...before].join("\n"), beto.join("\n")), ["da Ana", ...beto].join("\n"));
    assert.equal(doMerge(before.join("\n"), [...before, "da Ana"].join("\n"), beto.join("\n")), [...beto, "da Ana"].join("\n"));
  });
});
