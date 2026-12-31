// Os tipos de repetição de uma tarefa.
// - "depois" (sem tipo na regra, como sempre): volta `days` dias depois de concluída;
// - "semana": volta no próximo dia da semana marcado (`dias`: 0 domingo … 6 sábado);
// - "mes": volta no próximo dia `dia` do mês (1 a 31; num mês mais curto, o último dia dele).
// - "ano": volta todo ano no dia `dia` do mês `mes` (29 de fevereiro, no ano sem ele, é o 28);
// - "meses": volta de `cada` em `cada` meses (2 a 120), no dia `dia`, contando do mês `desde` (AAAA-MM).
// As fixas voltam no dia certo do calendário, não importa quando a tarefa foi concluída.
// `uteis` (Somente dias úteis) leva a volta que cai num
// fim de semana ou num feriado nacional (shared/holidays.js) para o dia útil seguinte.
import { businessDay } from "../shared/holidays.js";
import { foldTrim } from "../shared/text.js";
import { toIsoDay } from "../shared/dates.js";

const parse = (s) => {
  const [y, m, d] = String(s).split("-").map(Number);
  return new Date(y, m - 1, d);
};

export const daysOfMonth = (year, m) => new Date(year, m + 1, 0).getDate();
/** O dia `dia` do mês `i` (contado desde o ano 0), ou o último dele num mês mais curto. */
const inMonth = (i, day) => toIsoDay(new Date(Math.floor(i / 12), i % 12, Math.min(day, daysOfMonth(Math.floor(i / 12), i % 12))));

export const MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
export const WEEKDAYS = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
const NO_ACCENT = ["domingo", "segunda", "terca", "quarta", "quinta", "sexta", "sabado"];

/** A day of the week by number (0–6) or name ("segunda", "segunda-feira", "sáb"), or -1. */
export function weekdayOf(v) {
  if (typeof v === "number") return Number.isInteger(v) && v >= 0 && v <= 6 ? v : -1;
  const s = foldTrim(v).replace(/-feira$/, "");
  if (/^[0-6]$/.test(s)) return Number(s);
  if (s.length < 3) return -1;
  return NO_ACCENT.findIndex((n) => n.startsWith(s));
}

/**
 * The fixed part of a rule: {tipo: "semana", dias}, {tipo: "mes", dia}, {tipo: "ano", dia, mes} or {tipo: "meses", cada,
 * dia, desde}; null for "depois" (no tipo).
 * Throws an Error that says what is accepted.
 */
export function pinned(kind, days, day, { mes: month, cada: each, desde: since } = {}) {
  if (kind === undefined || kind === null || kind === "" || kind === "depois") return null;
  if (kind === "semana") {
    const list = Array.isArray(days) ? days : [];
    const out = list.map(weekdayOf);
    if (!out.length || out.some((n) => n < 0)) throw new Error("dias: os dias da semana, de 0 (domingo) a 6 (sábado)");
    return { tipo: kind, dias: [...new Set(out)].sort((a, b) => a - b) };
  }
  if (kind === "mes") {
    const n = Number(day);
    if (!Number.isInteger(n) || n < 1 || n > 31) throw new Error("dia: de 1 a 31");
    return { tipo: kind, dia: n };
  }
  if (kind === "ano") {
    const [n, m] = [Number(day), Number(month)];
    if (!Number.isInteger(m) || m < 1 || m > 12) throw new Error("mes: de 1 a 12");
    if (!Number.isInteger(n) || n < 1 || n > daysOfMonth(2024, m - 1)) throw new Error(`dia: de 1 a ${daysOfMonth(2024, m - 1)}`);
    return { tipo: kind, dia: n, mes: m };
  }
  if (kind === "meses") {
    const [n, c] = [Number(day), Number(each)];
    if (!Number.isInteger(c) || c < 2 || c > 120) throw new Error("cada: de 2 a 120 meses");
    if (!Number.isInteger(n) || n < 1 || n > 31) throw new Error("dia: de 1 a 31");
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(String(since || ""))) throw new Error("desde: o mês da primeira vez, AAAA-MM");
    return { tipo: kind, cada: c, dia: n, desde: String(since) };
  }
  throw new Error("tipo: depois, semana, mes, ano ou meses");
}

/** The first business day (no weekend, no national holiday) on or after `d` (AAAA-MM-DD). */
export function businessDaySince(d) {
  let t = parse(d);
  for (let i = 0; i < 30 && !businessDay(t); i++) t = new Date(t.getFullYear(), t.getMonth(), t.getDate() + 1);
  return toIsoDay(t);
}

/** The day a rule of N days after done comes back, done on `hoje` (AAAA-MM-DD); with `uteis`, a business day. */
export function comesBackLater(rule, today) {
  const d = parse(today);
  const t = toIsoDay(new Date(d.getFullYear(), d.getMonth(), d.getDate() + (Number(rule && rule.days) || 0)));
  return rule && rule.uteis ? businessDaySince(t) : t;
}

/** The first day of a fixed rule after `afterOf` (AAAA-MM-DD), as AAAA-MM-DD; null for a rule that is not fixed. */
export function nextOne(rule, afterOf) {
  const t = nextFixed(rule, afterOf);
  return t && rule.uteis ? businessDaySince(t) : t;
}

function nextFixed(rule, afterOf) {
  const base = parse(afterOf);
  if (rule && rule.tipo === "semana" && Array.isArray(rule.dias) && rule.dias.length) {
    for (let i = 1; i <= 7; i++) {
      const t = new Date(base.getFullYear(), base.getMonth(), base.getDate() + i);
      if (rule.dias.includes(t.getDay())) return toIsoDay(t);
    }
  }
  if (rule && rule.tipo === "mes" && rule.dia >= 1) {
    for (let k = 0; k <= 2; k++) {
      const last = new Date(base.getFullYear(), base.getMonth() + k + 1, 0).getDate();
      const t = toIsoDay(new Date(base.getFullYear(), base.getMonth() + k, Math.min(rule.dia, last)));
      if (t > afterOf) return t;
    }
  }
  if (rule && rule.tipo === "ano" && rule.dia >= 1) {
    const i = base.getFullYear() * 12 + rule.mes - 1;
    return [i, i + 12].map((x) => inMonth(x, rule.dia)).find((t) => t > afterOf);
  }
  if (rule && rule.tipo === "meses" && rule.dia >= 1) {
    const [a, m] = rule.desde.split("-").map(Number);
    const one = a * 12 + m - 1;
    const k = Math.max(0, Math.floor((base.getFullYear() * 12 + base.getMonth() - one) / rule.cada));
    return [k, k + 1].map((x) => inMonth(one + x * rule.cada, rule.dia)).find((t) => t > afterOf);
  }
  return null;
}

/** The first day of a fixed rule on or after `aPartirDe` (AAAA-MM-DD). */
export function first(rule, startingFrom) {
  const d = parse(startingFrom);
  return nextOne(rule, toIsoDay(new Date(d.getFullYear(), d.getMonth(), d.getDate() - 1)));
}

/** O mês (AAAA-MM) da primeira vez de uma regra «a cada tantos meses» no dia `dia`, a partir de um dia. */
export const firstMonth = (day, startingFrom) => first({ tipo: "mes", dia: day }, startingFrom).slice(0, 7);

/**
 * The next day of a fixed rule for a task done on `hoje` whose deadline was `prazo` (AAAA-MM-DD, or null without one): the first day of the rule
 * after the deadline that is still to come. Done before the deadline, it counts from the deadline (the bill of the 10th paid on the 2nd: the 10th of
 * the next month); done weeks late, the days that passed meanwhile are skipped (before, it came back already late, once for each of them). null for
 * a rule that is not fixed.
 */
export function following(rule, dueDate, today) {
  if (!dueDate || dueDate > today) return nextOne(rule, dueDate || today);
  // a vez que caiu num fim de semana ou feriado ainda vem, no dia útil dela: contar de hoje a pulava
  let t = nextFixed(rule, dueDate);
  while (t && (rule.uteis ? businessDaySince(t) : t) <= today) t = nextFixed(rule, t);
  return t && rule.uteis ? businessDaySince(t) : t;
}

/** Whole days from one AAAA-MM-DD to another. */
export function daysBetween(src, until) {
  const a = parse(src);
  const b = parse(until);
  return Math.round((Date.UTC(b.getFullYear(), b.getMonth(), b.getDate()) - Date.UTC(a.getFullYear(), a.getMonth(), a.getDate())) / 86400000);
}

const merge = (xs) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} e ${xs[xs.length - 1]}`);

/** How a rule repeats, said short: "todo dia", "a cada 3 dias", "toda segunda", "segunda e quinta", "todo dia 5". */
export function label(rule) {
  if (!rule) return "";
  if (rule.uteis) {
    const r = label({ ...rule, uteis: false });
    return r === "todo dia" ? "todo dia útil" : `${r}, em dia útil`;
  }
  if (rule.tipo === "semana") {
    const d = rule.dias || [];
    if (d.length === 7) return "todo dia";
    if (d.length === 1) return `${d[0] === 0 || d[0] === 6 ? "todo" : "toda"} ${WEEKDAYS[d[0]]}`;
    return merge(d.map((n) => WEEKDAYS[n]));
  }
  if (rule.tipo === "mes") return `todo dia ${rule.dia}`;
  if (rule.tipo === "ano") return `todo dia ${rule.dia} de ${MONTHS[rule.mes - 1]}`;
  if (rule.tipo === "meses") return `a cada ${rule.cada} meses, no dia ${rule.dia}`;
  const n = rule.days;
  return n === 1 ? "todo dia" : n === 7 ? "toda semana" : n === 14 ? "a cada 2 semanas" : n === 30 ? "todo mês" : `a cada ${n} dias`;
}

/** About how many days between two returns (for who wants a number: the CronologIA, the AI's ranking). */
export function interval(rule) {
  if (!rule) return 0;
  if (rule.tipo === "semana") return Math.max(1, Math.round(7 / ((rule.dias || []).length || 1)));
  if (rule.tipo === "mes") return 30;
  if (rule.tipo === "ano") return 365;
  if (rule.tipo === "meses") return 30 * rule.cada;
  return Number(rule.days) || 0;
}
