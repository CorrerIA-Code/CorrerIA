// frontend/src/screens/routines/models.js: the second line of a routine, its part of the day, when it is late,
// and today's order by the part of the day.
import "./_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { at } from "./helpers.mjs";
import {
  KIND_UI, afterSub, routineSub, periodOf, routineLate, routineLateRank, byPeriod, placeText, doseVerb,
} from "../frontend/src/screens/routines/labels.js";

const MORNING = at(2026, 11, 2, 9), AFTERNOON = at(2026, 11, 2, 15), NIGHT = at(2026, 11, 2, 21), EARLY_HOURS = at(2026, 11, 3, 2);

describe("models: the button of a dose (Tomei only for whoever takes it)", () => {
  it("Tomei for me; Tomado for someone else, a pet or no one; in the sheet, with the name", () => {
    assert.equal(doseVerb("davi", "Davi"), "Tomei", "accents and case do not matter");
    assert.equal(doseVerb("Davi", "Davi", true), "Tomei");
    assert.equal(doseVerb("Aurora", "Davi"), "Tomado");
    assert.equal(doseVerb("Aurora", "Davi", true), "Aurora tomou");
    assert.equal(doseVerb("Mimi", "Davi", true), "Mimi tomou");
    assert.equal(doseVerb("", "Davi", true), "Tomado");
    assert.equal(doseVerb("Davi", ""), "Tomado", "a device without a known person: the generic one");
  });
});

describe("models: placeText (where a maintenance is done)", () => {
  it("its equipments, else its rooms; the one name of before too", () => {
    assert.equal(placeText({ equips: ["Ar-condicionado", "TV"], rooms: ["Quarto", "Sala"] }), "Ar-condicionado, TV");
    assert.equal(placeText({ equips: [], rooms: ["Quarto", "Sala"] }), "Quarto, Sala");
    assert.equal(placeText({ equip: "Filtro", room: "Cozinha" }), "Filtro");
    assert.equal(placeText({ room: "Cozinha" }), "Cozinha");
    assert.equal(placeText({}), "");
  });
});

describe("models: KIND_UI", () => {
  it("every model has a label and an icon; the ones you can do have a verb", () => {
    for (const [k, v] of Object.entries(KIND_UI)) {
      assert.ok(v.label && v.icon, k);
      if (k) assert.ok(v.verb && v.done, k);
    }
    assert.deepEqual([KIND_UI.remedio.verb, KIND_UI.conta.verb, KIND_UI.manutencao.done], ["Tomei", "Paguei", "feita"]);
  });
});

describe("models: the line under a routine", () => {
  it("routineSub: time or part of the day, who, done or skipped, from yesterday", () => {
    assert.equal(routineSub({ period: "manha", who: "Ana" }, MORNING), "de manhã · Ana");
    assert.equal(routineSub({ time: "19:30" }, MORNING), "19:30");
    assert.equal(routineSub({}, MORNING), "hoje");
    assert.equal(routineSub({ yesterday: true, who: "Beto" }, MORNING), "ficou de ontem · Beto");
    assert.equal(routineSub({ late: 3, yesterday: false, time: "09:00", who: "Beto" }, MORNING), "atrasada há 3 dias · Beto", "1.232.4: a de uma vez");
    assert.equal(routineSub({ late: 0, yesterday: false, time: "09:00" }, MORNING), "09:00");
    assert.equal(routineSub({ period: "noite", done: { by: "Ana" } }, MORNING), "feito por Ana", "done: the part of the day goes away");
    assert.equal(routineSub({ done: {} }, MORNING), "feito");
    assert.equal(routineSub({ done: { skipped: true } }, MORNING), "pulada");
  });
  it("afterSub (comes back N days after done): late, the time, who, when it comes back", () => {
    const after = { n: 3, unit: "dias" };
    assert.equal(afterSub({ after, late: 2, who: "Ana" }, MORNING), "atrasada há 2 dias · Ana · volta 3 dias depois");
    assert.equal(afterSub({ after, late: 1 }, MORNING), "venceu ontem · volta 3 dias depois");
    assert.equal(afterSub({ after, period: "tarde" }, MORNING), "à tarde · volta 3 dias depois");
    assert.equal(afterSub({ after, time: "07:00" }, MORNING), "07:00 · volta 3 dias depois");
    assert.equal(afterSub({ after: { n: 1, unit: "semanas" } }, MORNING), "hoje · volta 1 semana depois");
    assert.equal(afterSub({ after, done: { by: "Beto" }, next: "2026-11-05" }, MORNING), "feito por Beto · volta quinta, 5 de nov");
    assert.equal(afterSub({ after, done: { skipped: true } }, MORNING), "pulada · volta em 3 dias");
    assert.equal(afterSub({ after, done: {} }, MORNING), "feito por alguém · volta em 3 dias");
    assert.equal(routineSub({ after, late: 1 }, MORNING), "venceu ontem · volta 3 dias depois", "routineSub hands it to afterSub");
  });
});

describe("models: parts of the day", () => {
  it("periodOf: the one chosen, else the one of the time", () => {
    assert.equal(periodOf({ period: "noite", time: "08:00" }), "noite");
    assert.deepEqual(["06:00", "12:00", "17:59", "18:00", "03:00"].map((time) => periodOf({ time })), ["manha", "tarde", "tarde", "noite", "noite"]);
    assert.equal(periodOf({}), "");
  });
  it("routineLate: from an earlier day, or its part of the day has passed", () => {
    assert.equal(routineLate({ late: 1 }, MORNING), true);
    assert.equal(routineLate({ period: "manha" }, AFTERNOON), true);
    assert.equal(routineLate({ period: "manha" }, MORNING), false);
    assert.equal(routineLate({ period: "noite" }, AFTERNOON), false);
    assert.equal(routineLate({ period: "manha", done: {} }, AFTERNOON), false, "done is never late");
    assert.equal(routineLate({}, NIGHT), false, "any time: never late today");
    assert.equal(routineLate({ period: "manha" }, EARLY_HOURS), false, "after midnight the morning hasn't come yet");
    assert.equal(routineLate({ yesterday: true }, MORNING), true, "left from yesterday");
    assert.equal(routineLate({ yesterday: true, done: {} }, MORNING), false);
    assert.deepEqual([{ yesterday: true }, { late: 2 }, { period: "manha" }, {}, { yesterday: true, done: {} }].map((r) => routineLateRank(r, AFTERNOON)), [2, 2, 1, 0, 0]);
  });
  it("byPeriod: now, then what passed, then any time, then later (keeping the order inside)", () => {
    const list = [{ n: "noite", period: "noite" }, { n: "livre1" }, { n: "manha", period: "manha" }, { n: "tarde1", period: "tarde" }, { n: "livre2" }, { n: "tarde2", time: "13:00" }];
    const order = (now) => byPeriod(list, now).map((r) => r.n);
    assert.deepEqual(order(MORNING), ["manha", "livre1", "livre2", "tarde1", "tarde2", "noite"]);
    assert.deepEqual(order(AFTERNOON), ["tarde1", "tarde2", "manha", "livre1", "livre2", "noite"]);
    assert.deepEqual(order(NIGHT), ["noite", "manha", "tarde1", "tarde2", "livre1", "livre2"]);
    assert.deepEqual(byPeriod([{ n: "a", p: "tarde" }], AFTERNOON, (r) => r.p).map((r) => r.n), ["a"], "with another way to read the part of the day");
  });
});
