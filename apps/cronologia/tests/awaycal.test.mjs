// integrations/away-calendar.js: Modo férias nos calendários que avisam no celular (Google…): the days of the vacation out of each repeating routine (the
// series ends the day before and a new one starts on its first day after), what waits for its Feito to the day back, and everything back when the
// vacation ends early, is cancelled or moves.
import { at, ymd, isoLocal, makeLog } from "./helpers.mjs";
import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { createCalendars } from "../frontend/preview/fake-calendars.js";
import { dataFollows } from "../rootfs/app/data/series.js";
import { AwayCal, window, onDay, dayOf, pausable, waiting } from "../rootfs/app/integrations/away-calendar.js";

const G = "calendar.familia"; // Google: creates and deletes
const L = "calendar.casa_local"; // the Home Assistant's own
const NOW = at(2026, 11, 8, 6, 30); // Sunday
const ITINERARY = (extra = "") => `#rotina\nPontos: 10${extra}`;

/** A fake Home Assistant with the calendars of the fake model; tracked() reads them again on every call. */
function setup({ away = null, events = [], local = [] } = {}) {
  const model = createCalendars();
  for (const id of Object.keys(model.calendars)) delete model.calendars[id];
  model.calendars[G] = { name: "Família", platform: "google", features: 3, events: [] };
  model.calendars[L] = { name: "Casa", platform: "local_calendar", features: 7, events: [] };
  for (const e of events) model.create(G, e);
  for (const e of local) model.create(L, e);
  const sent = [];
  const ha = {
    async send(msg) {
      sent.push(msg);
      const ev = msg.event ? (({ dtstart, dtend, ...rest }) => ({ ...rest, start: dtstart, end: dtend }))(msg.event) : null;
      if (msg.type === "calendar/event/create") return model.create(msg.entity_id, ev);
      if (msg.type === "calendar/event/delete") return model.remove(msg.entity_id, msg);
      if (msg.type === "calendar/event/update") return model.update(msg.entity_id, { ...msg, event: ev });
      throw new Error(`unexpected ${msg.type}`);
    },
  };
  const store = { data: { app: { away }, away_cal: { splits: [], moved: [] } }, saved: 0, save() { this.saved++; } };
  const from = at(2026, 4, 1).getTime();
  const to = at(2028, 12, 31).getTime();
  const tracked = () => new Map(Object.keys(model.calendars).map((id) => [id, { events: model.occurrences(id, from, to) }]));
  const later = [];
  const ac = new AwayCal({ ha, store, tracked, features: (id) => model.calendars[id].features, platform: async (id) => model.calendars[id].platform, log: makeLog(), later: (fn) => later.push(fn), espera: async () => {} });
  const days = (summary, cal = G) => tracked().get(cal).events.filter((e) => e.summary === summary).map((e) => dayOf(e.start));
  const uids = (summary, cal = G) => [...new Set(tracked().get(cal).events.filter((e) => e.summary === summary).map((e) => e.uid))];
  const run = (now = NOW) => {
    ac.recent.clear(); // (a fake calendar answers at once)
    return ac.syncNow(now);
  };
  return { model, ac, store, sent, days, uids, run, later };
}
const daily = (summary, startDay, extra = {}) => ({ summary, start: startDay, end: ymd(new Date(new Date(`${startDay}T12:00:00`).getTime() + 86400000)), rrule: "FREQ=DAILY", description: ITINERARY(), ...extra });
const span = (from, to) => {
  const out = [];
  for (let d = new Date(`${from}T12:00:00`); ymd(d) <= to; d.setDate(d.getDate() + 1)) out.push(ymd(d));
  return out;
};
const between = (list, a, b) => list.filter((d) => d >= a && d <= b);

describe("awaycal: the pieces", () => {
  it("window: from where days are taken out (not before today) and the day back; none when the vacation is over", () => {
    assert.deepEqual(window({ from: "2026-11-01", to: "2026-11-11" }, "2026-11-08"), { from: "2026-11-01", cut: "2026-11-08", back: "2026-11-12" });
    assert.deepEqual(window({ from: "2026-11-20", to: "2026-11-22" }, "2026-11-08"), { from: "2026-11-20", cut: "2026-11-20", back: "2026-11-23" });
    assert.equal(window({ from: "2026-11-01", to: "2026-11-07" }, "2026-11-08"), null);
    assert.equal(window(null, "2026-11-08"), null);
  });
  it("onDay: the same time and length on another day; all-day stays all-day", () => {
    assert.deepEqual(onDay("2026-11-05", "2026-11-06", "2026-11-12"), { start: "2026-11-12", end: "2026-11-13" });
    assert.deepEqual(onDay(isoLocal(at(2026, 11, 5, 19)), isoLocal(at(2026, 11, 5, 19, 15)), "2026-11-12"), { start: isoLocal(at(2026, 11, 12, 19)), end: isoLocal(at(2026, 11, 12, 19, 15)) });
  });
  it("what can be paused: repeating routines and maintenance (not a number of times, not medicines); what waits for its Feito", () => {
    assert.equal(pausable({ rrule: "FREQ=DAILY", description: ITINERARY() }), true);
    assert.equal(pausable({ rrule: "FREQ=DAILY;COUNT=5", description: ITINERARY() }), false);
    assert.equal(pausable({ rrule: "FREQ=DAILY", description: "#remédio\nDose: 1" }), false);
    assert.equal(pausable({ rrule: "FREQ=DAILY", description: "Natação" }), false);
    assert.equal(waiting({ description: ITINERARY("\nVolta: 1 dia depois de feita") }), true);
    assert.equal(waiting({ description: "#manutenção\nA cada: 6 meses" }), true);
    assert.equal(waiting({ description: ITINERARY() }), false);
  });
});

describe("awaycal: going on vacation", () => {
  it("a daily routine on Google: none in the days away, the same every day from the day back; the local calendar untouched", async () => {
    const t = setup({ away: { from: "2026-11-08", to: "2026-11-11" }, events: [daily("Limpar banheiro pets", "2026-10-01")], local: [daily("Regar as plantas", "2026-10-01")] });
    assert.equal(await t.run(), true);
    const d = t.days("Limpar banheiro pets");
    assert.deepEqual(between(d, "2026-11-06", "2026-11-14"), ["2026-11-06", "2026-11-07", "2026-11-12", "2026-11-13", "2026-11-14"]);
    assert.equal(t.uids("Limpar banheiro pets").length, 2, "the old series (until the 7th) and the new one");
    assert.deepEqual(between(t.days("Regar as plantas", L), "2026-11-08", "2026-11-11"), span("2026-11-08", "2026-11-11"), "the local calendar doesn't alert: as it was");
    const s = t.store.data.away_cal.splits;
    assert.equal(s.length, 1);
    assert.deepEqual(s[0].starts, span("2026-11-08", "2026-11-11"));
    assert.equal(dayOf(s[0].next), "2026-11-12");
    assert.equal(t.store.saved, 1);
    // again: nothing more to do
    assert.equal(await t.run(), false);
    assert.equal(t.store.data.away_cal.splits.length, 1);
  });
  it("a weekly routine at a time: the next one after the day back, at its time; one that ended in the vacation is not made again", async () => {
    const start = at(2026, 10, 5, 19); // Mondays and Thursdays at 19:00
    const t = setup({
      away: { from: "2026-11-08", to: "2026-11-17" },
      events: [
        { summary: "Tirar o lixo", start: isoLocal(start), end: isoLocal(at(2026, 10, 5, 19, 15)), rrule: "FREQ=WEEKLY;BYDAY=MO,TH", description: ITINERARY() },
        { ...daily("Aguar a horta", "2026-11-01"), rrule: "FREQ=DAILY;UNTIL=20261110" },
      ],
    });
    await t.run();
    const garbage = t.model.occurrences(G, at(2026, 11, 1).getTime(), at(2026, 12, 1).getTime()).filter((e) => e.summary === "Tirar o lixo");
    assert.deepEqual(garbage.map((e) => dayOf(e.start)), ["2026-11-02", "2026-11-05", "2026-11-19", "2026-11-23", "2026-11-26", "2026-11-30"]);
    assert.ok(garbage.every((e) => e.start.includes("T19:00:00")), "at its time");
    assert.deepEqual(between(t.days("Aguar a horta"), "2026-11-01", "2026-11-30"), span("2026-11-01", "2026-11-07"));
    const s = t.store.data.away_cal.splits.find((x) => x.summary === "Aguar a horta");
    assert.equal(s.next, null, "nothing after the vacation");
  });
  it("a routine that comes back N days after done and a maintenance of one event due in the vacation go to the day back", async () => {
    const t = setup({
      away: { from: "2026-11-08", to: "2026-11-11" },
      events: [
        { summary: "Trocar a água do filtro", start: "2026-11-09", end: "2026-11-10", description: ITINERARY("\nVolta: 1 dia depois de feita") },
        { summary: "Limpar o ar-condicionado", start: "2026-11-10", end: "2026-11-11", description: "#manutenção\nA cada: 6 meses" },
        { summary: "Consulta", start: "2026-11-09", end: "2026-11-10" },
      ],
    });
    await t.run();
    assert.deepEqual(t.days("Trocar a água do filtro"), ["2026-11-12"]);
    assert.deepEqual(t.days("Limpar o ar-condicionado"), ["2026-11-12"]);
    assert.deepEqual(t.days("Consulta"), ["2026-11-09"], "a plain event stays");
    assert.deepEqual(t.store.data.away_cal.moved.map((m) => [m.summary, m.from]), [["Trocar a água do filtro", "2026-11-09"], ["Limpar o ar-condicionado", "2026-11-10"]]);
  });
  it("a vacation already going on: only from today on (the days before are past)", async () => {
    const t = setup({ away: { from: "2026-11-05", to: "2026-11-11" }, events: [daily("Lavar a louça", "2026-10-01")] });
    await t.run();
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-04", "2026-11-13"), ["2026-11-04", "2026-11-05", "2026-11-06", "2026-11-07", "2026-11-12", "2026-11-13"]);
  });
  it("a calendar that can't take events off (CalDAV) or of an unknown integration: untouched", async () => {
    const t = setup({ away: { from: "2026-11-08", to: "2026-11-11" }, events: [daily("Lavar a louça", "2026-10-01")] });
    t.model.calendars[G].features = 1;
    assert.equal(await t.run(), false);
    t.model.calendars[G].features = 3;
    t.model.calendars[G].platform = null;
    assert.equal(await t.run(), false);
    assert.equal(t.sent.length, 0);
  });
});

describe("awaycal: the vacation changes", () => {
  it("ended early (Encerrar): the series again from today, the moved one back to its day (or today)", async () => {
    const t = setup({
      away: { from: "2026-11-08", to: "2026-11-15" },
      events: [daily("Lavar a louça", "2026-10-01"), { summary: "Trocar a água do filtro", start: "2026-11-13", end: "2026-11-14", description: ITINERARY("\nVolta: 1 dia depois de feita") }],
    });
    await t.run();
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-08", "2026-11-17"), ["2026-11-16", "2026-11-17"]);
    // on the 10th, Encerrar
    t.store.data.app.away = null;
    await t.run(at(2026, 11, 10, 9));
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-06", "2026-11-17"), ["2026-11-06", "2026-11-07", ...span("2026-11-10", "2026-11-17")]);
    assert.equal(t.uids("Lavar a louça").length, 2, "the old one and the one from today (the one from the day back is gone)");
    assert.deepEqual(t.days("Trocar a água do filtro"), ["2026-11-13"], "back to its own day");
    assert.deepEqual(t.store.data.away_cal, { splits: [], moved: [] }, "nothing left to bring back");
  });
  it("cancelled before it starts: everything as it was", async () => {
    const t = setup({ away: { from: "2026-11-20", to: "2026-11-22" }, events: [daily("Lavar a louça", "2026-10-01")] });
    await t.run();
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-19", "2026-11-24"), ["2026-11-19", "2026-11-23", "2026-11-24"]);
    t.store.data.app.away = null;
    await t.run();
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-01", "2026-11-30"), span("2026-11-01", "2026-11-30"));
    assert.equal(t.store.data.away_cal.splits.length, 0);
  });
  it("made longer: the days added out too; shorter: the days given back come back", async () => {
    const t = setup({ away: { from: "2026-11-08", to: "2026-11-11" }, events: [daily("Lavar a louça", "2026-10-01")] });
    await t.run();
    t.store.data.app.away = { from: "2026-11-08", to: "2026-11-14" };
    await t.run();
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-07", "2026-11-16"), ["2026-11-07", "2026-11-15", "2026-11-16"]);
    assert.equal(t.store.data.away_cal.splits.length, 1, "one note for the routine");
    assert.deepEqual(t.store.data.away_cal.splits[0].starts, span("2026-11-08", "2026-11-14"));
    t.store.data.app.away = { from: "2026-11-08", to: "2026-11-09" };
    await t.run();
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-07", "2026-11-16"), ["2026-11-07", ...span("2026-11-10", "2026-11-16")]);
    // and when it is over, the note goes
    t.store.data.app.away = { from: "2026-11-08", to: "2026-11-09" };
    await t.run(at(2026, 11, 10, 8));
    assert.equal(t.store.data.away_cal.splits.length, 0);
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-07", "2026-11-16"), ["2026-11-07", ...span("2026-11-10", "2026-11-16")], "nothing changed at the end");
  });
  it("moved later: the days that are no longer of the vacation come back, then the new ones go out (on the next run)", async () => {
    const t = setup({ away: { from: "2026-11-10", to: "2026-11-12" }, events: [daily("Lavar a louça", "2026-10-01")] });
    await t.run();
    t.store.data.app.away = { from: "2026-11-12", to: "2026-11-14" };
    await t.run();
    assert.equal(t.later.length, 1, "another run in a moment");
    await t.run();
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-08", "2026-11-16"), ["2026-11-08", "2026-11-09", "2026-11-10", "2026-11-11", "2026-11-15", "2026-11-16"]);
  });
  it("a series taken off by hand in the calendar meanwhile: not brought back", async () => {
    const t = setup({ away: { from: "2026-11-08", to: "2026-11-11" }, events: [daily("Lavar a louça", "2026-10-01")] });
    await t.run();
    const fresh = t.uids("Lavar a louça").find((u) => t.days("Lavar a louça").length && t.model.calendars[G].events.find((e) => e.uid === u && !/UNTIL/.test(e.rrule)));
    t.model.remove(G, { uid: fresh });
    t.store.data.app.away = null;
    await t.run(at(2026, 11, 9, 8));
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-08", "2026-11-20"), [], "still gone");
    assert.equal(t.store.data.away_cal.splits.length, 0);
  });
});

describe("awaycal: one run at a time, and the next run by itself", () => {
  it("sync: a change while one runs waits for it; a failure only goes to the log; without later, the next run comes by the clock", async () => {
    const t = setup({ away: { from: "2026-11-10", to: "2026-11-12" }, events: [daily("Lavar a louça", "2026-10-01")] });
    const log = makeLog();
    const requests = [];
    // the AwayCal of the server: the clock of the Node (setTimeout) and no refresh of its own
    const ac = new AwayCal({ ha: { send: async (m) => (requests.push(m.type), t.ac.ha.send(m)) }, store: t.store, tracked: t.ac.tracked, features: t.ac.features, platform: t.ac.platform, log });
    const order = [];
    const syncNow = ac.syncNow.bind(ac);
    ac.syncNow = async (now) => {
      order.push(`começa ${order.length}`);
      ac.recent.clear();
      const r = await syncNow(now);
      order.push("acaba");
      return r;
    };
    await Promise.all([ac.sync(NOW), ac.sync(() => NOW)]);
    assert.deepEqual(order, ["começa 0", "acaba", "começa 2", "acaba"], "one after the other");
    assert.ok(requests.length > 0, "the vacation went to the calendar");
    // the vacation moved: the days back first, the new ones on the next run, 8 s later, by the clock
    mock.timers.enable({ apis: ["setTimeout"] });
    try {
      t.store.data.app.away = { from: "2026-11-12", to: "2026-11-14" };
      await ac.sync(NOW);
      const before = order.length;
      mock.timers.tick(7999);
      assert.equal(order.length, before);
      mock.timers.tick(1);
      await ac.running;
      assert.equal(order.length, before + 2, "the next run, by itself");
    } finally {
      mock.timers.reset();
    }
    ac.syncNow = async () => {
      throw new Error("o calendário não respondeu");
    };
    await ac.sync();
    assert.match(JSON.stringify(log.lines), /Férias nos calendários: o calendário não respondeu/);
  });

  it("falhas ao devolver série/compromisso movido e descarte de movido sumido há mais de 10 min", async () => {
    const t = setup({
      away: { from: "2026-11-08", to: "2026-11-11" },
      events: [
        daily("Limpar filtro", "2026-10-01"),
        { summary: "Revisar gás", start: "2026-11-09", end: "2026-11-10", description: "#manutenção\nA cada: 6 meses" },
      ],
    });
    await t.run();
    assert.equal(t.store.data.away_cal.splits.length, 1);
    assert.equal(t.store.data.away_cal.moved.length, 1);
    // encerra férias com falha na API para exercitar catch de devolução de split e moved
    t.store.data.app.away = null;
    const origSend = t.ac.ha.send.bind(t.ac.ha);
    t.ac.ha.send = async () => { throw new Error("sem rede"); };
    await t.run(at(2026, 11, 8, 9));
    // remove o compromisso movido manualmente e avança >10min para descartar o registro órfão
    t.ac.ha.send = origSend;
    t.model.calendars[G].events = t.model.calendars[G].events.filter((e) => e.summary !== "Revisar gás");
    t.store.data.away_cal.moved[0].at = new Date(at(2026, 11, 8, 9).getTime() - 20 * 60000).toISOString();
    await t.run(at(2026, 11, 8, 9, 15));
    assert.equal(t.store.data.away_cal.moved.length, 0);
  });

  it("refused by the calendar: the days don't go out (pausar), the series doesn't come back (pôr de volta), the Feito doesn't move (mudar): nothing is lost, and the next run tries again", async () => {
    const refusal = (t, kind) => {
      const orig = t.ac.ha.send.bind(t.ac.ha);
      t.ac.ha.send = async (m) => {
        if (m.type === kind) throw new Error("recusado");
        return orig(m);
      };
      return () => (t.ac.ha.send = orig);
    };
    const notices = (t) => t.ac.log.lines.filter(([n]) => n === "warn").map(([, m]) => m);
    const OUT = { from: "2026-11-08", to: "2026-11-11" };
    // the delete refused: the series of the day back is there already, and the one of before still has every day; the screen says it
    const a = setup({ away: OUT, events: [daily("Lavar a louça", "2026-10-01")] });
    const free = refusal(a, "calendar/event/delete");
    await a.run();
    assert.deepEqual(between(a.days("Lavar a louça"), "2026-11-10", "2026-11-13"), ["2026-11-10", "2026-11-11", "2026-11-12", "2026-11-12", "2026-11-13", "2026-11-13"]);
    assert.deepEqual(a.ac.sobras(NOW), [{ cal: G, nome: "Lavar a louça", sai: "2026-11-08", fica: "2026-11-12" }]);
    assert.match(notices(a).join("\n"), /não consegui pausar Lavar a louça: recusado/);
    free();
    await a.run();
    assert.deepEqual([between(a.days("Lavar a louça"), "2026-11-07", "2026-11-13"), a.ac.sobras(NOW)], [["2026-11-07", "2026-11-12", "2026-11-13"], []]);
    // the create refused: no day goes out before the series of the day back is there
    const b = setup({ away: OUT, events: [daily("Regar a horta", "2026-10-01")] });
    refusal(b, "calendar/event/create");
    assert.equal(await b.run(), true);
    const s = b.store.data.away_cal.splits[0];
    assert.deepEqual([s.next, s.starts], [null, []], "nothing went out, and no series after the vacation yet");
    assert.deepEqual(between(b.days("Regar a horta"), "2026-11-07", "2026-11-13"), span("2026-11-07", "2026-11-13"));
    assert.match(notices(b).join("\n"), /não consegui pôr Regar a horta de volta em 2026-11-12: recusado/);
    // Google can't update: the move creates on the day back and takes the old one out; the create refused, it stays
    const c = setup({ away: OUT, events: [{ summary: "Trocar o filtro", start: "2026-11-09", end: "2026-11-10", description: ITINERARY("\nVolta: 1 dia depois de feita") }] });
    refusal(c, "calendar/event/create");
    await c.run();
    assert.deepEqual([c.days("Trocar o filtro"), c.ac.sobras(NOW)], [["2026-11-09"], []]);
    assert.match(notices(c).join("\n"), /não consegui mudar Trocar o filtro: recusado/);
  });
});

describe("awaycal: o calendário que não deixa tirar o de antes (Google)", () => {
  const NAME = "Trocar o filtro";
  const FILTER = { summary: NAME, start: "2026-11-09", end: "2026-11-10", description: ITINERARY("\nVolta: 1 dia depois de feita") };
  const OUT = { from: "2026-11-08", to: "2026-11-11" };
  /** holds(uid, n): o apagar que falha; n conta os pedidos de apagar. */
  const refuse = (t, holds, code) => {
    const orig = t.ac.ha.send.bind(t.ac.ha);
    let n = 0;
    t.ac.ha.send = async (m) => {
      if (m.type === "calendar/event/delete" && holds(m.uid, ++n)) throw Object.assign(new Error("recusado"), code ? { code } : {});
      return orig(m);
    };
    return () => (t.ac.ha.send = orig);
  };
  const followed = (t) => {
    const list = [];
    t.ac.refeito = (_cal, uid) => list.push(uid);
    return list;
  };

  it("o de antes não sai: o novo fica, a tela diz, e tentar de novo não junta cópias", async () => {
    const t = setup({ away: OUT, events: [FILTER] });
    const [old] = t.uids(NAME);
    const sheets = followed(t);
    const free = refuse(t, (uid) => uid === old);
    await t.run();
    const was = t.uids(NAME);
    await t.run();
    assert.deepEqual([t.days(NAME), t.uids(NAME)], [["2026-11-09", "2026-11-12"], was], "os mesmos dois, sem criar e apagar em círculo");
    assert.deepEqual([t.ac.sobras(NOW), sheets], [[{ cal: G, nome: NAME, sai: "2026-11-09", fica: "2026-11-12" }], []], "e a folha continua com ele");
    free();
    await t.run();
    assert.deepEqual([t.days(NAME), sheets], [["2026-11-12"], [old]]);
  });

  it("o calendário recusa tudo: fica anotado e a tela sabe; não cria outro, e quando o calendário deixa sobra o certo", async () => {
    const t = setup({ away: OUT, events: [FILTER] });
    const [old] = t.uids(NAME);
    const free = refuse(t, () => true);
    for (let i = 0; i < 3; i++) await t.run();
    assert.deepEqual(t.days(NAME), ["2026-11-09", "2026-11-12"], "dois, e não mais um a cada vez");
    assert.deepEqual(t.ac.sobras(NOW), [{ cal: G, nome: NAME, sai: "2026-11-09", fica: "2026-11-12" }]);
    free();
    const sheets = followed(t);
    await t.run();
    assert.deepEqual([t.days(NAME), t.ac.sobras(NOW), sheets], [["2026-11-12"], [], [old]]);
    t.store.data.app.away = null;
    await t.run();
    assert.deepEqual([t.days(NAME), t.store.data.away_cal.moved], [["2026-11-09"], []], "e a volta é a de sempre");
  });

  it("as férias canceladas com os dois lá: o que se mandou apagar não conta mais, e fica um só, no dia dele", async () => {
    const t = setup({ away: OUT, events: [FILTER] });
    const [old] = t.uids(NAME);
    const free = refuse(t, () => true);
    await t.run();
    t.store.data.app.away = null;
    await t.run();
    assert.deepEqual(t.ac.sobras(NOW), [{ cal: G, nome: NAME, sai: "2026-11-12", fica: "2026-11-09" }]);
    free();
    await t.run();
    assert.deepEqual([t.days(NAME), t.uids(NAME).includes(old), t.store.data.away_cal.moved], [["2026-11-09"], false, []]);
  });

  it("a volta que não tira o do dia da volta: fica anotada, e não cria outro", async () => {
    const t = setup({ away: OUT, events: [FILTER] });
    await t.run();
    t.store.data.app.away = null;
    const free = refuse(t, () => true);
    await t.run();
    await t.run();
    assert.deepEqual(t.days(NAME), ["2026-11-09", "2026-11-12"]);
    assert.deepEqual(t.ac.sobras(NOW), [{ cal: G, nome: NAME, sai: "2026-11-12", fica: "2026-11-09" }]);
    free();
    await t.run();
    assert.deepEqual([t.days(NAME), t.store.data.away_cal.moved], [["2026-11-09"], []]);
  });

  it("sem resposta (pode ter ido), o novo não é desfeito; a pessoa tirou um à mão, e o outro fica", async () => {
    const t = setup({ away: OUT, events: [FILTER] });
    const [old] = t.uids(NAME);
    refuse(t, (uid) => uid === old, "timeout");
    await t.run();
    assert.deepEqual(t.days(NAME), ["2026-11-09", "2026-11-12"]);
    const events = t.model.calendars[G].events;
    t.model.calendars[G].events = events.filter((e) => e.uid !== old);
    await t.run();
    assert.deepEqual([t.days(NAME), t.ac.sobras(NOW), t.store.data.away_cal.moved.map((m) => m.pecas.filter((p) => !p.foi).length)], [["2026-11-12"], [], [1]]);
    const b = setup({ away: OUT, events: [FILTER] });
    const [first] = b.uids(NAME);
    const free = refuse(b, () => true);
    await b.run();
    b.model.calendars[G].events = b.model.calendars[G].events.filter((e) => e.uid === first);
    free();
    await b.run();
    assert.deepEqual([b.days(NAME), b.ac.sobras(NOW)], [["2026-11-09"], []], "tirou o novo: o de antes não é apagado");
  });
});

/** sem(t, type, happened, uid): o próximo pedido desse tipo (com esse uid, se dito) fica sem resposta, tendo dado certo ou não. */
const unanswered = (t, type, happened, uid = "") => {
  const orig = t.ac.ha.send;
  t.ac.ha.send = async (m) => {
    if (m.type !== `calendar/event/${type}` || (uid && m.uid !== uid)) return orig(m);
    t.ac.ha.send = orig;
    if (happened) await orig(m);
    throw Object.assign(new Error("sem resposta"), { code: "timeout" });
  };
};
/** O calendário recusa todo apagar, até o que isto devolve ser chamado. */
const locked = (t) => {
  const orig = t.ac.ha.send;
  t.ac.ha.send = async (m) => {
    if (m.type === "calendar/event/delete") throw new Error("recusado");
    return orig(m);
  };
  return () => (t.ac.ha.send = orig);
};
const sheets = (t) => {
  const list = [];
  t.ac.refeito = (_cal, uid, ev) => list.push([uid, ev.uid]);
  return list;
};
const LATER = at(2026, 11, 8, 7, 30);
const LATER_STILL = at(2026, 11, 8, 8, 30);
/** O uid do que o módulo pôs no calendário por último, na anotação. */
const newUid = (note) => (note.pecas.filter((p) => !p.sai && !p.corte).at(-1) || {}).uid || "";
const DATA = { checks: {}, parts: {}, sent: {}, score: { entries: [], log: [] } };

describe("awaycal: só sai do calendário o que o módulo pôs nele ou anotou", () => {
  const NAME = "Trocar o filtro";
  const FILTER = { summary: NAME, start: "2026-11-09", end: "2026-11-10", description: ITINERARY("\nVolta: 1 dia depois de feita") };
  const OUT = { from: "2026-11-08", to: "2026-11-11" };
  // o da pessoa, no dia da volta: um compromisso comum, ou uma rotina igual em tudo
  const HERS = [{ summary: NAME, start: "2026-11-12", end: "2026-11-13" }, { ...FILTER, start: "2026-11-12", end: "2026-11-13" }];
  const list = (t) => t.model.calendars[G].events;
  const put = (t, ev) => {
    t.model.create(G, ev);
    return list(t).at(-1).uid;
  };
  const note = (t) => t.store.data.away_cal.moved;
  const start = (events = [FILTER]) => {
    const t = setup({ away: OUT, events });
    return { ...t, t, old: list(t).find((e) => e.summary === NAME && dayOf(t.model.occurrences(G, 0, 9e12).find((o) => o.uid === e.uid).start) === "2026-11-09").uid };
  };

  for (const [i, hers] of HERS.entries())
    for (const first of [true, false])
      it(`um da pessoa com o mesmo nome no dia da volta (${i ? "igual em tudo" : "comum"}, ${first ? "antes" : "depois"} do módulo na lista): fica, com as férias canceladas ou terminadas`, async () => {
        for (const ended of [true, false])
          for (const two of [true, false]) {
            const { t, old } = start(first ? [hers, FILTER] : [FILTER]);
            const free = two ? locked(t) : () => {};
            await t.run();
            const his = first ? t.uids(NAME).find((u) => u !== old && u !== newUid(note(t)[0])) : put(t, hers);
            const ours = newUid(note(t)[0]);
            if (!ended) t.store.data.app.away = null;
            const now = ended ? at(2026, 11, 12, 9) : LATER;
            await t.run(now);
            if (two) assert.deepEqual(t.ac.sobras(now), [{ cal: G, nome: NAME, ...(ended ? { sai: "2026-11-09", fica: "2026-11-12" } : { sai: "2026-11-12", fica: "2026-11-09" }) }]);
            free();
            await t.run(now);
            const left = t.uids(NAME);
            assert.ok(left.includes(his), "o da pessoa não sai");
            assert.equal(left.length, 2, "e o do módulo é um só");
            assert.deepEqual(t.days(NAME), ended ? ["2026-11-12", "2026-11-12"] : ["2026-11-09", "2026-11-12"]);
            assert.equal(left.includes(ours), ended);
            assert.deepEqual([note(t), t.ac.sobras(now)], [[], []]);
          }
      });

  it("a pessoa apagou um dos dois à mão: o outro e o dela ficam", async () => {
    for (const gone of ["old", "new"])
      for (const ended of [true, false]) {
        const { t, old } = start();
        const free = locked(t);
        await t.run();
        const his = put(t, HERS[1]);
        const ours = newUid(note(t)[0]);
        t.model.remove(G, { uid: gone === "old" ? old : ours });
        free();
        const followed = sheets(t);
        if (!ended) t.store.data.app.away = null;
        const now = ended ? at(2026, 11, 12, 9) : LATER;
        await t.run(now);
        await t.run(now);
        const left = t.uids(NAME);
        assert.ok(left.includes(his), "o da pessoa não sai");
        if (gone === "new") assert.deepEqual([left.sort(), t.days(NAME)], [[old, his].sort(), ["2026-11-09", "2026-11-12"]]);
        else assert.deepEqual([followed[0], t.days(NAME)], [[old, ours], [ended ? "2026-11-12" : "2026-11-09", "2026-11-12"]], "a folha vai para o que ficou, e ele para o dia certo");
        assert.deepEqual(note(t), []);
      }
  });

  it("as férias terminaram com os dois lá: sai o de dentro das férias, mesmo dias depois e com outras férias marcadas", async () => {
    const { t, old } = start();
    const free = locked(t);
    await t.run();
    const ours = newUid(note(t)[0]);
    for (const day of [12, 13, 15]) {
      await t.run(at(2026, 11, day, 9));
      assert.deepEqual(t.ac.sobras(at(2026, 11, day, 9)), [{ cal: G, nome: NAME, sai: "2026-11-09", fica: "2026-11-12" }]);
    }
    t.store.data.app.away = { from: "2026-11-25", to: "2026-11-28" };
    await t.run(at(2026, 11, 15, 9));
    free();
    const followed = sheets(t);
    await t.run(at(2026, 11, 15, 10));
    assert.deepEqual([t.uids(NAME), t.days(NAME), followed, note(t)], [[ours], ["2026-11-12"], [[old, ours]], []]);
  });

  it("canceladas com os dois lá: o dia certo é o do cancelamento, e não corre atrás de hoje", async () => {
    const { t, old } = start();
    const free = locked(t);
    await t.run();
    t.store.data.app.away = null;
    for (const day of [10, 12, 14]) {
      await t.run(at(2026, 11, day, 9));
      assert.deepEqual(t.ac.sobras(at(2026, 11, day, 9)), [{ cal: G, nome: NAME, sai: "2026-11-09", fica: "2026-11-10" }]);
    }
    free();
    await t.run(at(2026, 11, 14, 10));
    assert.deepEqual([t.days(NAME), t.uids(NAME).includes(old), note(t)], [["2026-11-10"], false, []]);
  });

  it("o fim das férias mudou com o calendário recusando: dois, e nunca três; quando ele deixa, um só no dia novo da volta", async () => {
    for (const [to, back] of [["2026-11-14", "2026-11-15"], ["2026-11-09", "2026-11-10"]]) {
      const { t } = start();
      const free = locked(t);
      await t.run();
      t.store.data.app.away = { from: OUT.from, to };
      for (let i = 0; i < 3; i++) await t.run(LATER);
      assert.deepEqual(t.days(NAME), ["2026-11-09", "2026-11-12"]);
      assert.deepEqual(t.ac.sobras(LATER), [{ cal: G, nome: NAME, sai: "2026-11-09", fica: back }]);
      free();
      await t.run(LATER);
      assert.deepEqual([t.days(NAME), note(t).length, t.ac.sobras(LATER)], [[back], 1, []]);
      t.store.data.app.away = null;
      await t.run(LATER);
      assert.deepEqual([t.days(NAME), note(t)], [["2026-11-09"], []], "e a volta é a de sempre");
    }
  });

  it("o criar ficou sem resposta: se entrou, não cria outro; se não entrou, tenta de novo mais tarde", async () => {
    // entrou, e o calendário mostra na hora
    const a = start();
    const followed = sheets(a.t);
    unanswered(a.t, "create", true);
    await a.run();
    assert.deepEqual([a.days(NAME), followed[0][0]], [["2026-11-12"], a.old]);
    // entrou, mas só aparece depois: nada sai nem se cria até lá
    const b = start();
    const read = b.ac.ler;
    unanswered(b.t, "create", true);
    b.ac.ler = async (cal, days) => (await read(cal, days)).filter((e) => dayOf(e.start) !== "2026-11-12");
    await b.run();
    await b.run();
    assert.deepEqual(b.days(NAME), ["2026-11-09", "2026-11-12"]);
    b.ac.ler = read;
    await b.run();
    assert.deepEqual([b.days(NAME), b.ac.sobras(NOW)], [["2026-11-12"], []]);
    // não entrou: espera, e depois tenta de novo
    const c = start();
    unanswered(c.t, "create", false);
    await c.run();
    await c.run();
    assert.deepEqual(c.days(NAME), ["2026-11-09"]);
    assert.equal(c.sent.length, 0, "pode estar a caminho: não pede outro");
    await c.run(LATER);
    assert.deepEqual(c.days(NAME), ["2026-11-12"]);
    c.store.data.app.away = null;
    await c.run(LATER);
    assert.deepEqual([c.days(NAME), c.ac.sobras(LATER)], [["2026-11-09"], []]);
    await c.run(LATER_STILL);
    assert.deepEqual([c.days(NAME), note(c)], [["2026-11-09"], []], "a anotação só fecha quando o primeiro pedido não pode mais aparecer");
    // não entrou, e as férias foram canceladas enquanto isso: ele nunca saiu do dia dele
    const d = start();
    unanswered(d.t, "create", false);
    await d.run();
    d.store.data.app.away = null;
    await d.run(LATER);
    assert.deepEqual([d.uids(NAME), d.days(NAME), note(d)], [[d.old], ["2026-11-09"], []]);
    // o calendário não deixa ler: nada se sabe, e nada se faz
    const e = start();
    unanswered(e.t, "create", true);
    let reads = 0;
    const orig = e.ac.ler;
    e.ac.ler = async (...x) => {
      if (reads++) throw new Error("fora do ar");
      return orig(...x);
    };
    await e.run();
    await e.run(LATER);
    assert.deepEqual(e.days(NAME), ["2026-11-09", "2026-11-12"]);
    e.ac.ler = orig;
    await e.run(LATER);
    assert.deepEqual(e.days(NAME), ["2026-11-12"]);
  });

  it("o apagar ficou sem resposta: se saiu, a folha vai com o novo; se não saiu, sai depois", async () => {
    for (const happened of [true, false]) {
      const { t, old } = start();
      const followed = sheets(t);
      unanswered(t, "delete", happened);
      await t.run();
      const ours = newUid(note(t)[0]);
      assert.deepEqual(t.days(NAME), happened ? ["2026-11-12"] : ["2026-11-09", "2026-11-12"]);
      await t.run();
      assert.deepEqual([t.uids(NAME), followed, note(t)[0].pecas.filter((p) => !p.foi).length], [[ours], [[old, ours]], 1]);
    }
    // recusou: o novo não é desfeito, e nenhum outro é criado
    for (const happened of [true, false]) {
      const { t, old } = start();
      const orig = t.ac.ha.send;
      t.ac.ha.send = async (m) => {
        if (m.type !== "calendar/event/delete") return orig(m);
        if (m.uid === old) throw new Error("recusado");
        if (happened) await orig(m);
        throw Object.assign(new Error("sem resposta"), { code: "timeout" });
      };
      await t.run();
      assert.deepEqual(t.days(NAME), ["2026-11-09", "2026-11-12"]);
      t.ac.ha.send = orig;
      await t.run();
      assert.deepEqual([t.days(NAME), t.ac.sobras(NOW)], [["2026-11-12"], []]);
      t.store.data.app.away = null;
      await t.run();
      assert.deepEqual([t.days(NAME), note(t)], [["2026-11-09"], []]);
    }
  });

  it("o apagar sem resposta com as férias canceladas: fica um, no dia dele, e nada se perde", async () => {
    for (const happened of [true, false]) {
      const { t, old } = start();
      const free = locked(t);
      await t.run();
      free();
      t.store.data.app.away = null;
      unanswered(t, "delete", happened);
      await t.run();
      await t.run();
      assert.deepEqual([t.days(NAME), t.uids(NAME).includes(old), note(t)], [["2026-11-09"], false, []]);
    }
  });

  it("os dados da versão de antes, sem uid nenhum: o único que há volta para o dia dele; com mais de um, nada se mexe e a tela diz", async () => {
    const before = (t) => t.store.data.away_cal.moved.push({ cal: G, summary: NAME, from: "2026-11-09", to: "2026-11-12", at: "2026-11-07T12:00:00.000Z" });
    const only = setup({ events: [{ ...FILTER, start: "2026-11-12", end: "2026-11-13" }, HERS[0]] });
    before(only);
    await only.run();
    assert.deepEqual([only.days(NAME), note(only)], [["2026-11-09", "2026-11-12"], []], "(o comum não é rotina: não pode ser ele)");
    for (const away of [null, OUT]) {
      const t = setup({ away, events: [HERS[1], HERS[1]] });
      before(t);
      const uids = t.uids(NAME);
      for (let i = 0; i < 2; i++) await t.run();
      t.store.data.app.away = null;
      await t.run();
      assert.deepEqual([t.uids(NAME), t.days(NAME), t.sent.length], [uids, ["2026-11-12", "2026-11-12"], 0]);
      assert.deepEqual(t.ac.sobras(NOW), [{ cal: G, nome: NAME, sai: "2026-11-12", fica: "2026-11-09", duvida: "um" }]);
      t.model.remove(G, { uid: uids[0] });
      await t.run();
      assert.deepEqual([t.uids(NAME), t.ac.sobras(NOW), note(t)], [[uids[1]], [], []], "a pessoa resolveu: o que ficou é dela");
    }
    // de férias, um dos dois saiu à mão: não se sabe qual, e o que ficou não muda de dia
    const u = setup({ away: OUT, events: [HERS[1], HERS[1]] });
    before(u);
    await u.run();
    u.model.remove(G, { uid: u.uids(NAME)[0] });
    await u.run();
    u.store.data.app.away = null;
    await u.run();
    assert.deepEqual([u.days(NAME), u.sent.length, u.ac.sobras(NOW).length], [["2026-11-12"], 0, 1]);
    await u.run(at(2026, 11, 13, 9));
    assert.deepEqual(note(u), [], "o dia passou");
  });

  it("apareceram dois iguais no dia da volta, e o de antes não saiu: canceladas as férias, nada sai, e a tela diz os dois dias", async () => {
    const { t, old } = start();
    const orig = t.ac.ha.send;
    t.ac.ha.send = async (m) => {
      if (m.type === "calendar/event/delete") throw new Error("recusado");
      put(t, HERS[1]); // a pessoa criou um igual no mesmo instante
      return orig(m);
    };
    await t.run();
    assert.deepEqual([t.days(NAME), t.ac.sobras(NOW)], [["2026-11-09", "2026-11-12", "2026-11-12"], [{ cal: G, nome: NAME, sai: "2026-11-09", fica: "2026-11-12" }]]);
    t.ac.ha.send = orig;
    t.store.data.app.away = null;
    const [uids, asked] = [t.uids(NAME), t.sent.length];
    for (let i = 0; i < 2; i++) await t.run();
    assert.deepEqual([t.uids(NAME), t.sent.length], [uids, asked]);
    assert.deepEqual(t.ac.sobras(NOW), [{ cal: G, nome: NAME, sai: "2026-11-12", fica: "2026-11-09", duvida: "dois" }]);
    t.model.remove(G, { uid: uids.at(-1) });
    await t.run();
    assert.deepEqual([t.uids(NAME), t.ac.sobras(NOW), t.sent.length, note(t)], [[old, uids[1]], [], asked, []], "a pessoa resolveu");
  });

  it("a pessoa mudou um dos dois à mão: nenhum sai, e a tela diz", async () => {
    const { t, old } = start();
    const free = locked(t);
    await t.run();
    free();
    const his = list(t).find((e) => e.uid === old);
    his.description += "\nComprar antes";
    await t.run();
    assert.deepEqual(t.days(NAME), ["2026-11-09", "2026-11-12"]);
    assert.deepEqual(t.ac.sobras(NOW), [{ cal: G, nome: NAME, sai: "2026-11-09", fica: "2026-11-12", duvida: "dois" }]);
    his.summary = "Comprar o filtro";
    t.store.data.app.away = null;
    await t.run();
    assert.deepEqual([t.days("Comprar o filtro"), t.days(NAME), note(t)], [["2026-11-09"], ["2026-11-12"], []], "virou outro: é dela");
  });

  it("o calendário demora a mostrar o que entrou, ou mostra dois: o uid vem depois, e na dúvida nada sai", async () => {
    const slow = start();
    const read = slow.ac.ler;
    slow.ac.ler = async (cal, days) => (await read(cal, days)).filter((e) => dayOf(e.start) !== "2026-11-12");
    await slow.run();
    assert.deepEqual([slow.days(NAME), slow.sent.length], [["2026-11-09", "2026-11-12"], 1], "sem ver o novo, o de antes não sai");
    await slow.run();
    assert.equal(slow.sent.length, 1, "e não pede outro");
    slow.ac.ler = read;
    await slow.run();
    assert.deepEqual([slow.days(NAME), newUid(note(slow)[0])], [["2026-11-12"], slow.uids(NAME)[0]]);
    slow.store.data.app.away = null;
    await slow.run();
    assert.deepEqual(slow.days(NAME), ["2026-11-09"]);
    // a pessoa criou um igual no mesmo instante
    const two = start();
    const orig = two.ac.ha.send;
    two.ac.ha.send = async (m) => {
      if (m.type === "calendar/event/create") put(two, HERS[1]);
      return orig(m);
    };
    await two.run();
    two.ac.ha.send = orig;
    two.store.data.app.away = null;
    await two.run();
    assert.deepEqual([two.days(NAME), two.ac.sobras(NOW)], [["2026-11-12", "2026-11-12"], [{ cal: G, nome: NAME, sai: "2026-11-12", fica: "2026-11-09", duvida: "um" }]]);
  });

  it("o criar sem resposta não entrou, e a pessoa pôs o dela no mesmo dia: não é tomado pelo do módulo", async () => {
    const t = start();
    unanswered(t, "create", false);
    await t.run();
    const his = put(t, { ...HERS[1], description: `${FILTER.description}\nDa casa da praia` });
    await t.run();
    assert.deepEqual([t.uids(NAME), t.sent.length], [[t.old, his], 0], "o que se pediu ainda pode aparecer");
    for (let i = 0; i < 2; i++) await t.run(LATER);
    assert.deepEqual([t.days(NAME), t.uids(NAME).includes(t.old), t.uids(NAME).includes(his)], [["2026-11-12", "2026-11-12"], false, true], "não veio: pede outro, e o dela fica");
    t.store.data.app.away = null;
    await t.run(LATER);
    assert.deepEqual([t.days(NAME), t.uids(NAME).includes(his), t.ac.sobras(LATER)], [["2026-11-09", "2026-11-12"], true, []]);
  });

  it("dois iguais, e o criar de um ficou sem resposta: o outro espera, e cada um acaba no dia da volta", async () => {
    const t = setup({ away: OUT, events: [FILTER, { ...FILTER, start: "2026-11-10", end: "2026-11-11" }] });
    unanswered(t, "create", false);
    await t.run();
    assert.deepEqual([t.days(NAME), t.sent.length], [["2026-11-09", "2026-11-10"], 0]);
    await t.run(LATER);
    await t.run(LATER);
    assert.deepEqual(t.days(NAME), ["2026-11-12", "2026-11-12"]);
    t.store.data.app.away = null;
    await t.run(LATER);
    assert.deepEqual(t.days(NAME), ["2026-11-09", "2026-11-10"]);
    await t.run(LATER_STILL);
    assert.deepEqual([t.days(NAME), note(t)], [["2026-11-09", "2026-11-10"], []]);
  });

  it("o compromisso mudou de uid pelo app: a anotação segue o de agora", async () => {
    const { t } = start();
    await t.run();
    const was = newUid(note(t)[0]);
    const para = put(t, { ...HERS[1], description: `${FILTER.description}\nNa gaveta` });
    t.model.remove(G, { uid: was });
    dataFollows({ ...DATA, away_cal: t.store.data.away_cal }, new Map([[`${G}|${was}`, { para: `${G}|${para}`, vezes: new Map() }]]));
    t.store.data.app.away = null;
    await t.run();
    assert.deepEqual([t.days(NAME), note(t)], [["2026-11-09"], []]);
  });
});

describe("awaycal: as séries, pela mesma regra", () => {
  const NAME = "Lavar a louça";
  const OUT = { from: "2026-11-08", to: "2026-11-11" };
  const notes = (t) => t.store.data.away_cal.splits;
  const from = (t, a = "2026-11-07", b = "2026-11-14") => between(t.days(NAME), a, b);
  const ALL = span("2026-11-07", "2026-11-14");
  const WITHOUT = ["2026-11-07", "2026-11-12", "2026-11-13", "2026-11-14"];
  const going = (events = [daily(NAME, "2026-10-01")], away = OUT) => setup({ away, events });
  const hers = { ...daily(NAME, "2026-11-12"), location: "Casa da praia" };

  it("outra série com o mesmo nome, que começa no dia da volta: fica como estava quando as férias são canceladas", async () => {
    for (const first of [true, false]) {
      const t = going(first ? [hers, daily(NAME, "2026-10-01")] : undefined);
      await t.run();
      if (!first) t.model.create(G, hers);
      t.store.data.app.away = null;
      await t.run(at(2026, 11, 9, 9));
      const beach = t.ac.events(G).filter((e) => e.location);
      assert.deepEqual(between(beach.map((e) => dayOf(e.start)), "2026-11-07", "2026-11-14"), ["2026-11-12", "2026-11-13", "2026-11-14"], "a da pessoa não sai");
      assert.deepEqual(between(t.ac.events(G).filter((e) => e.summary === NAME && !e.location).map((e) => dayOf(e.start)), "2026-11-07", "2026-11-14"), ["2026-11-07", ...span("2026-11-09", "2026-11-14")]);
      assert.deepEqual(notes(t), []);
    }
  });

  it("duas rotinas com o mesmo nome, uma de cada pessoa: cada uma volta como era", async () => {
    const of = (who) => daily(NAME, "2026-10-01", { description: ITINERARY(`\nQuem faz: ${who}`) });
    const t = going([of("Ana"), of("Beto")]);
    await t.run();
    assert.deepEqual(from(t), WITHOUT.flatMap((d) => [d, d]));
    t.store.data.app.away = null;
    await t.run();
    for (const who of ["Ana", "Beto"]) assert.deepEqual(between(t.ac.events(G).filter((e) => e.description.includes(who)).map((e) => dayOf(e.start)), "2026-11-07", "2026-11-14"), ALL);
  });

  it("os dados da versão de antes, sem o uid da série nova: a única volta; com duas iguais, nada se mexe e a tela diz", async () => {
    const before = (t) => notes(t).push({ cal: G, uid: "a-de-antes", summary: NAME, description: ITINERARY(), location: "", rrule: "FREQ=DAILY", starts: span("2026-11-08", "2026-11-11"), end0: "2026-11-09", next: "2026-11-12", at: "2026-11-07T12:00:00.000Z" });
    const only = going([daily(NAME, "2026-11-12")], null);
    before(only);
    await only.run();
    assert.deepEqual([from(only), notes(only)], [span("2026-11-08", "2026-11-14"), []]);
    const two = going([daily(NAME, "2026-11-12"), daily(NAME, "2026-11-12")], null);
    before(two);
    await two.run();
    await two.run();
    assert.deepEqual([from(two).length, two.sent.length], [6, 0]);
    assert.deepEqual(two.ac.sobras(NOW), [{ cal: G, nome: NAME, sai: "2026-11-12", fica: "2026-11-08", duvida: "um" }]);
    two.model.remove(G, { uid: two.uids(NAME)[0] });
    await two.run();
    assert.deepEqual([from(two).length, two.ac.sobras(NOW), notes(two)], [3, [], []], "a pessoa resolveu");
  });

  const TWICE = [...span("2026-11-07", "2026-11-11"), "2026-11-12", "2026-11-12", "2026-11-13", "2026-11-13", "2026-11-14", "2026-11-14"];

  it("sem resposta ao tirar os dias: a série de depois das férias já está lá; se não saíram, tira mais tarde", async () => {
    for (const happened of [true, false]) {
      const t = going();
      unanswered(t, "delete", happened);
      await t.run();
      await t.ac.syncNow(NOW);
      assert.deepEqual(from(t), happened ? WITHOUT : TWICE, "se não saíram, podem estar saindo: não pede de novo");
      await t.run(LATER);
      assert.deepEqual([from(t), t.uids(NAME).length, notes(t).length], [WITHOUT, 2, 1]);
      t.store.data.app.away = null;
      await t.run(LATER);
      assert.deepEqual([from(t), notes(t)], [ALL, []]);
    }
  });

  it("sem resposta ao pôr a série de volta: não ficam duas, nem nenhuma", async () => {
    for (const happened of [true, false]) {
      const t = going();
      const read = t.ac.ler;
      const followed = sheets(t);
      unanswered(t, "create", happened);
      t.ac.ler = async (cal, days) => (await read(cal, days)).filter((e) => dayOf(e.start) < "2026-11-12");
      await t.run();
      assert.deepEqual(from(t), happened ? TWICE : ALL, "nenhum dia sai antes de ver a de depois das férias");
      t.ac.ler = read;
      await t.run();
      assert.deepEqual(from(t), happened ? WITHOUT : ALL);
      await t.run(LATER);
      assert.deepEqual([from(t), followed.length, notes(t).length], [WITHOUT, 1, 1]);
      t.store.data.app.away = null;
      unanswered(t, "create", happened);
      await t.run(LATER);
      await t.run(LATER_STILL);
      assert.deepEqual([from(t), t.uids(NAME).length], [ALL, 2]);
      await t.run(at(2026, 11, 8, 9, 30));
      assert.deepEqual([from(t), notes(t)], [ALL, []]);
    }
  });

  it("o calendário recusou a série por dias, e as férias mudaram no meio: nenhum dia sai antes de ela estar lá, e nenhum se perde", async () => {
    const refused = (away) => {
      const t = going(undefined, away);
      const orig = t.ac.ha.send;
      t.ac.ha.send = async (m) => {
        if (m.type === "calendar/event/create") throw new Error("recusado");
        return orig(m);
      };
      return { t, free: () => (t.ac.ha.send = orig) };
    };
    const { t, free } = refused({ from: "2026-11-08", to: "2026-11-09" });
    await t.run();
    t.store.data.app.away = { from: "2026-11-08", to: "2026-11-12" };
    await t.run(LATER);
    assert.deepEqual(from(t), ALL);
    free();
    await t.run(at(2026, 11, 8, 8));
    assert.deepEqual(from(t), ["2026-11-07", "2026-11-13", "2026-11-14"]);
    t.store.data.app.away = null;
    await t.run(at(2026, 11, 10, 9));
    assert.deepEqual(from(t), ["2026-11-07", ...span("2026-11-10", "2026-11-14")]);
    // recusou até depois de as férias acabarem: a rotina nunca saiu do lugar
    const u = refused({ from: "2026-11-08", to: "2026-11-09" });
    await u.t.run();
    await u.t.run(at(2026, 11, 13, 9));
    u.free();
    await u.t.run(at(2026, 11, 13, 10));
    assert.deepEqual([from(u.t), u.t.uids(NAME).length, notes(u.t)], [ALL, 1, []]);
  });

  it("férias canceladas, e o tirar a do dia da volta ficou sem resposta: a rotina volta inteira, uma vez só", async () => {
    for (const happened of [true, false]) {
      const t = going();
      await t.run();
      t.store.data.app.away = null;
      unanswered(t, "delete", happened);
      await t.run();
      await t.run(LATER);
      assert.deepEqual([from(t), t.uids(NAME).length, notes(t)], [ALL, 2, []]);
    }
  });

  it("a série do dia da volta que a pessoa mudou à mão volta com a mudança", async () => {
    const t = going();
    await t.run();
    const ours = t.model.calendars[G].events.find((e) => e.uid === newUid(notes(t)[0]));
    ours.description = ITINERARY("\nQuem faz: Ana");
    t.store.data.app.away = null;
    await t.run();
    assert.deepEqual(from(t), ALL);
    assert.deepEqual([...new Set(t.ac.events(G).filter((e) => dayOf(e.start) >= "2026-11-08").map((e) => e.description))], [ITINERARY("\nQuem faz: Ana")]);
  });
});

describe("awaycal: o que muda por fora no meio das férias", () => {
  const HERS = { summary: "Consulta", start: "2026-11-20", end: "2026-11-21" };
  const NAME = "Trocar o filtro";
  const FILTER = { summary: NAME, start: "2026-11-09", end: "2026-11-10", description: ITINERARY("\nVolta: 1 dia depois de feita") };
  const OUT = { from: "2026-11-08", to: "2026-11-11" };
  const note = (t) => t.store.data.away_cal.moved;
  const event = (t, uid) => t.model.calendars[G].events.find((e) => e.uid === uid);
  const every30 = async (t, times, from = NOW) => {
    for (let i = 0; i < times; i++) await t.ac.syncNow(new Date(from.getTime() + i * 30 * 60000));
  };

  it("o calendário que muda o texto do que entra: reconhece o novo, e não cria sem parar", async () => {
    for (const [change, known] of [[(d) => `${d.replace(/\n/g, "\r\n\r\n")}\r\n`, true], [(d) => d.toLowerCase(), false]]) {
      const t = setup({ away: OUT, events: [FILTER] });
      const orig = t.ac.ha.send;
      t.ac.ha.send = (m) => orig(m.event ? { ...m, event: { ...m.event, description: change(m.event.description) } } : m);
      await every30(t, 1);
      assert.deepEqual(t.days(NAME), known ? ["2026-11-12"] : ["2026-11-09", "2026-11-12"]);
      await every30(t, 8);
      assert.deepEqual([t.days(NAME), t.sent.length], [["2026-11-12"], 2], "um criar e um apagar");
    }
    // o que volta não se reconhece de jeito nenhum: para de pedir, e o de antes não sai
    const t = setup({ away: OUT, events: [FILTER] });
    const orig = t.ac.ha.send;
    t.ac.ha.send = (m) => orig({ ...m, event: { ...m.event, description: "" } });
    await every30(t, 48);
    assert.deepEqual([t.sent.length, t.days(NAME)], [2, ["2026-11-09", "2026-11-12", "2026-11-12"]]);
  });

  it("feita, ou mudada de dia à mão, durante as férias: o dia novo passa a ser o dela", async () => {
    const t = setup({ away: OUT, events: [FILTER] });
    await t.run();
    const move = (day) => Object.assign(event(t, newUid(note(t)[0])), { start: at(2026, 11, day).getTime(), end: at(2026, 11, day + 1).getTime() });
    move(20);
    await t.run(LATER);
    assert.deepEqual([t.days(NAME), note(t)], [["2026-11-20"], []], "depois das férias: fica");
    t.store.data.app.away = { from: "2026-11-19", to: "2026-11-21" };
    await t.run(LATER);
    move(19);
    await t.run(LATER);
    assert.deepEqual([t.days(NAME), note(t).length], [["2026-11-22"], 1], "dentro delas: vai para a volta");
    t.store.data.app.away = null;
    await t.run(LATER);
    assert.deepEqual([t.days(NAME), note(t)], [["2026-11-19"], []]);
  });

  it("o calendário que deixa mudar: o mesmo compromisso, sem criar nem apagar, mesmo sem resposta", async () => {
    for (const happened of [true, false]) {
      const t = setup({ away: OUT, events: [FILTER] });
      t.model.calendars[G].features = 7;
      const orig = t.ac.ha.send;
      const asked = [];
      t.ac.ha.send = async (m) => {
        asked.push(m.type);
        const { dtstart: start, dtend: end, ...rest } = m.event;
        const change = () => t.model.update(G, { ...m, event: { ...rest, start, end } });
        if (asked.length > 1) return change();
        if (happened) change();
        throw Object.assign(new Error("sem resposta"), { code: "timeout" });
      };
      const [uid] = t.uids(NAME);
      await every30(t, 2);
      assert.deepEqual([t.days(NAME), t.uids(NAME), asked.length], [["2026-11-12"], [uid], happened ? 1 : 2]);
      t.store.data.app.away = null;
      await every30(t, 4, LATER);
      assert.deepEqual([t.days(NAME), t.uids(NAME), note(t), t.ac.sobras(LATER)], [["2026-11-09"], [uid], [], []]);
      assert.ok(asked.every((x) => x === "calendar/event/update"));
      t.ac.ha.send = orig;
    }
  });

  it("os dados da versão publicada, com dois iguais no mesmo dia: cada um volta para o dele", async () => {
    const back = { ...FILTER, start: "2026-11-12", end: "2026-11-13" };
    const t = setup({ away: OUT, events: [back, back] });
    for (const from of ["2026-11-09", "2026-11-10"]) note(t).push({ cal: G, summary: NAME, from, to: "2026-11-12", at: "2026-11-07T12:00:00.000Z" });
    t.store.data.app.away = { from: "2026-11-08", to: "2026-11-13" };
    await t.run();
    assert.deepEqual(t.days(NAME), ["2026-11-14", "2026-11-14"]);
    t.store.data.app.away = null;
    await t.run();
    assert.deepEqual([t.days(NAME), note(t), t.ac.sobras(NOW)], [["2026-11-09", "2026-11-10"], [], []]);
  });

  it("os dados da versão publicada, com a série que o calendário não deixou pôr de volta: ela volta, com a folha", async () => {
    const t = setup({ away: OUT, events: [FILTER] });
    const followed = sheets(t);
    const starts = span("2026-11-08", "2026-11-12");
    t.store.data.away_cal.splits.push({ cal: G, uid: "a-de-antes", summary: "Lavar a louça", description: ITINERARY(), location: "", rrule: "FREQ=DAILY", starts, end0: "2026-11-09", next: null, at: "2026-11-07T12:00:00.000Z" });
    await t.run();
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-01", "2026-11-14"), ["2026-11-12", "2026-11-13", "2026-11-14"]);
    assert.deepEqual(followed[0], ["a-de-antes", t.uids("Lavar a louça")[0]]);
    t.store.data.app.away = null;
    await t.run();
    assert.deepEqual([between(t.days("Lavar a louça"), "2026-11-01", "2026-11-12"), t.store.data.away_cal.splits], [starts, []]);
  });

  it("os dados da versão publicada com a duração de um dia que já não está anotado: cada vez volta com a hora e a duração dela", async () => {
    const when = (d, h, m = 0) => isoLocal(at(2026, 11, d, h, m));
    for (const [starts, end0, start, end] of [
      [[when(12, 19), when(16, 19)], when(9, 19, 30), when(12, 19), when(12, 19, 30)],
      [[when(12, 23)], when(10, 1), when(12, 23), when(13, 1)],
      [["2026-11-12", "2026-11-16"], "2026-11-10", "2026-11-12", "2026-11-13"],
    ]) {
      const t = setup({ events: [HERS] });
      t.store.data.away_cal.splits.push({ cal: G, uid: "a-de-antes", summary: "Tirar o lixo", description: ITINERARY(), location: "", rrule: "FREQ=WEEKLY;BYDAY=MO,TH", starts, end0, next: null, at: "2026-11-07T12:00:00.000Z" });
      await t.run();
      const [first] = t.ac.events(G).filter((e) => e.summary === "Tirar o lixo");
      assert.deepEqual([first.start, first.end], [start, end]);
    }
  });

  it("os campos que a versão publicada lê continuam nas anotações, para quem volta a ela", async () => {
    const t = setup({ away: OUT, events: [FILTER, { summary: "Tirar o lixo", start: isoLocal(at(2026, 11, 2, 19)), end: isoLocal(at(2026, 11, 2, 19, 30)), rrule: "FREQ=DAILY", description: ITINERARY(), location: "Portão" }] });
    await t.run();
    const [m, s] = [note(t)[0], t.store.data.away_cal.splits[0]];
    assert.deepEqual([m.cal, m.summary, m.from, m.to, m.at], [G, NAME, "2026-11-09", "2026-11-12", NOW.toISOString()]);
    assert.deepEqual([s.cal, s.uid, s.summary, s.description, s.location, s.rrule], [G, "fake-38", "Tirar o lixo", ITINERARY(), "Portão", "FREQ=DAILY"]);
    assert.deepEqual([s.starts, s.end0, s.next], [[8, 9, 10, 11].map((d) => isoLocal(at(2026, 11, d, 19))), isoLocal(at(2026, 11, 8, 19, 30)), isoLocal(at(2026, 11, 12, 19))]);
  });

  it("a pessoa mudou a repetição da série do dia da volta: dali em diante ela é dela, e os dias das férias voltam", async () => {
    const t = setup({ away: OUT, events: [daily("Lavar a louça", "2026-10-01")] });
    await t.run();
    const splits = () => t.store.data.away_cal.splits;
    event(t, newUid(splits()[0])).rrule = "FREQ=WEEKLY";
    t.store.data.app.away = null;
    await t.run(LATER);
    assert.deepEqual([between(t.days("Lavar a louça"), "2026-11-07", "2026-11-26"), splits()], [[...span("2026-11-07", "2026-11-12"), "2026-11-19", "2026-11-26"], []]);
  });

  it("o dia que a pessoa tirou da série, logo depois da volta, não volta por causa das férias", async () => {
    const t = setup({ away: OUT, events: [daily("Lavar a louça", "2026-10-01")] });
    t.model.remove(G, { uid: t.uids("Lavar a louça")[0], recurrence_id: "20261112" });
    await t.run();
    assert.deepEqual(between(t.days("Lavar a louça"), "2026-11-07", "2026-11-15"), ["2026-11-07", "2026-11-13", "2026-11-14", "2026-11-15"]);
  });
});
