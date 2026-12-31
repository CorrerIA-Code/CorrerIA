// Feito, Feito em parte, Pular e Desfazer de uma rotina, um remédio ou uma conta, com a vez de quem se reveza e o que resta do remédio.
import { parseKind, occurrenceKey, partIdOf, partsRest, maintDone, skipNext, toTomorrow, foldText, buildDescription, afterStuck, afterCopies, addEvery, whereOf, recreatedFrom, oneMoreTime, partOwner } from "./kinds.js";
import { medKey } from "../ai/medicine-info.js";
import { leavesDose } from "./medicine-stock.js";
import { dayOf } from "../data/series.js";
import { theyTakeTurns, shiftsOf, currentId, afterOf, inTurn, timeOfDay } from "./take-turns.js";
import { toIsoDay } from "../shared/dates.js";
import { F, startOfDay, coded } from "./home-values.js";

/** Feito em parte and Concluir com uma parte: 25, 50 or 75%. */
export const FRACS = [0.25, 0.5, 0.75];

/** Concluir com uma parte: that part of the points of a routine. */
const fracPoints = (points, frac) => (points > 0 ? Math.round(points * frac) : 0);

export const MarkDone = (Base) => class extends Base {
  /** The mark of an event; none when the one under its key is of another time of the routine (oneMoreTime). */
  marcaDe(o) {
    const c = this.store.data.checks[o.key] || null;
    return c && o.k.after && !o.raw.rrule && oneMoreTime(c) ? null : c;
  }

  /**
   * The mark of a routine that comes back N days after done, all done today, under the key it had then. Pular and Feito em parte of today are not
   * it: this time is still to do.
   */
  doneToday({ cal, raw, k }, day = new Date()) {
    const today = toIsoDay(day);
    return Object.values(this.store.data.checks).find((v) => v && v.moved && v.kind !== "manutencao" && !v.skipped && !v.part && v.moved.day === today && v.moved.cal === cal && (v.moved.uid === raw.uid || recreatedFrom(v, cal, raw, k)));
  }

  /** Before a new mark on that key: the one of another time stays, with its points, under a key with its day (passos do fecha). */
  releaseMark(o) {
    const c = this.store.data.checks[o.key];
    if (!c || this.marcaDe(o)) return [];
    const i = o.key.lastIndexOf("|");
    return [["mudaChave", o.key, `${o.key.slice(0, i)}|${c.moved.day}${o.key.slice(i)}`]];
  }

  /**
   * O que um Feito, um Pular ou um Desfazer muda nos dados, com o evento já no dia dele: [[o que fazer, …com o quê]]. É uma lista porque vai no
   * diário da troca (data/swap-event.js): se o Home Assistant cai no meio, ela é feita quando ele volta.
   */
  fecha(steps) {
    const { store } = this;
    const does = {
      mudaChave: (src, to) => store.mudaChave(src, to),
      setCheck: (key, v) => store.setCheck(key, v),
      setParts: (id, v) => store.setParts(id, v),
      removePoints: (key) => store.removePoints(key),
      darPontos: (e, who) => this.darPontos(e, who),
      dropPart: (part) => this.dropPart(part),
      setVez: (id, v) => store.setVez(id, v),
    };
    for (const [name, ...with_] of steps) if (does[name]) does[name](...with_);
  }

  /**
   * Marks (or unmarks) an occurrence as done. `who` is the person who did it: a chore or maintenance with points gives them to that person. frac (a
   * routine: 0.5 or 0.75): done, but with only that part ("Concluir com 50%"): that part of the points, and no rest for the next day. em: when it
   * was done, for one done in the ResolvIA with this app closed.
   */
  check(key, done, by, kind, who = "", frac = 0, at = 0) {
    frac = done && FRACS.includes(frac) ? frac : 0;
    key = this.trocas.chave(key); // A tela, o ResolvIA ou o celular ainda com o uid de antes
    const o = done ? this.findOccurrence(key) : null;
    const c = o ? this.marcaDe(o) : this.store.data.checks[key];
    // A tela ainda com o dia de antes: o Feito é do dia em que ele está, e a resposta diz a chave (o Foi…, o Desfazer)
    const now = done && !o && !c ? this.onCurrentDay(key) : key;
    if (now !== key) return Promise.resolve(this.check(now, done, by, kind, who, frac, at)).then((r) => ({ key: now, ...r }));
    if (c && c.moved) {
      // a routine that already moved to its next date: Desfazer moves it back; a late "Quem fez?" only changes who
      if (!done) return this.afterUndo(key, c);
      // (not of Pular nor of Feito em parte, when the calendar has not moved it yet: this time is still to do)
      if (!o || !(c.skipped || c.part)) return this.afterWho(key, who, by);
    }
    if (o && o.k.kind === "rotina" && o.k.after && !o.raw.rrule) return this.afterDone(o, key, by, who, frac, at);
    // Feito em parte: Desfazer of a part (the one before comes back) or of the rest (the parts come back)
    if (!done && c && (c.part || c.parts)) return this.partUndo(key, c);
    const person = this.quemFez(who);
    // the rest of a routine done in part: the points that are left, and the parts kept for Desfazer
    // (a já feita, marcada de novo por outro celular ou pela Conversa, continua sendo só o resto: as partes estão na marca)
    const already = (done && c && !c.part && c.parts) || null;
    const pid = already ? already.id : o && o.k.kind === "rotina" ? this.partId(o) : "";
    const pc = already || (pid ? this.store.data.parts[pid] : null);
    const didRemove = this.boxDose(o, c, done);
    const { era: was, passa: passes } = done ? this.passTurn(o, c) : { era: null, passa: this.giveBackTurn(key.slice(0, key.lastIndexOf("|")), c) };
    this.store.setCheck(key, done ? { ...(at ? { at: new Date(at).toISOString() } : {}), by: person || who || by, kind, ...(frac ? { frac } : {}), ...(pc ? { parts: { ...pc, id: pid } } : {}), ...(didRemove ? { tirou: didRemove } : {}), ...(was ? { vez: was } : {}) } : null);
    this.fecha(passes);
    if (pc) this.store.setParts(pid, null);
    if (done) {
      this.clearAlert(key).catch(() => {});
      const points = o ? (frac ? fracPoints(o.k.points, frac) : partsRest(o.k.points, pc)) : 0;
      this.darPontos({ key, points, title: o ? (frac ? `${o.raw.summary} · ${Math.round(frac * 100)}%` : pc ? `${o.raw.summary} · o resto` : o.raw.summary) : "", kind: o ? o.k.kind : kind, ...this.onItsDay(at) }, who);
    } else this.store.removePoints(key);
    this.changed();
  }

  /**
   * O Tomei tira a dose do que há em casa, e o Desfazer e o Pular devolvem o que ela tirou. A resposta vai na marca ({chave, n}):
   * a dose já tomada, marcada de novo, não tira outra vez.
   */
  boxDose(o, c, done) {
    const hasLeft = (c && !c.skipped && c.tirou) || null;
    if (!done) {
      if (hasLeft) this.store.sumStock(hasLeft.chave, hasLeft.n);
      return null;
    }
    if (c && !c.skipped) return hasLeft;
    if (!o || o.k.kind !== "remedio") return null;
    const key = medKey(o.raw.summary, o.k.who);
    const e = this.store.data.estoque[key];
    return e ? this.store.takeStock(key, leavesDose(o.k.dose, e.sai)) : null;
  }

  /** O remédio mudou de nome ou de pessoa (não só um dia): o que há em casa vai junto, se nenhum outro horário ficou com o de antes. */
  medicineChanged(was, event, uid) {
    const [a, b] = [was, event].map((e) => (e && parseKind(e.description)) || {});
    if (a.kind !== "remedio" || b.kind !== "remedio") return;
    const [src, to] = [medKey(was.summary, a.who), medKey(event.summary, b.who)];
    if (src === to || !this.store.data.estoque[src]) return;
    const today = startOfDay(new Date()).getTime();
    for (const o of this.occurrences()) if (o.k.kind === "remedio" && o.start >= today && o.raw.uid !== uid && medKey(o.raw.summary, o.k.who) === src) return;
    this.store.changeStock(src, to, event.summary, b.who || "");
    this.changed();
  }

  /** De quem é a vez em cada rotina que reveza (shiftsOf). */
  turnos(occs = [...this.occurrences()], now = Date.now()) {
    if (!occs.some((o) => theyTakeTurns(o.k))) return new Map();
    const { app, vez: occasion } = this.store.data;
    // quem já foi da casa (do Home Assistant ou de Mais › Família) e não é mais sai da ordem
    const outside = this.persons.size ? this.store.conhece([...[...this.persons.values()].map((p) => p.name), ...Object.keys(app.people || {})]) : [];
    return shiftsOf({ ocorrencias: occs, vezes: occasion, fora: outside, marcaDe: (o) => this.marcaDe(o), now, away: app.away || null, feriados: app.feriados !== false });
  }

  /**
   * A rotina que reveza ficou feita, por quem for: quem estava na vez (era, que vai na marca) e os passos do fecha que passam a vez a
   * quem vem depois. A já feita, marcada de novo (o Quem fez?), não passa outra vez; a feita antes do dia, com uma mais antiga por
   * fazer, também não: a mais antiga continua de quem está na vez.
   */
  passTurn(o, c = null) {
    if (c && !c.skipped && !c.part) return { era: c.vez || null, passa: [] };
    const id = o ? currentId(o.cal, o.raw) : "";
    const t = o && theyTakeTurns(o.k) ? this.turnos().get(id) : null;
    if (!t || (t.dias && dayOf(o.raw.start) > t.ate)) return { era: null, passa: [] };
    const order = o.k.reveza;
    return { era: inTurn(order, t.vez), passa: [["setVez", id, { ...inTurn(order, afterOf(t.ordem, t.vez)), rotina: foldText(o.raw.summary) }]] };
  }

  /** O Desfazer: a vez volta a quem estava nela (os passos do fecha). */
  giveBackTurn(id, c) {
    return c && c.vez ? [["setVez", id, { ...this.store.data.vez[id], ...c.vez }]] : [];
  }

  /** Quem faz a rotina de um evento da agenda: a pessoa dela ou, na que reveza, quem está na vez naquele dia ("": não dá para dizer). */
  quemFaz(cal, raw, k) {
    return k.reveza ? timeOfDay(((this.index && this.index.vezes) || {})[currentId(cal, raw)], dayOf(raw.start)) : k.who || "";
  }

  /** Where what was done of this routine is kept (by its name, for one that moves; by the occurrence, otherwise). */
  partId(o) {
    return partIdOf(o.cal, o.raw, o.k, o.key, this.store.data.parts);
  }

  /**
   * Feito em parte: 25, 50 or 75% of a routine (Rotina da casa › 25% · 50% · 75% · Tudo, then who did it). The person
   * gets that part of the points; the rest goes to the next day: one that comes back N days after done moves to
   * tomorrow (its history and its N days only when it is all done); one of fixed days shows again tomorrow ("ficou de
   * ontem"), for a week. What is left or less: the rest, all done (check).
   */
  part(key, frac, by, who = "") {
    // a revisão: um de cada vez. A rotina que volta N dias depois espera o calendário (moveRaw) no meio; dois «feito em
    // parte» juntos liam a mesma lista, e o segundo gravava por cima da parte do primeiro (com os pontos dos dois)
    const occasion = (this._partVez || Promise.resolve()).then(() => this._part(key, frac, by, who));
    this._partVez = occasion.catch(() => {});
    return occasion;
  }

  async _part(key, frac, by, who) {
    if (!FRACS.includes(frac)) throw coded("invalid_format", "Escolha 25%, 50% ou 75%");
    key = this.trocas.chave(key);
    const o = this.findOccurrence(key);
    if (!o || o.k.kind !== "rotina") throw coded("not_found", "Não achei essa rotina");
    const id = this.partId(o);
    const cur = this.store.data.parts[id] || { done: 0, list: [] };
    if (cur.done + frac > 0.99) return this.check(key, true, by, "rotina", who);
    const c = this.marcaDe(o);
    if (c && !c.part) throw coded("invalid_format", "Essa rotina já está feita");
    const person = this.quemFez(who);
    const points = o.k.points > 0 && this.whoWins(who).length ? Math.round(o.k.points * frac) : 0;
    const entry = `${key}|parte|${Date.now()}${cur.list.length ? `-${cur.list.length}` : ""}`; // a revisão: duas no mesmo milissegundo, cada uma a sua
    const pct = Math.round(frac * 100);
    const moving = !!o.k.after && !o.raw.rrule;
    const at = new Date().toISOString();
    const event = moving ? toTomorrow(o.raw, new Date()) : null;
    const steps = [
      ...(moving ? this.releaseMark(o) : []),
      ...(points > 0 ? [["darPontos", { key: entry, at, points, title: `${o.raw.summary} · ${pct}%`, kind: "rotina" }, who]] : []),
      ["setParts", id, { list: [...cur.list, { frac, entry, by: person || who || by, points, at }], ...(moving ? partOwner(o.cal, o.raw, o.k) : {}) }],
      ["setCheck", key, { at, by: person || who || by, kind: "rotina", part: { frac, entry, id }, ...(moving ? { moved: this.movedMark(o, event) } : {}) }],
    ];
    // the event first (a calendar that refuses: nothing changes here)
    if (moving) {
      const already = this.doneToday(o);
      if (already) return { moved: false, ja: true, by: already.by };
      this.lastMove = Date.now();
      await this.moveRaw(o.cal, o.raw, event, steps);
    } else this.fecha(steps);
    this.log.info(`Rotina feita em parte (${pct}%): ${o.raw.summary} (${person || who || by}); o resto amanhã`);
    if (moving) this.refreshCalendar(o.cal);
    this.changed();
    return { done: cur.done + frac, points };
  }

  /** Desfazer of a part or of the rest, for a routine of fixed days (the one that moves: afterUndo). */
  partUndo(key, c) {
    if (c.parts) {
      // the rest (or Pular) undone: the parts come back, the last one marked as before
      const id = c.parts.id || key;
      this.store.setParts(id, c.parts);
      const last = c.parts.list[c.parts.list.length - 1];
      this.store.setCheck(key, { by: last.by, kind: "rotina", at: last.at, part: { frac: last.frac, entry: last.entry, id } });
      this.store.removePoints(key);
      this.fecha(this.giveBackTurn(key.slice(0, key.lastIndexOf("|")), c));
    } else {
      // a part undone: its points go; the one before comes back (or nothing)
      const last = this.dropPart(c.part);
      this.store.setCheck(key, last ? { by: last.by, kind: "rotina", at: last.at, part: { frac: last.frac, entry: last.entry, id: c.part.id || key } } : null);
    }
    this.changed();
    return null;
  }

  /** Takes a part out (its points too); returns the one before it, if any. */
  dropPart(part) {
    const { parts } = this.store.data;
    const has = (id) => !!parts[id] && parts[id].list.some((p) => p.entry === part.entry);
    const id = has(part.id) ? part.id : Object.keys(parts).find(has); // A do nome pode ser já a de outra rotina
    const list = id ? parts[id].list.filter((p) => p.entry !== part.entry) : [];
    this.store.removePoints(part.entry);
    if (id) this.store.setParts(id, list.length ? { ...parts[id], list } : null);
    return list[list.length - 1] || null;
  }

  /**
   * Pular: this time of a routine is not done, and leaves the list (no points, nothing in its history). One that comes back N days after done goes
   * to its next date (skipNext). A dose of a medicine skipped (not taken on purpose): no alert, not late, out of the count of the day. A
   * maintenance: maintSkip, or the next occurrence of a repeating one.
   */
  async skip(key, by) {
    key = this.trocas.chave(key);
    const o = this.findOccurrence(key);
    if (o && o.k.kind === "remedio") {
      this.boxDose(null, this.marcaDe(o), false);
      this.store.setCheck(key, { by, kind: "remedio", skipped: true });
      this.clearAlert(key).catch(() => {});
      this.changed();
      return { skipped: true };
    }
    if (!o || !["rotina", "manutencao"].includes(o.k.kind)) throw coded("not_found", "Não achei essa rotina");
    if (o.k.kind === "manutencao" && !o.raw.rrule) return this.maintSkip(o.cal, o.raw.uid, by);
    if (o.k.kind === "rotina" && o.k.after && !o.raw.rrule) return this.afterSkip(o, key, by);
    // done in part: Pular ends it with the parts done (their points stay)
    const pid = o.k.kind === "rotina" ? this.partId(o) : "";
    const pc = pid ? this.store.data.parts[pid] : null;
    this.store.setCheck(key, { by, kind: o.k.kind, skipped: true, ...(pc ? { parts: { ...pc, id: pid } } : {}) });
    if (pc) this.store.setParts(pid, null);
    this.store.removePoints(key);
    this.changed();
    return { skipped: true };
  }

  async afterSkip(o, key, by) {
    this.lastMove = Date.now();
    const { cal, raw, k } = o;
    const today = new Date();
    const event = skipNext(raw, k, today);
    const pid = this.partId(o);
    const pc = this.store.data.parts[pid];
    await this.moveRaw(cal, raw, event, [
      ...this.releaseMark(o),
      ["setCheck", key, { at: today.toISOString(), by, kind: "rotina", skipped: true, moved: this.movedMark(o, event), ...(pc ? { parts: { ...pc, id: pid } } : {}) }],
      ...(pc ? [["setParts", pid, null]] : []),
      ["removePoints", key],
    ]);
    this.log.info(`Rotina pulada: ${raw.summary}; volta em ${event.start.slice(0, 10)}`);
    this.refreshCalendar(cal);
    this.changed();
    return { skipped: true, moved: true, next: event.start.slice(0, 10) };
  }

  /** Where a routine that comes back N days after done (or a maintenance) was before it moved to `event`, for its mark. */
  movedMark({ cal, raw, k }, event, recreated = !(this.features(cal) & F.UPDATE), done = new Date()) {
    return { cal, uid: raw.uid, start: raw.start, end: raw.end, day: toIsoDay(done), summary: raw.summary || "", ...(recreated ? { recreated: true, next: event.start.slice(0, 10), who: k.who || "", onde: whereOf(k) } : {}) };
  }

  /**
   * The key of an event that went to another day since the screen was drawn (a Desfazer a slow phone has not shown yet): one that doesn't repeat is
   * found by its uid, on the day it is now. The key itself, when it is not one of those.
   */
  onCurrentDay(key) {
    const [i, f] = [key.indexOf("|"), key.lastIndexOf("|")];
    const raw = this.findRaw(key.slice(0, i), key.slice(i + 1, f));
    return raw && !raw.rrule && !raw.recurrence_id ? occurrenceKey(key.slice(0, i), raw) : key;
  }

  /**
   * A routine that comes back N days after being done ("Volta: 2 dias depois de feita"): the event moves to today + N (only the next one is ever in
   * the calendar), with today in its history; the check keeps where it was, for Desfazer. A copy left behind (the routine is already ahead, in
   * another event) only leaves the calendar; and one already done today says so (`ja`), for no screen to say Feito.
   */
  async afterDone(o, key, by, who = "", frac = 0, moment = 0) {
    this.lastMove = Date.now();
    const { cal, raw, k } = o;
    const today = moment ? new Date(moment) : new Date();
    // already done today (the moved event marked again from the calendar): nothing to do
    const already = this.doneToday(o, today);
    if (already) return { moved: false, ja: true, by: already.by };
    const event = maintDone(raw, { ...k, every: k.after }, today);
    const backup = afterCopies([...this.occurrences()]).has(raw);
    const person = this.quemFez(who);
    // the rest of one done in part: the points that are left; the parts kept for Desfazer
    const pid = this.partId(o);
    const pc = this.store.data.parts[pid];
    // left by the calendar on the day it was done: this time was due N days after that day
    const stopPoint = afterStuck(raw, k);
    const due = stopPoint ? toIsoDay(addEvery(new Date(`${stopPoint}T00:00:00`), k.after)) : "";
    const points = frac ? fracPoints(k.points, frac) : partsRest(k.points, pc);
    const at = today.toISOString();
    const moved = { ...this.movedMark(o, event, backup ? false : undefined, today), ...(due ? { due } : {}), ...(backup ? { copy: true } : {}) };
    const { era: was, passa: passes } = backup ? { era: null, passa: [] } : this.passTurn(o);
    const steps = [
      ...this.releaseMark(o),
      ["setCheck", key, { at, by: person || who || by, kind: "rotina", ...(moment ? { visto: new Date().toISOString() } : {}), ...(frac ? { frac } : {}), moved, ...(pc ? { parts: { ...pc, id: pid } } : {}), ...(was ? { vez: was } : {}) }],
      ...passes,
      ...(pc ? [["setParts", pid, null]] : []),
      ["darPontos", { key, ...(moment ? this.onItsDay(moment) : { at }), points, title: frac ? `${raw.summary} · ${Math.round(frac * 100)}%` : pc ? `${raw.summary} · o resto` : raw.summary, kind: "rotina" }, who],
    ];
    if (backup) {
      if (this.features(cal) & F.DELETE) await this.ha.send({ type: "calendar/event/delete", entity_id: cal, uid: raw.uid });
      this.fecha(steps);
    } else await this.moveRaw(cal, raw, event, steps);
    this.log.info(`Rotina feita: ${raw.summary} (${person || who || by}); ${backup ? "a cópia que ficou saiu do calendário" : `volta em ${event.start.slice(0, 10)}`}`);
    this.refreshCalendar(cal);
    this.changed();
    return { moved: true, ...(backup ? {} : { next: event.start.slice(0, 10) }) };
  }

  /**
   * The event of a routine (or a maintenance) that moved (a recreated one has a new uid: found by its name; And its person, first the one with that
   * day or on the date it went to). The old one, only when the new one is not there yet.
   */
  movedRaw(m, kind = "rotina") {
    const raw = this.findRaw(m.cal, m.uid);
    if (!m.recreated || (m.certo && raw)) return raw;
    const identical = (k) => !!k && (kind === "manutencao" ? k.kind === kind : !!k.after) && (m.who === undefined || m.who === (k.who || "")) && (m.onde === undefined || m.onde === whereOf(k));
    const list = this.eventosDe(m.cal).filter((e) => e.uid !== m.uid && e.summary === m.summary && !e.rrule).map((e) => [e, parseKind(e.description)]).filter(([, k]) => identical(k));
    const found = list.find(([e, k]) => recreatedFrom({ kind, moved: m }, m.cal, e, k)) || (raw ? null : list[0]);
    return found ? found[0] : raw || null;
  }

  /** Desfazer of a routine (or a maintenance) that moved: back to where it was, without today in its history. */
  async afterUndo(key, c) {
    this.lastMove = Date.now();
    const m = c.moved;
    // Feito em parte: a part undone takes its points; the rest (or Pular) undone brings the parts back
    const steps = [["setCheck", key, null], ["removePoints", key], ...(c.part ? [["dropPart", c.part]] : []), ...(c.parts && c.parts.id ? [["setParts", c.parts.id, c.parts]] : [])];
    // (a copy left behind only left the calendar: the routine, ahead in another event, stays where it is)
    const raw = m.copy ? null : this.movedRaw(m, c.kind);
    if (raw) {
      steps.push(...this.giveBackTurn(currentId(m.cal, raw), c));
      const k = parseKind(raw.description);
      // (a skipped one and a part did not touch its history)
      const description = k && ["rotina", "manutencao"].includes(k.kind) && !c.skipped && !c.part ? buildDescription({ ...k, history: (k.history || []).filter((d) => d !== m.day) }) : raw.description || "";
      const event = { summary: raw.summary, start: m.start, end: m.end, description, ...(raw.location ? { location: raw.location } : {}) };
      await this.moveRaw(m.cal, raw, event, steps);
      if (m.recreated) this.voltaram.set(key, { ...m, next: String(m.start).slice(0, 10), at: Date.now() });
      this.refreshCalendar(m.cal);
    } else this.fecha(steps);
    this.changed();
    return { moved: false };
  }

  /** "Quem fez?" answered after a routine already moved: only who (and the points) change. */
  afterWho(key, who, by) {
    const person = this.participant(who);
    const c = this.store.data.checks[key];
    if (!c || !person) return null;
    this.store.setCheck(key, { ...c, by: person });
    const raw = this.movedRaw(c.moved, c.kind);
    const k = raw && parseKind(raw.description);
    const e = this.store.pointsByKey(key);
    if (e) this.store.addPoints({ ...e, who: person });
    else if (k && k.points > 0) this.store.addPoints({ key, who: person, points: k.points, title: raw.summary, kind: k.kind, ...this.onItsDay(Date.parse(c.at)) });
    this.changed();
    return null;
  }
};
