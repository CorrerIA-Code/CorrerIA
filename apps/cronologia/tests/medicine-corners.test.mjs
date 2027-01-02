// Os cantos da conta dos remédios: a dose da meia-noite, o meio comprimido, o que há em casa no limite, e o que vai na mala (a dose da hora da volta, o
// remédio de toda semana que não é «de vez em quando»). Contado à mão. Pessoas inventadas.
import { at, isoLocal, makeLog } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { numberOf, howMuchGoes, leavesDose, cleanStock, homeStock, HAS_MAX, LEAVE_MAX } from "../rootfs/app/services/medicine-stock.js";
import { dateRangeOf, suitcaseCount, PackingLists, OUT_MARK } from "../rootfs/app/services/travel-medicine.js";
import { parseKind, occurrenceKey } from "../rootfs/app/services/kinds.js";

const CAL = "calendar.remedios";
const keyOf = (name, who) => `${name}|${who}`.toLowerCase();
/** Uma dose: o nome, a hora, quanto e de quem. */
const dose = (name, when, { quanto = "1 comprimido", quem = "Ana", ...raw } = {}) => {
  const r = { uid: `u-${name}`, summary: name, start: isoLocal(when), end: isoLocal(new Date(when.getTime() + 900000)), description: `#remédio\nDose: ${quanto}\nQuem toma: ${quem}`, ...raw };
  return { cal: CAL, raw: r, k: parseKind(r.description), key: occurrenceKey(CAL, r), start: when.getTime(), allDay: false };
};

describe("o que há em casa", () => {
  const now = at(2026, 11, 2, 14).getTime();
  const stock = (tem, more = {}) => ({ "cálcio|ana": { nome: "Cálcio", quem: "Ana", tem, em: "2026-11-01T10:00:00.000Z", ...more } });
  const home = (occurrences, estoque, more = {}) => homeStock({ estoque, occurrences, chaveDe: keyOf, now, ...more })[0];

  it("o número maior que cabe ainda vale, e um a mais, não", () => {
    assert.deepEqual([numberOf(HAS_MAX), numberOf(HAS_MAX + 1), numberOf("10", 10), numberOf("11", 10)], [9999999, null, 10, null]);
    assert.deepEqual([howMuchGoes(`${LEAVE_MAX} gotas`).n, howMuchGoes(`${LEAVE_MAX + 1} gotas`)], [99999, null]);
  });
  it("a dose que não diz quantos saem usa o que a pessoa escreveu, também meio comprimido", () => {
    assert.deepEqual([leavesDose("50 mg", 0.5), leavesDose("50 mg", 2), leavesDose("50 mg", 0), leavesDose("1/2 comprimido", 3)], [0.5, 2, 1, 0.5]);
  });
  it("a data que não é uma data não fica guardada", () => {
    for (const em of ["ontem", 5, null]) assert.equal(cleanStock({ nome: "Cálcio", quem: "Ana", tem: 3, em }).em, "1970-01-01T00:00:00.000Z", String(em));
    assert.equal(cleanStock({ nome: "Cálcio", tem: 3, em: "2026-11-01T10:00:00Z" }).em, "2026-11-01T10:00:00Z");
  });
  it("a dose da meia-noite de hoje, que ainda não foi marcada, conta", () => {
    // com 1 em casa: a de hoje à 0h leva o último, e a de amanhã já não tem
    const x = home([dose("Cálcio", at(2026, 11, 2)), dose("Cálcio", at(2026, 11, 3))], stock(1));
    assert.deepEqual([x.dias, x.acaba], [1, true]);
  });
  it("a unidade é a da primeira dose que diz uma", () => {
    const x = home([dose("Cálcio", at(2026, 11, 2, 20), { quanto: "2" }), dose("Cálcio", at(2026, 11, 3, 8)), dose("Cálcio", at(2026, 11, 3, 20), { quanto: "5 ml" })], stock(30));
    assert.deepEqual([x.un, x.uns], ["comprimido", "comprimidos"]);
  });
});

describe("a mala da viagem", () => {
  const [src, until] = [at(2027, 1, 10, 9), at(2027, 1, 12, 18)];
  const now = at(2027, 1, 5, 12).getTime();
  const count = (occurrences, more = {}) => suitcaseCount({ occurrences, chaveDe: keyOf, de: src.getTime(), ate: until.getTime(), now, ...more });

  it("o que começa e acaba na mesma hora é daquele dia", () => {
    const day = at(2027, 1, 10);
    assert.deepEqual(dateRangeOf(isoLocal(day), isoLocal(day)), { de: day.getTime(), ate: day.getTime(), diaTodo: false, dias: 1, ultimo: "2027-01-10" });
  });
  it("a dose da hora da volta é a primeira da reserva", () => {
    const { itens } = count([dose("Cálcio", at(2027, 1, 11, 18), { rrule: "FREQ=DAILY" }), dose("Cálcio", until, { rrule: "FREQ=DAILY" })]);
    assert.deepEqual([itens[0].doses, itens[0].reserva[0], itens[0].reserva[1]], [1, [1, 1], [1, 1]]);
  });
  it("o remédio que se repete e não cai na viagem não é «de vez em quando»; o que se tomou uma vez, é", () => {
    const before = at(2026, 12, 20, 8);
    const { itens, avulsos } = count([dose("Vitamina D", before, { rrule: "FREQ=WEEKLY;COUNT=1" }), dose("Cálcio", before, { recurrence_id: "20261220T080000" }), dose("Dor de cabeça", before)]);
    assert.deepEqual([itens, avulsos.map((x) => x.nome)], [[], ["Dor de cabeça"]]);
  });

  const packing = (away, malas = {}) => {
    const p = new PackingLists({ store: { data: { app: { mala_on: true, away }, malas, checks: {}, estoque: {} } }, log: makeLog(), home: {}, chaveDe: keyOf });
    p.agora = () => now;
    return p;
  };
  const kept = (de, ate) => ({ [OUT_MARK]: { de, ate, reserva: 5, na: { "cálcio|ana": 3 } } });
  const reserveOf = (malas) => {
    const p = packing({ from: "2027-01-10", to: "2027-01-15" }, malas);
    return p.ofIt(p.fora(), p.confere(p.fora())).reserva;
  };
  it("os Dias fora que mudaram seguem com a mala guardada enquanto têm um dia em comum; outros começam do zero", () => {
    assert.deepEqual([reserveOf(kept("2027-01-05", "2027-01-10")), reserveOf(kept("2027-01-15", "2027-01-20"))], [5, 5]);
    assert.deepEqual([reserveOf(kept("2027-01-04", "2027-01-09")), reserveOf(kept("2027-01-16", "2027-01-20"))], [2, 2]);
  });
  it("a viagem que acaba em mais de 770 dias está longe demais: com a reserva, passaria do que a agenda lê", () => {
    const p = packing(null);
    const trip = (days) => ({ start: isoLocal(new Date(now + (days - 3) * 86400000)), end: isoLocal(new Date(now + days * 86400000)) });
    assert.equal(p.confere(trip(769)).dias, 4);
    assert.throws(() => p.confere(trip(771)), { code: "longe" });
  });
});
