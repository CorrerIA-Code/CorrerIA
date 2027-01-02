// Os cantos do Feito, do Feito em parte, do Pular e do Desfazer: a rotina de 1 ponto, a parte que se desfaz, a «Só uma vez», quem fez e não está no
// placar, o evento que o Google criou de novo, e a vez nos feriados e nas férias. Na casa inventada inteira, com o relógio parado numa quarta-feira.
import { at, addDaysYmd } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { liveHome } from "./live-house.mjs";
import { buildDescription, parseKind } from "../rootfs/app/services/kinds.js";
import { medKey } from "../rootfs/app/ai/medicine-info.js";

const NOW = at(2026, 12, 2, 14).getTime();
const TODAY = "2026-12-02";
const day = (n) => addDaysYmd(TODAY, n);
let house;
let home;
let store;
const opens = (google = false) => {
  house = liveHome({ google });
  ({ home, store } = house);
};
beforeEach(() => {
  mock.timers.enable({ apis: ["Date"], now: NOW });
  opens();
});
afterEach(() => mock.timers.reset());

/** Um evento do dia todo, n dias depois de hoje; devolve a chave da vez dele. */
const put = (summary, k, n = 0, more = {}) => {
  house.criar({ summary, start: day(n), end: day(n + 1), description: buildDescription(k), ...more });
  return house.chave(house.vez(summary));
};
const ROUTINE = { kind: "rotina", points: 10 };
const mark = (key) => store.data.checks[key];
const given = () => store.data.score.entries.map((e) => [e.who, e.points]);

describe("o Feito", () => {
  it("com uma parte, a rotina de 1 ponto ainda dá 1", () => {
    home.check(put("Louça", { ...ROUTINE, points: 1 }), true, "Ana", "rotina", "Ana", 0.75);
    assert.deepEqual(given(), [["Ana", 1]]);
  });
  it("desfazer o que ninguém marcou não faz nada, nem falha", () => {
    const key = put("Louça", ROUTINE);
    home.check(key, false, "Ana", "rotina");
    assert.deepEqual([mark(key), given()], [undefined, []]);
  });
  it("da que volta depois de feita, por quem não está no placar: fica o nome de quem fez, e não o de quem marcou", async () => {
    const key = put("Regar", { ...ROUTINE, after: { n: 3, unit: "dias" } });
    await home.check(key, true, "Ana", "rotina", "Davi");
    assert.deepEqual([mark(key).by, given()], ["Davi", []]);
  });
});

describe("o Feito em parte", () => {
  it("a parte de 1 ponto dá 1, e quem fez fica com o nome do placar ou, fora dele, com o que foi dito", async () => {
    const key = put("Louça", { ...ROUTINE, points: 1 });
    await home.part(key, 0.5, "Celular da casa", "ana");
    assert.deepEqual([mark(key).by, store.data.parts[key].list[0].by, given()], ["Ana", "Ana", [["Ana", 1]]]);
    const other = put("Garagem", ROUTINE);
    await home.part(other, 0.5, "Celular da casa", "Davi");
    assert.deepEqual([mark(other).by, store.data.parts[other].list[0].by], ["Davi", "Davi"]);
    const nobody = put("Quintal", ROUTINE);
    await home.part(nobody, 0.5, "Celular da casa", "");
    assert.equal(mark(nobody).by, "Celular da casa");
  });
  it("a «Só uma vez» fica no dia dela: o evento não anda", async () => {
    const key = put("Armário", ROUTINE);
    await home.part(key, 0.5, "Ana", "Ana");
    assert.equal(house.vez("Armário").start, TODAY);
    assert.deepEqual([mark(key).moved, house.mandadas], [undefined, []]);
  });
  it("desfazer a segunda parte deixa a primeira marcada, com os pontos dela", async () => {
    const key = put("Louça", ROUTINE);
    await home.part(key, 0.25, "Ana", "Ana");
    await home.part(key, 0.5, "Beto", "Beto");
    assert.deepEqual(given(), [["Ana", 3], ["Beto", 5]]);
    home.check(key, false, "Beto", "rotina");
    assert.deepEqual([mark(key).by, mark(key).part.frac, store.data.parts[key].done, given()], ["Ana", 0.25, 0.25, [["Ana", 3]]]);
    home.check(key, false, "Ana", "rotina");
    assert.deepEqual([mark(key), store.data.parts[key], given()], [undefined, undefined, []]);
  });
  it("pular o resto guarda as partes na marca, e o Desfazer do Pular as traz de volta", async () => {
    const key = put("Louça", ROUTINE);
    await home.part(key, 0.25, "Ana", "Ana");
    await home.skip(key, "Ana");
    assert.deepEqual([mark(key).skipped, mark(key).parts.done, store.data.parts[key], given()], [true, 0.25, undefined, [["Ana", 3]]]);
    home.check(key, false, "Ana", "rotina");
    assert.deepEqual([store.data.parts[key].done, mark(key).part.frac], [0.25, 0.25]);
  });
});

it("pular a «Só uma vez»: sai da lista, e o evento fica onde estava", async () => {
  const key = put("Armário", ROUTINE);
  assert.deepEqual(await home.skip(key, "Ana"), { skipped: true });
  assert.deepEqual([mark(key).skipped, house.vez("Armário").start, house.mandadas], [true, TODAY, []]);
});

describe("o remédio que mudou", () => {
  const MED = { kind: "remedio", dose: "1 comprimido", who: "Ana" };
  const [ana, beto] = [medKey("Cálcio", "Ana"), medKey("Cálcio", "Beto")];
  const raw = (who) => ({ summary: "Cálcio", description: buildDescription({ ...MED, who }) });
  const has = () => Object.keys(store.data.estoque);
  it("de pessoa: o que há em casa vai junto, se nenhum outro horário de hoje em diante ficou com o de antes", () => {
    store.setStock(ana, { nome: "Cálcio", quem: "Ana", tem: 10 });
    put("Cálcio", MED); // o dia todo de hoje: começa à meia-noite
    const other = house.vez("Cálcio");
    home.medicineChanged(raw("Ana"), raw("Beto"), "outro-uid");
    assert.deepEqual(has(), [ana], "o de hoje ainda é da Ana");
    home.medicineChanged(raw("Ana"), raw("Beto"), other.uid);
    assert.deepEqual([has(), store.data.estoque[beto].tem], [[beto], 10]);
  });
  it("só de dia, ou sem nada contado: fica tudo igual", () => {
    store.setStock(ana, { nome: "Cálcio", quem: "Ana", tem: 10 });
    let changes = 0;
    home.changed = () => changes++;
    home.medicineChanged(raw("Ana"), raw("Ana"), "u1");
    home.medicineChanged(raw("Beto"), raw("Davi"), "u1");
    assert.deepEqual([has(), changes], [[ana], 0]);
  });
});

describe("a vez de quem se reveza", () => {
  const turn = (k = {}) => {
    put("Louça", { ...ROUTINE, reveza: ["Ana", "Beto"], ...k }, 0, { rrule: "FREQ=DAILY" });
    return () => [...home.turnos().values()][0].dias;
  };
  it("nas férias da casa e nos feriados que ela pula, a vez não gasta; com os Feriados desligados, sim", () => {
    const dates = turn({ skipHolidays: true });
    assert.ok(!dates().includes("2026-12-25"));
    assert.ok(dates().includes(day(3)));
    store.setApp({ feriados: false });
    assert.ok(dates().includes("2026-12-25"));
    store.setApp({ away: { from: day(3), to: day(4) } });
    assert.deepEqual([1, 2, 3, 4, 5].map((n) => dates().includes(day(n))), [true, true, false, false, true]);
  });
});

describe("o evento que o Google criou de novo", () => {
  const AFTER = { ...ROUTINE, who: "Ana", after: { n: 3, unit: "dias" } };
  const moved = { cal: "calendar.casa", uid: "velho", summary: "Regar", recreated: true, day: TODAY, next: day(3), who: "Ana", onde: "" };
  const ev = (uid, k, more) => ({ uid, summary: "Regar", start: day(3), end: day(4), description: k ? buildDescription(k) : "", ...more });
  const found = (events, m = moved) => {
    home.eventosDe = () => events;
    home.findRaw = (cal, uid) => events.find((e) => e.uid === uid) || null;
    return (home.movedRaw(m) || {}).uid;
  };
  it("com o de antes ainda lá, vale o novo; sem o novo, o de antes", () => {
    assert.equal(found([ev("velho", AFTER, { start: TODAY }), ev("novo", AFTER)]), "novo");
    assert.equal(found([ev("velho", AFTER, { start: TODAY })]), "velho");
    assert.equal(found([ev("velho", AFTER), ev("novo", AFTER)], { ...moved, recreated: false }), "velho");
  });
  it("o de outra pessoa, de outro nome, de outro cômodo, ou que não volta depois de feito, não é ele", () => {
    for (const [what, e] of Object.entries({
      "outra pessoa": ev("x", { ...AFTER, who: "Beto" }),
      "outro cômodo": ev("x", { ...AFTER, rooms: ["Sala"] }),
      "outro nome": ev("x", AFTER, { summary: "Adubar" }),
      "não volta": ev("x", { ...ROUTINE, who: "Ana" }),
      "um compromisso": ev("x", null),
      "uma série": ev("x", AFTER, { rrule: "FREQ=DAILY" }),
    })) assert.equal(found([e]), undefined, what);
    assert.equal(found([ev("x", AFTER, { start: day(9) })]), "x", "o mesmo, noutra data");
  });
});

describe("o «Quem fez?» respondido depois", () => {
  const answers = async (k) => {
    const key = put("Regar", { ...ROUTINE, after: { n: 3, unit: "dias" }, ...k });
    await home.check(key, true, "", "rotina", "");
    house.sincroniza();
    home.check(key, true, "", "rotina", "Beto");
    return [mark(key).by, given()];
  };
  it("os pontos vão a quem foi, também quando é 1; sem pontos, nenhuma linha no Extrato", async () => {
    assert.deepEqual(await answers({ points: 1 }), ["Beto", [["Beto", 1]]]);
    opens();
    assert.deepEqual(await answers({ points: 0 }), ["Beto", []]);
  });
  it("com o evento já apagado, só o nome muda", async () => {
    const key = put("Regar", { ...ROUTINE, after: { n: 3, unit: "dias" } });
    await home.check(key, true, "", "rotina", "");
    house.eventos().splice(0);
    house.sincroniza();
    home.afterWho(key, "Beto");
    assert.deepEqual([mark(key).by, given()], ["Beto", []]);
  });
});

it("desfazer traz o evento para o dia dele, sem o dia de hoje no «Feito em»", async () => {
  const key = put("Regar", { ...ROUTINE, after: { n: 3, unit: "dias" }, history: ["2026-11-20"] });
  await home.check(key, true, "Ana", "rotina", "Ana");
  house.sincroniza();
  assert.deepEqual([house.vez("Regar").start, parseKind(house.vez("Regar").description).history], [day(3), [TODAY, "2026-11-20"]]);
  await home.check(key, false, "Ana", "rotina");
  house.sincroniza();
  assert.deepEqual([house.vez("Regar").start, parseKind(house.vez("Regar").description).history, mark(key), given()], [TODAY, ["2026-11-20"], undefined, []]);
});
