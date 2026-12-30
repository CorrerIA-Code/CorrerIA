// Integration, «Revezar»: de quem é a vez no índice, o Feito que passa (faça quem fizer), o Desfazer que devolve, o Pular, o Feito em parte e o
// Amanhã que não passam, a rotina que volta depois de feita (também no calendário que recria o evento), o «Este e os próximos» e o reinício, no
// servidor de verdade contra o Home Assistant de mentira.
import { startStack, day } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";

const HOME = "calendar.casa";
const FAMILY = "calendar.familia"; // sem mudar compromisso: o app cria o novo e apaga o de antes (outro uid)
const ORDER = ["Davi", "Aurora"];
describe("CR-R02: revezar", () => {
  let stack;
  let c;
  let h;
  const creates = (cal, summary, { rrule, mais: more = "", ini = 0, reveza: takesTurns = ORDER } = {}) =>
    c.call("calendar/event/create", { entity_id: cal, event: { summary, start: day(ini), end: day(ini + 1), ...(rrule ? { rrule } : {}), description: `#rotina\nPontos: 10\n${more}Reveza: ${takesTurns.join("; ")}` } });
  const ofDay = (ix, name) => ix.routines.find((r) => r.summary === name);
  const ofRecord = (ix, name) => ix.catalog.find((r) => r.summary === name);
  const waits = (name, pred, o) => h.wait((ix) => ofDay(ix, name) && ofRecord(ix, name) && pred(ofDay(ix, name), ofRecord(ix, name), ix), o).then((ix) => [ofDay(ix, name), ofRecord(ix, name), ix]);
  before(async () => {
    stack = await startStack({ fakeEnv: { FAKE_EXTRA_CALENDARS: "1" } });
    c = await stack.client();
    h = await stack.home(c);
  });
  after(() => stack && stack.stop());

  it("a de todo dia: hoje é do primeiro, e as próximas seguem a ordem", async () => {
    await creates(HOME, "Pôr a mesa", { rrule: "FREQ=DAILY" });
    const [r, cad, ix] = await waits("Pôr a mesa", (x) => x.reveza, "a rotina que reveza");
    assert.deepEqual([r.who, r.reveza, cad.who], ["Davi", ORDER, "Davi"]);
    const v = ix.vezes[`${HOME}|${r.uid}`];
    assert.deepEqual([v.vez, v.de, v.ate, v.dias.slice(0, 3)], ["Davi", day(0), day(0), [day(1), day(2), day(3)]]);
  });
  it("feita pela Aurora, os pontos são dela e a vez passa; o Desfazer devolve; pular e parte não passam", async () => {
    const [r] = await waits("Pôr a mesa", (x) => x.reveza, "a rotina");
    await c.call("cronologia/check/set", { key: r.key, done: true, kind: "rotina", who: "Aurora" });
    const [done, cad] = await waits("Pôr a mesa", (x) => x.done, "a feita");
    assert.deepEqual([done.who, done.done.by, done.done.vez, cad.who], ["Davi", "Aurora", { nome: "Davi", i: 0 }, "Aurora"]);
    await c.call("cronologia/check/set", { key: r.key, done: false, kind: "rotina" });
    assert.equal((await waits("Pôr a mesa", (x) => !x.done, "o Desfazer"))[1].who, "Davi");
    await c.call("cronologia/check/set", { key: r.key, skip: true });
    assert.equal((await waits("Pôr a mesa", (x) => x.done && x.done.skipped, "o Pular"))[1].who, "Davi");
    await c.call("cronologia/check/set", { key: r.key, done: false, kind: "rotina" });
    await waits("Pôr a mesa", (x) => !x.done, "o Desfazer do Pular");
    await c.call("cronologia/check/part", { key: r.key, frac: 0.5, who: "Davi" });
    assert.equal((await waits("Pôr a mesa", (x) => x.done && x.done.part, "a parte"))[1].who, "Davi");
    await c.call("cronologia/check/set", { key: r.key, done: false, kind: "rotina" });
    await waits("Pôr a mesa", (x) => !x.done && !x.part, "sem a parte");
  });
  it("mudada deste dia em diante, a série nova segue a vez; e o reinício não a perde", async () => {
    const [r] = await waits("Pôr a mesa", (x) => x.reveza, "a rotina");
    await c.call("cronologia/check/set", { key: r.key, done: true, kind: "rotina" });
    await waits("Pôr a mesa", (x) => x.done, "a feita");
    const evs = await stack.events(HOME, 0, 4);
    const tomorrow = evs.find((e) => e.summary === "Pôr a mesa" && JSON.stringify(e.start).includes(day(1)));
    await c.call("calendar/event/update", { entity_id: HOME, uid: tomorrow.uid, recurrence_id: tomorrow.recurrence_id, recurrence_range: "THISANDFUTURE", event: { summary: "Pôr a mesa", start: day(1), end: day(2), rrule: "FREQ=DAILY", description: `#rotina\nPontos: 20\nReveza: ${ORDER.join("; ")}` } });
    // a lista mostra a série de hoje até ela acabar; a nova, que começa amanhã, já tem a vez de quem vem depois
    const newOne = (ix) => Object.entries(ix.vezes || {}).find(([id, v]) => id !== `${HOME}|${r.uid}` && v.de === day(1) && v.dias && v.dias[0] === day(2));
    assert.equal(newOne(await h.wait(newOne, "a série nova"))[1].vez, "Aurora");
    await stack.reabrirApp();
    c = await stack.client();
    h = await stack.home(c);
    const ix = await h.wait(newOne, "depois do reinício");
    assert.deepEqual([newOne(ix)[1].vez, ofRecord(ix, "Pôr a mesa").who], ["Aurora", "Aurora"]);
  });
  it("apagada e trazida de volta: a vez continua de quem era; outra com o mesmo nome começa do primeiro", async () => {
    const name = "Varrer a sala";
    await creates(HOME, name, { rrule: "FREQ=DAILY" });
    const [r] = await waits(name, (x) => x.reveza, "a rotina");
    await c.call("cronologia/check/set", { key: r.key, done: true, kind: "rotina", who: "Davi" });
    await waits(name, (x, y) => x.done && y.who === "Aurora", "a vez passou");
    await c.call("calendar/event/delete", { entity_id: HOME, uid: r.uid });
    await h.wait((ix) => !ofRecord(ix, name), "a apagada");
    await creates(HOME, name, { rrule: "FREQ=DAILY" });
    const [another] = await waits(name, (x, y) => x.uid !== r.uid && y.who, "a outra, com o mesmo nome");
    assert.equal(another.who, "Davi");
    await c.call("calendar/event/delete", { entity_id: HOME, uid: another.uid });
    await h.wait((ix) => !ofRecord(ix, name), "a outra apagada");
    const l = (await c.call("cronologia/apagados/list")).filter((x) => x.summary === name);
    assert.equal(l.length, 2);
    const wasDone = await c.call("cronologia/apagados/voltar", { ids: [l[1].id] });
    assert.deepEqual([wasDone.voltaram, wasDone.falhas], [1, []]);
    const [back, cad] = await waits(name, (x, y) => y.who === "Aurora", "de volta, na vez da Aurora");
    assert.deepEqual([back.done.by, cad.who], ["Davi", "Aurora"], "com a marca de hoje");
  });
  for (const cal of [HOME, FAMILY])
    it(`a que volta depois de feita, no ${cal}: a vez vai com o evento para o outro dia e volta com ele`, async () => {
      const name = cal === HOME ? "Regar o jardim" : "Trocar os panos";
      await creates(cal, name, { mais: "Volta: 2 dias\n" });
      const [r] = await waits(name, (x) => x.reveza, "a rotina");
      assert.equal(r.who, "Davi");
      await c.call("cronologia/check/set", { key: r.key, done: true, kind: "rotina", who: "Davi" });
      const [done, cad, ix] = await waits(name, (x, y) => x.done && y.next === day(2), "feita, e a próxima dois dias depois");
      assert.deepEqual([done.who, cad.who, ix.vezes[`${cal}|${cad.uid}`].vez], ["Davi", "Aurora", "Aurora"]);
      await c.call("cronologia/check/set", { key: done.key, done: false, kind: "rotina" });
      const [, back] = await waits(name, (x, y) => !x.done && y.next === day(0), "o Desfazer");
      assert.equal(back.who, "Davi");
      // o Amanhã: o mesmo turno, noutro dia
      await c.call("cronologia/event/tomorrow", { entity_id: cal, uid: back.uid });
      const am = await h.wait((x) => ofRecord(x, name) && ofRecord(x, name).next === day(1), "o Amanhã");
      assert.equal(ofRecord(am, name).who, "Davi");
    });
  it("o que não é uma ordem não reveza: uma pessoa só fica sem ninguém em especial", async () => {
    await creates(HOME, "Dobrar a roupa", { rrule: "FREQ=DAILY", reveza: ["Davi"] });
    const ix = await h.wait((x) => ofDay(x, "Dobrar a roupa"), "a rotina");
    assert.deepEqual([ofDay(ix, "Dobrar a roupa").who, ofDay(ix, "Dobrar a roupa").reveza], ["", undefined]);
  });
});
