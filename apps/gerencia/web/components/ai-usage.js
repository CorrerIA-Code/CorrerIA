/* O cartão do Uso da IA. */
import { missingCard } from "../api/server.js";
import { S } from "../core/state.js";
import { today, iso, plural, store } from "../helpers/format.js";
import { cashSec } from "../screens/cash-flow.js";
import { groupByHtml } from "../screens/cash.js";
import { aiUsageChart, usageCostRows, thousandTokens, readUsage } from "../shared/ai-usage-by-kind.js";
import { IA_CENTRAL, usageBody, usageCost, aiNotes, usdRequest, chosenUsage, usageSeconds } from "../shared/ai-usage.js";
import { html } from "../shared/lit.js";
import { ic } from "./date-field.js";
import { iaOn, moreHeader, moreLead } from "./search.js";

/* --------- Uso da IA (igual ao do InventarIA): hoje, 7 dias e o mês, gráfico por dia e as últimas chamadas */
// Cada tipo diz o que é
const USAGE_TYPE = { beneficios: 'Ler benefícios', energia: 'Preço da energia (kWh)', milhas: 'Ler milhas', ofertas: 'Ler ofertas de investimento', promocoes: 'Promoções de assinaturas', caixa: 'Ler lançamentos', invest: 'Ler investimentos', holerite: 'Ler recibo de pagamento', precos: 'Conferir preço de assinatura', fala: 'Falar os lançamentos', voz: 'Passar a fala para texto', ler: 'Ler arquivo com IA', saldos: 'Atualizar investimentos', chat: 'Conversa por chat', whatsapp: 'Conversa no CorrerIA' };
const USAGE_RES_PT = { ok: '', cota: 'recusado pelo limite', erro: 'erro' };  // «cota» vira «limite»
export function shortWhen(isoTxt) {
  const dt = new Date(isoTxt);
  if (isNaN(dt)) return '';
  const hm = dt.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  const k = iso(dt), hj = iso(today()), on = iso(new Date(today().getTime() - 864e5));
  return k === hj ? `hoje ${hm}` : k === on ? `ontem ${hm}` : `${k.slice(8, 10)}/${k.slice(5, 7)} ${hm}`;
}
export function aiName(id) {
  if (!id || id === 'padrão do Home Assistant') return 'Padrão do Home Assistant';
  if (IA_CENTRAL[id]) return IA_CENTRAL[id];
  const e = ((S.ia && S.ia.entidades) || []).find(x => x.id === id);
  return e ? e.nome : id === 'ai_task.simulada' ? 'IA simulada (teste)' : id.replace(/^[a-z_]+\./, '').replace(/_/g, ' ');
}
export const USAGE_APP = { grade: 'usage-tiles', quadro: 'usage-tile', rotulo: 'uk', nota: 'note-text usage-remark', mil: thousandTokens, toque: d => ({ 'data-a': 'uso-dia', 'data-v': d }),
  ic: n => ic({ seta: 'chev', relogio: 'clock', info: 'info', carteira: 'wallet' }[n], 'ic-s') };
const usageName = k => `GerencIA: ${USAGE_TYPE[k] || k}`;
const USAGE_GROUP_BY = [['linha', 'Tipo e IA', 'list-checks'], ['tipo', 'Tipo', 'layers'], ['ia', 'IA', 'ia']];
// O Agrupar por do custo fica no mesmo lugar da tela ao trocar
export function noSkipUsage(make) {
  const el = () => document.querySelector('#uso-ia .usage-grouping'), a = el(), y0 = a ? a.getBoundingClientRect().top : null;
  make();
  const b = el();
  if (y0 != null && b) { const d = Math.round(b.getBoundingClientRect().top - y0); if (Math.abs(d) >= 2) window.scrollBy(0, d); }
}
function monthCost(u) {
  const v = [u.today, u.week, u.month].map(t => (t && t.custo_usd) || 0);
  if (!v.some(n => n > 0)) return '';
  const kinds = Object.entries((u.month && u.month.custo_tipos) || {});
  const kept = store.get('agrupar', {}).uso, by = USAGE_GROUP_BY.some(([k]) => k === kept) ? kept : 'linha';
  return usageCost(v, usageCostRows(kinds, usageName, by), {
    meio: kinds.length ? html`<div class="upper-list usage-grouping">${groupByHtml('uso', USAGE_GROUP_BY, by, k => ({ 'data-a': 'uso-por', 'data-v': k }))}</div>` : '' });
}
// a IA de cada uso, como o ia_ent do servidor (a de ler fotos e a de pesquisar, vazias, são a de conversar)
function usageNotes(u) {
  const aj = S.d.ajustes, conv = aj.ia_entidade || '';
  return aiNotes({ emUso: [conv, aj.ia_fotos || conv, aj.ia_pesquisa || conv], usadas: (u.recent || []).map(c => c.entity), entidades: ((S.ia && S.ia.entidades) || []).filter(e => !e.central) });
}
export function aiUsageCard() {
  const u = S.uso;
  let body;
  if (!u) body = missingCard('uso') || html`<div class="status manual">Carregando…</div>`;
  else if (!u.today || !(u.days || []).length) body = html`<div class="status manual">Sem dados de uso ainda.</div>`;
  else {
    const readData = readUsage(u);
    S.usoSel = chosenUsage(readData, S.usoSel);
    body = usageBody(readData, { dia: S.usoSel, aberto: S.usoAberto, custo: monthCost(u), notas: { notas: usageNotes(u), aberta: S.usoOndeAberto },
      ultimos: (u.recent || []).map(c => ({ nome: USAGE_TYPE[c.kind] || c.kind, ia: aiName(c.entity), erro: USAGE_RES_PT[c.result] ?? c.result, motivo: c.error,
        detalhes: [usageSeconds(c.seconds), `≈ ${thousandTokens(c.tokens)} tokens`, c.images && plural(c.images, 'anexo', 'anexos'), c.custo_usd > 0 && usdRequest(c.custo_usd), shortWhen(c.at)] })) });
  }
  return html`<section class="card" id="uso-ia">${moreHeader('chart-column', 'Uso da IA')}
    ${moreLead('Quantas vezes o GerencIA usou a IA, dia a dia.')}
    ${body}</section>`;
}

// O Uso da IA dos Gráficos. Os números são os do Uso da IA (S.uso, o /api/ia/uso), lidos ao abrir os Gráficos (no render)
const CHART_ICON = { custo: 'wallet', ia: 'ia', tokens: 'chart' };
// o que o cartão mostra, para saber se ele mudou
export const usageChartData = u => (iaOn() && u && u.month && u.month.custo_usd > 0
  ? JSON.stringify([u.month.custo_usd, u.month.custo_tipos, u.month.entities, (u.today || {}).custo_usd, (u.week || {}).custo_usd]) : '');
export function aiUsageCardG(u) {
  const h = iaOn() ? aiUsageChart(u, usageName, (part, title, body, cls = '') => html`<div class="ai-chart-b${cls}"><div class="lbl">${ic(CHART_ICON[part], 'ic-s')}${title}</div>${body}</div>`) : '';
  return h && cashSec('uso_ia', 'ia', 'Uso da IA', h, '', false, 'g-');
}
