// Quantos remédios levar na viagem (services/travel-medicine.js): as doses entre a saída e a volta (dias da semana, a cada N horas ou dias, tratamento que
// acaba, meia dose, pets, virada do mês e do ano), a reserva, o que há em casa, e o que já foi para a mala. Os dias são todos inventados, e a hora
// de agora é a de cada teste.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { makeLog } from "./helpers.mjs";
import { casaTexto, contaDaMala, contaDo, eViagem, faltamTexto, FICA, FORA, levaTexto, limpaMalas, Malas, montaMala, naMala, periodoDe, quemComeca, RESERVA, RESERVA_MAX, RESERVAS, textoDaMala } from "../rootfs/app/services/travel-medicine.js";
import { dadosSeguem } from "../rootfs/app/data/series.js";
import { medKey } from "../rootfs/app/ai/medicine-info.js";

const CAL = "calendar.familia";
const REM = "calendar.remedios";
const DIA = 86400000;
const em = (dia, hora = "00:00") => new Date(`${dia}T${hora}:00`).getTime();
const NOW = em("2027-01-10", "09:30");
const PRAIA = { uid: "p1", summary: "Viagem para a praia", start: "2027-01-22", end: "2027-01-30" }; // 22 a 29: 8 dias

let n = 0;
/** Uma dose na agenda; hora "" é a do dia todo. */
const dose = (nome, dia, hora, { quem = "Ana", dose: d = "1 comprimido", serie = true, kind = "remedio" } = {}) => {
  const start = em(dia, hora || "00:00");
  const uid = `${nome}|${quem}|${hora}`;
  return { cal: REM, key: `${REM}|${uid}|${start}|${n++}`, start, end: start + 900000, allDay: !hora, raw: { uid, summary: nome, ...(serie ? { rrule: "FREQ=DAILY", recurrence_id: String(start) } : {}) }, k: { kind, who: quem, dose: d } };
};
const mais = (dia, k) => {
  const [a, m, d] = dia.split("-").map(Number);
  const x = new Date(a, m - 1, d + k);
  return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
};
/** De de até ate, a cada tantos dias (ou só nos dias da semana de dias), nas horas. */
const serie = (nome, { de = "2027-01-01", ate = "2027-04-30", horas = ["08:00"], cada = 1, dias = null, ...o } = {}) => {
  const out = [];
  for (let d = de, i = 0; d <= ate; d = mais(d, 1), i++) if (dias ? dias.includes(new Date(em(d)).getDay()) : i % cada === 0) for (const h of horas) out.push(dose(nome, d, h, o));
  return out;
};
/** A conta de uma viagem: [{nome, …}], com as doses dadas. */
const conta = (occurrences, v = PRAIA, o = {}) => contaDaMala({ occurrences, chaveDe: medKey, now: NOW, ...periodoDe(v.start, v.end), ...o });
const leva = (occurrences, v = PRAIA, reserva = 2, o = {}) => conta(occurrences, v, o).itens.map((x) => levaTexto(contaDo(x, reserva)));

describe("o período", () => {
  it("os dias da viagem, o último, e o que é viagem", () => {
    const p = (a, b) => {
      const x = periodoDe(a, b);
      return [x.dias, x.ultimo, eViagem(x)];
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
    assert.deepEqual(leva(serie("Cálcio")), ["8 comprimidos, e 2 de reserva"]);
    assert.deepEqual(leva(serie("Cálcio", { horas: ["08:00", "20:00"], dose: "2 comprimidos" })), ["32 comprimidos em 16 doses, e 8 de reserva"]);
    assert.deepEqual([0, 1, 3, RESERVA_MAX].map((r) => leva(serie("Cálcio"), PRAIA, r)[0]), ["8 comprimidos", "8 comprimidos, e 1 de reserva", "8 comprimidos, e 3 de reserva", "8 comprimidos, e 30 de reserva"]);
  });
  it("de 8 em 8 horas: cada horário conta", () => {
    assert.deepEqual(leva(serie("Antibiótico", { horas: ["06:00", "14:00", "22:00"], dose: "5 ml" })), ["120 ml em 24 doses, e 30 de reserva"]);
  });
  it("dias da semana: só os que caem na viagem, e nos dias depois dela", () => {
    // 22/1/2027 é sexta: seg, qua e sex dão 22, 25, 27 e 29; a reserva de 2 dias (30 e 31) não tem dose, a de 3 pega a segunda
    const seg = serie("Vitamina D", { dias: [1, 3, 5] });
    assert.deepEqual([leva(seg), leva(seg, PRAIA, 3)], [["4 comprimidos"], ["4 comprimidos, e 1 de reserva"]]);
  });
  it("uma vez por semana fora dos dias da viagem: só o da reserva, se ela chega lá", () => {
    const sab = serie("Vitamina B12", { dias: [6] });
    const fim = { start: "2027-01-24", end: "2027-01-28" };
    assert.deepEqual([leva(sab, fim, 2), leva(sab, fim, 3)], [["0 comprimidos de reserva"], ["1 comprimido de reserva"]]);
    const v = { pessoas: [{ nome: "Ana" }], avulsos: [], ...conta(sab, fim), mala: { quem: null, reserva: 2, na: {} } };
    assert.deepEqual([montaMala(v).pessoas[0].itens, montaMala({ ...v, mala: { ...v.mala, reserva: 3 } }).pessoas[0].itens.length], [[], 1], "sem nada a levar, a linha não aparece");
  });
  it("a cada 3 dias, e a cada 15: as datas de verdade", () => {
    // desde 1/1: 22, 25, 28 e 31
    assert.deepEqual(leva(serie("Ferro", { cada: 3 })), ["3 comprimidos, e 1 de reserva"]);
    // desde 1/1: 16 e 31/1: nada na viagem, e o 31 é o segundo dia depois da volta
    assert.deepEqual(leva(serie("Vermífugo", { cada: 15 })), ["1 comprimido de reserva"]);
  });
  it("o tratamento que acaba no meio conta até o fim dele; o que começa no meio, desde o começo", () => {
    assert.deepEqual(leva(serie("Antibiótico", { ate: "2027-01-25", horas: ["08:00", "20:00"] })), ["8 comprimidos"]);
    assert.deepEqual(leva(serie("Pomada", { de: "2027-01-28", ate: "2027-02-05", dose: "1 aplicação" })), ["2 aplicações, e 2 de reserva"]);
    assert.deepEqual(conta(serie("Antigo", { ate: "2027-01-15" })), { itens: [], avulsos: [] }, "o que acabou antes da saída não entra");
    assert.deepEqual(conta(serie("Futuro", { de: "2027-03-10" })), { itens: [], avulsos: [] }, "nem o que começa muito depois");
  });
  it("a viagem começa à tarde e acaba de manhã: só as doses entre as duas horas", () => {
    const v = { start: "2027-01-22T14:00:00", end: "2027-01-24T11:00:00" };
    const l = serie("Cálcio", { horas: ["08:00", "20:00"] });
    // 22 às 20h, 23 às 8h e às 20h, 24 às 8h; reserva: das 11h do 24 às 11h do 26
    assert.deepEqual(leva(l, v), ["4 comprimidos, e 4 de reserva"]);
    assert.deepEqual(leva([dose("Cálcio", "2027-01-22", "14:00"), dose("Cálcio", "2027-01-24", "11:00")], v, 0), ["1 comprimido"], "a da hora da saída vai; a da hora da volta é em casa");
  });
  it("a dose sem hora do dia da saída vai na mala, também com a viagem à tarde", () => {
    const l = serie("Vitamina C", { horas: [""] });
    assert.deepEqual(leva(l, { start: "2027-01-22T14:00:00", end: "2027-01-24T11:00:00" }, 0), ["3 comprimidos"]);
  });
  it("de um dia para o outro, e na virada do mês e do ano", () => {
    const l = serie("Cálcio", { de: "2026-12-01", horas: ["08:00", "22:00"] });
    const o = { now: em("2026-12-20") };
    assert.deepEqual(leva(l, { start: "2027-01-30T19:00:00", end: "2027-01-31T10:00:00" }, 1, o), ["2 comprimidos, e 2 de reserva"]);
    assert.deepEqual(leva(l, { start: "2026-12-30", end: "2027-01-03" }, 0, o), ["8 comprimidos"]);
    assert.deepEqual(leva(l, { start: "2027-02-27", end: "2027-03-02" }, 0, o), ["6 comprimidos"], "fevereiro de 28 dias");
  });
  it("meia dose e três quartos somam sem sobra de conta", () => {
    assert.deepEqual(leva(serie("Lecitina", { dose: "meio comprimido" }), PRAIA, 1), ["4 comprimidos em 8 doses, e 0,5 de reserva"]);
    assert.deepEqual(leva(serie("Suplemento", { quem: "Mel", dose: "3/4 de sachê" }), { start: "2027-01-22", end: "2027-01-25" }, 0), ["2,25 sachês em 3 doses"]);
    assert.equal(conta(serie("Terço", { dose: "1/3 de comprimido" }), { start: "2027-01-22", end: "2027-01-25" }).itens[0].qtd, 0.999);
  });
  it("gotas dizem os ml, sem inventar frasco", () => {
    assert.deepEqual(leva(serie("Dipirona", { dose: "10 gotas" }), PRAIA, 2), ["80 gotas em 8 doses, e 20 de reserva (cerca de 5 ml)"]);
    assert.deepEqual(leva(serie("Colírio", { cada: 9, de: "2027-01-31", dose: "2 gotas" }), PRAIA, 2), ["2 gotas de reserva (cerca de 1 ml)"]);
  });
  it("a dose que não diz quantos saem: só as doses; um número sozinho: unidades", () => {
    assert.deepEqual(leva(serie("Vitamina", { dose: "2.000 UI" })), ["8 doses, e 2 de reserva"]);
    assert.deepEqual(leva(serie("Vitamina", { dose: "" }), PRAIA, 0), ["8 doses"]);
    assert.deepEqual(leva(serie("Sachê", { dose: "2" }), PRAIA, 0), ["16 unidades em 8 doses"]);
    assert.deepEqual(leva(serie("Sachê", { dose: "1" }), PRAIA, 1), ["8 doses, e 1 de reserva"], "uma por dose: as doses já dizem");
  });
  it("com o Sai a cada dose do estoque, a conta em unidades", () => {
    const estoque = { [medKey("Vitamina", "Ana")]: { nome: "Vitamina", quem: "Ana", tem: 40, sai: 2 } };
    assert.deepEqual(leva(serie("Vitamina", { dose: "50 mg" }), PRAIA, 2, { estoque }), ["16 unidades em 8 doses, e 4 de reserva"]);
    assert.deepEqual(leva(serie("Vitamina", { dose: "50 mg" }), PRAIA, 2, { estoque: { [medKey("Vitamina", "Ana")]: { tem: 40 } } }), ["8 doses, e 2 de reserva"]);
  });
  it("duas unidades no mesmo remédio não se somam: só as doses, e sem a conta de casa", () => {
    const l = [...serie("Xarope", { dose: "5 ml" }), ...serie("Xarope", { horas: ["20:00"], dose: "1 colher" })];
    const [x] = conta(l, PRAIA, { estoque: { [medKey("Xarope", "Ana")]: { tem: 100 } } }).itens;
    assert.deepEqual([levaTexto(contaDo(x, 0)), x.casa, x.un], ["16 doses", null, ""]);
  });
  it("cada pessoa e cada pet têm a sua linha; o que não é remédio não entra", () => {
    const l = [...serie("Cálcio"), ...serie("Cálcio", { quem: "Beto", dose: "2 comprimidos" }), ...serie("Antipulgas", { quem: "Mel", dias: [6], dose: "1 pipeta" }), ...serie("Dormir", { quem: "" }), ...serie("Lavar a louça", { kind: "rotina" }), dose("  ", "2027-01-22", "08:00")];
    assert.deepEqual(conta(l).itens.map((x) => [x.nome, x.quem, x.qtd, x.un]), [["Antipulgas", "Mel", 1, "pipeta"], ["Cálcio", "Ana", 8, "comprimido"], ["Cálcio", "Beto", 16, "comprimido"], ["Dormir", "", 8, "comprimido"]]);
  });
});

describe("os de vez em quando", () => {
  it("o que se tomou uma vez nos últimos 90 dias e não tem dose na viagem", () => {
    const uma = (nome, dia, o) => dose(nome, dia, "15:00", { serie: false, ...o });
    const l = [uma("Dipirona", "2027-01-05"), uma("Dipirona", "2026-11-20"), uma("Soro", "2026-10-13"), uma("Velho", "2026-10-11"), uma("Na viagem", "2027-01-23"), uma("Depois", "2027-04-10"), ...serie("Contínuo", { ate: "2027-01-05" })];
    const { itens, avulsos } = conta(l);
    assert.deepEqual(avulsos, [{ chave: medKey("Dipirona", "Ana"), nome: "Dipirona", quem: "Ana" }, { chave: medKey("Soro", "Ana"), nome: "Soro", quem: "Ana" }]);
    assert.deepEqual(itens.map((x) => x.nome), ["Na viagem"]);
  });
});

describe("o que há em casa", () => {
  const est = (tem, o = {}) => ({ [medKey("Cálcio", "Ana")]: { nome: "Cálcio", quem: "Ana", tem, ...o } });
  const c = (tem, reserva = 2, l = serie("Cálcio"), o = {}) => contaDo(conta(l, o.v || PRAIA, { estoque: est(tem), ...o }).itens[0], reserva);
  it("desconta o que se toma até a saída, e diz quantos faltam até a volta, com a reserva", () => {
    // de hoje (10, com a das 8h) à véspera da saída (21) são 12 doses; a viagem leva 8, e 2 de reserva
    assert.deepEqual([c(30).naSaida, c(30).falta], [18, 0]);
    assert.deepEqual([c(22).falta, c(21).falta, c(21, 0).falta, c(12, 0).falta], [0, 1, 0, 8]);
    assert.deepEqual([casaTexto(c(21)), faltamTexto(c(21)), faltamTexto(c(30))], ["Em casa na saída: 9", "Falta 1", ""]);
    assert.deepEqual([casaTexto(c(12, 0)), faltamTexto(c(12, 0))], ["Em casa na saída: 0", "Faltam 8"]);
  });
  it("acaba antes da saída: quantos faltam até a volta, contando os dias de antes", () => {
    assert.deepEqual([casaTexto(c(5)), faltamTexto(c(5)), c(5).falta], ["Acaba antes da saída", "Faltam 17 até a volta", 17]);
  });
  it("o líquido diz a unidade", () => {
    const l = serie("Cálcio", { dose: "5 ml", de: "2027-01-22" });
    assert.deepEqual([casaTexto(c(20, 0, l)), faltamTexto(c(20, 0, l))], ["Em casa: 20 ml", "Faltam 20 ml"]);
    assert.equal(faltamTexto(c(20, 0, serie("Cálcio", { dose: "20 gotas", de: "2027-01-22" }))), "Faltam 140 gotas");
  });
  it("a dose já tomada hoje não é descontada de novo", () => {
    const l = serie("Cálcio");
    const hoje = l.find((o) => o.start === em("2027-01-10", "08:00"));
    assert.equal(c(22, 2, l, { checks: { [hoje.key]: { by: "Ana" } } }).naSaida, 11);
  });
  it("sem nada a tomar antes da saída, não se fala da saída", () => {
    const l = serie("Cálcio", { de: "2027-01-22" });
    assert.equal(casaTexto(c(12, 2, l)), "Em casa: 12");
  });
  it("com a viagem em curso, só o que falta tomar", () => {
    const l = serie("Cálcio");
    const feitos = Object.fromEntries(l.filter((o) => o.start < em("2027-01-25", "09:00")).map((o) => [o.key, { by: "Ana" }]));
    const r = c(5, 2, l, { now: em("2027-01-25", "10:00"), checks: feitos });
    assert.deepEqual([r.leva, r.naSaida, r.falta, casaTexto(r)], [8, 5, 1, "Em casa: 5"], "26 a 29 são 4, e 2 de reserva");
  });
  it("sem o número de casa, nada a dizer; com fração, falta a unidade inteira", () => {
    const [x] = conta(serie("Cálcio")).itens;
    assert.deepEqual([x.casa, casaTexto(contaDo(x, 2)), faltamTexto(contaDo(x, 2))], [null, "", ""]);
    assert.equal(c(16, 0, serie("Cálcio", { dose: "1½ comprimido", de: "2027-01-15" })).falta, 7, "10,5 antes e 12 na viagem: faltam 6,5");
    assert.equal(c(2, 0, serie("Cálcio", { dose: "1/3 de comprimido", de: "2027-01-22", ate: "2027-01-27" })).falta, 0, "seis terços são dois");
  });
});

describe("a lista da janela", () => {
  const l = [...serie("Cálcio"), ...serie("Lecitina", { quem: "Beto" }), ...serie("Antipulgas", { quem: "Mel", dias: [6], dose: "1 aplicação" }), ...serie("Vitamina", { quem: "" }), dose("Dipirona", "2027-01-05", "15:00", { serie: false }), dose("Soro", "2027-01-05", "15:00", { serie: false, quem: "Beto" })];
  const pessoas = [{ nome: "Ana", pet: false }, { nome: "Beto", pet: false }, { nome: "Mel", pet: true }, { nome: "", pet: false }];
  const v = (mala = {}) => ({ pessoas, ...conta(l), mala: { quem: null, reserva: 2, na: {}, ...mala } });
  const nomes = (m) => m.pessoas.map((p) => p.nome);
  it("quem vai começa pela pessoa do calendário (e o que está sem pessoa); se ela não toma nada, todos", () => {
    assert.deepEqual([quemComeca(pessoas, "ana"), quemComeca(pessoas, "Carla").length, quemComeca(pessoas).length, quemComeca([], "Ana")], [["Ana", ""], 4, 4, []]);
    const m = montaMala(v(), "Ana");
    assert.deepEqual([m.quem, nomes(m), m.avulsos.map((x) => x.nome)], [["Ana", ""], ["Ana", ""], ["Dipirona"]]);
  });
  it("o que a pessoa marcou vale mais, também ninguém; quem saiu da casa não atrapalha", () => {
    assert.deepEqual(nomes(montaMala(v({ quem: ["Mel", "Beto", "Davi"] }), "Ana")), ["Beto", "Mel"]);
    assert.deepEqual(montaMala(v({ quem: [] })), { quem: [], pessoas: [], avulsos: [] });
  });
  it("com uma pessoa só não há Quem vai: ela sempre vai", () => {
    const so = { ...v({ quem: [] }), pessoas: [pessoas[0]] };
    assert.deepEqual(nomes(montaMala(so)), ["Ana"]);
  });
  it("já foi para a mala: só enquanto o que está nela chega", () => {
    const k = medKey("Cálcio", "Ana");
    const na = (reserva, foi) => montaMala(v({ reserva, na: { [k]: foi } })).pessoas[0].itens[0].na;
    assert.deepEqual([na(2, 10), na(3, 10), na(1, 10), na(2, 0)], [true, false, true, false]);
    assert.deepEqual([naMala({ na: {} }, "x"), naMala({ na: { x: 0 } }, "x")], [false, true], "o de vez em quando não tem número");
  });
  it("o texto do Copiar a lista", () => {
    assert.equal(textoDaMala(montaMala(v()), "Praia, 22 jan a 29 jan"), [
      "Remédios da viagem: Praia, 22 jan a 29 jan", "", "Ana", "- Cálcio: 8 comprimidos, e 2 de reserva", "", "Beto", "- Lecitina: 8 comprimidos, e 2 de reserva",
      "", "Mel", "- Antipulgas: 1 aplicação, e 1 de reserva", "", "Sem pessoa", "- Vitamina: 8 comprimidos, e 2 de reserva",
      "", "De vez em quando: leve também", "- Dipirona (Ana)", "- Soro (Beto)",
    ].join("\n"));
    assert.equal(textoDaMala(montaMala(v({ quem: ["Mel"], reserva: 0 })), "Férias"), "Remédios da viagem: Férias\n\nMel\n- Antipulgas: 1 aplicação");
  });
});

describe("o que fica guardado", () => {
  it("é conferido campo a campo", () => {
    const certa = { de: "2027-01-22", ate: "2027-01-29", quem: ["Ana", ""], reserva: 3, na: { "calcio|ana": 10 } };
    const r = limpaMalas({
      [`${CAL}|a`]: { ...certa, quem: [" Ana ", "Ana", null], na: { "calcio|ana": 10, ruim: 1, "x|y": -1, "z|": "2" }, lixo: 1 },
      [`${CAL}|b|v`]: { de: "2027-01-22", ate: "2027-01-29", vez: true, reserva: 31, quem: "Ana", na: null },
      [FORA]: { ...certa }, ruim: certa, [`${CAL}|c`]: { ...certa, ate: "x" }, [`${CAL}|d`]: null, [`${CAL}|e`]: { ate: "2027-01-29" },
    });
    assert.deepEqual(r, { [`${CAL}|a`]: certa, [`${CAL}|b|v`]: { de: "2027-01-22", ate: "2027-01-29", vez: true, reserva: RESERVA, na: {} }, [FORA]: certa });
    assert.deepEqual([limpaMalas(null), limpaMalas([1]), limpaMalas("x")], [{}, {}, {}]);
    assert.equal(Object.keys(limpaMalas(Object.fromEntries(Array.from({ length: 50 }, (_, i) => [`${CAL}|${i}`, certa])))).length, 40);
    assert.deepEqual(RESERVAS, [0, 1, 2, 3]);
  });
  it("segue o compromisso quando o calendário troca o uid; as dos Dias fora ficam", () => {
    const d = dadosSeguem({ checks: {}, sent: {}, score: { entries: [], log: [] }, malas: { [`${CAL}|a`]: { ate: "x" }, [FORA]: { ate: "y" } } }, new Map([[`${CAL}|a`, { para: `${CAL}|b`, vezes: new Map() }]]));
    assert.deepEqual(d.malas, { [`${CAL}|b`]: { ate: "x" }, [FORA]: { ate: "y" } });
  });
});

/** Uma casa com um calendário e as doses dadas: o que o Malas pede dela. */
function casa({ on = true, eventos = [PRAIA], doses = serie("Cálcio"), away = null, now = NOW, people = [{ name: "Ana" }, { name: "Mel", pet: true }], surdos = [] } = {}) {
  const store = { data: { app: { mala_on: on || null, away }, malas: {}, checks: {}, estoque: {} }, vezes: 0, save() { this.vezes++; } };
  const home = {
    index: { people }, eventos, mudo: false, quieto: false, mudancas: 0, segue: new Set(), tracked: new Map([[REM, {}], [CAL, {}]]),
    occurrences: () => doses, leu: (c) => !surdos.includes(c), changed() { this.mudancas++; },
    agenda: { segue: (c) => home.segue.add(c) },
    preparos: { evento: (k, c) => (home.mudo ? undefined : home.eventos.find((e) => k === `${CAL}|${e.uid}${c.vez ? `|${e.recurrence_id}` : ""}`) || null) },
  };
  const m = new Malas({ store, log: makeLog(), home, chaveDe: medKey });
  m.agora = () => now;
  return { m, store, home, vai: (t) => (now = t) };
}

describe("a mala de cada viagem", () => {
  it("a conta de um compromisso: as pessoas na ordem da Família, com os pets, e quem não está lá no fim", () => {
    const { m } = casa({ doses: [...serie("Vitamina", { quem: "" }), ...serie("Xarope", { quem: "Zeca" }), ...serie("Xarope", { quem: "Carla" }), ...serie("Antipulgas", { quem: "mel", dias: [6] }), ...serie("Cálcio")], surdos: [REM] });
    const v = m.ver(m.doEvento(CAL, PRAIA));
    assert.deepEqual([v.chave, v.nome, v.dias, v.ultimo], [`${CAL}|p1`, "Viagem para a praia", 8, "2027-01-29"]);
    assert.deepEqual(v.pessoas, [{ nome: "Ana", pet: false }, { nome: "mel", pet: true }, { nome: "Carla", pet: false }, { nome: "Zeca", pet: false }, { nome: "", pet: false }]);
    assert.deepEqual([v.mala, v.sem_resposta, v.itens.length], [{ quem: null, reserva: RESERVA, na: {} }, [REM], 5]);
  });
  it("guarda quem vai, a reserva e o que foi para a mala, e o índice leva", () => {
    const { m, store, home } = casa();
    const v = m.doEvento(CAL, PRAIA);
    const k = medKey("Cálcio", "Ana");
    m.guarda(v, { item: k, total: 10 });
    m.guarda(v, { quem: ["Ana"], reserva: 3 });
    assert.deepEqual(store.data.malas, { [`${CAL}|p1`]: { de: "2027-01-22", ate: "2027-01-29", quem: ["Ana"], reserva: 3, na: { [k]: 10 } } });
    assert.deepEqual([m.indice(), m.ver(v).mala.reserva, store.vezes, home.mudancas, [...home.segue]], [store.data.malas, 3, 2, 2, [CAL]]);
    assert.deepEqual(m.guarda(v, { item: k }).na, {});
    assert.throws(() => m.guarda(v, { reserva: 31 }), /de 0 a 30 dias/);
    assert.throws(() => m.guarda(v, { reserva: 1.5 }), { code: "invalid_format" });
  });
  it("a vez de uma série tem a mala dela, e passam 40 no máximo", () => {
    const { m, store } = casa();
    for (let i = 0; i < 42; i++) m.guarda(m.doEvento(CAL, { ...PRAIA, recurrence_id: `v${i}` }), { reserva: 1 });
    const l = Object.keys(store.data.malas);
    assert.deepEqual([l.length, l[0], store.data.malas[l[0]].vez], [40, `${CAL}|p1|v2`, true]);
  });
  it("os Dias fora: o nome, o período, e outras férias começam do zero", () => {
    const { m, store, home } = casa({ away: { from: "2027-01-20", to: "2027-01-31", ferias: true } });
    const f = m.fora();
    assert.deepEqual(f, { chave: FORA, nome: "Férias", start: "2027-01-20", end: "2027-02-01" });
    m.guarda(f, { quem: ["Ana"], item: "x|ana", total: 4 });
    assert.equal(home.segue.size, 0);
    store.data.app.away = { from: "2027-01-22", to: "2027-02-02" };
    assert.deepEqual([m.fora().nome, m.ver(m.fora()).mala.na], ["Dias fora", { "x|ana": 4 }], "o período mudou um pouco: é a mesma viagem");
    store.data.app.away = { from: "2027-02-10", to: "2027-02-20", ferias: true };
    assert.deepEqual(m.ver(m.fora()).mala, { quem: null, reserva: RESERVA, na: {} });
    assert.deepEqual(m.guarda(m.fora(), { reserva: 0 }), { quem: null, de: "2027-02-10", ate: "2027-02-20", reserva: 0, na: {} });
    store.data.app.away = null;
    assert.equal(m.fora(), null);
  });
  it("diz por que não dá: desligado, o que passou, o que não é compromisso, sem Dias fora, longe demais", () => {
    const { m } = casa({ on: false });
    assert.deepEqual(m.indice(), {});
    assert.throws(() => m.ver(m.doEvento(CAL, PRAIA)), { code: "mala_off", message: /Ligue os Remédios da viagem/ });
    const { m: l } = casa();
    assert.throws(() => l.ver(l.doEvento(CAL, { ...PRAIA, start: "2027-01-01", end: "2027-01-08" })), { code: "passou" });
    assert.throws(() => l.ver(l.doEvento(CAL, { ...PRAIA, start: "2029-06-01", end: "2029-06-08" })), { code: "longe" });
    assert.throws(() => l.ver(null), { code: "not_found" });
    assert.throws(() => l.doEvento(CAL, null), { code: "not_found" });
    assert.throws(() => l.doEvento(CAL, { uid: "x", start: "" }), { code: "not_found" });
    assert.throws(() => l.doEvento(CAL, { ...PRAIA, description: "#rotina" }), { code: "invalid_format" });
    assert.equal(l.doEvento(CAL, { uid: "x", start: "2027-01-22", end: "2027-01-25" }).nome, "Viagem");
  });
  it("sai uma semana depois da volta; a viagem que mudou para mais tarde fica", () => {
    const { m, store, home, vai } = casa();
    m.guarda(m.doEvento(CAL, PRAIA), { reserva: 1 });
    vai(em("2027-01-29", "12:00") + FICA * DIA);
    m.arruma();
    assert.equal(Object.keys(store.data.malas).length, 1, "o sétimo dia");
    vai(em("2027-01-29", "12:00") + (FICA + 1) * DIA);
    home.mudo = true;
    m.arruma();
    home.mudo = false;
    home.quieto = true;
    m.arruma();
    home.quieto = false;
    assert.equal(Object.keys(store.data.malas).length, 1, "o calendário não respondeu, ou uma cópia está voltando");
    home.eventos = [{ ...PRAIA, start: "2027-03-01", end: "2027-03-05" }];
    m.arruma();
    assert.deepEqual([store.data.malas[`${CAL}|p1`].de, store.data.malas[`${CAL}|p1`].ate], ["2027-03-01", "2027-03-04"]);
    vai(em("2027-03-20"));
    m.arruma();
    assert.deepEqual(store.data.malas, {});
    const antes = store.vezes;
    m.arruma();
    assert.equal(store.vezes, antes, "sem nada a tirar, nada é gravado");
  });
  it("a dos Dias fora sai pela data, com ou sem eles marcados; a do compromisso apagado, também", () => {
    const { m, store, home, vai } = casa({ away: { from: "2027-01-20", to: "2027-01-31" } });
    m.guarda(m.fora(), { reserva: 1 });
    m.guarda(m.doEvento(CAL, PRAIA), { reserva: 1 });
    home.eventos = [];
    m.arruma();
    assert.equal(Object.keys(store.data.malas).length, 2, "apagado antes da viagem, espera: o Desfazer traz de volta");
    vai(em("2027-02-20"));
    m.arruma();
    assert.deepEqual(store.data.malas, {});
  });
});
