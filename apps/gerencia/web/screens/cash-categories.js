/* Caixa › Categorias, e as categorias e os fixos nas Configurações. */
import { ic } from "../components/date-field.js";
import { moreHeader, moreLead } from "../components/search.js";
import { openSheet } from "../components/sheet.js";
import { S } from "../core/state.js";
import { LONG_MONTHS, addYm, stillValid, everyTxt, catOf, compToday, accountOf, catColor, longDayText, isRec, fdsTxt, periodEntries, recurringLinked, recurringNet, capitalize, recurringMonths, accountName, monthName, nextTime, hasDiscounts, ymToday } from "../helpers/cash-math.js";
import { MONTHS, brl, colorOk, merge, pct, pct1, plural } from "../helpers/format.js";
import { html, nothing, chunks } from "../shared/lit.js";
import { collapsed } from "./bank-form.js";
import { nBenefits } from "./benefits.js";
import { cashSec } from "./cash-flow.js";
import { filtersHtml } from "./cash.js";
import { monthElectricity, round2 } from "./entry-form-parts.js";
import { recurringHours } from "./salary-hours.js";

/* --------- categorias */
// Os Gastos e os Recebimentos por categoria, cada um no seu cartão, os dois sempre à vista (saiu a escolha do tipo), com o Abrir tudo e o Fechar
// tudo dos dois: o período em botões no Filtros, como o do Fluxo, no lugar do mês do alto (o navMonth): o Mês atual (de início), o Mês passado, os 12
// meses até este (com ele) e o Outro, um mês escolhido na grade dos meses (openMonthCat). Quatro, como no Fluxo: com cinco, no celular, o «Mês
// passado» quebrava no meio
export const CAT_PER = [['mes', 'Mês atual'], ['passado', 'Mês passado'], ['12', '12 meses'], ['outro', 'Outro']];
export const ymOk = v => /^\d{4}-(0[1-9]|1[0-2])$/.test(v || '');
function catDateRange() {
  const a = compToday(), p = S.ui.catPer;
  if (p === 'passado') return [addYm(a, -1), addYm(a, -1)];
  if (p === '12') return [addYm(a, -11), a];
  if (p === 'outro' && ymOk(S.ui.catMes)) return [S.ui.catMes, S.ui.catMes];
  return [a, a];
}
export function cashCategories() {
  const [src, until] = catDateRange(), p = CAT_PER.some(([k]) => k === S.ui.catPer) && (S.ui.catPer !== 'outro' || ymOk(S.ui.catMes)) ? S.ui.catPer : 'mes';
  const labelText = k => k === 'outro' && p === 'outro' ? capitalize(monthName(src)) : CAT_PER.find(x => x[0] === k)[1];
  const chips = html`<div class="chips c4">${CAT_PER.map(([k]) => html`<button class="chip${p === k ? ' on' : ''}" data-a="cat-per" data-v="${k}" aria-label=${k === 'outro' ? 'Outro mês' : nothing}>${ic(k === 'outro' ? 'edit' : 'calendar', 'ic-s')}${labelText(k)}</button>`)}</div>`;
  return html`<div class="fold-all-line cash-fold-all"><button type="button" class="fold-all-button" data-cabecas=".card.cash-sec > .rot" data-escopo="#app" hidden></button></div><div
    class="card upper-list per-card">${filtersHtml('categorias', labelText(p), chips)}</div>${
    cashKindCategories(src, 'despesa', 'cx-', until)}${cashKindCategories(src, 'receita', 'cx-', until)}`;
}
// o Outro: o ano com os 12 meses (os nomes do campo de data, o .cal-month-list); o toque num mês fica com ele
export let CAT_YEAR = 0;
export function setCATYEAR(v) { return (CAT_YEAR = v); }
export function openMonthCat() {
  CAT_YEAR = +(ymOk(S.ui.catMes) && S.ui.catPer === 'outro' ? S.ui.catMes : compToday()).slice(0, 4);
  openSheet(() => {
    const y = CAT_YEAR, on = S.ui.catPer === 'outro' && ymOk(S.ui.catMes) ? S.ui.catMes : '', hj = compToday();
    const nav = (n, txt) => html`<button type="button" class="icbtn cal-nav" data-a="cat-ano" data-v="${n}" aria-label="${txt}">${ic(n < 0 ? 'chevL' : 'chev')}</button>`;
    return { titulo: 'Escolher o mês', icone: 'calendar',
      corpo: html`<div class="cal" role="group" aria-label="Escolher o mês"><div class="cal-header">${nav(-1, 'Ano anterior')}<span class="cal-heading">${y}</span>${nav(1, 'Próximo ano')}</div>
        <div class="cal-month-list">${MONTHS.map((t, k) => { const ym = `${y}-${String(k + 1).padStart(2, '0')}`;
          return html`<button type="button" class="cal-m${ym === on ? ' on' : ''}${ym === hj ? ' hoje' : ''}" data-a="cat-mes" data-v="${ym}" aria-pressed="${ym === on}" aria-label="${LONG_MONTHS[k]} de ${y}">${t}</button>`; })}</div></div>` };
  });
}
// a soma (v) e a conta (n) de uma lista de lançamentos por categoria (k: o id, ou '-' sem), sem os ajustes de saldo
function byCategory(itemList, kind) {
  const m = new Map();
  for (const l of itemList) {
    if (l.ajuste || l.tipo !== kind) continue;
    const k = l.categoria || '-', g = m.get(k) || { k, v: 0, n: 0 };
    g.v += +l.valor || 0; g.n++;
    m.set(k, g);
  }
  return m;
}
/* O Limite por mês de uma categoria de gasto (0: sem). No mês, a linha dela diz «de R$ 800» e a barra é a do limite, vermelha ao passar; a partir de
   90%, uma linha nos Avisos do Agora. As contas são as do calc.limites_do_mes */
// Com quantos % do Limite por mês o Agora avisa (o limit_warns do cash_box.py)
export const LIMIT_WARNS = 90;
export const limitWarns = c => +c.limite_avisa >= 1 && +c.limite_avisa <= 100 ? Math.floor(+c.limite_avisa) : LIMIT_WARNS;
export const catLimit = c => (c && c.tipo !== 'receita' && +c.limite > 0 ? round2(c.limite) : 0);
export function monthLimits() {
  const cs = S.d.categorias.filter(catLimit);
  if (!cs.length) return [];
  const g = byCategory(periodEntries(compToday()), 'despesa');
  return cs.map(c => ({ c, lim: catLimit(c), v: round2(g.has(c.id) ? g.get(c.id).v : 0) })).filter(x => x.v >= x.lim * limitWarns(x.c) / 100)
    .sort((x, y) => y.v / y.lim - x.v / x.lim || x.c.nome.localeCompare(y.c.nome, 'pt-BR'));
}
function cashKindCategories(ym, kind, pre = 'cx-', until = ym) {
  const u = S.ui, expense = kind === 'despesa';
  const id = expense ? 'por-categoria' : 'por-recebimento', title = expense ? 'Gastos por categoria' : 'Recebimentos por categoria';
  const group = itemList => byCategory(itemList, kind);
  // De um mês (ym) até outro (ate); com vários, a soma deles e quanto dá por mês, sem a média dos 3 meses antes
  const months = [];
  for (let m = ym; m <= until; m = addYm(m, 1)) months.push(m);
  const monthL = m => LONG_MONTHS[+m.slice(5) - 1], one = months.length === 1;
  const when = one ? `em ${monthL(ym)}` : ym.slice(0, 4) === until.slice(0, 4) ? `de ${monthL(ym)} a ${monthL(until)}` : `de ${monthName(ym, true)} a ${monthName(until, true)}`;
  const current = group(months.flatMap(m => periodEntries(m)));
  const ant = one ? [1, 2, 3].map(k => group(periodEntries(addYm(ym, -k)))) : [];
  let gs = [...current.values()].sort((a, b) => b.v - a.v);
  const total = gs.reduce((s, g) => s + g.v, 0);
  if (!gs.length) return cashSec(id, 'chart-column', title, html`<div class="empty-text">Nenhum ${expense ? 'gasto' : 'recebimento'} ${when}.</div>`, '', false, pre);
  // Num mês só, a que tem limite mostra quanto dele já foi, e nunca vai para as Outras
  const lim = g => one && expense ? catLimit(catOf(g.k)) : 0;
  const rest = gs.length > 8 ? gs.slice(7).filter(g => !lim(g)) : [];
  if (rest.length > 1) {
    gs = gs.filter(g => !rest.includes(g)).concat([{ k: '_outras', v: rest.reduce((s, g) => s + g.v, 0), n: rest.reduce((s, g) => s + g.n, 0), outras: rest.length }]);
  }
  const key = g => `${kind}:${g.k}`, sel = gs.find(g => key(g) === u.cxSel);
  const name = g => g.k === '_outras' ? `Outras (${g.outras})` : g.k === '-' ? 'Sem categoria' : (catOf(g.k)?.nome || 'Sem categoria');
  const color = g => g.k === '_outras' || g.k === '-' ? 'var(--c0)' : (colorOk(catOf(g.k)?.cor) || 'var(--c0)');
  return cashSec(id, 'chart-column', title, html`<div class="chart-card">
    <div class="stat-duo in-chart"><div><span>${expense ? 'Gastos' : 'Recebimentos'} ${when}</span><b>${brl(total, 0)}</b></div>
      ${one ? html`<div><span>Média dos 3 meses antes</span><b>${brl(ant.reduce((s, m) => s + [...m.values()].reduce((a, g) => a + g.v, 0), 0) / 3, 0)}</b></div>`
        : html`<div><span>Por mês</span><b>${brl(total / months.length, 0)}</b></div>`}</div>
    <div class="stack-cap">${sel ? html`<b>${name(sel)}</b> · ${brl(sel.v, 0)} · ${pct1(sel.v / total * 100)}%` : ''}</div>
    <div class="stack" role="img" aria-label="Divisão por categoria">${gs.map(g => html`<i data-a="cx-sel" data-t="${kind}" data-v="${g.k}" style="--c:${color(g)};flex:${g.v / total} 1 0"></i>`)}</div>
    <div class="comps">${gs.map(g => {
      const media = g.k === '_outras' || !one ? null : ant.reduce((s, m) => s + (m.get(g.k)?.v || 0), 0) / 3;
      const diff = media ? (g.v - media) / media * 100 : null, l = lim(g), more = l ? round2(g.v - l) : 0;
      const foot = l ? html`de ${brl(l, 0)}${more > 0 ? html` · <b>${brl(more, more < 1 ? 2 : 0)} acima</b>` : ''}`
        : `${pct1(g.v / total * 100)}%${diff != null && Math.abs(diff) >= 10 ? ` · ${diff > 0 ? '▲' : '▼'} ${pct(Math.round(Math.abs(diff)))}%` : ''}`;
      return html`<div class="composition${u.cxSel === key(g) ? ' on' : ''}${more > 0 ? ' over' : ''}" data-a="cx-sel" data-t="${kind}" data-v="${g.k}" style="--c:${color(g)}">
        <span class="sq"></span><div class="nm"><b>${name(g)}</b><span class="sub">${plural(g.n, 'lançamento', 'lançamentos')}${media ? ` · média ${brl(media, 0)}` : !one ? ` · ${brl(g.v / months.length, 0)} por mês` : ''}</span></div>
        <div class="vl">${brl(g.v, 0)}<small>${foot}</small></div>
        <div class="meter-bar"><i style="width:${Math.min(100, g.v / (l || gs[0].v) * 100).toFixed(1)}%"></i></div></div>`;
    })}</div></div>
    ${expense ? html`<p class="note-text">Pela data da compra.</p>` : ''}`, '', false, pre);
}

export function categoriesCard() {
  const group = kind => chunks(S.d.categorias.filter(c => c.tipo === kind).map(c =>
    html`<button class="chip" data-a="categoria" data-id="${c.id}" style="--c:${colorOk(c.cor) || '#B5B9C2'}"><span class="boleto"></span>${c.nome}</button>`));
  // A tela Categorias, os gastos e os recebimentos em cartões separados (como os Fixos); a Nova categoria só sem nenhuma
  const card = (id, kind, iconMarkup, title, lead) => {
    const n = S.d.categorias.filter(c => c.tipo === kind).length;
    return html`<section class="card" id="${id}">${moreHeader(iconMarkup, title, n ? String(n) : '')}${lead ? moreLead(lead) : ''}
      ${n ? html`<div class="chips" style="margin:0">${group(kind)}</div>` : html`<button class="btn new-button is-wide" data-a="categoria-nova" data-v="${kind}">${ic('plus')}Nova categoria</button>`}</section>`;
  };
  return chunks([card('categorias', 'despesa', 'trendDown', 'Gastos', 'Toque numa categoria para mudar o nome ou a cor.'), card('categorias-rec', 'receita', 'trend', 'Recebimentos', '')]);
}
// só os que ainda vão acontecer (um fixo parado some da lista; o que ele já lançou continua no caixa)
export const activeRecurrings = () => S.d.recorrencias.filter(r => stillValid(r, ymToday()));
export function recurringCard() {
  const actives = activeRecurrings();
  // os que acabaram (o último mês já passou): no fim, recolhidos
  const ended = S.d.recorrencias.filter(r => !actives.includes(r) && r.fim).sort((a, b) => String(b.fim).localeCompare(String(a.fim)));
  if (!actives.length && !ended.length) return '';
  // No de tantos em tantos meses, a próxima vez (o mês dela não se lê no «a cada 3 meses»)
  const when = r => (recurringMonths(r) === 12 ? `Todo ano, ${r.dia} de ${LONG_MONTHS[+String(r.inicio).slice(5) - 1]}` : recurringMonths(r) === 1 ? `Todo dia\u00a0${r.dia}`
    : `${capitalize(everyTxt(recurringMonths(r)))}, ${nextTime(r) ? 'próxima em ' + longDayText(nextTime(r)) : `dia\u00a0${r.dia}`}`) + fdsTxt(r) + (r.fim ? ` · até ${monthName(r.fim, true)}` : '');
  // O fixo da Conta de luz vale o que o lançamento do mês diz (a projeção pelo consumo, a mesma do Caixa), não o valor padrão
  const electricityMonth = r => monthElectricity(r.id), hourMonth = r => recurringHours(r.id);
  const recurringValue = r => { const m = recurringMonths(r) === 1 && (electricityMonth(r) || hourMonth(r)); return m ? +m.valor || 0 : +r.valor || 0; };
  const row = r => html`<button class="bank-row" data-a="fixo" data-id="${r.id}"><span class="home" style="--c:${catColor(r)}">${(r.descricao || '?').slice(0, 1).toUpperCase()}</span>
    <div class="op-t"><b>${r.descricao}</b><span>${merge([when(r), r.conta && accountName(accountOf(r.conta)), r.conta && r.cartao && 'cartão', nBenefits('fixo:' + r.id) && plural(nBenefits('fixo:' + r.id), 'benefício', 'benefícios')])}</span></div>
    <span class="op-n ${r.tipo === 'receita' ? 'incoming' : 'outgoing'}">${brl(recurringValue(r), 0)}<small>${recurringMonths(r) > 1 ? (recurringMonths(r) === 12 ? 'por ano' : 'por vez') : electricityMonth(r) ? (electricityMonth(r).pago ? 'este mês' : 'projeção') : hourMonth(r) ? (hourMonth(r).pago ? 'este mês' : 'pelas horas') : hasDiscounts(r) || (isRec(r) && recurringLinked(r).length) ? 'líquido ' + brl(recurringNet(r), 0) : 'padrão'}</small></span>${ic('chev', 'chev')}</button>`;
  const monthlyItems = actives.filter(r => recurringMonths(r) === 1), yearly = actives.filter(r => recurringMonths(r) === 12), otherItems = actives.filter(r => ![1, 12].includes(recurringMonths(r)));
  const rec = monthlyItems.filter(r => r.tipo === 'receita'), des = monthlyItems.filter(r => r.tipo !== 'receita');
  const total = l => l.reduce((s, r) => s + recurringValue(r), 0);
  // Um cartão para cada; os de uma vez por ano no cartão deles, e os encerrados no fim do último, recolhidos
  const cardList = [];
  if (rec.length) cardList.push(['fixos-rec', 'trend', 'Recebimentos', brl(total(rec), 0) + ' por mês', rec]);
  if (des.length) cardList.push(['fixos', 'trendDown', 'Gastos', brl(total(des), 0) + ' por mês', des]);
  if (otherItems.length) cardList.push(['fixos-outros', 'repeat', 'De tempos em tempos', '', otherItems]);  // A cada 3 meses, a cada 2 anos
  if (yearly.length) cardList.push(['fixos-ano', 'calendar', 'Uma vez por ano', '', yearly]);
  if (!cardList.length) cardList.push(['fixos', 'repeat', 'Fixos', '', []]);
  return chunks(cardList.map(([id, i, t, meta, l], k) => html`<section class="card" id="${id}">${moreHeader(i, t, meta)}
    ${l.map(row)}
    ${k === cardList.length - 1 ? collapsed('fixos-encerrados', 'Encerrados', ended.length, chunks(ended.map(row))) : ''}</section>`));
}
