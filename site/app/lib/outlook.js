// A agenda do Outlook (Microsoft Graph), com as regras da calendar.js: ler e gravar lá. Quem guarda a cópia é a external.js.
//   https://learn.microsoft.com/graph/api/resources/event e …/graph/api/calendar-list-calendarview (as vezes já contadas, até 1000 por página)
//   https://learn.microsoft.com/graph/outlook-schedule-recurring-events (as repetições que o Outlook aceita)
// Só a agenda principal tem o «o que mudou desde a última vez» (event-delta): aqui, de 5 em 5 minutos vão só as marcas dos dias perto de hoje,
// e a leitura inteira quando uma delas mudou ou passou uma hora. As horas vêm em UTC, que é como o Graph responde sem pedir outra coisa.
import crypto from "node:crypto";
import { Calendar, INVALID, NOT_FOUND, keyOf, isDay, writeOut, cleaned, wall, refusal } from "./calendar.js";
import { NO_NAME, difference, timezone, instant, nothingVal, insteadOf } from "./google.js";
import { windowsZone } from "./outside-lists.js";
import { readRule, times } from "./recurrence.js";
import { perPage } from "./page-sizes.js";

const DAY = 86400000, HOUR = 3600000, BEFORE = 730 * DAY, AFTER = 800 * DAY;
const FAR_EVERY = 7 * DAY; // de quanto em quanto lê os de mais de BEFORE atrás e os de mais de AFTER à frente: quase nunca mudam, e podem ser muitos
const THERE_ONLY = "Este compromisso repete de um jeito que só o Outlook muda: mude a hora e a repetição lá.";
const FIELDS = "id,type,seriesMasterId,originalStart,subject,body,location,start,end,isAllDay,isCancelled,responseStatus";
const TEXT = { prefer: 'outlook.body-content-type="text"' }; // sem isto, a descrição vem com as marcas de página
const DAYS = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"], NOS = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"];
const WHICH = { 1: "first", 2: "second", 3: "third", 4: "fourth", "-1": "last" };

// ---- a repetição: a regra daqui (RRULE) e a de lá (patternedRecurrence)
const notAccepted = () => refusal(INVALID, "O Outlook não aceita esta repetição. Escolha outra.");

/** O dia do mês que a regra diz: o 31 do Outlook é o último dia nos meses curtos, como o «28, 29, 30 ou 31, o último que houver» do CronologIA. */
function dayOfMonth(r, fromStart) {
  const l = r.doMes.slice().sort((a, b) => a - b), last = r.pos.length === 1 && r.pos[0] === -1;
  if (!l.length && !r.pos.length) return fromStart;
  if (l.length === 1 && l[0] === -1 && (last || !r.pos.length)) return 31;
  if (l.length === 1 && l[0] > 0 && !r.pos.length) return l[0];
  if (last && l.length > 1 && l.every((d, i) => d === 28 + i)) return l.at(-1);
  throw notAccepted();
}

export function toThere(ruleDef, start) {
  const r = readRule(ruleDef), day = wall(start), p = { interval: r.cada }, week = r.dias.map((d) => DAYS[d.d]);
  if (r.freq === "DAILY" || r.freq === "WEEKLY") {
    if (r.doMes.length || r.meses.length || r.pos.length || (r.freq === "DAILY" && week.length && r.cada > 1)) throw notAccepted();
    if (r.freq === "DAILY" && !week.length) p.type = "daily";
    else Object.assign(p, { type: "weekly", daysOfWeek: week.length ? week : [DAYS[day.getUTCDay()]], firstDayOfWeek: DAYS[r.semana] });
  } else {
    if (r.meses.length > (r.freq === "YEARLY" ? 1 : 0)) throw notAccepted();
    if (r.dias.length) { // «a segunda terça», «o último dia útil»
      const n = r.dias.every((d) => d.n) ? (r.dias.length === 1 && !r.pos.length ? r.dias[0].n : 0) : r.dias.some((d) => d.n) || r.pos.length !== 1 ? 0 : r.pos[0];
      if (!WHICH[n] || r.doMes.length || (r.freq === "YEARLY" && !r.meses.length)) throw notAccepted();
      Object.assign(p, { type: "relativeMonthly", daysOfWeek: week, index: WHICH[n] });
    } else Object.assign(p, { type: "absoluteMonthly", dayOfMonth: dayOfMonth(r, day.getUTCDate()) });
    if (r.freq === "YEARLY") Object.assign(p, { type: p.type.replace("Monthly", "Yearly"), month: r.meses[0] || day.getUTCMonth() + 1 });
  }
  // o fim daqui tem hora («até as 18:59 do dia 25»); o de lá é o último dia que ainda tem
  const range = { startDate: start.slice(0, 10), recurrenceTimeZone: thereTimezone(), type: "noEnd" };
  if (r.vezes) Object.assign(range, { type: "numbered", numberOfOccurrences: r.vezes });
  else if (r.ate) Object.assign(range, { type: "endDate", endDate: writeOut(new Date(r.ate - (day % DAY)), true) });
  return { pattern: p, range };
}

export function toHere({ pattern: p, range: r }, start) {
  const day = wall(start), week = (p.daysOfWeek || []).map((d) => NOS[DAYS.indexOf(d.toLowerCase())]), kind = p.type.toLowerCase(), l = [];
  const freq = kind === "daily" ? "DAILY" : kind === "weekly" ? "WEEKLY" : kind.endsWith("yearly") ? "YEARLY" : "MONTHLY", d = p.dayOfMonth;
  l.push(`FREQ=${freq}`);
  if (p.interval > 1) l.push(`INTERVAL=${p.interval}`);
  if (freq === "WEEKLY") {
    l.push(`BYDAY=${week.join(",")}`);
    if (p.interval > 1) l.push(`WKST=${NOS[Math.max(0, DAYS.indexOf(String(p.firstDayOfWeek).toLowerCase()))]}`);
  }
  if (kind.startsWith("relative")) {
    const n = Object.keys(WHICH).find((k) => WHICH[k] === String(p.index || "first").toLowerCase());
    if (freq === "YEARLY") l.push(`BYMONTH=${p.month}`);
    l.push(...(week.length === 1 ? [`BYDAY=${n}${week[0]}`] : [`BYDAY=${week.join(",")}`, `BYSETPOS=${n}`]));
  } else if (kind.startsWith("absolute") && (d > 28 || d !== day.getUTCDate() || (p.month && p.month !== day.getUTCMonth() + 1))) {
    if (freq === "YEARLY") l.push(`BYMONTH=${p.month}`);
    l.push(...(d > 28 ? [`BYMONTHDAY=${[28, 29, 30, 31].filter((x) => x <= d)}`, "BYSETPOS=-1"] : [`BYMONTHDAY=${d}`]));
  }
  if (r.type === "numbered") l.push(`COUNT=${r.numberOfOccurrences}`);
  if (r.type === "endDate") l.push(`UNTIL=${keyOf(isDay(start) ? r.endDate : `${r.endDate}T23:59:59`)}`);
  return l.join(";");
}

// ---- um compromisso
const thereTimezone = () => windowsZone(timezone());
const stripSeconds = (p) => p.dateTime.slice(0, 19);
/** A hora que veio (UTC) na da casa. O dia todo vem à meia-noite, sem fuso; com hora, é a meia-noite de quem criou. */
const point = (p, day) => (day && stripSeconds(p).endsWith("T00:00:00") ? p.dateTime.slice(0, 10) : writeOut(wall(`${stripSeconds(p)}Z`), day));
const kept = (e) => ({
  inicio: point(e.start, e.isAllDay), fim: point(e.end, e.isAllDay), summary: e.subject || NO_NAME,
  description: String((e.body || {}).content || "").replace(/\r\n?/g, "\n").trim(), location: (e.location || {}).displayName || "",
});
const doesNotShow = (e) => e.isCancelled || (e.responseStatus || {}).response === "declined";
/** De que vez da série é: a mudada diz a hora que tinha (originalStart, em UTC). */
const turnKey = (x, day) => keyOf(point(x.type === "exception" && x.originalStart ? { dateTime: x.originalStart } : x.start, day));

const schedule = (e) => {
  const day = isDay(e.inicio), p = (t) => ({ dateTime: day ? `${t}T00:00:00` : t, timeZone: thereTimezone() });
  return { isAllDay: day, start: p(e.inicio), end: p(e.fim) };
};
const textsThere = (t) => ({
  ...(t.summary === undefined ? {} : { subject: t.summary }),
  ...(t.description === undefined ? {} : { body: { contentType: "text", content: t.description } }),
  ...(t.location === undefined ? {} : { location: { displayName: t.location } }),
});
const body = (m, e) => ({ ...textsThere(m.textos), ...(m.hora ? schedule(e) : {}) });
const integer = (e) => ({ ...textsThere({ summary: e.summary, description: e.description || "", location: e.location || "" }), ...schedule(e), ...(e.rrule ? { recurrence: toThere(e.rrule, e.inicio) } : {}) });

const fromCalendar = (c) => `${c.base}/me/calendars/${encodeURIComponent(c.la)}`;
const ofEvent = (c, uid) => `${c.base}/me/events/${encodeURIComponent(uid)}`;
const dialog = (src, until) => ({ startDateTime: new Date(src).toISOString(), endDateTime: new Date(until).toISOString() });
const copyOf = (uid, e) => new Calendar({ [uid]: structuredClone(e) });
const alreadyLeft = (e) => {
  if (e.codigo !== NOT_FOUND) throw e;
};

async function everyOne(c, url, q) {
  const l = [];
  for (let u = `${url}?${new URLSearchParams(q)}`; u; ) {
    const d = await c.pedir("GET", u, undefined, { cab: TEXT });
    l.push(...(d.value || []));
    u = d["@odata.nextLink"];
    if (u && !u.startsWith(`${c.base}/`)) throw refusal(INVALID, "O Outlook respondeu de um jeito que não entendi."); // o acesso só vai para o Graph
  }
  return l;
}
const instances = (c, uid, src, until) => everyOne(c, `${ofEvent(c, uid)}/instances`, { ...dialog(src, until), $top: perPage("outlook_agenda"), $select: FIELDS });

/** A vez de uma série, lá: o id dela. */
async function finds(c, uid, e, k) {
  if (e.mudadas && e.mudadas[k] && e.mudadas[k].la) return e.mudadas[k].la;
  const d = +instant(c.dentro.ofThisOne(e, k).inicio), day = isDay(e.inicio);
  const x = (await instances(c, uid, d - DAY, d + 2 * DAY)).find((y) => turnKey(y, day) === k);
  if (!x) throw refusal(NOT_FOUND, "Esta vez do compromisso não existe mais.");
  return x.id;
}

/** Os dias tirados e os mudados à mão: quando a repetição ou a hora da série muda, o Outlook pode trazer de volta como eram. Deixa como na cópia. */
async function redoes(c, uid, e) {
  const outside = new Set(e.fora || []), changedList = e.mudadas || {}, day = isDay(e.inicio);
  if (!e.rrule || !(outside.size + Object.keys(changedList).length)) return;
  for (const x of await instances(c, uid, c.agora - BEFORE, c.agora + AFTER)) {
    const k = turnKey(x, day), m = Object.hasOwn(changedList, k) ? changedList[k] : null;
    if (outside.has(k)) await c.pedir("DELETE", ofEvent(c, x.id)).catch(alreadyLeft);
    if (!m || outside.has(k)) continue;
    m.la = x.id;
    const diff = { ...difference(m, kept(x)), regra: false };
    if (!nothingVal(diff)) await c.pedir("PATCH", ofEvent(c, x.id), body(diff, m)).catch((error) => c.log(`Outlook: um dia mudado voltou para a hora da série: ${error.message}`));
  }
}

/** Cria e devolve o id. O transactionId faz o Outlook não criar dois quando o pedido se repete. */
async function by(c, o, more = {}) {
  const transactionId = crypto.randomUUID();
  try {
    return (await c.pedir("POST", `${fromCalendar(c)}/events`, { ...integer(o), ...more, transactionId }, { repete: true })).id;
  } catch (e) {
    if (e.mudo) e.message = "O Outlook não respondeu. Veja se o compromisso entrou na agenda antes de criar de novo.";
    if (e.status !== 409) throw e;
    const d = +instant(o.inicio), x = (await everyOne(c, `${fromCalendar(c)}/calendarView`, { ...dialog(d - DAY, d + 40 * DAY), $top: perPage("outlook_agenda"), $select: "id,seriesMasterId,transactionId" })).find((y) => y.transactionId === transactionId);
    if (!x) throw e;
    return x.seriesMasterId || x.id; // o primeiro pedido tinha chegado
  }
}

// o que a parte nova de uma série leva da antiga, além do que os apps mostram
const BATCH_SIZE = ["attendees", "categories", "importance", "isReminderOn", "reminderMinutesBeforeStart", "sensitivity", "showAs"];

export const outlookCalendar = {
  /** null: nada mudou perto de hoje, e a leitura inteira é de menos de uma hora. */
  async ler(c) {
    const today = Math.floor(c.agora / DAY) * DAY, near = await everyOne(c, `${fromCalendar(c)}/calendarView`, { ...dialog(today - 7 * DAY, today + 60 * DAY), $top: perPage("outlook_agenda"), $select: "id,changeKey,subject,start,end" });
    const brand = crypto.createHash("sha256").update(JSON.stringify(near.map((e) => [e.id, e.changeKey, e.subject, e.start, e.end]))).digest("base64");
    if (!c.duvida && c.d.marca === brand && c.agora - c.d.inteira < HOUR) return null;
    const src = c.agora - BEFORE, until = c.agora + AFTER, events = {}, seriesList = new Map();
    for (const x of await everyOne(c, `${fromCalendar(c)}/calendarView`, { ...dialog(src, until), $top: perPage("outlook_agenda"), $select: FIELDS })) {
      if (!x.seriesMasterId) {
        if (!doesNotShow(x)) events[x.id] = kept(x);
      } else seriesList.set(x.seriesMasterId, [...(seriesList.get(x.seriesMasterId) || []), x]);
    }
    await Promise.all([...seriesList].map(async ([uid, l]) => {
      const m = await c.pedir("GET", `${ofEvent(c, uid)}?${new URLSearchParams({ $select: `${FIELDS},recurrence` })}`, undefined, { cab: TEXT }).catch(alreadyLeft);
      if (m && m.recurrence && !doesNotShow(m)) events[uid] = this._series(m, l, src, until);
    }));
    const far = await this._far(c, src, until, seriesList);
    return { eventos: { ...far.eventos, ...events }, marca: brand, inteira: c.agora, longe: { em: far.em, ids: Object.keys(far.eventos) }, tudo: true };
  },

  /** Os que acabaram antes da leitura de sempre e os que começam depois dela: {em, eventos}. Entre uma leitura e outra, valem os da cópia, que já tem o que mudou por aqui. */
  async _far(c, src, until, seriesList) {
    const before = c.d.longe;
    if (before && !c.duvida && c.agora - before.em < FAR_EVERY) {
      return { em: before.em, eventos: Object.fromEntries(before.ids.filter((id) => Object.hasOwn(c.d.eventos, id)).map((id) => [id, c.d.eventos[id]])) };
    }
    const events = {}, list = (which, limit) => everyOne(c, `${fromCalendar(c)}/events`, { $filter: `start/dateTime ${which} '${new Date(limit).toISOString().slice(0, 19)}'`, $top: perPage("outlook_agenda"), $select: `${FIELDS},recurrence` });
    const l = [...(await list("lt", src)), ...(await list("ge", until))].filter((m) => !doesNotShow(m) && !seriesList.has(m.id));
    await Promise.all(l.map(async (m) => {
      if (!m.recurrence) return void (events[m.id] = kept(m));
      const start = Date.parse(`${stripSeconds(m.start)}Z`) - DAY, end = start < src ? src : start + AFTER;
      events[m.id] = this._series(m, await instances(c, m.id, start, end), start, end);
    }));
    return { em: c.agora, eventos: events };
  },

  /** A série como a calendar.js guarda: a regra, o que foi tirado e o que mudou. so: quando a regra, aqui, daria outros dias, valem os que vieram. */
  _series(m, l, src, until) {
    const e = kept(m), day = isDay(e.inicio), cameList = new Set(), byRule = new Set();
    Object.assign(e, { rrule: toHere(m.recurrence, e.inicio), fora: [], mudadas: {} });
    for (const x of l) {
      if (doesNotShow(x)) continue;
      const k = turnKey(x, day);
      if (x.type === "exception") e.mudadas[k] = { ...kept(x), la: x.id };
      else cameList.add(k);
    }
    const a = wall(new Date(src).toISOString()), b = wall(new Date(until).toISOString());
    for (const v of times(wall(e.inicio), e.rrule, +b)) if (+v >= +a) byRule.add(keyOf(writeOut(v, day)));
    if ([...cameList].every((k) => byRule.has(k))) e.fora = [...byRule].filter((k) => !cameList.has(k) && !Object.hasOwn(e.mudadas, k));
    else e.so = [...cameList].sort();
    return e;
  },

  async criar(c, ev) {
    const o = cleaned(ev, true), id = await by(c, o);
    c.reler = !!o.rrule;
    return c.dentro.criar(ev, id);
  },

  async mudar(c, uid, ev, key, fromThere) {
    const newItem = cleaned(ev, false), ag = c.dentro, e = ag._one(uid);
    if (key) {
      const { chave: k, quando: when } = ag._turn(uid, key);
      if (!fromThere) {
        const m = { ...difference(newItem, insteadOf(ag, e, k)), regra: false };
        if (nothingVal(m)) return uid;
        const la = await finds(c, uid, e, k);
        await c.pedir("PATCH", ofEvent(c, la), body(m, newItem));
        ag.mudar(uid, ev, k);
        e.mudadas[k].la = la;
        return uid;
      }
      if (+when > +wall(e.inicio)) return this._fromThere(c, uid, ev, k);
    }
    const m = difference(newItem, e);
    if (nothingVal(m)) return uid;
    if (e.so && (m.hora || m.regra)) throw refusal("not_supported", THERE_ONLY);
    const cl = copyOf(uid, e);
    cl.mudar(uid, ev);
    const after = cl.eventos[uid], series = !!(e.rrule || after.rrule), another = series && (m.hora || m.regra);
    await c.pedir("PATCH", ofEvent(c, uid), { ...body(m, after), ...(another ? { recurrence: after.rrule ? toThere(after.rrule, after.inicio) : null } : {}) });
    ag.eventos[uid] = after;
    c.reler = series;
    if (another) await redoes(c, uid, after);
    return uid;
  },

  /** Esta vez e as seguintes: uma série nova, e a de antes acaba na véspera. Se a de antes não aceitar o fim, a nova sai. */
  async _fromThere(c, uid, ev, k) {
    const ag = c.dentro, e = ag._one(uid);
    if (e.so) throw refusal("not_supported", THERE_ONLY);
    const cl = copyOf(uid, e), done = cl.mudar(uid, ev, k, true), newOne = cl.eventos[done], stale = cl.eventos[uid];
    const la = await c.pedir("GET", ofEvent(c, uid)), carry = Object.fromEntries(BATCH_SIZE.filter((x) => la[x] !== undefined).map((x) => [x, la[x]]));
    if (newOne.description === e.description && la.body) carry.body = la.body; // a que tem figura ou link continua com eles
    const id = await by(c, newOne, carry);
    try {
      await c.pedir("PATCH", ofEvent(c, uid), { recurrence: toThere(stale.rrule, stale.inicio) });
    } catch (x) {
      await c.pedir("DELETE", ofEvent(c, id)).catch(() => {});
      throw x;
    }
    Object.assign(ag.eventos, { [uid]: stale, [id]: newOne });
    c.reler = true;
    await redoes(c, uid, stale);
    for (const m of Object.values(newOne.mudadas || {})) delete m.la; // o id era da série de antes
    await redoes(c, id, newOne);
    return id;
  },

  async apagar(c, uid, key, fromThere) {
    const ag = c.dentro, e = ag._one(uid);
    const everything = () => c.pedir("DELETE", ofEvent(c, uid)).catch(alreadyLeft);
    if (!key) return await everything(), ag.apagar(uid);
    const { chave: k, quando: when } = ag._turn(uid, key);
    if (fromThere) {
      if (+when <= +wall(e.inicio)) return await everything(), ag.apagar(uid);
      const cl = copyOf(uid, e);
      cl.apagar(uid, k, true);
      const stays = cl.eventos[uid];
      await c.pedir("PATCH", ofEvent(c, uid), { recurrence: toThere(stays.rrule, stays.inicio) });
      ag.eventos[uid] = stays;
      c.reler = true;
      return void (await redoes(c, uid, stays));
    }
    await c.pedir("DELETE", ofEvent(c, await finds(c, uid, e, k)));
    ag.apagar(uid, k);
    if (!Object.hasOwn(ag.eventos, uid)) await everything(); // era a última
  },
};
