/* As contas dos investimentos: valor de hoje, imposto, totais e projeção. */
import { ic } from "../components/date-field.js";
import { noAccent } from "../components/photos.js";
import { IDX, KINDS } from "../core/constants.js";
import { S } from "../core/state.js";
import { round2 } from "../screens/entry-form-parts.js";
import { attrs, html, nothing } from "../shared/lit.js";
import { PALETTE } from "../shared/palette.js";
import { addMonths, daysBetween, businessDays, today, iso, pData, pct } from "./format.js";
import { appliedOn, taxBands, taxRate } from "./investment-tax.js";
import { savingsRuleOn } from "./outside-rules.js";

/* ------------------------------------------------------------------ cálculos */
/* O rendimento do mês da poupança que o Banco Central publicou, em % (o savings_rule.py); 0 sem ele ou com um índice digitado à mão */
export const savingsMonth = I => I.fonte === 'bcb' && I.poupanca > 0 && I.poupanca < 10 ? I.poupanca : 0;
export function annualRate(inv, I = S.d.indices) {
  const t = (+inv.taxa || 0) / 100, cdi = I.cdi / 100, selic = I.selic / 100, ipca = I.ipca / 100, tr = (I.tr || 0) / 100;
  switch (inv.indexador) {
    case 'cdi_pct': return cdi * t;
    case 'cdi_mais': return (1 + cdi) * (1 + t) - 1;
    case 'pre': return t;
    case 'ipca_mais': return (1 + ipca) * (1 + t) - 1;
    case 'selic_mais': return (1 + selic) * (1 + t) - 1;
    case 'poupanca': {
      const month = savingsMonth(I);
      if (month) return Math.pow(1 + month / 100, 12) - 1;
      const rule = savingsRuleOn(iso(today())), m = I.selic > rule.selic_acima_de ? rule.mensal / 100 : Math.pow(1 + rule.parte_da_selic / 100 * selic, 1 / 12) - 1;
      return Math.pow((1 + m) * (1 + tr), 12) - 1;
    }
    case 'estimado': return t;
    case 'deprecia': return -t;
    default: return 0;
  }
}
export const fix = inv => !['estimado', 'parado'].includes(inv.indexador);
export function todayValue(inv, h = today(), d = S.d) {
  const v = +inv.valor || 0;
  if (d.ajustes.corrigir === false || !fix(inv)) return v;
  const d0 = pData(inv.data_valor) || h;
  // bem separado por categoria: cada parte perde a taxa da sua categoria
  if (inv.indexador === 'deprecia' && inv.partes && inv.partes.length) return partsToday(inv, h).reduce((a, p) => a + p.v, 0);
  return v * Math.pow(1 + annualRate(inv, d.indices), businessDays(d0, h) / 252);
}
export function partsToday(inv, h = today()) {
  const years = S.d.ajustes.corrigir === false ? 0 : businessDays(pData(inv.data_valor) || h, h) / 252;
  return (inv.partes || []).map(p => ({ categoria: p.categoria, v: (+p.valor || 0) * Math.pow(1 - (+p.taxa || 0) / 100, years), r: -(+p.taxa || 0) / 100 }));
}
// a taxa de um bem separado: a média das partes, pesada pelo valor
export const rateParts = parts => { const t = parts.reduce((a, p) => a + (+p.valor || 0), 0); return t ? round2(parts.reduce((a, p) => a + (+p.valor || 0) * (+p.taxa || 0), 0) / t) : 0; };
// quanto rende por mês; bens que perdem valor não entram (0) — a perda aparece à parte
export const yieldsMonth = (v, r) => Math.max(0, v * (Math.pow(1 + r, 1 / 12) - 1));
const losesMonth = (v, r) => Math.max(0, -v * (Math.pow(1 + r, 1 / 12) - 1));
// bem separado em partes: cada parte perde na sua taxa (a média pesada daria outro número que o da Evolução)
export const invLosesMonth = (i, v) => i.tipo === 'bens' && (i.partes || []).length ? partsToday(i).reduce((a, p) => a + losesMonth(p.v, p.r), 0) : losesMonth(v, annualRate(i));
export const kindOf = id => KINDS.find(t => t.id === id) || KINDS[KINDS.length - 1];
export const idxOf = id => IDX.find(x => x.id === id) || IDX[0];
export const bankOf = id => S.d.bancos.find(b => b.id === id);
export const owner = inv => inv.titular === 'terceiros' ? ((inv.terceiro || '').trim() || 'Terceiros') : 'Meu';
export const peopleList = () => [...new Set(S.d.investimentos.filter(i => i.titular === 'terceiros').map(owner))].sort((a, b) => a.localeCompare(b, 'pt-BR'));
// A cor de uma pessoa é a da CronologIA (o `pessoas` de lá, que vem no state: S.pessoasCor), achada pelo nome como no people_colors.py (o inteiro sem
// acento nem maiúsculas; senão, o primeiro nome que só uma tem); sem achar, nenhuma (o botão fica como os outros)
export const hexOfColor = id => (PALETTE.find(c => c.id === id) || { fill: '' }).fill;
const normalizeName = s => noAccent(s).split(/\s+/).filter(Boolean).join(' ');
export const colorOfPerson = name => {
  const n = normalizeName(name), L = S.pessoasCor || [];
  if (!n) return '';
  const isEqual = L.find(p => normalizeName(p.nome) === n);
  if (isEqual) return hexOfColor(isEqual.cor);
  const didFind = L.filter(p => normalizeName(p.nome).split(' ')[0] === n.split(' ')[0]);
  return didFind.length === 1 ? hexOfColor(didFind[0].cor) : '';
};
// o botão de uma pessoa pelo nome: com cor, o pontinho na cor dela e, marcado, o fundo clarinho nessa cor (.pcor.on)
export const personChip = (name, on, attributes) => { const c = colorOfPerson(name); return html`<button class="chip${on ? ' on' : ''}${c ? ' pcor' : ''}" ${attrs(attributes)} style=${c ? `--c:${c}` : nothing}>${c ? html`<span class="boleto"></span>` : ic('user', 'ic-s')}${name}</button>`; };

export function rateLabel(inv) {
  const t = pct(+inv.taxa || 0);
  switch (inv.indexador) {
    case 'cdi_pct': return `${t}% do CDI`;
    case 'cdi_mais': return `CDI + ${t}% a.a.`;
    case 'pre': return `${t}% a.a. pré`;
    case 'ipca_mais': return `IPCA + ${t}% a.a.`;
    case 'selic_mais': return +inv.taxa ? `Selic + ${t}% a.a.` : 'Selic';
    case 'poupanca': return 'Poupança';
    case 'estimado': return `≈ ${t}% a.a. estimado`;
    case 'deprecia': return +inv.taxa > 0 ? `perde ${t}% a.a.` : +inv.taxa < 0 ? `valoriza ${pct(-inv.taxa)}% a.a.` : 'mantém o valor';
    default: return 'Sem rendimento';
  }
}

export function totalsList(itemList = S.d.investimentos, d = S.d) {
  const h = today();
  let total = 0, myOne = 0, trd = 0, month = 0, wr = 0;
  for (const i of itemList) {
    const v = todayValue(i, h, d), r = annualRate(i, d.indices);
    total += v; month += yieldsMonth(v, r); wr += v * r;
    if (i.titular === 'terceiros') trd += v; else myOne += v;
  }
  return { total, meu: myOne, terc: trd, mes: month, rMed: total ? wr / total : 0 };
}

export function byScope(esc) {
  const l = S.d.investimentos;
  if (esc === 'meu') return l.filter(i => i.titular !== 'terceiros');
  if (esc === 'terc') return l.filter(i => i.titular === 'terceiros');
  return l;
}

export function projectAhead(itemList, years, contribution, withIncomeTax) {
  const h = today(), I = S.d.indices, months = years * 12;
  const base = itemList.flatMap(i => i.indexador === 'deprecia' && i.partes && i.partes.length
    ? partsToday(i, h).map(p => ({ v: p.v, r: p.r, tax: null, idade: 0 }))
    : [{ v: todayValue(i, h), r: annualRate(i), tax: taxBands(i), idade: Math.max(0, daysBetween(pData(appliedOn(i)) || h, h)) }]);
  const V0 = base.reduce((s, b) => s + b.v, 0);
  const rMed = V0 > 0 ? base.reduce((s, b) => s + b.v * b.r, 0) / V0 : I.cdi / 100;
  const fMed = Math.pow(1 + rMed, 1 / 12);
  const ipcaM = Math.pow(1 + I.ipca / 100, 1 / 12);
  const pts = [];
  for (let m = 0; m <= months; m++) {
    let raw = 0, tax = 0;
    for (const b of base) {
      const vm = b.v * Math.pow(1 + b.r, m / 12);
      raw += vm;
      if (withIncomeTax) tax += Math.max(0, vm - b.v) * taxRate(b.tax, b.idade + m * 30.44);
    }
    if (contribution > 0) {
      const ap = Math.abs(fMed - 1) < 1e-12 ? contribution * m : contribution * (Math.pow(fMed, m) - 1) / (fMed - 1);
      raw += ap;
      // na média, o aporte entra no meio do caminho: a regra é a desse dia
      if (withIncomeTax) tax += Math.max(0, ap - contribution * m) * taxRate(taxBands({}, iso(addMonths(h, Math.floor(m / 2)))), m * 30.44 / 2);
    }
    const value = raw - tax;
    pts.push({ t: addMonths(h, m).getTime(), m, valor: value, aplicado: V0 + contribution * m, real: value / Math.pow(ipcaM, m) });
  }
  return { pts, V0, rMed };
}

export function recordHistory(d) {
  const h = today(), t = totalsList(d.investimentos, d);
  const p = { d: iso(h), total: +t.total.toFixed(2), meu: +t.meu.toFixed(2), terceiros: +t.terc.toFixed(2) };
  d.historico = (d.historico || []).filter(x => x.d !== p.d);
  if (d.investimentos.length || d.historico.length) d.historico.push(p);
  d.historico.sort((a, b) => a.d < b.d ? -1 : 1);
}
