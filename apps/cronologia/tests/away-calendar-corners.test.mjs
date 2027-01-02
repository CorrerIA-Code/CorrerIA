// As férias nos calendários de fora, nas beiradas: de quanto em quanto tempo o pedido é refeito, o primeiro e o último dia, o que demora a aparecer e os
// dados da versão de antes ao lado de outros parecidos.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { createCalendars } from "../frontend/preview/fake-calendars.js";
import { at, makeLog } from "./helpers.mjs";
import { AwayCal, dayOf } from "../rootfs/app/integrations/away-calendar.js";

const G = "calendar.familia";
const OTHER = "calendar.casa";
const NOW = at(2026, 11, 8, 6, 30); // domingo, o primeiro dia das férias
const MIN = 60000;
const later = (min) => new Date(NOW.getTime() + min * MIN);
const AWAY = { from: "2026-11-08", to: "2026-11-11" }; // a volta é no dia 12
const NAME = "Trocar a água do filtro";
const COMES_BACK = "#rotina\nPontos: 10\nVolta: 1 dia depois de feita";
const filter = (day, next) => ({ summary: NAME, start: day, end: next, description: COMES_BACK });
const daily = (summary, extra = {}) => ({ summary, start: "2026-11-07", end: "2026-11-08", rrule: "FREQ=DAILY", description: "#rotina\nPontos: 10", ...extra });

/** Um Google de mentira. trouble(msg): "recusa" (diz que não), "calado" (diz que sim e não faz). */
function setup({ away = AWAY, events = [], other = [] } = {}) {
  const model = createCalendars();
  for (const id of Object.keys(model.calendars)) delete model.calendars[id];
  model.calendars[G] = { name: "Família", platform: "google", features: 3, events: [] };
  model.calendars[OTHER] = { name: "Casa", platform: "google", features: 3, events: [] };
  for (const e of events) model.create(G, e);
  for (const e of other) model.create(OTHER, e);
  const t = { model, asked: [], waits: [], reads: [], again: [], trouble: () => "", now: NOW };
  const ha = {
    async send(msg) {
      t.asked.push({ type: msg.type.split("/").at(-1), min: (t.now - NOW) / MIN, day: msg.event ? dayOf(msg.event.dtstart) : "", uid: msg.uid || "" });
      const how = t.trouble(msg);
      if (how === "recusa") throw new Error("recusado");
      if (how === "calado") return null;
      const ev = msg.event ? (({ dtstart, dtend, ...rest }) => ({ ...rest, start: dtstart, end: dtend }))(msg.event) : null;
      return msg.type === "calendar/event/create" ? model.create(msg.entity_id, ev) : model.remove(msg.entity_id, msg);
    },
  };
  const store = { data: { app: { away }, away_cal: { splits: [], moved: [] } }, save() {} };
  const read = () => new Map(Object.keys(model.calendars).map((id) => [id, { events: model.occurrences(id, at(2026, 4, 1).getTime(), at(2028, 12, 31).getTime()) }]));
  t.tracked = read;
  t.ac = new AwayCal({
    ha, store, log: makeLog(), tracked: () => t.tracked(), features: (id) => (model.calendars[id] || { features: 3 }).features, platform: async () => "google",
    later: (fn) => t.again.push(fn), espera: async (ms) => void t.waits.push(ms),
  });
  const normal = t.ac.ler;
  t.ac.ler = async (cal, days) => {
    t.reads.push([...days].sort());
    return normal(cal, days);
  };
  t.store = store;
  t.at = async (min) => {
    t.now = later(min);
    await t.ac.syncNow(t.now);
  };
  t.events = (summary = NAME, cal = G) => read().get(cal).events.filter((e) => e.summary === summary);
  t.days = (summary, cal) => t.events(summary, cal).map((e) => dayOf(e.start));
  t.minutes = (type) => t.asked.filter((a) => a.type === type).map((a) => a.min);
  return t;
}
const everyMinute = async (t, until) => {
  for (let m = 0; m <= until; m++) await t.at(m);
};

describe("O que as férias tiram", () => {
  it("o que cai no primeiro e no último dia vai para o dia da volta; o que já é no dia da volta nem é tocado", async () => {
    const t = setup({ events: [
      { ...filter("2026-11-08", "2026-11-09"), summary: "No primeiro" },
      { ...filter("2026-11-11", "2026-11-12"), summary: "No último" },
      { ...filter("2026-11-12", "2026-11-13"), summary: "Na volta" },
    ] });
    await t.at(0);
    assert.deepEqual(["No primeiro", "No último", "Na volta"].map((n) => t.days(n)), [["2026-11-12"], ["2026-11-12"], ["2026-11-12"]]);
    assert.deepEqual(t.asked.map((a) => a.type).sort(), ["create", "create", "delete", "delete"]);
  });

  it("a rotina que acabava hoje, no primeiro dia das férias, sai hoje e não volta", async () => {
    const t = setup({ events: [daily("Regar", { rrule: "FREQ=DAILY;UNTIL=20261108" })] });
    await t.at(0);
    assert.deepEqual(t.days("Regar"), ["2026-11-07"]);
  });

  it("calendário ainda não lido, ou sem nada, não derruba os outros", async () => {
    const t = setup({ events: [filter("2026-11-09", "2026-11-10")] });
    const read = t.tracked;
    t.tracked = () => new Map([["calendar.novo", null], ["calendar.lendo", {}], ["calendar.vazio", { events: [] }], ...read()]);
    await t.at(0);
    assert.deepEqual(t.days(), ["2026-11-12"]);
  });

  it("os dados guardados com as anotações vazias abrem como casa sem anotação", async () => {
    const t = setup({ events: [filter("2026-11-09", "2026-11-10")] });
    t.store.data.away_cal = null;
    await t.at(0);
    assert.deepEqual(t.days(), ["2026-11-12"]);
    assert.equal(t.store.data.away_cal.moved.length, 1);
  });

  it("o que o módulo lê de novo são os dias que importam: o de antes e o da volta", async () => {
    const t = setup({ events: [filter("2026-11-09", "2026-11-10")] });
    await t.at(0);
    assert.deepEqual(t.reads[0], ["2026-11-09", "2026-11-12"]);
    const s = setup({ events: [daily("Louça")] });
    await s.at(0);
    assert.deepEqual(s.reads[0], ["2026-11-12"]);
  });

  it("com tudo no lugar, as férias não ficam pedindo para olhar de novo", async () => {
    const t = setup({ events: [filter("2026-11-09", "2026-11-10"), daily("Louça")] });
    await t.at(0);
    const { length } = t.again;
    await t.at(5);
    await t.at(30);
    assert.equal(t.again.length, length);
  });
});

describe("De quanto em quanto tempo ele pede de novo", () => {
  // espera 10 minutos, depois 20, 40, 60, e de 60 em 60: 0, 10, 30, 70, 130, 190
  const TIMES = [0, 10, 30, 70, 130, 190];

  it("o calendário recusa o compromisso novo: pede em 0, 10, 30, 70, 130 e 190 minutos", async () => {
    const t = setup({ events: [filter("2026-11-09", "2026-11-10")] });
    t.trouble = (m) => (m.type.endsWith("create") ? "recusa" : "");
    await everyMinute(t, 200);
    assert.deepEqual(t.minutes("create"), TIMES);
    assert.deepEqual(t.minutes("delete"), [], "o de antes só sai depois de o novo estar lá");
    assert.deepEqual(t.days(), ["2026-11-09"]);
  });

  it("recusa a série da volta: nos mesmos minutos, e nenhum dia sai antes", async () => {
    const t = setup({ events: [daily("Louça")] });
    t.trouble = (m) => (m.type.endsWith("create") ? "recusa" : "");
    await everyMinute(t, 200);
    assert.deepEqual(t.minutes("create"), TIMES);
    assert.deepEqual(t.minutes("delete"), []);
  });

  it("recusa o apagar: o novo entra uma vez só, e o apagar é pedido nos mesmos minutos", async () => {
    const t = setup({ events: [filter("2026-11-09", "2026-11-10")] });
    t.trouble = (m) => (m.type.endsWith("delete") ? "recusa" : "");
    await everyMinute(t, 200);
    assert.deepEqual(t.minutes("create"), [0]);
    assert.deepEqual(t.minutes("delete"), TIMES);
  });

  it("disse que sim e nada apareceu: pede mais uma vez, uma hora depois, e para", async () => {
    const t = setup({ events: [filter("2026-11-09", "2026-11-10")] });
    t.trouble = (m) => (m.type.endsWith("create") ? "calado" : "");
    await everyMinute(t, 200);
    assert.deepEqual(t.minutes("create"), [0, 60]);
  });

  it("logo depois de pedir, olha quatro vezes, esperando um pouco mais em cada uma", async () => {
    const t = setup({ events: [filter("2026-11-09", "2026-11-10")] });
    t.trouble = () => "calado";
    await t.at(0);
    assert.deepEqual(t.waits, [300, 600, 900, 1200]);
  });
});

describe("O que demora a aparecer, ou a sair", () => {
  it("disse que apagou e ainda mostra: a tela só diz que está em dois dias uma hora depois", async () => {
    const t = setup({ events: [filter("2026-11-09", "2026-11-10")] });
    t.trouble = (m) => (m.type.endsWith("delete") ? "calado" : "");
    await t.at(0);
    assert.deepEqual(t.days(), ["2026-11-09", "2026-11-12"]);
    assert.deepEqual(t.ac.sobras(later(59)), []);
    assert.deepEqual(t.ac.sobras(later(60)), [{ cal: G, nome: NAME, sai: "2026-11-09", fica: "2026-11-12" }]);
  });

  it("a série que não saiu: a tela diz o dia de hoje em diante, e não um que já passou", async () => {
    const t = setup({ events: [daily("Louça")] });
    t.trouble = (m) => (m.type.endsWith("delete") ? "recusa" : "");
    await t.at(0);
    assert.deepEqual(t.ac.sobras(NOW), [{ cal: G, nome: "Louça", sai: "2026-11-08", fica: "2026-11-12" }]);
    assert.deepEqual(t.ac.sobras(at(2026, 11, 10, 9)), [{ cal: G, nome: "Louça", sai: "2026-11-10", fica: "2026-11-12" }]);
  });

  it("tirado à mão logo depois de mudar: a anotação espera dez minutos, que o calendário pode só estar atrasado", async () => {
    const t = setup({ events: [filter("2026-11-09", "2026-11-10")] });
    await t.at(0);
    t.model.calendars[G].events = [];
    t.model.create(G, { summary: "Outra coisa", start: "2026-11-20", end: "2026-11-21" });
    const notes = () => t.store.data.away_cal.moved.length;
    await t.at(5);
    assert.equal(notes(), 1);
    await t.at(10);
    assert.equal(notes(), 1);
    await t.at(11);
    assert.equal(notes(), 0);
    assert.equal(t.minutes("create").length, 1, "o que a pessoa tirou não volta");
  });

  it("o compromisso de um dia da volta que mudou aparece meia hora depois: o módulo o reconhece e tira", async () => {
    const t = setup({ events: [filter("2026-11-09", "2026-11-10")] });
    const read = t.tracked;
    const hide = { on: true };
    t.tracked = () => {
      const all = read();
      if (hide.on) all.get(G).events = all.get(G).events.filter((e) => dayOf(e.start) !== "2026-11-12");
      return all;
    };
    await t.at(0);
    assert.deepEqual(t.asked.map((a) => [a.type, a.day]), [["create", "2026-11-12"]]);
    t.store.data.app.away = { from: "2026-11-08", to: "2026-11-13" };
    await t.at(11);
    await t.at(20);
    hide.on = false;
    await t.at(30);
    await t.at(45);
    assert.deepEqual(t.days(), ["2026-11-14"], "um só, no dia novo da volta");
  });
});

describe("As anotações da versão de antes", () => {
  const moved = (extra) => ({ cal: G, summary: NAME, from: "2026-11-09", to: "2026-11-12", at: "2026-11-07T12:00:00.000Z", ...extra });
  const split = (extra) => ({ cal: G, uid: "a-de-antes", summary: "Louça", description: "#rotina\nPontos: 10", location: "", rrule: "FREQ=DAILY", starts: ["2026-11-08", "2026-11-09", "2026-11-10", "2026-11-11"], end0: "2026-11-09", next: "2026-11-12", at: "2026-11-07T12:00:00.000Z", ...extra });
  const back = (extra = {}) => daily("Louça", { start: "2026-11-12", end: "2026-11-13", ...extra });

  it("dois iguais e uma anotação só: as de outro calendário, de outro nome e de outro dia não contam, e nada sai do lugar", async () => {
    const two = [filter("2026-11-12", "2026-11-13"), filter("2026-11-12", "2026-11-13")];
    const t = setup({ away: null, events: two, other: [{ summary: "Aula", start: "2026-11-20", end: "2026-11-21" }] });
    t.store.data.away_cal.moved.push(moved(), moved({ cal: OTHER }), moved({ summary: "Limpar o forno" }), moved({ to: "2026-11-13" }));
    await t.at(0);
    assert.deepEqual([t.days(), t.asked.length], [["2026-11-12", "2026-11-12"], 0]);
    assert.equal(t.ac.sobras(NOW).find((x) => x.nome === NAME && x.sai === "2026-11-12").duvida, "um");
  });

  it("duas séries iguais e uma anotação só: o mesmo", async () => {
    const t = setup({ away: null, events: [back(), back()], other: [{ summary: "Aula", start: "2026-11-20", end: "2026-11-21" }] });
    t.store.data.away_cal.splits.push(split(), split({ uid: "b", cal: OTHER }), split({ uid: "c", summary: "Forno" }), split({ uid: "d", next: "2026-11-13" }), split({ uid: "e", next: "" }));
    await t.at(0);
    const [piece] = t.store.data.away_cal.splits[0].pecas;
    assert.deepEqual([piece.uid, piece.quem.length], ["", 2], "não se sabe qual das duas é");
    assert.equal(t.asked.filter((a) => a.type === "delete").length, 0);
  });

  it("a série do mesmo nome que começa em outro dia, e o compromisso solto, não são a que volta", async () => {
    const t = setup({ away: null, events: [back({ start: "2026-11-20", end: "2026-11-21" }), { summary: "Louça", start: "2026-11-12", end: "2026-11-13", description: "#rotina\nPontos: 10" }, back()] });
    t.store.data.away_cal.splits.push(split());
    await t.at(0);
    const all = t.days("Louça");
    assert.deepEqual(["2026-11-08", "2026-11-09", "2026-11-10", "2026-11-11"].map((d) => all.filter((x) => x === d).length), [1, 1, 1, 1]);
    assert.equal(all.filter((d) => d === "2026-11-12").length, 2, "a da volta e o solto");
    assert.equal(all.filter((d) => d === "2026-11-20").length, 2, "a da volta e a outra");
  });

  it("o compromisso com hora volta para o dia dele com a mesma duração", async () => {
    const t = setup({ away: null, events: [{ ...filter(), start: "2026-11-12T09:00:00-03:00", end: "2026-11-12T10:30:00-03:00" }] });
    t.store.data.away_cal.moved.push(moved({ from: "2026-11-09T09:00:00-03:00", to: "2026-11-12T09:00:00-03:00" }));
    await t.at(0);
    const [e] = t.events();
    assert.equal(t.events().length, 1);
    assert.equal(dayOf(e.start), "2026-11-09");
    assert.equal(Date.parse(e.end) - Date.parse(e.start), 90 * MIN);
  });

  it("a série da volta que já não existe: a anotação sai sem erro e sem pôr nada", async () => {
    const t = setup({ away: null, events: [{ summary: "Aula", start: "2026-11-20", end: "2026-11-21" }] });
    t.store.data.away_cal.splits.push(split());
    await t.at(0);
    assert.deepEqual(t.ac.log.lines, []);
    assert.deepEqual([t.store.data.away_cal.splits, t.asked], [[], []]);
  });
});
