// Os cantos dos avisos no celular: até quando o remédio e o compromisso ainda avisam, de novo em quanto tempo, de quem é o calendário, o que a pessoa lê
// quando outra muda a agenda dela, e o lembrete do placar. Com o relógio parado e a casa inventada.
import { at, makeLog, isoLocal } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { liveHome } from "./live-house.mjs";
import { CalendarNotifies, cleanNotify } from "../rootfs/app/services/calendar-notices.js";
import { asActor } from "../rootfs/app/helpers/actor.js";
import { buildDescription } from "../rootfs/app/services/kinds.js";

const NOW = at(2026, 12, 2, 14).getTime();
const MIN = 60000;
const when = (min) => mock.timers.setTime(NOW + min * MIN);
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
afterEach(() => mock.timers.reset());

describe("o aviso do remédio", () => {
  /** Uma dose das 14h da Ana; sent: [título, celular]. fails: nenhum celular recebe. */
  const house = ({ late = 30, alto = false } = {}) => {
    const { home, store } = liveHome();
    const h = { sent: [], fails: false, store };
    store.setApp({ alerts: { late, caregivers: [] } });
    home.phonesOf = () => ["mobile_app_ana"];
    home.index = { meds: [{ key: "calendar.casa|u1|x", summary: "Cálcio", start: isoLocal(at(2026, 12, 2, 14)), time: "14:00", who: "Ana", alert: true, alto }] };
    home.ha.send = async (m) => {
      if (h.fails) throw new Error("sem resposta");
      h.sent.push(m.service_data.title.replace(/^CronologIA · /, ""));
    };
    h.at = async (min) => {
      when(min);
      const n = h.sent.length;
      await home.sendAlerts();
      return h.sent.slice(n);
    };
    h.key = home.index.meds[0].key;
    return h;
  };
  const [ON, LATE] = ["💊 Cálcio", "⚠️ Cálcio atrasado"];

  it("o da hora ainda sai por meia hora, ou até o segundo aviso, no máximo 2 horas", async () => {
    const first = async (late, min) => house({ late }).at(min);
    assert.deepEqual([await first(30, 29), await first(180, 60), await first(180, 119), await first(180, 121)], [[ON], [ON], [ON], []]);
    assert.deepEqual([await first(0, 29), await first(0, 31)], [[ON], []]);
  });
  it("o segundo sai na hora dele e por mais 3 horas; depois disso, não", async () => {
    const second = async (min) => {
      const h = house({ late: 30 });
      await h.at(0);
      return h.at(min);
    };
    assert.deepEqual([await second(29), await second(30), await second(150), await second(209), await second(211)], [[], [LATE], [LATE], [LATE], []]);
  });
  it("o Adiar que não chegou em nenhum celular sai de novo depois de 1 minuto, e não na hora", async () => {
    const h = house();
    await h.at(0);
    h.store.data.sent[h.key].snooze_until = new Date(NOW + 10 * MIN).toISOString();
    h.fails = true;
    await h.at(10);
    h.fails = false;
    assert.deepEqual([await h.at(10.5), await h.at(11)], [[], [ON]]);
  });
});

describe("Lembrar alguém", () => {
  it("diz se era para ontem, se é para hoje, para amanhã ou o dia", () => {
    const h = liveHome();
    const says = (n) => {
      const day = (k) => isoLocal(at(2026, 12, 2 + k)).slice(0, 10);
      h.criar({ summary: `R${n}`, start: day(n), end: day(n + 1), description: buildDescription({ kind: "rotina", points: 5 }) });
      return h.home.toRemember(h.chave(h.vez(`R${n}`))).mais;
    };
    assert.deepEqual([-3, -1, 0, 1, 5].map(says), ["Era para 29/11", "Era para ontem", "Para hoje", "Para amanhã", "Para 07/12"]);
  });
});

it("o lembrete do placar, com o Home Assistant fora do ar, espera: não fica como enviado", async () => {
  const { home, store } = liveHome();
  store.setApp({ score: { enabled: true, participants: ["Ana"], period: "semana", remind: "14:00" } });
  home.phonesOf = () => ["mobile_app_ana"];
  home.ha.ready = false;
  await home.scoreReminder(new Date(NOW));
  assert.equal(store.wasSent("placar|2026-12-02"), false);
});

describe("a agenda no celular", () => {
  const [ANA, BETO, HOUSE] = ["calendar.ana", "calendar.beto", "calendar.casa"];
  const event = (more) => ({ uid: "u1", summary: "Dentista", start: isoLocal(at(2026, 12, 2, 15)), end: isoLocal(at(2026, 12, 2, 16)), ...more });
  function house({ calendars = {}, people = {}, states = {}, events = [], avisar = {} } = {}) {
    const all = { [ANA]: ["Agenda da Ana", 3], [BETO]: ["Agenda do Beto", 3], [HOUSE]: ["Casa", 3], ...states };
    const h = { sent: [] };
    const store = { data: { app: { agenda_mudou: true, people }, calendars, avisar, checks: {} }, save() {}, wasSent: () => false, markSent() {}, received() {} };
    const home = {
      index: { people: [{ name: "Ana" }, { name: "Beto" }, { name: "Rex", pet: true }] },
      tracked: new Map([[ANA, {}], [BETO, {}], [HOUSE, {}]]),
      calState: () => new Map(Object.entries(all).map(([id, [friendly_name, supported_features]]) => [id, { attributes: { friendly_name, supported_features } }])),
      features: (id) => all[id][1],
      phonesOf: (n) => [`cel-${n}`],
      ownPhones: (n) => [`cel-${n}`],
      eventosDe: () => events,
      changed() {}, track() {},
    };
    h.a = new CalendarNotifies({ store, log: makeLog(), home, achar: async () => "", mandar: async (phone, n) => void h.sent.push([phone, n.title, n.message]), espera: 1e6 });
    h.change = async (...changes) => {
      asActor({ by: "Beto" }, () => changes.forEach((c) => h.a.mudou(c)));
      await h.a.manda();
      return h.sent.splice(0);
    };
    return h;
  }

  it("o que está guardado: a chave de até 600 letras e um aviso de verdade", () => {
    const v = { min: 60, em: "2026-12-01T10:00:00.000Z" };
    const [ok, long] = [`${ANA}|`.padEnd(600, "u"), `${ANA}|`.padEnd(601, "u")];
    assert.deepEqual(Object.keys(cleanNotify({ [ok]: v, [long]: v, [`${ANA}|a`]: null, [`${ANA}|b`]: 60 })), [ok]);
  });
  it("de quem é: o escolhido em Família, o nome que a casa deu ao calendário ou o dele; o que não aceita evento, e o do pet, são de todos", () => {
    const whose = (o, cal) => house(o).a.whose(cal);
    assert.equal(whose({}, ANA).nome, "Ana");
    assert.equal(whose({ people: { Ana: { cal: HOUSE } } }, HOUSE).nome, "Ana");
    assert.equal(whose({ calendars: { [HOUSE]: { name: "Agenda do Beto" } }, states: { [BETO]: ["Trabalho", 3] } }, HOUSE).nome, "Beto");
    assert.equal(whose({ states: { [BETO]: ["Trabalho", 3], "calendar.x1": ["Agenda do Beto", 3] } }, "calendar.x1").nome, "Beto", "pelo nome do Home Assistant, e não pelo id");
    assert.deepEqual(whose({ states: { [ANA]: ["Agenda da Ana", 0] } }, ANA), { nome: "", celulares: ["cel-Ana", "cel-Beto"] });
    assert.deepEqual(whose({ states: { [HOUSE]: ["Agenda do Rex", 3] } }, HOUSE), { nome: "", celulares: ["cel-Ana", "cel-Beto"] });
    // um estado sem atributos não derruba a conta dos outros
    const h = house();
    const { calState } = h.a.home;
    h.a.home.calState = () => new Map([["calendar.novo", {}], ...calState()]);
    const { features } = h.a.home;
    h.a.home.features = (id) => (id === "calendar.novo" ? 3 : features(id));
    assert.equal(h.a.whose(ANA).nome, "Ana");
  });
  it("o «na hora» sai até 3 horas depois do começo", async () => {
    const of = async (min) => {
      const h = house({ events: [event()], avisar: { [`${ANA}|u1`]: { min: 0, em: "2026-12-01T10:00:00.000Z" } } });
      await h.a.tick(at(2026, 12, 2, 15).getTime() + min * MIN);
      return h.sent.length;
    };
    assert.deepEqual([await of(-1), await of(0), await of(60), await of(179), await of(181)], [0, 1, 1, 1, 0]);
  });
  it("quem mudou a própria agenda não recebe aviso; a do outro, sim", async () => {
    assert.deepEqual(await house().change({ cal: BETO, depois: event() }), []);
    assert.deepEqual(await house().change({ cal: ANA, depois: event() }), [["cel-Ana", "📅 Beto adicionou Dentista", "Hoje às 15:00"]]);
  });
  it("só o começo mudou: diz como era e como ficou", async () => {
    const before = event({ start: isoLocal(at(2026, 12, 2, 14, 30)) });
    assert.deepEqual(await house().change({ cal: ANA, antes: before, depois: event() }), [["cel-Ana", "📅 Beto mudou Dentista", "Era hoje às 14:30. Agora é hoje às 15:00."]]);
    assert.deepEqual(await house().change({ cal: ANA, antes: event(), depois: event({ end: isoLocal(at(2026, 12, 2, 17)) }) }), [["cel-Ana", "📅 Beto mudou Dentista", "Hoje às 15:00"]]);
  });
  it("duas mudanças já vão juntas num aviso só", async () => {
    const sent = await house().change({ cal: ANA, depois: event() }, { cal: ANA, depois: event({ summary: "Médico" }) });
    assert.deepEqual(sent, [["cel-Ana", "📅 Beto mudou a sua agenda", "2 mudanças: Dentista, Médico"]]);
  });
  it("levado para outro calendário: quem perdeu lê a hora em que era", async () => {
    const sent = await house().change({ cal: ANA, para: HOUSE, antes: event(), depois: event({ start: isoLocal(at(2026, 12, 3, 9)) }) });
    assert.deepEqual(sent, [["cel-Ana", "📅 Beto apagou Dentista", "Hoje às 15:00"]]);
  });
});
