// Modo férias nos calendários fora do Home Assistant (Google, CalDAV, Outlook…), que avisam no celular sozinhos: a rotina ou manutenção que se repete fica sem
// os dias das férias, e o que espera o Feito vai para o dia da volta. Encerrar, cancelar ou mudar as datas ajusta. O calendário do próprio Home Assistant
// (local) não avisa no celular: fica como está (o app já esconde as férias).
//
// Cada um tem uma anotação (store.data.away_cal) com o original inteiro (orig) e os pedaços que o módulo conhece pelo uid (pecas). O que deve existir é uma
// conta (services/away-plan.js). Cada passada lê o calendário, compara e dá um passo só: cria o que falta e, só depois de ver o novo, apaga o que sobra. O
// calendário pode recusar, não responder tendo feito, ou demorar a mostrar: a resposta só vai para o log, e quem decide é a leitura. O que já se mandou apagar
// não conta mais, mesmo que continue lá; o que se pediu só conta quando aparece. Só sai do calendário o que tem o uid anotado: na dúvida fica, e a tela diz (sobras).
import { ymdOf } from "../services/kinds.js";
import { toHAEvent } from "../helpers/events.js";
import { dayOf, msFrom, sameThing } from "../data/series.js";
import { FOREVER, addDays, compare, dayWanted, daysOf, daysOut, eventOn, isAlike, isTwin, isWhole, lastOf, onDay, pausable, sameText, stretches, waiting, window } from "../services/away-plan.js";

export { window, onDay, dayOf, pausable, waiting };

const MIN = 60000;
// the Home Assistant's own calendar: no alert on the phone, nothing to change
const LOCAL = new Set(["local_calendar"]);
const F = { CREATE: 1, DELETE: 2, UPDATE: 4 };
/** How long what was asked may still show up, or what went may still be there. */
const HOLD = 60 * MIN;
/** What was made or changed a moment ago: the calendar may not show it yet. */
const JUST_MADE = 10 * MIN;
/** Asking again waits a little more each time. */
const WAITS = [10, 20, 40, 60];
const waitOf = (times) => WAITS[Math.min(times, WAITS.length) - 1] * MIN;
const STEPS = 24;
const MAX_ASKS = 8;
const TRIES = 4;

const OVER = "over";
/** By when they start: the text says it when both have the same offset (a calendar has thousands of times). */
const byTime = ({ start: a }, { start: b }) => (a.slice(19) !== b.slice(19) ? msFrom(a) - msFrom(b) : a < b ? -1 : a > b ? 1 : 0);
const looks = (e) => ({ summary: e.summary || "", description: e.description || "", location: e.location || "" });
const original = (e) => ({ ...looks(e), start: e.start, end: e.end });
/** How it is now: as the person left it, when it was changed by hand since. */
const lookOf = (note) => note.como || note.orig;
const age = (since, now) => now.getTime() - Date.parse(since || 0);
/** The events of each uid, in order. */
const byUid = (events) => {
  const out = new Map();
  for (const e of events.filter((x) => x.uid)) out.has(e.uid) ? out.get(e.uid).push(e) : out.set(e.uid, [e]);
  for (const list of out.values()) list.sort(byTime);
  return out;
};

export class AwayCal {
  /**
   * ha: {send}; store: {data, save, flush}; tracked: Map(cal -> {events}); features(cal): flags; platform(cal): Promise of the integration ("google",
   * "local_calendar"…) or null; log; refresh(cal): read again; refeito(cal, uid, ev): the event uid was put again as ev, with another uid (its Como
   * se faz goes with it); ler(cal, days): the events around those days, asked now; espera(ms): the wait for the calendar to show what was made.
   */
  constructor({ ha, store, tracked, features, platform, log, refresh = () => {}, refeito: redone = () => {}, ler: read = async (cal) => this.events(cal), later = (fn, ms) => setTimeout(fn, ms), espera: waits = (ms) => new Promise((ok) => setTimeout(ok, ms)) }) {
    Object.assign(this, { ha, store, tracked, features, platform, log, refresh, refeito: redone, ler: read, later, espera: waits });
    this.running = null;
    // "cal|uid" → {what, at, times, ok}: what was last asked of it (the day), when, how many times, and if the calendar said yes
    this.recent = new Map();
    this.sent = 0;
  }

  events(cal) {
    const t = this.tracked().get(cal);
    return (t && t.events) || [];
  }

  get state() {
    const d = this.store.data;
    if (!d.away_cal || typeof d.away_cal !== "object") d.away_cal = { splits: [], moved: [] };
    for (const k of ["splits", "moved"]) if (!Array.isArray(d.away_cal[k])) d.away_cal[k] = [];
    return d.away_cal;
  }

  /** One at a time (a change of the dates while one runs waits for it, then runs once more). */
  sync(now = () => new Date()) {
    const run = () => this.syncNow(typeof now === "function" ? now() : now).catch((err) => this.log.warn(`Férias nos calendários: ${err.message}`));
    this.running = (this.running || Promise.resolve()).then(run);
    return this.running;
  }

  /** The calendars that alert on the phone by themselves and let the app take events off and put new ones. */
  async calendars() {
    const out = [];
    for (const [cal, t] of this.tracked()) {
      const f = this.features(cal);
      if (!(f & F.CREATE) || !(f & F.DELETE) || !t || !t.events || !t.events.length) continue;
      const p = await this.platform(cal);
      if (p && !LOCAL.has(p)) out.push(cal);
    }
    return out;
  }

  /** True: something changed. */
  async syncNow(now = new Date()) {
    const today = ymdOf(now);
    const win = window(this.store.data.app.away, today);
    const st = this.state;
    const before = JSON.stringify(st);
    let again = false;
    const settle = async (list, note, isNew) => {
      const sent = this.sent;
      if ((await this.settle(list, note, { now, today })) === OVER) st[list] = st[list].filter((x) => x !== note);
      // the dates changed, or it isn't there yet: another look in a moment
      if (this.sent > sent && ((win && !isNew) || (note.pedidos || []).length)) again = true;
    };
    for (const list of ["splits", "moved"])
      for (const note of [...st[list]]) {
        if (!this.events(note.cal).length) continue; // not read yet
        if (!note.pecas) this[list === "splits" ? "upgradeSeries" : "upgradeDay"](note);
        await settle(list, note, false);
      }
    if (win)
      for (const cal of await this.calendars())
        for (const [list, note] of this.taken(cal, win, today)) {
          st[list].push(note);
          await settle(list, note, true);
        }
    const changed = JSON.stringify(st) !== before;
    if (changed) this.store.save();
    if (again) this.later(() => this.sync(), 8000);
    return changed;
  }

  // ------------------------------------------------------------------ the notes

  /** The uids that the notes of a calendar have (and the ones that could be one of theirs). */
  known(cal) {
    return new Set([...this.state.splits, ...this.state.moved].filter((n) => n.cal === cal).flatMap((n) => (n.pecas || []).flatMap((p) => [p.uid, ...(p.quem || [])])));
  }

  /** What the vacation takes and no note has yet: [list, new note]. */
  *taken(cal, win, today) {
    const isIn = (e) => dayOf(e.start) >= win.cut && dayOf(e.start) < win.back;
    for (const [uid, all] of byUid(this.events(cal))) {
      const times = all.filter((e) => e.rrule);
      const first = times[0] || all[0];
      if (!(times.length ? times : [first]).some(isIn) || !(pausable(first) || waiting(first)) || this.known(cal).has(uid)) continue;
      if (this.asksOf(cal, first).some((x) => !x.havia.includes(uid))) continue; // it may be what a note asked for
      const day = dayOf(first.start);
      if (!first.rrule) yield ["moved", { cal, orig: original(first), dia: day, volta: "", pecas: [{ uid, de: day, dias: [day] }], at: "" }];
      else {
        const orig = { ...original(first), rrule: first.rrule };
        const there = new Set(times.map((e) => dayOf(e.start)));
        const fora = daysOf(orig, today, dayOf(times.at(-1).start)).filter((d) => !there.has(d));
        yield ["splits", { cal, uid, orig: { ...orig, ...(fora.length ? { fora } : {}) }, pecas: [{ uid, de: day, regra: first.rrule }], at: "" }];
      }
    }
  }

  /** A note of the version before this one, without any uid: the only event it can be; of more, nobody knows. */
  upgradeDay(note) {
    const to = dayOf(note.to);
    const old = this.state.moved.filter((x) => !x.pecas && x.cal === note.cal && x.summary === note.summary && dayOf(x.to) === to);
    const may = this.mayBe(note.cal, (e) => e.summary === note.summary && waiting(e) && dayOf(e.start) === to);
    const dia = dayOf(note.from);
    const e = may[0] || { ...note, start: note.from, end: note.from };
    Object.assign(note, { orig: { ...looks(e), ...onDay(e.start, e.end, dia) }, dia, volta: to, pecas: [this.pieceOf(may, old.length, { de: to, dias: [to] })] });
  }

  /**
   * The same for a series: the days taken out (starts) and the one of the day back (next). The days that are in neither are of other series, which that version
   * left without a note: when the vacation takes them, they get one of their own.
   */
  upgradeSeries(note) {
    const next = note.next ? dayOf(note.next) : "";
    const old = this.state.splits.filter((x) => !x.pecas && x.cal === note.cal && x.summary === note.summary && x.next && dayOf(x.next) === next);
    const may = this.mayBe(note.cal, (e) => e.uid !== note.uid && e.rrule && dayOf(e.start) === next && sameThing(e, note));
    const out = note.starts.map(dayOf);
    const { start, end } = may[0] || (byUid(this.events(note.cal)).get(note.uid) || []).find((e) => e.rrule) || this.noted(note);
    // (the rule of the note may be the one of a piece already cut)
    note.orig = { ...looks(note), ...onDay(start, end, out[0] || next), rrule: (may[0] || note).rrule };
    const fora = daysOf(note.orig, out[0] || next, next ? addDays(next, -1) : out.at(-1)).filter((d) => !out.includes(d));
    if (fora.length) note.orig.fora = fora;
    note.pecas = next ? [this.pieceOf(may, old.length, { de: next, ate: may[0] ? lastOf(may[0]) : FOREVER, regra: (may[0] || {}).rrule })] : [];
  }

  /** One time of a series of the version before, with nothing of it in the calendar: its end0 is the one of a day that may no longer be in the note. */
  noted({ starts, end0 }) {
    const start = starts.filter((s) => msFrom(s) < msFrom(end0)).at(-1) || starts[0];
    const end = dayOf(end0) === end0 ? end0 : onDay(end0, end0, dayOf(start)).start;
    return { start, end: msFrom(end) > msFrom(start) ? end : onDay(end, end, addDays(dayOf(start), 1)).start };
  }

  /** The first event of each uid that passes, and that no note has. */
  mayBe(cal, passes) {
    const known = this.known(cal);
    return [...byUid(this.events(cal))].filter(([uid]) => !known.has(uid)).map(([, list]) => list[0]).filter(passes);
  }

  /** found: what the piece may be, for `asked` of them. Too many: {uid: "", quem: their uids}. */
  pieceOf(found, asked, piece) {
    return found.length && found.length <= asked ? { uid: found[0].uid, ...piece } : { uid: "", quem: found.map((e) => e.uid), ...piece };
  }

  // ------------------------------------------------------------------ a pass: read, compare, one step

  async settle(list, note, ctx) {
    for (let n = 0, tries = 0; n < STEPS; n++) {
      if (note.dia) {
        Object.assign(note, dayWanted(note, this.store.data.app.away, ctx.today));
        const want = note.volta || note.dia;
        if (!note.pecas.some((p) => !p.sai && p.de === want)) note.criando = want;
      }
      const sent = this.sent;
      let step;
      try {
        step = await this[list === "splits" ? "seriesStep" : "dayStep"](note, await this.look(note, ctx.today), ctx);
      } catch (err) {
        this.log.warn(`Férias: não consegui ajustar ${lookOf(note).summary}: ${err.message}`);
        break;
      }
      if (step === OVER) return OVER;
      if (this.sent > sent) tries = TRIES;
      if (step) continue;
      // just asked: the calendar takes a moment to show it
      if (!note.pedidos || tries <= 0) break;
      await this.espera(300 * (TRIES - --tries));
    }
    this.keepOld(list, note, ctx.today);
    return "";
  }

  /** The events by uid: the ones already read and, around the days that matter to the note, what the calendar says now. */
  async look(note, today) {
    const events = this.events(note.cal);
    const days = new Set((note.pedidos || []).filter((x) => x.ev).map((x) => dayOf(x.ev.start)));
    if (note.dia) for (const day of [note.volta || note.dia, ...note.pecas.flatMap((p) => (p.foi ? [] : p.dias || [p.de]))]) days.add(day);
    else {
      const { missing } = compare(note.orig, note.pecas, stretches(note.orig, this.store.data.app.away, today), today);
      if (missing) days.add(missing.de);
      // (its next day may be too far to be among the ones already read)
      for (const p of note.pecas) if (p.corte || !events.some((e) => e.uid === p.uid)) days.add(p.corte > today ? p.corte : p.de > today ? p.de : today);
    }
    const read = days.size ? await this.ler(note.cal, [...days]) : [];
    const near = new Set([...days].flatMap((d) => [addDays(d, -1), d, addDays(d, 1)]));
    const known = [...this.eventsOf(note, read.map((e) => e.uid)).values()].flat().filter((e) => !near.has(dayOf(e.start)));
    return byUid([...new Map([...known, ...read].map((e) => [`${e.uid}|${e.start}`, e])).values()]);
  }

  /** The events already read of the pieces of a note (and of these uids), by uid. */
  eventsOf(note, more = []) {
    const uids = new Set([...note.pecas.flatMap((p) => [p.uid, ...(p.quem || [])]), ...more]);
    return byUid(this.events(note.cal).filter((e) => uids.has(e.uid)));
  }

  /** The uids of a piece that are in the calendar. */
  uidsIn(piece, view) {
    return (piece.uid ? [piece.uid] : piece.quem).filter((u) => view.has(u));
  }

  /** What nobody knows which one is: the person settles it by taking one of them off. True: done since the last look. */
  isSettled(piece, view) {
    const was = piece.quem.length;
    piece.quem = this.uidsIn(piece, view);
    return piece.quem.length < was;
  }

  /** Taken off (or done) by hand: the note goes. A moment after a change, or still among what was read, the calendar may just not show it yet. */
  vanished(note, now) {
    const isThere = [...this.eventsOf(note).keys()].some((uid) => note.pecas.some((p) => !p.sai && !p.corte && p.uid === uid));
    return age(note.at, now) > JUST_MADE && !isThere ? OVER : false;
  }

  /** What was asked and is there now becomes a piece. True: a new one. */
  adopt(note, view, now, as) {
    for (const ask of (note.pedidos || []).filter((x) => x.ev)) {
      const known = this.known(note.cal);
      const fresh = [...view].filter(([uid, [first]]) => !known.has(uid) && !this.recent.has(`${note.cal}|${uid}`) && !ask.havia.includes(uid) && isAlike(first, ask.ev)).map(([, [first]]) => first);
      const twins = fresh.filter((e) => isTwin(ask.ev, e));
      // the calendar said yes, and only one that is not quite the same showed up: it changed the text
      const found = twins.length || !ask.ok || age(ask.em, now) < HOLD ? twins : fresh;
      if (!found.length) continue;
      const asks = this.asksOf(note.cal, ask.ev);
      note.pecas.push(this.pieceOf(found, asks.length, as(found[0])));
      note.pedidos = note.pedidos.filter((x) => x !== ask);
      // it answers one request only, and nobody knows which one: another may still come (sobra), but nothing waits for it
      for (const x of asks) {
        x.havia.push(found[0].uid);
        x.ok = false;
        if (note.pedidos.includes(x)) x.sobra = true;
      }
      return true;
    }
    return false;
  }

  /**
   * The day that is still missing ("" for none). What was asked for another one and didn't come in time is forgotten: the time is the one in which it was
   * looked for (since desde, the last time in visto), and it starts again, once, when the app was off.
   */
  setMissing(note, day, now) {
    if (day) note.criando = day;
    else delete note.criando;
    for (const x of note.pedidos || []) {
      const wasOff = !!x.desde && !x.voltou && age(x.visto, now) > HOLD;
      if (!x.desde || wasOff) x.desde = now.toISOString();
      if (wasOff) x.voltou = true;
      x.visto = now.toISOString();
    }
    const asks = (note.pedidos || []).filter((x) => age(x.desde, now) < HOLD || (x.ev && dayOf(x.ev.start) === day)).slice(-MAX_ASKS);
    if (asks.length) note.pedidos = asks;
    else delete note.pedidos;
  }

  /** What the notes asked of a calendar, like this event, and is not there yet. */
  asksOf(cal, ev) {
    return [...this.state.splits, ...this.state.moved].filter((n) => n.cal === cal).flatMap((n) => n.pedidos || []).filter((x) => x.ev && isAlike(ev, x.ev));
  }

  /** As the person left the last one of them, when it was changed by hand. */
  follow(note, e) {
    if (isTwin(lookOf(note), e)) return;
    if (isTwin(note.orig, e)) delete note.como;
    else note.como = original(e);
  }

  /** Changed by hand, or taken to another day, since it was asked to go: it is no longer the module's to take off. */
  isChanged(piece, e) {
    return !!piece.era && (!sameText(piece.era, e) || this.isMoved(piece, e));
  }

  /** The person (or the Feito) gave it a day that the module didn't. */
  isMoved(piece, e) {
    return !!piece.dias && !piece.dias.includes(dayOf(e.start));
  }

  async seriesStep(note, view, { now, today }) {
    const { orig, pecas } = note;
    const settled = pecas.filter((p) => !p.uid && this.isSettled(p, view));
    if (this.adopt(note, view, now, (e) => ({ de: dayOf(e.start), ate: lastOf(e), regra: e.rrule }))) {
      const { uid } = pecas.at(-1);
      const from = (pecas.at(-2) || note).uid;
      if (uid && from) this.refeito(note.cal, from, view.get(uid)[0]);
      return true;
    }
    const plan = compare(orig, pecas, stretches(orig, this.store.data.app.away, today), today);
    if (plan.spans.some(({ piece }) => !this.uidsIn(piece, view).length)) return this.vanished(note, now);
    const last = pecas.at(-1) || {};
    const seen = (view.get(last.uid) || []).filter((e) => e.rrule);
    if (!last.corte && seen.length) {
      if (last.regra && seen[0].rrule !== last.regra) {
        // another rule, by hand: from its first day on it is the person's, and no longer of this note
        orig.fim = addDays(last.de, -1);
        note.pecas = pecas.filter((p) => p !== last);
        return true;
      }
      this.follow(note, seen.at(-1));
    }
    const unsure = plan.surplus.find(({ piece }) => !piece.uid);
    if (unsure) return settled.includes(unsure.piece) ? OVER : false;
    const { missing } = plan;
    this.setMissing(note, missing && missing.de, now);
    if (missing) return this.create(note, missing, view, now, `pôr ${lookOf(note).summary} de volta em ${missing.de}`);
    for (const { piece, from } of plan.surplus) Object.assign(piece, { corte: from, era: looks(view.get(piece.uid)[0]) });
    const left = this.leftOf(note, view, today).filter((x) => !this.isChanged(x.piece, x.first));
    for (const { piece, first } of left) {
      const which = isWhole(orig, piece) ? {} : { recurrence_id: first.recurrence_id, recurrence_range: "THISANDFUTURE" };
      if (await this.takeOff(note, piece.uid, which, now, `pausar ${lookOf(note).summary}`)) return true;
    }
    return !left.length && !note.pedidos && !daysOut(orig, this.store.data.app.away, today).length ? OVER : false;
  }

  /** What was asked off a series and is still there, from today on: [{piece, first: the first time of it}]. */
  leftOf(note, view, today) {
    return note.pecas.filter((p) => p.corte && view.has(p.uid)).flatMap((piece) => {
      const times = view.get(piece.uid).filter((e) => dayOf(e.start) >= piece.corte);
      return times.some((e) => dayOf(e.start) >= today) ? [{ piece, first: times[0] }] : [];
    });
  }

  async dayStep(note, view, { now, today }) {
    const settled = note.pecas.some((p) => !p.uid && this.isSettled(p, view));
    if (this.adopt(note, view, now, (e) => ({ de: dayOf(e.start), dias: [dayOf(e.start)] }))) return true;
    const want = note.volta || note.dia;
    const there = note.pecas.map((piece) => ({ piece, e: (view.get(this.uidsIn(piece, view)[0]) || [])[0] }));
    const live = there.filter((x) => x.e && !x.piece.sai);
    const old = there.filter((x) => x.e && x.piece.sai);
    const last = live.at(-1);
    if (!last) return old.length ? !note.volta && OVER : this.vanished(note, now);
    const { piece, e } = last;
    for (const x of there.filter((y) => !y.e && y.piece.sai && !y.piece.foi)) {
      x.piece.foi = true;
      if (piece.uid) this.refeito(note.cal, x.piece.uid, e);
    }
    const unsure = live.find((x) => !x.piece.uid && x.piece.de !== want);
    if (unsure) return settled || (!note.volta && today > unsure.piece.de) ? OVER : false;
    const day = dayOf(e.start);
    if (piece.uid && this.isMoved(piece, e)) {
      // that day is its own now
      delete note.como;
      Object.assign(piece, { de: day, dias: [day] });
      Object.assign(note, { orig: original(e), dia: day, volta: "" });
      return true;
    }
    if (piece.uid) {
      piece.de = day;
      this.follow(note, e);
      if (note.pedidos) note.pedidos = note.pedidos.filter((x) => x.dia !== day);
      if (!(note.pedidos || []).some((x) => x.dia)) piece.dias = [day];
    }
    const keeper = live.find((x) => !x.piece.uid) || live.find((x) => dayOf(x.e.start) === want);
    this.setMissing(note, keeper ? "" : want, now);
    const changed = old.find((x) => this.isChanged(x.piece, x.e));
    if (changed) return !note.volta && (!sameThing(changed.piece.era, changed.e) || this.isMoved(changed.piece, changed.e)) && OVER;
    // two, and never three: what the others replace goes before another one is made
    const extra = live.find((x) => x !== (keeper || last));
    if (extra) {
      Object.assign(extra.piece, { sai: true, era: looks(extra.e) });
      return true;
    }
    for (const x of old) if (await this.takeOff(note, x.piece.uid, {}, now, `tirar ${lookOf(note).summary} de ${dayOf(x.e.start)}`)) return true;
    if (old.length) return false;
    if (!keeper) {
      const why = `mudar ${lookOf(note).summary}`;
      return this.features(note.cal) & F.UPDATE && piece.uid ? this.change(note, piece, want, now, why) : this.create(note, { de: want }, view, now, why);
    }
    return !note.volta && !note.pedidos ? OVER : false;
  }

  // ------------------------------------------------------------------ the requests: what was asked is kept before asking

  /** True: asked (the answer only goes to the log: what happened, the next look says). */
  async ask(note, msg, now, why) {
    note.at = now.toISOString();
    this.sent++;
    if (this.store.flush) this.store.flush({ version: false });
    let ok = true;
    try {
      await this.ha.send({ entity_id: note.cal, ...msg });
      this.log.info(`Férias: pedi para ${why}`);
    } catch (err) {
      ok = false;
      this.log.warn(`Férias: não consegui ${why}: ${err.message}`);
    }
    this.refresh(note.cal);
    return ok;
  }

  /** Puts a stretch of the series (or the event on its day) in the calendar, unless it was asked a moment ago and may still show up. True: asked. */
  async create(note, { de, ate }, view, now, why) {
    const ev = eventOn(note.orig, lookOf(note), de, ate);
    const asked = this.asksOf(note.cal, ev).filter((x) => !x.sobra).sort((a, b) => age(b.em, now) - age(a.em, now)).at(-1);
    if (asked && age(asked.em, now) < (asked.ok ? HOLD : waitOf(asked.vezes))) return false;
    if ((note.pedidos || []).some((x) => x.ev && !x.sobra && age(x.em, now) < waitOf(x.vezes))) return false;
    // it said yes twice and nothing like it showed up: what comes back is not what was asked, and another one would be one more
    if ((note.pedidos || []).filter((x) => x.ok && dayOf(x.ev.start) === de).length > 1) return false;
    const mine = asked && (note.pedidos || []).includes(asked) ? asked.vezes : 0;
    const havia = [...view].filter(([, [first]]) => isAlike(first, ev)).map(([uid]) => uid);
    const ask = { ev, em: now.toISOString(), vezes: mine + 1, havia };
    note.pedidos = [...(note.pedidos || []), ask];
    if (await this.ask(note, { type: "calendar/event/create", event: toHAEvent(ev) }, now, why)) ask.ok = true;
    return true;
  }

  /** Takes off the event with this uid, which is always one that the module made or noted. True: asked. */
  async takeOff(note, uid, which, now, why) {
    return this.again(note, uid, which.recurrence_id || "", now, () => this.ask(note, { type: "calendar/event/delete", uid, ...which }, now, why));
  }

  /** The same event on another day, where the calendar lets. True: asked. */
  async change(note, piece, day, now, why) {
    return this.again(note, piece.uid, day, now, () => {
      if (!piece.dias.includes(day)) piece.dias.push(day);
      note.pedidos = [...(note.pedidos || []), { em: now.toISOString(), dia: day }]; // until it is seen there
      return this.ask(note, { type: "calendar/event/update", uid: piece.uid, event: toHAEvent(eventOn(note.orig, lookOf(note), day)) }, now, why);
    });
  }

  /** Asks something of a uid, unless the same was asked a moment ago. */
  async again(note, uid, what, now, request) {
    const key = `${note.cal}|${uid}`;
    const was = this.recent.get(key);
    const times = was && was.what === what ? was.times : 0;
    if (times && now.getTime() - was.at < waitOf(times)) return false;
    const it = { what, times: times + 1, at: now.getTime(), ok: false };
    this.recent.set(key, it);
    it.ok = await request();
    return true;
  }

  // ------------------------------------------------------------------ what the note shows

  /** The fields that the version before this one reads, for who goes back to it. */
  keepOld(list, note, today) {
    const look = lookOf(note);
    const on = (day) => onDay(look.start, look.end, day);
    if (list === "moved") {
      const piece = note.pecas.filter((p) => !p.sai).at(-1);
      Object.assign(note, { summary: look.summary, from: note.orig.start, to: piece ? on(piece.de).start : note.orig.start });
      return;
    }
    const { away } = this.store.data.app;
    const out = note.pecas.some((p) => p.corte) ? daysOut(note.orig, away, today) : [];
    const tail = stretches(note.orig, away, today).at(-1);
    const isBack = tail && note.pecas.some((p) => !p.corte && p.de === tail.de);
    Object.assign(note, { ...looks(look), rrule: note.orig.rrule, starts: out.map((d) => on(d).start), end0: on(out[0] || dayOf(note.orig.start)).end, next: isBack ? on(tail.de).start : null });
  }

  /**
   * For the screen, what is not where it should be: [{cal, nome, sai, fica}] (the days). It is in two days: take off the one of sai. duvida "dois": the module
   * doesn't know which one is its own, and takes off none; "um": it is in sai and should be in fica, and it doesn't know which one to move.
   */
  sobras(now = new Date()) {
    const today = ymdOf(now);
    const say = (list, left) => this.state[list].filter((n) => n.pecas).flatMap((n) => left.call(this, n, this.eventsOf(n), now, today).map((x) => ({ cal: n.cal, nome: lookOf(n).summary, ...x })));
    return [...say("moved", this.dayLeft), ...say("splits", this.seriesLeft)];
  }

  /** The calendar said yes a moment ago, and may still show it. */
  isGoing(cal, uid, now) {
    const it = this.recent.get(`${cal}|${uid}`);
    return !!it && it.ok && now.getTime() - it.at < HOLD;
  }

  dayLeft(note, view, now, today) {
    const { dia, volta } = dayWanted(note, this.store.data.app.away, today);
    const fica = volta || dia;
    const there = note.pecas.flatMap((p) => this.uidsIn(p, view).slice(0, 1).map((uid) => ({ p, e: view.get(uid)[0], day: dayOf(view.get(uid)[0].start) })));
    const unsure = there.find((x) => !x.p.uid && x.day !== fica);
    if (unsure) return [{ sai: unsure.day, fica, duvida: there.length > 1 ? "dois" : "um" }];
    if (there.filter((x) => !(x.p.sai && this.isGoing(note.cal, x.p.uid, now))).length < 2) return [];
    const wrong = there.find((x) => x.p.sai && x.day !== fica) || there.find((x) => x.day !== fica) || there.find((x) => x.p.sai);
    return wrong ? [{ sai: wrong.day, fica, ...(there.some((x) => this.isChanged(x.p, x.e)) ? { duvida: "dois" } : {}) }] : [];
  }

  seriesLeft(note, view, now, today) {
    const plan = compare(note.orig, note.pecas, stretches(note.orig, this.store.data.app.away, today), today);
    const unsure = plan.surplus.find((x) => !x.piece.uid && this.uidsIn(x.piece, view).length);
    if (unsure) return plan.missing ? [{ sai: unsure.from, fica: plan.missing.de, duvida: "um" }] : [];
    const left = this.leftOf(note, view, today).find((x) => !this.isGoing(note.cal, x.piece.uid, now));
    if (!left) return [];
    const sai = view.get(left.piece.uid).map((e) => dayOf(e.start)).find((d) => d >= today && d >= left.piece.corte);
    return [{ sai, fica: (plan.used.at(-1) || { de: sai }).de, ...(this.isChanged(left.piece, left.first) ? { duvida: "dois" } : {}) }];
  }
}
