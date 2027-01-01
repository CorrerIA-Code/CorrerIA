// O que as Férias leem e põem nos calendários de fora (integrations/away-calendar.js): o dia e a hora de um evento, o que pausa, o que espera o Feito, e
// criar um evento sabendo o uid dele. O Home Assistant não diz o uid do que cria: é o único novo, igual ao pedido, na leitura de logo depois. O módulo só
// apaga pelo uid que anotou: o nome e o dia não dizem se um compromisso é dele ou da pessoa.
import { parseKind, ymdOf, cleanAway, isoWithOffset } from "../services/kinds.js";
import { toHAEvent } from "../helpers/events.js";
import { NO_ANSWER } from "../data/bring-back.js";
import { msFrom, dayOf, sameThing } from "../data/series.js";

const DAY = 86400000;
export const F = { CREATE: 1, DELETE: 2, UPDATE: 4 };
const YMD = /^\d{4}-\d{2}-\d{2}$/;

export { dayOf };
export const addDays = (ymd, n) => {
  const [y, m, d] = ymd.split("-").map(Number);
  return ymdOf(new Date(y, m - 1, d + n));
};

/** {start, end} moved to another day at the same time and with the same length (all-day stays all-day). */
export function onDay(start, end, day) {
  if (YMD.test(String(start))) return { start: day, end: addDays(day, Math.max(1, Math.round((msFrom(end) - msFrom(start)) / DAY) || 1)) };
  const s = new Date(start);
  const [y, m, d] = day.split("-").map(Number);
  const ns = new Date(y, m - 1, d, s.getHours(), s.getMinutes(), s.getSeconds());
  return { start: isoWithOffset(ns), end: isoWithOffset(new Date(ns.getTime() + Math.max(0, new Date(end) - s))) };
}

/**
 * What the vacation asks of the calendars on `today`: {from, cut, back} (days AAAA-MM-DD; cut: from where days are taken
 * out, never before today; back: the day after), or null when no vacation is ahead.
 */
export function window(away, today) {
  const a = cleanAway(away);
  if (!a || a.to < today) return null;
  return { from: a.from, cut: a.from > today ? a.from : today, back: addDays(a.to, 1) };
}

/** A series that can be paused: a routine or a maintenance that repeats (until a date, not a number of times). */
export const pausable = (raw) => {
  if (!raw.rrule || /(^|;)COUNT=/.test(raw.rrule)) return false;
  const k = parseKind(raw.description);
  return !!k && (k.kind === "rotina" || k.kind === "manutencao");
};
/** One event that waits for its Feito: a routine that comes back N days after done, a maintenance of one event. */
export const waiting = (raw) => {
  if (raw.rrule) return false;
  const k = parseKind(raw.description);
  return !!k && ((k.kind === "rotina" && !!k.after) || k.kind === "manutencao");
};

/** Of these, what can be the event ev: the same thing (name, kind, person, place), at that time, a series or not like it. One of each uid. */
export const alike = (list, ev) =>
  [...new Map(list.filter((e) => e.uid && !e.rrule === !ev.rrule && msFrom(e.start) === msFrom(ev.start) && sameThing(e, ev)).map((e) => [e.uid, e])).values()];

const text = (v) => String(v || "").replace(/\r\n?/g, "\n").trim();
/** The same event but for the day: the same text, place, time and length. */
export function twins(a, b) {
  const { start, end } = onDay(a.start, a.end, dayOf(b.start));
  return ["summary", "description", "location"].every((k) => text(a[k]) === text(b[k])) && msFrom(start) === msFrom(b.start) && msFrom(end) === msFrom(b.end);
}

export class AwayEvents {
  /**
   * ha: {send}; store: {data, save}; tracked: Map(cal -> {events}); features(cal): flags; platform(cal): Promise of the integration ("google",
   * "local_calendar"…) or null; log; refresh(cal): read again; refeito(cal, uid, ev): the event uid was put again as ev, with another uid (its Como
   * se faz goes with it); ler(cal, days): the events around those days, asked now; espera(ms): the wait for the calendar to show what was made.
   */
  constructor({ ha, store, tracked, features, platform, log, refresh = () => {}, refeito: redone = () => {}, ler: read = async (cal) => this.events(cal), later = (fn, ms) => setTimeout(fn, ms), espera: waits = (ms) => new Promise((ok) => setTimeout(ok, ms)) }) {
    Object.assign(this, { ha, store, tracked, features, platform, log, refresh, refeito: redone, ler: read, later, espera: waits });
    this.running = null;
    // "cal|uid" changed in the last minutes: the events read may still show them as they were (the calendar answers late)
    this.recent = new Map();
  }

  touch(cal, uid, now = Date.now()) {
    this.recent.set(`${cal}|${uid}`, now);
  }

  fresh(cal, uid, now = Date.now()) {
    const at = this.recent.get(`${cal}|${uid}`);
    if (at != null && now - at < 3 * 60000) return false;
    this.recent.delete(`${cal}|${uid}`);
    return true;
  }

  events(cal) {
    const t = this.tracked().get(cal);
    return (t && t.events) || [];
  }

  get state() {
    const d = this.store.data;
    if (!d.away_cal || typeof d.away_cal !== "object") d.away_cal = { splits: [], moved: [] };
    if (!Array.isArray(d.away_cal.splits)) d.away_cal.splits = [];
    if (!Array.isArray(d.away_cal.moved)) d.away_cal.moved = [];
    return d.away_cal;
  }

  /** One of those that could be the event of a note (duvida: their uids) is no longer there: the person settled it. */
  settled(note, many) {
    const not = this.others(note);
    return (note.duvida || []).some((uid) => !many.includes(uid) && !not.includes(uid));
  }

  /** The uids that the other notes have: none of them is what this note looks for. */
  others(note) {
    const { splits, moved } = this.state;
    return [...splits, ...moved].filter((x) => x !== note && x.cal === note.cal).flatMap((x) => [x.uid, x.novo, x.sobrou, ...(x.partes || [])].filter(Boolean));
  }

  /** A note put something like this event there, and its uid isn't known yet (the calendar didn't answer, or doesn't show it). */
  awaited(cal, ev, note = null) {
    const waits = (x) => (x.criando ? x.criando.start : x.havia && !x.novo && !x.duvida ? x.next || x.to : "");
    return [...this.state.splits, ...this.state.moved].some((x) => x !== note && x.cal === cal && waits(x) && alike([{ ...ev, uid: "?" }], { ...x, start: waits(x) }).length > 0);
  }

  /**
   * The uids around the day where ev is going to be put. Always before anything changes: a calendar that can't be read now, or an equal one of another note
   * still without its uid (the two would be taken for one another), is an error, and the next run tries again.
   */
  async had(cal, ev, note = null) {
    if (this.awaited(cal, ev, note)) throw new Error("um igual a este ainda espera a resposta do calendário");
    return [...new Set((await this.ler(cal, [dayOf(ev.start)])).map((e) => e.uid).filter(Boolean))];
  }

  /** What was asked (ev) and was not there before (had): one event of each uid, a series by its first time; null when the calendar can't be read now. */
  async made(cal, ev, had) {
    try {
      const list = await this.ler(cal, [dayOf(ev.start)]);
      return alike(list, ev).filter((e) => !had.includes(e.uid) && !list.some((x) => x.uid === e.uid && msFrom(x.start) < msFrom(e.start)));
    } catch (err) {
      this.log.warn(`Férias: não li ${cal} depois de mudar ${ev.summary}: ${err.message}`);
      return null;
    }
  }

  /**
   * What a note asked and nobody answered (criando): {uid, entrou} as in put, or null when the calendar can't be read now. It came after: a single one is it
   * when it is the same in everything; one of the person, alike, leaves the doubt (uid "").
   */
  async came(note, as) {
    const { start, havia } = note.criando;
    const found = await this.made(note.cal, { ...as, start }, [...havia, ...this.others(note)]);
    return found && { uid: found.length === 1 && twins(as, found[0]) ? found[0].uid : "", entrou: found.length > 0 };
  }

  /**
   * Puts ev in the calendar: {uid, entrou}. uid: of the only new event that is what was asked; "" when the calendar doesn't show it yet, or shows two.
   * entrou: false when nobody answered and it isn't there (it may still come). Refused: the error goes up.
   */
  async put(cal, ev, had) {
    let answered = true;
    try {
      await this.ha.send({ type: "calendar/event/create", entity_id: cal, event: toHAEvent(ev) });
    } catch (err) {
      if (!NO_ANSWER.has(err.code)) throw err;
      answered = false;
      this.log.warn(`Férias: sem resposta ao pôr ${ev.summary} em ${dayOf(ev.start)}: ${err.message}`);
    }
    for (let n = 0; n < 5; n++) {
      if (n) await this.espera(300 * n);
      const found = await this.made(cal, ev, had);
      if (!found) break; // the next run looks again
      if (found.length) return { uid: found.length === 1 ? found[0].uid : "", entrou: answered || found.length === 1 };
    }
    return { uid: "", entrou: answered };
  }

  /** Takes off the event with this uid, which is always one that the module made or noted. */
  takeOff(cal, uid, which = {}) {
    return this.ha.send({ type: "calendar/event/delete", entity_id: cal, uid, ...which });
  }
}
