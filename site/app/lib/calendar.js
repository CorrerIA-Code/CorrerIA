// Uma agenda guardada no site, com as regras das agendas do Home Assistant (Local Calendar): criar, mudar e apagar um compromisso inteiro, uma vez
// só dele ou daquela vez em diante. O que se repete fica guardado uma vez, com as vezes tiradas (fora) e as mudadas (mudadas).
// As horas ficam na parede da casa («2026-12-28T19:00:00»); o dia todo é só a data, e o fim é o dia seguinte.
// Uma série de fora (external.js) pode trazer as vezes já contadas por quem a guarda (so: [chave]): valem elas, e a regra só diz como repete.
import crypto from "node:crypto";
import { readRule, times } from "./recurrence.js";

const DAY = 86400000;
const TEXTS = { summary: 500, description: 20000, location: 500 };
export const NOT_FOUND = "not_found", INVALID = "invalid_format";

export const refusal = (code, sentence, more = {}) => Object.assign(new Error(sentence), { codigo: code, ...more });
const dd = (n) => String(n).padStart(2, "0");
/** Date (os números em UTC são os da parede da casa) → «2026-12-28T19:00:00», ou só a data. */
export const writeOut = (d, day) => (day ? d.toISOString().slice(0, 10) : d.toISOString().slice(0, 19));
/** A chave de uma vez do que se repete, como a do Home Assistant: 20261228T190000 ou 20261228. */
export const keyOf = (text) => text.replace(/[-:]/g, "");
export const fromKey = (c) => (/^\d{8}$/.test(c) ? `${c.slice(0, 4)}-${c.slice(4, 6)}-${c.slice(6)}` : `${c.slice(0, 4)}-${c.slice(4, 6)}-${c.slice(6, 8)}T${c.slice(9, 11)}:${c.slice(11, 13)}:${c.slice(13, 15)}`);
export const isDay = (t) => /^\d{4}-\d\d-\d\d$/.test(t);

/** Um texto de data (com hora ou sem, com fuso ou sem) → a hora da parede da casa; null quando não é uma data. */
export function wall(text) {
  const t = String(text || "").trim().replace(" ", "T");
  if (/^\d{4}-\d\d-\d\d(T\d\d:\d\d(:\d\d(\.\d+)?)?)?$/.test(t)) {
    const d = new Date(`${isDay(t) ? `${t}T00:00:00` : t}Z`);
    return Number.isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== t.slice(0, 10) ? null : new Date(Math.floor(d / 1000) * 1000);
  }
  const d = new Date(t);
  if (!/T/i.test(t) || !/(?:Z|[+-]\d\d:?\d\d)$/i.test(t) || Number.isNaN(d.getTime())) return null;
  return new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours(), d.getMinutes(), d.getSeconds()));
}

/** «2026-12-28T19:00:00» → com o fuso da casa naquele dia: «2026-12-28T19:00:00-03:00». Uma data fica como está. */
export function withTimeZone(text) {
  if (isDay(text)) return text;
  const m = -new Date(text).getTimezoneOffset(), a = Math.abs(m);
  return `${text}${m < 0 ? "-" : "+"}${dd(Math.floor(a / 60))}:${dd(a % 60)}`;
}

/** O compromisso como os apps mandam → como fica guardado: só o que veio. */
export function cleaned(ev, integer) {
  const o = {};
  for (const [k, max] of Object.entries(TEXTS)) if (ev[k] !== undefined) o[k] = ev[k] === null ? "" : String(ev[k]).slice(0, max);
  const ini = ev.dtstart ?? ev.start, end = ev.dtend ?? ev.end;
  if (ini !== undefined || end !== undefined || integer) {
    const a = wall(ini), b = wall(end), day = isDay(String(ini));
    if (!a || !b || day !== isDay(String(end))) throw refusal(INVALID, "A data do compromisso não vale.");
    if (b < a || (day && +b === +a)) throw refusal(INVALID, "O compromisso acaba antes de começar.");
    o.inicio = writeOut(a, day);
    o.fim = writeOut(b, day);
  }
  if (ev.rrule !== undefined) {
    o.rrule = String(ev.rrule || "").replace(/^RRULE:/i, "").toUpperCase();
    if (o.rrule && !readRule(o.rrule)) throw refusal(INVALID, "Esta repetição não vale.");
  }
  if (integer && !(o.summary || "").trim()) throw refusal(INVALID, "Falta o nome do compromisso.");
  return o;
}

export const parts = (ruleDef) => ruleDef.split(";").filter(Boolean);
/** A regra que acaba antes de `quando` (a hora da parede). */
const untilBefore = (ruleDef, when, day) => [...parts(ruleDef).filter((x) => !/^(UNTIL|COUNT)=/.test(x)), `UNTIL=${keyOf(writeOut(new Date(+when - (day ? DAY : 1000)), day))}`].join(";");

/** As vezes de um que se repete, em ordem, até `fim` (ms): as da regra ou as que vieram contadas. */
const ofTimes = (e, end) => (e.so ? e.so.map((c) => wall(fromKey(c))) : times(wall(e.inicio), e.rrule, end));

/** Um compromisso guardado → como o Home Assistant o entrega aos apps. */
const exit = (uid, e, key, rrule) => ({
  start: withTimeZone(e.inicio),
  end: withTimeZone(e.fim),
  summary: e.summary || "",
  description: e.description || null,
  location: e.location || null,
  uid,
  recurrence_id: key || null,
  rrule: rrule || null,
  all_day: isDay(e.inicio),
});

export class Calendar {
  /** eventos: {uid: {inicio, fim, summary, description, location, rrule, fora: [chave], mudadas: {chave: {…}}}} */
  constructor(events = {}) {
    this.eventos = events;
  }

  _one(uid) {
    if (!Object.hasOwn(this.eventos, uid)) throw refusal(NOT_FOUND, "Este compromisso não existe mais.");
    return this.eventos[uid];
  }

  /** A vez pedida de um compromisso que se repete: {e, dia, quando}. */
  _turn(uid, key) {
    const e = this._one(uid), day = isDay(e.inicio);
    if (!e.rrule || !(day ? /^\d{8}$/ : /^\d{8}T\d{6}Z?$/).test(key)) throw refusal(NOT_FOUND, "Esta vez do compromisso não existe mais.");
    return { e, dia: day, chave: key.replace("Z", ""), quando: wall(fromKey(key)) };
  }

  criar(ev, uid = crypto.randomUUID()) {
    this.eventos[uid] = cleaned(ev, true);
    return uid;
  }

  /** Tira as vezes de `chave` em diante. Devolve as que estavam tiradas ou mudadas dali em diante; apagado: não sobrou nenhuma. */
  _cut(uid, key, when, day) {
    const e = this.eventos[uid], after = { fora: (e.fora || []).filter((c) => c >= key), mudadas: Object.fromEntries(Object.entries(e.mudadas || {}).filter(([c]) => c >= key)) };
    e.rrule = untilBefore(e.rrule, when, day);
    e.fora = (e.fora || []).filter((c) => c < key);
    if (e.so) e.so = e.so.filter((c) => c < key);
    e.mudadas = Object.fromEntries(Object.entries(e.mudadas || {}).filter(([c]) => c < key));
    if (+when <= +wall(e.inicio)) delete this.eventos[uid];
    return after;
  }

  apagar(uid, key, fromThere) {
    if (!key) return this._one(uid), void delete this.eventos[uid];
    const { e, dia: day, quando: when, chave: c } = this._turn(uid, key);
    if (fromThere) return void this._cut(uid, c, when, day);
    e.fora = [...new Set([...(e.fora || []), c])].sort();
    if (e.mudadas) delete e.mudadas[c];
    if (this._first(e) === null) delete this.eventos[uid]; // tirou a última que havia
  }

  _first(e) {
    if (e.so) return wall(e.inicio); // as contadas são só as de perto de hoje: pode haver outras
    for (const v of times(wall(e.inicio), e.rrule)) if (!(e.fora || []).includes(keyOf(writeOut(v, isDay(e.inicio))))) return v;
    return null;
  }

  mudar(uid, ev, key, fromThere) {
    const newItem = cleaned(ev, false);
    if (!key) {
      const e = this._one(uid);
      const before = e.inicio;
      Object.assign(e, newItem);
      if (!e.rrule) delete e.fora, delete e.mudadas;
      else this._carryOver(e, e, before);
      return uid;
    }
    const { e, dia: day, quando: when, chave: c } = this._turn(uid, key), ofThisOne = this.ofThisOne(e, c);
    if (!fromThere) {
      delete newItem.rrule;
      e.mudadas = { ...e.mudadas, [c]: { ...this._base(e), ...ofThisOne, ...(e.mudadas || {})[c], ...newItem } };
      return uid;
    }
    if (e.mudadas) delete e.mudadas[c]; // Esta vez, mudada antes sozinha, leva o que a pessoa escreveu agora, como as próximas
    if (+when <= +wall(e.inicio)) return this.mudar(uid, ev); // da primeira em diante é o compromisso inteiro
    const other = { ...this._base(e), ...ofThisOne, rrule: e.rrule, ...newItem };
    const hisTimes = /COUNT=(\d+)/.exec(e.rrule);
    if (hisTimes && other.rrule === e.rrule) { // «10 vezes», mudado na 4ª: a parte nova tem as 7 que faltam
      let were = 0;
      for (const v of times(wall(e.inicio), e.rrule, +when - 1)) were += v ? 1 : 0;
      other.rrule = e.rrule.replace(/COUNT=\d+/, `COUNT=${Math.max(1, hisTimes[1] - were)}`);
    }
    const after = this._cut(uid, c, when, day);
    if (other.rrule) this._carryOver(other, after, ofThisOne.inicio);
    const id = crypto.randomUUID();
    this.eventos[id] = other;
    return id;
  }

  /** O começo e o fim que a vez `c` tem pela regra. */
  ofThisOne(e, c) {
    const day = isDay(e.inicio), when = wall(fromKey(c));
    return { inicio: writeOut(when, day), fim: writeOut(new Date(+when + (wall(e.fim) - wall(e.inicio))), day) };
  }

  _base(e) {
    return Object.fromEntries(Object.keys(TEXTS).filter((k) => e[k] !== undefined).map((k) => [k, e[k]]));
  }

  /** As vezes tiradas e as mudadas acompanham o compromisso que mudou de hora ou de dia. */
  _carryOver(e, src, before) {
    const day = isDay(e.inicio), step = wall(e.inicio) - wall(before);
    const newOne = (c) => keyOf(writeOut(new Date(+wall(fromKey(c)) + step), day));
    if (!step && day === isDay(before)) return void Object.assign(e, { fora: src.fora || [], mudadas: src.mudadas || {} });
    e.fora = (src.fora || []).map(newOne);
    e.mudadas = Object.fromEntries(Object.entries(src.mudadas || {}).map(([c, x]) => [newOne(c), x]));
  }

  /** O compromisso de agora ou, sem nenhum, o próximo; null quando não há mais nada. */
  proximo(already) {
    let m = null;
    const sees = (uid, e, start, lasts, key) => {
      if (+start + lasts > +already && (!m || +start < +m.inicio)) m = { uid, e, inicio: start, dura: lasts, chave: key };
      return +start + lasts > +already;
    };
    for (const [uid, e] of Object.entries(this.eventos)) {
      const a = wall(e.inicio), lasts = wall(e.fim) - a, changedList = e.mudadas || {};
      if (!e.rrule) sees(uid, e, a, lasts);
      else {
        for (const v of ofTimes(e)) {
          const c = keyOf(writeOut(v, isDay(e.inicio)));
          if ((e.fora || []).includes(c) || Object.hasOwn(changedList, c)) continue;
          if (sees(uid, e, v, lasts, c)) break;
        }
        for (const [c, x] of Object.entries(changedList)) sees(uid, x, wall(x.inicio), wall(x.fim) - wall(x.inicio), c);
      }
    }
    if (!m) return null;
    const day = isDay(m.e.inicio);
    return exit(m.uid, { ...m.e, inicio: writeOut(m.inicio, day), fim: writeOut(new Date(+m.inicio + m.dura), day) }, m.chave, m.e.rrule);
  }

  /** O que há entre `de` e `ate` (Date na hora da parede), em ordem. */
  between(src, until) {
    const l = [];
    const fits = (a, b) => a < +until && (b > +src || (a === b && a >= +src));
    for (const [uid, e] of Object.entries(this.eventos)) {
      const day = isDay(e.inicio), a = +wall(e.inicio), lasts = wall(e.fim) - a;
      if (!e.rrule) {
        if (fits(a, a + lasts)) l.push(exit(uid, e));
        continue;
      }
      const outside = new Set(e.fora || []), changedList = e.mudadas || {};
      for (const v of a < +until ? ofTimes(e, +until) : []) {
        if (!fits(+v, +v + lasts)) continue;
        const start = writeOut(v, day), c = keyOf(start);
        if (!outside.has(c) && !Object.hasOwn(changedList, c)) l.push(exit(uid, { ...e, inicio: start, fim: writeOut(new Date(+v + lasts), day) }, c, e.rrule));
      }
      for (const [c, x] of Object.entries(changedList)) if (fits(+wall(x.inicio), +wall(x.fim))) l.push(exit(uid, x, c));
    }
    const when = (x) => +new Date(x.all_day ? `${x.start}T00:00:00` : x.start);
    return l.map((x) => [when(x), x]).sort((x, y) => x[0] - y[0]).map((x) => x[1]);
  }
}
