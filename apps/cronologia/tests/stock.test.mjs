// Quanto resta do remédio (services/medicine-stock.js): a dose lida do texto, o que sai, o que volta e em quantos dias acaba.
import test from "node:test";
import assert from "node:assert/strict";
import { howMuchGoes, leavesDose, numberOf, cleanStock, strip, total, runsOutIn, homeStock, runsOutText, howMuchText, HAS_MAX } from "../rootfs/app/services/medicine-stock.js";
import { medKey } from "../rootfs/app/ai/medicine-info.js";

test("quantoSai: a quantidade escrita na dose, com a unidade", () => {
  const src = (t) => {
    const r = howMuchGoes(t);
    return r && [r.n, r.un, r.uns];
  };
  const comp = ["comprimido", "comprimidos"];
  for (const [t, n] of [
    ["1 comprimido", 1], ["2 comprimidos", 2], ["3/4 de comprimido", 0.75], ["½ comprimido", 0.5], ["1½ comprimido", 1.5], ["1 1/2 comprimido", 1.5],
    ["1 e 1/2 comprimido", 1.5], ["meio comprimido", 0.5], ["um comprimido", 1], ["Um comprimido e meio", 1.5], ["dois comprimidos", 2],
    ["1 cp", 1], ["2 comp. de 500 mg", 2], ["500 mg (1 comprimido)", 1], ["1 comprimido de 50 mg", 1], ["0,5 comprimido", 0.5], ["1 comprimido 8/8h", 1],
  ]) assert.deepEqual(src(t), [n, ...comp], t);
  assert.deepEqual(src("uma cápsula"), [1, "cápsula", "cápsulas"]);
  assert.deepEqual(src("5 ml"), [5, "ml", "ml"]);
  assert.deepEqual(src("7,5ml"), [7.5, "ml", "ml"]);
  assert.deepEqual(src("10 gotas"), [10, "gota", "gotas"]);
  assert.deepEqual(src("1 caneta"), [1, "caneta", "canetas"]);
  assert.deepEqual(src("2 aplicações"), [2, "aplicação", "aplicações"]);
  assert.deepEqual(src("1 colher (5 ml)"), [1, "colher", "colheres"]);
  assert.deepEqual(src("3/4 de tablete"), [0.75, "tablete", "tabletes"]);
  // só o número: conta, sem a unidade
  assert.deepEqual(src("2"), [2, "", ""]);
  assert.deepEqual(src("meio"), [0.5, "", ""]);
  // a força do remédio não diz quantos saem da caixa
  for (const t of ["", null, undefined, "50 mg", "2.000 UI", "20 UI", "125 mcg", "1 g", "0 comprimido", "conforme o médico", "a cada 8 horas", "1/0 comprimido", "500000 gotas"]) assert.equal(howMuchGoes(t), null, String(t));
  assert.equal(leavesDose("2 comprimidos", 5), 2, "a dose manda");
  assert.equal(leavesDose("50 mg", 2), 2, "sem quantidade, o que a pessoa escreveu");
  assert.equal(leavesDose("50 mg"), 1);
});

test("numeroDe: o que a pessoa escreve no campo", () => {
  assert.equal(numberOf("30"), 30);
  assert.equal(numberOf(" 7,5 "), 7.5);
  assert.equal(numberOf("1.200"), 1200);
  assert.equal(numberOf("1.250.000"), 1250000);
  for (const [t, n] of [["0.125", 0.125], ["0.500", 0.5], ["0,250", 0.25], ["00.750", 0.75]]) assert.equal(numberOf(t), n, `${t}: depois do zero são as casas, e não milhares`);
  assert.equal(numberOf("0"), 0);
  assert.equal(numberOf(12.3456), 12.346);
  for (const v of ["", null, undefined, "abc", "-3", "1e3", "10000000", NaN]) assert.equal(numberOf(v), null, String(v));
  assert.equal(numberOf("0", 999, 1), null, "abaixo do menor");
});

test("cleanEstoque: o que se grava confere campo a campo", () => {
  const at = "2026-12-25T10:00:00.000Z";
  assert.deepEqual(cleanStock({ nome: " Cálcio  50 mg ", quem: "Ana", tem: "30", sai: "", em: at, outro: 1 }), { nome: "Cálcio 50 mg", quem: "Ana", tem: 30, em: at });
  assert.deepEqual(cleanStock({ nome: "Ômega 3", tem: 0, sai: 2 }), { nome: "Ômega 3", quem: "", tem: 0, sai: 2, em: new Date(0).toISOString() });
  for (const v of [null, "x", {}, { nome: "A" }, { tem: 3 }, { nome: "A", tem: -1 }]) assert.equal(cleanStock(v), null);
});

test("tira e soma: nunca abaixo de zero, e três terços fecham um", () => {
  assert.deepEqual(strip(10, 1), { tem: 9, saiu: 1 });
  assert.deepEqual(strip(1, 2), { tem: 0, saiu: 1 }, "sai só o que há");
  assert.deepEqual(strip(0, 1), { tem: 0, saiu: 0 });
  let t = 1;
  for (let i = 0; i < 3; i++) t = strip(t, howMuchGoes("1/3 comprimido").n).tem;
  assert.equal(t, 0);
  assert.equal(total(3, 30), 33);
  assert.equal(total(HAS_MAX, 5), HAS_MAX);
});

const NOW = new Date(2026, 11, 25, 10, 0).getTime();
const dose = (day, h, { nome: name = "Cálcio", quem: who = "Ana", texto: text = "1 comprimido", kind = "remedio" } = {}) => {
  const start = new Date(2026, 11, 25 + day, h).getTime();
  return { key: `c|${name}|${who}|${start}`, start, raw: { summary: name }, k: { kind, who: who, dose: text } };
};
const home = (has, occurrences, checks = {}, more = {}) =>
  homeStock({ estoque: { [medKey("Cálcio", "Ana")]: { nome: "Cálcio", quem: "Ana", tem: has, em: "", ...more } }, occurrences, checks, chaveDe: medKey, now: NOW });

test("em quantos dias acaba: até a primeira dose que não dá mais", () => {
  const everyDay = Array.from({ length: 60 }, (_, i) => dose(i, 8));
  const [a] = home(5, everyDay);
  assert.deepEqual({ dias: a.dias, acaba: a.acaba, un: a.un, uns: a.uns }, { dias: 5, acaba: true, un: "comprimido", uns: "comprimidos" });
  assert.equal(runsOutText(a), "Acaba em 5 dias");
  // a de hoje já marcada (ou pulada) não conta: dura mais um dia
  assert.deepEqual([home(5, everyDay, { [everyDay[0].key]: { at: "" } })[0]].map((x) => [x.dias, x.acaba])[0], [6, false]);
  // duas por dia, uma caixa só para os dois horários
  const twoOf = everyDay.flatMap((_, i) => [dose(i, 20), dose(i, 8)]);
  assert.equal(home(3, twoOf)[0].dias, 1);
  assert.equal(runsOutText(home(3, twoOf)[0]), "Acaba amanhã");
  assert.equal(runsOutText(home(1, twoOf)[0]), "Acaba hoje");
  assert.equal(runsOutText(home(0, twoOf)[0]), "Acabou");
  // o tratamento acaba antes da caixa: nada a avisar
  const [b] = home(10, everyDay.slice(0, 7));
  assert.deepEqual([b.dias, b.acaba, runsOutText(b)], [null, false, ""]);
  assert.equal(runsOutIn(3, [], NOW), null);
});

test("a dose sem quantidade usa o que a pessoa escreveu, e o que não é dele não entra", () => {
  const mg = Array.from({ length: 30 }, (_, i) => dose(i, 8, { texto: "50 mg" }));
  const [a] = home(6, mg, {}, { sai: 2 });
  assert.deepEqual([a.dias, a.sai, a.un], [3, 2, ""]);
  assert.equal(home(6, mg)[0].dias, 6, "sem o número, uma por dose");
  // o do outro, a rotina de mesmo nome e o que não está mais na agenda
  assert.deepEqual(home(6, [dose(0, 8, { quem: "Beto" }), dose(0, 8, { kind: "rotina" })]), []);
  assert.deepEqual(homeStock({ occurrences: mg, chaveDe: medKey, now: NOW }), []);
  // ontem não conta, e o nome sem acento é o mesmo remédio
  assert.equal(home(1, [dose(-1, 8), dose(0, 8, { nome: "CALCIO" }), dose(1, 8)])[0].dias, 1);
});

test("na ordem: o que acaba primeiro na frente; os que dão para tudo, por nome", () => {
  const names = ["Zinco", "Cálcio", "Ômega 3", "Ferro"];
  const stock = Object.fromEntries([["Zinco", 2], ["Cálcio", 4], ["Ômega 3", 90], ["Ferro", 90]].map(([n, has]) => [medKey(n, "Ana"), { nome: n, quem: "Ana", tem: has }]));
  const occurrences = names.flatMap((name) => Array.from({ length: 10 }, (_, i) => dose(i, 8, { nome: name })));
  assert.deepEqual(homeStock({ estoque: stock, occurrences, chaveDe: medKey, now: NOW }).map((e) => e.nome), ["Zinco", "Cálcio", "Ferro", "Ômega 3"]);
});

test("quantoTexto: o número com a unidade", () => {
  const c = { un: "comprimido", uns: "comprimidos" };
  assert.equal(howMuchText(12, c), "12 comprimidos");
  assert.equal(howMuchText(1, c), "1 comprimido");
  assert.equal(howMuchText(0.5, c), "0,5 comprimido");
  assert.equal(howMuchText(1.5, c), "1,5 comprimidos");
  assert.equal(howMuchText(0, c), "0 comprimidos");
  assert.equal(howMuchText(1200.333), "1.200,33");
});
