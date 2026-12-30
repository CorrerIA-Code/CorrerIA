// O Google Agenda e o Google Tasks, com as regras da calendar.js e da todo-list.js: ler o que mudou e gravar lá. Quem guarda a cópia é a external.js.
//   Agenda: https://developers.google.com/workspace/calendar/api/v3/reference e …/calendar/api/guides/sync, …/guides/recurringevents
//   Tasks:  https://developers.google.com/workspace/tasks/reference/rest (o prazo é só o dia: «the time portion of the timestamp is discarded»)
import crypto from "node:crypto";
import { Calendar, INVALID, NOT_FOUND, keyOf, withTimeZone, isDay, writeOut, cleaned, wall, parts, refusal } from "./calendar.js";
import { readRule } from "./recurrence.js";
import { perPage } from "./page-sizes.js";

const DAY = 86400000;
export const NO_NAME = "Sem título";
export const timezone = () => process.env.TZ || Intl.DateTimeFormat().resolvedOptions().timeZone;
export const instant = (text) => new Date(withTimeZone(text.length === 10 ? `${text}T00:00:00` : text));

// ---- o que é de qualquer agenda
/** Sem as etiquetas, também as que só aparecem depois de tirar outra («<<b>script>»). */
const noTags = (t, re = /<[^>]*>/g) => {
  for (let before; before !== t; ) [before, t] = [t, t.replace(re, "")];
  return t;
};
/** O texto com as marcas de página que o Google põe na descrição → só o texto. */
export function stripHTML(t) {
  if (!/<\/?(br|p|b|i|u|a|ul|ol|li|span|div|strong|em|html-blob)\b[^>]*>|&(nbsp|amp|lt|gt|quot|#39);/i.test(t)) return t;
  const letters = { nbsp: " ", amp: "&", lt: "<", gt: ">", quot: '"', "#39": "'" };
  const s = t
    .replace(/<a\b[^>]*href="([^"]*)"[^>]*>([\s\S]*?)<\/a>/gi, (_, u, x) => (noTags(x).trim() === u ? u : `${x} (${u})`))
    .replace(/<br\s*\/?>|<\/(p|div|li|ul|ol)>/gi, "\n")
    .replace(/<li\b[^>]*>/gi, "• ");
  return noTags(s, /<\/?[a-z][^>]*>/gi)
    .replace(/&(nbsp|amp|lt|gt|quot|#39);/gi, (_, x) => letters[x.toLowerCase()])
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

const homes = new Map();
/** Um horário de outro lugar que anda junto com o da casa (nos últimos dois anos e nos próximos três). */
export function sameTimeZone(tz) {
  if (!tz || tz === timezone()) return true;
  if (!homes.has(tz)) {
    let isEqual = true;
    try {
      const f = new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "longOffset" }), already = new Date();
      for (let m = -24; isEqual && m <= 36; m++) {
        const d = new Date(already.getFullYear(), already.getMonth() + m, 1, 12), x = /GMT(?:([+-])(\d\d):(\d\d))?/.exec(f.formatToParts(d).find((p) => p.type === "timeZoneName").value);
        isEqual = -d.getTimezoneOffset() === (x[1] ? (x[1] === "-" ? -1 : 1) * (Number(x[2]) * 60 + Number(x[3])) : 0);
      }
    } catch {
      isEqual = false;
    }
    homes.set(tz, isEqual);
  }
  return homes.get(tz);
}

/** Uma vez da série como está agora: a mudada, ou a da regra. */
export const insteadOf = (ag, e, c) => ({ summary: e.summary, description: e.description, location: e.location, ...ag.ofThisOne(e, c), ...(e.mudadas || {})[c] });
/** A mesma repetição escrita de outro jeito (o fim em Greenwich, a ordem das partes) é a mesma. */
const noWay = (ruleDef) => {
  const r = readRule(ruleDef);
  return r ? JSON.stringify([{ ...r, ate: r.ate && Math.floor(r.ate / DAY), semana: r.freq === "WEEKLY" && r.cada > 1 ? r.semana : 1 }, parts(ruleDef).filter((p) => /^BY(WEEKNO|YEARDAY|HOUR|MINUTE|SECOND)=/.test(p))]) : ruleDef || "";
};
const sameRule = (a, b) => noWay(a) === noWay(b);
/** O que os apps mandaram e é diferente do que há: {textos: {campo: texto}, hora, regra}. */
export function difference(newItem, was) {
  const texts = {};
  for (const k of ["summary", "description", "location"]) if (newItem[k] !== undefined && newItem[k] !== (was[k] || "")) texts[k] = newItem[k];
  return { textos: texts, hora: !!newItem.inicio && (newItem.inicio !== was.inicio || newItem.fim !== was.fim), regra: newItem.rrule !== undefined && !sameRule(newItem.rrule, was.rrule) };
}
export const nothingVal = (m) => !m.hora && !m.regra && !Object.keys(m.textos).length;

// ---- Google Agenda
const FIELDS = "nextPageToken,nextSyncToken,items(id,status,summary,description,location,start,end,recurrence,recurringEventId,originalStartTime,eventType,attendees(self,responseStatus))";
const THERE_ONLY = "Este compromisso repete de um jeito que só o Google Agenda muda: mude a hora e a repetição lá.";
const point = (p) => p.date || writeOut(wall(p.dateTime));
/** limpa: numa mudança, o dia todo que ganha hora (e o contrário) precisa tirar o que havia. */
const pointThere = (t, clean) => (isDay(t) ? { date: t, ...(clean ? { dateTime: null, timeZone: null } : {}) } : { dateTime: withTimeZone(t), timeZone: timezone(), ...(clean ? { date: null } : {}) });
const refused = (e) => (e.attendees || []).some((a) => a.self && a.responseStatus === "declined");
const doesNotShow = (e) => e.eventType === "workingLocation" || refused(e); // onde a pessoa trabalha no dia não é compromisso

/** As datas de uma linha EXDATE → as chaves das vezes. */
const keys = (row) => row.slice(row.indexOf(":") + 1).split(",").filter(Boolean)
  .map((d) => (d.endsWith("Z") ? keyOf(writeOut(wall(d.replace(/^(....)(..)(..)T(..)(..)(..)Z$/, "$1-$2-$3T$4:$5:$6Z")))) : d));

/** Um evento do Google → como a calendar.js guarda. */
function kept(e) {
  const o = { inicio: point(e.start), fim: point(e.end), summary: e.summary || NO_NAME, description: stripHTML(e.description || ""), location: e.location || "" };
  if (!e.recurrence) return o;
  const ruleList = e.recurrence.filter((l) => /^RRULE/i.test(l)).map((l) => l.replace(/^RRULE:/i, "").toUpperCase()), rdate = e.recurrence.filter((l) => /^RDATE/i.test(l));
  o.rrule = ruleList[0] || "FREQ=DAILY;COUNT=1";
  o.fora = e.recurrence.filter((l) => /^EXDATE/i.test(l)).flatMap(keys);
  o.mudadas = {};
  if (rdate.length) o.rdate = rdate;
  // o que a recurrence.js não segue: o Google conta as vezes, e valem as que ele disser
  if (ruleList.length !== 1 || /BY(WEEKNO|YEARDAY|HOUR|MINUTE|SECOND)=/.test(o.rrule) || !readRule(o.rrule) || rdate.length || (e.start.dateTime && !sameTimeZone(e.start.timeZone))) o.so = [];
  return o;
}

/** A regra como o Google quer: o fim (UNTIL) na hora de Greenwich, ou só a data no dia todo. */
function ruleThere(ruleDef, day) {
  const r = readRule(ruleDef);
  if (!r.ate) return `RRULE:${ruleDef}`;
  const end = writeOut(new Date(r.ate), day);
  return `RRULE:${parts(ruleDef).map((p) => (/^UNTIL=/.test(p) ? `UNTIL=${keyOf(day ? end : instant(end).toISOString().slice(0, 19))}${day ? "" : "Z"}` : p)).join(";")}`;
}
const outThere = (outside, day) => (outside && outside.length ? [`EXDATE;${day ? "VALUE=DATE" : `TZID=${timezone()}`}:${outside.join(",")}`] : []);
const repetition = (e) => (e.rrule ? [ruleThere(e.rrule, isDay(e.inicio)), ...outThere(e.fora, isDay(e.inicio)), ...(e.rdate || [])] : null);

const fromCalendar = (c) => `${c.base}/calendar/${c.version("google_calendar")}/calendars/${encodeURIComponent(c.la)}/events`;
const ofEvent = (c, uid) => `${fromCalendar(c)}/${encodeURIComponent(uid)}`;

async function pages(c, url, q) {
  const l = [];
  for (let page = ""; ; ) {
    const d = await c.pedir("GET", `${url}?${new URLSearchParams({ ...q, ...(page ? { pageToken: page } : {}) })}`);
    l.push(...(d.items || []));
    page = d.nextPageToken;
    if (!page) return { itens: l, marca: d.nextSyncToken || "" };
  }
}

/** Junta o que veio na cópia. Devolve false quando só uma leitura inteira resolve: uma série mudou, e as vezes dela podem ter mudado junto. */
function doMerge(events, items, whole) {
  for (const e of items.filter((x) => !x.recurringEventId)) {
    const existed = Object.hasOwn(events, e.id) ? events[e.id] : null;
    if (!whole && (e.recurrence || (existed && existed.rrule && e.status !== "cancelled"))) return false;
    if (e.status === "cancelled" || doesNotShow(e)) delete events[e.id];
    else events[e.id] = kept(e);
  }
  for (const e of items.filter((x) => x.recurringEventId)) {
    const its = Object.hasOwn(events, e.recurringEventId) ? events[e.recurringEventId] : null, hasLeft = e.status === "cancelled" || doesNotShow(e);
    if (!its) { // chamaram só para esta vez: a série não está nesta agenda
      if (hasLeft) delete events[e.id];
      else events[e.id] = kept(e);
      continue;
    }
    if (its.so && !whole) return false;
    const k = keyOf(point(e.originalStartTime));
    its.fora = (its.fora || []).filter((x) => x !== k);
    its.mudadas ||= {};
    delete its.mudadas[k];
    if (hasLeft) its.fora.push(k);
    else its.mudadas[k] = { ...kept(e), la: e.id };
  }
  return true;
}

/** As vezes que o Google conta de uma série, de um ano atrás a dois à frente. */
async function counted(c, uid, e) {
  const { itens: items } = await pages(c, `${ofEvent(c, uid)}/instances`, { maxResults: perPage("google_agenda_inteira"), maxAttendees: 1, timeMin: new Date(c.agora - 400 * DAY).toISOString(), timeMax: new Date(c.agora + 800 * DAY).toISOString() });
  const ag = new Calendar({ [uid]: e });
  Object.assign(e, { so: [], fora: [], mudadas: {} });
  for (const x of items) {
    if (x.status === "cancelled" || doesNotShow(x)) continue;
    const k = keyOf(point(x.originalStartTime || x.start)), v = kept(x);
    if (k.length === keyOf(e.inicio).length && nothingVal(difference(v, { ...e, ...ag.ofThisOne(e, k) }))) e.so.push(k);
    else e.mudadas[k] = { ...v, la: x.id };
  }
}

/** A vez de uma série, no Google: o id dela. Procura entre as vezes de perto, pela hora que ela tinha na regra. */
async function finds(c, uid, e, k) {
  if (e.mudadas && e.mudadas[k] && e.mudadas[k].la) return e.mudadas[k].la;
  const d = +instant(c.dentro.ofThisOne(e, k).inicio);
  const { itens: items } = await pages(c, `${ofEvent(c, uid)}/instances`, { maxResults: perPage("google_agenda"), maxAttendees: 1, timeMin: new Date(d - DAY).toISOString(), timeMax: new Date(d + 2 * DAY).toISOString() });
  const x = items.find((y) => y.status !== "cancelled" && keyOf(point(y.originalStartTime || y.start)) === k);
  if (!x) throw refusal(NOT_FOUND, "Esta vez do compromisso não existe mais.");
  return x.id;
}

const copyOf = (uid, e) => new Calendar({ [uid]: structuredClone(e) });
const body = (m, e, clean) => ({ ...m.textos, ...(m.hora ? { start: pointThere(e.inicio, clean), end: pointThere(e.fim, clean) } : {}) });
const alreadyLeft = (e) => {
  if (e.codigo !== NOT_FOUND) throw e;
};
// o que a parte nova de uma série leva da antiga, além do que os apps mostram
const BATCH_SIZE = ["colorId", "reminders", "visibility", "transparency", "attendees", "guestsCanInviteOthers", "guestsCanModify", "guestsCanSeeOtherGuests"];

export const googleCalendar = {
  /** Só o que mudou desde a marca; inteira na primeira vez, uma vez por dia e quando o Google esquece a marca (410). null: nada mudou. */
  async ler(c) {
    const q = { maxResults: perPage("google_agenda_inteira"), maxAttendees: 1, fields: FIELDS };
    if (c.d.marca && c.agora - c.d.inteira < DAY) {
      try {
        const { itens: items, marca: brand } = await pages(c, fromCalendar(c), { ...q, syncToken: c.d.marca });
        if (!items.length) return void (c.d.marca = brand || c.d.marca);
        const events = structuredClone(c.d.eventos);
        if (doMerge(events, items, false)) return { eventos: events, marca: brand, inteira: c.d.inteira };
      } catch (e) {
        if (e.status !== 410) throw e;
      }
    }
    const { itens: items, marca: brand } = await pages(c, fromCalendar(c), q), events = {};
    doMerge(events, items, true);
    for (const [uid, e] of Object.entries(events)) if (e.so) await counted(c, uid, e);
    return { eventos: events, marca: brand, inteira: c.agora, tudo: true };
  },

  async criar(c, ev) {
    const o = cleaned(ev, true), uid = crypto.randomUUID().replaceAll("-", ""); // o id é daqui: repetir o pedido não cria outro
    await c.pedir("POST", fromCalendar(c), { id: uid, summary: o.summary, description: o.description, location: o.location, start: pointThere(o.inicio), end: pointThere(o.fim), ...(o.rrule ? { recurrence: repetition(o) } : {}) }, { repete: true }).catch((e) => {
      if (e.status !== 409) throw e; // o primeiro pedido tinha chegado
    });
    return c.dentro.criar(ev, uid);
  },

  async mudar(c, uid, ev, key, fromThere) {
    const newItem = cleaned(ev, false), ag = c.dentro, e = ag._one(uid);
    if (key) {
      const { chave: k, quando: when } = ag._turn(uid, key);
      if (!fromThere) {
        const m = { ...difference(newItem, insteadOf(ag, e, k)), regra: false };
        if (nothingVal(m)) return uid;
        const la = await finds(c, uid, e, k);
        await c.pedir("PATCH", ofEvent(c, la), body(m, newItem, true));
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
    const after = cl.eventos[uid];
    await c.pedir("PATCH", ofEvent(c, uid), { ...body(m, after, true), ...((e.rrule || after.rrule) && (m.hora || m.regra) ? { recurrence: repetition(after) } : {}) });
    ag.eventos[uid] = after;
    c.reler = !!(e.rrule || after.rrule); // as vezes mudadas de uma série que mudou de hora: vale o que o Google fizer com elas
    return uid;
  },

  /** Esta vez e as seguintes: uma série nova, e a de antes acaba na véspera. Se a de antes não aceitar o fim, a nova sai. */
  async _fromThere(c, uid, ev, k) {
    const ag = c.dentro, e = ag._one(uid);
    if (e.so) throw refusal("not_supported", THERE_ONLY);
    const cl = copyOf(uid, e), done = cl.mudar(uid, ev, k, true), newOne = cl.eventos[done], stale = cl.eventos[uid], id = crypto.randomUUID().replaceAll("-", "");
    const la = await c.pedir("GET", ofEvent(c, uid)), carry = Object.fromEntries(BATCH_SIZE.filter((x) => la[x] !== undefined).map((x) => [x, la[x]]));
    const text = newOne.description === e.description ? la.description || "" : newOne.description;
    await c.pedir("POST", fromCalendar(c), { ...carry, id, summary: newOne.summary, description: text, location: newOne.location, start: pointThere(newOne.inicio), end: pointThere(newOne.fim), ...(newOne.rrule ? { recurrence: repetition(newOne) } : {}) }, { repete: true }).catch((x) => {
      if (x.status !== 409) throw x;
    });
    try {
      await c.pedir("PATCH", ofEvent(c, uid), { recurrence: repetition(stale) });
    } catch (x) {
      await c.pedir("DELETE", ofEvent(c, id)).catch(() => {});
      throw x;
    }
    await this._leftovers(c, e, k);
    ag.eventos[uid] = stale;
    ag.eventos[id] = newOne;
    c.reler = true;
    for (const [x, m] of Object.entries(newOne.mudadas || {})) { // os dias mudados à mão, dali em diante, continuam mudados na nova
      try {
        const where = await finds(c, id, { ...newOne, mudadas: {} }, x), diff = difference(m, { ...newOne, ...cl.ofThisOne(newOne, x) });
        if (!nothingVal({ ...diff, regra: false })) await c.pedir("PATCH", ofEvent(c, where), body(diff, m, true));
        m.la = where;
      } catch (error) {
        c.log(`Google Agenda: um dia mudado não acompanhou a série nova: ${error.message}`);
        delete newOne.mudadas[x];
      }
    }
    return id;
  },

  /** Os dias mudados à mão de `k` em diante, que a série cortada poderia deixar soltos. */
  async _leftovers(c, e, k) {
    for (const [x, m] of Object.entries(e.mudadas || {})) if (x >= k && m.la) await c.pedir("PATCH", ofEvent(c, m.la), { status: "cancelled" }).catch(() => {});
  },

  async apagar(c, uid, key, fromThere) {
    const ag = c.dentro, e = ag._one(uid);
    const integer = () => c.pedir("DELETE", ofEvent(c, uid)).catch(alreadyLeft);
    if (!key) return await integer(), ag.apagar(uid);
    const { chave: k, quando: when } = ag._turn(uid, key);
    if (fromThere) {
      if (+when <= +wall(e.inicio)) return await integer(), ag.apagar(uid);
      const cl = copyOf(uid, e);
      cl.apagar(uid, k, true);
      await c.pedir("PATCH", ofEvent(c, uid), { recurrence: repetition(cl.eventos[uid]) });
      await this._leftovers(c, e, k);
      ag.eventos[uid] = cl.eventos[uid];
      c.reler = true;
      return;
    }
    await c.pedir("PATCH", ofEvent(c, await finds(c, uid, e, k)), { status: "cancelled" });
    ag.apagar(uid, k);
    if (!Object.hasOwn(ag.eventos, uid)) await integer(); // era a última
  },
};

// ---- Google Tasks
const DONE_OF = 60 * DAY, OLD_EVERY = DAY; // as concluídas há mais de dois meses podem ser milhares: são lidas uma vez por dia
const ofList = (c) => `${c.tarefas}/tasks/${c.version("google_tasks")}/lists/${encodeURIComponent(c.la)}/tasks`;
const ofTask = (c, uid) => `${ofList(c)}/${encodeURIComponent(uid)}`;
const dueDateThere = (due) => (due ? `${due.slice(0, 10)}T00:00:00.000Z` : null);
const item = (t) => ({ uid: t.id, summary: t.title, status: t.status === "completed" ? "completed" : "needs_action", due: t.due ? t.due.slice(0, 10) : "", description: t.notes || "", ...(t.parent ? { mae: t.parent } : {}) });

/** Na ordem do Google: pela posição, com as de dentro logo depois da tarefa delas. */
function inOrder(l) {
  const whereBy = l.slice().sort((a, b) => (a.position < b.position ? -1 : a.position > b.position ? 1 : 0)), ids = new Set(l.map((t) => t.id));
  const with_ = (t) => [t, ...whereBy.filter((x) => x.parent === t.id).flatMap(with_)];
  return whereBy.filter((t) => !ids.has(t.parent)).flatMap(with_);
}

export const googleTasks = {
  async ler(c) {
    const q = { maxResults: perPage("google_tarefas"), fields: "nextPageToken,items(id,title,notes,status,due,parent,position,deleted)" };
    const since = new Date(c.agora - DONE_OF).toISOString(), before = c.d.velhas, again = !before || c.duvida || c.agora - before.em >= OLD_EVERY;
    const [openOnes, doneList, oldList] = await Promise.all([
      pages(c, ofList(c), { ...q, showCompleted: false }),
      pages(c, ofList(c), { ...q, showCompleted: true, showHidden: true, completedMin: since }),
      again ? pages(c, ofList(c), { ...q, showCompleted: true, showHidden: true, completedMax: since }) : { itens: [] },
    ]);
    const l = new Map([...openOnes.itens.filter((t) => t.status !== "completed"), ...doneList.itens.filter((t) => t.status === "completed")].map((t) => [t.id, t]));
    const good = (t) => !t.deleted && (t.title || "").trim(), now = inOrder([...l.values()].filter(good)).map(item);
    // no fim da lista; entre uma leitura e outra, valem as da cópia, que já não tem as que saíram por aqui
    const old = again ? inOrder(oldList.itens.filter((t) => good(t) && t.status === "completed" && !l.has(t.id))).map(item) : (c.d.itens || []).filter((x) => before.ids.includes(x.uid) && !l.has(x.uid));
    return { itens: [...now, ...old], velhas: { em: again ? c.agora : before.em, ids: old.map((x) => x.uid) }, tudo: true };
  },

  async por(c, d) {
    const l = c.dentro, uid = l.por(d), newItem = l.itens.pop();
    if (uid !== newItem.uid) throw refusal(INVALID, "A mudança não vale.");
    const before = l.itens.findLast((x) => !x.mae && x.status !== "completed");
    const thereBody = { title: newItem.summary, ...(newItem.description ? { notes: newItem.description } : {}), ...(newItem.due ? { due: dueDateThere(newItem.due) } : {}), ...(newItem.status === "completed" ? { status: "completed" } : {}) };
    const t = await c.pedir("POST", `${ofList(c)}${before ? `?previous=${encodeURIComponent(before.uid)}` : ""}`, thereBody).catch((e) => {
      if (e.mudo) e.message = "O Google não respondeu. Veja se entrou na lista antes de pôr de novo.";
      throw e;
    });
    l.itens.push({ ...item(t), summary: t.title || newItem.summary });
    return t.id;
  },

  async mudar(c, d) {
    const l = c.dentro, i = l._which(d.item), was = l.itens[i];
    l.mudar(d);
    const x = l.itens[i], m = {};
    x.due = (x.due || "").slice(0, 10);
    if (x.summary !== was.summary) m.title = x.summary;
    if ((x.description || "") !== (was.description || "")) m.notes = x.description || null;
    if (x.due !== (was.due || "")) m.due = dueDateThere(x.due);
    if (x.status !== was.status) Object.assign(m, x.status === "completed" ? { status: "completed" } : { status: "needsAction", completed: null });
    if (Object.keys(m).length) await c.pedir("PATCH", ofTask(c, x.uid), m);
  },

  async tirar(c, items) {
    const uids = [...new Set([].concat(items).map((x) => c.dentro.itens[c.dentro._which(x)].uid))];
    for (const uid of uids) {
      await c.pedir("DELETE", ofTask(c, uid)).catch(alreadyLeft);
      c.dentro.tirar([uid]);
      if (c.dentro.itens.some((x) => x.mae === uid)) c.reler = true; // o Google decide o que é das de dentro
    }
  },

  async tirarFeitos(c) {
    await this.tirar(c, c.dentro.itens.filter((x) => x.status === "completed").map((x) => x.uid));
  },

  async mover(c, uid, before) {
    const l = c.dentro, x = l.itens[l._which(uid)], a = before ? l.itens[l._which(before)] : null;
    if (a === x) return;
    // depois de uma que está dentro de outra, entra na mesma; uma que tem outras dentro fica sempre fora
    const inside = a && a.mae && !l.itens.some((y) => y.mae === x.uid) ? a.mae : "", previous = a && (inside ? a.uid : a.mae || a.uid);
    if (previous === x.uid) return;
    await c.pedir("POST", `${ofTask(c, x.uid)}/move?${new URLSearchParams({ ...(inside ? { parent: inside } : {}), ...(previous ? { previous: previous } : {}) })}`, undefined, { repete: true });
    l.mover(x.uid, before);
    if (inside) x.mae = inside;
    else delete x.mae;
    c.reler = l.itens.some((y) => y.mae);
  },
};
