// Quem consertou: ao concluir um Serviço externo, a casa guarda quem fez, o telefone, quanto cobrou e até quando vai a garantia do serviço. O gasto
// pode ir para o GerencIA (integrations/gerencia.js), e a visita aparece na ficha do item no InventarIA (o integracao.json). O telefone fica só na
// casa: nunca vai para a IA nem para as ferramentas do CorrerIA. Um conserto: {id, nome, fone, valor, data, garantia, oque, itens: [ids do
// InventarIA], gasto, em}. garantia: o último dia (AAAA-MM-DD) ou null; gasto: o id do lançamento no GerencIA, quando foi.
import crypto from "node:crypto";

export const MAX_CONSERTOS = 500;
/** O prazo da lei para reclamar de um serviço durável: 90 dias depois de terminado. */
export const DIAS_LEI = 90;

const linha = (v, n) => (typeof v === "string" ? v.replace(/\s+/g, " ").trim().slice(0, n) : "");
const dia = (v) => (typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v) && !Number.isNaN(Date.parse(v)) && new Date(v).toISOString().slice(0, 10) === v ? v : null);

/** Só os números, com o DDD: 10 ou 11 (o 55 do Brasil sai); o de outro país fica com o código dele. "" quando não é um telefone. */
export function foneLimpo(v) {
  const s = String(v == null ? "" : v).replace(/\D/g, "").replace(/^0+/, "");
  const n = /^55\d{10,11}$/.test(s) ? s.slice(2) : s;
  return n.length >= 10 && n.length <= 15 ? n : "";
}

/** Reais com os centavos, ou null. */
const reais = (v) => (typeof v === "number" && Number.isFinite(v) && v > 0 && v < 10_000_000 ? Math.round(v * 100) / 100 : null);

/** O que veio da tela, de um arquivo ou de uma ferramenta, conferido; null sem quem fez ou sem o dia. */
export function consertoOk(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const nome = linha(raw.nome, 60);
  const data = dia(raw.data);
  if (!nome || !data) return null;
  const garantia = dia(raw.garantia);
  const itens = [...new Set((Array.isArray(raw.itens) ? raw.itens : []).filter((x) => typeof x === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(x)))].slice(0, 20);
  return {
    id: typeof raw.id === "string" && /^[a-f0-9]{8,20}$/.test(raw.id) ? raw.id : crypto.randomBytes(6).toString("hex"),
    nome,
    fone: foneLimpo(raw.fone),
    valor: reais(raw.valor),
    data,
    garantia: garantia && garantia >= data ? garantia : null,
    oque: linha(raw.oque, 200),
    itens,
    gasto: linha(raw.gasto, 60),
    em: Number.isFinite(raw.em) ? raw.em : Date.now(),
  };
}

/** A lista inteira, do mais novo para o mais antigo, sem ids repetidos. */
export function consertosOk(raw) {
  const vistos = new Set();
  const out = (Array.isArray(raw) ? raw : []).map(consertoOk).filter((c) => c && !vistos.has(c.id) && vistos.add(c.id));
  return out.sort((a, b) => b.data.localeCompare(a.data) || b.em - a.em).slice(0, MAX_CONSERTOS);
}

/** O que os outros apps leem (o InventarIA, na ficha do item): só os de algum item. */
export const paraOsApps = (lista) => lista.filter((c) => c.itens.length).map(({ id, nome, fone, valor, data, garantia, oque, itens }) => ({ id, nome, fone, valor, data, garantia, oque, itens }));
