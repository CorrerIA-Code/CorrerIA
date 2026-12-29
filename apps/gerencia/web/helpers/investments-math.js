/* As contas dos investimentos: valor de hoje, imposto, totais e projeção. */
import { ic } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { IDX, TIPOS } from "../core/constants.js";
import { S } from "../core/state.js";
import { round2 } from "../screens/entry-form-parts.js";
import { attrs, html, nothing } from "../shared/lit.js";
import { PALETA } from "../shared/palette.js";
import { addMeses, diasEntre, diasUteis, hoje, iso, pData, pct } from "./format.js";
import { taxBands, taxRate } from "./investment-tax.js";
import { savingsRuleOn } from "./outside-rules.js";

/* ------------------------------------------------------------------ cálculos */
/* O rendimento do mês da poupança que o Banco Central publicou, em % (o savings_rule.py); 0 sem ele ou com um índice digitado à mão */
export const savingsMonth = I => I.fonte === 'bcb' && I.poupanca > 0 && I.poupanca < 10 ? I.poupanca : 0;
export function taxaAnual(inv, I = S.d.indices) {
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
      const rule = savingsRuleOn(iso(hoje())), m = I.selic > rule.selic_acima_de ? rule.mensal / 100 : Math.pow(1 + rule.parte_da_selic / 100 * selic, 1 / 12) - 1;
      return Math.pow((1 + m) * (1 + tr), 12) - 1;
    }
    case 'estimado': return t;
    case 'deprecia': return -t;
    default: return 0;
  }
}
export const corrige = inv => !['estimado', 'parado'].includes(inv.indexador);
export function valorHoje(inv, h = hoje(), d = S.d) {
  const v = +inv.valor || 0;
  if (d.ajustes.corrigir === false || !corrige(inv)) return v;
  const d0 = pData(inv.data_valor) || h;
  // bem separado por categoria: cada parte perde a taxa da sua categoria
  if (inv.indexador === 'deprecia' && inv.partes && inv.partes.length) return partesHoje(inv, h).reduce((a, p) => a + p.v, 0);
  return v * Math.pow(1 + taxaAnual(inv, d.indices), diasUteis(d0, h) / 252);
}
export function partesHoje(inv, h = hoje()) {
  const anos = S.d.ajustes.corrigir === false ? 0 : diasUteis(pData(inv.data_valor) || h, h) / 252;
  return (inv.partes || []).map(p => ({ categoria: p.categoria, v: (+p.valor || 0) * Math.pow(1 - (+p.taxa || 0) / 100, anos), r: -(+p.taxa || 0) / 100 }));
}
// a taxa de um bem separado: a média das partes, pesada pelo valor
export const taxaPartes = partes => { const t = partes.reduce((a, p) => a + (+p.valor || 0), 0); return t ? round2(partes.reduce((a, p) => a + (+p.valor || 0) * (+p.taxa || 0), 0) / t) : 0; };
// quanto rende por mês; bens que perdem valor não entram (0) — a perda aparece à parte
export const rendeMes = (v, r) => Math.max(0, v * (Math.pow(1 + r, 1 / 12) - 1));
const perdeMes = (v, r) => Math.max(0, -v * (Math.pow(1 + r, 1 / 12) - 1));
// bem separado em partes: cada parte perde na sua taxa (a média pesada daria outro número que o da Evolução)
export const perdeMesInv = (i, v) => i.tipo === 'bens' && (i.partes || []).length ? partesHoje(i).reduce((a, p) => a + perdeMes(p.v, p.r), 0) : perdeMes(v, taxaAnual(i));
export const tipoDe = id => TIPOS.find(t => t.id === id) || TIPOS[TIPOS.length - 1];
export const idxDe = id => IDX.find(x => x.id === id) || IDX[0];
export const bancoDe = id => S.d.bancos.find(b => b.id === id);
export const dono = inv => inv.titular === 'terceiros' ? ((inv.terceiro || '').trim() || 'Terceiros') : 'Meu';
export const pessoas = () => [...new Set(S.d.investimentos.filter(i => i.titular === 'terceiros').map(dono))].sort((a, b) => a.localeCompare(b, 'pt-BR'));
// A cor de uma pessoa é a da CronologIA (o `pessoas` de lá, que vem no state: S.pessoasCor), achada pelo nome como no people_colors.py (o inteiro sem
// acento nem maiúsculas; senão, o primeiro nome que só uma tem); sem achar, nenhuma (o botão fica como os outros)
export const hexDaCor = id => (PALETA.find(c => c.id === id) || { fill: '' }).fill;
const dobrarNome = s => semAcento(s).split(/\s+/).filter(Boolean).join(' ');
export const corDaPessoa = nome => {
  const n = dobrarNome(nome), L = S.pessoasCor || [];
  if (!n) return '';
  const igual = L.find(p => dobrarNome(p.nome) === n);
  if (igual) return hexDaCor(igual.cor);
  const achou = L.filter(p => dobrarNome(p.nome).split(' ')[0] === n.split(' ')[0]);
  return achou.length === 1 ? hexDaCor(achou[0].cor) : '';
};
// o botão de uma pessoa pelo nome: com cor, o pontinho na cor dela e, marcado, o fundo clarinho nessa cor (.pcor.on)
export const chipPessoa = (nome, on, attributes) => { const c = corDaPessoa(nome); return html`<button class="chip${on ? ' on' : ''}${c ? ' pcor' : ''}" ${attrs(attributes)} style=${c ? `--c:${c}` : nothing}>${c ? html`<span class="bol"></span>` : ic('user', 'ic-s')}${nome}</button>`; };

export function rotuloTaxa(inv) {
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

export function totais(lista = S.d.investimentos, d = S.d) {
  const h = hoje();
  let total = 0, meu = 0, terc = 0, mes = 0, wr = 0;
  for (const i of lista) {
    const v = valorHoje(i, h, d), r = taxaAnual(i, d.indices);
    total += v; mes += rendeMes(v, r); wr += v * r;
    if (i.titular === 'terceiros') terc += v; else meu += v;
  }
  return { total, meu, terc, mes, rMed: total ? wr / total : 0 };
}

export function porEscopo(esc) {
  const l = S.d.investimentos;
  if (esc === 'meu') return l.filter(i => i.titular !== 'terceiros');
  if (esc === 'terc') return l.filter(i => i.titular === 'terceiros');
  return l;
}

export function projetar(lista, anos, aporte, comIR) {
  const h = hoje(), I = S.d.indices, meses = anos * 12;
  const base = lista.flatMap(i => i.indexador === 'deprecia' && i.partes && i.partes.length
    ? partesHoje(i, h).map(p => ({ v: p.v, r: p.r, tax: null, idade: 0 }))
    : [{ v: valorHoje(i, h), r: taxaAnual(i), tax: taxBands(i), idade: Math.max(0, diasEntre(pData(i.data_valor) || h, h)) }]);
  const V0 = base.reduce((s, b) => s + b.v, 0);
  const rMed = V0 > 0 ? base.reduce((s, b) => s + b.v * b.r, 0) / V0 : I.cdi / 100;
  const fMed = Math.pow(1 + rMed, 1 / 12);
  const ipcaM = Math.pow(1 + I.ipca / 100, 1 / 12);
  const pts = [];
  for (let m = 0; m <= meses; m++) {
    let bruto = 0, imposto = 0;
    for (const b of base) {
      const vm = b.v * Math.pow(1 + b.r, m / 12);
      bruto += vm;
      if (comIR) imposto += Math.max(0, vm - b.v) * taxRate(b.tax, b.idade + m * 30.44);
    }
    if (aporte > 0) {
      const ap = Math.abs(fMed - 1) < 1e-12 ? aporte * m : aporte * (Math.pow(fMed, m) - 1) / (fMed - 1);
      bruto += ap;
      // na média, o aporte entra no meio do caminho: a regra é a desse dia
      if (comIR) imposto += Math.max(0, ap - aporte * m) * taxRate(taxBands({}, iso(addMeses(h, Math.floor(m / 2)))), m * 30.44 / 2);
    }
    const valor = bruto - imposto;
    pts.push({ t: addMeses(h, m).getTime(), m, valor, aplicado: V0 + aporte * m, real: valor / Math.pow(ipcaM, m) });
  }
  return { pts, V0, rMed };
}

export function registrarHistorico(d) {
  const h = hoje(), t = totais(d.investimentos, d);
  const p = { d: iso(h), total: +t.total.toFixed(2), meu: +t.meu.toFixed(2), terceiros: +t.terc.toFixed(2) };
  d.historico = (d.historico || []).filter(x => x.d !== p.d);
  if (d.investimentos.length || d.historico.length) d.historico.push(p);
  d.historico.sort((a, b) => a.d < b.d ? -1 : 1);
}
