/* As contas do Caixa: vencimentos, repetição, faturas, saldo e previsão. */
import bundledHolidays from "../../app/tables/holidays.json";
import { noAccent } from "../components/photos.js";
import { S } from "../core/state.js";
import { monthlyRec } from "../screens/benefits.js";
import { openEntry, round2 } from "../screens/entry-form-parts.js";
import { MONTHS, brl, clone, colorOk, today, iso, pData, pct, uid } from "./format.js";

/* ------------------------------------------------------------------ caixa: base */
export const DEFAULT_CATEGORIES = [
  ['c-moradia', 'Moradia', 'despesa', '#62B5FF'], ['c-mercado', 'Mercado', 'despesa', '#4ED3A6'],
  ['c-restaurantes', 'Restaurantes', 'despesa', '#FFA23E'], ['c-transporte', 'Transporte', 'despesa', '#B99BFF'],
  ['c-contas', 'Contas da casa', 'despesa', '#F2C14E'], ['c-saude', 'Saúde', 'despesa', '#FF77A9'],
  ['c-educacao', 'Educação', 'despesa', '#FF8A65'], ['c-lazer', 'Lazer', 'despesa', '#3CCBDA'],
  ['c-assinaturas', 'Assinaturas', 'despesa', '#FF5A4F'], ['c-compras', 'Compras', 'despesa', '#B5B9C2'],
  ['c-pets', 'Pets', 'despesa', '#8BD45F'], ['c-impostos', 'Impostos e taxas', 'despesa', '#FFA23E'],
  ['c-outros-gastos', 'Outros gastos', 'despesa', '#B5B9C2'], ['c-investimentos', 'Investimentos', 'despesa', '#8F9BFF'],
  ['c-salario', 'Salário', 'receita', '#4ED3A6'], ['c-freelance', 'Freelance', 'receita', '#62B5FF'],
  ['c-rendimentos', 'Rendimentos', 'receita', '#B99BFF'], ['c-vendas', 'Vendas', 'receita', '#FFA23E'],
  ['c-reembolso', 'Reembolso', 'receita', '#F2C14E'], ['c-outros-receb', 'Outros recebimentos', 'receita', '#B5B9C2'],
].map(([id, name, kind, color]) => ({ id, nome: name, tipo: kind, cor: color }));
export const LONG_MONTHS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
export const WEEKDAYS = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];

export const ymFrom = s => String(s || '').slice(0, 7);
export const ymToday = () => iso(today()).slice(0, 7);
export function addYm(ym, n) { const [a, m] = ym.split('-').map(Number); return iso(new Date(a, m - 1 + n, 1)).slice(0, 7); }
export function monthName(ym, short) { const [a, m] = ym.split('-').map(Number); return short ? `${MONTHS[m - 1]}/${String(a).slice(2)}` : `${LONG_MONTHS[m - 1]} de ${a}`; }
export const capitalize = t => t.charAt(0).toUpperCase() + t.slice(1);
export function dateInMonth(ym, day) {
  const [a, m] = ym.split('-').map(Number);
  const last = new Date(a, m, 0).getDate();
  return `${ym}-${String(Math.min(Math.max(1, +day || 1), last)).padStart(2, '0')}`;
}
export const sumMonths = (data, n) => dateInMonth(addYm(ymFrom(data), n), +String(data).slice(8, 10));
// Os feriados nacionais. O servidor manda os da BrasilAPI (HOLIDAYS_API, por ano); o ano que não veio é calculado aqui, com as datas da tabela: as
// fixas e as contadas da Páscoa. A mesma conta do services/holidays.py.
let holidayRules = bundledHolidays.data;
let HOLIDAYS_API = {};
const HOL_CALC = new Map();
function easter(a) {
  const g = a % 19, b = Math.floor(a / 100), c = a % 100;
  const h = (19 * g + b - Math.floor(b / 4) - Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3) + 15) % 30;
  const l = (32 + 2 * (b % 4) + 2 * Math.floor(c / 4) - h - (c % 4)) % 7, m = Math.floor((g + 11 * h + 22 * l) / 451);
  const n = h + l - 7 * m + 114;
  return iso(new Date(a, Math.floor(n / 31) - 1, (n % 31) + 1));
}
function computedHolidays(a) {
  if (!HOL_CALC.has(a)) {
    const p = easter(a), out = {};
    for (const { dias: days, nome: name } of holidayRules.da_pascoa) out[sumDay(p, days)] = name;
    for (const { dia: day, nome: name, desde: since = 0 } of holidayRules.fixos) if (a >= since) out[`${a}-${day}`] = name;  // Tiradentes na Páscoa
    HOL_CALC.set(a, out);
  }
  return HOL_CALC.get(a);
}
export const yearHolidays = a => HOLIDAYS_API[a] || computedHolidays(a);
// o nome do feriado nacional no dia (AAAA-MM-DD); '' se não é feriado
export const holiday = s => /^\d{4}-\d{2}-\d{2}/.test(String(s || '')) ? yearHolidays(+String(s).slice(0, 4))[String(s).slice(0, 10)] || '' : '';
export const businessDay = s => { const w = pData(s).getDay(); return w !== 0 && w !== 6 && !holiday(s); };
// as datas da tabela que o servidor baixou; sem ela (a prévia), a que veio com o módulo
export function useHolidays(rules) {
  holidayRules = rules || bundledHolidays.data;
  HOL_CALC.clear();
}
// os do servidor: {ano: {AAAA-MM-DD: nome}}; o que não é uma lista de datas fica de fora
export function setHolidays(f) {
  HOLIDAYS_API = {};
  for (const [a, l] of Object.entries(f && typeof f === 'object' ? f : {}))
    if (/^\d{4}$/.test(a) && l && typeof l === 'object' && Object.keys(l).length) HOLIDAYS_API[+a] = l;
}
// O fds do fixo, «seg» ou «sex»; sem ele, o dia fica onde cai. O feriado também: «seg» é o dia útil seguinte e «sex», o dia útil anterior. A mesma
// conta do calc.data_fixo.
export const FDS = ['seg', 'sex'];
const FDS_TXT = { seg: 'no fim de semana ou feriado, no dia útil seguinte', sex: 'no fim de semana ou feriado, no dia útil anterior' };
export function adjustWeekend(data, fds) {
  if (!FDS.includes(fds)) return data;
  let s = data;
  while (!businessDay(s)) s = sumDay(s, fds === 'seg' ? 1 : -1);
  return s;
}
export const recurringDate = (r, ym) => adjustWeekend(dateInMonth(ym, r.dia), r.fds);
export const fdsTxt = r => FDS.includes(r && r.fds) ? ` (${FDS_TXT[r.fds]})` : '';
// depois de mudar o dia ou o fim de semana de um fixo: os meses já lançados, a partir de `desde`, ainda não pagos nem pulados
// e no dia que a regra de antes dava, vão para o dia da regra nova (o calc.realinhar)
export function realignRecurring(d, before, r, since) {
  for (const l of d.lancamentos) {
    if (l.recorrencia !== r.id || !/^\d{4}-\d{2}$/.test(l.competencia || '') || l.competencia < since || l.pago || l.pulado) continue;
    if (String(l.data || '').slice(0, 10) === recurringDate(before, l.competencia)) l.data = recurringDate(r, l.competencia);
  }
}
export const sumDay = (s, n) => { const x = pData(s); x.setDate(x.getDate() + n); return iso(x); };

// memória por versão dos dados (recalcula só quando S.d muda)
export let MEMO = { d: null };
export function setMEMO(v) { return (MEMO = v); }
export function memo(k, fn) { if (MEMO.d !== S.d) MEMO = { d: S.d }; if (!(k in MEMO)) MEMO[k] = fn(); return MEMO[k]; }

/* O mês fecha (Configurações › Opções › Fluxo de caixa) no último dia, num dia fixo ou no dia em que o salário entra. Com o dia 10, «novembro» vai
   de 11/11 a 10/12. O mês tem o nome de onde fica a maior parte dele: fechando até o dia 15, o mês em que começa; depois, o em que termina. As
   mesmas contas do calc.fecha_cfg, fim_comp, ini_comp e comp_ym. Sem escolha, o mês do calendário, como sempre. */
const DEFAULT_CLOSING_DAY = 10;
export function closesCfg() {
  return memo('fecha', () => {
    const a = S.d.ajustes;
    if (a.mes_fecha === 'dia') { const d = a.mes_dia; return { modo: 'dia', dia: Number.isInteger(d) && d >= 1 && d <= 28 ? d : DEFAULT_CLOSING_DAY }; }
    if (a.mes_fecha === 'salario') {
      const r = S.d.recorrencias.find(x => x.id === a.mes_fixo && x.tipo === 'receita');
      if (r) return { modo: 'salario', dia: Math.max(1, Math.min(31, Math.trunc(+r.dia) || 1)), r };
    }
    return { modo: 'ultimo', dia: 31 };
  });
}
export const compOn = () => closesCfg().modo !== 'ultimo';
export function endComp(ym) {
  return memo('fc:' + ym, () => {
    const c = closesCfg();
    if (c.modo === 'ultimo') return dateInMonth(ym, 31);
    const k = c.dia <= 15 ? addYm(ym, 1) : ym;
    if (c.modo === 'salario') {
      const x = S.d.lancamentos.find(l => l.recorrencia === c.r.id && l.competencia === k && !l.pulado);
      if (x && pData(x.data)) return String(x.data).slice(0, 10);
      return recurringDate(c.r, k);  // O salário no fim de semana vai para a segunda (ou a sexta)
    }
    return dateInMonth(k, c.dia);
  });
}
const periodStart = ym => sumDay(endComp(addYm(ym, -1)), 1);
// o mês do caixa (AAAA-MM) de uma data AAAA-MM-DD
export function compYm(dt) {
  const ym = ymFrom(dt);
  if (!compOn()) return ym;
  for (const k of [addYm(ym, -1), ym]) if (dt <= endComp(k)) return k;
  return addYm(ym, 1);
}
export const compToday = () => compYm(iso(today()));
export const monthDay = s => `${s.slice(8, 10)}/${s.slice(5, 7)}`;
export const rangeComp = ym => `${monthDay(periodStart(ym))} a ${monthDay(endComp(ym))}`;

export function accounts() {
  return memo('contas', () => {
    const out = [];
    for (const b of S.d.bancos) for (const c of b.contas || []) out.push(Object.assign({}, c, { banco: b.id, bancoNome: b.nome, cor: b.cor }));
    return out;
  });
}
export const accountOf = id => accounts().find(c => c.id === id);
export const accountName = c => c ? c.bancoNome + (c.pessoa ? ' · ' + c.pessoa : '') : 'Sem conta';
export const isRec = l => l.tipo === 'receita';
export const signal = l => isRec(l) ? 1 : -1;
// O estorno é um recebimento no cartão (a compra devolvida): desconta da fatura e não entra na conta. No que entrou e saiu do mês, é uma saída a
// menos; se ele passa das compras, o que sobra conta como entrada (o estorno e o sem_negativo do calc.py)
export const isReversal = l => isRec(l) && !!l.cartao;
export const isInflow = l => isRec(l) && !isReversal(l);
export const outputValue = l => (isReversal(l) ? -1 : 1) * (+l.valor || 0);
export const noNegative = (ent, leaves) => leaves < 0 ? [ent - leaves, 0] : [ent, leaves];
export const catOf = id => S.d.categorias.find(c => c.id === id);
export const catColor = l => l.ajuste ? '#B5B9C2' : (colorOk(catOf(l.categoria)?.cor) || '#B5B9C2');

export function cashDate(l) {
  if (l.vinculo && l.tipo !== 'receita') { const dv = linkDate(l); if (dv) return dv; }
  if (!l.cartao) return l.data;
  if (l.pago && l.fatura) return l.fatura;  // A compra paga fica na fatura em que foi paga
  const c = accountOf(l.conta), d = pData(l.data);
  return c && c.cartao && d ? statementOf(c, d, l, l.grupo ? memo('parcelas', () => firstInstallments(S.d)).get(l.grupo) : null) : l.data;
}
// o vencimento da fatura que pega a compra do dia d: do dia do fechamento em diante, a seguinte (o fatura_de do calc.py). Num mês mais curto que o
// dia do fechamento (fecha 31, compra em 30/11), o último dia do mês é o do fechamento; e as parcelas de uma compra caem uma em cada fatura: quem
// diz se é a do mês ou a seguinte é a primeira (o dia 30 vira 28 em fevereiro). A parcela que mudou de dia à mão segue a data dela
export function statementOf(c, d, l, first) {
  const closeDay = +c.fechamento || 1, dueD = +c.vencimento || 10;
  const didClose = x => x.getDate() >= Math.min(closeDay, new Date(x.getFullYear(), x.getMonth() + 1, 0).getDate());
  const k = first ? installmentNum(l) : 0;
  let passed = didClose(d);
  if (k && dateInMonth(addYm(ymFrom(iso(first.d)), k - first.k), first.dia) === iso(d)) passed = first.d.getDate() === first.dia ? didClose(first.d) : first.dia >= closeDay;
  return dateInMonth(iso(new Date(d.getFullYear(), d.getMonth() + (passed ? 1 : 0) + (dueD <= closeDay ? 1 : 0), 1)).slice(0, 7), dueD);
}
const installmentNum = l => +(/^(\d+)\/\d+$/.exec(l.parcela || '') || [])[1] || 0;
// a primeira parcela de cada compra parcelada no cartão: a data, o número e o dia da compra (o maior do grupo)
function firstInstallments(d) {
  const out = new Map();
  for (const l of d.lancamentos) {
    const k = l.grupo && l.cartao ? installmentNum(l) : 0, x = k ? pData(l.data) : null;
    if (!x) continue;
    const was = out.get(l.grupo), day = Math.max(x.getDate(), was ? was.dia : 0);
    out.set(l.grupo, !was || k < was.k ? { d: x, k, dia: day } : { d: was.d, k: was.k, dia: day });
  }
  return out;
}
// O dia em que o que está pago mexeu no saldo: o do caixa ou, pago antes de vencer, o em que foi pago (pago_em)
export const paidDay = (l, dc = l.dc || cashDate(l)) => l.pago_em && l.pago_em < dc ? l.pago_em : dc;
// A compra paga guarda a fatura em que ficou, e o que é pago antes de vencer, o dia: quem grava isso é o servidor (o carimbar_pagos do calc.py);
// aqui, a mesma conta para a prévia
export const paidKey = l => [l.data, l.conta || '', !!l.cartao].join('|');
function statementAt(l, d, installments) {
  const c = l.cartao && d.bancos.flatMap(b => b.contas || []).find(x => x.id === l.conta), dt = pData(l.data);
  return c && c.cartao && dt ? statementOf(c, dt, l, installments.get(l.grupo)) : '';
}
export function paidOf(d) {
  const p = firstInstallments(d);
  return new Map(d.lancamentos.filter(l => l.pago).map(l => [l.id, [paidKey(l), l.fatura || statementAt(l, d, p)]]));
}
export function stampPaid(d, before) {
  const hj = iso(today()), p = firstInstallments(d);
  for (const l of d.lancamentos) {
    if (!l.pago || l.pulado) { delete l.fatura; delete l.pago_em; continue; }
    const was = before.get(l.id);
    if (was && was[0] === paidKey(l)) { if (was[1] && !l.fatura) l.fatura = was[1]; continue; }
    // a fatura que veio diferente da gravada é a do Desfazer: fica
    if (!l.fatura || (was && l.fatura === was[1])) { const f = statementAt(l, d, p); if (f) l.fatura = f; else delete l.fatura; }
    if (!l.pago_em && (l.fatura || l.data) > hj) l.pago_em = hj;
  }
}

// O que o app aprende com o uso, sem a IA (as mesmas contas do calc.py: chave_descricao e categoria_aprendida)
const MONTH_DESC_RE = /\b(?:de |do |da )?(?:janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b/g;
export const descriptionKey = t => noAccent(t).replace(MONTH_DESC_RE, ' ').replace(/[^a-z ]+/g, ' ').split(' ').filter(Boolean).join(' ');
function mostCommon(cats) {
  const account = new Map();
  cats.forEach((c, i) => account.set(c, [(account.get(c) || [0])[0] + 1, i]));
  let best = null;
  for (const [c, v] of account) if (!best || v[0] > best[1][0] || (v[0] === best[1][0] && v[1] > best[1][1])) best = [c, v];
  return [best[0], best[1][0]];
}
/* A compra separada por categoria (a nota do mercado, do InventarIA): um lançamento para cada uma, todos com a mesma `compra`. No banco ela é uma
   linha só. As mesmas contas do calc.py: partes_da_compra, juntar_compra e igualar_compra */
const PURCHASE_RE = /^[A-Za-z0-9_-]{4,40}$/;
const purchaseKey = l => l.compra ? l.compra + '|' + (l.parcela || '') : '';
export const sumValue = ls => round2(ls.reduce((s, l) => s + (+l.valor || 0), 0));
export const purchaseParts = (d, l) => l.compra ? d.lancamentos.filter(x => purchaseKey(x) === purchaseKey(l)) : [l];
export const clearPurchase = l => !('compra' in l) || (typeof l.compra === 'string' && PURCHASE_RE.test(l.compra)) ? l : (({ compra: purchase, ...rest }) => rest)(l);
function purchaseGroups(ls) {
  const m = new Map();
  for (const l of ls) { const k = purchaseKey(l) || l; if (m.has(k)) m.get(k).push(l); else m.set(k, [l]); }
  return m;
}
export const mergePurchase = ls => [...purchaseGroups(ls).values()].map(g => g.length === 1 ? g[0]
  : Object.assign({}, g.reduce((m, x) => (+x.valor || 0) > (+m.valor || 0) ? x : m), { valor: sumValue(g), pago: g.every(x => x.pago), _partes: g }));
export function matchPurchase(d, l) {
  for (const x of purchaseParts(d, l)) for (const k of ['data', 'conta', 'cartao', 'pago', 'pago_em']) if (k in l) x[k] = l[k]; else delete x[k];
}
// a parte, na linha do lançamento: de quanto é a compra (ou a parcela dela)
export function partText(l) {
  const g = l.compra && memo('compras', () => purchaseGroups(S.d.lancamentos.filter(x => x.compra))).get(purchaseKey(l));
  return g && g.length > 1 ? `parte da ${l.parcela ? 'parcela' : 'compra'} de ${brl(sumValue(g)).replace(/ /g, '\u00a0')}` : '';
}
export function learnedCategory(kind, description) {
  const k = descriptionKey(description);
  if (!k) return '';
  const defaultValue = kind === 'receita' ? 'c-outros-receb' : 'c-outros-gastos';
  const cats = new Set(S.d.categorias.filter(c => (c.tipo || 'despesa') === kind).map(c => c.id));
  const usedItems = mergePurchase(S.d.lancamentos).filter(l => (l.tipo || 'despesa') === kind && !l.ajuste && cats.has(l.categoria) && l.categoria !== defaultValue)
    .map(l => [descriptionKey(l.descricao), l.categoria]);
  const equal = usedItems.filter(u => u[0] === k).map(u => u[1]).slice(-12);
  if (equal.length) return mostCommon(equal)[0];
  const p = k.split(' ')[0];
  if (p.length < 4) return '';
  const similars = usedItems.filter(u => u[0].split(' ')[0] === p).map(u => u[1]).slice(-12);
  if (similars.length >= 3) { const [c, n] = mostCommon(similars); if (n / similars.length >= 0.8) return c; }
  return '';
}

export function instance(r, ym) {
  const o = Object.assign({}, r, { id: `v:${r.id}:${ym}`, virtual: true, recorrencia: r.id, competencia: ym, data: recurringDate(r, ym), pago: false });
  delete o.inicio; delete o.fim; delete o.dia; delete o.fds;
  o.dc = cashDate(o);
  return o;
}
// O Outro do Repetir é o fixo de tantos em tantos meses, guardado com freq 'meses' e o cada (24 = a cada 2 anos). As contas são as do calc.py:
// meses_fixo, repeticao, cada_fixo, ativa_em, ainda_vale
export const OTHER_UNTIL = { minutos: 600, horas: 10, dias: 3650, meses: 600, anos: 50 };  // o número do Outro. A pausa cabe num dia; o resto, só contra um digitado errado
export const otherNumber = (v, unit) => Number.isInteger(v) && v >= 1 && v <= OTHER_UNTIL[unit] ? v : 0;
export const recurringMonths = r => r.freq === 'anual' ? 12 : r.freq === 'meses' && otherNumber(r.cada, 'meses') || 1;
export const repetition = n => n === 12 ? { freq: 'anual' } : n > 1 ? { freq: 'meses', cada: n } : {};
export const everyTxt = n => n === 1 ? 'todo mês' : n === 12 ? 'todo ano' : n % 12 ? `a cada ${n} meses` : `a cada ${n / 12} anos`;
export const daysTxt = n => n === 1 ? 'todo dia' : `a cada ${n} dias`;
export const byDuration = t => t.replace(/^todo /, 'por ');  // depois de um valor: por mês, por ano, a cada 3 meses
// todo dia 10; todo ano em março, dia 10; a cada 3 meses, dia 10
export const whenRecurring = r => { const n = recurringMonths(r); return n === 1 ? `todo dia ${r.dia}` : `${everyTxt(n)}${n % 12 ? '' : ` em ${LONG_MONTHS[+String(r.inicio).slice(5, 7) - 1]}`}, dia ${r.dia}`; };
// A recorrência acontece na competência ym? Todo mês; no mês em que começou, todo ano; ou de tantos em tantos meses, contados do começo.
export const ymDiff = (a, b) => (+b.slice(0, 4) - +a.slice(0, 4)) * 12 + +b.slice(5, 7) - +a.slice(5, 7);  // de um mês ao outro
export function activeIn(r, ym) {
  const ini = r.inicio || '9999-99', n = recurringMonths(r);
  return ini <= ym && !(r.fim && r.fim < ym) && (n === 1 || ymDiff(ini, ym) % n === 0);
}
/* A data de um fixo de tantos em tantos meses levada para outro mês, no Salvar todas as vezes: antes, só o dia mudava. As vezes que faltam andam a
   mesma distância. A que já passou sem pagar fica no mês dela, e a que já foi paga, com a data de quando foi. */
export function advanceRecurring(d, before, r, ymc, hop) {
  const src = ymc < ymToday() ? ymc : ymToday(), ofIt = ym => d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
  let ym = before.inicio;
  for (let l; activeIn(before, ym) && (l = ofIt(ym), ym < src || (l && (l.pago || l.pulado))); ym = addYm(ym, recurringMonths(before))) {
    if (!l) d.lancamentos.push(materialize(Object.assign(instance(r, ym), { data: recurringDate(before, ym) })));
  }
  if (!activeIn(before, ym)) return;  // o fixo já acabou: não falta nenhuma
  r.inicio = addYm(ym, hop);
  if (r.fim) r.fim = addYm(r.fim, hop);
  for (const l of d.lancamentos) {
    if (l.recorrencia !== r.id || !(l.competencia >= ym)) continue;
    const goes = addYm(l.competencia, hop);
    if (!l.pago && !l.pulado && String(l.data || '').slice(0, 10) === recurringDate(before, l.competencia)) l.data = recurringDate(r, goes);
    l.competencia = goes;
  }
}
// o fixo ainda acontece depois do mês ym? 12 meses à frente, ou uma volta inteira do de 2 anos
export function stillValid(r, ym) {
  for (let k = Math.max(12, recurringMonths(r)); k > 0; k--) if (activeIn(r, addYm(ym, k))) return true;
  return false;
}
export function nextYm(r) {
  let ym = addYm(ymToday(), 1) < (r.inicio || '') ? r.inicio : addYm(ymToday(), 1);
  for (let k = 0; k < Math.max(12, recurringMonths(r)) && !activeIn(r, ym); k++) ym = addYm(ym, 1);
  return ym;
}
// a próxima data do fixo, de hoje em diante; o que acabou não tem
export function nextTime(r) {
  const hj = iso(today());
  let ym = ymToday() < (r.inicio || '') ? r.inicio : ymToday();
  for (let k = 0; k <= Math.max(12, recurringMonths(r)); k++, ym = addYm(ym, 1)) if (activeIn(r, ym) && recurringDate(r, ym) >= hj) return recurringDate(r, ym);
  return '';
}
// 2 de fevereiro; 2 de fevereiro de 2028 (o ano, só quando não é este)
export const longDayText = d => `${+d.slice(8, 10)} de ${LONG_MONTHS[+d.slice(5, 7) - 1]}${d.slice(0, 4) === iso(today()).slice(0, 4) ? '' : ` de ${d.slice(0, 4)}`}`;
// Aporte: um tipo de conta a pagar, o compromisso de aplicar nos seus investimentos. Os aportes fixos
// (todo mês, todo ano dividido por 12, ou a cada 3 meses dividido por 3) somam o aporte por mês da projeção na aba Invest.
export const recById = () => memo('recId', () => new Map(S.d.recorrencias.map(r => [r.id, r])));
export const isContribution = l => !!(l.aporte || (l.recorrencia && recById().get(l.recorrencia)?.aporte));
export const recurringContributions = () => S.d.recorrencias.filter(r => r.aporte && (!r.fim || r.fim >= ymToday()));
export const monthlyContribution = () => round2(recurringContributions().reduce((s, r) => s + monthlyRec(r), 0));
export function newContribution() {
  openEntry(null, { tipo: 'despesa', aporte: true, categoria: 'c-investimentos', repete: 'mensal', cartao: false });
}
/* --------- créditos e descontos do recebimento: o bruto entra, impostos e plano descontados na fonte saem no mesmo dia */
export const hasParts = l => Array.isArray(l.partes) && l.partes.length > 0;
export const hasDiscounts = l => isRec(l) && Array.isArray(l.descontos) && l.descontos.length > 0;
export const sumParts = parts => round2((parts || []).reduce((s, p) => s + (+p.valor || 0), 0));
function partOf(l, id) { return id && hasParts(l) ? l.partes.find(p => p.id === id) : null; }
const baseDiscount = (l, x) => { const p = partOf(l, x.base); return p ? (+p.valor || 0) : (+l.valor || 0); };
export const discountValue = (l, x) => round2(x.modo === 'pct' ? baseDiscount(l, x) * (+x.valor || 0) / 100 : (+x.valor || 0));
export function discountsOf(l) {
  if (!hasDiscounts(l) || l.desconto) return [];
  const out = [];
  for (const x of l.descontos) {
    const v = discountValue(l, x);
    if (!(v > 0)) continue;
    out.push({ id: `d:${l.id}:${x.id}`, pai: l.id, paiDesc: l.descricao, desconto: true, tipo: 'despesa', descricao: x.descricao || 'Desconto',
      valor: v, categoria: x.categoria || '', conta: l.conta || '', cartao: false, data: l.data, dc: l.dc || l.data, pago: !!l.pago, pago_em: l.pago_em,
      competencia: l.competencia || null, regra: x, baseNome: partOf(l, x.base)?.descricao || '' });
  }
  return out;
}
export const totalDiscounts = l => round2(discountsOf(l).reduce((s, d) => s + d.valor, 0));
export const netOf = l => round2((+l.valor || 0) - totalDiscounts(l));
// O que cai na conta de um recebimento fixo: sem os descontos e sem os gastos que saem dele (o plano de saúde descontado do salário), a mesma conta
// do Caixa e da janela; os Fixos esqueciam os gastos ligados
export const recurringLinked = (r, ym = ymToday()) => S.d.recorrencias.filter(x => x.tipo !== 'receita' && x.vinculo === r.id && activeIn(x, ym));
export const recurringNet = r => round2(netOf(r) - recurringLinked(r).reduce((s, x) => s + (+x.valor || 0), 0));
export const ruleDesc = d => d.regra.modo === 'pct' ? `${pct(+d.regra.valor)}% ${d.baseNome ? 'de ' + d.baseNome : 'do bruto'}` : 'valor fixo';
export const AT_SOURCE = 'já pago, na fonte';
export function withDiscounts(itemList) { const out = []; for (const l of itemList) { out.push(l); for (const d of discountsOf(l)) out.push(d); } return out; }

/* --------- despesa ligada a um recebimento fixo (plano de saúde descontado do salário): a baixa dela vem com a do recebimento */
export const recMat = () => memo('recMat', () => { const m = new Map(); for (const l of S.d.lancamentos) if (l.recorrencia && l.competencia) m.set(l.recorrencia + '|' + l.competencia, l); return m; });
export const compOf = l => l.competencia || ymFrom(l.data);
function linkDate(l) {
  const r = recById().get(l.vinculo);
  if (!r) return null;
  const ym = compOf(l), m = recMat().get(r.id + '|' + ym);
  return m && !m.pulado ? m.data : (activeIn(r, ym) ? recurringDate(r, ym) : null);
}
export const linkName = l => recById().get(l.vinculo)?.descricao || 'recebimento';
export const recurringReceipts = () => S.d.recorrencias.filter(r => r.tipo === 'receita' && (!r.fim || r.fim >= ymToday()));
// quando um recebimento fixo muda de situação, as despesas ligadas a ele naquele mês acompanham (mesma data e conta)
export function writeOffLinked(d, rec) {
  if (!rec || !rec.recorrencia || rec.tipo !== 'receita') return;
  const ym = rec.competencia || ymFrom(rec.data);
  for (const r of d.recorrencias) {
    if (r.tipo === 'receita' || r.vinculo !== rec.recorrencia || !activeIn(r, ym)) continue;
    const x = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
    if (x) { if (!x.pulado) Object.assign(x, { pago: !!rec.pago, data: rec.data, conta: rec.conta || x.conta, cartao: false }); }
    else if (rec.pago) d.lancamentos.push(materialize(Object.assign({}, r, { data: rec.data, recorrencia: r.id, competencia: ym, pago: true, conta: rec.conta || r.conta, cartao: false })));
  }
  for (const x of d.lancamentos) {
    if (x.tipo !== 'receita' && !x.recorrencia && x.vinculo === rec.recorrencia && ymFrom(x.data) === ym) Object.assign(x, { pago: !!rec.pago, data: rec.data, conta: rec.conta || x.conta, cartao: false });
  }
}

export function done() { return memo('feitos', () => new Set(S.d.lancamentos.filter(l => l.recorrencia).map(l => l.recorrencia + '|' + l.competencia))); }

// O mês do caixa da conta mais velha que falta pagar (o first_month do overdue.py, com um mês de folga, porque O mês fecha muda o dia em que ele começa)
const OLDEST = '2000-01';  // uma data digitada errada (o ano 202) não vira milhares de meses
export const firstOpenMonth = () => memo('firstOpenMonth', () => {
  const isDone = done();
  let first = ymToday();
  for (const l of S.d.lancamentos) if (!l.pago && !l.pulado && l.data && ymFrom(l.data) < first) first = ymFrom(l.data);
  for (const r of S.d.recorrencias)
    for (let ym = r.inicio || first; ym < first && activeIn(r, ym); ym = addYm(ym, recurringMonths(r))) if (!isDone.has(r.id + '|' + ym)) { first = ym; break; }
  return first < OLDEST ? OLDEST : addYm(first, -1);
});
// Tudo o que entra ou sai do caixa entre dois meses (pela data do caixa: no cartão, o vencimento da fatura)
export function entriesBetween(ymStart, ymEnd) {
  return memo(`e:${ymStart}:${ymEnd}`, () => {
    const out = [];
    for (const l of S.d.lancamentos) {
      if (l.pulado) continue;
      const dc = cashDate(l), ym = compYm(dc);
      if (ym >= ymStart && ym <= ymEnd) out.push(Object.assign({ dc }, l));
    }
    const f = done();
    // Com O mês fecha, o fixo do mês seguinte pode cair neste (o salário de 10/12 em novembro)
    for (let ym = addYm(ymStart, -2), until = addYm(ymEnd, 1); ym <= until; ym = addYm(ym, 1)) {
      for (const r of S.d.recorrencias) {
        if (!activeIn(r, ym) || f.has(r.id + '|' + ym)) continue;
        const o = instance(r, ym), y = compYm(o.dc);
        if (y >= ymStart && y <= ymEnd) out.push(o);
      }
    }
    return withDiscounts(out).sort((a, b) => a.dc < b.dc ? -1 : a.dc > b.dc ? 1 : (isRec(b) - isRec(a)));
  });
}
// Lançamentos pela data da compra (para as categorias)
export function periodEntries(ym) {
  return memo('c:' + ym, () => {
    const out = S.d.lancamentos.filter(l => !l.pulado && compYm(String(l.data || '').slice(0, 10)) === ym).map(l => Object.assign({ dc: cashDate(l) }, l));
    const f = done();
    // o mês antes e o depois: com O mês fecha, ou com o fim de semana levando o fixo para o mês vizinho
    for (const y of [addYm(ym, -1), ym, addYm(ym, 1)]) {
      for (const r of S.d.recorrencias) {
        if (!activeIn(r, y) || f.has(r.id + '|' + y)) continue;
        const o = instance(r, y);
        if (compYm(o.data) === ym) out.push(o);
      }
    }
    return withDiscounts(out);
  });
}
export function findEntry(id) {
  if (String(id).startsWith('d:')) return findEntry(String(id).slice(2, String(id).lastIndexOf(':')));
  if (String(id).startsWith('v:')) {
    const [, rid, ym] = id.split(':');
    const r = S.d.recorrencias.find(x => x.id === rid);
    return r ? instance(r, ym) : null;
  }
  const l = S.d.lancamentos.find(x => x.id === id);
  return l ? Object.assign({ dc: cashDate(l) }, l) : null;
}
export function materialize(l, extra) {
  const o = { id: uid(), tipo: l.tipo, descricao: l.descricao, valor: +l.valor || 0, categoria: l.categoria || '', conta: l.conta || '',
    cartao: !!l.cartao, data: l.data, pago: !!l.pago, obs: l.obs || '', recorrencia: l.recorrencia || null, competencia: l.competencia || null };
  if (l.aporte) o.aporte = true;
  if (l.vinculo) o.vinculo = l.vinculo;
  if (l.codigo) o.codigo = l.codigo;
  if ('ir' in l && !l.virtual) o.ir = l.ir;
  if ('racha' in l && !l.virtual) o.racha = l.racha;
  if ('reembolso' in l && !l.virtual) o.reembolso = l.reembolso;
  if (hasParts(l)) o.partes = clone(l.partes);
  if (Array.isArray(l.descontos) && l.descontos.length) o.descontos = clone(l.descontos);
  return Object.assign(o, extra || {});
}

export function cashBalance(until = iso(today())) {
  return memo('s:' + until, () => {
    let s = 0;
    for (const l of S.d.lancamentos) if (!l.pulado && l.pago && paidDay(l) <= until) s += signal(l) * (+l.valor || 0) - totalDiscounts(l);
    return s;
  });
}
export function monthSummary(ym) {
  let entered = 0, hasLeft = 0, incoming = 0, outgoing = 0;
  for (const l of entriesBetween(ym, ym)) {
    if (l.ajuste) continue;
    const v = outputValue(l);
    if (isInflow(l)) { if (l.pago) entered += v; else incoming += v; } else if (l.pago) hasLeft += v; else outgoing += v;
  }
  [entered, hasLeft] = noNegative(entered, hasLeft);
  [incoming, outgoing] = noNegative(incoming, outgoing);
  return { entrou: entered, saiu: hasLeft, aEntrar: incoming, aSair: outgoing, sobra: entered - hasLeft, previsto: entered + incoming - hasLeft - outgoing };
}
export function expectedBalance(ym) {
  let s = cashBalance(endComp(ym));
  const ini = addYm(compToday(), -2);
  if (ym < ini) return s;
  for (const l of entriesBetween(ini, ym)) if (!l.pago) s += signal(l) * (+l.valor || 0);
  return s;
}
export function statementsOf(itemList) {
  const m = new Map();
  for (const l of itemList) {
    if (!l.cartao || !accountOf(l.conta)?.cartao) continue;
    const k = l.conta + '|' + l.dc;
    const f = m.get(k) || { k, conta: l.conta, dc: l.dc, itens: [], total: 0, pago: true };
    f.itens.push(l);
    f.total += (isRec(l) ? -1 : 1) * (+l.valor || 0);
    if (!l.pago) f.pago = false;
    m.set(k, f);
  }
  return [...m.values()];
}
export function hasBox() { return S.d.lancamentos.length > 0 || S.d.recorrencias.length > 0; }
