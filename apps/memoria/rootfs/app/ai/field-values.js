// O que a IA manda nos campos de um bloco, conferido: os horários, os períodos, a cor, o papel e o dia. O que não serve volta com o jeito certo de mandar.
import { COLORS } from "../data/store.js";
import { PAPERS, normTime } from "../services/schedule.js";
import { foldKeepSpaces } from "../shared/text.js";
import { ToolError } from "./block-options.js";
import { PERIOD_IDS } from "./tool-fields.js";

const oneLine = (v, max) => String(v == null ? "" : v).replace(/\s+/g, " ").trim().slice(0, max);
const key = (s) => foldKeepSpaces(oneLine(s, 200));

export function times(v) {
  if (v == null) return [];
  const list = Array.isArray(v) ? v : typeof v === "string" ? v.split(/[\s,;]+/).filter(Boolean) : null;
  if (!list) throw new ToolError("horarios: uma lista de horários HH:MM.");
  const out = [];
  for (const t of list) {
    const n = normTime(String(t).trim());
    if (!n) throw new ToolError(`Horário inválido: ${t}. Use HH:MM, como 07:00.`);
    if (!out.includes(n)) out.push(n);
  }
  return out.sort();
}

export function periods(v) {
  if (v == null) return [];
  const list = Array.isArray(v) ? v : typeof v === "string" ? v.split(/[\s,;]+/).filter(Boolean) : null;
  if (!list) throw new ToolError("periodos: uma lista com manha, tarde e noite.");
  const out = [];
  for (const p of list) {
    const k = key(p);
    if (!PERIOD_IDS.includes(k)) throw new ToolError(`Período inválido: ${p}. Use manha, tarde ou noite.`);
    if (!out.includes(k)) out.push(k);
  }
  return out;
}

export function color(v) {
  const k = key(v);
  if (!COLORS.includes(k)) throw new ToolError(`Cor inválida: ${v}. As cores: ${COLORS.join(", ")}.`);
  return k;
}

export function paper(v) {
  const k = key(v);
  if (!PAPERS.includes(k)) throw new ToolError(`Papel inválido: ${v}. Use ${PAPERS.join(", ")}.`);
  return k;
}

/** A day: AAAA-MM-DD, DD/MM/AAAA, hoje, ontem or amanhã -> local midnight. */
export function day(v, now, field) {
  const s = key(v);
  const base = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  if (s === "hoje") return base;
  if (s === "ontem") return new Date(base.getFullYear(), base.getMonth(), base.getDate() - 1);
  if (s === "amanha") return new Date(base.getFullYear(), base.getMonth(), base.getDate() + 1);
  let m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
  let y, mo, d;
  if (m) [y, mo, d] = [+m[1], +m[2], +m[3]];
  else if ((m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(s))) [y, mo, d] = [+m[3], +m[2], +m[1]];
  const date = m ? new Date(y, mo - 1, d) : null;
  if (!date || date.getMonth() !== mo - 1 || date.getDate() !== d) throw new ToolError(`${field}: data inválida (${v}). Use AAAA-MM-DD.`);
  return date;
}
