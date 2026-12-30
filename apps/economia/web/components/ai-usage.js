/* O cartão do Uso da IA. */
import { $, TZ, arr } from "../core/boot.js";
import { MODE, state } from "../core/state.js";
import { brDate, todaySP, total } from "../helpers/format.js";
import { renderAI } from "../screens/ai-settings.js";
import { IA_CENTRAL, usageBars, usageCost, weekday, usageDay, usageLegend, aiNotes, usageNoteList, boardsUsage, lastUsage, usdRequest, chosenUsage, todayUsage, usageSeconds } from "../shared/ai-usage.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, chunks, renderAfter } from "../shared/lit.js";

// IA do Home Assistant
export var AIS = null, IA_ST = {busca:null, fotos:null};

// ----- uso da IA -----
export var USAGE = null, dayUsage = null;
export function setUSAGE(v) { return (USAGE = v); }
// Cada tipo do tipo_uso do servidor com o nome do que é e de onde vem; o sites e o nota eram contados como busca: os mesmos nomes do AI_TASKS do
// servidor, que vão como task_name para o CorrerIA
var USAGE_TYPE = {busca:'Pesquisar preços da lista na internet', itens:'Pesquisar de novo os itens sem preço', encarte:'Ler os encartes das lojas', fotos:'Ler a lista de uma foto ou mensagem', fala:'Ler a lista de compras falada', voz:'Passar a fala para texto', cupons:'Ler os cupons de desconto de um print', nota:'Ler a nota ou o cupom fiscal da compra', conversa:'Conversa por chat', avaliar:'Avaliar um produto pelas avaliações', preco_bom:'Conferir se o preço está bom', sentido:'Reconhecer o mesmo produto nas lojas e ofertas', clube:'Achar os benefícios do clube de uma loja', sites:'Achar o site de cada loja', teste:'Testar a IA'};
var USAGE_RES_PT = {ok:'', cota:'recusado pelo limite', formato:'resposta que não deu para ler', erro:'erro'};  // O do CorrerIA
function sampleUsage(){
  var h = todaySP(), days = [3, 0, 9, 4, 0, 14, 6].map(function(n, i){ return {dia:total(h, i - 6), chamadas:n, erros:i === 5 ? 1 : 0, cota:i === 5 ? 1 : 0}; });
  var last = [['fotos', 'ai_task.google_ai_task', 'ok', 6.2, 1800, 2], ['busca', 'conversation.google_generative_ai', 'ok', 41.5, 5200, 0], ['itens', 'conversation.google_generative_ai', 'ok', 23.1, 2600, 0], ['busca', 'conversation.google_generative_ai', 'ok', 38.0, 4900, 0]];
  return {hoje:{chamadas:6, erros:0, cota:0, tokens:21000, imagens:2, tipos:{busca:3, itens:1, encarte:1, fotos:1}, ias:{'conversation.google_generative_ai':4, 'ai_task.google_ai_task':2}},
    semana:{chamadas:36, erros:1, cota:1, tokens:118000, imagens:7, tipos:{busca:20, itens:6, encarte:5, fotos:3, teste:2}, ias:{'conversation.google_generative_ai':28, 'ai_task.google_ai_task':8}},
    mes:{chamadas:92, erros:2, cota:1, tokens:301000, imagens:15, tipos:{}, ias:{}}, dias:days, sensor:'sensor.economia_ia_hoje',
    ultimas:last.map(function(x, i){ return {quando:new Date(Date.now() - (i * 7 + 3) * 60000).toISOString(), tipo:x[0], ia:x[1], resultado:x[2], segundos:x[3], tokens:x[4], imagens:x[5]}; })};
}
var fmtTime = new Intl.DateTimeFormat('pt-BR', {timeZone:TZ, hour:'2-digit', minute:'2-digit'});
export var fmtDaySP = new Intl.DateTimeFormat('en-CA', {timeZone:TZ, year:'numeric', month:'2-digit', day:'2-digit'});
export function shortWhen(iso){ var d = new Date(iso), day = fmtDaySP.format(d); return (day === todaySP() ? 'hoje' : brDate(day)) + ' ' + fmtTime.format(d); }
function thousandTokens(n){ n = Number(n) || 0; return n >= 1e6 ? (n / 1e6).toFixed(1).replace('.', ',') + ' mi' : n >= 1000 ? Math.round(n / 1000) + ' mil' : String(Math.round(n)); }
// «Gemini pelo CorrerIA» também é o do Comparar pelo sentido e do Esse preço está bom? pelo CorrerIA
function isCentral(id){ return !!IA_CENTRAL[id] || /pelo CorrerIA$/.test(String(id || '')); }
export function hubLeft(id){ return 'O ' + IA_CENTRAL[id] + ' não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA.'; }
export function aiName(id){
  if (IA_CENTRAL[id]) return IA_CENTRAL[id];
  var t = (AIS && arr(AIS.tarefas).concat(arr(AIS.agentes))) || [], x = t.filter(function(y){ return y.id === id; })[0];
  return x ? x.nome : String(id || '').replace(/^[a-z_]+\./, '').replace(/_/g, ' ');
}
var IC_USAGE = html`<svg class="t-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.WALLET)}</svg>`;
export var USAGE_APP = {grade:'usage-tiles', quadro:'usage-tile', rotulo:'k', nota:'usage-remark', lista:'usage-cost num', mil:thousandTokens, toque:function(d){ return {'data-dia':d}; },
  dia:function(d){ return weekday(d) + ', ' + brDate(d); }, ic:function(){ return IC_USAGE; }};
export function loadsUsage(){
  if (MODE !== 'addon'){ USAGE = sampleUsage(); renderUsage(); return; }
  fetch('api/uso-ia', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){ USAGE = j; renderUsage(); }).catch(function(){});
}
export function renderUsage(){
  var u = USAGE; if (!u || !u.hoje) return;
  u = Object.assign({}, u, {dias:arr(u.dias)}); dayUsage = chosenUsage(u, dayUsage);
  draw(boardsUsage(u), $('usage-tiles'));
  draw(usageBars(u, dayUsage), $('usage-chart'));
  renderAfter(usageLegend(u), $('usage-chart'));
  // Só do outro dia escolhido: os números de hoje já estão no quadrinho
  $('usage-cap').hidden = dayUsage === todayUsage(u);
  draw(dayUsage === todayUsage(u) ? '' : usageDay(u, dayUsage), $('usage-cap'));
  var cost = monthCost(u);
  draw(cost, $('usage-cost-panel')); $('usage-cost-panel').hidden = !cost;
  var last = arr(u.ultimas);
  draw(chunks(last.map(function(c){
    return lastUsage({nome:USAGE_TYPE[c.tipo] || c.tipo, ia:aiName(c.ia), erro:USAGE_RES_PT[c.resultado], detalhes:[usageSeconds(c.segundos), '≈ ' + thousandTokens(c.tokens) + ' tokens',
      c.imagens && c.imagens + (c.imagens > 1 ? ' imagens' : ' imagem'), c.custo_usd > 0 && usdRequest(c.custo_usd), shortWhen(c.quando)]});
  })) || html`<li>Nenhum pedido.</li>`, $('usage-last'));
  var sumLast = document.querySelector('.usage-last:not(.usage-where) summary');
  // No computador, os Últimos pedidos (a coluna da direita) abertos de início; depois, como a pessoa deixou
  if (sumLast && !sumLast.parentNode.getAttribute('data-ini')) { sumLast.parentNode.setAttribute('data-ini', '1'); if (window.matchMedia && matchMedia('(min-width: 1000px)').matches) sumLast.parentNode.open = true; }
  if (sumLast) sumLast.lastChild.textContent = 'Últimos pedidos' + (last.length ? ' (' + last.length + ')' : '');
  // a IA de cada uso, como o ia_escolhida do servidor (a de fotos e a de pesquisar em branco são a de conversar)
  var conv = state.ia.conversa || '', la = (AIS && arr(AIS.tarefas).concat(arr(AIS.agentes))) || [];
  var notesList = aiNotes({emUso:[conv, state.ia.fotos || conv, state.ia.busca || conv], usadas:Object.keys((u.mes && u.mes.ias) || {}).concat(Object.keys(u.semana.ias || {})),
    entidades:la, daCentral:isCentral, pelaPadrao:false});
  draw(usageNoteList(notesList), $('usage-prov-notes'));
  $('usage-prov').hidden = !notesList.length;
}
function monthCost(u){
  var v = [u.hoje, u.semana, u.mes].map(function(t){ return Number((t && t.custo_usd) || 0); });
  if (!v.some(function(n){ return n > 0; })) return '';
  var ct = (u.mes && u.mes.custo_tipos) || {};
  return usageCost(v, Object.keys(ct).filter(function(k){ return ct[k] && Number(ct[k].usd) > 0; })
    .map(function(k){ return {nome:'EconomIA: ' + (USAGE_TYPE[k] || k), usd:Number(ct[k].usd), tokens:ct[k].tokens}; }).sort(function(a, b){ return b.usd - a.usd; }));
}
$('usage-chart').addEventListener('click', function(e){ var b = e.target.closest('button[data-dia]'); if (b){ dayUsage = b.dataset.dia; renderUsage(); } });
export function loadsAIs(){
  if (MODE !== 'addon'){
    AIS = {tarefas:[{id:'ai_task.google_ai_task', nome:'Google AI Task', anexos:true}], agentes:[{id:'conversation.google_generative_ai', nome:'Google Generative AI'}]};
    renderAI(); return;
  }
  fetch('api/ias', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){ AIS = j; renderAI(); })
    .catch(function(){ AIS = {tarefas:[], agentes:[], falhou:true}; renderAI(); });
}
