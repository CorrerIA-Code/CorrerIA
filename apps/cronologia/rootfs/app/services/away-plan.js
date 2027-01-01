// As férias sobre uma rotina ou manutenção, só a conta: o original inteiro, as férias de agora e hoje dizem o que deve existir, e, diante do que há, o que
// falta e o que sobra. Nenhum calendário aqui: quem lê, cria e apaga é o integrations/away-calendar.js.
import { parseKind, ymdOf, cleanAway, isoWithOffset } from "./kinds.js";
import { seriesDays, readRule, dayOnly } from "../helpers/recurrence.js";
import { dayOf, msFrom, sameThing, untilTheLast } from "../data/series.js";

const DAY = 86400000;
export const FOREVER = "9999-12-31";

export const addDays = (ymd, n) => {
  const [y, m, d] = ymd.split("-").map(Number);
  return ymdOf(new Date(y, m - 1, d + n));
};
const later = (a, b) => (a > b ? a : b);

/** {start, end} moved to another day at the same time and with the same length (all-day stays all-day). */
export function onDay(start, end, day) {
  if (dayOnly(start)) return { start: day, end: addDays(day, Math.max(1, Math.round((msFrom(end) - msFrom(start)) / DAY) || 1)) };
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
  return { from: a.from, cut: later(a.from, today), back: addDays(a.to, 1) };
}

/** A series that can be paused: a routine or a maintenance that repeats (until a date, not a number of times), by a rule the app can count. */
export const pausable = (raw) => {
  if (!raw.rrule || /(^|;)COUNT=/.test(raw.rrule) || !readRule(raw.rrule)) return false;
  const k = parseKind(raw.description);
  return !!k && (k.kind === "rotina" || k.kind === "manutencao");
};
/** One event that waits for its Feito: a routine that comes back N days after done, a maintenance of one event. */
export const waiting = (raw) => {
  if (raw.rrule) return false;
  const k = parseKind(raw.description);
  return !!k && ((k.kind === "rotina" && !!k.after) || k.kind === "manutencao");
};

// (some calendars change the lines and the spaces)
const text = (v) => String(v || "").replace(/\s+/g, " ").trim();
export const sameText = (a, b) => ["summary", "description", "location"].every((k) => text(a[k]) === text(b[k]));
/** The same event but for the day: the same text, place, time and length. */
export function isTwin(a, b) {
  const { start, end } = onDay(a.start, a.end, dayOf(b.start));
  return sameText(a, b) && msFrom(start) === msFrom(b.start) && msFrom(end) === msFrom(b.end);
}
const firstDays = (e) => String(daysOf(e, dayOf(e.start), FOREVER, 8));
/** What can be the event ev: the same name, kind, person and place, at that time, and on the same days when it repeats. */
export const isAlike = (e, ev) => !e.rrule === !ev.rrule && msFrom(e.start) === msFrom(ev.start) && sameThing(e, ev) && (!e.rrule || firstDays(e) === firstDays(ev));

/** The event to put on a day: look says how it is; with `until`, the series ends on its last day up to there. */
export function eventOn(orig, look, day, until = FOREVER) {
  const rule = until === FOREVER && !orig.fim ? orig.rrule : untilTheLast(orig.rrule, onDay(look.start, look.end, daysOf(orig, day, until).at(-1)).start);
  return {
    summary: look.summary,
    description: look.description,
    ...(look.location ? { location: look.location } : {}),
    ...onDay(look.start, look.end, day),
    ...(rule ? { rrule: rule } : {}),
  };
}

// ------------------------------------------------------------------ one event

/**
 * The day of what waits for its Feito: {dia: its own day, volta: the day back while the vacation takes it there, or ""}. When the vacation no longer takes it:
 * it ended, and its day is the one of the back; or it was cancelled or changed, and it is its own day again, or today. Only what is from today on goes out.
 */
export function dayWanted({ dia, volta }, away, today) {
  const win = window(away, today);
  const covered = (day) => !!win && day >= win.from && day < win.back;
  if (volta && !covered(dia)) [dia, volta] = [today >= volta ? volta : later(dia, today), ""];
  if (covered(dia) && (volta || dia >= today)) volta = win.back;
  return { dia, volta };
}

// ------------------------------------------------------------------ a series

/** The days of a series between two (orig.fora: the ones the person had taken off it; orig.fim: the last one before the person changed it for another). */
export const daysOf = ({ start, rrule, fora = [], fim = FOREVER }, from, until, max) =>
  (seriesDays(start, rrule, { de: from, ate: until < fim ? until : fim, ...(max ? { max: max + fora.length } : {}) }) || []).filter((d) => !fora.includes(d));
const nextDay = (orig, day) => daysOf(orig, day, FOREVER, 1)[0] || "";
/** The last day of a series, by its rule. */
export const lastOf = (e) => (/(^|;)UNTIL=/.test(e.rrule) ? daysOf(e, dayOf(e.start), FOREVER).at(-1) : FOREVER);

/** The days that the vacation takes out of a series, from today on. */
export function daysOut(orig, away, today) {
  const win = window(away, today);
  return win ? daysOf(orig, win.cut, addDays(win.back, -1)) : [];
}

/** The stretches of a series that should exist from today on, in order: [{de, ate}], the days of the vacation between them. */
export function stretches(orig, away, today) {
  const win = window(away, today);
  const parts = daysOut(orig, away, today).length ? [[today, addDays(win.cut, -1)], [win.back, FOREVER]] : [[today, FOREVER]];
  return parts.map(([from, ate]) => ({ de: nextDay(orig, from), ate })).filter((x) => x.de && x.de <= x.ate);
}

/**
 * The pieces there are ({de, ate, corte}: from, until and, when something was asked off them, the first day that no longer counts) against the stretches
 * there should be: {missing: the first stretch to create, or null; surplus: [{piece, from}], where each one has to end; used: [{piece, de, ate}]; spans: what
 * every piece has from today on}. A piece serves a stretch from the first day that the ones before it don't have.
 */
export function compare(orig, pieces, parts, today) {
  const spans = pieces
    .map((piece) => ({ piece, de: nextDay(orig, later(piece.de, today)), ate: [piece.ate || FOREVER, piece.corte ? addDays(piece.corte, -1) : FOREVER].sort()[0] }))
    .filter((x) => x.de && x.de <= x.ate);
  const out = { missing: null, surplus: [], used: [], spans };
  const free = new Set(spans);
  for (const part of parts) {
    let day = part.de;
    while (day && day <= part.ate) {
      const from = day;
      const best = [...free].filter((x) => x.de === from).sort((a, b) => (a.ate < b.ate ? 1 : -1))[0];
      if (!best) {
        out.missing ||= { de: day, ate: part.ate };
        break;
      }
      free.delete(best);
      out.used.push(best);
      const beyond = part.ate === FOREVER ? "" : nextDay(orig, addDays(part.ate, 1));
      if (beyond && beyond <= best.ate) out.surplus.push({ piece: best.piece, from: beyond });
      day = best.ate === FOREVER ? "" : nextDay(orig, addDays(best.ate, 1));
    }
  }
  for (const x of free) out.surplus.push({ piece: x.piece, from: x.de });
  return out;
}

/** Nothing of the piece is before the day where it ends: the whole series goes. */
export const isWhole = (orig, piece) => nextDay(orig, piece.de) >= piece.corte;
