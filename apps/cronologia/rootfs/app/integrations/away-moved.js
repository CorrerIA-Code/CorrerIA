// Férias: o que é um evento só e espera o Feito (a rotina que volta N dias depois de feita, a manutenção) e mudou de dia num calendário de fora. Cada um
// tem uma anotação em store.data.away_cal.moved, com o uid do que o módulo pôs no dia novo (novo) e, quando o de antes não saiu, com o dele (sobrou). Só
// sai do calendário um desses dois. Sem saber qual é, nada sai, e a tela diz o que ficou (sobras).
import { NO_ANSWER } from "../data/bring-back.js";
import { sameThing } from "../data/series.js";
import { AwayEvents, F, alike, dayOf, onDay, twins, waiting, window } from "./away-events.js";
import { ymdOf } from "../services/kinds.js";
import { toHAEvent } from "../helpers/events.js";

/** What was just made: for these minutes, the calendar may not show it yet. */
export const JUST_MADE = 10 * 60000;
const forget = (m, ...fields) => fields.forEach((f) => delete m[f]);
/** How the event is, in the note. */
export const looks = (e) => ({ summary: e.summary || "", description: e.description || "", location: e.location || "", end0: e.end });
/** The event of a note as it should look, in any day. */
const asNoted = (m) => ({ ...m, start: m.to, end: m.end0 });
const covers = (m, win) => !!win && dayOf(m.from) >= win.from && dayOf(m.from) < win.back;

export class AwayMoved extends AwayEvents {
  /**
   * One event to another day: changed where the calendar lets, else put again and the old one taken off (like Google). Returns what the note keeps: {to,
   * novo (its uid), havia (the uids of before, when the new one isn't known yet)}. The old one doesn't go: the new one is undone and the error goes up, as if
   * nothing had happened. Not even that, or no answer (it may have gone): {sobrou, sobrou_em}, the uid and the day of the old one, in two days. The create
   * without an answer: {criando}, and nothing is taken off.
   */
  async move(cal, raw, day) {
    const ev = { summary: raw.summary, description: raw.description || "", ...(raw.location ? { location: raw.location } : {}), ...onDay(raw.start, raw.end, day) };
    if (this.features(cal) & F.UPDATE) {
      await this.ha.send({ type: "calendar/event/update", entity_id: cal, uid: raw.uid, event: toHAEvent(ev) });
      return { to: ev.start, end0: ev.end, novo: raw.uid };
    }
    const havia = await this.had(cal, ev);
    const { uid, entrou } = await this.put(cal, ev, havia);
    if (!entrou) return { to: raw.start, novo: raw.uid, criando: { start: ev.start, end: ev.end, havia } };
    const made = { to: ev.start, end0: ev.end, novo: uid, ...(uid ? {} : { havia }) };
    try {
      await this.takeOff(cal, raw.uid);
    } catch (err) {
      const undone = uid && !NO_ANSWER.has(err.code) ? await this.undo(cal, uid) : { no: true };
      if (undone.ok) throw err;
      this.log.warn(`Férias: ${raw.summary} ficou em ${dayOf(raw.start)} e em ${day}: o calendário não tirou o de antes (${err.message})`);
      return { ...made, sobrou: raw.uid, sobrou_em: raw.start, ...(undone.late ? { saindo: uid } : {}) };
    }
    this.refeito(cal, raw.uid, { ...ev, uid });
    return made;
  }

  /** Takes off what was just put. {ok}; {no}: the calendar refused; {late}: no answer, it may have gone. */
  async undo(cal, uid) {
    try {
      await this.takeOff(cal, uid);
      return { ok: true };
    } catch (err) {
      return NO_ANSWER.has(err.code) ? { late: true } : { no: true };
    }
  }

  /**
   * The event of a note. raw: it, by its uid. many: the uids of what it could be, when nothing says which one: the version before this one noted no uid, or the
   * calendar took long to show it, or showed two. A single one is it when it is the same in everything; without how it looked (the version before), when none
   * was left behind. After a doubt, never: the one that is left may be the person's.
   */
  who(m) {
    const there = this.events(m.cal).filter((e) => e.uid && !e.rrule && e.uid !== m.sobrou && dayOf(e.start) === dayOf(m.to));
    if (m.novo) return { raw: there.find((e) => e.uid === m.novo) || null, many: [] };
    const not = [...(m.havia || []), ...this.others(m)];
    const may = (m.havia ? alike(there, asNoted(m)) : there.filter((e) => e.summary === m.summary && waiting(e))).filter((e) => !not.includes(e.uid));
    const sure = may.length === 1 && !m.duvida && (m.havia ? twins(asNoted(m), may[0]) : !m.sobrou);
    return { raw: sure ? may[0] : null, many: sure ? [] : may.map((e) => e.uid) };
  }

  /** The one that did not go, if it is still there. */
  left(m) {
    return (m.sobrou && this.events(m.cal).find((e) => e.uid === m.sobrou)) || null;
  }

  /**
   * The day where the event should be: the day back, while the vacation covers it and when it ended; cancelled, its own day, or the day of the cancel. In
   * two days, the day is the one of when it happened (certo): it doesn't change as the days go by.
   */
  right(m, win, today) {
    if (covers(m, win)) return win.back;
    if (m.certo) return m.certo;
    const [from, back] = [dayOf(m.from), m.volta || dayOf(m.to)];
    return today >= back ? back : from > today ? from : today;
  }

  /**
   * In two days: which one stays and which goes (sai and fica: the days). sure: it is the same event twice, and nobody changed one of them by hand. apart:
   * the person made another thing of one of them, or took it to another day.
   */
  extra(m, old, raw, win, today) {
    const day = this.right(m, win, today);
    const cancelled = !covers(m, win) && day < (m.volta || dayOf(m.to));
    const oldStays = dayOf(old.start) === day || (cancelled && dayOf(old.start) === dayOf(m.from));
    const days = [dayOf(m.to), dayOf(old.start)];
    const apart = !!raw && (!sameThing(old, raw) || (!!m.sobrou_em && dayOf(m.sobrou_em) !== dayOf(old.start)));
    return {
      ...(oldStays ? { goes: raw, stays: old, sai: days[0], fica: days[1] } : { goes: old, stays: raw, sai: days[1], fica: days[0] }),
      sure: !!raw && !apart && twins(old, raw),
      apart,
    };
  }

  /** The dates of the vacation, in the note: the day back, and, once it no longer covers the event in two days, the right day. True: something changed. */
  dates(m, win, today) {
    if (covers(m, win)) {
      if (m.volta === win.back && !m.certo) return false;
      m.volta = win.back;
      forget(m, "certo");
      return true;
    }
    if (m.certo || !(m.sobrou || m.criando)) return false;
    m.certo = this.right(m, win, today);
    return true;
  }

  /** One note: what was waiting for an answer, the one left behind, and the day. {changed, over: the note can go}. */
  async settle(m, { win, today, now }) {
    let early = now.getTime() - Date.parse(m.at || 0) <= JUST_MADE;
    let changed = this.dates(m, win, today);
    if (m.criando) {
      const put = await this.came(m, asNoted(m));
      if (!put || (!put.entrou && early)) return { changed };
      const { start, end, havia } = m.criando;
      if (put.entrou) Object.assign(m, { sobrou: m.novo, sobrou_em: m.to, to: start, end0: end, novo: put.uid, havia, at: now.toISOString() });
      early = put.entrou; // the calendar that was asked now has it, and the events already read may not
      forget(m, "criando");
      changed = true;
    }
    const two = await this.oneDay(m, { win, today, now, early });
    changed = two.changed || changed;
    if (two.stop) return { changed, over: two.over };
    const { raw, many } = two.raw ? { raw: two.raw, many: [] } : this.who(m);
    if (many.length) return this.doubt(m, many, { win, today, changed });
    if (!raw) return { changed, over: !early }; // done (Feito moved it) or changed by hand (just moved: the calendar may not show it yet)
    const itsNow = { novo: raw.uid, ...looks(raw) };
    if (Object.keys(itsNow).some((k) => m[k] !== itsNow[k])) {
      Object.assign(m, itsNow);
      changed = true;
    }
    if (!this.fresh(m.cal, raw.uid, now.getTime())) return { changed };
    return this.toDay(m, raw, { win, today, now, changed });
  }

  /** The event to the day where it should be. */
  async toDay(m, raw, { win, today, now, changed }) {
    const inside = covers(m, win);
    const day = this.right(m, win, today);
    if (!inside && dayOf(m.to) === dayOf(m.from)) return { changed, over: true };
    if (day !== dayOf(m.to)) {
      let put;
      try {
        put = await this.move(m.cal, raw, day);
      } catch (err) {
        this.log.warn(`Férias: não consegui mudar ${m.summary}: ${err.message}`);
        return { changed };
      }
      this.touch(m.cal, raw.uid, now.getTime());
      if (!put.criando) this.log.info(`Férias: ${m.summary} para ${day}`);
      forget(m, "havia", "certo");
      Object.assign(m, put, { at: now.toISOString() }, !inside && (put.sobrou || put.criando) ? { certo: day } : {});
      changed = true;
      this.refresh(m.cal);
    }
    return { changed, over: !inside && !m.sobrou && !m.criando };
  }

  /** More than one could be it: nothing is touched. The note goes when the person settled it (one of them went), or when that day went by. */
  doubt(m, many, { win, today, changed }) {
    const over = !covers(m, win) && (this.settled(m, many) || (!m.sobrou && (today > dayOf(m.to) || this.right(m, win, today) === dayOf(m.to))));
    const other = String(m.duvida) !== String(many);
    m.duvida = many;
    return { changed: changed || other, over };
  }

  /** In two days since the last move: one of them goes, and nothing is created while it is there. {stop: nothing more now; raw: the one that stayed}. */
  async oneDay(m, { win, today, now, early }) {
    if (!m.sobrou) return {};
    const { raw, many } = this.who(m);
    const old = this.left(m);
    if (!old) {
      // it went: the delete without an answer had worked, or the person took it off. What was kept of it goes to the other one
      if (!raw && !many.length && early) return { stop: true };
      if (raw) this.refeito(m.cal, m.sobrou, raw);
      forget(m, "sobrou", "sobrou_em", "saindo");
      return { changed: true };
    }
    if ([old, raw].some((e) => e && !this.fresh(m.cal, e.uid, now.getTime()))) return { stop: true };
    if (!raw && !many.length) {
      if (m.saindo && m.saindo === m.novo) return this.stays(m, old, now);
      // the new one was taken off by hand (just made: the calendar may not show it yet): this one stays as it is until the vacation is over
      return { stop: true, over: !covers(m, win) && !early };
    }
    const { goes, stays, sure, apart } = this.extra(m, old, raw, win, today);
    if (!sure) return { stop: true, ...(many.length ? this.doubt(m, many, { win, today, changed: false }) : { over: !covers(m, win) && apart }) };
    try {
      await this.takeOff(m.cal, goes.uid);
    } catch (err) {
      this.log.warn(`Férias: ${m.summary} continua em ${dayOf(old.start)} e em ${dayOf(raw.start)}: ${err.message}`);
      const late = NO_ANSWER.has(err.code) && m.saindo !== goes.uid;
      if (late) Object.assign(m, { saindo: goes.uid });
      return { stop: true, changed: late };
    }
    this.touch(m.cal, goes.uid, now.getTime());
    if (goes === old) this.refeito(m.cal, old.uid, raw);
    this.refresh(m.cal);
    return this.stays(m, stays, now);
  }

  /** Only this one is left: it is the one of the note. */
  stays(m, raw, now) {
    Object.assign(m, { novo: raw.uid, to: raw.start, at: now.toISOString() });
    forget(m, "sobrou", "sobrou_em", "saindo", "havia");
    this.log.info(`Férias: ${m.summary} só em ${dayOf(raw.start)}`);
    return { changed: true, raw };
  }

  /** It is of a note (the event, the one left behind, or one that could be it): settle takes care of it. */
  noted(cal, raw) {
    if (this.awaited(cal, raw)) return true;
    return this.state.moved.some((m) => m.cal === cal && ([m.novo, m.sobrou].includes(raw.uid) || (m.sobrou && !m.novo && m.summary === raw.summary && dayOf(m.to) === dayOf(raw.start))));
  }

  /**
   * For the screen, what is not where it should be: [{cal, nome, sai, fica}] (the days). In two days: take off the one of sai. duvida "dois": the module
   * doesn't know which one is its own, and takes off none; "um": it is in sai and should be in fica, and it doesn't know which one to move.
   */
  sobras(now = new Date()) {
    const today = ymdOf(now);
    const win = window(this.store.data.app.away, today);
    return this.state.moved.flatMap((m) => {
      const { raw, many } = this.who(m);
      const old = this.left(m);
      if (!raw && !many.length) return [];
      if (old) {
        const { sai, fica, sure } = this.extra(m, old, raw, win, today);
        return [{ cal: m.cal, nome: m.summary, sai, fica, ...(sure ? {} : { duvida: "dois" }) }];
      }
      const day = this.right(m, win, today);
      return many.length && day !== dayOf(m.to) ? [{ cal: m.cal, nome: m.summary, sai: dayOf(m.to), fica: day, duvida: "um" }] : [];
    });
  }
}
