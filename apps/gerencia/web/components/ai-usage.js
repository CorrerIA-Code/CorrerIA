/* O cartão do Uso da IA. */
import { faltaCartao } from "../api/server.js";
import { S } from "../core/state.js";
import { hoje, iso, plural, store } from "../helpers/format.js";
import { cxSec } from "../screens/cash-flow.js";
import { agruparHtml } from "../screens/cash.js";
import { graficoUsoIA, linhasCustoUso, milTokens, usoLido } from "../shared/ai-usage-by-kind.js";
import { IA_CENTRAL, corpoUso, custoUso, notasIA, usdPedido, usoEscolhido, usoSegundos } from "../shared/ai-usage.js";
import { html } from "../shared/lit.js";
import { ic } from "./date-field.js";
import { iaOn, maisCab, maisLead } from "./search.js";

/* --------- Uso da IA (igual ao do InventarIA): hoje, 7 dias e o mês, gráfico por dia e as últimas chamadas */
// Cada tipo diz o que é
const USO_TIPO = { beneficios: 'Ler benefícios', energia: 'Preço da energia (kWh)', milhas: 'Ler milhas', ofertas: 'Ler ofertas de investimento', promocoes: 'Promoções de assinaturas', caixa: 'Ler lançamentos', invest: 'Ler investimentos', holerite: 'Ler recibo de pagamento', precos: 'Conferir preço de assinatura', fala: 'Falar os lançamentos', voz: 'Passar a fala para texto', ler: 'Ler arquivo com IA', saldos: 'Atualizar investimentos', chat: 'Conversa por chat', whatsapp: 'Conversa no CorrerIA' };
const USO_RES = { ok: '', cota: 'recusado pelo limite', erro: 'erro' };  // «cota» vira «limite»
export function quandoCurto(isoTxt) {
  const dt = new Date(isoTxt);
  if (isNaN(dt)) return '';
  const hm = dt.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  const k = iso(dt), hj = iso(hoje()), on = iso(new Date(hoje().getTime() - 864e5));
  return k === hj ? `hoje ${hm}` : k === on ? `ontem ${hm}` : `${k.slice(8, 10)}/${k.slice(5, 7)} ${hm}`;
}
export function nomeIA(id) {
  if (!id || id === 'padrão do Home Assistant') return 'Padrão do Home Assistant';
  if (IA_CENTRAL[id]) return IA_CENTRAL[id];
  const e = ((S.ia && S.ia.entidades) || []).find(x => x.id === id);
  return e ? e.nome : id === 'ai_task.simulada' ? 'IA simulada (teste)' : id.replace(/^[a-z_]+\./, '').replace(/_/g, ' ');
}
export const USO_APP = { grade: 'uso-tiles', quadro: 'uso-tile', rotulo: 'uk', nota: 'nota uso-nota', mil: milTokens, toque: d => ({ 'data-a': 'uso-dia', 'data-v': d }),
  ic: n => ic({ seta: 'chev', relogio: 'clock', info: 'info', carteira: 'wallet' }[n], 'ic-s') };
const nomeUso = k => `GerencIA: ${USO_TIPO[k] || k}`;
const USO_AGRUPAR = [['linha', 'Tipo e IA', 'list-checks'], ['tipo', 'Tipo', 'layers'], ['ia', 'IA', 'ia']];
// O Agrupar por do custo fica no mesmo lugar da tela ao trocar
export function semPularUso(fazer) {
  const el = () => document.querySelector('#uso-ia .uso-agrupar'), a = el(), y0 = a ? a.getBoundingClientRect().top : null;
  fazer();
  const b = el();
  if (y0 != null && b) { const d = Math.round(b.getBoundingClientRect().top - y0); if (Math.abs(d) >= 2) window.scrollBy(0, d); }
}
function custoDoMes(u) {
  const v = [u.today, u.week, u.month].map(t => (t && t.custo_usd) || 0);
  if (!v.some(n => n > 0)) return '';
  const tipos = Object.entries((u.month && u.month.custo_tipos) || {});
  const guardado = store.get('agrupar', {}).uso, por = USO_AGRUPAR.some(([k]) => k === guardado) ? guardado : 'linha';
  return custoUso(v, linhasCustoUso(tipos, nomeUso, por), {
    meio: tipos.length ? html`<div class="alto-lista uso-agrupar">${agruparHtml('uso', USO_AGRUPAR, por, k => ({ 'data-a': 'uso-por', 'data-v': k }))}</div>` : '' });
}
// a IA de cada uso, como o ia_ent do servidor (a de ler fotos e a de pesquisar, vazias, são a de conversar)
function notasDoUso(u) {
  const aj = S.d.ajustes, conv = aj.ia_entidade || '';
  return notasIA({ emUso: [conv, aj.ia_fotos || conv, aj.ia_pesquisa || conv], usadas: (u.recent || []).map(c => c.entity), entidades: ((S.ia && S.ia.entidades) || []).filter(e => !e.central) });
}
export function cardUsoIA() {
  const u = S.uso;
  let corpo;
  if (!u) corpo = faltaCartao('uso') || html`<div class="status manual">Carregando…</div>`;
  else if (!u.today || !(u.days || []).length) corpo = html`<div class="status manual">Sem dados de uso ainda.</div>`;
  else {
    const lido = usoLido(u);
    S.usoSel = usoEscolhido(lido, S.usoSel);
    corpo = corpoUso(lido, { dia: S.usoSel, aberto: S.usoAberto, custo: custoDoMes(u), notas: { notas: notasDoUso(u), aberta: S.usoOndeAberto },
      ultimos: (u.recent || []).map(c => ({ nome: USO_TIPO[c.kind] || c.kind, ia: nomeIA(c.entity), erro: USO_RES[c.result] ?? c.result, motivo: c.error,
        detalhes: [usoSegundos(c.seconds), `≈ ${milTokens(c.tokens)} tokens`, c.images && plural(c.images, 'anexo', 'anexos'), c.custo_usd > 0 && usdPedido(c.custo_usd), quandoCurto(c.at)] })) });
  }
  return html`<section class="card" id="uso-ia">${maisCab('chart-column', 'Uso da IA')}
    ${maisLead('Quantas vezes o GerencIA usou a IA, dia a dia.')}
    ${corpo}</section>`;
}

// O Uso da IA dos Gráficos. Os números são os do Uso da IA (S.uso, o /api/ia/uso), lidos ao abrir os Gráficos (no render)
const CHART_ICON = { custo: 'wallet', ia: 'ia', tokens: 'chart' };
// o que o cartão mostra, para saber se ele mudou
export const usageChartData = u => (iaOn() && u && u.month && u.month.custo_usd > 0
  ? JSON.stringify([u.month.custo_usd, u.month.custo_tipos, u.month.entities, (u.today || {}).custo_usd, (u.week || {}).custo_usd]) : '');
export function cardUsoIAG(u) {
  const h = iaOn() ? graficoUsoIA(u, nomeUso, (parte, titulo, corpo, cls = '') => html`<div class="iag-b${cls}"><div class="lbl">${ic(CHART_ICON[parte], 'ic-s')}${titulo}</div>${corpo}</div>`) : '';
  return h && cxSec('uso_ia', 'ia', 'Uso da IA', h, '', false, 'g-');
}
