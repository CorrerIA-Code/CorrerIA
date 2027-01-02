/* Configurações › Opções. */
import { renderOnlyAsks } from "./only-asks.js";
import { GAS, readCars } from "../helpers/refuels.js";
import { reloads } from "../api/search.js";
import { errorMsg, toast } from "../api/server.js";
import { loadsAIs, loadsUsage, renderUsage, shortWhen } from "../components/ai-usage.js";
import { DUE_DATES, enableDueDate, renderDueDate, dueDateTxt, presetDays, comma } from "../components/custom-field.js";
import { IC_PICK } from "../components/icons.js";
import { T_IC } from "../components/title-icons.js";
import { renderSide } from "../components/nav.js";
import { $, arr } from "../core/boot.js";
import { save } from "../core/save.js";
import { COMB_KINDS, DROP_PCT, ETHANOL_LIMIT, ETHANOL_RANGE, MODE, READ_LIMITS, state, ethanolLimit } from "../core/state.js";
import { ofHome, noSite } from "../shared/house.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, doMerge, nothing, chunks, travar } from "../shared/lit.js";
import { PALETTE } from "../shared/palette.js";
import { MEM, memoryMissing, renderMemory, setMEM } from "./ai-memory.js";
import { renderBackups } from "./backups.js";
import { closeChatPanel } from "./chat.js";
import { AV_PEOPLE, IC_SEND, IC_PERSON, IC_USERS, combSel, jsonResponse, noticePeople, noResponseTxt, setCOMB, tryHere } from "./fuel.js";
import { renderIntegSt, reloadsGemini } from "./integrations.js";
import { renderList } from "./list.js";
import { ensureDefaultList } from "./lists.js";
import { renderScreenOffers } from "./offers.js";
import { renderRestockOptions } from "./restock.js";
import { picks } from "./settings-look.js";
import { CHAT, loadsVoice } from "./speak.js";
import { renderStores, renderFlyers } from "./stores.js";

function whoGets(k, kind){
  var P = AV_PEOPLE, to = arr(state[k + '_para']), me = P && P.pessoas ? P.pessoas.filter(function(p){ return p.eu; })[0] : null;
  var h = doMerge(html`<div class="sub-lbl">${IC_USERS}Quem recebe</div>`);
  if (P === undefined) h = doMerge(h, html`<p class="sec-meta">Procurando as pessoas da casa…</p>`);
  else if (!P || !P.pessoas) h = doMerge(h, html`<p class="sec-meta">${(P && P.erro) || 'Não consegui ver as pessoas da casa.'}</p>`);
  else if (!P.pessoas.length) h = doMerge(h, html`<p class="sec-meta">${ofHome().ha ? 'Nenhuma pessoa da casa no Home Assistant.' : 'Nenhuma pessoa cadastrada no site.'}</p>`);
  else {
    // A pessoa com a cor da CronologIA (p.cor, achada pelo nome no servidor) tem o pontinho no lugar do ícone e, marcada, o fundo clarinho e a borda
    // na cor (.pick.pcor); sem cor, como antes
    h = doMerge(h, html`<div class="picks who" role="group" aria-label="Quem recebe" data-quem="${k}">${P.pessoas.map(function(p){
      var c = PALETTE.filter(function(x){ return x.id === p.cor; })[0];
      return html`<button type="button" class="pick${c ? ' pcor' : ''}" style=${c ? '--c:' + c.fill : nothing} data-v="${p.id}" aria-pressed="${to.indexOf(p.id) >= 0}">${c ? html`<span class="pdot" aria-hidden="true"></span>` : IC_PERSON}<span>${p.nome}</span>${p.celular ? '' : html`<small>sem celular</small>`}</button>`;
    })}</div>`);
    var without = P.pessoas.filter(function(p){ return to.indexOf(p.id) >= 0 && !p.celular; }).map(function(p){ return p.nome; });
    if (!to.length) h = doMerge(h, html`<p class="hint err" role="status">Marque quem recebe: sem ninguém, o aviso não vai.</p>`);
    h = doMerge(h, without.length ? html`<p class="sec-meta">Sem celular para ${without.join(' e ')}: ${ofHome().comoLigar}</p>` : '');
  }
  // O porquê do Testar desligado numa dica embaixo (no celular o title não aparece), com os textos do CorrerIA no site, o login já é a pessoa: falta
  // só ligar os avisos em A sua conta
  var pq = !P || !P.pessoas ? '' : !me && ofHome().ha ? 'Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).' : me && me.celular ? '' : ofHome().semCelular;
  return doMerge(h, html`<div class="row-form is-wide"><button type="button" class="ghost big" data-testar="${kind}" ?disabled=${!(me && me.celular)}>${IC_SEND}Testar no meu celular</button></div>`,
    pq ? html`<p class="sec-meta op-why">${pq}</p>` : '');
}
// Ligar o aviso já marca quem ligou (ou a única pessoa com celular); as pessoas da casa podem chegar depois do toque
var JUST_ON = '';
export function marksWhoTurnedOn(){
  var k = JUST_ON, l = AV_PEOPLE && AV_PEOPLE.pessoas;
  if (!k || !l) return false;
  JUST_ON = '';
  var phones = l.filter(function(p){ return p.celular; }), who = l.filter(function(p){ return p.eu; })[0] || (phones.length === 1 ? phones[0] : null);
  if (!who || arr(state[k + '_para']).length) return false;
  state[k + '_para'] = [who.id];
  return true;
}
export function renderStoresOp(){
  renderOnlyAsks();
  if (!$('option-stores-every') || !state) return;
  renderDueDate('option-stores-every'); renderDueDate('option-ben-every');
  [['lojas', 'opLojas', 'lojas'], ['ben', 'opBen', 'beneficios'], ['baixou', 'opBaixou', 'baixou']].forEach(function(x){
    var each = x[0] === 'baixou' || state[x[0] + '_cada'] > 0, av = state[x[0] + '_aviso'] === true, q = $(x[1] + '-who');
    $(x[1] + '-notice-op').hidden = !each;
    $(x[1] + '-notice').checked = av;
    q.hidden = !(each && av);
    if (each && av){ noticePeople(); draw(whoGets(x[0], x[2]), q); }
  });
  $('drop-pct').hidden = state.baixou_aviso !== true; renderDueDate('option-drop');
}
// as buscas sozinhas: lojas_cada, ben_cada e, comb_cada: os dias, que o servidor confere
[['option-stores-every', 'lojas_cada', 'Encontrar lojas', [0, 7, 15, 30]], ['option-ben-every', 'ben_cada', 'Procurar os benefícios', [0, 30, 60, 90]], ['option-fuel-every', 'comb_cada', 'O preço', [0, 7, 15, 30]]].forEach(function(x){
  enableDueDate(x[0], {prontos:presetDays(x[3]), un:['dia'], rot:'A cada quantos dias', valor:function(){ return {n:state[x[1]] || 0, un:'dia'}; },
    guarda:function(p){ state[x[1]] = p.n; save(p.n ? x[2] + ' a cada ' + dueDateTxt(p.n, 'dia') : x[2] + ' só quando você pedir'); renderStoresOp(); }});
});
enableDueDate('option-drop', {prontos:[5, 10, 20].map(function(n){ return {id:String(n), n:n, un:'pct'}; }), un:['pct'], rot:'Quantos por cento', ex:15, ic:function(){ return desenhoSvg(icons.PERCENT); },
  valor:function(){ return {n:state.opcoes.baixou_pct || DROP_PCT, un:'pct'}; },
  guarda:function(p){ state.opcoes.baixou_pct = p.n === DROP_PCT ? undefined : p.n; save('Avisa quando baixar ' + p.n + '%'); renderStoresOp(); }});
// quantos folhetos, páginas e encartes a IA lê: 0 é sem limite, e o de início não fica guardado
var READ_FIELDS = [['option-flyer-pages', 'folheto_paginas', [12, 24], 'pagina', 'Quantas páginas'], ['option-flyers-each', 'folhetos_busca', [3, 6], 'loja', 'Quantas lojas'], ['option-site-flyers', 'encartes_busca', [2, 5], 'loja', 'Quantas lojas']];
function readLimitOf(k){ var v = state.opcoes[k]; return v === undefined ? READ_LIMITS[k] : v; }
READ_FIELDS.forEach(function(x){
  enableDueDate(x[0], {prontos:x[2].concat(0).map(function(n){ return {id:String(n), n:n, un:x[3]}; }), un:[x[3]], rot:x[4], zero:'Sem limite', ic:function(){ return x[3] === 'loja' ? T_IC.store : desenhoSvg(icons.FILE_TEXT); },
    valor:function(){ return {n:readLimitOf(x[1]), un:x[3]}; },
    guarda:function(p){ state.opcoes[x[1]] = p.n === READ_LIMITS[x[1]] ? undefined : p.n; save(p.n ? 'Até ' + dueDateTxt(p.n, x[3]) : 'Sem limite'); renderReadLimits(); }});
});
function renderReadLimits(){
  $('leaflets-op').hidden = !state.opcoes.folhetos; $('flyers-op').hidden = !state.opcoes.encartes_auto;
  READ_FIELDS.forEach(function(x){ renderDueDate(x[0]); });
}
[['opLojas-notice', 'lojas'], ['opBen-notice', 'ben'], ['opBaixou-notice', 'baixou']].forEach(function(x){
  $(x[0]).addEventListener('change', function(){
    state[x[1] + '_aviso'] = this.checked;
    JUST_ON = this.checked ? x[1] : ''; marksWhoTurnedOn();
    save(this.checked ? 'Aviso no celular ligado' : 'Aviso no celular desligado'); renderStoresOp();
  });
});
$('opLojasSec').addEventListener('click', function(e){
  var b = e.target.closest('[data-quem] .pick');
  if (b){
    var k = b.parentNode.getAttribute('data-quem') + '_para', l = arr(state[k]).slice(), i = l.indexOf(b.dataset.v);
    if (i >= 0) l.splice(i, 1); else l.push(b.dataset.v);
    state[k] = l; save('Quem recebe salvo'); renderStoresOp(); return;
  }
  var t = e.target.closest('[data-testar]');
  if (!t) return;
  if (MODE !== 'addon'){ toast('No Home Assistant, o aviso chega no seu celular.'); return; }
  travar(t);
  fetch('api/avisos/testar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({tipo:t.dataset.testar})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'O aviso não foi.'); return j; }); })
    .then(function(){ toast('Aviso enviado para o seu celular.'); }, function(err){ toast(errorMsg(err)); })
    .then(function(){ t.disabled = false; });
});
export function renderFuelOp(){
  picks('option-fuel', COMB_KINDS.map(function(t){ return {id:t[0], nome:t[1], ic:t[0] === GAS ? IC_PICK.gas : IC_PICK.comb}; }), combSel());
  renderDueDate('option-fuel-every');
  $('option-ethanol').placeholder = ETHANOL_LIMIT; $('option-ethanol').value = state.etanol_ate || '';
  if (document.activeElement !== $('option-cars')) $('option-cars').value = state.carros.join(', ');
}
$('option-ethanol').addEventListener('input', function(){ var v = this.value.replace(/\D/g, ''); if (v !== this.value) this.value = v; });
$('option-ethanol').addEventListener('change', function(){
  var n = ethanolLimit(this.value);
  if (this.value && !n){ toast('Ponha um número de ' + ETHANOL_RANGE[0] + ' a ' + ETHANOL_RANGE[1] + '.'); renderFuelOp(); return; }
  state.etanol_ate = n; setCOMB(null);
  save('O etanol compensa até ' + (n || ETHANOL_LIMIT) + '% da gasolina'); renderFuelOp();
});
$('option-cars').addEventListener('change', function(){
  state.carros = readCars(this.value.split(',')); setCOMB(null);
  save(state.carros.length ? 'Carros salvos' : 'Sem carros com nome'); renderFuelOp();
});
$('option-fuel').addEventListener('click', function(e){
  var b = e.target.closest('.pick'); if (!b) return;
  var sel = combSel(), k = b.dataset.v, i = sel.indexOf(k);
  if (i >= 0 && sel.length === 1){ toast('Deixe pelo menos um combustível.'); return; }
  if (i >= 0) sel.splice(i, 1); else sel.push(k);
  state.combustiveis = sel.length === COMB_KINDS.length ? [] : COMB_KINDS.map(function(t){ return t[0]; }).filter(function(x){ return sel.indexOf(x) >= 0; });
  setCOMB(null); save('Combustíveis salvos'); renderFuelOp();
});
export function loadsMemory(){
  if (!iaOn()){ return; }
  if (MODE !== 'addon'){
    setMEM(MEM || {lista:[{id:'m1', texto:'O café é sempre o da marca azul', em:'2026-11-02T09:30:00-0300', app:'EconomIA', quem:'Ana'}], max:60});
    renderMemory(); return;
  }
  fetch('api/memoria-ia', {cache:'no-store', priority:'low'}).then(jsonResponse).then(function(j){ setMEM(j); renderMemory(); })
    .catch(function(e){ if (!MEM) memoryMissing(noResponseTxt(e)); });  // a lista que já tinha chegado continua
}

// ----- Usar IA, Sensores no Home Assistant e Opções: valem para todos os aparelhos -----
export function iaOn(){ return !state || state.usar_ia !== false; }
export function renderSettings(){
  var on = iaOn();
  document.documentElement.classList.toggle('no-ai', !on);
  if (!on && CHAT && CHAT.aberto) closeChatPanel();
  $('use-ai').checked = on; $('ai-detail').hidden = !on;
  $('use-iatxt').textContent = 'Buscar preços na internet, ler fotos e encartes, Conversar e Falar.';
  $('sensors').checked = state.sensores;
  renderCorreria();
  $('backup-where').textContent = ofHome().backups('EconomIA');
if (noSite()) $('data-where').textContent = ofHome().dados('economia');
if (!ofHome().ha) $('zero-list').textContent = 'do site';
$('sensors-txt').textContent = 'O que o EconomIA acompanha aparece no Home Assistant, para usar em painéis e automações.';  // O texto da família
  $('sensors-list').hidden = !state.sensores;
  $('option-items').checked = state.opcoes.itens_sem_preco; $('option-flyers').checked = state.opcoes.encartes_auto; $('option-lists').checked = state.opcoes.listas;
  $('option-direct').checked = state.opcoes.lojas_diretas; $('option-leaflets').checked = state.opcoes.folhetos; $('backup-auto').checked = state.opcoes.backup_auto !== false;
  renderReadLimits();
  renderRestockOptions();
  $('on-delivery').checked = state.online.mercados_entrega;
  renderDeliveryKm();
  renderStages();
}
// a ordem da busca (fim de Mais › Lojas) mostra só as etapas ligadas em Mais › Configurações › Opções
function renderStages(){
  var r = document.documentElement, o = state.opcoes;
  r.classList.toggle('no-direct', !o.lojas_diretas); r.classList.toggle('no-leaflets', !o.folhetos); r.classList.toggle('no-items', !o.itens_sem_preco);
}
// lojas com busca direta: se atendem o CEP e qual loja
var DIRECT_ONES = null;
export function loadsDirect(){
  var el = $('option-direct-st'), det = $('option-direct-stores');
  det.hidden = true;
  if (MODE !== 'addon'){ el.className = 'ai-st ok'; el.textContent = 'No Home Assistant, aqui aparece qual loja de cada mercado atende o seu CEP.'; return; }
  if (!state.cep){ el.className = 'ai-st'; el.textContent = 'Salve o CEP em Configurações › Casa para ver as lojas.'; return; }
  el.className = 'ai-st'; el.textContent = 'Verificando as lojas do seu CEP…';
  fetch('api/lojas-diretas', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    DIRECT_ONES = arr(j.lojas); tryHere(el);
    var ok = DIRECT_ONES.filter(function(l){ return l.atende || l.paginas; });
    el.className = 'ai-st' + (ok.length ? ' ok' : '');
    // Cada loja numa linha, recolhidas em Lojas (n): abertas, só se a pessoa quiser ver
    el.textContent = !DIRECT_ONES.length ? 'Nenhuma loja com busca direta.' : ok.length === DIRECT_ONES.length ? (ok.length === 1 ? '1 loja com preço direto.' : 'Todas as ' + ok.length + ' lojas com preço direto.') : ok.length + ' de ' + DIRECT_ONES.length + (DIRECT_ONES.length === 1 ? ' loja' : ' lojas') + ' com preço direto.';
    det.hidden = !DIRECT_ONES.length;
    det.querySelector('summary').textContent = 'Lojas (' + DIRECT_ONES.length + ')';
    draw(chunks(DIRECT_ONES.map(function(l){ return html`<li><b>${l.nome}</b>: ${l.paginas ? 'pelas páginas de produto' : l.atende ? (l.loja ? 'loja ' + l.loja : 'atende o seu CEP') : l.atende === false ? 'não atende o seu CEP' : 'sem resposta agora'}</li>`; })), det.querySelector('ul'));
  }).catch(function(e){ el.className = 'ai-st'; el.textContent = noResponseTxt(e); tryHere(el, 'diretas'); });
}
$('use-ai').addEventListener('change', function(){
  state.usar_ia = this.checked;
  var sv = save(this.checked ? 'IA ligada' : 'IA desligada');
  if (sv && sv.then) sv.then(reloadsGemini);  // O Para reconhecer o mesmo produto e o Esse preço está bom? valem com o Usar IA
  renderSettings(); loadsVoice(); loadsMemory(); renderList(); renderSide(); renderStores(); renderIntegSt(); renderScreenOffers();
  if (this.checked){ loadsAIs(); loadsUsage(); }
});
// ----- CorrerIA: os apps no WhatsApp e em qualquer IA com MCP (sem depender da IA daqui) -----
export var CORRERIA_ST = null;
export function setCORRERIAST(v) { return (CORRERIA_ST = v); }
export function renderCorreria(){
  var on = !!(state && state.correria), u = CORRERIA_ST && CORRERIA_ST.ultimo;
  $('correria').checked = on;
  $('ai-source').textContent = ofHome().aiSource(on);
  // embaixo da chave, o que o recurso faz (nunca «Ligado» ou «Desligado»). O que a pessoa faz; ligado, o último uso ou, sem uso, o que
  // fazer
  $('correriaTxt').textContent = 'Veja e mude a lista de compras pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.';
  $('correria-usage').hidden = !on;
  $('correria-usage').textContent = !on ? '' : u ? 'Último uso: ' + u.app + ', ' + shortWhen(u.em) + '.' : 'Nenhum pedido. Faça um pedido na Conversa do CorrerIA.';
}
$('correria').addEventListener('change', function(){
  state.correria = this.checked;
  if (CORRERIA_ST) CORRERIA_ST.ligada = this.checked;
  // O Claude e o Gemini do CorrerIA vêm e vão nas caixas das IAs. O Gemini pelo CorrerIA do Para reconhecer o mesmo produto depende desta
  save(this.checked ? 'CorrerIA ligado' : 'CorrerIA desligado').then(function(){ if (state.usar_ia){ loadsAIs(); loadsVoice(); } reloadsGemini(); }); renderCorreria();
});
$('sensors').addEventListener('change', function(){
  state.sensores = this.checked; save(this.checked ? 'Sensores ligados' : 'Sensores desligados'); renderSettings(); renderUsage();
});
$('option-items').addEventListener('change', function(){ state.opcoes.itens_sem_preco = this.checked; save('Opção salva'); renderStages(); });
$('option-lists').addEventListener('change', function(){
  state.opcoes.listas = this.checked;
  if (this.checked){
    if (!state.listas.length) state.listas.push({id:'compras', nome:'Compras', padrao:true, comprados:[]});
    else ensureDefaultList();
  }
  save(this.checked ? 'Listas ligadas' : 'Listas desligadas'); renderList();
});
$('option-flyers').addEventListener('change', function(){ state.opcoes.encartes_auto = this.checked; save('Opção salva'); renderReadLimits(); });
$('backup-auto').addEventListener('change', function(){ state.opcoes.backup_auto = this.checked ? undefined : false; renderBackups(); save(this.checked ? 'Backup sozinho ligado' : 'Backup sozinho desligado'); });
$('option-direct').addEventListener('change', function(){ state.opcoes.lojas_diretas = this.checked; save(this.checked ? 'Busca direta ligada' : 'Busca direta desligada'); renderStages(); renderList(); });
$('option-leaflets').addEventListener('change', function(){ state.opcoes.folhetos = this.checked; save(this.checked ? 'Folhetos ligados' : 'Folhetos desligados'); renderReadLimits(); renderStages(); renderFlyers(); });
$('on-delivery').addEventListener('change', function(){
  state.online.mercados_entrega = this.checked; save(this.checked ? 'Mercados que entregam: ligado' : 'Mercados que entregam: desligado');
  renderDeliveryKm(); if (this.checked) refreshesRegion();
});
// Até quantos km procurar os mercados que entregam (só as distâncias maiores que a da casa); Em botões, e pelo Outro qualquer uma maior que a da
// casa, até o DELIVERY_MAX (o do stores/region.py)
export var DELIVERY_MAX = 200;
function deliveryKms(){ return [10, 15, 20, 30, 50].filter(function(k){ return k > state.raio_km; }); }
export function deliveryKm(){ var ks = deliveryKms(), k = state.online.entrega_km; return k > state.raio_km && k <= DELIVERY_MAX ? k : ks.indexOf(15) >= 0 ? 15 : ks[0]; }
export function readyKms(ks){ return ks.map(function(k){ return {id:String(k), n:k, un:'km'}; }); }
function renderDeliveryKm(){
  var c = DUE_DATES['delivery-km'], ks = deliveryKms();
  if (c.prontos.length !== ks.length){ c.prontos = readyKms(ks); draw(nothing, $('delivery-km')); }  // a da casa mudou
  renderDueDate('delivery-km');
  $('delivery-km-g').hidden = !state.online.mercados_entrega || !ks.length;
}
export function refreshesRegion(){
  if (MODE !== 'addon') return;
  var msg = $('delivery-msg'); msg.className = 'hint'; msg.textContent = 'Procurando mercados até ' + comma(deliveryKm()) + ' km e se entregam no seu CEP…';
  fetch('api/regiao/atualizar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({entrega_km:deliveryKm(), mercados_entrega:state.online.mercados_entrega})})
    .then(function(r){ return r.json(); })
    .then(function(j){ msg.className = 'hint ' + (j.ok ? 'ok' : 'err'); msg.textContent = j.msg || ''; reloads(); })
    .catch(function(e){ msg.className = 'hint err'; msg.textContent = errorMsg(e); });
}
