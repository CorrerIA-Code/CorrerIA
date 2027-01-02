// As frases do ano da casa (services/year.js) e os dias das repetições fixas que só caem em certos anos e meses (services/repeat-types.js).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { homeYear } from "../rootfs/app/services/year.js";
import { nextOne, pinned } from "../rootfs/app/services/repeat-types.js";
import { local } from "./_helpers.mjs";

describe("o ano da casa: a lista que mais andou e a tarefa que mais voltou", () => {
  const NAMES = { "todo.alexa": "Alexa", "todo.casa": "Casa", "todo.jardim": "Jardim" };
  const phrases = (...doneList) => homeYear({ hist: { inicio: "2026-01-01", feitas: doneList.map(([l, n], k) => ({ em: local(2026, 3, k + 1, 10).getTime(), l, u: `u${k}`, ...(n === undefined ? {} : { r: `r-${n}`, n }) })) }, ids: Object.keys(NAMES), nomes: NAMES, ano: 2026, now: local(2026, 12, 26).getTime() }).mais;

  it("é a maior, e não a primeira do alfabeto nem a primeira do ano; no empate, a do alfabeto", () => {
    assert.deepEqual(phrases(["todo.alexa", "Café"], ["todo.casa", "Varrer"], ["todo.casa", "Varrer"], ["todo.casa", "Varrer"], ["todo.jardim", "Podar"], ["todo.jardim", "Podar"]), [
      "A lista que mais andou foi Casa, com 3 tarefas.",
      "A que mais voltou foi Varrer: 3 vezes.",
    ]);
    assert.deepEqual(phrases(["todo.jardim", "Podar"], ["todo.casa", "Varrer"], ["todo.jardim", "Podar"], ["todo.casa", "Varrer"]), ["A lista que mais andou foi Casa, com 2 tarefas.", "A que mais voltou foi Podar: 2 vezes."]);
  });

  it("a que se repete e veio uma vez só não mais voltou; a de uma cópia sem o nome também não", () => {
    assert.deepEqual(phrases(["todo.casa", "Varrer"]), []);
    assert.deepEqual(phrases(["todo.casa", ""], ["todo.casa", ""]), []);
  });
});

describe("as repetições fixas no calendário", () => {
  it("todo ano em 29 de fevereiro: o dia 29 no ano que tem, e o 28 no que não tem", () => {
    const rule = { tipo: "ano", dia: 29, mes: 2 };
    assert.deepEqual(["2028-03-01", "2030-03-01", "2031-03-01", "2032-03-01"].map((d) => nextOne(rule, d)), ["2029-02-28", "2031-02-28", "2032-02-29", "2033-02-28"]);
  });

  it("todo ano no dia 1º, e a cada tantos meses no dia 1º", () => {
    assert.equal(nextOne({ tipo: "ano", dia: 1, mes: 1 }, "2026-11-02"), "2027-01-01");
    assert.deepEqual(pinned("meses", null, 1, { cada: 3, desde: "2026-11" }), { tipo: "meses", cada: 3, dia: 1, desde: "2026-11" });
    assert.throws(() => pinned("meses", null, 0, { cada: 3, desde: "2026-11" }), /dia: de 1 a 31/);
  });
});
