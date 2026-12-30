/* O imposto dos investimentos: a alíquota pelo tipo, pela data da aplicação e pelos dias, com a tabela do servidor (services/investment_tax.py, que
   faz a mesma conta). Uma faixa é [até quantos dias, a alíquota em %]; a última tem null. */
import bankNotices from "../../app/tables/bank-notices.json";
import cardIof from "../../app/tables/card-iof.json";
import healthPlan from "../../app/tables/health-plan.json";
import holidays from "../../app/tables/holidays.json";
import mailServers from "../../app/tables/mail-servers.json";
import peakHours from "../../app/tables/peak-hours.json";
import banks from "../../app/tables/banks.json";
import startingRates from "../../app/tables/starting-rates.json";
import subscriptions from "../../app/tables/subscriptions.json";
import suggestedNames from "../../app/tables/suggested-names.json";
import incomeTax from "../../app/tables/income-tax.json";
import savingsRule from "../../app/tables/savings-rule.json";
import bundled from "../../app/tables/investment-tax.json";
import { fData, today, iso, pData, pct } from "./format.js";

const REGRESSIVE = 'regressiva', RULES = { lci: 'lci', lca: 'lci', acoes: 'acoes', fii: 'fii', ouro: 'ouro', poupanca: 'poupanca' };
const UNTAXED = ['dinheiro', 'bens'], UNKNOWN = 'previdencia';
export const MAX_RATE = 50;
let table = bundled.data;
/* a do servidor, que pode ter baixado uma mais nova; sem ela (a prévia), a que veio com o módulo */
export const useTaxTable = data => { table = data || bundled.data; };
export const TABLES_BUNDLED = [['Imposto dos investimentos', bundled], ['Limite da educação no Imposto de renda', incomeTax],
  ['Avisos dos bancos', bankNotices], ['Feriados nacionais', holidays], ['Hora mais cara da luz', peakHours],
  ['Reembolso do plano de saúde', healthPlan], ['IOF da compra no exterior', cardIof], ['Regra da poupança', savingsRule], ['Bancos mais comuns', banks], ['Assinaturas', subscriptions], ['Índices de partida', startingRates], ['Servidores de e-mail', mailServers], ['Milhas e níveis de conta', suggestedNames]].map(([name, t]) => ({ nome: name, conferida: t.updated, fonte: t.source }));

const dayOf = value => (/^\d{4}-\d{2}-\d{2}/.exec(String(value || '')) || [''])[0];
/* o dia que a pessoa disse ou, sem ele, o mais antigo que se sabe (o do cadastro ou o do valor); uma oferta é de hoje */
export const appliedOn = (inv, todayDate = iso(today())) => dayOf(inv.aplicado_em) || [dayOf(inv.criado_em), dayOf(inv.data_valor)].filter(Boolean).sort()[0] || todayDate;
export const ownRate = inv => typeof inv.aliquota === 'number' && inv.aliquota >= 0 && inv.aliquota <= MAX_RATE ? inv.aliquota : null;
const rulesOf = kind => RULES[kind] ? table.fixa[RULES[kind]].map(rule => [rule.desde, [[null, rule.aliquota]]]) : table[REGRESSIVE].map(rule => [rule.desde, rule.faixas]);
/* as faixas de um investimento (tipo) ou de uma oferta (produto); null: não se sabe (a previdência) */
export function taxBands(inv, today) {
  const own = ownRate(inv), kind = inv.tipo || inv.produto;
  if (own != null) return [[null, own]];
  if (kind === UNKNOWN) return null;
  if (UNTAXED.includes(kind)) return [[null, 0]];
  const rules = rulesOf(kind), day = appliedOn(inv, today);
  return ([...rules].reverse().find(([start]) => start <= day) || rules[0])[1];
}
export const taxRate = (bands, days) => bands ? bands.find(([end]) => end == null || days <= end)[1] / 100 : 0;
/* LCI e LCA: a oferta mostra também a taxa de um CDB que renderia o mesmo */
export const isSpecial = inv => !!RULES[inv.tipo || inv.produto];

const percent = rate => rate ? `${pct(rate)}%` : 'isento';
/* «Isento», «20%», «22,5% a 15%» ou, na previdência, «Não desconta» */
export const taxLabel = bands => {
  const text = !bands ? 'não desconta' : bands.length > 1 ? `${percent(bands[0][1])} a ${percent(bands[bands.length - 1][1])}` : percent(bands[0][1]);
  return text[0].toUpperCase() + text.slice(1);
};
/* o tipo em que a data da aplicação muda a alíquota, e a regra em palavras */
export const dateDecides = kind => rulesOf(kind).length > 1 && !UNTAXED.includes(kind) && kind !== UNKNOWN;
export const rulesText = kind => {
  const [first, ...others] = rulesOf(kind);
  return `Antes de ${fData(pData(others[0][0]))}: ${taxLabel(first[1]).toLowerCase()}. ${others.map(([start, bands]) => `A partir de ${fData(pData(start))}: ${taxLabel(bands).toLowerCase()}.`).join(' ')}`;
};
