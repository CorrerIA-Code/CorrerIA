// Quem consertou: ao concluir um Serviço externo, a casa guarda quem fez, o telefone, quanto cobrou e até quando vai a garantia do serviço. O gasto
// pode ir para o GerencIA (integrations/gerencia.js), e a visita aparece na ficha do item no InventarIA (o integracao.json). O telefone fica só na
// casa: nunca vai para a IA nem para as ferramentas do CorrerIA. Um conserto: {id, nome, fone, valor, data, garantia, oque, itens: [ids do
// InventarIA], gasto, em}. garantia: o último dia (AAAA-MM-DD) ou null; gasto: o id do lançamento no GerencIA, quando foi.
import crypto from "node:crypto";

import { houseDial, wholePhone } from "../shared/phone-codes.js";
import { NAME, TEXT } from "../shared/text-sizes.js";

export { warrantyDays } from "./consumer-law.js";

const row = (v, n) => (typeof v === "string" ? v.replace(/\s+/g, " ").trim().slice(0, n) : "");
const day = (v) => (typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v) && !Number.isNaN(Date.parse(v)) && new Date(v).toISOString().slice(0, 10) === v ? v : null);

/** Só os números, com o DDD: 10 ou 11 (o 55 do Brasil sai); o de outro país fica com o código dele. "" quando não é um telefone. */
export function cleanPhone(v) {
  const t = String(v == null ? "" : v).trim(), dial = houseDial(), brazil = dial === "55", s = t.replace(/\D/g, "").replace(/^0+/, "");
  // o do país da casa fica sem o código; o de outro, escrito com o +, leva o + junto quando ainda pareceria um daqui
  const n = (brazil ? /^55\d{10,11}$/.test(s) : t.startsWith("+") && s.startsWith(dial)) ? s.slice(dial.length) : s;
  if (n.length < (brazil ? 10 : 7) || n.length > 15) return "";
  return n === s && t.startsWith("+") && n.length <= 11 ? `+${n}` : n;
}

/** Reais com os centavos, ou null. */
const brl = (v) => (typeof v === "number" && Number.isFinite(v) && v > 0 && v < 10_000_000 ? Math.round(v * 100) / 100 : null);

/** O que veio da tela, de um arquivo ou de uma ferramenta, conferido; null sem quem fez ou sem o dia. */
export function repairOk(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const name = row(raw.nome, NAME);
  const data = day(raw.data);
  if (!name || !data) return null;
  const warranty = day(raw.garantia);
  const items = [...new Set((Array.isArray(raw.itens) ? raw.itens : []).filter((x) => typeof x === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(x)))];
  return {
    id: typeof raw.id === "string" && /^[a-f0-9]{8,20}$/.test(raw.id) ? raw.id : crypto.randomBytes(6).toString("hex"),
    nome: name,
    fone: cleanPhone(raw.fone),
    valor: brl(raw.valor),
    data,
    garantia: warranty && warranty >= data ? warranty : null,
    oque: row(raw.oque, TEXT),
    itens: items,
    gasto: row(raw.gasto, NAME),
    em: Number.isFinite(raw.em) ? raw.em : Date.now(),
  };
}

/** A lista inteira, do mais novo para o mais antigo, sem ids repetidos. */
export function repairsOk(raw) {
  const seenItems = new Set();
  const out = (Array.isArray(raw) ? raw : []).map(repairOk).filter((c) => c && !seenItems.has(c.id) && seenItems.add(c.id));
  return out.sort((a, b) => b.data.localeCompare(a.data) || b.em - a.em);
}

/** O que os outros apps leem (o InventarIA, na ficha do item): só os de algum item. */
export const toApps = (itemList) => itemList.filter((c) => c.itens.length).map(({ id, nome: name, fone: phoneNum, valor: value, data, garantia: warranty, oque: what, itens: items }) => ({ id, nome: name, fone: phoneNum, ...(phoneNum ? { zap: wholePhone(phoneNum) } : {}), valor: value, data, garantia: warranty, oque: what, itens: items }));
