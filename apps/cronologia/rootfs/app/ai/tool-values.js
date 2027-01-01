// O que as ferramentas do CorrerIA leem de um pedido e escrevem na resposta: o dia, a hora, a repetição, o id, o dinheiro e o erro.
import { KINDS, foldText, parseEvery, ymdOf } from "../services/kinds.js";
import { endDay, monthEndText } from "../helpers/recurrence.js";
import { fromIsoDay } from "../shared/dates.js";

export const DAY = 86400000;
export const WEEKDAY = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
export const F = { CREATE: 1, DELETE: 2, UPDATE: 4 };

/** A wrong argument: the AI reads the message (it says what is valid) and tries again (400). */
export class ToolError extends Error {
  constructor(message) {
    super(message);
    this.status = 400;
  }
}
export const error = (m) => new ToolError(m);
export const lowercase = (t) => t.charAt(0).toLowerCase() + t.slice(1);

const pad = (n) => String(n).padStart(2, "0");
export const ymd = ymdOf;
export const startOfDay = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
export const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
export const isDay = (s) => /^\d{4}-\d{2}-\d{2}$/.test(String(s || ""));
export const msOf = (s) => (isDay(s) ? fromIsoDay(s).getTime() : Date.parse(s));
export const hm = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;
export const dm = (s) => (isDay(String(s).slice(0, 10)) ? `${String(s).slice(8, 10)}/${String(s).slice(5, 7)}/${String(s).slice(0, 4)}` : String(s || ""));
export const json = (v) => JSON.stringify(v);
// O atraso de uma esquecida, «4,2 vezes a frequência»
export const timesText = (x) => `${String(x.razao).replace(".", ",")} vezes a frequência`;
export const row = (v, n = 200) => String(v == null ? "" : v).replace(/\s+/g, " ").trim().slice(0, n);
export const text = (v, n = 2000) => String(v == null ? "" : v).replace(/\r/g, "").trim().slice(0, n);
export const money = (v) => (v == null ? "" : `R$ ${Number(v).toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".")}`);
export const plural = (n, one, several) => `${n} ${n === 1 ? one : several}`;
/** Os que servem para o que a pessoa disse, entre os [{id, nome}]: o do id, os do nome inteiro ou os que têm esse pedaço dele. */
export function saidAs(all, spoken) {
  const n = foldText(spoken);
  const ways = [(x) => x.id === String(spoken).trim(), (x) => foldText(x.nome) === n, (x) => !!n && foldText(x.nome).includes(n)];
  return ways.map((ok) => all.filter(ok)).find((l) => l.length) || [];
}
/** O único que serve; com dois, a pessoa diz qual: escolher por ela mexia no errado. what: «um calendário». */
export function onlyOne(hits, what) {
  if (hits.length > 1) throw error(`Mais de ${what} com esse nome: ${hits.map((x) => `${x.nome}${x.id ? ` (${x.id})` : ""}`).join(", ")}. Mande o ${hits[0].id ? "id" : "nome inteiro"}.`);
  return hits[0];
}
/** Um dia que já passou (o nascimento, a dose tomada): AAAA-MM-DD, até hoje. */
export function pastDay(v, field, today) {
  const day = row(v);
  if (!isDay(day) || Number.isNaN(Date.parse(day)) || day > today) throw error(`${field}: AAAA-MM-DD, até hoje.`);
  return day;
}
export const utcStamp = (d) => d.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");

/**
 * The year of a DD/MM: the day nearest to today (in December «05/01» is next month; in January «30/12» was last week), the first one from `desde` on
 * (the end of a period, a new event) or the last one up to `limite` (when something was done).
 */
function yearOfDay(m, d, today, { desde: since, limite: limit } = {}) {
  const days = [0, 1, -1, 2].map((k) => new Date(today.getFullYear() + k, m - 1, d)).filter((t) => t.getMonth() === m - 1);
  const areValid = days.filter((t) => (!since || t >= since) && (!limit || t <= limit)).sort((a, b) => Math.abs(a - (since || today)) - Math.abs(b - (since || today)));
  return (areValid[0] || today).getFullYear();
}

/** A day the AI wrote: AAAA-MM-DD, DD/MM/AAAA, DD/MM, hoje, amanhã, ontem (a real day of the calendar). */
export function parseDay(v, today, field = "data", noYear = {}) {
  const s = foldText(v);
  if (!s || s === "hoje") return startOfDay(today);
  if (s === "amanha") return addDays(today, 1);
  if (s === "depois de amanha") return addDays(today, 2);
  if (s === "ontem") return addDays(today, -1);
  let y;
  let m;
  let d;
  let r = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s);
  if (r) [y, m, d] = [r[1], r[2], r[3]].map(Number);
  else if ((r = /^(\d{1,2})\/(\d{1,2})(?:\/(\d{4}))?$/.exec(s))) [d, m, y] = [Number(r[1]), Number(r[2]), r[3] ? Number(r[3]) : yearOfDay(Number(r[2]), Number(r[1]), today, noYear)];
  const t = r ? new Date(y, m - 1, d) : null;
  if (!t || t.getFullYear() !== y || t.getMonth() !== m - 1 || t.getDate() !== d) throw error(`${field}: data inválida (${v}). Use AAAA-MM-DD.`);
  return t;
}

/** A time: HH:MM, H:MM, 9h, 9h30, 14:00:00 -> "HH:MM". */
export function parseTime(v, field = "inicio") {
  const r = /^(\d{1,2})(?:[:h](\d{2})?)?(?::\d{2})?$/.exec(row(v).toLowerCase().replace(/\s/g, ""));
  const h = r ? Number(r[1]) : NaN;
  const m = r && r[2] ? Number(r[2]) : 0;
  if (!(h >= 0 && h <= 23 && m >= 0 && m <= 59)) throw error(`${field}: horário inválido (${v}). Use HH:MM.`);
  return `${pad(h)}:${pad(m)}`;
}

export const at = (day, t) => {
  const [h, m] = t.split(":").map(Number);
  return new Date(day.getFullYear(), day.getMonth(), day.getDate(), h, m);
};

/** O tempo de um pedido ("2 semanas", "a cada 10 dias") em {n, unit}; o que não é um número inteiro de dias, semanas, meses ou
 *  anos ("1,5 dias", "0 dias"): null, e não outro tempo parecido (o parseEvery lê o texto livre da agenda). */
export const askedInterval = (v) => (/^(?:a cada\s+)?[1-9]\d{0,2}\s*[a-z]+$/.test(foldText(v)) ? parseEvery(v) : null);

/** "FREQ=WEEKLY;BYDAY=MO,WE" -> "toda semana (seg, qua)"; no fim do mês, "todo mês (no último dia útil)". */
export function repeatText(rrule) {
  if (!rrule) return "";
  const p = Object.fromEntries(String(rrule).replace(/^RRULE:/, "").split(";").map((x) => x.split("=")));
  const n = Number(p.INTERVAL || 1);
  const u = { DAILY: ["todo dia", "dias"], WEEKLY: ["toda semana", "semanas"], MONTHLY: ["todo mês", "meses"], YEARLY: ["todo ano", "anos"] }[p.FREQ];
  if (!u) return "repete";
  let s = n > 1 ? `a cada ${n} ${u[1]}` : u[0];
  if (p.BYDAY && p.FREQ === "WEEKLY") {
    const map = { SU: "dom", MO: "seg", TU: "ter", WE: "qua", TH: "qui", FR: "sex", SA: "sáb" };
    s += ` (${p.BYDAY.split(",").map((d) => map[d] || d).join(", ")})`;
  }
  // Do dia 29 em diante, o último dia nos meses sem ele: a vez de 28/02 também é da conta do dia 31
  const day = endDay(rrule);
  if (day) s += p.FREQ === "YEARLY" ? " (29/02; nos anos sem ele, 28/02)" : ` (dia ${day}; nos meses curtos, o último)`;
  else if (monthEndText(rrule)) s += ` (${monthEndText(rrule)})`;
  if (p.COUNT) s += `, ${plural(Number(p.COUNT), "vez", "vezes")}`;
  else if (p.UNTIL && Number.isFinite(whenMs(p.UNTIL))) s += ` até ${dm(ymd(new Date(whenMs(p.UNTIL))))}`; // 23:59 here is already tomorrow in UTC
  return s;
}

/** The parts of an occurrence id ("calendar.casa|uid|2026-11-08" or "...|20261108T190000"): {cal, uid, quando}. */
export function partsId(id) {
  const s = String(id || "").trim();
  const i = s.indexOf("|");
  const j = s.lastIndexOf("|");
  if (i < 1 || j <= i + 1 || j === s.length - 1) return null;
  return { cal: s.slice(0, i), uid: s.slice(i + 1, j), quando: s.slice(j + 1) };
}

/**
 * When an id points to: a start (ISO or AAAA-MM-DD) or a recurrence id (20261108, 20261108T190000,...Z). The Google calendar gives the recurrence id
 * of a repeating event as <event id>_<the date> (abc123_20261108T110000Z).
 */
export function whenMs(q) {
  const r = /^(?:[^|]*_)?(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})(Z?))?$/.exec(String(q || ""));
  if (r) {
    const [y, m, d, h = 0, mi = 0, s = 0] = r.slice(1, 7).map((x) => Number(x || 0));
    return r[7] ? Date.UTC(y, m - 1, d, h, mi, s) : new Date(y, m - 1, d, h, mi, s).getTime();
  }
  return msOf(q);
}

export const model = (k) => (k ? KINDS[k.kind].label : null);
export const maintStatus = (m) => (m.state === "vencida" ? `vencida há ${plural(-m.days, "dia", "dias")}` : m.days === 0 ? "vence hoje" : m.state === "perto" ? `vence em ${plural(m.days, "dia", "dias")}` : "em dia");
