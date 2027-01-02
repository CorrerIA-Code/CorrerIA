// services/trends.js: o que os Gráficos dizem no limite de cada conta (o primeiro dia, a diferença de uma só, o empate). Casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { indicators, ranges, signals, trends } from "../rootfs/app/services/trends.js";
import { DAY } from "../rootfs/app/data/history.js";
import { toIsoDay } from "../rootfs/app/shared/dates.js";
import { local } from "./_helpers.mjs";

const HOME = "todo.casa";
const NOW = local(2026, 12, 13, 15, 0).getTime();
const day = (ago) => toIsoDay(NOW - ago * DAY);
/** n dias de histórico até hoje; of(ago): o que a lista tem nesse dia. */
const days = (n, of) => ({ inicio: day(n - 1), dias: Object.fromEntries(Array.from({ length: n }, (_, ago) => [day(ago), { l: { [HOME]: of(ago) }, q: {} }])), feitas: [] });
const read = (hist, more = {}) => trends({ hist, ids: [HOME], now: NOW, ...more });

describe("os dias que cada gráfico espera", () => {
  it("as atrasadas aparecem com 7 dias, e as semanas com 14: o dia certo já vale", () => {
    const ready = (n) => ((t) => [t.atrasadas.pronto, t.semanas.pronto])(read(days(n, () => ({ p: 1, a: 1 }))));
    assert.deepEqual([6, 7, 13, 14].map(ready), [[false, false], [true, false], [true, false], [true, true]]);
  });
});

describe("a fila, de semana em semana", () => {
  const phrase = (n, of) => ((s) => [s.serie.length, s.saldo, s.sinal, s.frase])(read(days(n, of)).semanas);
  it("no primeiro dia a semana de hoje já conta, e uma tarefa de diferença já diz para que lado vai", () => {
    assert.deepEqual(phrase(1, () => ({ p: 2, c: 2, f: 1 })), [1, -1, "ruim", "A fila cresceu: 1 a mais na semana"]);
    assert.deepEqual(phrase(1, () => ({ p: 2, c: 1, f: 2 })), [1, 1, "bom", "A fila diminuiu: 1 a menos na semana"]);
    assert.deepEqual(phrase(1, () => ({ p: 2, c: 1, f: 1 })), [1, 0, "neutro", "A fila ficou igual na semana"]);
  });
});

describe("há quanto tempo estão na lista", () => {
  const since = (...ages) => read(days(1, () => ({ p: 1 })), { idades: { [HOME]: Object.fromEntries(ages.map((ago, k) => [`u${k}`, NOW - ago * DAY])) }, idadesInicio: NOW - 20 * DAY }).idades;
  it("com uma só que já estava lá quando a contagem começou, ainda não dá para dizer que nada está parado", () => {
    assert.deepEqual([since(20, 1).sinal, since(20, 1).frase, since(20, 1).desde.n], ["neutro", "", 1]);
    assert.deepEqual([since(12, 1).sinal, since(12, 1).frase, since(12, 1).desde], ["bom", "Nada parado há mais de 30 dias", null], "uma nova e uma do meio");
  });
  it("as faixas, para quem escolhe poucos dias", () => {
    assert.deepEqual([8, 9].map((n) => ranges(n).map((f) => f.nome)), [["Até 7 dias", "8 dias", "Mais de 8 dias"], ["Até 7 dias", "De 8 a 9 dias", "Mais de 9 dias"]]);
  });
});

describe("as que se repetem", () => {
  const events = (id, { ok = 0, late = 0, sem = 0 }) => [[ok, true], [late, false], [sem, undefined]].flatMap(([n, was]) => Array.from({ length: n }, () => ({ em: NOW - DAY, l: HOME, u: id, r: id, n: id, ...(was === undefined ? {} : { ok: was }) })));
  it("em cima as com mais atrasos; no empate, as feitas mais vezes, e depois o nome", () => {
    const rows = [];
    for (const ok of [0, 1, 2]) for (const late of [0, 1, 2]) for (const sem of [0, 1, 2]) if (ok + late + sem) rows.push({ ok, late, sem, id: `T${ok}${late}${sem}` });
    const wanted = Map.groupBy(rows, (r) => r.late * 10 + r.ok + r.late + r.sem);
    const order = [...wanted.keys()].sort((a, b) => b - a).flatMap((k) => wanted.get(k).map((r) => r.id).sort());
    for (const given of [rows, [...rows].reverse(), rows.filter((_, k) => k % 2).concat(rows.filter((_, k) => !(k % 2)))]) {
      const t = read({ ...days(1, () => ({})), feitas: given.flatMap((r) => events(r.id, r)) });
      assert.deepEqual(t.repetidas.linhas.map((r) => r.id), order);
    }
  });
});

describe("quem concluiu nesta semana", () => {
  it("conta desde o dia de 6 dias atrás, ele inteiro", () => {
    const at = (ago, hour) => ({ em: local(2026, 12, 13 - ago, hour).getTime(), l: HOME, u: `u${ago}-${hour}`, q: "Ana" });
    const [ana] = read({ ...days(1, () => ({})), feitas: [at(7, 23), at(6, 0), at(6, 20), at(0, 9)] }).pessoas.linhas;
    assert.deepEqual([ana.n, ana.semana], [4, 3]);
  });
});

describe("o mesmo tanto de atrasadas que há 7 dias", () => {
  it("não está crescendo, e também não melhorou", () => {
    const t = read(days(10, () => ({ p: 5, a: 3, h: 0 })));
    assert.deepEqual(signals(t), []);
    const late = indicators({ t, agora: { p: 5, a: 3, h: 0 } }).itens.find((i) => i.id === "atrasados");
    assert.deepEqual([late.valor, late.sinal, late.detalhe], [3, "ruim", "3 há 7 dias"]);
    assert.equal(indicators({ t, agora: { p: 5, a: 2, h: 0 } }).itens.find((i) => i.id === "atrasados").sinal, "bom");
  });
});
