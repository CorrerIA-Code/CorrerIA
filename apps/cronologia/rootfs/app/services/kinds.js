// Modelos de compromisso: remédio, conta a pagar, rotina da casa e manutenção.
// The model and its fields live in the event description, so they travel with
// the event (Google, Outlook, the HA calendar card all show them as text) and
// every screen of CronologIA reads them back:
//
//   #remédio
//   Dose: 1 comprimido
//   Quem toma: Aurora
//   Tomar em jejum            <- anything after the fields is a note
//
// Shared by the server (lib/) and the UI (bundled from frontend/src).
import { holiday } from "../shared/holidays.js";
import { foldTrim } from "../shared/text.js";
import { fromIsoDay, toIsoDay } from "../shared/dates.js";
import { DAY_PARTS, cleanDayParts } from "./house-hours.js";
import { PLENTY, POINTS_MAX } from "../helpers/plenty.js";

/** Os tipos com o Como se faz, a folha do MemorIA (integrations/how-to.js); o compromisso e a conta, não. */
export const isPossible = (kind) => ["rotina", "manutencao", "remedio"].includes(kind);

export const KINDS = {
  remedio: { tag: "#remédio", label: "Remédio", fields: { dose: "Dose", who: "Quem toma", alert: "Aviso no celular", alto: "Tocar no silencioso" } },
  conta: { tag: "#conta", label: "Conta a pagar", fields: { value: "Valor" } },
  rotina: { tag: "#rotina", label: "Rotina da casa", fields: { who: "Quem faz", points: "Pontos", period: "Período", after: "Volta", history: "Feito em", room: "Cômodo", equip: "Equipamento", skipHolidays: "Feriados", reveza: "Reveza" } },
  manutencao: { tag: "#manutenção", label: "Manutenção", fields: { who: "Quem faz", every: "A cada", warn: "Avisar", history: "Feito em", points: "Pontos", room: "Cômodo", equip: "Equipamento", km: "Quilômetros", carro: "Carro", kmFeita: "Feita com" } },
};

const TAGS = { remedio: "remedio", conta: "conta", rotina: "rotina", manutencao: "manutencao" };
export const UNITS = { dias: [1, "dia", "dias"], semanas: [7, "semana", "semanas"], meses: [30, "mês", "meses"], anos: [365, "ano", "anos"] };

export const foldText = foldTrim;

const pad = (n) => String(n).padStart(2, "0");
export const ymdOf = toIsoDay;

/** The same key for an occurrence everywhere: calendar, event and which repetition. */
export const occurrenceKey = (cal, raw) => `${cal}|${raw.uid || raw.summary}|${raw.recurrence_id || raw.start}`;

// ------------------------------------------------------------------ values

/**
 * "R$ 1.234,56", "1234.5", "89,90" -> number (or null). O ponto depois da vírgula é o dos centavos: «R$1,234.56», como o app gravava pelo CorrerIA
 * (ver milhar).
 */
export function parseMoney(text) {
  let s = String(text || "").replace(/[^\d.,-]/g, "");
  if (!s) return null;
  if (s.includes(",")) s = s.lastIndexOf(".") > s.lastIndexOf(",") ? s.replace(/,/g, "") : s.replace(/\./g, "").replace(",", ".");
  else if (/\.\d{3}$/.test(s) && !/\.\d{1,2}$/.test(s)) s = s.replace(/\./g, "");
  const n = Number(s);
  return Number.isFinite(n) && n > 0 ? Math.round(n * 100) / 100 : null;
}

/**
 * 1234567 -> "1.234.567" (só inteiros). Sem o toLocaleString de pt-BR: no Home Assistant, o Node do app (Alpine) só tem o inglês, e a conta mudada
 * pelo CorrerIA ficava «R$1,234.56» no evento, que o app lia como R$ 1,23.
 */
export const thousands = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");

/** 1234.56 -> "R$ 1.234,56"; sem os centavos (cents: false), "R$ 1.235". */
export function formatMoney(n, cents = true) {
  if (n == null) return "";
  const [brl, centsBr] = Math.abs(n).toFixed(cents ? 2 : 0).split(".");
  return `${n < 0 ? "-" : ""}R$\u00a0${thousands(brl)}${centsBr ? `,${centsBr}` : ""}`;
}

/** "6 meses", "1 ano", "90 dias" -> {n, unit} (unit is a key of UNITS). */
export function parseEvery(text) {
  const m = /(\d+)\s*([a-zçê]+)/i.exec(foldText(text));
  if (!m) return null;
  const n = Math.max(1, Math.min(999, Number(m[1])));
  const u = m[2];
  const unit = u.startsWith("dia") ? "dias" : u.startsWith("sem") ? "semanas" : u.startsWith("mes") ? "meses" : u.startsWith("ano") ? "anos" : null;
  return unit ? { n, unit } : null;
}

// «a cada N dias, semanas, meses ou anos» na regra da agenda, e até quanto vai cada um
const FREQ_OF = { dias: "DAILY", semanas: "WEEKLY", meses: "MONTHLY", anos: "YEARLY" };
export const EVERY_LIMIT = { dias: 365, semanas: 52, meses: 120, anos: 10 };
/** O {n, unit} que vale (n inteiro, dentro do máximo da unidade), ou null. */
export function eachValid(e) {
  const n = Number(e && e.n);
  return Number.isInteger(n) && n >= 1 && n <= Number(EVERY_LIMIT[e.unit] || 0) ? { n, unit: e.unit } : null;
}
/** {n: 2, unit: "semanas"} -> "FREQ=WEEKLY;INTERVAL=2". */
export const rruleOf = (e) => `FREQ=${FREQ_OF[e.unit]}${e.n > 1 ? `;INTERVAL=${e.n}` : ""}`;
/** "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO" -> {n: 2, unit: "semanas"}; sem regra, null. */
export function ruleEach(rrule) {
  const p = Object.fromEntries(String(rrule || "").replace(/^RRULE:/, "").split(";").filter(Boolean).map((x) => x.split("=")));
  const unit = Object.keys(FREQ_OF).find((u) => FREQ_OF[u] === p.FREQ);
  return unit ? { n: Math.max(1, Math.floor(Number(p.INTERVAL)) || 1), unit } : null;
}
/** A vez seguinte de quem se repete a cada {n, unit}, na mesma hora (os meses, como a regra da agenda: o sameDayAfter). */
export function nextTurn(d, e) {
  if (e.unit === "meses" || e.unit === "anos") return sameDayAfter(d, e.unit === "anos" ? 12 * e.n : e.n);
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + (e.unit === "semanas" ? 7 : 1) * e.n, d.getHours(), d.getMinutes(), d.getSeconds());
}

// ------------------------------------------------------------------ parts of the day

/** A routine without a time can still have a part of the day: from the hour each one starts. */
// Agora › Ordem dos cartões: the cards of Agora, in the order they come by default. Each person chooses theirs (app.now_order: {person or "":
// [ids]}); every card is in it, also the ones with nothing now or with the integration off. One missing from a saved order (new in a later version)
// goes back to its place, after the one before it by default. now: the Agora or A seguir card (the appointment of now or the next one); day: the
// Hoje card. One card until 1.69 ("day" was both): an order saved then gets "now" right before "day", where the two were. noite: how each person
// slept, from the Google Health (integrations/sleep.js) diarista: the eve and the day of the cleaner (services/cleaner.js) vacinas: the doses due,
// by person and pet (services/vaccine-rules.js) documentos: the ones that expire in up to 30 days (services/document-rules.js) preparos: a
// compromisso that left with its preparativos in the ResolvIA (services/preparations.js) contagem: the days left until a compromisso
// (services/countdown.js)
export const NOW_CARDS = ["away", "search", "meds", "bills", "gavisos", "now", "day", "contagem", "diarista", "vacinas", "medidas", "documentos", "preparos", "noite", "memoria", "home", "todos"];
const NOW_NEXT_TO = { now: "day" };
export function nowOrder(saved) {
  const ids = (Array.isArray(saved) ? saved : []).filter((x, i, a) => NOW_CARDS.includes(x) && a.indexOf(x) === i);
  for (const id of NOW_CARDS) {
    if (ids.includes(id)) continue;
    if (NOW_NEXT_TO[id] && ids.includes(NOW_NEXT_TO[id])) {
      ids.splice(ids.indexOf(NOW_NEXT_TO[id]), 0, id);
      continue;
    }
    const prev = NOW_CARDS.slice(0, NOW_CARDS.indexOf(id)).reverse().find((x) => ids.includes(x));
    ids.splice(prev ? ids.indexOf(prev) + 1 : 0, 0, id);
  }
  return ids;
}

let dayParts = DAY_PARTS;
/** Quando começa cada parte do dia nesta casa (Configurações › Opções › Partes do dia): o servidor e a tela dizem ao abrir e quando muda. */
export function useDayParts(parts) {
  dayParts = cleanDayParts(parts) || DAY_PARTS;
}
/** A hora de sempre, se ela cai nesta parte do dia; senão, a que começa a parte. */
const within = (hm, from, until) => (hm >= from && hm < until ? hm : from);
/** Uma parte do dia. at: the usual hour of it (the reminder of the placar); span: an event in it (Adicionar › Quando). from, until: quando começa e acaba. */
const dayPart = (id, label, when, icon, next, usual, [start, end]) => ({
  id, label, when, icon,
  get from() { return dayParts[id]; },
  get until() { return next ? dayParts[next] : "24:00"; },
  get at() { return within(usual, this.from, this.until); },
  get span() {
    const src = within(start, this.from, this.until);
    return [src, end > src && end <= this.until ? end : next ? this.until : "23:59"];
  },
});
export const PERIODS = [
  dayPart("manha", "Manhã", "de manhã", "sunrise", "tarde", "09:00", ["08:00", "12:00"]),
  dayPart("tarde", "Tarde", "à tarde", "sun", "noite", "14:00", ["13:00", "17:00"]),
  dayPart("noite", "Noite", "à noite", "moon", "", "20:00", ["18:00", "22:00"]),
];
export const periodInfo = (id) => PERIODS.find((p) => p.id === id) || null;
const parsePeriod = (text) => {
  const s = foldText(text);
  return s.startsWith("manh") ? "manha" : s.startsWith("tard") ? "tarde" : s.startsWith("noit") ? "noite" : "";
};
const clockOf = (at) => (at instanceof Date ? `${String(at.getHours()).padStart(2, "0")}:${String(at.getMinutes()).padStart(2, "0")}` : String(at).slice(0, 5));
/** The part of the day of a time, «14:30» or a Date (the small hours are still the night). */
export function periodAt(at) {
  const hm = clockOf(at);
  return hm >= dayParts.noite || hm < dayParts.manha ? "noite" : hm >= dayParts.tarde ? "tarde" : "manha";
}
/** Depois da meia-noite e antes da manhã: a noite de ontem continua. */
export const isSmallHours = (at) => clockOf(at) < dayParts.manha;

/**
 * Where something of today goes in a list: the part of the day we are in first, then the ones whose
 * part has passed (still to do), then those for any time, then the parts still to come.
 */
export function periodRank(period, now = new Date()) {
  if (!period) return 2;
  const cur = periodAt(now);
  if (period === cur) return 0;
  const idx = (p) => PERIODS.findIndex((x) => x.id === p);
  return !isSmallHours(now) && idx(period) < idx(cur) ? 1 + idx(period) / 10 : 3 + idx(period);
}

/** Whether the part of the day has already passed today (a routine of the morning, now in the afternoon). */
export const periodPassed = (period, now = new Date()) => periodRank(period, now) > 0 && periodRank(period, now) < 2;

export const everyLabel = (e) => (e ? `${e.n} ${e.n === 1 ? UNITS[e.unit][1] : UNITS[e.unit][2]}` : "");
/** O A cada de uma manutenção: «1 ano ou 10.000 km». */
export const eachLabel = (k) => `${everyLabel(k.every)}${k.km ? ` ou ${thousands(k.km)}\u00a0km` : ""}`;

/**
 * O mesmo dia e a mesma hora `meses` meses depois (12: um ano); no mês sem esse dia, o último dele, como a regra que o app grava (a onRightDay do
 * helpers/recurrence.js): 31/01 → 28/02.
 */
export function sameDayAfter(d, months) {
  const last = new Date(d.getFullYear(), d.getMonth() + months + 1, 0).getDate();
  return new Date(d.getFullYear(), d.getMonth() + months, Math.min(d.getDate(), last), d.getHours(), d.getMinutes(), d.getSeconds());
}

/** Date (local midnight) plus an interval. Months keep the day, clamped to the month's end. */
export function addEvery(date, e, sign = 1) {
  const d = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  const n = e.n * sign;
  if (e.unit === "dias") d.setDate(d.getDate() + n);
  else if (e.unit === "semanas") d.setDate(d.getDate() + 7 * n);
  else {
    const months = e.unit === "anos" ? 12 * n : n;
    const day = d.getDate();
    d.setDate(1);
    d.setMonth(d.getMonth() + months);
    const last = new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();
    d.setDate(Math.min(day, last));
  }
  return d;
}

const DATE_BR = /(\d{1,2})\/(\d{1,2})\/(\d{4})/g;
function parseHistory(text) {
  const out = [];
  for (const m of String(text || "").matchAll(DATE_BR)) out.push(`${m[3]}-${pad(+m[2])}-${pad(+m[1])}`);
  return out;
}
const historyText = (list) => list.map((s) => `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}`).join(", ");

// ------------------------------------------------------------------ description

const parsePoints = (text) => {
  const m = /(\d+)/.exec(String(text || ""));
  return m ? Math.min(POINTS_MAX, Number(m[1])) : 0;
};

/** "10.000 km" -> 10000; sem número, 0. */
const readInteger = (text) => Number((/\d[\d.]*/.exec(String(text || "")) || ["0"])[0].replace(/\./g, ""));

/** Model of an event from its description, or null for a plain event. */
export function parseKind(description) {
  const lines = String(description || "").replace(/\r/g, "").split("\n");
  let i = 0;
  while (i < lines.length && !lines[i].trim()) i++;
  const m = /^#\s*([a-z]+)\b/.exec(foldText(lines[i]));
  const kind = m && TAGS[m[1]];
  if (!kind) return null;
  const labels = Object.entries(KINDS[kind].fields).map(([k, l]) => [k, foldText(l)]);
  const raw = {};
  for (i++; i < lines.length; i++) {
    const f = /^([^:]{2,24}):\s*(.*)$/.exec(lines[i]);
    if (!f) break;
    const label = foldText(f[1]);
    // "Equipamentos: A; B" and "Cômodos: A; B" (several) are the same fields
    const hit = labels.find(([, l]) => l === label || `${l}s` === label || (l.startsWith("aviso") && label.startsWith("aviso")));
    if (!hit) break;
    // «Carro: …» só é um campo depois do Quilômetros; sozinho, é uma observação de antes
    if (hit[0] === "km" ? !readInteger(f[2]) : ["carro", "kmFeita"].includes(hit[0]) && !raw.km) break;
    raw[hit[0]] = f[2].trim();
  }
  const out = { kind, notes: lines.slice(i).join("\n").trim() };
  if (kind === "remedio") {
    out.dose = raw.dose || "";
    out.who = raw.who || "";
    out.alert = !/^(nao|desligado|off)/.test(foldText(raw.alert));
    if (/^sim/.test(foldText(raw.alto))) out.alto = true; // CR-N01: o segundo aviso toca como despertador
  } else if (kind === "conta") {
    out.value = parseMoney(raw.value);
  } else if (kind === "rotina") {
    out.who = raw.who || "";
    out.points = parsePoints(raw.points);
    // "Período: manhã": a routine without a time, for that part of the day
    out.period = parsePeriod(raw.period);
    // "Volta: 2 dias depois de feita": one event, moved to today + 2 days when done (only the next one in the calendar)
    out.after = raw.after ? parseEvery(raw.after) : null;
    if (out.after) out.history = parseHistory(raw.history);
    // the room (InventarIA, by the ResolvIA), like the maintenance
    out.rooms = nameList(raw.room, MAX_ROOMS);
    out.equips = nameList(raw.equip);
    out.room = out.rooms[0] || "";
    out.equip = out.equips[0] || "";
    // "Feriados: pular", no feriado nacional ela não fica pendente
    if (/^(pul|sim)/.test(foldText(raw.skipHolidays))) out.skipHolidays = true;
    // "Reveza: Davi; Aurora", quem se reveza, na ordem (services/take-turns.js); uma pessoa só não reveza
    const order = nameList(raw.reveza, MAX_TAKE_TURNS);
    if (order.length > 1) out.reveza = order;
  } else {
    out.who = raw.who || "";
    out.every = parseEvery(raw.every) || { n: 6, unit: "meses" };
    const w = /(\d+)/.exec(raw.warn || "");
    out.warn = w ? Math.min(365, Number(w[1])) : 7;
    out.history = parseHistory(raw.history);
    out.points = parsePoints(raw.points);
    // the rooms and the items of the InventarIA, by name ("A; B" when several); room/equip: the first one
    out.rooms = nameList(raw.room, MAX_ROOMS);
    out.equips = nameList(raw.equip);
    out.room = out.rooms[0] || "";
    out.equip = out.equips[0] || "";
    // A cada quantos quilômetros, de qual carro, e com quantos foi feita da última vez (car-rules.js)
    if (raw.km) Object.assign(out, { km: readInteger(raw.km), carro: raw.carro || "", kmFeita: raw.kmFeita ? readInteger(raw.kmFeita) : null });
  }
  return out;
}

/**
 * "Ar-condicionado; Geladeira" -> the names (no repeats): a routine of the whole house (Todos) has every room and every item.
 */
const MAX_ROOMS = PLENTY;
export const MAX_TAKE_TURNS = PLENTY;
function nameList(text, max = PLENTY) {
  const out = [];
  for (const s of String(text || "").split(";")) {
    const n = s.trim();
    if (n && !out.some((x) => foldText(x) === foldText(n))) out.push(n);
  }
  return out.slice(0, max);
}

/** The rooms or the items of a maintenance: the list, or the one name of before. */
export function namesOf(list, one) {
  const names = Array.isArray(list) ? list.map((s) => String(s || "").trim()).filter(Boolean) : [];
  return names.length ? names : one && String(one).trim() ? [String(one).trim()] : [];
}

/** The rooms and the items of the InventarIA (by name: readable in any calendar; "A; B" when several). */
function addPlaces(add, L, k) {
  const rooms = namesOf(k.rooms, k.room).map((s) => s.replace(/;/g, ","));
  const equips = namesOf(k.equips, k.equip).map((s) => s.replace(/;/g, ","));
  add(rooms.length > 1 ? `${L.room}s` : L.room, rooms.join("; "));
  add(equips.length > 1 ? `${L.equip}s` : L.equip, equips.join("; "));
}

/** Description for a model and its fields (the inverse of parseKind). */
export function buildDescription(k) {
  const lines = [KINDS[k.kind].tag];
  const add = (label, v) => {
    if (v != null && String(v).trim()) lines.push(`${label}: ${String(v).replace(/\s*\n\s*/g, " ").trim()}`);
  };
  const L = KINDS[k.kind].fields;
  if (k.kind === "remedio") {
    add(L.dose, k.dose);
    add(L.who, k.who);
    if (k.alert === false) add(L.alert, "não");
    if (k.alto) add(L.alto, "sim");
  } else if (k.kind === "conta") {
    add(L.value, k.value != null ? formatMoney(k.value) : "");
  } else if (k.kind === "rotina") {
    add(L.who, k.who);
    if (k.points > 0) add(L.points, k.points);
    if (periodInfo(k.period)) add(L.period, periodInfo(k.period).label);
    if (k.after && k.after.n > 0) {
      add(L.after, `${everyLabel(k.after)} depois de feita`);
      add(L.history, historyText((k.history || []).slice(0, 8)));
    }
    addPlaces(add, L, k);
    if (k.skipHolidays) add(L.skipHolidays, "pular");
    // the last field: an older version reads it as a note
    const order = nameList((k.reveza || []).map((n) => String(n || "").replace(/;/g, ",")).join(";"), MAX_TAKE_TURNS);
    if (order.length > 1) add(L.reveza, order.join("; "));
  } else {
    add(L.who, k.who);
    add(L.every, everyLabel(k.every));
    add(L.warn, `${k.warn ?? 7} ${(k.warn ?? 7) === 1 ? "dia" : "dias"} antes`);
    add(L.history, historyText((k.history || []).slice(0, 8)));
    if (k.points > 0) add(L.points, k.points);
    addPlaces(add, L, k);
    // Os últimos: uma versão de antes os lê como observação
    if (k.km > 0) {
      add(L.km, `${thousands(k.km)} km`);
      add(L.carro, k.carro);
      if (k.kmFeita != null) add(L.kmFeita, `${thousands(k.kmFeita)} km`);
    }
  }
  const fields = lines.join("\n");
  const notes = String(k.notes || "").trim();
  if (!notes) return fields;
  // a observação que começa como um campo («Aviso: não dobrar a dose») seria lida como ele: a linha em branco separa os dois
  const asWritten = `${fields}\n${notes}`;
  return parseKind(asWritten).notes === notes.replace(/\r/g, "") ? asWritten : `${fields}\n\n${notes}`;
}

// ------------------------------------------------------------------ maintenance

/** Os quilômetros de uma manutenção, para as linhas do índice; sem eles, nada. */
const kmOf = (k) => (k.km ? { km: k.km, carro: k.carro || "", kmFeita: k.kmFeita ?? null } : {});

/** Where a maintenance item is in its cycle: {due, start, progress 0..1+, days (until due, negative when late), state}. */
export function maintStatus(k, dueYmd, today = new Date()) {
  const due = fromIsoDay(dueYmd);
  const t0 = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const start = k.history && k.history[0] && k.history[0] < dueYmd ? fromIsoDay(k.history[0]) : addEvery(due, k.every, -1);
  const total = Math.max(1, Math.round((due - start) / 86400000));
  const days = Math.round((due - t0) / 86400000);
  const progress = Math.max(0, (total - days) / total);
  const state = days < 0 ? "vencida" : days <= k.warn ? "perto" : "ok";
  return { due: dueYmd, start: ymdOf(start), progress, days, state };
}

/** The maintenance event moved to its next date after being done today. */
export function maintDone(raw, k, today = new Date()) {
  const t = ymdOf(today);
  const nextDue = addEvery(today, k.every);
  const history = [t, ...(k.history || []).filter((d) => d !== t)].slice(0, 8);
  return movedTo(raw, nextDue, buildDescription({ ...k, history }));
}

/** The event on another day: the same hour and length (an all-day one, one day), with this description. */
export function movedTo(raw, day, description) {
  const event = { summary: raw.summary, description };
  if (raw.location) event.location = raw.location;
  if (/^\d{4}-\d{2}-\d{2}$/.test(raw.start)) {
    const end = new Date(day);
    end.setDate(end.getDate() + 1);
    event.start = ymdOf(day);
    event.end = ymdOf(end);
  } else {
    const s = new Date(raw.start);
    const dur = Math.max(15 * 60000, new Date(raw.end) - s);
    const ns = new Date(day.getFullYear(), day.getMonth(), day.getDate(), s.getHours(), s.getMinutes());
    event.start = isoWithOffset(ns);
    event.end = isoWithOffset(new Date(ns.getTime() + dur));
  }
  return event;
}

/**
 * Pular a maintenance: not done this time, it goes to the next one, an interval after the day it was due (or after today, when that one has passed
 * too). Its history and points stay as they were.
 */
export function maintSkip(raw, k, today = new Date()) {
  const t0 = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const due = /^\d{4}-\d{2}-\d{2}$/.test(raw.start) ? fromIsoDay(raw.start) : new Date(raw.start);
  let next = addEvery(new Date(due.getFullYear(), due.getMonth(), due.getDate()), k.every);
  if (next <= t0) next = addEvery(t0, k.every);
  return movedTo(raw, next, raw.description || "");
}

/**
 * Amanhã: this time goes to tomorrow, at the same hour and length. Not done: its history stays as it was (one that comes back N days after done
 * counts again from the day it is done).
 */
export function toTomorrow(raw, today = new Date(), days = 1) {
  // days 0 (Hoje): a late one comes to today
  return movedTo(raw, new Date(today.getFullYear(), today.getMonth(), today.getDate() + days), raw.description || "");
}

/**
 * Pular: a routine that comes back N days after done goes to its next date as if this time
 * were over: N days after the day it was due, never before today. Its history stays as it was.
 */
export function skipNext(raw, k, today = new Date()) {
  const t0 = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const due = /^\d{4}-\d{2}-\d{2}$/.test(raw.start) ? fromIsoDay(raw.start) : new Date(raw.start);
  let next = addEvery(new Date(due.getFullYear(), due.getMonth(), due.getDate()), k.after);
  if (next < t0) next = t0;
  return movedTo(raw, next, raw.description || "");
}

export function isoWithOffset(d) {
  const off = -d.getTimezoneOffset();
  const sign = off >= 0 ? "+" : "-";
  return `${ymdOf(d)}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}${sign}${pad(Math.floor(Math.abs(off) / 60))}:${pad(Math.abs(off) % 60)}`;
}

// ------------------------------------------------------------------ what the Agora screen shows

const DAY = 86400000;
const msOf = (s) => (/^\d{4}-\d{2}-\d{2}$/.test(s) ? fromIsoDay(s).getTime() : Date.parse(s));
const hmOf = (ms) => {
  const d = new Date(ms);
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
};

/**
 * Today's doses and chores, the bills around today and every maintenance item,
 * from model occurrences [{cal, raw}] and the marks (checks).
 */
const TODO_RE = /^todo\.[a-z0-9_]+$/;

/** The lists of Levar para o ResolvIA: {maint_list, routine_list} (null: not taken), from either shape. */
export function mirrorLists(m) {
  const ok = (v) => (TODO_RE.test(v || "") ? v : null);
  if (!m || typeof m !== "object") return { maint_list: null, routine_list: null };
  if ("maint_list" in m || "routine_list" in m) return { maint_list: ok(m.maint_list), routine_list: ok(m.routine_list) };
  return { maint_list: m.maint ? ok(m.list) : null, routine_list: m.routine ? ok(m.list) : null };
}

/**
 * Ninguém em casa: {from, to} as real days YYYY-MM-DD (from <= to, at most a year), or null; ferias: true when it is a vacation (the switch De
 * férias inside Ninguém em casa).
 */
export function cleanAway(v) {
  if (!v || typeof v !== "object") return null;
  const real = (s) => {
    if (typeof s !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
    const [y, m, d] = s.split("-").map(Number);
    const t = new Date(y, m - 1, d);
    return t.getFullYear() === y && t.getMonth() === m - 1 && t.getDate() === d;
  };
  if (!real(v.from) || !real(v.to) || v.to < v.from) return null;
  if ((fromIsoDay(v.to) - fromIsoDay(v.from)) / 86400000 > 366) return null;
  return v.ferias === true ? { from: v.from, to: v.to, ferias: true } : { from: v.from, to: v.to };
}

/**
 * A routine that comes back N days after done, whose event says it was done on its own date or later ("Feito em" with that day): the calendar did
 * not move it. The last day done, or "" for one that is fine.
 */
export function afterStuck(raw, k) {
  if (!k || k.kind !== "rotina" || !k.after || raw.rrule) return "";
  const h0 = (k.history || [])[0] || "";
  const day = /^\d{4}-\d{2}-\d{2}$/.test(raw.start || "") ? raw.start : ymdOf(new Date(raw.start));
  return h0 && h0 >= day ? h0 : "";
}

/**
 * What makes two events the same thing of the house: the name, the person, how often, the hour (or the part of the day), the rooms and the
 * equipment. Two people, or two rooms, may have a routine of the same name in the same calendar; the points, the notes and the days done may differ
 * (a copy left behind keeps the ones of before).
 */
function subscription(raw, k = parseKind(raw.description)) {
  const v = k && (k.after || k.every);
  const names = (l, one) => namesOf(l, one).map(foldText).sort().join(",");
  return [
    foldText(raw.summary || ""),
    /^\d{4}-\d{2}-\d{2}$/.test(raw.start || "") ? "" : hmOf(msOf(raw.start)),
    ...(k ? [k.kind, foldText(k.who || ""), k.period || "", v ? `${v.n} ${v.unit}` : "", names(k.rooms, k.room), names(k.equips, k.equip)] : [raw.location || "", raw.description || ""]),
  ].join("\n");
}
export const sameThing = (a, b) => subscription(a) === subscription(b);

/** Onde é: os cômodos e os equipamentos; whereOf: numa linha só, para guardar na marcação. */
export const places = (k) => [...namesOf(k.rooms, k.room), ...namesOf(k.equips, k.equip)].map(foldText).sort();
export const whereOf = (k) => places(k).join(",");

/**
 * The same routine that comes back N days after done, twice in a calendar (a copy left behind when it moved). Only the later one counts; returns the
 * ones to leave out. A copy is known by its days done: the last one is also in the history of the later one, or is before all the 8 days that
 * history keeps.
 */
export function afterCopies(occurrences) {
  const groups = new Map();
  for (const o of occurrences) {
    const k = o.k || parseKind(o.raw.description);
    if (!k || k.kind !== "rotina" || !k.after || o.raw.rrule || !(k.history || []).length) continue;
    const g = `${o.cal}|${subscription(o.raw, k)}`;
    if (!groups.has(g)) groups.set(g, []);
    groups.get(g).push({ raw: o.raw, h: k.history, start: msOf(o.raw.start) });
  }
  const outside = new Set();
  for (const l of groups.values()) {
    l.forEach((a, i) => {
      const after = (b, j) => b.h[0] > a.h[0] || (b.h[0] === a.h[0] && (b.start > a.start || (b.start === a.start && j < i)));
      const identical = (b) => b.h.includes(a.h[0]) || (b.h.length >= 8 && a.h[0] < b.h[b.h.length - 1]);
      if (l.some((b, j) => j !== i && after(b, j) && identical(b))) outside.add(a.raw);
    });
  }
  return outside;
}

/**
 * A rotina que espera um aparelho (k.espera: os dias em que ele terminou; integrations/devices.js) ainda não é para fazer neste dia. depois: a que
 * tem uma data só, ou volta depois de feita: vale o aparelho daquele dia em diante.
 */
export const waitDevice = (k, day, after = false) => !!k.espera && !k.espera.some((d) => (after ? d >= day : d === day));

/**
 * A conta e a rotina «Só uma vez» que ficaram para trás continuam por fazer até alguém marcar, pular ou apagar. As marcas de todo dia vão para um arquivo aos 120 dias
 * (KEEP_CHECKS_DAYS, em data/old-records.js): até SURE_DAYS, a falta da marca diz que ela está aberta; antes disso, só a que foi anotada a tempo (o abertas do store.js).
 */
export const SURE_DAYS = 100;
const NOTE_AFTER = 70; // com quantos dias ela é anotada
const leftOpen = (key, when, t0, open) => when > t0 - SURE_DAYS * DAY || !!(open && open[key]);

/**
 * As rotinas «Só uma vez» de antes de hoje: true na que ficou por fazer (sem marca, ou com o resto de um Feito em parte), que segue atrasada até ser
 * feita, pulada ou apagada, como a conta; false na marcada hoje, que aparece feita. A feita ou pulada antes disso não vem. É «Só uma vez» a que vem
 * sozinha com o uid dela: sem uid, ou com outras do mesmo uid, é uma série de um calendário que não diz a repetição. emCurso: também a de vários
 * dias que começou antes de hoje e não acabou. desde: as que acabaram antes deste dia ficam como eram, sem voltar (o uma_vez do store.js).
 */
export function oncePast({ occurrences, checks = {}, parts = {}, feriados: holidays = true, now = Date.now(), emCurso: ongoing = false, desde: since = "", abertas: opened = null }) {
  const d = new Date(now);
  const t0 = new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const times = new Map();
  for (const { cal, raw } of occurrences) if (raw.uid) times.set(`${cal}|${raw.uid}`, (times.get(`${cal}|${raw.uid}`) || 0) + 1);
  const out = new Map();
  for (const o of occurrences) {
    const { cal, raw } = o;
    if (raw.rrule || raw.recurrence_id || times.get(`${cal}|${raw.uid}`) !== 1) continue;
    const end = msOf(raw.end);
    if (!(ongoing ? msOf(raw.start) < t0 : end <= t0) || (since && end <= fromIsoDay(since).getTime())) continue;
    const k = o.k || parseKind(raw.description);
    if (!k || k.kind !== "rotina" || k.after) continue;
    const key = o.key || occurrenceKey(cal, raw);
    if (!leftOpen(key, end, t0, opened)) continue;
    const c = checks[key];
    if (!c && holidays && k.skipHolidays && holiday(ymdOf(new Date(msOf(raw.start))))) continue; // Pular feriados: não era para fazer
    if (!c && waitDevice(k, ymdOf(new Date(msOf(raw.start))), true)) continue;
    if (!c || (c.part && parts[key] && Date.parse(c.at) < t0)) out.set(raw, true);
    else if (Date.parse(c.at) >= t0) out.set(raw, false);
  }
  return out;
}

/**
 * This event is the one a mark (`c`) created again on another date (a calendar that can't change events, as the Google one): the same name and the
 * same person, with that day in its "Feito em" or on the date it went to. The mark of a maintenance, only for a maintenance.
 */
export function recreatedFrom(c, cal, raw, k) {
  const m = c && c.moved;
  if (!m || !m.recreated || !m.summary || m.cal !== cal || m.summary !== raw.summary || !k || raw.rrule) return false;
  // O uid do novo é sabido (data/swap-event.js): o nome não decide mais; e o de outro cômodo, ou equipamento, é outro
  if (m.certo) return m.uid === raw.uid;
  if (m.onde !== undefined && m.onde !== whereOf(k)) return false;
  if (c.kind === "manutencao" ? k.kind !== "manutencao" : !k.after) return false;
  if (m.who !== undefined && m.who !== (k.who || "")) return false;
  if (!c.skipped && !c.part && (k.history || []).includes(m.day)) return true;
  // (a mark from before 1.220.1 doesn't say the date it went to: by its name)
  return !m.next || String(raw.start).slice(0, 10) === m.next;
}

/**
 * The mark (`c`) under the key of a routine that comes back N days after done is of another time: done before today, and the event is on that same
 * date (done early, or left there by the calendar). In the first 15 minutes it is still the same time (Quem fez? answered after midnight).
 */
export const oneMoreTime = (c, now = Date.now()) => !!(c && c.moved && c.moved.day < ymdOf(new Date(now)) && now - Date.parse(c.visto || c.at) > 15 * 60000);

/** A day (YYYY-MM-DD) inside the vacation. */
export const awayOn = (away, day) => !!(away && day >= away.from && day <= away.to);

/**
 * Feito em parte: where what was done of a routine is kept. One that comes back N days after done moves to the next day with each part: by its name
 * in its calendar (a calendar that can't change events gives it a new uid); one of fixed days: by the occurrence. A parte diz de quem é
 * (partOwner): outra rotina do mesmo nome guarda a dela pelo evento.
 */
export function partIdOf(cal, raw, k, key, parts = {}) {
  if (!(k && k.kind === "rotina" && k.after && !raw.rrule)) return key;
  const name = `${cal}|name:${raw.summary || raw.uid || ""}`;
  const ownerPerson = partOwner(cal, raw, k);
  return Object.keys(parts).find((id) => id === ownerPerson.de || parts[id].de === ownerPerson.de) || (fromAnother(parts[name], ownerPerson) ? ownerPerson.de : name);
}
/** De qual rotina é a parte: o evento (que segue com o uid novo: series.js) e, enquanto o novo não aparece, quem faz e onde. */
export const partOwner = (cal, raw, k) => ({ de: `${cal}|${raw.uid || raw.summary || ""}`, quem: `${foldText(k.who || "")}|${whereOf(k)}` });
/** A parte é de outra rotina com o mesmo nome (sem dona, a de antes da 1.222.0, é de quem pedir). */
export const fromAnother = (p, ownerPerson) => !!(p && p.de && ownerPerson.de) && p.de !== ownerPerson.de && p.quem !== ownerPerson.quem;

/** The points of the rest of a routine done in part (all of them, when nothing was done before). */
export function partsRest(points, pc) {
  const p = points > 0 ? points : 0;
  return pc ? Math.max(0, p - pc.list.reduce((a, x) => a + x.points, 0)) : p;
}

/** What the screen shows of the parts: how much was done, the points so far and who. */
const partInfo = (p) => (p ? { done: p.done, points: p.list.reduce((a, x) => a + x.points, 0), by: [...new Set(p.list.map((x) => x.by).filter(Boolean))] } : null);

/**
 * The medicines registered (the catalog of the index), for the EconomIA (Reposição): one row per name, with the dose and how many times it is
 * scheduled (`vezes`). Without who takes it: only what to buy again.
 */
export function medsList(catalog) {
  const by = new Map();
  for (const c of catalog || []) {
    if (!c || c.kind !== "remedio") continue;
    const name = String(c.summary || "").trim().slice(0, 120);
    if (!name) continue;
    const id = foldText(name);
    const m = by.get(id) || { nome: name, dose: "", vezes: 0 };
    if (!m.dose && c.dose) m.dose = String(c.dose).slice(0, 60);
    m.vezes += 1;
    by.set(id, m);
  }
  return [...by.values()].sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR")).slice(0, 200);
}

export function buildIndex({ occurrences, checks = {}, parts = {}, turnos: shifts = new Map(), late = 30, alertsOn = true, features = () => 7, reach = () => false, now = Date.now(), away = null, feriados: holidays = true, desde: since = "", abertas: opened = null }) {
  // Opções › Feriados desligado: o Pular feriados das rotinas não vale (o feriado conta como um dia qualquer)
  const skipHoliday = (k, d) => holidays && !!k.skipHolidays && !!holiday(d);
  const today = new Date(now);
  const t0 = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  const t1 = new Date(today.getFullYear(), today.getMonth(), today.getDate() + 1).getTime();
  const lateMs = (late || 30) * 60000;
  const out = { abertas: {}, at: new Date(now).toISOString(), late: late || 30, meds: [], routines: [], bills: [], maint: [], catalog: [], names: [], checks: {} };
  // A rotina que reveza vai com quem está na vez no lugar de quem faz (a feita, com quem estava), e com a ordem
  const ofThisTime = (sid, k, c = null) => {
    const t = shifts.get(sid);
    return t && k.reveza ? { who: (c && c.vez && c.vez.nome) || t.vez, reveza: t.ordem } : { who: k.who || "" };
  };
  if (shifts.size) out.vezes = Object.fromEntries(shifts);
  // Modo férias: today inside it, no routines (the medicines go on); after it, the days away
  // don't make a routine late nor leave yesterday's to do
  away = cleanAway(away);
  const todayYmd = ymdOf(today);
  const pausedToday = awayOn(away, todayYmd);
  const yesterdayAway = awayOn(away, ymdOf(new Date(t0 - DAY)));
  const backFrom = away && away.to < todayYmd ? fromIsoDay(away.to).getTime() + DAY : null;
  out.away = pausedToday ? away : null;
  // Mais › Rotinas: what is registered, one line per event or repeating series, at its next time
  const seriesList = new Map();
  const names = new Set();
  const seenMaint = new Set();
  // routines that come back N days after being done: done today = a check that moved the event (by event)
  const movedToday = new Map();
  const recreated = [];
  const copies = afterCopies(occurrences);
  const past = oncePast({ occurrences, checks, parts, feriados: holidays, now, desde: since, abertas: opened });
  // how late, in days: due before or during the vacation, it counts from the day back; and a holiday does not make it late (due
  // on one: late from the next day that is not)
  const delayOf = (k, due) => {
    let from = backFrom && due <= away.to ? Math.max(fromIsoDay(due).getTime(), backFrom) : fromIsoDay(due).getTime();
    while (from < t0 && skipHoliday(k, new Date(from))) from = fromIsoDay(ymdOf(new Date(from + DAY + 3600000))).getTime();
    return Math.max(0, Math.round((t0 - from) / DAY));
  };
  // (a marcação da manutenção também leva o moved; ela não é de uma rotina)
  const todays = Object.entries(checks).filter(([, v]) => v && v.moved && v.kind !== "manutencao" && Date.parse(v.at) >= t0);
  for (const [ck, v] of todays.sort((a, b) => Date.parse(a[1].at) - Date.parse(b[1].at))) {
    movedToday.set(`${v.moved.cal}|${v.moved.uid}`, [ck, v]);
    // recreated on a calendar that can't change events (Google): the new event has another uid
    if (v.moved.recreated) recreated.unshift([ck, v]);
  }
  // The copies left behind, for the calendar to leave them out too (only when there are any)
  if (copies.size) out.copias = occurrences.filter((o) => copies.has(o.raw)).map((o) => o.key || occurrenceKey(o.cal, o.raw));
  for (const o of occurrences) {
    const { cal, raw } = o;
    const k = o.k || parseKind(raw.description);
    if (!k || copies.has(raw)) continue;
    const key = o.key || occurrenceKey(cal, raw);
    const start = msOf(raw.start);
    const end = msOf(raw.end);
    const allDay = /^\d{4}-\d{2}-\d{2}$/.test(raw.start);
    const base = { key, cal, uid: raw.uid || null, rid: raw.recurrence_id || null, rrule: raw.rrule || null, summary: raw.summary || "", description: raw.description || "", location: raw.location || "", start: raw.start, end: raw.end, allDay, notes: k.notes || "" };
    if (k.who) names.add(k.who);
    const sid = `${cal}|${raw.uid || raw.summary || ""}`;
    if (k.reveza) for (const n of (shifts.get(sid) || {}).ordem || []) names.add(n);
    let ser = seriesList.get(sid);
    if (!ser) seriesList.set(sid, (ser = { next: null, solta: null, last: null }));
    const occ = { base, start, allDay, k, ficou: past.get(raw) === true };
    // A vez que a pessoa mudou sozinha (o Amanhã, o Só este evento) vem com o uid da série e sem a regra: a linha é da série, e a próxima vez é a
    // que vier antes
    const which = raw.recurrence_id && !raw.rrule ? "solta" : "next";
    if (end > t0) {
      if (!ser[which] || start < ser[which].start) ser[which] = occ;
    } else if (!ser.last || start > ser.last.start) ser.last = occ;
    if (k.kind === "remedio") {
      if (start < t0 || start >= t1) continue;
      const taken = checks[key] || null;
      const state = taken ? (taken.skipped ? "pulado" : "tomado") : now < start ? "depois" : now < start + lateMs ? "agora" : "atrasado";
      out.meds.push({ ...base, kind: "remedio", dose: k.dose, who: k.who, alert: k.alert && alertsOn, ...(k.alto ? { alto: true } : {}), time: allDay ? "" : hmOf(start), taken, state, late_min: state === "atrasado" || state === "agora" ? Math.floor((now - start) / 60000) : 0, phone: !!reach(k.who) });
    } else if (k.kind === "rotina" && k.after && !raw.rrule) {
      // One event, always the next time: shown from its day on (late ones stay until done), and as done today after "Feito"
      const id = `${cal}|${raw.uid || raw.summary}`;
      if (seenMaint.has(`r|${id}`)) continue;
      seenMaint.add(`r|${id}`);
      if (pausedToday) continue;
      // done on its own date or later and not moved by the calendar: the next time counts from that day
      const stuck = afterStuck(raw, k);
      const due = stuck ? ymdOf(addEvery(fromIsoDay(stuck), k.after)) : allDay ? raw.start : ymdOf(new Date(start));
      const dueMs = stuck ? fromIsoDay(due).getTime() : start;
      let doneToday = movedToday.get(id) || recreated.find(([, v]) => recreatedFrom(v, cal, raw, k));
      if (!doneToday && stuck === todayYmd) doneToday = [key, { by: "", kind: "rotina", at: null }];
      // Pular feriados: on a national holiday it is not today's to do (done anyway, it shows as done)
      if (!doneToday && (skipHoliday(k, todayYmd) || waitDevice(k, due, true))) continue;
      const common = { kind: "rotina", ...ofThisTime(sid, k, doneToday && !doneToday[1].skipped ? doneToday[1] : null), points: k.points || 0, period: k.period || "", skipHolidays: !!k.skipHolidays, after: k.after, history: k.history || [], time: allDay ? "" : hmOf(start), next: due, yesterday: false, part: partInfo(parts[partIdOf(cal, raw, k, key, parts)]) };
      // skipped (Pular) and its next time is already today: it is today's, to do
      const skippedToToday = doneToday && doneToday[1].skipped && dueMs < t1;
      if (doneToday && !skippedToToday) out.routines.push({ ...base, ...common, key: doneToday[0], done: doneToday[1], late: 0 });
      else if (dueMs < t1) out.routines.push({ ...base, ...common, done: null, late: delayOf(k, due) });
    } else if (k.kind === "rotina") {
      // today's, plus yesterday's that were not done (they can still be marked)
      if (pausedToday) continue;
      const todays = start < t1 && end > t0;
      const ck = checks[key];
      // A «Só uma vez» que passou do dia (oncePast): atrasada até ser feita, contada do último dia dela
      const stayed = past.get(raw);
      if (stayed && end < t0 - NOTE_AFTER * DAY) out.abertas[key] = 1;
      const late = stayed ? delayOf(k, ymdOf(new Date(Math.max(start, end - 1)))) : 0;
      const yesterday = stayed === undefined ? !todays && !yesterdayAway && start >= t0 - DAY && start < t0 && !ck : late === 1;
      // Feito em parte: the rest goes to the next day (done in part today: done today; on an earlier day: to do), for a week
      const pc = parts[key];
      const rest = stayed === undefined && !todays && !!pc && !!ck && !!ck.part && start >= t0 - 7 * DAY && start < t0;
      if (!todays && !yesterday && !rest && stayed === undefined) continue;
      if (stayed && skipHoliday(k, todayYmd)) continue;
      // Pular feriados: on a national holiday it is neither to do nor late the next day (done anyway: shown)
      if (!ck && skipHoliday(k, allDay ? raw.start : ymdOf(new Date(start)))) continue;
      if (!ck && waitDevice(k, allDay ? raw.start : ymdOf(new Date(start)), stayed !== undefined)) continue;
      const partOld = !!ck && !!ck.part && Date.parse(ck.at) < t0;
      out.routines.push({ ...base, kind: "rotina", ...ofThisTime(sid, k, ck && !partOld ? ck : null), points: k.points || 0, period: k.period || "", time: allDay ? "" : hmOf(start), done: ck && !partOld ? ck : null, yesterday: yesterday || rest, ...(stayed === undefined ? {} : { late }), part: partInfo(pc), rooms: k.rooms || [], equips: k.equips || [] });
    } else if (k.kind === "conta") {
      const paid = checks[key] || null;
      // every open one, however old, and the next 8 days; paid ones around today or paid today
      const paidToday = paid && Date.parse(paid.at) >= t0;
      if (start >= t0 + 9 * DAY || (paid && !paidToday ? start < t0 - DAY : !leftOpen(key, start, t0, opened))) continue;
      if (!paid && start < t0 - NOTE_AFTER * DAY) out.abertas[key] = 1;
      out.bills.push({ ...base, kind: "conta", value: k.value, due: allDay ? raw.start : ymdOf(new Date(start)), paid, overdue: !paid && start < t0 });
    } else if (k.kind === "manutencao") {
      // One item per event: its date is the next one (repeating events: the first one not done).
      const id = `${cal}|${raw.uid || raw.summary}`;
      if (seenMaint.has(id) || (raw.rrule && checks[key])) continue;
      seenMaint.add(id);
      const st = maintStatus(k, allDay ? raw.start : ymdOf(new Date(start)), today);
      const f = features(cal);
      // O start é o dia dela na agenda (o começo do ciclo só serve para o anel): quem abria a janela pela lista e salvava levava a data para o dia
      // da última vez
      out.maint.push({ ...base, kind: "manutencao", who: k.who, points: k.points || 0, every: k.every, warn: k.warn, history: k.history, room: k.room || "", equip: k.equip || "", rooms: k.rooms || [], equips: k.equips || [], ...kmOf(k), ...st, start: raw.start, repeating: !!raw.rrule, canMove: !!(f & 4) || (!!(f & 1) && !!(f & 2)) });
    }
  }
  // Modo férias: a routine paused in a calendar that alerts on the phone is two series (until the day before the vacation, with UNTIL, and from the
  // day back): one line, the next one
  const pieces = new Map();
  for (const ser of seriesList.values()) {
    const { k } = ser.next || ser.solta || ser.last;
    // one event that moves after it is done (maintenance, "volta N dias depois"): late is still registered; a bill: the unpaid
    // ones too; And a routine of one time left to do
    const moving = k.kind === "manutencao" || (k.kind === "rotina" && k.after);
    const o = ser.next || ser.solta || (ser.last && (moving || ser.last.ficou || (k.kind === "conta" && !checks[ser.last.base.key] && leftOpen(ser.last.base.key, ser.last.start, t0, opened))) ? ser.last : null);
    if (!o) continue;
    if (o.base.rrule && ser.next) {
      const id = `${o.base.cal}|${k.kind}|${o.base.summary}`;
      const twin = pieces.get(id);
      if (twin && (/UNTIL=/.test(twin.rrule) || /UNTIL=/.test(o.base.rrule))) {
        if (twin.start <= o.start) continue;
        out.catalog.splice(out.catalog.indexOf(twin.row), 1);
      }
      pieces.set(id, { rrule: o.base.rrule, start: o.start, row: null });
    }
    const row = {
      ...o.base,
      kind: k.kind,
      ...ofThisTime(`${o.base.cal}|${o.base.uid || o.base.summary || ""}`, k),
      dose: k.dose || "",
      alert: k.kind === "remedio" ? !!k.alert : null,
      ...(k.alto ? { alto: true } : {}),
      points: k.points || 0,
      every: k.every || null,
      ...kmOf(k),
      after: k.after || null,
      period: k.period || "",
      skipHolidays: !!k.skipHolidays,
      value: k.value ?? null,
      room: k.room || "",
      equip: k.equip || "",
      rooms: k.rooms || [],
      equips: k.equips || [],
      time: o.allDay ? "" : hmOf(o.start),
      next: ymdOf(new Date(Math.min(o.start, (ser.solta || o).start))),
      late: !ser.next && !ser.solta,
    };
    out.catalog.push(row);
    if (o.base.rrule && ser.next) pieces.get(`${o.base.cal}|${k.kind}|${o.base.summary}`).row = row;
  }
  out.catalog.sort((a, b) => a.summary.localeCompare(b.summary, "pt-BR") || a.next.localeCompare(b.next) || a.time.localeCompare(b.time));
  out.meds.sort((a, b) => msOf(a.start) - msOf(b.start) || a.summary.localeCompare(b.summary, "pt-BR"));
  const behind = (r) => Number(!!r.yesterday || r.late > 0);
  out.routines.sort((a, b) => behind(b) - behind(a) || Number(b.allDay) - Number(a.allDay) || msOf(a.start) - msOf(b.start));
  out.bills.sort((a, b) => a.due.localeCompare(b.due));
  out.maint.sort((a, b) => a.days - b.days || a.summary.localeCompare(b.summary, "pt-BR"));
  for (const [k, v] of Object.entries(checks)) if (now - Date.parse(v.at) < 45 * DAY) out.checks[k] = v;
  out.names = [...names];
  return out;
}

/**
 * The calendar of a person (Mais › Avisos › Pessoas e pets): the one chosen (people[name].cal), none (cal false), or, not chosen, the one with the
 * first name of the person (Pessoal (Beto), Agenda da Ana); of two with it, a personal one. A new appointment of someone goes there (the screen's De
 * quem, the tools' quem). cals: the calendars that take new events, [{id, name}]. → {id, auto} or null.
 */
export function personCalendar(name, people, cals) {
  const list = cals || [];
  const key = Object.keys(people || {}).find((n) => foldText(n) === foldText(name));
  const p = (key && people[key]) || {};
  if (p.cal === false) return null;
  if (typeof p.cal === "string" && p.cal) {
    const c = list.find((x) => x.id === p.cal);
    if (c) return { id: c.id, auto: false };
  }
  const first = foldText(name).split(/\s+/)[0].replace(/[^a-z0-9]/g, "");
  if (first.length < 2) return null;
  const word = new RegExp(`(^|[^a-z0-9])${first}([^a-z0-9]|$)`);
  const hits = list.filter((c) => word.test(foldText(c.name)));
  const c = hits.find((x) => /pessoa|agenda|particular/.test(foldText(x.name))) || hits[0];
  return c ? { id: c.id, auto: true } : null;
}

/**
 * O que o + daqui cria, na ordem do Tipo do Adicionar (o `_renderModelChips` do models.js): `{tipo, nome, ic}`. Vai no `novos` do
 * share/cronologia/correria.json, e o CorrerIA abre `<tela>/?novo=<tipo>&janela=1` (ou `/app/<slug>/novo/<tipo>`). A Tarefa só com uma lista do Home
 * Assistant que aceita tarefas novas (como no Tipo).
 */
export const NEW_ONES = [
  { tipo: "evento", nome: "Compromisso", ic: "calendar-plus" },
  { tipo: "tarefa", nome: "Tarefa", ic: "list-checks" },
  { tipo: "remedio", nome: "Remédio", ic: "pill" },
  { tipo: "conta", nome: "Conta", ic: "receipt" },
  { tipo: "rotina", nome: "Rotina", ic: "spray-can" },
  { tipo: "manutencao", nome: "Manutenção", ic: "wrench" },
  // A janela Dias fora, a Nova pessoa ou pet e o Novo demérito (só com o placar ligado)
  { tipo: "fora", nome: "Dias fora", ic: "plane" },
  { tipo: "pessoa", nome: "Família", ic: "users" },
  { tipo: "demerito", nome: "Demérito", ic: "thumbs-down" },
];

/** O `novos` de agora: todos, menos a Tarefa sem uma lista que aceite (tarefas: o `todos.lists` do índice da Agora) e o
 *  Demérito sem o placar ligado (recompensas: o `scoreboardInfo().ativo`). */
export function newFromHere(tasks, { recompensas: rewards = false } = {}) {
  const itemList = (tasks || []).some((l) => l && !l.unavailable && (Number(l.features) & 1) === 1);
  return NEW_ONES.filter((n) => (n.tipo !== "tarefa" || itemList) && (n.tipo !== "demerito" || rewards)).map((n) => ({ ...n }));
}
