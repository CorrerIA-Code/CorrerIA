// Keeps the events of every visible calendar for the ranges the screens show.
// Each range ("window") holds one live subscription per calendar
// (calendar/event/subscribe); when Home Assistant is older and has no such
// command, it falls back to reading the events every few minutes.
import { parseWhen, addDays, startOfDay, isoLocal, ymd } from "../helpers/util.js";
import { parseKind, occurrenceKey } from "../../../rootfs/app/services/kinds.js";

const MAX_WINDOWS = 4;
const POLL_MS = 5 * 60 * 1000;
/**
 * Each window also holds the 62 days before the range: a routine that comes back N days after done (up to 60) shows on the day it is due again, from
 * the event of the day it was done (_afterDueEvents). Before, that look back was a window of its own for each range, and with the screens' windows
 * they were more than MAX_WINDOWS: they pushed each other out before loading and the Calendário lost its events.
 */
export const BACK_DAYS = 62;
/**
 * A window used in the last seconds (by the screen shown now) is never dropped, even past MAX_WINDOWS: with more ranges on one screen than that,
 * they dropped each other on every render and never loaded.
 */
const KEEP_MS = 10000;

/** Event as the screens use it. */
export function toEvent(cal, raw) {
  const start = parseWhen(raw.start);
  const end = parseWhen(raw.end);
  const allDay = raw.all_day != null ? !!raw.all_day : /^\d{4}-\d{2}-\d{2}$/.test(raw.start);
  return {
    key: occurrenceKey(cal, raw),
    kind: parseKind(raw.description),
    cal,
    uid: raw.uid || null,
    rid: raw.recurrence_id || null,
    rrule: raw.rrule || null,
    summary: raw.summary || "(sem título)",
    description: raw.description || "",
    location: raw.location || "",
    allDay,
    start,
    end: end > start ? end : addDays(start, allDay ? 1 : 0),
    raw,
  };
}

/**
 * O evento do id que as ferramentas do CorrerIA dão (occurrenceKey: calendário|uid|quando), lido agora. Se a hora ou o dia mudou, o mesmo evento, o
 * mais perto; null: não está mais no calendário. quando é o começo ou a vez da série (a do Google acaba nela).
 */
export async function eventFromId(api, id, now = new Date()) {
  const [i, f] = [id.indexOf("|"), id.lastIndexOf("|")];
  if (i < 1 || f <= i) return null;
  const when = id.slice(f + 1);
  const m = /(\d{4})-?(\d{2})-?(\d{2})(?:T[\d:.]+(?:Z|[+-][\d:]+)?)?$/.exec(when);
  const day = m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : startOfDay(now);
  // o que este app recriou ou levou para outro calendário tem outro uid
  const { entity_id: cal, uid } = await api.currentEvent(id.slice(0, i), id.slice(i + 1, f));
  const finds = async (src, until) => {
    const { events } = await api.listEvents(cal, isoLocal(src), isoLocal(until));
    const dele = events.filter((e) => (e.uid || e.summary) === uid).map((e) => toEvent(cal, e));
    const was = dele.find((e) => e.key === `${cal}|${uid}|${when}`);
    return was || dele.sort((a, b) => Math.abs(a.start - day) - Math.abs(b.start - day))[0] || null;
  };
  return (await finds(addDays(day, -1), addDays(day, 2))) || finds(addDays(day, -60), addDays(day, 400));
}

export class EventStore {
  constructor(api, onChange) {
    this.api = api;
    this.onChange = onChange;
    this.windows = [];
    this.calendars = [];
    this.noSubscribe = false;
    this.version = 0;
  }

  /** The calendars that should be loaded (the visible ones). */
  setCalendars(ids) {
    const next = [...new Set(ids)].sort();
    if (next.join() === this.calendars.join()) return;
    this.calendars = next;
    for (const w of this.windows) this._syncWindow(w);
  }

  /** Make sure [start, end) is loaded; returns true when it already was. */
  ensure(start, end) {
    // Covered with the BACK_DAYS before it too (a window that starts later does not have the routines done then)
    const w = this._covering(addDays(startOfDay(start), -BACK_DAYS), end);
    if (w) {
      w.used = Date.now();
      return w.cals.size > 0 && [...w.cals.values()].every((c) => c.loaded);
    }
    const ws = {
      start: addDays(startOfDay(start), -BACK_DAYS),
      end: addDays(startOfDay(end), 8),
      cals: new Map(),
      used: Date.now(),
    };
    this.windows.push(ws);
    this._syncWindow(ws);
    this._gc();
    return false;
  }

  /** Events overlapping [start, end) from the loaded ranges. */
  query(start, end, ids = this.calendars) {
    const w = this._covering(start, end);
    const out = [];
    if (!w) return out;
    for (const id of ids) {
      const c = w.cals.get(id);
      if (!c) continue;
      for (const e of c.events) if (e.start < end && e.end > start) out.push(e);
    }
    return out.sort((a, b) => a.start - b.start || Number(b.allDay) - Number(a.allDay) || a.summary.localeCompare(b.summary, "pt-BR"));
  }

  loading(start, end) {
    const w = this._covering(start, end);
    return !w || [...w.cals.values()].some((c) => !c.loaded);
  }

  errors() {
    const out = new Map();
    for (const w of this.windows) for (const [id, c] of w.cals) if (c.error) out.set(id, c.error);
    return out;
  }

  /** O que já foi lido de um calendário, nas leituras em que o evento uid está: os uids e os trechos de dias, [de, até). */
  lidos(id, uid) {
    const readItems = this.windows.map((w) => [w, w.cals.get(id)]).filter(([, c]) => c && c.loaded && !c.error && c.events.some((e) => e.uid === uid));
    return { uids: new Set(readItems.flatMap(([, c]) => c.events.map((e) => e.uid))), dias: readItems.map(([w]) => [w.start, w.end]) };
  }

  /** After a change made here, refresh calendars that are read by polling. */
  refresh(entityId) {
    for (const w of this.windows) {
      const c = w.cals.get(entityId);
      if (c && c.poll) this._fetch(w, entityId, c);
    }
  }

  /** After reconnecting: the subscriptions come back on their own; polled ones are read again. */
  reloadAll() {
    for (const w of this.windows) for (const [id, c] of w.cals) if (c.poll) this._fetch(w, id, c);
  }

  dispose() {
    for (const w of this.windows) for (const [id] of w.cals) this._drop(w, id);
    this.windows = [];
  }

  // ---------------------------------------------------------------- internals

  _covering(start, end) {
    let best = null;
    for (const w of this.windows) if (w.start <= start && w.end >= end && (!best || w.end - w.start < best.end - best.start)) best = w;
    return best;
  }

  _changed() {
    this.version++;
    this.onChange();
  }

  _syncWindow(w) {
    for (const id of this.calendars) if (!w.cals.has(id)) this._add(w, id);
    for (const id of [...w.cals.keys()]) if (!this.calendars.includes(id)) this._drop(w, id);
  }

  _add(w, id) {
    const c = { events: [], loaded: false, error: null, unsub: null, poll: null };
    w.cals.set(id, c);
    const start = isoLocal(w.start);
    const end = isoLocal(w.end);
    if (this.noSubscribe) return this._startPolling(w, id, c);
    c.unsub = this.api
      .subscribeEvents(id, start, end, (ev) => {
        if (!w.cals.has(id)) return;
        if (ev && Array.isArray(ev.events)) {
          c.events = ev.events.map((raw) => toEvent(id, raw));
          c.error = null;
        } else c.error = "Não deu para ler os compromissos agora";
        c.loaded = true;
        this._changed();
      })
      .catch((err) => {
        if (err && err.code === "unknown_command") {
          // Home Assistant without live calendar updates: read every few minutes.
          this.noSubscribe = true;
          return this._startPolling(w, id, c);
        }
        c.loaded = true;
        c.error = (err && err.message) || "Não deu para ler este calendário";
        this._changed();
        return null;
      });
  }

  _startPolling(w, id, c) {
    this._fetch(w, id, c);
    c.poll = setInterval(() => this._fetch(w, id, c), POLL_MS);
    return null;
  }

  async _fetch(w, id, c) {
    try {
      const res = await this.api.listEvents(id, isoLocal(w.start), isoLocal(w.end));
      if (!w.cals.has(id)) return;
      c.events = (res.events || []).map((raw) => toEvent(id, raw));
      c.error = null;
    } catch (err) {
      c.error = err.message;
    }
    c.loaded = true;
    this._changed();
  }

  _drop(w, id) {
    const c = w.cals.get(id);
    if (!c) return;
    w.cals.delete(id);
    if (c.poll) clearInterval(c.poll);
    if (c.unsub) Promise.resolve(c.unsub).then((f) => typeof f === "function" && f()).catch(() => {});
  }

  _gc() {
    if (this.windows.length <= MAX_WINDOWS) return;
    const now = Date.now();
    this.windows.sort((a, b) => b.used - a.used);
    const keep = [];
    const drop = [];
    for (const w of this.windows) (keep.length < MAX_WINDOWS || now - w.used < KEEP_MS ? keep : drop).push(w);
    this.windows = keep;
    for (const w of drop) for (const [id] of w.cals) this._drop(w, id);
  }
}

/** Events that touch the day `d` (all-day end is exclusive). */
export function eventsOfDay(events, d) {
  const a = startOfDay(d);
  const b = addDays(a, 1);
  return events.filter((e) => e.start < b && e.end > a).map((e) => onDay(e, a));
}

/**
 * A seguir: the first of a list in order of start and every other one starting at the same minute (all the calendars: two people with something at
 * 18:00 are both A seguir).
 */
export function atSameStart(sorted, startOf = (e) => e.start) {
  const first = sorted && sorted[0];
  if (!first) return [];
  const min = (e) => Math.floor(+startOf(e) / 60000);
  return sorted.filter((e) => min(e) === min(first));
}

/**
 * An event of several days (a hotel stay, a trip): Feito is marked day by day. Only plain events (not a model,
 * a task of the ResolvIA or a bill), all day or 24 hours or more; one that just crosses midnight is one thing.
 */
export function multiDay(e) {
  if (e.kind || e.todo || e.gerencia || e.movedDone) return false;
  const last = e.allDay ? addDays(startOfDay(e.end), -1) : startOfDay(new Date(e.end.getTime() - 1));
  return last > startOfDay(e.start) && (e.allDay || e.end - e.start >= 86400000);
}

/** The event as it stands on a day: one of several days is a copy with the key of that day (key|AAAA-MM-DD). */
export function onDay(e, d) {
  if (!multiDay(e)) return e;
  const day = ymd(d);
  return { ...e, key: `${e.key}|${day}`, day };
}

/**
 * O que cabe num bloco da grade de horas com h px de altura. hora: a hora embaixo do nome; nome: as linhas do nome com ela (uma até uma hora, duas
 * num bloco mais alto); so: as do nome sozinho, num bloco estreito (vários lado a lado, a Semana no celular). Letra de 12 px, em linhas de 14,4; 9
 * px são do respiro e da borda.
 */
export function blockRows(h) {
  const rows = (rest, max) => Math.max(1, Math.min(max, Math.floor((h - 9 - rest) / 14.4)));
  return { hora: h >= 34, nome: rows(13.2, 2), so: rows(0, 6) };
}

/** Side-by-side columns for overlapping timed events of one day. */
export function layoutDay(events, day) {
  const a = startOfDay(day).getTime();
  const b = a + 86400000;
  const items = events
    .filter((e) => !e.allDay)
    // a short event (a 15-minute dose) takes at least half an hour on the grid, so its name fits
    .map((e) => ({ e, s: Math.max(e.start.getTime(), a), t: Math.min(Math.max(e.end.getTime(), e.start.getTime() + 30 * 60000), b) }))
    .sort((x, y) => x.s - y.s || y.t - x.t);
  const out = [];
  let cluster = [];
  let clusterEnd = -1;
  const flush = () => {
    const lanes = [];
    for (const it of cluster) {
      let lane = lanes.findIndex((end) => end <= it.s);
      if (lane < 0) {
        lane = lanes.length;
        lanes.push(it.t);
      } else lanes[lane] = it.t;
      it.lane = lane;
    }
    for (const it of cluster) out.push({ ...it, lanes: lanes.length });
    cluster = [];
  };
  for (const it of items) {
    if (cluster.length && it.s >= clusterEnd) flush();
    cluster.push(it);
    clusterEnd = Math.max(clusterEnd, it.t);
  }
  if (cluster.length) flush();
  return out.map((it) => ({ event: it.e, top: (it.s - a) / 3600000, height: (it.t - it.s) / 3600000, lane: it.lane, lanes: it.lanes }));
}
