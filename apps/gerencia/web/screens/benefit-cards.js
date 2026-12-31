/* Os benefícios por cartão e por conta, e os achados. */
import { whenToReturn } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { foldLabel, iaOn, moreHeader, moreLead } from "../components/search.js";
import { TOP_SHEET, renderSheet } from "../components/sheet.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { accountOf, accounts } from "../helpers/cash-math.js";
import { NF0, brl, outsideBrl, plural, store } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { attrs, desenhoSvg, html, live, chunks } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { shortBrl, outsideShortBrl, collapsed } from "./bank-form.js";
import { benRecurrings, sourceName } from "./benefit-form.js";
import { BLER, openReadBenefits, blerResponse } from "./benefits-reader.js";
import { roundButton, benBox, isMiles, benefitRow, milesOf, onCards, cardNames, milesName, benefitSource, goalProgress, noBenefit } from "./benefits.js";

// os benefícios por origem (o fixo, a conta), com o aviso quando o fixo acabou ou a conta saiu
export function byBenefitSource(itemList) {
  const groups = new Map();
  for (const b of itemList) { const k = b.origem || ''; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(b); }
  return chunks([...groups.values()].map(g => {
    const o = benefitSource(g[0]);
    return html`<div class="benefit-group fold-c" data-fold="ben-g:${g[0].origem || ''}"><div class="benefit-group-header">${ic(o.tipo === 'fixo' ? 'repeat' : o.tipo === 'conta' ? 'card' : 'gift', 'ic-s')}<b>${o.nome || 'Sem origem'}</b>
      ${!o.ativa ? html`<em class="benefit-ended">${o.tipo === 'fixo' ? 'o fixo acabou' : 'a conta saiu'}</em>` : ''}<span class="fl-val">${g.length}</span></div>${benBox(chunks(g.map(benefitRow)))}</div>`;
  }));
}
/* Um grupo por cartão de crédito, com os benefícios dele e o Identificar (o mesmo do Editar banco, só com a IA); o Novo benefício já com a conta do
   cartão; o Procurar de todos (batchBlock); os encerrados no fim. A 1.158.0 punha aqui todas as contas, com e sem cartão. */
const benCardAccounts = () => accounts().filter(c => c.cartao);
export const isFromCard = b => { const o = String(b.origem || ''); return o.startsWith('conta:') && !!(accountOf(o.slice(6)) || {}).cartao; };
// Só os cartões com benefício valendo; os outros, pelo Todos e Os que faltam ou pelo Adicionar
export function benCardsCard(ended) {
  const cs = benCardAccounts(), L = S.d.beneficios.filter(b => !isMiles(b) && isFromCard(b));
  if (!cs.length) return '';
  const isValid = L.filter(b => !ended(b)), outside = L.filter(ended);
  const withAsset = cs.filter(c => isValid.some(b => b.origem === 'conta:' + c.id));
  const groups = chunks(withAsset.map(c => {
    const o = 'conta:' + c.id, l = isValid.filter(b => b.origem === o);
    const id = iaOn() ? html`<div class="benefit-id-footer"><button class="btn small out benefit-id" data-a="ben-identificar" data-v="${o}">${ic('ia', 'ic-s')}Identificar</button></div>` : '';
    return html`<div class="benefit-group fold-c" data-fold="ben-g:${o}"><div class="benefit-group-header">${ic('card', 'ic-s')}<b>${benefitSource({ origem: o }).nome}</b><span class="fl-val">${l.length}</span></div>${benBox(chunks([l.map(benefitRow), id]))}</div>`;
  }));
  return html`<section class="card" id="ben-cartoes">${moreHeader('card', 'Benefícios de Cartões', '', withAsset.length ? foldLabel('#ben-cartoes > .benefit-group > .benefit-group-header', '#ben-cartoes') : '')}${moreLead('O que cada cartão de crédito dá: salas VIP, seguros, milhas e créditos. Toque no ✓ para descontar.')}
    ${groups || noBenefit(outside)}${batchBlock('cartoes')}${collapsed('ben-cartoes-encerrados', 'Encerrados', outside.length, byBenefitSource(outside))}</section>`;
}
// as origens de cada grupo do Procurar de todos, como o origens_lote do servidor: cartoes, as contas com cartão; gerais, as
// contas sem cartão e os fixos de gasto
export function batchSources(group) {
  // Metas, o Para ganhar mais, todas as contas e os fixos
  const cs = accounts().filter(c => group === 'metas' || !!c.cartao === (group === 'cartoes')).map(c => ['conta:' + c.id, sourceName('conta:' + c.id)]);
  return group === 'cartoes' ? cs : cs.concat(benRecurrings(''));
}
// o Procurar de todos: o estado vem do servidor (o lote de agora e o que ele achou para conferir); enquanto anda, de 1,5 em 1,5 s
let BATCH_T = 0;
export function requestBenefitBatch(force) {
  if (!iaOn() || (S.loteBen && !force)) return;
  S.loteBen = S.loteBen || { lote: null, achados: {} };
  askBatch();
}
// A pergunta que se perde no caminho é feita de novo: antes, o cartão ficava em «Procurando…», com os botões desligados, até recarregar o app
function askBatch() {
  clearTimeout(BATCH_T);
  api.benefitsBatch().then(batchArrived).catch(e => {
    if (e.semRede) whenToReturn('lote-ben', askBatch);
    else if ((S.loteBen.lote || {}).andando) BATCH_T = setTimeout(askBatch, 5000);
  });
}
export function batchArrived(r) {
  const wasAdvancing = !!(S.loteBen && S.loteBen.lote && S.loteBen.lote.andando);
  S.loteBen = r && typeof r === 'object' ? r : { lote: null, achados: {} };
  const l = S.loteBen.lote;
  clearTimeout(BATCH_T);
  if (l && l.andando) BATCH_T = setTimeout(askBatch, 1500);
  else if (wasAdvancing && l) toast(l.erro || (l.achou ? (l.achou === 1 ? 'Pronto: 1 para conferir' : `Pronto: ${l.achou} para conferir`) : 'A IA não achou benefícios.'));
  if (S.ui.tab === 'mais' && S.ui.maisTela === 'beneficios' && !TOP_SHEET) render();
}
export function startBatch(body) {
  api.benefitsBatchStart(body).then(batchArrived).catch(e => toast(e.message));
}
// o bloco do Procurar de todos: o que a IA achou para conferir, o Todos e o Os que faltam e o andamento com o Parar: o Para conferir em cima; os
// dois botões das Pesquisas da IA do InventarIA (o batchHtml), com o nome Vários de uma vez nos dois cartões; o Escolher quais e a janela dele saíram
export function batchBlock(group) {
  if (!iaOn() || !batchSources(group).length) return '';
  const l = (S.loteBen || {}).lote, advances = !!(l && l.andando), here = advances && (l.grupo === group || l.grupo === 'todos');
  const job = here ? html`<div class="benefit-batch-job" aria-live="polite"><p><span class="turnover mini"></span><span>${l.atual ? `Procurando ${l.atual}…` : 'Começando…'} ${l.feitos} de ${l.total}</span></p>
      <span class="benefit-bar" role="progressbar" aria-label="Andamento" aria-valuemin="0" aria-valuemax="${l.total}" aria-valuenow="${l.feitos}"><i style="width:${(l.total ? l.feitos / l.total * 100 : 0).toFixed(1)}%"></i></span>
      <button class="btn out" data-a="lote-parar">${ic('x')}Parar</button></div>` : '';
  // Sem a ajuda do «A IA procura… um por um» e o link do Procurar sozinho (fica em Mais › Opções)
  return html`${findsHtml(group)}<div class="benefit-batch" data-grupo="${group}"><div class="lbl">${ic('ia', 'ic-s')}Vários de uma vez</div>
    <div class="btns-2"><button class="btn out" data-a="lote-todos" data-v="${group}" ?disabled=${advances}>${ic('list-checks')}Todos</button><button class="btn out" data-a="lote-faltam" data-v="${group}" ?disabled=${advances}>${ic('ia')}Os que faltam</button></div>
    ${job}</div>`;
}
// o que o Procurar de todos achou e ainda não foi conferido: o toque no nome abre a conferência (a mesma do Identificar)
function findsHtml(group) {
  // No Para ganhar mais, só os que acharam oportunidade ou o próximo nível
  const a = (S.loteBen || {}).achados || {}, ok = new Set(batchSources(group).map(([o]) => o));
  const ks = Object.keys(a).filter(o => ok.has(o) && (group !== 'metas' || (a[o].oportunidades || []).length || a[o].proximo));
  if (!ks.length) return '';
  const rows = chunks(ks.map(o => {
    const r = a[o], nb = (r.beneficios || []).length, nm = (r.oportunidades || []).length;
    const sub = [nb ? plural(nb, 'benefício', 'benefícios') : '', nm ? plural(nm, 'oportunidade', 'oportunidades') : '', r.proximo ? 'o próximo nível' : ''].filter(Boolean).join(' e ');
    return html`<div class="benefit-row finding-row"><button class="benefit-t" data-a="achado-ver" data-v="${o}"><b>${sourceName(o) || r.nome || 'Sem nome'}</b><span>${'Achou ' + (sub || 'nada')}</span></button>
      ${roundButton('achado-tirar', 'x', 'Descartar', { 'data-v': o })}</div>`;
  }));
  // A faixa de alerta retrátil, aberta de início (o que a IA achou fica à vista), com a contagem na pílula; o aparelho lembra
  return html`<details class="notice-detail benefit-findings" ?open=${live(!!(store.get('achados-aberto', true)))}><summary>${ic('alert', 'ic-s')}<span class="notice-t">Para conferir</span><span class="notice-n">${ks.length}</span><svg class="av-ch" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_DOWN)}</svg></summary>
    <div class="notice-body">${benBox(rows)}</div></details>`;
}
export function checkFind(o) {
  const r = ((S.loteBen || {}).achados || {})[o];
  if (!r) return;
  openReadBenefits(o, false, '', true);
  BLER.achado = o;
  blerResponse(BLER, r);
  renderSheet();
}
export function removeFound(o) {
  api.benefitsRemoveFind(o).then(r => { batchArrived(r); toast('Descartado'); }).catch(e => toast(e.message));
}
// Oportunidades: as cadastradas (ou achadas pela IA na leitura) e o próximo nível de cada conta; as que faltam, da mais
// perto para a mais longe; depois as sem como saber e as que já dão
export const MSG_NO_GOAL = { origem: 'Diga de onde vem', cartao: 'A conta não tem esse cartão', faturas: 'Sem gastos nos últimos 3 meses' };
function condGoal(m, p) {
  if (m.tipo === 'investido') return `com ${outsideShortBrl(p.pede)} investidos${(Array.isArray(m.cartoes) && m.cartoes.length) ? ' · ' + cardNames(m.cartoes) : ''}`;
  if (m.tipo === 'gasto') return `gastando ${outsideShortBrl(p.pede)} por mês ${onCards(m.cartoes)}`;
  if (m.tipo === 'milhas') { const b = S.d.beneficios.find(x => x.id === m.milhas), u = b && milesOf(b).proximo; return `com ${NF0.format(p.pede)} ${u ? u.unidade : 'milhas'} qualificáveis`; }
  return `${m.plano ? m.plano + ' ' : ''}por ${outsideBrl(p.pede)} por mês`;
}
export function goalRow(m) {
  const p = goalProgress(m), o = benefitSource(m), mb = m.tipo === 'milhas' ? S.d.beneficios.find(x => x.id === m.milhas) : null;
  const sub = [mb ? milesName(mb) : o.nome || 'Sem origem', condGoal(m, p)].join(' · ');
  const bar = p.tem != null && m.tipo !== 'plano' ? html`<span class="benefit-bar" aria-hidden="true"><i style="width:${p.pct}%"></i></span>` : '';
  const unit = mb ? (milesOf(mb).proximo || {}).unidade || 'milhas' : '';
  const howMuch = m.tipo === 'gasto' ? 'média ' + shortBrl(p.tem || 0) : mb ? `tem ${NF0.format(p.tem || 0)}` : 'tem ' + shortBrl(p.tem || 0);
  if (mb) {  // milhas: faltam 14.500 milhas, tem 12.300; o toque abre o programa
    const v = p.ja ? html`<b class="meta-already">${ic('check', 'ic-s')}Já dá</b><small>${howMuch}</small>` : html`<b>faltam ${NF0.format(p.falta)}</b><small>${unit} · ${howMuch}</small>`;
    return html`<div class="benefit-row meta-row${p.ja ? ' already' : ''}"><button class="benefit-t" data-a="ben-editar" data-id="${mb.id}"><b>${'Nível ' + m.ganha}</b><span>${sub}</span>${bar}</button>
    <div class="benefit-v">${v}</div></div>`;
  }
  const v = p.sem ? html`<small>${MSG_NO_GOAL[p.sem]}</small>`
    : p.ja ? html`<b class="meta-already">${ic('check', 'ic-s')}Já dá</b>${m.tipo !== 'plano' ? html`<small>${howMuch}</small>` : ''}`
    : m.tipo === 'plano' ? html`<b>+${brl(p.falta)}</b><small>por mês</small>` : html`<b>faltam ${shortBrl(p.falta)}</b><small>${howMuch}</small>`;
  const bank = m.nivel ? (accountOf(String(m.origem).slice(6)) || {}).banco : '';
  const action = m.nivel ? { 'data-a': 'banco', 'data-id': bank } : { 'data-a': 'meta-editar', 'data-id': m.id };
  return html`<div class="benefit-row meta-row${p.ja ? ' already' : ''}"><button class="benefit-t" ${attrs(action)}><b>${m.nivel ? 'Nível ' + m.ganha : m.ganha}</b><span>${sub}</span>${bar}</button>
    <div class="benefit-v">${v}</div></div>`;
}
