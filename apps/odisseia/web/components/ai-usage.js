/* O cartão do Uso da IA. */
import { render } from "../core/render.js";
import { S, api } from "../core/state.js";
import { MISSING, missingHtml, wasMissing } from "../screens/home.js";
import { IA_CENTRAL, usageBody, usageCost, aiNotes, usdRequest, chosenUsage, usageSeconds } from "../shared/ai-usage.js";
import { html } from "../shared/lit.js";
import { card } from "./header.js";
import { ic } from "./icons.js";
import { aiName } from "./voice.js";

// Cada tipo que o servidor grava (o tipo do ia_chamar) com o nome do que é e de onde vem
const USAGE_TYPE = { conversa: 'Conversa por chat', foto: 'Conversa por chat com foto', pesquisa: 'Conversa por chat e pesquisa na internet', novidades: 'Novidades dos jogos', mensagem: 'Títulos da mensagem colada', foto_titulos: 'Títulos da foto', historico: 'Colunas do histórico importado', voz: 'Passar a fala para texto' };
const USAGE_RES_PT = { ok: '', cota: 'Recusado pelo limite', formato: 'Resposta que não deu para ler', erro: 'Com erro' };  // «cota» vira «limite»
const thousandTokens = n => n >= 1000 ? `${(n / 1000).toFixed(n >= 10000 ? 0 : 1).replace('.', ',')} mil` : String(Math.round(n || 0));
export const USAGE_APP = { grade: 'usage-tiles', quadro: 'usage-tile', rotulo: 'uk', nota: 'note-text usage-remark', dobra: 'usage-last usage-where', mil: thousandTokens, toque: d => ({ 'data-a': 'uso-dia', 'data-v': d }),
  ic: n => ic({ seta: 'chev', relogio: 'clock', info: 'info', carteira: 'wallet' }[n], 'ic-s') };
function monthCost(u) {
  const v = [u.hoje, u.semana, u.mes].map(t => (t && t.custo_usd) || 0);
  if (!v.some(n => n > 0)) return '';
  return usageCost(v, Object.entries((u.mes && u.mes.custo_tipos) || {}).map(([k, t]) => ({ nome: 'OdisseIA: ' + (USAGE_TYPE[k] || k), usd: t.usd, tokens: t.tokens })).sort((a, b) => b.usd - a.usd));
}
// a IA de cada uso (a de ler fotos e a de pesquisar, vazias, são a de conversar; a de pesquisar pelo CorrerIA não pesquisa)
function usageNotes(u) {
  const aj = S.e.ajustes, conv = aj.ia_conversa || '', photo = aj.ia_fotos || conv, research = aj.ia_pesquisa || conv;
  return aiNotes({ emUso: IA_CENTRAL[research] ? [conv, photo] : [conv, photo, research], usadas: (u.ultimas || []).map(c => c.ia), entidades: ((S.ia && S.ia.entidades) || []).filter(e => !e.central) });
}
function loadUsage() {
  S.usoPedido = true;
  MISSING.delete('uso');
  api.get('uso').then(r => { S.uso = r; }).catch(err => wasMissing('uso', err, loadUsage)).finally(render);
}
export function usageCard() {
  if (!S.uso && !S.usoPedido) loadUsage();
  const u = S.uso;
  let body;
  if (!u) body = MISSING.has('uso') ? missingHtml('uso') : html`<p class="status manual">Carregando…</p>`;
  else if (!u.hoje || !(u.dias || []).length || !u.dias.some(x => x.chamadas) && !(u.ultimas || []).length) body = html`<p class="status manual">Sem dados de uso ainda.</p>`;
  else {
    S.usoDia = chosenUsage(u, S.usoDia);
    const at = q => `${q.slice(8, 10)}/${q.slice(5, 7)} ${q.slice(11, 16)}`;
    body = usageBody(u, { dia: S.usoDia, aberto: S.usoAberto, custo: monthCost(u), notas: { notas: usageNotes(u), aberta: S.usoOndeAberto },
      ultimos: (u.ultimas || []).map(c => ({ nome: USAGE_TYPE[c.tipo] || c.tipo, ia: aiName(c.ia), erro: USAGE_RES_PT[c.resultado], motivo: c.erro,
        detalhes: [usageSeconds(c.segundos), `${IA_CENTRAL[c.ia] && c.resultado === 'ok' ? '' : '≈ '}${thousandTokens(c.tokens)} tokens`, c.custo_usd > 0 && usdRequest(c.custo_usd), at(c.quando || '')] })) });
  }
  // O texto de cima diz para que serve; o «≈» dos números já diz que é estimado
  return card('uso-ia', 'chart', 'Uso da IA', html`<p class="lead">Quantas vezes o OdisseIA usou a IA, dia a dia.</p>${body}`);
}
