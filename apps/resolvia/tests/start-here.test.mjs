// O Comece por aqui sem a IA (rootfs/app/services/start-here.js): a conta que a tela e a ferramenta do CorrerIA fazem.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { ageText, pickStart, startScore, strongestFirst } from "../rootfs/app/services/start-here.js";

const row = (list, name, facts) => ({ list, name, place: facts.place || 0, ...startScore(facts) });
const names = (rows) => rows.map((r) => r.name);

describe("start-here: o motivo de cada uma", () => {
  it("há quanto tempo espera, só a partir de 3 dias; a data da própria tarefa diz desde quando", () => {
    assert.deepEqual(startScore({ age: 2, place: 1, count: 5 }), { score: 0, why: [], rest: "2º da lista" });
    assert.deepEqual(startScore({ age: 21, place: 1, count: 5 }).why, [`Na lista há ${ageText(21)}`]);
    assert.deepEqual(startScore({ age: 3, since: true, place: 1, count: 5 }).why, ["Assim há 3 dias"]);
  });
  it("o que fecha a lista, o que vale pontos, o que voltou e a data", () => {
    assert.deepEqual(startScore({ count: 1 }).why, ["É o último da lista"]);
    assert.equal(startScore({ count: 5, points: 10 }).rest, "Vale pontos");
    assert.deepEqual(startScore({ count: 5, repeats: true }).why, ["Voltou para fazer"]);
    assert.deepEqual([0, -1, 1].map((days) => startScore({ count: 5, days }).why), [["Tem data para hoje"], ["A data já passou"], []]);
    assert.deepEqual([0, -1].map((days) => startScore({ count: 5, days, from: "Rotina" }).why[0]), ["Rotina do CronologIA para hoje", "Rotina do CronologIA atrasada"]);
  });
});

describe("start-here: as cinco do cartão", () => {
  it("da que mais pede para a que menos pede, no máximo duas da mesma lista enquanto outra tem o que mostrar", () => {
    const rows = [
      ...[40, 30, 20, 10].map((age, place) => row("casa", `casa ${age}`, { age, place, count: 4 })),
      row("mercado", "café", { count: 1 }),
    ];
    assert.deepEqual(names(pickStart(strongestFirst(rows))), ["casa 40", "casa 30", "café", "casa 20", "casa 10"]);
  });
  it("sem motivo nenhum, a ordem da lista; o «Faltam 2» só na primeira", () => {
    const top = pickStart(strongestFirst([row("casa", "segunda", { place: 1, count: 2 }), row("casa", "primeira", { count: 2 })]));
    assert.deepEqual(top.map((r) => [r.name, r.why]), [["primeira", "Faltam 2 para zerar a lista"], ["segunda", "2º da lista"]]);
  });
});
