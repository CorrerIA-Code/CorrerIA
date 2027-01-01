// Modo férias nos calendários fora do Home Assistant (Google, CalDAV, Outlook…), que avisam no celular sozinhos: a série de uma rotina ou manutenção
// que se repete termina no dia antes das férias e uma igual começa no primeiro dia dela depois da volta; a rotina que volta N dias depois de feita e
// a manutenção de um evento só que vencem nas férias vão para o dia da volta (away-moved.js). Encerrar, cancelar ou mudar as datas ajusta: a série volta
// a partir do primeiro dia dela que já não é de férias (desde hoje), e o que mudou de dia volta para o seu dia (ou para hoje). Nada se perde: os dias
// tirados ficam anotados (store.data.away_cal) para a série voltar a eles. O calendário do próprio Home Assistant (local) não avisa no celular: fica
// como está (o app já esconde as férias). O módulo só tira do calendário o que pôs nele ou anotou, pelo uid: sem certeza, fica, e a tela diz (sobras).
import { ymdOf } from "../services/kinds.js";
import { NO_ANSWER } from "../data/bring-back.js";
import { msFrom } from "../data/series.js";
import { seriesDays } from "../helpers/recurrence.js";
import { F, addDays, alike, dayOf, onDay, pausable, twins, waiting, window } from "./away-events.js";
import { AwayMoved, JUST_MADE, looks } from "./away-moved.js";

export { window, onDay, dayOf, pausable, waiting };

// the Home Assistant's own calendar: no alert on the phone, nothing to change
const LOCAL = new Set(["local_calendar"]);
const byTime = (a, b) => msFrom(a) - msFrom(b);
const contents = (e) => ({ summary: e.summary || "", description: e.description || "", location: e.location || "", rrule: e.rrule });
/** The last uid the series had before the one of the day back (partes: all of them): what is kept of it (the Como se faz) is there. */
const lastUid = (s) => (s.partes || []).at(-1) || s.uid;
/** How the series is, as an event of its first day taken out. */
const asNoted = (s) => ({ ...s, start: s.starts[0] || s.next, end: s.end0 });
const eventOf = ({ location, ...e }) => ({ ...e, ...(location ? { location } : {}) });

export class AwayCal extends AwayMoved {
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

  async syncNow(now = new Date()) {
    const today = ymdOf(now);
    const win = window(this.store.data.app.away, today);
    const st = this.state;
    let again = false;
    let changed = false;
    // 1) a vacation that ended, was cancelled or moved: each series again from its first day that is no longer of the
    // vacation (from today on); then the split below takes out the days of the vacation (if any) once more
    for (const [list, step] of [["splits", "seriesBack"], ["moved", "settle"]]) {
      for (const x of [...st[list]]) {
        if (!this.events(x.cal).length) continue; // not read yet
        const r = await this[step](x, { win, today, now });
        again = again || !!r.again;
        changed = changed || !!r.changed || !!r.over;
        if (r.over) st[list] = st[list].filter((y) => y !== x);
      }
    }
    // 2) a vacation ahead (or now): its days out of each series; what waits for its Feito, to the day back
    if (win) for (const cal of await this.calendars()) changed = (await this.pause(cal, win, now)) || changed;
    if (changed) this.store.save();
    if (again) this.later(() => this.sync(), 8000);
    return changed;
  }

  /** The days of the vacation out of one calendar. True: something changed. */
  async pause(cal, win, now) {
    const t0 = now.getTime();
    const events = this.events(cal);
    let changed = false;
    const seriesList = new Map();
    for (const raw of events) {
      if (!raw.uid || !pausable(raw) || !this.fresh(cal, raw.uid, t0)) continue;
      if (!seriesList.has(raw.uid)) seriesList.set(raw.uid, []);
      seriesList.get(raw.uid).push(raw);
    }
    for (const [uid, occs] of seriesList) changed = (await this.cutSeries(cal, uid, occs.sort((a, b) => byTime(a.start, b.start)), win, now)) || changed;
    for (const raw of events) {
      if (!raw.uid || !waiting(raw) || dayOf(raw.start) < win.cut || dayOf(raw.start) >= win.back || !this.fresh(cal, raw.uid, t0)) continue;
      if (this.noted(cal, raw)) continue;
      let put;
      try {
        put = await this.move(cal, raw, win.back);
      } catch (err) {
        this.log.warn(`Férias: não consegui mudar ${raw.summary}: ${err.message}`);
        continue;
      }
      this.touch(cal, raw.uid, t0);
      this.state.moved.push({ cal, ...looks(raw), from: raw.start, volta: win.back, at: now.toISOString(), ...put });
      if (!put.criando) this.log.info(`Férias: ${raw.summary} vai para ${win.back}`);
      changed = true;
      this.refresh(cal);
    }
    return changed;
  }

  // ------------------------------------------------------------------ the series

  /** The first time of each series of a calendar, by uid. */
  firsts(cal) {
    const out = new Map();
    for (const e of this.events(cal)) if (e.rrule && e.uid && (!out.has(e.uid) || byTime(e.start, out.get(e.uid).start) < 0)) out.set(e.uid, e);
    return out;
  }

  /** The series of the day back of a note: {cur: it, by its uid; many: the uids of what it could be, when nothing says which one} (as in who, for one event). */
  whichSeries(s) {
    if (!s.next) return { cur: null, many: [] };
    const there = [...this.firsts(s.cal).values()].filter((e) => dayOf(e.start) === dayOf(s.next));
    if (s.novo) return { cur: there.find((e) => e.uid === s.novo) || null, many: [] };
    const not = [s.uid, ...(s.partes || []), ...(s.havia || []), ...this.others(s)];
    const may = alike(there, { ...s, start: s.next }).filter((e) => !not.includes(e.uid));
    const sure = may.length === 1 && !s.duvida && (!s.havia || twins(asNoted(s), may[0]));
    return { cur: sure ? may[0] : null, many: sure ? [] : may.map((e) => e.uid) };
  }

  /**
   * The first day taken out that is no longer of the vacation (from today on), before the series of the day back. Without that series (the calendar refused it,
   * or its next day is too far to be read) and with those days gone by: its next day, by the rule.
   */
  firstBack(s, win, today) {
    const free = (day) => day >= today && !(win && day >= win.from && day < win.back);
    const taken = s.starts.find((x) => free(dayOf(x)) && (!s.next || byTime(x, s.next) < 0));
    if (taken || s.next || !s.starts.length) return taken || null;
    const day = this.daysOf(s, today, addDays(today, 3 * 366)).find(free);
    return day ? onDay(s.starts[0], s.end0, day).start : null;
  }

  /** The days of the series of a note between two days, by its rule. */
  daysOf(s, src, until) {
    return seriesDays(s.starts[0], s.rrule, { de: src, ate: until, max: 400 }) || [];
  }

  /** The series is in the calendar again from `start`: the days before it are still out. */
  cameBack(s, start, uid, havia, now) {
    Object.assign(s, { next: start, novo: uid, starts: s.starts.filter((x) => byTime(x, start) < 0), at: now.toISOString() });
    delete s.havia;
    if (!uid) s.havia = havia;
  }

  /** What had no answer: {wait: it may still happen; changed; over}. Nothing is made or taken off before knowing. */
  async answered(s, now) {
    const early = now.getTime() - Date.parse(s.at || 0) <= JUST_MADE;
    let changed = false;
    if (s.saindo) {
      const { uid, start, antes } = s.saindo;
      const list = await this.ler(s.cal, [dayOf(start)]).catch(() => null);
      const there = !!list && list.some((e) => e.uid === uid && msFrom(e.start) === msFrom(start));
      if (!list || (there && early)) return { wait: true };
      delete s.saindo;
      changed = true;
      if (there && !antes) return { wait: true, changed, over: true };
      if (there) Object.assign(s, antes, { partes: s.partes.filter((u) => u !== uid) });
    }
    if (s.criando) {
      const { start, havia } = s.criando;
      const put = await this.came(s, asNoted(s));
      if (!put || (!put.entrou && early)) return { wait: true, changed };
      delete s.criando;
      changed = true;
      if (put.entrou) {
        if (put.uid) this.refeito(s.cal, lastUid(s), { ...s, uid: put.uid });
        this.cameBack(s, start, put.uid, havia, now);
      }
    }
    return { changed };
  }

  /** One series: again from its first day that is no longer of the vacation. {changed, over: the note can go, again: the days of the vacation are back with it}. */
  async seriesBack(s, { win, today, now }) {
    const t0 = now.getTime();
    const was = await this.answered(s, now);
    let changed = !!was.changed;
    if (was.wait) return { changed, over: was.over };
    const { cur, many } = this.whichSeries(s);
    if (cur && !this.fresh(s.cal, cur.uid, t0)) return { changed };
    // taken off in the calendar meanwhile: nothing to bring back (just made: the calendar may not show it yet)
    if (s.next && !cur && !many.length) return { changed, over: t0 - Date.parse(s.at || 0) > JUST_MADE };
    if (cur && s.novo !== cur.uid) {
      s.novo = cur.uid;
      delete s.havia;
      changed = true;
    }
    const from = this.firstBack(s, win, today);
    if (many.length) {
      const over = from ? this.settled(s, many) : !win;
      changed = changed || String(s.duvida) !== String(many);
      s.duvida = many;
      return { changed, over };
    }
    if (!from) return { changed, over: !win };
    return this.startFrom(s, cur, from, { win, now, changed });
  }

  /**
   * The one from the day back goes first (if taking it off fails, nothing changed); then the series from `from` (if that fails, the note keeps the days:
   * the next run tries again). What the person changed in all of it since goes along: the last time seen says how it is (a change of one day only is not of
   * the series).
   */
  async startFrom(s, cur, from, { win, now, changed }) {
    const last = cur ? this.events(s.cal).filter((e) => e.uid === cur.uid).sort((a, b) => byTime(b.start, a.start))[0] : { ...s, start: s.starts[0], end: s.end0 };
    const ev = eventOf({ ...contents(last), ...onDay(last.start, last.end, dayOf(from)) });
    // the vacation changed while the series was not in the calendar: the days from the last one taken out to this one are out too
    if (!cur) s.starts = [...new Set([...s.starts, ...this.daysOf(s, addDays(dayOf(s.starts.at(-1)), 1), dayOf(from)).map((d) => onDay(s.starts[0], s.end0, d).start)])].sort(byTime);
    const before = { starts: s.starts, next: s.next, novo: s.novo || "" };
    const out = (more = {}) => Object.assign(s, contents(last), { starts: [...s.starts, s.next], next: null, novo: "", partes: [...(s.partes || []), cur.uid], at: now.toISOString() }, more);
    const fails = (err) => this.log.warn(`Férias: não consegui trazer ${s.summary} de volta: ${err.message}`);
    let havia = null;
    try {
      havia = await this.had(s.cal, ev, s);
      if (cur) await this.takeOff(s.cal, cur.uid);
    } catch (err) {
      fails(err);
      if (!havia || !NO_ANSWER.has(err.code)) return { changed };
      out({ saindo: { uid: cur.uid, start: cur.start, antes: before } });
      return { changed: true };
    }
    if (cur) {
      this.touch(s.cal, cur.uid, now.getTime());
      out();
    }
    let put;
    try {
      put = await this.put(s.cal, ev, havia);
    } catch (err) {
      fails(err);
      return { changed: changed || !!cur };
    }
    if (!put.entrou) {
      Object.assign(s, { criando: { start: ev.start, havia }, at: now.toISOString() });
      return { changed: true };
    }
    this.refeito(s.cal, lastUid(s), { ...ev, uid: put.uid });
    this.log.info(`Férias: ${s.summary} de volta a partir de ${dayOf(from)}`);
    this.cameBack(s, ev.start, put.uid, havia, now);
    this.refresh(s.cal);
    // in a vacation, the series is back with days of it: the next run takes them out
    return { changed: true, again: !!win, over: !win };
  }

  /** The days of the vacation out of one series (occs: its times, in order), and the same series from the day back. True: something changed. */
  async cutSeries(cal, uid, occs, win, now) {
    const inside = occs.filter((o) => dayOf(o.start) >= win.cut && dayOf(o.start) < win.back);
    if (!inside.length) return false;
    const first = inside[0];
    const next = occs.find((o) => dayOf(o.start) >= win.back) || null;
    const noted = this.state.splits.find((x) => x.cal === cal && [x.uid, x.novo, ...(x.partes || [])].includes(uid));
    // nobody knows yet how it is, or if it is the one that a note waits for
    if (noted ? noted.saindo || noted.criando : this.awaited(cal, occs[0])) return false;
    let havia = null;
    let late = false;
    // the days of the vacation (and after) go first; if that fails, nothing changed
    try {
      havia = next ? await this.had(cal, next, noted) : [];
      // the first time of the series inside: the whole series goes (the new one is the same from the day back)
      const whole = first === occs[0] || !first.recurrence_id;
      await this.takeOff(cal, uid, whole ? {} : { recurrence_id: first.recurrence_id, recurrence_range: "THISANDFUTURE" });
    } catch (err) {
      this.log.warn(`Férias: não consegui pausar ${first.summary}: ${err.message}`);
      if (!havia || !NO_ANSWER.has(err.code)) return false;
      late = true;
    }
    this.touch(cal, uid, now.getTime());
    const s = this.noteCut(noted, { cal, uid, first, next, inside, late }, now);
    if (!late && next) await this.putNext(s, first, next, havia, now);
    if (!late) this.log.info(`Férias: ${first.summary} sem os dias de ${dayOf(first.start)} a ${addDays(win.back, -1)}${next ? `; volta ${dayOf(next.start)}` : ""}`);
    this.refresh(cal);
    return true;
  }

  /**
   * The note of a series that lost days: one per series, with every day taken out (paused before: the dates changed). The day back is among them until the
   * new series is there. late: the calendar didn't answer, and the days may still be there.
   */
  noteCut(noted, { cal, uid, first, next, inside, late }, now) {
    const s = noted || { cal, uid, ...contents(first), starts: [], end0: first.end, next: null };
    const before = noted ? { starts: s.starts, next: s.next, novo: s.novo || "" } : null;
    s.starts = [...new Set([...s.starts, ...inside.map((o) => o.start), ...(next ? [next.start] : [])])].sort(byTime);
    // the series of the day back is the new one (or none) when it was the one split now
    if (next || !s.next || s.novo === uid) Object.assign(s, { next: null, novo: "" });
    s.partes = [...(s.partes || []), uid];
    s.at = now.toISOString();
    if (late) s.saindo = { uid, start: first.start, antes: before };
    if (!noted) this.state.splits.push(s);
    return s;
  }

  /** The series again from `next`, the first day after the vacation. If that fails, the note keeps the day: the next run puts the series again from it. */
  async putNext(s, first, next, havia, now) {
    const ev = eventOf({ ...contents(first), start: next.start, end: next.end });
    try {
      const put = await this.put(s.cal, ev, havia);
      if (!put.entrou) return void (s.criando = { start: ev.start, havia });
      this.refeito(s.cal, first.uid, { ...ev, uid: put.uid });
      this.cameBack(s, ev.start, put.uid, havia, now);
    } catch (err) {
      this.log.warn(`Férias: não consegui pôr ${s.summary} de volta em ${dayOf(next.start)}: ${err.message}`);
    }
  }

  /** What is not where it should be, for the screen: what moved (away-moved.js), and the series that the module can't tell from another one. */
  sobras(now = new Date()) {
    const today = ymdOf(now);
    const win = window(this.store.data.app.away, today);
    const series = this.state.splits.flatMap((s) => {
      const from = this.whichSeries(s).many.length && !s.saindo && !s.criando && this.firstBack(s, win, today);
      return from ? [{ cal: s.cal, nome: s.summary, sai: dayOf(s.next), fica: dayOf(from), duvida: "um" }] : [];
    });
    return [...super.sobras(now), ...series];
  }
}
