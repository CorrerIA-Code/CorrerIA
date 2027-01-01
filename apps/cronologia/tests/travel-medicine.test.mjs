// Quantos remédios levar na viagem (services/travel-medicine.js): as doses entre a saída e a volta (dias da semana, a cada N horas ou dias, tratamento que
// acaba, meia dose, pets, virada do mês e do ano), a reserva, o que há em casa, e o que já foi para a mala. Os dias são todos inventados, e a hora
// de agora é a de cada teste.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { makeLog } from "./helpers.mjs";
import { homeText, suitcaseCount, accountFrom, isTrip, missingTextList, STAYS, OUT_MARK, takeText, cleanSuitcases, PackingLists, buildPacking, inPacking, dateRangeOf, whoStarts, RESERVE, BOOKING_MAX, BOOKINGS, packingText } from "../rootfs/app/services/travel-medicine.js";
import { dataFollows } from "../rootfs/app/data/series.js";
import { medKey } from "../rootfs/app/ai/medicine-info.js";

const CAL = "calendar.familia";
const REM = "calendar.remedios";
const DAY = 86400000;
const at = (day, time = "00:00") => new Date(`${day}T${time}:00`).getTime();
const NOW = at("2027-01-10", "09:30");
const BEACH = { uid: "p1", summary: "Viagem para a praia", start: "2027-01-22", end: "2027-01-30" }; // 22 a 29: 8 dias

let n = 0;
/** Uma dose na agenda; hora "" é a do dia todo. */
const dose = (name, day, time, { quem: who = "Ana", dose: d = "1 comprimido", serie: series = true, kind = "remedio" } = {}) => {
  const start = at(day, time || "00:00");
  const uid = `${name}|${who}|${time}`;
  return { cal: REM, key: `${REM}|${uid}|${start}|${n++}`, start, end: start + 900000, allDay: !time, raw: { uid, summary: name, ...(series ? { rrule: "FREQ=DAILY", recurrence_id: String(start) } : {}) }, k: { kind, who: who, dose: d } };
};
const more = (day, k) => {
  const [a, m, d] = day.split("-").map(Number);
  const x = new Date(a, m - 1, d + k);
  return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
};
/** De de até ate, a cada tantos dias (ou só nos dias da semana de dias), nas horas. */
const series = (name, { de: src = "2027-01-01", ate: until = "2027-04-30", horas: hourList = ["08:00"], cada: each = 1, dias: days = null, ...o } = {}) => {
  const out = [];
  for (let d = src, i = 0; d <= until; d = more(d, 1), i++) if (days ? days.includes(new Date(at(d)).getDay()) : i % each === 0) for (const h of hourList) out.push(dose(name, d, h, o));
  return out;
};
/** A conta de uma viagem: [{nome, …}], com as doses dadas. */
const account = (occurrences, v = BEACH, o = {}) => suitcaseCount({ occurrences, chaveDe: medKey, now: NOW, ...dateRangeOf(v.start, v.end), ...o });
const carry = (occurrences, v = BEACH, reserve = 2, o = {}) => account(occurrences, v, o).itens.map((x) => takeText(accountFrom(x, reserve)));

describe("o período", () => {
  it("os dias da viagem, o último, e o que é viagem", () => {
    const p = (a, b) => {
      const x = dateRangeOf(a, b);
      return [x.dias, x.ultimo, isTrip(x)];
    };
    assert.deepEqual(p("2027-01-22", "2027-01-30"), [8, "2027-01-29", true], "o dia todo acaba no dia de antes");
    assert.deepEqual(p("2027-01-22", "2027-01-23"), [1, "2027-01-22", false], "um dia só");
    assert.deepEqual(p("2027-01-22", "2027-01-24"), [2, "2027-01-23", true]);
    assert.deepEqual(p("2027-01-22T14:00:00", "2027-01-24T18:00:00"), [3, "2027-01-24", true]);
    assert.deepEqual(p("2027-01-22T20:00:00", "2027-01-23T02:00:00"), [2, "2027-01-23", false], "a festa que passa da meia-noite");
    assert.deepEqual(p("2027-01-22T20:00:00", "2027-01-23T08:00:00"), [2, "2027-01-23", true], "uma noite fora");
    assert.deepEqual(p("2027-01-22T14:00:00", "2027-01-23T00:00:00"), [1, "2027-01-22", false], "até a meia-noite é um dia");
    assert.deepEqual(p("2027-01-22T14:00:00", ""), [1, "2027-01-22", false], "sem fim");
    assert.deepEqual(p("2026-12-28", "2027-01-04"), [7, "2027-01-03", true], "a virada do ano");
    assert.deepEqual(p("2028-02-27", "2028-03-02"), [4, "2028-03-01", true], "29 de fevereiro");
  });
});

describe("as doses da viagem", () => {
  it("todo dia, uma e duas vezes, com a reserva dos dias depois da volta", () => {
    assert.deepEqual(carry(series("Cálcio")), ["8 comprimidos, e 2 de reserva"]);
    assert.deepEqual(carry(series("Cálcio", { horas: ["08:00", "20:00"], dose: "2 comprimidos" })), ["32 comprimidos em 16 doses, e 8 de reserva"]);
    assert.deepEqual([0, 1, 3, BOOKING_MAX].map((r) => carry(series("Cálcio"), BEACH, r)[0]), ["8 comprimidos", "8 comprimidos, e 1 de reserva", "8 comprimidos, e 3 de reserva", "8 comprimidos, e 30 de reserva"]);
  });
  it("de 8 em 8 horas: cada horário conta", () => {
    assert.deepEqual(carry(series("Antibiótico", { horas: ["06:00", "14:00", "22:00"], dose: "5 ml" })), ["120 ml em 24 doses, e 30 de reserva"]);
  });
  it("dias da semana: só os que caem na viagem, e nos dias depois dela", () => {
    // 22/1/2027 é sexta: seg, qua e sex dão 22, 25, 27 e 29; a reserva de 2 dias (30 e 31) não tem dose, a de 3 pega a segunda
    const sec = series("Vitamina D", { dias: [1, 3, 5] });
    assert.deepEqual([carry(sec), carry(sec, BEACH, 3)], [["4 comprimidos"], ["4 comprimidos, e 1 de reserva"]]);
  });
  it("uma vez por semana fora dos dias da viagem: só o da reserva, se ela chega lá", () => {
    const sab = series("Vitamina B12", { dias: [6] });
    const end = { start: "2027-01-24", end: "2027-01-28" };
    assert.deepEqual([carry(sab, end, 2), carry(sab, end, 3)], [["0 comprimidos de reserva"], ["1 comprimido de reserva"]]);
    const v = { pessoas: [{ nome: "Ana" }], avulsos: [], ...account(sab, end), mala: { quem: null, reserva: 2, na: {} } };
    assert.deepEqual([buildPacking(v).pessoas[0].itens, buildPacking({ ...v, mala: { ...v.mala, reserva: 3 } }).pessoas[0].itens.length], [[], 1], "sem nada a levar, a linha não aparece");
  });
  it("a cada 3 dias, e a cada 15: as datas de verdade", () => {
    // desde 1/1: 22, 25, 28 e 31
    assert.deepEqual(carry(series("Ferro", { cada: 3 })), ["3 comprimidos, e 1 de reserva"]);
    // desde 1/1: 16 e 31/1: nada na viagem, e o 31 é o segundo dia depois da volta
    assert.deepEqual(carry(series("Vermífugo", { cada: 15 })), ["1 comprimido de reserva"]);
  });
  it("o tratamento que acaba no meio conta até o fim dele; o que começa no meio, desde o começo", () => {
    assert.deepEqual(carry(series("Antibiótico", { ate: "2027-01-25", horas: ["08:00", "20:00"] })), ["8 comprimidos"]);
    assert.deepEqual(carry(series("Pomada", { de: "2027-01-28", ate: "2027-02-05", dose: "1 aplicação" })), ["2 aplicações, e 2 de reserva"]);
    assert.deepEqual(account(series("Antigo", { ate: "2027-01-15" })), { itens: [], avulsos: [] }, "o que acabou antes da saída não entra");
    assert.deepEqual(account(series("Futuro", { de: "2027-03-10" })), { itens: [], avulsos: [] }, "nem o que começa muito depois");
  });
  it("a viagem começa à tarde e acaba de manhã: só as doses entre as duas horas", () => {
    const v = { start: "2027-01-22T14:00:00", end: "2027-01-24T11:00:00" };
    const l = series("Cálcio", { horas: ["08:00", "20:00"] });
    // 22 às 20h, 23 às 8h e às 20h, 24 às 8h; reserva: das 11h do 24 às 11h do 26
    assert.deepEqual(carry(l, v), ["4 comprimidos, e 4 de reserva"]);
    assert.deepEqual(carry([dose("Cálcio", "2027-01-22", "14:00"), dose("Cálcio", "2027-01-24", "11:00")], v, 0), ["1 comprimido"], "a da hora da saída vai; a da hora da volta é em casa");
  });
  it("a dose sem hora do dia da saída vai na mala, também com a viagem à tarde", () => {
    const l = series("Vitamina C", { horas: [""] });
    assert.deepEqual(carry(l, { start: "2027-01-22T14:00:00", end: "2027-01-24T11:00:00" }, 0), ["3 comprimidos"]);
  });
  it("de um dia para o outro, e na virada do mês e do ano", () => {
    const l = series("Cálcio", { de: "2026-12-01", horas: ["08:00", "22:00"] });
    const o = { now: at("2026-12-20") };
    assert.deepEqual(carry(l, { start: "2027-01-30T19:00:00", end: "2027-01-31T10:00:00" }, 1, o), ["2 comprimidos, e 2 de reserva"]);
    assert.deepEqual(carry(l, { start: "2026-12-30", end: "2027-01-03" }, 0, o), ["8 comprimidos"]);
    assert.deepEqual(carry(l, { start: "2027-02-27", end: "2027-03-02" }, 0, o), ["6 comprimidos"], "fevereiro de 28 dias");
  });
  it("meia dose e três quartos somam sem sobra de conta", () => {
    assert.deepEqual(carry(series("Lecitina", { dose: "meio comprimido" }), BEACH, 1), ["4 comprimidos em 8 doses, e 0,5 de reserva"]);
    assert.deepEqual(carry(series("Suplemento", { quem: "Mel", dose: "3/4 de sachê" }), { start: "2027-01-22", end: "2027-01-25" }, 0), ["2,25 sachês em 3 doses"]);
    assert.equal(account(series("Terço", { dose: "1/3 de comprimido" }), { start: "2027-01-22", end: "2027-01-25" }).itens[0].qtd, 0.999);
  });
  it("gotas dizem os ml, sem inventar frasco", () => {
    assert.deepEqual(carry(series("Dipirona", { dose: "10 gotas" }), BEACH, 2), ["80 gotas em 8 doses, e 20 de reserva (cerca de 5 ml)"]);
    assert.deepEqual(carry(series("Colírio", { cada: 9, de: "2027-01-31", dose: "2 gotas" }), BEACH, 2), ["2 gotas de reserva (cerca de 1 ml)"]);
  });
  it("a dose que não diz quantos saem: só as doses; um número sozinho: unidades", () => {
    assert.deepEqual(carry(series("Vitamina", { dose: "2.000 UI" })), ["8 doses, e 2 de reserva"]);
    assert.deepEqual(carry(series("Vitamina", { dose: "" }), BEACH, 0), ["8 doses"]);
    assert.deepEqual(carry(series("Sachê", { dose: "2" }), BEACH, 0), ["16 unidades em 8 doses"]);
    assert.deepEqual(carry(series("Sachê", { dose: "1" }), BEACH, 1), ["8 doses, e 1 de reserva"], "uma por dose: as doses já dizem");
  });
  it("com o Quantos vão em cada dose do estoque, a conta em unidades", () => {
    const stock = { [medKey("Vitamina", "Ana")]: { nome: "Vitamina", quem: "Ana", tem: 40, sai: 2 } };
    assert.deepEqual(carry(series("Vitamina", { dose: "50 mg" }), BEACH, 2, { estoque: stock }), ["16 unidades em 8 doses, e 4 de reserva"]);
    assert.deepEqual(carry(series("Vitamina", { dose: "50 mg" }), BEACH, 2, { estoque: { [medKey("Vitamina", "Ana")]: { tem: 40 } } }), ["8 doses, e 2 de reserva"]);
  });
  it("duas unidades no mesmo remédio não se somam: só as doses, e sem a conta de casa", () => {
    const l = [...series("Xarope", { dose: "5 ml" }), ...series("Xarope", { horas: ["20:00"], dose: "1 colher" })];
    const [x] = account(l, BEACH, { estoque: { [medKey("Xarope", "Ana")]: { tem: 100 } } }).itens;
    assert.deepEqual([takeText(accountFrom(x, 0)), x.casa, x.un], ["16 doses", null, ""]);
  });
  it("o remédio que mudou de medida: só contam as doses de hoje até o fim da reserva", () => {
    const l = [...series("Xarope", { ate: "2027-01-09", dose: "1 colher" }), ...series("Xarope", { de: "2027-01-10", ate: "2027-03-31", dose: "5 ml" }), ...series("Xarope", { de: "2027-04-01", dose: "a gosto" })];
    assert.deepEqual(carry(l, BEACH, 2), ["40 ml em 8 doses, e 10 de reserva"]);
    // de 10 a 21 são 12 doses (60 ml), e a viagem com a reserva pede 50
    const stock = { [medKey("Xarope", "Ana")]: { nome: "Xarope", quem: "Ana", tem: 100 } };
    const c = accountFrom(account(l, BEACH, { estoque: stock }).itens[0], 2);
    assert.deepEqual([homeText(c), missingTextList(c)], ["Em casa na saída: 40 ml", "Faltam 10 ml"]);
  });
  it("cada pessoa e cada pet têm a sua linha; o que não é remédio não entra", () => {
    const l = [...series("Cálcio"), ...series("Cálcio", { quem: "Beto", dose: "2 comprimidos" }), ...series("Antipulgas", { quem: "Mel", dias: [6], dose: "1 pipeta" }), ...series("Dormir", { quem: "" }), ...series("Lavar a louça", { kind: "rotina" }), dose("  ", "2027-01-22", "08:00")];
    assert.deepEqual(account(l).itens.map((x) => [x.nome, x.quem, x.qtd, x.un]), [["Antipulgas", "Mel", 1, "pipeta"], ["Cálcio", "Ana", 8, "comprimido"], ["Cálcio", "Beto", 16, "comprimido"], ["Dormir", "", 8, "comprimido"]]);
  });
});

describe("os de vez em quando", () => {
  it("o que se tomou uma vez nos últimos 90 dias e não tem dose na viagem", () => {
    const single = (name, day, o) => dose(name, day, "15:00", { serie: false, ...o });
    const l = [single("Dipirona", "2027-01-05"), single("Dipirona", "2026-11-20"), single("Soro", "2026-10-13"), single("Velho", "2026-10-11"), single("Na viagem", "2027-01-23"), single("Depois", "2027-04-10"), ...series("Contínuo", { ate: "2027-01-05" })];
    const { itens: items, avulsos: looseItems } = account(l);
    assert.deepEqual(looseItems, [{ chave: medKey("Dipirona", "Ana"), nome: "Dipirona", quem: "Ana" }, { chave: medKey("Soro", "Ana"), nome: "Soro", quem: "Ana" }]);
    assert.deepEqual(items.map((x) => x.nome), ["Na viagem"]);
  });
});

describe("o que há em casa", () => {
  const est = (has, o = {}) => ({ [medKey("Cálcio", "Ana")]: { nome: "Cálcio", quem: "Ana", tem: has, ...o } });
  const c = (has, reserve = 2, l = series("Cálcio"), o = {}) => accountFrom(account(l, o.v || BEACH, { estoque: est(has), ...o }).itens[0], reserve);
  it("desconta o que se toma até a saída, e diz quantos faltam até a volta, com a reserva", () => {
    // de hoje (10, com a das 8h) à véspera da saída (21) são 12 doses; a viagem leva 8, e 2 de reserva
    assert.deepEqual([c(30).naSaida, c(30).falta], [18, 0]);
    assert.deepEqual([c(22).falta, c(21).falta, c(21, 0).falta, c(12, 0).falta], [0, 1, 0, 8]);
    assert.deepEqual([homeText(c(21)), missingTextList(c(21)), missingTextList(c(30))], ["Em casa na saída: 9", "Falta 1", ""]);
    assert.deepEqual([homeText(c(12, 0)), missingTextList(c(12, 0))], ["Em casa na saída: 0", "Faltam 8"]);
  });
  it("acaba antes da saída: quantos faltam até a volta, contando os dias de antes", () => {
    assert.deepEqual([homeText(c(5)), missingTextList(c(5)), c(5).falta], ["Acaba antes da saída", "Faltam 17 até a volta", 17]);
  });
  it("o líquido diz a unidade", () => {
    const l = series("Cálcio", { dose: "5 ml", de: "2027-01-22" });
    assert.deepEqual([homeText(c(20, 0, l)), missingTextList(c(20, 0, l))], ["Em casa: 20 ml", "Faltam 20 ml"]);
    assert.equal(missingTextList(c(20, 0, series("Cálcio", { dose: "20 gotas", de: "2027-01-22" }))), "Faltam 140 gotas");
  });
  it("a dose já tomada hoje não é descontada de novo", () => {
    const l = series("Cálcio");
    const today = l.find((o) => o.start === at("2027-01-10", "08:00"));
    assert.equal(c(22, 2, l, { checks: { [today.key]: { by: "Ana" } } }).naSaida, 11);
  });
  it("a dose sem hora de hoje ainda sai de casa, e a da hora da saída já é da viagem", () => {
    // de 10 a 21: 12 doses antes, nos dois casos
    const whole = c(30, 0, series("Cálcio", { horas: [""] }));
    assert.deepEqual([whole.antes, whole.naSaida, whole.leva], [12, 18, 8]);
    const afternoon = c(20, 0, series("Cálcio", { horas: ["14:00"] }), { v: { start: "2027-01-22T14:00:00", end: "2027-01-24T11:00:00" } });
    assert.deepEqual([afternoon.antes, afternoon.naSaida, afternoon.leva], [12, 8, 2]);
  });
  it("sem nada a tomar antes da saída, não se fala da saída", () => {
    const l = series("Cálcio", { de: "2027-01-22" });
    assert.equal(homeText(c(12, 2, l)), "Em casa: 12");
  });
  it("com a viagem em curso, só o que falta tomar", () => {
    const l = series("Cálcio");
    const done = Object.fromEntries(l.filter((o) => o.start < at("2027-01-25", "09:00")).map((o) => [o.key, { by: "Ana" }]));
    const r = c(5, 2, l, { now: at("2027-01-25", "10:00"), checks: done });
    assert.deepEqual([r.leva, r.naSaida, r.falta, homeText(r)], [8, 5, 1, "Em casa: 5"], "26 a 29 são 4, e 2 de reserva");
  });
  it("sem o número de casa, nada a dizer; com fração, falta a unidade inteira", () => {
    const [x] = account(series("Cálcio")).itens;
    assert.deepEqual([x.casa, homeText(accountFrom(x, 2)), missingTextList(accountFrom(x, 2))], [null, "", ""]);
    assert.equal(c(16, 0, series("Cálcio", { dose: "1½ comprimido", de: "2027-01-15" })).falta, 7, "10,5 antes e 12 na viagem: faltam 6,5");
    assert.equal(c(2, 0, series("Cálcio", { dose: "1/3 de comprimido", de: "2027-01-22", ate: "2027-01-27" })).falta, 0, "seis terços são dois");
  });
});

describe("a lista da janela", () => {
  const l = [...series("Cálcio"), ...series("Lecitina", { quem: "Beto" }), ...series("Antipulgas", { quem: "Mel", dias: [6], dose: "1 aplicação" }), ...series("Vitamina", { quem: "" }), dose("Dipirona", "2027-01-05", "15:00", { serie: false }), dose("Soro", "2027-01-05", "15:00", { serie: false, quem: "Beto" })];
  const peopleList = [{ nome: "Ana", pet: false }, { nome: "Beto", pet: false }, { nome: "Mel", pet: true }, { nome: "", pet: false }];
  const v = (packing = {}) => ({ pessoas: peopleList, ...account(l), mala: { quem: null, reserva: 2, na: {}, ...packing } });
  const names = (m) => m.pessoas.map((p) => p.nome);
  it("quem vai começa pela pessoa do calendário (e o que está sem pessoa); se ela não toma nada, todos", () => {
    assert.deepEqual([whoStarts(peopleList, "ana"), whoStarts(peopleList, "Carla").length, whoStarts(peopleList).length, whoStarts([], "Ana")], [["Ana", ""], 4, 4, []]);
    const m = buildPacking(v(), "Ana");
    assert.deepEqual([m.quem, names(m), m.avulsos.map((x) => x.nome)], [["Ana", ""], ["Ana", ""], ["Dipirona"]]);
  });
  it("o que a pessoa marcou vale mais, também ninguém; quem saiu da casa não atrapalha", () => {
    assert.deepEqual(names(buildPacking(v({ quem: ["Mel", "Beto", "Davi"] }), "Ana")), ["Beto", "Mel"]);
    assert.deepEqual(buildPacking(v({ quem: [] })), { quem: [], pessoas: [], avulsos: [] });
  });
  it("com uma pessoa só não há Quem vai: ela sempre vai", () => {
    const so = { ...v({ quem: [] }), pessoas: [peopleList[0]] };
    assert.deepEqual(names(buildPacking(so)), ["Ana"]);
  });
  it("já foi para a mala: só enquanto o que está nela chega", () => {
    const k = medKey("Cálcio", "Ana");
    const na = (reserve, wasDone) => buildPacking(v({ reserva: reserve, na: { [k]: wasDone } })).pessoas[0].itens[0].na;
    assert.deepEqual([na(2, 10), na(3, 10), na(1, 10), na(2, 0)], [true, false, true, false]);
    assert.deepEqual([inPacking({ na: {} }, "x"), inPacking({ na: { x: 0 } }, "x")], [false, true], "o de vez em quando não tem número");
  });
  it("o texto do Copiar a lista", () => {
    assert.equal(packingText(buildPacking(v()), "Praia, 22 jan a 29 jan"), [
      "Remédios da viagem: Praia, 22 jan a 29 jan", "", "Ana", "- Cálcio: 8 comprimidos, e 2 de reserva", "", "Beto", "- Lecitina: 8 comprimidos, e 2 de reserva",
      "", "Mel", "- Antipulgas: 1 aplicação, e 1 de reserva", "", "Sem pessoa", "- Vitamina: 8 comprimidos, e 2 de reserva",
      "", "De vez em quando: leve também", "- Dipirona (Ana)", "- Soro (Beto)",
    ].join("\n"));
    assert.equal(packingText(buildPacking(v({ quem: ["Mel"], reserva: 0 })), "Férias"), "Remédios da viagem: Férias\n\nMel\n- Antipulgas: 1 aplicação");
  });
});

describe("o que fica guardado", () => {
  it("é conferido campo a campo", () => {
    const right = { de: "2027-01-22", ate: "2027-01-29", quem: ["Ana", ""], reserva: 3, na: { "calcio|ana": 10 } };
    const r = cleanSuitcases({
      [`${CAL}|a`]: { ...right, quem: [" Ana ", "Ana", null], na: { "calcio|ana": 10, ruim: 1, "x|y": -1, "z|": "2" }, lixo: 1 },
      [`${CAL}|b|v`]: { de: "2027-01-22", ate: "2027-01-29", vez: true, reserva: 31, quem: "Ana", na: null },
      [OUT_MARK]: { ...right }, ruim: right, [`${CAL}|c`]: { ...right, ate: "x" }, [`${CAL}|d`]: null, [`${CAL}|e`]: { ate: "2027-01-29" },
    });
    assert.deepEqual(r, { [`${CAL}|a`]: right, [`${CAL}|b|v`]: { de: "2027-01-22", ate: "2027-01-29", vez: true, reserva: RESERVE, na: {} }, [OUT_MARK]: right });
    assert.deepEqual([cleanSuitcases(null), cleanSuitcases([1]), cleanSuitcases("x")], [{}, {}, {}]);
    assert.equal(Object.keys(cleanSuitcases(Object.fromEntries(Array.from({ length: 50 }, (_, i) => [`${CAL}|${i}`, right])))).length, 50);
    assert.deepEqual(BOOKINGS, [0, 1, 2, 3]);
    assert.deepEqual([0, 30, 31, -1, 2.5].map((n) => cleanSuitcases({ fora: { ...right, reserva: n } }).fora.reserva), [0, 30, 2, 2, 2], "de 0 a 30 dias de reserva");
  });
  it("segue o compromisso quando o calendário troca o uid; as dos Dias fora ficam", () => {
    const d = dataFollows({ checks: {}, sent: {}, score: { entries: [], log: [] }, malas: { [`${CAL}|a`]: { ate: "x" }, [OUT_MARK]: { ate: "y" } } }, new Map([[`${CAL}|a`, { para: `${CAL}|b`, vezes: new Map() }]]));
    assert.deepEqual(d.malas, { [`${CAL}|b`]: { ate: "x" }, [OUT_MARK]: { ate: "y" } });
  });
});

/** Uma casa com um calendário e as doses dadas: o que o Malas pede dela. */
function home({ on = true, eventos: events = [BEACH], doses = series("Cálcio"), away = null, now = NOW, people = [{ name: "Ana" }, { name: "Mel", pet: true }], surdos: deaf = [] } = {}) {
  const store = { data: { app: { mala_on: on || null, away }, malas: {}, checks: {}, estoque: {} }, vezes: 0, save() { this.vezes++; } };
  const home = {
    index: { people }, eventos: events, mudo: false, quieto: false, mudancas: 0, segue: new Set(), tracked: new Map([[REM, {}], [CAL, {}]]),
    occurrences: () => doses, leu: (c) => !deaf.includes(c), changed() { this.mudancas++; },
    agenda: { segue: (c) => home.segue.add(c) },
    preparos: { evento: (k, c) => (home.mudo ? undefined : home.eventos.find((e) => k === `${CAL}|${e.uid}${c.vez ? `|${e.recurrence_id}` : ""}`) || null) },
  };
  const m = new PackingLists({ store, log: makeLog(), home, chaveDe: medKey });
  m.agora = () => now;
  return { m, store, home, vai: (t) => (now = t) };
}

describe("a mala de cada viagem", () => {
  it("a conta de um compromisso: as pessoas na ordem da Família, com os pets, e quem não está lá no fim", () => {
    const { m } = home({ doses: [...series("Vitamina", { quem: "" }), ...series("Xarope", { quem: "Zeca" }), ...series("Xarope", { quem: "Carla" }), ...series("Antipulgas", { quem: "mel", dias: [6] }), ...series("Cálcio")], surdos: [REM] });
    const v = m.ver(m.ofEvent(CAL, BEACH));
    assert.deepEqual([v.chave, v.nome, v.dias, v.ultimo], [`${CAL}|p1`, "Viagem para a praia", 8, "2027-01-29"]);
    assert.deepEqual(v.pessoas, [{ nome: "Ana", pet: false }, { nome: "mel", pet: true }, { nome: "Carla", pet: false }, { nome: "Zeca", pet: false }, { nome: "", pet: false }]);
    assert.deepEqual([v.mala, v.sem_resposta, v.itens.length], [{ quem: null, reserva: RESERVE, na: {} }, [REM], 5]);
  });
  it("guarda quem vai, a reserva e o que foi para a mala, e o índice leva", () => {
    const { m, store, home: house } = home();
    const v = m.ofEvent(CAL, BEACH);
    const k = medKey("Cálcio", "Ana");
    m.guarda(v, { item: k, total: 10 });
    m.guarda(v, { quem: ["Ana"], reserva: 3 });
    assert.deepEqual(store.data.malas, { [`${CAL}|p1`]: { de: "2027-01-22", ate: "2027-01-29", quem: ["Ana"], reserva: 3, na: { [k]: 10 } } });
    assert.deepEqual([m.indice(), m.ver(v).mala.reserva, store.vezes, house.mudancas, [...house.segue]], [store.data.malas, 3, 2, 2, [CAL]]);
    assert.deepEqual(m.guarda(v, { item: k }).na, {});
    assert.throws(() => m.guarda(v, { reserva: 31 }), /de 0 a 30 dias/);
    assert.throws(() => m.guarda(v, { reserva: 1.5 }), { code: "invalid_format" });
  });
  it("a vez de uma série tem a mala dela, e nenhuma some", () => {
    const { m, store } = home();
    for (let i = 0; i < 42; i++) m.guarda(m.ofEvent(CAL, { ...BEACH, recurrence_id: `v${i}` }), { reserva: 1 });
    const l = Object.keys(store.data.malas);
    assert.deepEqual([l.length, l[0], store.data.malas[l[0]].vez], [42, `${CAL}|p1|v0`, true]);
  });
  it("os Dias fora: o nome, o período, e outras férias começam do zero", () => {
    const { m, store, home: house } = home({ away: { from: "2027-01-20", to: "2027-01-31", ferias: true } });
    const f = m.fora();
    assert.deepEqual(f, { chave: OUT_MARK, nome: "Férias", start: "2027-01-20", end: "2027-02-01" });
    m.guarda(f, { quem: ["Ana"], item: "x|ana", total: 4 });
    assert.equal(house.segue.size, 0);
    store.data.app.away = { from: "2027-01-22", to: "2027-02-02" };
    assert.deepEqual([m.fora().nome, m.ver(m.fora()).mala.na], ["Dias fora", { "x|ana": 4 }], "o período mudou um pouco: é a mesma viagem");
    store.data.app.away = { from: "2027-02-10", to: "2027-02-20", ferias: true };
    assert.deepEqual(m.ver(m.fora()).mala, { quem: null, reserva: RESERVE, na: {} });
    assert.deepEqual(m.guarda(m.fora(), { reserva: 0 }), { quem: null, de: "2027-02-10", ate: "2027-02-20", reserva: 0, na: {} });
    store.data.app.away = null;
    assert.equal(m.fora(), null);
  });
  it("diz por que não dá: desligado, o que passou, o que não é compromisso, sem Dias fora, longe demais", () => {
    const { m } = home({ on: false });
    assert.deepEqual(m.indice(), {});
    assert.throws(() => m.ver(m.ofEvent(CAL, BEACH)), { code: "mala_off", message: /Ligue os Remédios da viagem/ });
    const { m: l } = home();
    assert.throws(() => l.ver(l.ofEvent(CAL, { ...BEACH, start: "2027-01-01", end: "2027-01-08" })), { code: "passou" });
    assert.throws(() => l.ver(l.ofEvent(CAL, { ...BEACH, start: "2029-06-01", end: "2029-06-08" })), { code: "longe" });
    assert.throws(() => l.ver(null), { code: "not_found" });
    assert.throws(() => l.ofEvent(CAL, null), { code: "not_found" });
    assert.throws(() => l.ofEvent(CAL, { uid: "x", start: "" }), { code: "not_found" });
    assert.throws(() => l.ofEvent(CAL, { ...BEACH, description: "#rotina" }), { code: "invalid_format" });
    assert.equal(l.ofEvent(CAL, { uid: "x", start: "2027-01-22", end: "2027-01-25" }).nome, "Viagem");
  });
  it("sai uma semana depois da volta; a viagem que mudou para mais tarde fica", () => {
    const { m, store, home: house, vai: goes } = home();
    m.guarda(m.ofEvent(CAL, BEACH), { reserva: 1 });
    goes(at("2027-01-29", "12:00") + STAYS * DAY);
    m.tidies();
    assert.equal(Object.keys(store.data.malas).length, 1, "o sétimo dia");
    goes(at("2027-01-29", "12:00") + (STAYS + 1) * DAY);
    house.mudo = true;
    m.tidies();
    house.mudo = false;
    house.quieto = true;
    m.tidies();
    house.quieto = false;
    assert.equal(Object.keys(store.data.malas).length, 1, "o calendário não respondeu, ou uma cópia está voltando");
    house.eventos = [{ ...BEACH, start: "2027-03-01", end: "2027-03-05" }];
    m.tidies();
    assert.deepEqual([store.data.malas[`${CAL}|p1`].de, store.data.malas[`${CAL}|p1`].ate], ["2027-03-01", "2027-03-04"]);
    goes(at("2027-03-20"));
    m.tidies();
    assert.deepEqual(store.data.malas, {});
    const before = store.vezes;
    m.tidies();
    assert.equal(store.vezes, before, "sem nada a tirar, nada é gravado");
  });
  it("a dos Dias fora sai pela data, com ou sem eles marcados; a do compromisso apagado, também", () => {
    const { m, store, home: house, vai: goes } = home({ away: { from: "2027-01-20", to: "2027-01-31" } });
    m.guarda(m.fora(), { reserva: 1 });
    m.guarda(m.ofEvent(CAL, BEACH), { reserva: 1 });
    house.eventos = [];
    m.tidies();
    assert.equal(Object.keys(store.data.malas).length, 2, "apagado antes da viagem, espera: o Desfazer traz de volta");
    goes(at("2027-02-20"));
    m.tidies();
    assert.deepEqual(store.data.malas, {});
  });
});
