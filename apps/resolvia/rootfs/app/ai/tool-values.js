// O que as ferramentas do CorrerIA leem de um pedido e escrevem na resposta: a data, a hora, a repetição, o texto e o erro.
import { fold as foldText } from "../shared/text.js";
import { toIsoDay } from "../shared/dates.js";

export const F = { CREATE: 1, DELETE: 2, UPDATE: 4, DUE_DATE: 16, DUE_DATETIME: 32, DESCRIPTION: 64 };
export const has = (features, flag) => ((features || 0) & flag) === flag;
export const WEEKDAY = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];
export const pad = (n) => String(n).padStart(2, "0");
export const moreDays = (day, n) => {
  const d = new Date(`${day}T12:00:00Z`);
  return Number.isNaN(d.getTime()) ? "" : new Date(d.getTime() + n * 86400000).toISOString().slice(0, 10);
};
export const fold = (s) => foldText(String(s ?? "")); // o 0 é um texto aqui: a hora «0»
export const line = (v, max = 255) => String(v ?? "").replace(/\s+/g, " ").trim().slice(0, max);
export const json = (v) => JSON.stringify(v);
// the CronologIA marks the tasks it keeps here with "[cr:<tag>]" in the notes (points.js on the screen)
const MARK = /\s*\[cr:[0-9a-f]{8}\]/g;
export const stripMark = (s) => String(s || "").replace(MARK, "").trim();
export const markOf = (s) => (/\[cr:[0-9a-f]{8}\]/.exec(String(s || "")) || [""])[0];
export const keyOf = (item) => item.uid || item.summary;
// The repetition of a rule as the tools take it ({days} or the fixed {tipo, dias | dia}), and if two are the same
export const specOf = (rule) => {
  const s = !rule ? { days: 0 } : rule.tipo === "semana" ? { tipo: "semana", dias: rule.dias } : rule.tipo === "mes" ? { tipo: "mes", dia: rule.dia }
    : rule.tipo === "ano" ? { tipo: "ano", dia: rule.dia, mes: rule.mes } : rule.tipo === "meses" ? { tipo: "meses", cada: rule.cada, dia: rule.dia, desde: rule.desde } : { days: rule.days };
  return rule && rule.uteis ? { ...s, uteis: true } : s; // Somente dias úteis
};
export const sameSpec = (a, rule) => JSON.stringify(a) === JSON.stringify(specOf(rule));
export const repeats = (spec) => !!(spec && (spec.tipo || spec.days));
export const empty = (v) => v === undefined || v === null || v === "" || v === 0 || v === false || (Array.isArray(v) && !v.length);

/** A wrong argument (400): the message says what is accepted, so the AI can try again. */
export class ToolError extends Error {
  constructor(message) {
    super(message);
    this.status = 400;
  }
}

export const err = (m) => new ToolError(m);

/** A real day of the calendar? */
function realDay(y, m, d) {
  const t = new Date(y, m - 1, d);
  return t.getFullYear() === y && t.getMonth() === m - 1 && t.getDate() === d;
}

const JUST_PASSED = 60 * 86400000;
/** O ano de um DD/MM: o da próxima vez que o dia chega (em dezembro, 05/01 é o mês que vem) ou, se ele passou há pouco, o que passou (em janeiro, 30/12 foi a semana passada). */
function yearOfDay(m, d, today) {
  const year = today.getFullYear();
  return [year - 1, year, year + 1].find((y) => realDay(y, m, d) && today - new Date(y, m - 1, d) <= JUST_PASSED);
}

/** "AAAA-MM-DD" from what the AI wrote: 2026-11-09, 09/11/2026, 09/11, hoje, amanhã, ontem. */
export function parseDate(v, now = new Date()) {
  const s = fold(v);
  const base = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const rel = { hoje: 0, amanha: 1, ontem: -1, "depois de amanha": 2 }[s];
  if (rel !== undefined) return toIsoDay(new Date(base.getFullYear(), base.getMonth(), base.getDate() + rel));
  let m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s);
  let y, mo, d;
  if (m) [y, mo, d] = [+m[1], +m[2], +m[3]];
  else if ((m = /^(\d{1,2})\/(\d{1,2})(?:\/(\d{4}))?$/.exec(s))) [y, mo, d] = [m[3] ? +m[3] : yearOfDay(+m[2], +m[1], base), +m[2], +m[1]];
  if (!y || !realDay(y, mo, d)) throw err(`Data inválida: ${line(v, 40)}. Use AAAA-MM-DD (ou hoje, amanhã).`);
  return `${y}-${pad(mo)}-${pad(d)}`;
}

/** "HH:MM" from 14:30, 9:00, 9h, 14h30. */
export function parseTime(v) {
  const m = /^(\d{1,2})(?:[:h](\d{2})?)?$/.exec(fold(v).replace(/\s/g, ""));
  if (!m || +m[1] > 23 || (m[2] && +m[2] > 59)) throw err(`Horário inválido: ${line(v, 20)}. Use HH:MM.`);
  return `${pad(+m[1])}:${m[2] || "00"}`;
}

/** The due of an item in local parts: {date, time} (time null for a whole day), or null. */
export function dueParts(due) {
  if (!due) return null;
  if (/^\d{4}-\d{2}-\d{2}$/.test(due)) return { date: due, time: null };
  const at = new Date(due);
  if (Number.isNaN(at.getTime())) return null;
  return { date: toIsoDay(at), time: `${pad(at.getHours())}:${pad(at.getMinutes())}` };
}

/** The fields of a to-do action for a deadline (the same as _dueFields on the screen). */
export function dueFields(features, date, time, clearing) {
  if (!date) {
    if (!clearing) return {};
    if (has(features, F.DUE_DATE)) return { due_date: null };
    if (has(features, F.DUE_DATETIME)) return { due_datetime: null };
    return {};
  }
  if (time && has(features, F.DUE_DATETIME)) return { due_datetime: `${date} ${time}:00` };
  if (has(features, F.DUE_DATE)) return { due_date: date };
  if (has(features, F.DUE_DATETIME)) return { due_datetime: `${date} ${time || "09:00"}:00` };
  return {};
}
