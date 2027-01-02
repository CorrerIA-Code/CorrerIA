// Os cantos do Levar para o ResolvIA (integrations/mirror.js): qual vez da rotina a tarefa concluída fez, o nome que chega depois, a tarefa que já voltou, as
// cópias numa lista sem notas, e o cômodo que vai junto. Com uma lista de mentira e o relógio parado.
import { at, isoLocal, makeLog } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { Mirror } from "../rootfs/app/integrations/mirror.js";

const [CAL, LIST] = ["calendar.casa", "todo.casa"];
const [ALL, NO_NOTES] = [127, 63];
const NOW = at(2026, 12, 2, 14).getTime();
const MIN = 60000;
const DAY = 86400000;
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
afterEach(() => mock.timers.reset());

/** Uma rotina do dia todo, n dias depois de hoje, como o Home a dá. */
const routine = (uid, n, k = {}, { rrule = "FREQ=DAILY", h = null } = {}) => {
  const d = at(2026, 12, 2 + n, h || 0);
  const start = h == null ? isoLocal(d).slice(0, 10) : isoLocal(d);
  const raw = { uid, summary: uid, start, end: isoLocal(new Date(d.getTime() + (h == null ? DAY : 3600000))).slice(0, h == null ? 10 : 25), rrule };
  return { cal: CAL, raw, k: { kind: "rotina", points: 5, notes: "", ...k }, key: `${CAL}|${uid}|${start}`, start: d.getTime(), allDay: h == null };
};
const maint = (uid, more = {}) => ({ key: `${CAL}|${uid}|2026-12-07`, cal: CAL, uid, summary: uid, due: "2026-12-07", points: 30, notes: "", ...more });

function setup({ mirror = { maint_list: LIST, routine_list: LIST }, features = ALL, items = [], maints = [], occurrences = [], checks = {}, app = null, prefs = {}, points = {} } = {}) {
  const calls = [];
  const log = (name) => (...a) => void calls.push([name, ...a]);
  const store = { data: { app: { mirror, ...prefs }, mirror: {}, checks, parts: {} }, save() {}, pointsByKey: (k) => points[k] || null };
  const todos = { states: new Map([[LIST, { attributes: { supported_features: features } }]]), items: new Map([[LIST, items]]), app: () => app, refresh() {} };
  const sent = [];
  const home = { index: { maint: maints }, occurrences: () => occurrences, inIndex: () => true, paraResolvia: async (_, d) => void sent.push(["comodo", d]), check: log("check"), maintDone: async () => ({ moved: true }), reassign: log("reassign"), lateMaintPoints: log("late") };
  const ha = { send: async (m) => void sent.push([m.service, m.service_data]) };
  const m = new Mirror({ ha, store, todos, home, log: makeLog() });
  m.schedule = () => {};
  return { m, sent, calls, store, todos, home, recs: store.data.mirror };
}
const src = (uid, kind = "rotina") => `${kind}|${CAL}|${uid}`;
/** O que o espelho guarda de uma tarefa que já está na lista. */
const linked = (uid, occKey, more = {}) => ({ list: LIST, uid: `t-${uid}`, tag: "aaaaaaaa", type: "rotina", cal: CAL, evUid: uid, written: { summary: uid, occKey, points: 5 }, ...more });
const task = (uid, more = {}) => ({ uid: `t-${uid}`, summary: uid, status: "needs_action", ...more });

describe("o que vai para a lista", () => {
  it("a «Só uma vez» que caiu num feriado e pula feriados não vai; com os Feriados desligados, vai", () => {
    const o = [routine("Lixo", -33, { skipHolidays: true }, { rrule: null })]; // 30/10
    const holiday = [routine("Lixo", -30, { skipHolidays: true }, { rrule: null })]; // 02/11, Finados
    const goes = (occurrences, prefs) => setup({ occurrences, prefs }).m.desired().size;
    assert.deepEqual([goes(o), goes(holiday), goes(holiday, { feriados: false })], [1, 0, 1]);
  });
  it("a que volta depois de feita e espera um aparelho vai quando ele termina, mesmo num dia depois do dela", () => {
    const of = (espera) => setup({ occurrences: [routine("Roupa", -1, { after: { n: 2, unit: "dias" }, espera }, { rrule: null })] }).m.desired().size;
    assert.deepEqual([of(["2026-12-02"]), of(["2026-11-30"])], [1, 0]);
  });
  it("leva as notas, os cômodos e os equipamentos da rotina", () => {
    const d = setup({ occurrences: [routine("Limpar", 0, { notes: "Com pano", room: "Sala", rooms: ["Sala", "Quarto"], equip: "Aspirador", equips: ["Aspirador"] })] }).m.desired().get(src("Limpar"));
    assert.deepEqual([d.notes, d.room, d.rooms, d.equip, d.equips], ["Com pano", "Sala", ["Sala", "Quarto"], "Aspirador", ["Aspirador"]]);
  });
  it("quantas tarefas estão em cada lista escolhida", () => {
    const { m, recs } = setup({ mirror: { maint_list: "todo.reparos", routine_list: LIST } });
    Object.assign(recs, { a: linked("a"), b: linked("b"), c: linked("c", "", { type: "manutencao", list: "todo.reparos" }), velha: linked("d", "", { type: "manutencao" }) });
    assert.equal(m.status().count, 3);
  });
});

describe("o cômodo e o equipamento", () => {
  const links = async (app, more) => {
    const h = setup({ app });
    await h.m.shareLinks(LIST, { type: "manutencao", summary: "Ar", rooms: ["Sala", "Quarto"], equips: ["Ar"], ...more }, {});
    return h.sent.map(([, d]) => [d.comodo, d.equipamento]);
  };
  const rooms = { lista: [{ id: "r1", nome: "Sala" }, { id: "r2", nome: "Quarto" }] };
  const items = { lista: [{ id: "i0", nome: "Ar", comodo: "Banheiro" }, { id: "i2", nome: "Ar", comodo: "Quarto" }] };
  it("vão também quando o ResolvIA só tem os cômodos, ou só os equipamentos", async () => {
    assert.deepEqual(await links({ comodos: rooms }), [[["r1", "r2"], undefined]]);
    assert.deepEqual(await links({ equipamentos: items }), [[undefined, "i2"]]);
    assert.deepEqual(await links({}), []);
  });
  it("com dois do mesmo nome, vale o que está num dos cômodos dela", async () => {
    assert.deepEqual(await links({ comodos: rooms, equipamentos: items }), [[["r1", "r2"], "i2"]]);
  });
});

describe("a lista", () => {
  it("ainda sem ler, espera; que não existe mais, diz", async () => {
    const reading = setup({ maints: [maint("Filtro")] });
    reading.todos.items.delete(LIST);
    await reading.m.sync();
    assert.deepEqual([reading.sent, reading.m.problem], [[], null]);
    const gone = setup({ maints: [maint("Filtro")] });
    gone.todos.states.delete(LIST);
    await gone.m.sync();
    assert.deepEqual([gone.sent, gone.m.problem], [[], "A lista escolhida não existe mais no Home Assistant."]);
  });
  it("a concluída que já contou aqui só volta com a data nova: não conta outra vez", async () => {
    const key = `${CAL}|Louça|2026-12-02`;
    const h = setup({ occurrences: [routine("Louça", 1)], items: [task("Louça", { status: "completed", due: "2026-12-02" })], checks: { [key]: { by: "Ana" } } });
    h.recs[src("Louça")] = linked("Louça", key, { lastDone: { occKey: key, at: NOW, pointsKey: key } });
    await h.m.sync();
    assert.deepEqual([h.m.pending.size, h.sent[0][0], h.sent[0][1].status, h.sent[0][1].due_date], [0, "update_item", "needs_action", "2026-12-03"]);
  });
  it("a que volta depois de feita, com o evento ainda no dia de antes: a mesma conclusão não conta duas vezes", async () => {
    const o = routine("Regar", 0, { after: { n: 3, unit: "dias" } }, { rrule: null });
    const h = setup({ occurrences: [o], items: [task("Regar", { status: "completed", due: "2026-12-02" })], checks: { [o.key]: { by: "Ana" } } });
    h.recs[src("Regar")] = linked("Regar", o.key, { lastDone: { occKey: o.key, at: NOW, pointsKey: o.key } });
    await h.m.sync();
    const waiting = h.m.pending.size;
    for (const { timer } of h.m.pending.values()) clearTimeout(timer);
    assert.equal(waiting, 0);
  });
  it("o que muda só aqui (os pontos numa lista sem notas, a chave do evento) fica sabido, e o ResolvIA lê os pontos de agora", async () => {
    const same = async (recMore, oMore) => {
      const o = routine("Louça", 0, { points: 8 });
      const h = setup({ features: NO_NOTES, occurrences: [o], items: [task("Louça", { due: "2026-12-02" })] });
      h.recs[src("Louça")] = linked("Louça", o.key, { written: { summary: "Louça", occKey: o.key, points: 8, ...recMore } });
      await h.m.sync();
      const { written } = h.recs[src("Louça")];
      return [h.sent, written.points, written.occKey === o.key, h.m.published()[LIST]["t-Louça"].pontos];
    };
    assert.deepEqual(await same({ points: 5 }), [[], 8, true, 8]);
    assert.deepEqual(await same({ occKey: "de antes" }), [[], 8, true, 8]);
  });
  it("sem notas, as cópias de mesmo nome saem, também com outras tarefas na lista", async () => {
    const h = setup({ features: NO_NOTES, occurrences: [routine("Louça", 0), routine("Lixo", 0)], items: [task("Louça", { due: "2026-12-02" }), task("Lixo", { due: "2026-12-02" }), task("Louça", { uid: "copia", due: "2026-12-01" })] });
    for (const n of ["Louça", "Lixo"]) h.recs[src(n)] = linked(n, `${CAL}|${n}|2026-12-02`);
    await h.m.sync();
    assert.deepEqual(h.sent, [["remove_item", { item: ["copia"] }]]);
  });
});

describe("qual vez a conclusão fez", () => {
  const times = [routine("Louça", -1), routine("Louça", 0), routine("Louça", 1)];
  const r = linked("Louça", times[0].key);
  const done = (when, occurrences = times) => {
    const h = setup({ occurrences });
    if (when) h.m.hints.set(`${LIST}|t-Louça`, { who: "Ana", at: Date.now(), em: when.getTime() });
    return h.m.timeDone(r, { occKey: times[1].key });
  };
  it("a do dia em que foi feita, e a de logo depois da meia-noite ainda é a do dia de antes", () => {
    assert.equal(done(at(2026, 12, 1, 20)), times[0].key);
    assert.equal(done(at(2026, 12, 2, 0, 1)), times[0].key);
    assert.equal(done(at(2026, 12, 2, 9)), times[1].key);
    assert.equal(done(null), times[0].key);
  });
  it("outra rotina do mesmo calendário, mais tarde no mesmo dia, não entra na conta", () => {
    assert.equal(done(at(2026, 12, 2, 9), [...times, routine("Lixo", 0, {}, { h: 8 })]), times[1].key);
  });
});

describe("o que o ResolvIA diz depois", () => {
  const key = (uid) => `${CAL}|${uid}|2026-12-02`;
  const gone = (h, uid) => h.m.rememberExit(linked(uid, key(uid), { lastDone: { occKey: key(uid), at: Date.now(), pointsKey: key(uid), who: null } }));
  it("quem fez a que já saiu da lista ainda conta minutos depois, também com outra que saiu em seguida", async () => {
    const h = setup();
    gone(h, "Armário");
    mock.timers.setTime(NOW + MIN);
    gone(h, "Garagem");
    mock.timers.setTime(NOW + 5 * MIN);
    await h.m.onPoints("somar", LIST, "t-Armário", "Beto", Date.now());
    assert.deepEqual(h.calls.map((c) => [c[0], c[1], c[5]]), [["check", key("Armário"), "Beto"]]);
  });
  it("trocar ou desfazer o que o app não conhece não fica guardado como quem fez", async () => {
    const h = setup();
    await h.m.onPoints("trocar", LIST, "t-x", "Beto", NOW);
    assert.equal(h.m.hints.size, 0);
    await h.m.onPoints("desfazer", LIST, "t-x", "Beto", NOW);
    assert.equal(h.m.hints.size, 0);
    await h.m.onPoints("somar", LIST, "t-x", "Beto", NOW);
    assert.equal(h.m.hints.size, 1);
  });
  it("trocar quem fez só mexe nos pontos que existem", async () => {
    const of = async (points) => {
      const h = setup({ points });
      h.recs[src("Louça")] = linked("Louça", key("Louça"), { lastDone: { occKey: key("Louça"), at: NOW, pointsKey: key("Louça"), who: "Ana" } });
      await h.m.onPoints("trocar", LIST, "t-Louça", "Beto", NOW);
      return [h.calls.length, h.recs[src("Louça")].lastDone.who];
    };
    assert.deepEqual([await of({ [key("Louça")]: { points: 5 } }), await of({})], [[1, "Beto"], [0, "Ana"]]);
  });
});
