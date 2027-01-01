// O juiz das férias nos calendários de fora (integrations/away-calendar.js): um calendário de mentira que recusa, não responde tendo feito ou não, faz mais
// tarde, responde com erro tendo feito, demora a mostrar o que entrou e ainda mostra o que saiu; as datas das férias mudando, o dia virando e o app caindo no
// meio. Quando o calendário volta ao normal e passam algumas horas: nada sumiu, nada dobrou, cada coisa está no dia certo, o que é da pessoa não mudou, e
// nada mais é pedido. Uma tempestade sorteada é sempre a mesma para o mesmo número:
//   AWAY_STORM_SEED=123 node --test tests/away-storm.test.mjs       conta passo a passo a de número 123
//   AWAY_STORM_SECONDS=600 node --test tests/away-storm.test.mjs    segue sorteando por esse tempo
import { at, ymd, isoLocal, addDaysYmd as plus } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { createCalendars } from "../frontend/preview/fake-calendars.js";
import { dataFollows } from "../rootfs/app/data/series.js";
import { seriesDays } from "../rootfs/app/helpers/recurrence.js";
import { AwayCal } from "../rootfs/app/integrations/away-calendar.js";

const G = "calendar.familia";
const D0 = "2026-11-08"; // domingo
const MIN = 60000;
const DAY = 24 * 60 * MIN;
const dayOf = (s) => (s.length === 10 ? s : ymd(new Date(s)));
const fromDay = (day, h = 0, m = 0) => at(+day.slice(0, 4), +day.slice(5, 7), +day.slice(8, 10), h, m);
const time = (day, h, m = 0) => isoLocal(fromDay(day, h, m));
const max = (a, b) => (a > b ? a : b);
const inside = (away, day) => !!away && day >= away.from && day <= away.to;

// ------------------------------------------------------------------ o que a casa tem

const ITINERARY = "#rotina\nPontos: 10";
const AFTER = `${ITINERARY}\nVolta: 1 dia depois de feita`;
const MAINTENANCE = "#manutenção\nA cada: 6 meses";
const allDay = (day) => ({ start: day, end: plus(day, 1) });
const timed = (day, h = 19) => ({ start: time(day, h), end: time(day, h, 30) });
const KINDS = {
  timed: { summary: "Regar as plantas", ...timed(plus(D0, -7)), rrule: "FREQ=DAILY", description: ITINERARY },
  allDay: { summary: "Lavar a louça", ...allDay(plus(D0, -9)), rrule: "FREQ=DAILY", description: ITINERARY, location: "Cozinha" },
  ends: { summary: "Aguar a horta", ...timed(plus(D0, -7), 7), rrule: "FREQ=DAILY;UNTIL=20261110T235959", description: ITINERARY },
  endsAllDay: { summary: "Dar o antipulgas", ...allDay(plus(D0, -3)), rrule: "FREQ=DAILY;UNTIL=20261112", description: ITINERARY },
  weekly: { summary: "Tirar o lixo", ...timed("2026-11-02"), rrule: "FREQ=WEEKLY;BYDAY=MO,TH", description: ITINERARY },
  starts: { summary: "Varrer a calçada", ...allDay(plus(D0, 1)), rrule: "FREQ=DAILY;INTERVAL=3", description: ITINERARY },
  repeats: { summary: "Limpar o filtro do ar", ...allDay(plus(D0, -12)), rrule: "FREQ=WEEKLY;INTERVAL=2", description: MAINTENANCE },
  after: { summary: "Trocar o filtro", ...allDay(plus(D0, 1)), description: AFTER },
  afterToday: { summary: "Trocar a areia", ...timed(D0, 20), description: AFTER },
  maintenance: { summary: "Revisar o gás", ...timed(plus(D0, 3), 10), description: MAINTENANCE },
};
/** Um compromisso da pessoa, sem ser do app, com o mesmo nome; o que se repete também. */
const hersNamed = (kind, day, repeats = false) => ({ summary: KINDS[kind].summary, ...allDay(day), ...(repeats ? { rrule: "FREQ=WEEKLY" } : {}) });

/** O dia certo de um evento só, contado à parte do módulo: as férias sobre o dia dele o levam para a volta; sem elas, volta ao dia dele, ou a hoje. */
class DayOracle {
  constructor(day) {
    Object.assign(this, { own: day, out: "" });
  }

  next(away, today) {
    const covers = () => inside(away, this.own) && away.to >= today;
    if (this.out && !covers()) Object.assign(this, { own: today >= this.out ? this.out : max(this.own, today), out: "" });
    if (covers() && (this.out || this.own >= today)) this.out = plus(away.to, 1);
  }

  get day() {
    return this.out || this.own;
  }
}

// ------------------------------------------------------------------ o calendário que falha

const random = (seed) => () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
const failure = (message, code) => Object.assign(new Error(message), code ? { code } : {});
/** Como cada pedido acaba: [fez agora, o que respondeu]. later: faz uns minutos depois; crash: o app cai antes de saber. */
const ANSWERS = {
  ok: [true, null],
  refused: [false, () => failure("recusado", "failed")],
  failed: [true, () => failure("Error while deleting", "failed")],
  silent: [true, () => failure("sem resposta", "timeout")],
  lost: [false, () => failure("sem resposta", "timeout")],
  later: [false, () => failure("sem resposta", "timeout")],
  crash: [true, () => failure("o app caiu", "timeout")],
  crashBefore: [false, () => failure("o app caiu", "timeout")],
};
const BAD = Object.keys(ANSWERS).filter((x) => x !== "ok");
const LAGS = [1, 4, 9, 25, 45];

class House {
  constructor(events, { away = null, features = 3, log = null } = {}) {
    this.now = fromDay(D0, 6, 30);
    this.model = createCalendars();
    for (const id of Object.keys(this.model.calendars)) delete this.model.calendars[id];
    this.model.calendars[G] = { name: "Família", platform: "google", features, events: [] };
    this.log = log;
    this.counted = new WeakMap();
    this.hidden = new Map(); // uid → quando aparece
    this.ghosts = []; // {uid, until, events}: saiu, e ainda aparece
    this.landing = []; // {at, msg}: o que vai acontecer depois
    this.hers = new Map(); // uid → o da pessoa, que não muda
    this.refusals = new Set(); // os uids que o calendário não deixou apagar, no último pedido
    this.asked = 0;
    this.broken = [];
    this.answer = () => "ok";
    this.lag = () => 0;
    this.reads = () => true;
    this.items = [];
    this.data = { app: { away }, away_cal: { splits: [], moved: [] } };
    for (const e of events) this.add(e);
    this.keep();
    this.open();
  }

  say(text) {
    if (this.log) this.log.push(text);
  }

  get today() {
    return ymd(this.now);
  }

  get away() {
    return this.data.app.away;
  }

  // ---- os eventos
  put(ev) {
    this.model.create(G, ev);
    this.list = null;
    return this.model.calendars[G].events.at(-1).uid;
  }

  add(ev) {
    this.put(ev);
    if (ev.rrule) this.items.push({ ev });
    else this.items.push({ ev, oracle: new DayOracle(dayOf(ev.start)) });
  }

  /** O Feito num dos que esperam por ele: como no Google, entra outro no dia novo e o de antes sai, e o que o app guarda segue o uid. */
  done(item, day) {
    const [e] = this.ours(item.ev.summary);
    const uid = this.put({ ...item.ev, ...(e.start.length === 10 ? allDay(day) : timed(day, new Date(e.start).getHours())) });
    this.remove({ uid: e.uid });
    const nothing = { checks: {}, parts: {}, sent: {}, score: { entries: [], log: [] } };
    dataFollows({ ...nothing, away_cal: this.data.away_cal }, new Map([[`${G}|${e.uid}`, { para: `${G}|${uid}`, vezes: new Map() }]]));
    this.keep();
    item.oracle = new DayOracle(day);
    this.sees = true; // (o dia conta a partir de quando o app vê: a próxima leitura dá certo)
    this.say(`# feito: ${item.ev.summary} vai para ${day} (${e.uid} → ${uid})`);
  }

  /** Como o Home Assistant: a série que perde a primeira vez sai inteira. */
  remove({ uid, recurrence_id: rid }) {
    const cal = this.model.calendars[G];
    const ev = cal.events.find((e) => e.uid === uid);
    const times = ev ? this.timesOf(ev) : [];
    const n = rid ? times.findIndex((e) => e.recurrence_id === rid) : 0;
    if (!ev || n < 0) throw failure("Event not found", "not_found");
    if (n) ev.rrule = `${ev.rrule.replace(/;?UNTIL=[^;]*/, "")};UNTIL=${plus(dayOf(times[n].start), -1).replace(/-/g, "")}`;
    else cal.events = cal.events.filter((e) => e !== ev);
    this.list = null;
  }

  addHers(ev) {
    const uid = this.put(ev);
    this.hers.set(uid, JSON.stringify(this.real().filter((e) => e.uid === uid)));
    return uid;
  }

  /** O que existe de verdade no calendário. */
  real() {
    return (this.list ||= this.model.calendars[G].events.flatMap((ev) => this.timesOf(ev)));
  }

  /** As vezes de um evento, contadas uma vez só até ele mudar. */
  timesOf(ev) {
    const seen = this.counted.get(ev);
    if (seen && seen.rrule === ev.rrule) return seen.times;
    this.model.calendars.one = { events: [ev] };
    const times = this.model.occurrences("one", fromDay(D0).getTime() - 40 * DAY, fromDay(D0).getTime() + 47 * DAY);
    delete this.model.calendars.one;
    this.counted.set(ev, { rrule: ev.rrule, times });
    return times;
  }

  /** O que o calendário mostra agora. */
  shown() {
    const t = this.now.getTime();
    for (const [uid, when] of this.hidden) if (when <= t) this.hidden.delete(uid);
    this.ghosts = this.ghosts.filter((g) => g.until > t);
    if (!this.hidden.size && !this.ghosts.length) return this.real();
    const gone = new Set(this.ghosts.map((g) => g.uid));
    return [...this.real().filter((e) => !this.hidden.has(e.uid) && !gone.has(e.uid)), ...this.ghosts.flatMap((g) => g.events)];
  }

  /** Os do módulo com este nome, de verdade: [dia, começo, fim, texto, uid]. */
  ours(name, list = this.real()) {
    return list.filter((e) => e.summary === name && !this.hers.has(e.uid));
  }

  apply(msg) {
    const event = msg.event && (({ dtstart, dtend, ...rest }) => ({ ...rest, start: dtstart, end: dtend }))(msg.event);
    const until = this.now.getTime() + this.lag() * MIN;
    const late = until > this.now.getTime();
    if (msg.type.endsWith("create")) {
      const uid = this.put(event);
      if (late) this.hidden.set(uid, until);
      return;
    }
    const before = this.real().filter((e) => e.uid === msg.uid);
    if (msg.type.endsWith("delete")) this.remove(msg);
    else this.model.update(G, { ...msg, event });
    this.list = null;
    if (late && !this.ghosts.some((g) => g.uid === msg.uid)) this.ghosts.push({ uid: msg.uid, until, events: before });
  }

  /** Um pedido de criar que o app ainda não sabe se entrou. */
  get isWaiting() {
    return [...this.data.away_cal.splits, ...this.data.away_cal.moved].some((note) => (note.pedidos || []).length > 0);
  }

  /** O que faz errado no instante do pedido: mexer no da pessoa, ou apagar o último de um dia que devia existir. */
  judge(msg) {
    if (msg.uid && this.hers.has(msg.uid)) this.broken.push(`mexeu no da pessoa: ${JSON.stringify(msg)}`);
    if (!msg.type.endsWith("delete")) return;
    const target = this.real().filter((e) => e.uid === msg.uid);
    if (!target.length) return;
    const from = msg.recurrence_id ? dayOf((target.find((e) => e.recurrence_id === msg.recurrence_id) || { start: "9999-12-31" }).start) : "";
    const name = target[0].summary;
    const rest = this.ours(name).filter((e) => e.uid !== msg.uid || dayOf(e.start) < from);
    const same = this.items.filter((x) => x.ev.summary === name);
    if (!target[0].rrule) {
      if (rest.length < same.length) this.broken.push(`apagou o último ${name}, em ${this.now.toISOString()}`);
      return;
    }
    const days = new Set(rest.map((e) => dayOf(e.start)));
    const lost = target.map((e) => dayOf(e.start)).filter((d) => d >= max(this.today, from) && !inside(this.away, d) && !days.has(d));
    if (lost.length) this.broken.push(`apagou os dias ${lost.slice(0, 5)} de ${name}, que não estavam em outro lugar, em ${this.now.toISOString()}`);
  }

  async send(msg) {
    if (this.dead) throw failure("o app caiu", "timeout");
    this.asked++;
    const kind = msg.type.split("/").at(-1);
    let how = this.answer(kind, msg);
    if (this.steady && how.startsWith("crash")) how = "ok";
    const [happens, error] = ANSWERS[how];
    this.say(`  ${this.now.toISOString()} ${kind} ${how} ${msg.uid || ""} ${msg.recurrence_id || ""} ${msg.event ? `${msg.event.summary} ${msg.event.dtstart} ${msg.event.rrule || ""}` : ""}`);
    this.judge(msg);
    if (how.startsWith("crash")) this.dead = true;
    if (happens) this.apply(msg);
    if (how === "later") this.landing.push({ at: this.now.getTime() + 2 * MIN, msg });
    if (kind === "delete") this.refusals[error ? "add" : "delete"](msg.uid);
    if (error) throw error();
  }

  land() {
    const t = this.now.getTime();
    const due = this.landing.filter((x) => x.at <= t);
    this.landing = this.landing.filter((x) => x.at > t);
    for (const { msg } of due) {
      try {
        this.apply(msg);
        this.say(`  (aconteceu depois: ${msg.type} ${msg.uid || msg.event.dtstart})`);
      } catch (err) {
        this.say(`  (aconteceu depois e não deu: ${err.message})`);
      }
    }
  }

  // ---- o app
  keep() {
    if (!this.dead) this.disk = JSON.stringify(this.data);
    this.writes = (this.writes || 0) + 1;
  }

  open() {
    this.dead = false;
    this.data = JSON.parse(this.disk);
    const store = { data: this.data, save: () => this.keep(), flush: () => this.keep() };
    const shown = async (cal, days) => {
      if (this.dead || (!this.sees && !this.reads())) throw failure("não leu", "ha_error");
      const sides = days.map((d) => [plus(d, -1), plus(d, 1)]);
      return this.shown().filter((e) => sides.some(([a, b]) => dayOf(e.start) <= b && (e.start.length === 10 ? plus(e.end, -1) : dayOf(e.end)) >= a));
    };
    this.ac = new AwayCal({
      ha: { send: (msg) => this.send(msg) },
      store,
      tracked: () => new Map([[G, { events: this.shown() }]]),
      features: () => this.model.calendars[G].features,
      platform: async () => "google",
      log: { info: (m) => this.say(`    ${m}`), warn: (m) => this.say(`    ! ${m}`) },
      later: () => {},
      espera: async () => {},
      ler: shown,
    });
  }

  async run() {
    for (const x of this.items) if (x.oracle) x.oracle.next(this.away, this.today);
    await this.ac.syncNow(this.now);
    if (this.dead) {
      // caiu no meio de um pedido: volta com o que estava gravado, e termina a volta
      this.say("# o app caiu");
      this.open();
      this.steady = true;
      await this.ac.syncNow(this.now);
      this.steady = false;
    }
    this.sees = false;
  }

  setAway(from, to) {
    this.data.app.away = from ? { from, to } : null;
    this.keep();
    this.say(`# ${this.now.toISOString()} férias ${from ? `${from} a ${to}` : "canceladas"}`);
  }

  pass(minutes) {
    const end = this.now.getTime() + minutes * MIN;
    while (this.landing.length && Math.min(...this.landing.map((x) => x.at)) <= end) {
      this.now = new Date(Math.min(...this.landing.map((x) => x.at)));
      this.land();
    }
    this.now = new Date(end);
  }

  // ---- a conferência
  /** O que um item devia ter no calendário, de hoje em diante: [dia, começo, fim]. */
  due(item, until) {
    const { ev, oracle } = item;
    const days = oracle ? [oracle.day] : seriesDays(ev.start, ev.rrule, { de: this.today, ate: until }).filter((d) => !inside(this.away, d));
    const [s, e] = [new Date(ev.start), new Date(ev.end)];
    return days.map((d) => (ev.start.length === 10 ? [d, plus(d, 1)] : [time(d, s.getHours(), s.getMinutes()), time(d, e.getHours(), e.getMinutes())]).join(" "));
  }

  /** O que está errado no calendário e na tela, com tudo calmo. */
  faults() {
    const out = [];
    const until = plus(D0, 42);
    for (const name of new Set(this.items.map((x) => x.ev.summary))) {
      const items = this.items.filter((x) => x.ev.summary === name);
      const want = items.flatMap((x) => this.due(x, until)).sort();
      const all = this.ours(name);
      const got = all.filter((e) => items[0].oracle || (dayOf(e.start) >= this.today && dayOf(e.start) <= until)).map((e) => `${e.start} ${e.end}`).sort();
      if (String(got) !== String(want)) out.push(`${name}: ${got.length < want.length ? "FALTA" : got.length > want.length ? "dobra" : "dia errado"}: há ${short(got)}; o certo ${short(want)}`);
      const { description, location = "" } = items[0].ev;
      if (all.some((e) => e.description !== description || (e.location || "") !== location)) out.push(`${name}: o texto mudou`);
    }
    for (const [uid, was] of this.hers) if (JSON.stringify(this.real().filter((e) => e.uid === uid)) !== was) out.push(`o da pessoa mudou: ${was}`);
    const left = this.ac.sobras(this.now);
    if (left.length) out.push(`a tela diz que sobrou, e não sobrou: ${JSON.stringify(left)}`);
    return out;
  }

  /** No meio do caminho: a tela diz o que ficou, e não diz o que não ficou. */
  screen() {
    const left = this.ac.sobras(this.now);
    const shown = this.shown();
    for (const name of new Set(this.items.map((x) => x.ev.summary))) {
      const items = this.items.filter((x) => x.ev.summary === name);
      if (items.length > 1) continue;
      const said = left.filter((x) => x.nome === name);
      const mine = this.ours(name, shown);
      const stuck = mine.filter((e) => this.refusals.has(e.uid) && dayOf(e.start) >= this.today);
      const note = `a tela de ${name} em ${this.now.toISOString()}: ${JSON.stringify(said)}, com ${short(mine.map((e) => e.start))}`;
      if (items[0].oracle) {
        if (mine.length < 2 && said.length) this.broken.push(`${note} (um só)`);
        if (mine.length > 1 && stuck.length && !(said.length === 1 && said[0].fica === items[0].oracle.day)) this.broken.push(`${note} (o certo é ${items[0].oracle.day})`);
      } else if (said.length && !mine.some((e) => dayOf(e.start) === said[0].sai)) this.broken.push(`${note} (não há nesse dia)`);
    }
  }
}
const short = (list) => (list.length > 12 ? `${list.slice(0, 12).join(", ")}…` : list.join(", "));

/** Passam umas horas com tudo normal: o que ficou errado, e o que ainda se pede. */
async function settle(house, steps = [30, 30, 30, 30, 60, 60]) {
  Object.assign(house, { answer: () => "ok", lag: () => 0, reads: () => true });
  house.say("# o calendário voltou ao normal");
  for (const minutes of steps) {
    house.pass(minutes);
    await house.run();
  }
  if (house.now.getHours() === 23) house.pass(60); // (o dia virando grava uma vez)
  await house.run();
  const [asked, writes] = [house.asked, house.writes];
  for (let i = 0; i < 2; i++) {
    house.pass(1);
    await house.run();
  }
  const out = [...house.broken, ...house.faults()];
  if (house.asked !== asked) out.push("ainda pede coisas ao calendário");
  if (house.writes !== writes) out.push("ainda grava");
  if (house.isWaiting) out.push("ainda espera um pedido");
  if (!house.away && house.data.away_cal.splits.length + house.data.away_cal.moved.length) out.push("as anotações não fecharam");
  return out;
}

// ------------------------------------------------------------------ as sequências de datas, sem falha nenhuma

/** As férias possíveis de `days` dias a partir de D0, e nenhuma. */
const windows = (days) => [null, ...Array.from({ length: days }, (_, i) => Array.from({ length: days - i }, (_x, n) => [i, i + n])).flat()];
const sequences = (days, length) => {
  const list = length > 1 ? sequences(days, length - 1) : [[]];
  return list.flatMap((s) => windows(days).filter((w) => (s.length ? String(w) !== String(s.at(-1)) : w)).map((w) => [...s, w]));
};

async function inOrder(sequence, kinds, dayBetween) {
  const house = new House(kinds.map((k) => KINDS[k]));
  house.addHers(hersNamed(kinds[0], plus(D0, 2)));
  for (const w of sequence) {
    if (w) house.setAway(plus(D0, w[0]), plus(D0, w[1]));
    else house.setAway(null);
    await house.run();
    house.pass(dayBetween ? 1440 : 30);
  }
  return settle(house, [30, 30]);
}

// ------------------------------------------------------------------ as tempestades sorteadas

/** Uma tempestade: o que a casa tem, as datas, as falhas e as horas, tudo do número dela. */
async function storm(seed, log = null) {
  const next = random(seed);
  const chance = (p) => next() < p;
  const pick = (list) => list[Math.floor(next() * list.length)];
  const kinds = [pick(Object.keys(KINDS)), ...(chance(0.5) ? [pick(["after", "afterToday", "maintenance"])] : []), ...(chance(0.3) ? [pick(Object.keys(KINDS))] : [])];
  const house = new House(kinds.map((k) => KINDS[k]), { features: chance(0.1) ? 7 : 3, log });
  const people = chance(0.4);
  const badness = pick([0, 0.15, 0.35, 0.35, 0.6]);
  const bad = pick([BAD, BAD, ["refused"], ["failed"], ["silent", "lost", "later"], ["crash", "crashBefore"]]);
  const only = pick(["", "", "create", "delete"]);
  const lagging = pick([0, 0, 0.3, 0.6]);
  Object.assign(house, {
    answer: (kind) => (chance(badness) && (!only || kind === only) ? pick(bad) : "ok"),
    lag: () => (chance(lagging) ? pick(LAGS) : 0),
    reads: () => !(badness && chance(0.12)),
  });
  const steps = 3 + Math.floor(next() * 5);
  for (let i = 0; i < steps; i++) {
    const { away, today } = house;
    const change = i ? pick(["same", "same", "new", "new", "cancel", "longer", "shorter", "earlier"]) : "new";
    if (change === "new") {
      const from = plus(today, pick([0, 0, 1, 2, 4, 7]));
      house.setAway(from, plus(from, pick([0, 1, 2, 3, 5, 9])));
    } else if (change === "cancel") house.setAway(null);
    else if (away && away.to >= today) {
      if (change === "longer") house.setAway(away.from, plus(away.to, pick([1, 2, 4])));
      if (change === "shorter" && plus(away.to, -1) >= max(away.from, today)) house.setAway(away.from, plus(away.to, -1));
      if (change === "earlier" && plus(away.from, -2) >= today) house.setAway(plus(away.from, -2), away.to);
    }
    for (let n = pick([1, 1, 2, 3]); n > 0; n--) {
      await house.run();
      house.screen();
      if (chance(0.2)) {
        house.say("# o app reiniciou");
        house.open();
      }
      if (people && chance(0.25)) {
        const kind = pick(kinds);
        const day = plus(house.today, pick([0, 1, 2, 3, 4, 6]));
        const twin = { ...KINDS[kind], ...(KINDS[kind].start.length === 10 ? allDay(day) : timed(day, new Date(KINDS[kind].start).getHours())) };
        // um igual em tudo só entra com nenhum criar sem resposta (o único caso aceito)
        if (!twin.rrule && !house.isWaiting && !house.landing.length && !inside(house.away, day) && chance(0.5)) {
          house.add(twin);
          house.say(`# a pessoa pôs um igual: ${twin.summary} ${twin.start}`);
        } else house.say(`# a pessoa pôs o dela: ${KINDS[kind].summary} ${day} ${house.addHers(hersNamed(kind, day, chance(0.3)))}`);
      }
      const waits = house.items.filter((x) => x.oracle && house.items.filter((y) => y.ev.summary === x.ev.summary).length === 1);
      if (waits.length && chance(0.15)) {
        const item = pick(waits);
        const there = house.ours(item.ev.summary);
        const day = plus(house.today, pick([1, 2, 4, 8]));
        if (there.length === 1 && dayOf(there[0].start) !== day && house.shown() === house.real() && !house.isWaiting && !house.landing.length) house.done(item, day);
      }
      house.pass(pick([1, 5, 12, 31, 31, 31, 65, 400, 1440, 1440, 2880]));
    }
  }
  return settle(house);
}

const SEED = Number(process.env.AWAY_STORM_SEED || 0);
const SECONDS = Number(process.env.AWAY_STORM_SECONDS || 0);
/** As falhas de muitos, numa mensagem só: quantos, e os primeiros. */
const verdict = (bad, total) => assert.equal(bad.length, 0, `${bad.length} de ${total}:\n${bad.slice(0, 12).map(([name, list]) => `${name}\n   ${list.slice(0, 3).join("\n   ")}`).join("\n")}`);

describe("as férias num calendário que falha", { skip: SEED > 0 }, () => {
  for (const [title, kinds] of [
    ["com hora, e a que volta N dias depois de feita", ["timed", "after"]],
    ["de dia todo, a que termina e a manutenção", ["allDay", "ends", "maintenance"]],
    ["duas vezes por semana, de 3 em 3 dias e a de hoje", ["weekly", "starts", "afterToday"]],
  ])
    it(`toda sequência de três datas, sem falha nenhuma: ${title}`, async () => {
      const bad = [];
      const list = sequences(SECONDS ? 5 : 3, 3);
      let total = 0;
      for (const dayBetween of [false, true])
        for (const sequence of list) {
          total++;
          const faults = await inOrder(sequence, kinds, dayBetween);
          if (faults.length) bad.push([`${JSON.stringify(sequence)}${dayBetween ? ", um dia entre cada uma" : ""}`, faults]);
        }
      verdict(bad, total);
    });

  it("milhares de sequências sorteadas, com todas as falhas", async () => {
    const bad = [];
    const end = Date.now() + SECONDS * 1000;
    let seed = 0;
    while (seed < 2000 || (SECONDS && Date.now() < end)) {
      seed++;
      const faults = await storm(seed);
      if (faults.length) bad.push([`AWAY_STORM_SEED=${seed}`, faults]);
    }
    if (SECONDS) console.log(`# ${seed} tempestades`);
    verdict(bad, seed);
  });
});

describe("uma tempestade só, passo a passo", { skip: !SEED }, () => {
  it(`a de número ${SEED}`, async () => {
    const log = [];
    const faults = await storm(SEED, log);
    console.log(log.join("\n"));
    assert.deepEqual(faults, []);
  });
});
