/* O cartão do Uso da IA. */
import { $, TZ, arr } from "../core/boot.js";
import { MODO, estado } from "../core/state.js";
import { dataBR, hojeSP, soma } from "../helpers/format.js";
import { pintaIA } from "../screens/ai-settings.js";
import { IA_CENTRAL, barrasUso, custoUso, diaSem, diaUso, legendaUso, notasIA, notasUso, quadrosUso, ultimoUso, usdPedido, usoEscolhido, usoHoje, usoSegundos } from "../shared/ai-usage.js";

// IA do Home Assistant
export var IAS = null, IA_ST = {busca:null, fotos:null};

// ----- uso da IA -----
export var USO = null, usoDia = null;
export function setUSO(v) { return (USO = v); }
// Cada tipo do tipo_uso do servidor com o nome do que é e de onde vem; o sites e o nota eram contados como busca: os mesmos nomes do TAREFAS_IA do
// servidor, que vão como task_name para o CorrerIA
var USO_TIPO = {busca:'Pesquisar preços da lista na internet', itens:'Pesquisar de novo os itens sem preço', encarte:'Ler os encartes das lojas', fotos:'Ler a lista de uma foto ou mensagem', fala:'Ler a lista de compras falada', voz:'Passar a fala para texto', cupons:'Ler os cupons de desconto de um print', nota:'Ler a nota ou o cupom fiscal da compra', conversa:'Conversa por chat', avaliar:'Avaliar um produto pelas avaliações', preco_bom:'Conferir se o preço está bom', sentido:'Reconhecer o mesmo produto nas lojas e ofertas', clube:'Achar os benefícios do clube de uma loja', sites:'Achar o site de cada loja', teste:'Testar a IA'};
var USO_RES = {ok:'', cota:'recusado pelo limite', formato:'resposta que não deu para ler', erro:'erro'};  // O do CorrerIA
function usoExemplo(){
  var h = hojeSP(), dias = [3, 0, 9, 4, 0, 14, 6].map(function(n, i){ return {dia:soma(h, i - 6), chamadas:n, erros:i === 5 ? 1 : 0, cota:i === 5 ? 1 : 0}; });
  var ult = [['fotos', 'ai_task.google_ai_task', 'ok', 6.2, 1800, 2], ['busca', 'conversation.google_generative_ai', 'ok', 41.5, 5200, 0], ['itens', 'conversation.google_generative_ai', 'ok', 23.1, 2600, 0], ['busca', 'conversation.google_generative_ai', 'ok', 38.0, 4900, 0]];
  return {hoje:{chamadas:6, erros:0, cota:0, tokens:21000, imagens:2, tipos:{busca:3, itens:1, encarte:1, fotos:1}, ias:{'conversation.google_generative_ai':4, 'ai_task.google_ai_task':2}},
    semana:{chamadas:36, erros:1, cota:1, tokens:118000, imagens:7, tipos:{busca:20, itens:6, encarte:5, fotos:3, teste:2}, ias:{'conversation.google_generative_ai':28, 'ai_task.google_ai_task':8}},
    mes:{chamadas:92, erros:2, cota:1, tokens:301000, imagens:15, tipos:{}, ias:{}}, dias:dias, sensor:'sensor.economia_ia_hoje',
    ultimas:ult.map(function(x, i){ return {quando:new Date(Date.now() - (i * 7 + 3) * 60000).toISOString(), tipo:x[0], ia:x[1], resultado:x[2], segundos:x[3], tokens:x[4], imagens:x[5]}; })};
}
var fmtHora = new Intl.DateTimeFormat('pt-BR', {timeZone:TZ, hour:'2-digit', minute:'2-digit'});
export var fmtDiaSP = new Intl.DateTimeFormat('en-CA', {timeZone:TZ, year:'numeric', month:'2-digit', day:'2-digit'});
export function quandoCurto(iso){ var d = new Date(iso), dia = fmtDiaSP.format(d); return (dia === hojeSP() ? 'hoje' : dataBR(dia)) + ' ' + fmtHora.format(d); }
function milTokens(n){ n = Number(n) || 0; return n >= 1e6 ? (n / 1e6).toFixed(1).replace('.', ',') + ' mi' : n >= 1000 ? Math.round(n / 1000) + ' mil' : String(Math.round(n)); }
// «Gemini pelo CorrerIA» também é o do Comparar pelo sentido e do Esse preço está bom? pelo CorrerIA
function ehCentral(id){ return !!IA_CENTRAL[id] || /pelo CorrerIA$/.test(String(id || '')); }
export function centralSaiu(id){ return 'O ' + IA_CENTRAL[id] + ' não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os apps no CorrerIA.'; }
export function nomeIA(id){
  if (IA_CENTRAL[id]) return IA_CENTRAL[id];
  var t = (IAS && arr(IAS.tarefas).concat(arr(IAS.agentes))) || [], x = t.filter(function(y){ return y.id === id; })[0];
  return x ? x.nome : String(id || '').replace(/^[a-z_]+\./, '').replace(/_/g, ' ');
}
var IC_USO = '<path d="M19 7V5a2 2 0 0 0-2-2H5a2 2 0 0 0 0 4h14a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h14a1 1 0 0 0 1-1v-4"/>';
export var USO_APP = {grade:'uso-tiles', quadro:'uso-tile', rotulo:'k', nota:'uso-nota', lista:'uso-custo num', mil:milTokens, toque:function(d){ return 'data-dia="' + d + '"'; },
  dia:function(d){ return diaSem(d) + ', ' + dataBR(d); }, ic:function(){ return '<svg class="t-ic" viewBox="0 0 24 24" aria-hidden="true">' + IC_USO + '</svg>'; }};
export function carregaUso(){
  if (MODO !== 'addon'){ USO = usoExemplo(); pintaUso(); return; }
  fetch('api/uso-ia', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){ USO = j; pintaUso(); }).catch(function(){});
}
export function pintaUso(){
  var u = USO; if (!u || !u.hoje) return;
  u = Object.assign({}, u, {dias:arr(u.dias)}); usoDia = usoEscolhido(u, usoDia);
  $('usoTiles').innerHTML = quadrosUso(u);
  $('usoChart').innerHTML = barrasUso(u, usoDia);
  var ch = $('usoChart'); if (ch.nextElementSibling && ch.nextElementSibling.classList.contains('uso-dias')) ch.nextElementSibling.remove();
  ch.insertAdjacentHTML('afterend', legendaUso(u));
  // Só do outro dia escolhido: os números de hoje já estão no quadrinho
  $('usoCap').hidden = usoDia === usoHoje(u);
  $('usoCap').innerHTML = usoDia === usoHoje(u) ? '' : diaUso(u, usoDia);
  var custo = custoDoMes(u);
  $('usoCusto').innerHTML = custo; $('usoCusto').hidden = !custo;
  var ult = arr(u.ultimas);
  $('usoUlt').innerHTML = ult.map(function(c){
    return ultimoUso({nome:USO_TIPO[c.tipo] || c.tipo, ia:nomeIA(c.ia), erro:USO_RES[c.resultado], detalhes:[usoSegundos(c.segundos), '≈ ' + milTokens(c.tokens) + ' tokens',
      c.imagens && c.imagens + (c.imagens > 1 ? ' imagens' : ' imagem'), c.custo_usd > 0 && usdPedido(c.custo_usd), quandoCurto(c.quando)]});
  }).join('') || '<li>Nenhum pedido.</li>';
  var sumUlt = document.querySelector('.uso-ult:not(.uso-onde) summary');
  // No computador, os Últimos pedidos (a coluna da direita) abertos de início; depois, como a pessoa deixou
  if (sumUlt && !sumUlt.parentNode.getAttribute('data-ini')) { sumUlt.parentNode.setAttribute('data-ini', '1'); if (window.matchMedia && matchMedia('(min-width: 1000px)').matches) sumUlt.parentNode.open = true; }
  if (sumUlt) sumUlt.lastChild.textContent = 'Últimos pedidos' + (ult.length ? ' (' + ult.length + ')' : '');
  // a IA de cada uso, como o ia_escolhida do servidor (a de fotos e a de pesquisar em branco são a de conversar)
  var conv = estado.ia.conversa || '', la = (IAS && arr(IAS.tarefas).concat(arr(IAS.agentes))) || [];
  var notas = notasIA({emUso:[conv, estado.ia.fotos || conv, estado.ia.busca || conv], usadas:Object.keys((u.mes && u.mes.ias) || {}).concat(Object.keys(u.semana.ias || {})),
    entidades:la, daCentral:ehCentral, pelaPadrao:false});
  $('usoProvNotas').innerHTML = notasUso(notas);
  $('usoProv').hidden = !notas.length;
}
function custoDoMes(u){
  var v = [u.hoje, u.semana, u.mes].map(function(t){ return Number((t && t.custo_usd) || 0); });
  if (!v.some(function(n){ return n > 0; })) return '';
  var ct = (u.mes && u.mes.custo_tipos) || {};
  return custoUso(v, Object.keys(ct).filter(function(k){ return ct[k] && Number(ct[k].usd) > 0; })
    .map(function(k){ return {nome:'EconomIA: ' + (USO_TIPO[k] || k), usd:Number(ct[k].usd), tokens:ct[k].tokens}; }).sort(function(a, b){ return b.usd - a.usd; }));
}
$('usoChart').addEventListener('click', function(e){ var b = e.target.closest('button[data-dia]'); if (b){ usoDia = b.dataset.dia; pintaUso(); } });
export function carregaIAs(){
  if (MODO !== 'addon'){
    IAS = {tarefas:[{id:'ai_task.google_ai_task', nome:'Google AI Task', anexos:true}], agentes:[{id:'conversation.google_generative_ai', nome:'Google Generative AI'}]};
    pintaIA(); return;
  }
  fetch('api/ias', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){ IAS = j; pintaIA(); })
    .catch(function(){ IAS = {tarefas:[], agentes:[], falhou:true}; pintaIA(); });
}
