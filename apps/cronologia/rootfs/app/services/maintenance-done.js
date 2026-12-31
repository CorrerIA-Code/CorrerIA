// Feito, Pular e Desfazer de uma manutenção, e levar uma rotina para outro dia: o evento muda de lugar no calendário.
import { parseKind, occurrenceKey, maintDone, maintSkip, toTomorrow, buildDescription } from "./kinds.js";
import { toIsoDay } from "../shared/dates.js";
import { F, coded } from "./home-values.js";

export const MaintenanceDone = (Base) => class extends Base {
  /** An event to its new date and then the marks (fecha): changed, or, on a calendar that can't (Google), a new one and the old one out. */
  moveRaw(cal, raw, event, steps = []) {
    return this.trocas.mudar({ cal, uid: raw.uid, raw, event, move: true, fim: steps.length ? steps : null });
  }

  /** A manutenção no calendário; a que a agenda repete, na primeira vez ainda sem marca, a mesma que o Agora mostra (buildIndex). */
  maintRaw(cal, uid) {
    const raw = this.findRaw(cal, uid);
    const isOpen = (e) => e.uid === raw.uid && !this.store.data.checks[occurrenceKey(cal, e)];
    return (raw && raw.rrule && this.eventosDe(this.trocas.atual(cal, uid).cal).find(isOpen)) || raw;
  }

  /** Maintenance done today: the event moves to today + interval, with today in its history. */
  async maintDone(cal, uid, by, who = "", moment = 0, km = null) {
    this.lastMove = Date.now();
    const raw = this.maintRaw(cal, uid);
    if (!raw) throw coded("not_found", "Não achei essa manutenção no calendário");
    const k = parseKind(raw.description);
    if (!k || k.kind !== "manutencao") throw coded("invalid_format", "Não é uma manutenção");
    if (raw.rrule) {
      const key = occurrenceKey(cal, raw);
      this.check(key, true, by, "manutencao", who, 0, moment);
      return { moved: false, key };
    }
    const done = moment ? new Date(moment) : new Date(); // A próxima conta do dia em que foi feita, não do dia em que este app abriu
    // Com quantos quilômetros foi feita; a próxima, pelo tempo ou por eles, o que vier primeiro
    const nk = { ...k, ...this.carros.feita(k, km, done) };
    const event = this.carros.leva(cal, raw, nk, maintDone(raw, nk, done));
    const before = { summary: raw.summary, start: raw.start, end: raw.end, description: raw.description || "", ...(raw.location ? { location: raw.location } : {}) };
    // points: one entry per maintenance done (the event moves, so the key carries the day)
    const person = this.quemFez(who);
    // the local day (after 21:00 here the UTC date is already tomorrow)
    const day = toIsoDay(done);
    const key = `maint|${cal}|${raw.uid}|${day}`;
    const at = done.toISOString();
    const gave = k.points > 0 && this.whoWins(who).length > 0;
    // E a marcação, como a da rotina que volta depois de feita: sem ela, os Gráficos e o Relatório não sabiam que foi feita
    const put = this.moveRaw(cal, raw, event, [
      ["setCheck", key, { at, by: person || who || by, kind: "manutencao", ...(moment ? { visto: new Date().toISOString() } : {}), moved: this.movedMark({ cal, raw, k }, event, undefined, done) }],
      ...(gave ? [["darPontos", { key, points: k.points, title: raw.summary, kind: "manutencao", ...(moment ? this.onItsDay(moment) : { at }) }, who]] : []),
    ]);
    await put.catch((err) => {
      this.carros.undoes(cal, raw.uid);
      throw err;
    });
    const undo = !!(this.features(cal) & F.UPDATE);
    if (undo) this.undo.set(`${cal}|${raw.uid}`, { before, at: Date.now(), key });
    this.log.info(`Manutenção feita: ${raw.summary} (${person || who || by}); próxima em ${event.start.slice(0, 10)}`);
    this.refreshCalendar(cal);
    this.changed();
    return { moved: true, next: event.start.slice(0, 10), undo, key: gave ? this.trocas.chave(key) : null };
  }

  /**
   * Pular a maintenance: not done this time, no points, nothing in its history. It goes to the next one (an interval after the day it was due); a
   * repeating one, to its next occurrence. Desfazer: maintUndo (or the check).
   */
  async maintSkip(cal, uid, by) {
    const raw = this.maintRaw(cal, uid);
    if (!raw) throw coded("not_found", "Não achei essa manutenção no calendário");
    const k = parseKind(raw.description);
    if (!k || k.kind !== "manutencao") throw coded("invalid_format", "Não é uma manutenção");
    if (raw.rrule) {
      const key = occurrenceKey(cal, raw);
      this.store.setCheck(key, { by, kind: "manutencao", skipped: true });
      this.store.removePoints(key);
      this.changed();
      return { skipped: true, moved: false, key };
    }
    const nk = { ...k, ...this.carros.feita(k, null, new Date()) }; // Os quilômetros contam de novo a partir de hoje
    const wasSkipped = maintSkip(raw, k, new Date());
    const event = this.carros.leva(cal, raw, nk, nk.km ? { ...wasSkipped, description: buildDescription(nk) } : wasSkipped, true);
    const undo = await this.moveEvent(cal, raw, event).catch((err) => {
      this.carros.undoes(cal, raw.uid);
      throw err;
    });
    this.log.info(`Manutenção pulada: ${raw.summary}; próxima em ${event.start.slice(0, 10)}`);
    return { skipped: true, moved: true, next: event.start.slice(0, 10), undo };
  }

  /**
   * Amanhã: a routine or a maintenance that the calendar does not repeat goes to tomorrow, at the same hour. Not done: no points, nothing in its
   * history. Desfazer: maintUndo. One repeated by the calendar has the next one already there: Pular.
   */
  async toTomorrow(cal, uid, today = false, rid = null) {
    // rid: this time of one the calendar repeats (its recurrence_id), for Fazer hoje; For Amanhã too
    const current = this.trocas.atual(cal, uid, rid || "");
    [cal, uid, rid] = [current.cal, current.uid, current.rid || null];
    const raw = rid ? this.eventosDe(cal).find((e) => e.uid === uid && e.recurrence_id === rid) : this.findRaw(cal, uid);
    if (!raw) throw coded("not_found", "Não achei esse compromisso no calendário");
    const k = parseKind(raw.description);
    if (!k || !["rotina", "manutencao"].includes(k.kind)) throw coded("invalid_format", "Só uma rotina ou uma manutenção fica para amanhã");
    if (raw.rrule && !rid) throw coded("not_supported", "Esse se repete na agenda: use Pular");
    rid = rid || raw.recurrence_id || null; // A vez que já foi mudada sozinha: sem o rid, o calendário mudaria a série toda
    // Hoje: a late one comes to today, to be done today (not done, no points, as Amanhã); a future one too (Fazer hoje); only one of today stays
    // where it is
    const now = new Date();
    if (today && String(raw.start).slice(0, 10) === toIsoDay(now)) throw coded("not_supported", "Já é para hoje");
    const event = toTomorrow(raw, now, today ? 0 : 1);
    const undo = rid ? await this.moveOccurrence(cal, raw, event, rid) : await this.moveEvent(cal, raw, event);
    this.log.info(`Para ${today ? "hoje" : "amanhã"}: ${raw.summary}`);
    return { moved: true, next: event.start.slice(0, 10), undo };
  }

  /**
   * This time of one the calendar repeats goes to another day; the series stays as it was (the occurrence keeps its recurrence_id, so done and the
   * points count for it). A calendar that can't change events (Google): a single one is created on the day and this time leaves the series
   * (data/swap-event.js). No Desfazer (maintUndo puts back a whole event).
   */
  async moveOccurrence(cal, raw, event, rid) {
    this.lastMove = Date.now();
    await this.trocas.mudar({ cal, uid: raw.uid, rid, raw, event, move: true });
    this.refreshCalendar(cal);
    this.changed();
    return false;
  }

  /** The event on its new date (updated, with Desfazer for 30 min; or recreated, without). Returns whether it can be undone. */
  async moveEvent(cal, raw, event) {
    this.lastMove = Date.now();
    const before = { summary: raw.summary, start: raw.start, end: raw.end, description: raw.description || "", ...(raw.location ? { location: raw.location } : {}) };
    await this.moveRaw(cal, raw, event);
    const undo = !!(this.features(cal) & F.UPDATE);
    if (undo) this.undo.set(`${cal}|${raw.uid}`, { before, at: Date.now() });
    this.refreshCalendar(cal);
    this.changed();
    return undo;
  }

  /** Points of a maintenance done from the ResolvIA when the name came late (Quem fez?); And the name on its mark. */
  lateMaintPoints(key, cal, uid, title, who) {
    const person = this.participant(who);
    const c = key && who ? this.store.data.checks[key] : null;
    if (c) {
      this.store.setCheck(key, { ...c, by: person || who });
      this.changed();
    }
    if (!person || !key || this.store.pointsByKey(key)) return;
    const raw = this.findRaw(cal, uid);
    const k = raw && parseKind(raw.description);
    if (!k || !(k.points > 0)) return;
    this.store.addPoints({ key, who: person, points: k.points, title: title || raw.summary, kind: "manutencao", ...(c ? this.onItsDay(Date.parse(c.at)) : {}) });
    this.changed();
  }

  async maintUndo(cal, uid) {
    const u = this.undo.get(`${cal}|${uid}`);
    if (!u || Date.now() - u.at > 30 * 60000) throw coded("not_found", "Não dá mais para desfazer");
    await this.moveRaw(cal, this.findRaw(cal, uid) || { ...u.before, uid }, u.before, u.key ? [["removePoints", u.key], ["setCheck", u.key, null]] : []);
    this.carros.undoes(cal, uid);
    this.undo.delete(`${cal}|${uid}`);
    this.changed();
    this.refreshCalendar(cal);
  }
};
