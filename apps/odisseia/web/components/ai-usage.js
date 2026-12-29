/* O cartão do Uso da IA. */
import { render } from "../core/render.js";
import { S, api } from "../core/state.js";
import { FALTA, faltaHtml, faltou } from "../screens/home.js";
import { IA_CENTRAL, corpoUso, custoUso, notasIA, usdPedido, usoEscolhido, usoSegundos } from "../shared/ai-usage.js";
import { html } from "../shared/lit.js";
import { card } from "./header.js";
import { ic } from "./icons.js";
import { nomeIA } from "./voice.js";

// Cada tipo que o servidor grava (o tipo do ia_chamar) com o nome do que é e de onde vem
const USO_TIPO = { conversa: 'Conversa por chat', foto: 'Conversa por chat com foto', pesquisa: 'Conversa por chat e pesquisa na internet', novidades: 'Novidades dos jogos', mensagem: 'Títulos da mensagem colada', foto_titulos: 'Títulos da foto', historico: 'Colunas do histórico importado', voz: 'Passar a fala para texto' };
const USO_RES = { ok: '', cota: 'Recusado pelo limite', formato: 'Resposta que não deu para ler', erro: 'Com erro' };  // «cota» vira «limite»
const milTokens = n => n >= 1000 ? `${(n / 1000).toFixed(n >= 10000 ? 0 : 1).replace('.', ',')} mil` : String(Math.round(n || 0));
export const USO_APP = { grade: 'uso-tiles', quadro: 'uso-tile', rotulo: 'uk', nota: 'nota uso-nota', dobra: 'uso-ult uso-onde', mil: milTokens, toque: d => ({ 'data-a': 'uso-dia', 'data-v': d }),
  ic: n => ic({ seta: 'chev', relogio: 'clock', info: 'info', carteira: 'wallet' }[n], 'ic-s') };
function custoDoMes(u) {
  const v = [u.hoje, u.semana, u.mes].map(t => (t && t.custo_usd) || 0);
  if (!v.some(n => n > 0)) return '';
  return custoUso(v, Object.entries((u.mes && u.mes.custo_tipos) || {}).map(([k, t]) => ({ nome: 'OdisseIA: ' + (USO_TIPO[k] || k), usd: t.usd, tokens: t.tokens })).sort((a, b) => b.usd - a.usd));
}
// a IA de cada uso (a de ler fotos e a de pesquisar, vazias, são a de conversar; a de pesquisar pelo CorrerIA não pesquisa)
function notasDoUso(u) {
  const aj = S.e.ajustes, conv = aj.ia_conversa || '', foto = aj.ia_fotos || conv, pesq = aj.ia_pesquisa || conv;
  return notasIA({ emUso: IA_CENTRAL[pesq] ? [conv, foto] : [conv, foto, pesq], usadas: (u.ultimas || []).map(c => c.ia), entidades: ((S.ia && S.ia.entidades) || []).filter(e => !e.central) });
}
function carregarUso() {
  S.usoPedido = true;
  FALTA.delete('uso');
  api.get('uso').then(r => { S.uso = r; }).catch(err => faltou('uso', err, carregarUso)).finally(render);
}
export function cardUso() {
  if (!S.uso && !S.usoPedido) carregarUso();
  const u = S.uso;
  let corpo;
  if (!u) corpo = FALTA.has('uso') ? faltaHtml('uso') : html`<p class="status manual">Carregando…</p>`;
  else if (!u.hoje || !(u.dias || []).length || !u.dias.some(x => x.chamadas) && !(u.ultimas || []).length) corpo = html`<p class="status manual">Sem dados de uso ainda.</p>`;
  else {
    S.usoDia = usoEscolhido(u, S.usoDia);
    const em = q => `${q.slice(8, 10)}/${q.slice(5, 7)} ${q.slice(11, 16)}`;
    corpo = corpoUso(u, { dia: S.usoDia, aberto: S.usoAberto, custo: custoDoMes(u), notas: { notas: notasDoUso(u), aberta: S.usoOndeAberto },
      ultimos: (u.ultimas || []).map(c => ({ nome: USO_TIPO[c.tipo] || c.tipo, ia: nomeIA(c.ia), erro: USO_RES[c.resultado], motivo: c.erro,
        detalhes: [usoSegundos(c.segundos), `${IA_CENTRAL[c.ia] && c.resultado === 'ok' ? '' : '≈ '}${milTokens(c.tokens)} tokens`, c.custo_usd > 0 && usdPedido(c.custo_usd), em(c.quando || '')] })) });
  }
  // O texto de cima diz para que serve; o «≈» dos números já diz que é estimado
  return card('uso-ia', 'chart', 'Uso da IA', html`<p class="lead">Quantas vezes o OdisseIA usou a IA, dia a dia.</p>${corpo}`);
}
