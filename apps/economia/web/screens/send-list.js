/* O Mandar a lista, o Mandar de cada parada do Roteiro e o Imprimir. */
import { inAisles } from "../helpers/aisles.js";
import { joinWithAnd } from "../helpers/format.js";
import { listsOn, asList, currentList, listObj, listName } from "../helpers/lists.js";
import { asksForgotten } from "./forgotten.js";
import { onCellphone } from "./chat.js";
import { watchedAt } from "../helpers/price-math.js";
import { usualOf } from "../helpers/usual-store.js";
import { amountBefore } from "../helpers/how-much.js";
import { forNow } from "../helpers/item-wait.js";
import { toast } from "../api/server.js";
import { brl, $ } from "../core/boot.js";
import { G, STORE, state, MODE } from "../core/state.js";
import { ITINERARY, computeRoute, stopSum } from "./route.js";
import { routeLists } from "./route-prep.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, html } from "../shared/lit.js";
/* O que falta comprar na lista aberta, num texto simples, por loja (as paradas recomendadas do Roteiro, também com ele no
   Acabando), com o preço e o total; sem preço nenhum, a lista corrida. No celular, o compartilhar do aparelho; sem ele (ou no computador), copia */
export function hasToSend(id){ return state.lista.some(function(it){ return (!listsOn() || asList(it, id)) && forNow(it); }); }
// O frete que só se vê no carrinho, como no Roteiro
function moreShipping(its){ return its.some(function(z){ return z.y.carrinho; }) ? ' + frete' : ''; }
function itemLine(x){ return '- ' + amountBefore(x.it, x.n) + x.it.produto + (x.it.recado ? ' (' + x.it.recado + ')' : ''); }
function unpricedLine(x){ var u = usualOf(x.it.produto); return itemLine(x) + (u ? ' (costuma sair mais barato no ' + u.loja + ')' : ''); }
function pricedLine(z){
  var e = z.x.it.escolha, obs = [z.y.clube ? 'clube' : '', z.y.carrinho ? '' : z.noFrete ? 'no mesmo frete' : z.y.frete ? 'com frete' : '', watchedAt(z.x.it.produto, z.y.id), !z.x.es ? '' : e.sim ? 'similar: ' + e.obs : e.q ? z.x.es.emb : ''].filter(Boolean).join(', ');
  return itemLine(z.x) + ': ' + brl.format(z.v) + moreShipping([z]) + (obs ? ' (' + obs + ')' : '');
}
function couponLine(off){ return off && off.vale ? ['- Cupom' + (off.cupom.codigo ? ' ' + off.cupom.codigo : '') + ': ' + brl.format(off.vale) + ' a menos'] : []; }
function nameOfTake(z){ return z.x.it.produto; }
function planText(name, c){
  var pl = c.rec && c.rec.pl, byNet = {};
  if (!pl || !pl.cobre) return name + '\n\n' + inAisles(c.itens, function(x){ return x.it.produto; }, '').map(itemLine).join('\n');
  pl.online.forEach(function(z){ (byNet[z.y.id] = byNet[z.y.id] || []).push(z); });
  var groups = pl.ids.filter(function(id){ return pl.lojas[id].length; }).map(function(id){ return {id:id, nome:G[id].nome, its:pl.lojas[id]}; })
    .concat(Object.keys(byNet).map(function(id){ return {id:id, nome:G[id].nome + ' (online)', its:byNet[id]}; }));
  var without = pl.fora.concat(c.semPreco);
  return [name].concat(groups.map(function(g){
    return g.nome + (groups.length > 1 ? ': ' + brl.format(stopSum(pl, g.id, g.its)) + moreShipping(g.its) : '') + '\n' + inAisles(g.its, nameOfTake, g.id).map(pricedLine).concat(couponLine(pl.cupons[g.id])).join('\n');
  }), without.length ? [(pl.fora.length ? 'Sem preço nestas lojas' : 'Sem preço') + '\n' + inAisles(without, function(x){ return x.it.produto; }, '').map(unpricedLine).join('\n')] : [], ['Total: ' + brl.format(pl.total) + moreShipping(pl.online)]).join('\n\n').replace(/\u00a0/g, ' ');
}
function listText(){
  var opened = currentList();
  return planText('Lista de compras' + (listObj(opened) ? ': ' + listName(opened) : ''), computeRoute(true, true));
}
// só os itens de uma parada do Roteiro, com o endereço e o total dela
export function stopText(id){
  var pl = ITINERARY.pl, its = pl.lojas[id] || pl.online.filter(function(z){ return z.y.id === id; }), at = (STORE[id] || {}).endereco;
  return [[G[id].nome + (pl.lojas[id] ? '' : ' (online)'), at].filter(Boolean).join('\n'), inAisles(its, nameOfTake, id).map(pricedLine).concat(couponLine(pl.cupons[id]), pl.costuma[id] ? pl.costuma[id].map(function(z){ return itemLine(z.x) + ': sem preço'; }) : []).join('\n'), 'Total: ' + brl.format(stopSum(pl, id, its)) + moreShipping(its)].join('\n\n').replace(/\u00a0/g, ' ');
}
/* o pedido à loja, para o WhatsApp dela: os itens da parada e quantos, sem preço (ele se combina lá) */
export function orderText(id){ return orderOf(ITINERARY && ITINERARY.pl.lojas[id] ? ITINERARY.pl.lojas[id].map(function(z){ return z.x; }) : []); }
export function orderOf(taken){ return taken.length ? ['Olá! Quero fazer um pedido:', taken.map(itemLine).join('\n'), 'Tem tudo? Quanto fica?'].join('\n\n') : ''; }
function routeText(){
  var c = computeRoute(), names = routeLists().map(listObj).filter(Boolean).map(function(l){ return l.nome; });
  return planText('Lista de compras' + (names.length ? ': ' + joinWithAnd(names) : ''), Object.assign({}, c, {rec:{pl:ITINERARY.pl}}));
}
var IC_SEND_OFF = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SEND)}</svg>`;
// o Mandar de uma parada; sem ela, o de todas as do Roteiro
export function sendButton(id){ return html`<button type="button" class="ghost big" data-send-stop="${id}">${IC_SEND_OFF}<span>${id ? 'Mandar' : 'Mandar tudo'}</span></button>`; }
function sends(t, title){
  var copy = function(){ textCopy(t, 'Lista copiada'); };
  if (!onCellphone() || !navigator.share) return copy();
  navigator.share({title:title, text:t}).catch(function(e){ if (!e || e.name !== 'AbortError') copy(); });  // fechou sem escolher: nada
}
export function sendList(){ asksForgotten(function(){ sends(listText(), 'Lista de compras'); }); }
// a lista no papel, para riscar: o servidor faz a folha (o app do Home Assistant não imprime)
export function printButton(){
  if (MODE !== 'addon') return '';
  return html`<a class="ghost big" href="api/lista.pdf?lista=${encodeURIComponent(listsOn() ? currentList() : '')}" download>${IC_PRINT}<span>Imprimir</span></a>`;
}
var IC_PRINT = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.PRINTER)}</svg>`;
$('route-result').addEventListener('click', function(e){
  var b = e.target.closest('[data-send-stop]'); if (!b || !ITINERARY) return;
  sends(b.dataset.sendStop ? stopText(b.dataset.sendStop) : routeText(), 'Lista de compras');
});
// copia também com o app aberto em http, onde o navegador não tem o clipboard
function textCopy(t, spoken){
  var byHand = function(){
    var a = document.createElement('textarea'), focus = document.activeElement, wasDone = false;
    a.value = t; a.readOnly = true; a.className = 'copy-outside'; document.body.appendChild(a);
    a.select(); a.setSelectionRange(0, t.length);
    try { wasDone = document.execCommand('copy'); } catch { /* o navegador não deixa */ }
    a.remove(); if (focus && focus.focus) focus.focus({preventScroll:true});
    toast(wasDone ? spoken : 'Não consegui copiar. Tente de novo.');
  };
  if (!navigator.clipboard) return byHand();
  navigator.clipboard.writeText(t).then(function(){ toast(spoken); }, byHand);
}
