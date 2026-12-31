// As contas do dia da diarista, sem nada do servidor: as opções, a mensagem do WhatsApp e a guia do eSocial. A tela também usa (o telefone e o que
// vale como palavra).
import defaultValue from "../tables/domestic-worker.json" with { type: "json" };
import { foldText, ymdOf } from "./kinds.js";
import { businessDay } from "../shared/holidays.js";
import { keptHour } from "./house-hours.js";
import { houseDial } from "../shared/phone-codes.js";
import { NAME } from "../shared/text-sizes.js";

export const WORD = "Diarista";
const VALUE_MAX = 1_000_000;
const MAX_ACCOUNTS = 5_000;
export const DIA_MAX = 28; // o dia que todo mês tem
const YMD = /^\d{4}-\d{2}-\d{2}$/;
const row = (s, n) => String(s == null ? "" : s).replace(/\s+/g, " ").trim().slice(0, n);
const lowercase = (s) => (/^.[A-ZÀ-Ý]/.test(s) ? s : s.charAt(0).toLowerCase() + s.slice(1)); // a sigla fica como está

/**
 * O telefone para o wa.me, com o código do país: o do Brasil, só os dígitos (5551999991234, como sempre foi guardado); o de outro país, com o + na frente. Sem o código, vale
 * o da casa. "" quando não é um telefone.
 */
export function cleanPhone(s) {
  const outside = /^\s*\+/.test(s || "");
  const d = String(s || "").replace(/\D/g, "").replace(/^0+/, "");
  if (/^55[1-9]\d{9,10}$/.test(d)) return d;
  if (outside) return /^[1-9]\d{7,14}$/.test(d) ? `+${d}` : "";
  const dial = houseDial();
  if (dial === "55") return /^[1-9]\d{9,10}$/.test(d) ? `55${d}` : "";
  const whole = d.length > 11 || (d.startsWith(dial) && d.length - dial.length >= 8) ? d : `${dial}${d}`;
  return d.length >= 6 && whole.length >= 8 && whole.length <= 15 ? `+${whole}` : "";
}

/** 5551999991234 -> «(51) 99999-1234». */
export const prettyPhone = (d) => (d ? d.replace(/^55(\d{2})(\d{4,5})(\d{4})$/, "($1) $2-$3") : "");

/** As opções guardadas: {on, palavra, fone, avisar, conta, valor, dia? (o vencimento da guia, no lugar do da tabela)}; null: tudo como no começo. */
export function cleanCleaner(raw) {
  if (!raw || typeof raw !== "object") return null;
  const word = row(raw.palavra, NAME);
  const value = Math.min(VALUE_MAX, Math.max(0, Math.round((Number(raw.valor) || 0) * 100) / 100));
  const day = Number.isInteger(raw.dia) && raw.dia >= 1 && raw.dia <= DIA_MAX ? raw.dia : 0;
  const out = { on: raw.on === true, palavra: /[a-z0-9]/.test(foldText(word)) ? word : WORD, fone: cleanPhone(raw.fone), avisar: raw.avisar === true, conta: raw.conta === true, valor: value, ...(day ? { dia: day } : {}) };
  Object.assign(out, keptHour("diarista", raw.hora));
  return out.on || out.hora || out.palavra !== WORD || out.fone || out.avisar || out.conta || out.valor || day ? out : null;
}

/** O que já foi feito: guia, o último mês (AAAA-MM) da guia paga; contas, {compromisso: o dia} do que já foi para o GerencIA. */
export function cleanCleaning(raw) {
  const r = raw && typeof raw === "object" ? raw : {};
  const accounts = Object.entries(r.contas && typeof r.contas === "object" ? r.contas : {}).filter(([k, v]) => k.length <= 600 && YMD.test(v));
  return { guia: /^\d{4}-\d{2}$/.test(r.guia || "") ? r.guia : "", contas: Object.fromEntries(accounts.slice(-MAX_ACCOUNTS)) };
}

const words = (s) => ` ${foldText(s).replace(/[^a-z0-9]+/g, " ").trim()} `;
/** «Diarista: Carla» é dela; «Diaristas do bairro», não. */
export const isHers = (title, word) => words(title).includes(words(word));

const itemList = (l) => l.map((x) => `- ${x}`).join("\n");

/** A mensagem pronta. comodos: [{nome, itens: [o que está atrasado]}]; falta: os produtos. */
export function message({ hoje: today = false, hora: time = "", comodos: rooms = [], falta: missing = [] }) {
  const parts = [today ? "Oi! Tudo certo para hoje?" : `Oi! Tudo certo para amanhã${time ? `, às ${time}` : ""}?`];
  parts.push(rooms.length ? `Se puder, comece por aqui:\n${itemList(rooms.map((c) => `${c.nome}: ${c.itens.map(lowercase).join(", ")}`))}` : "A limpeza é a de sempre.");
  if (missing.length) parts.push(`Produtos que estão faltando:\n${itemList(missing)}`);
  return parts.join("\n\n");
}

/** Abre a conversa com a mensagem escrita; sem o telefone, o WhatsApp pergunta para quem. */
export const zapLink = (phoneNum, text) => `https://wa.me/${String(phoneNum || "").replace("+", "")}?text=${encodeURIComponent(text)}`;

// A regra da guia, de uma tabela que muda quando a lei muda (shared/tables/domestic-worker.json): a que veio com o módulo ou a mais nova que o servidor baixou.
// Cada linha vale desde um mês trabalhado.
let ruleList = defaultValue.data.regras;

/** A tabela baixada confere? Lança um erro no que não dá para usar. */
export function checkGuide(data) {
  const rows = data && data.regras;
  const between = (v, a, b) => Number.isInteger(v) && v >= a && v <= b;
  if (!Array.isArray(rows) || !rows.length || rows.length > 50) throw new Error("guia do eSocial: as regras");
  for (const r of rows)
    if (!r || !/^20\d{2}-(0[1-9]|1[0-2])$/.test(r.desde) || !between(r.dia, 1, DIA_MAX) || !["antes", "depois"].includes(r.dia_util) || !between(r.mais_de_dias, 0, 6)) throw new Error(`guia do eSocial: a regra de ${r && r.desde}`);
}

/** Passa a usar esta tabela. */
export function useGuide(data) {
  ruleList = data.regras;
}

/** A regra de um mês trabalhado (AAAA-MM): a mais nova que já começou. */
export function guideRule(ym) {
  const rows = [...ruleList].sort((a, b) => (a.desde < b.desde ? -1 : 1));
  return rows.filter((r) => r.desde <= ym).pop() || rows[0];
}

/** Os números da guia que o manual manda olhar em Tabelas, para a IA que responde por ele. */
export function guideNumbers(today = new Date()) {
  const { dia: day, dia_util: when, mais_de_dias: days } = guideRule(ymdOf(today).slice(0, 7));
  return `A guia do eSocial vence no dia ${day} do mês seguinte (se não é dia útil, no dia útil de ${when}). Quem trabalha mais de ${days} dias por semana na mesma casa é empregado doméstico.`;
}

/** O vencimento da guia do mês (AAAA-MM), no mês seguinte: o dia da pessoa ou o da tabela; no fim de semana ou no feriado, o dia útil de antes ou de depois. */
export function dueGuide(ym, day = 0) {
  const [a, m] = ym.split("-").map(Number);
  const ruleDef = guideRule(ym);
  const d = new Date(a, m, day || ruleDef.dia);
  while (!businessDay(d)) d.setDate(d.getDate() + (ruleDef.dia_util === "depois" ? 1 : -1));
  return ymdOf(d);
}

/** Vem mais dias por semana do que a lei deixa sem contrato, em pelo menos 2 semanas do mês. dias: AAAA-MM-DD, do mesmo mês. */
export function hasGuide(days) {
  const weekList = new Map();
  for (const day of new Set(days)) {
    const d = new Date(`${day}T12:00:00`);
    d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); // a segunda-feira
    const k = ymdOf(d);
    weekList.set(k, (weekList.get(k) || 0) + 1);
  }
  return [...weekList.values()].filter((n) => n > guideRule(String([...days][0]).slice(0, 7)).mais_de_dias).length >= 2;
}
