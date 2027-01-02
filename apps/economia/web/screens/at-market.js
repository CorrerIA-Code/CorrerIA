/* Duas pessoas na mesma compra, e a casa que acompanha: o que um marca o outro vê, e o que alguém põe na lista aparece no Comprar agora. */
import { sendJson, toastAlone } from "../api/server.js";
import { drawIcon, IC_PICK } from "../components/icons.js";
import { closeDialog } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { G, MODE, state, user } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { forNow } from "../helpers/item-wait.js";
import * as icons from "../shared/icon-set.js";
import { draw, html, nothing } from "../shared/lit.js";
import { pullState } from "./home-assistant-lists.js";
import { PURCHASE, setPURCHASE, storePurchase } from "./route.js";
import { inLists, listsOfKey } from "./route-prep.js";

var ASK_EVERY = 5000, VISIT = null, OTHERS = [];  // VISIT: {chave, marks, by, known, clock, asking}: a compra aberta nesta tela
// o que o Comprar agora faz: {opens, joins, draws}: abrir uma compra, pôr um item nela e desenhar. Guardado na própria função, que já existe antes de as partes rodarem
export function marketHooks(h){ marketHooks.does = h; }
function seconds(){ return Date.now() / 1000; }

// ----- na janela da compra -----
export function startsVisit(c, since){
  endsVisit();
  if (MODE !== 'addon') return;
  VISIT = {chave:c.chave, marks:{}, by:{}, known:{}, clock:0, asking:false};
  c.ok.forEach(function(k){ VISIT.marks[k] = {sim:true, em:since ? since / 1000 : seconds()}; });
  state.lista.forEach(function(it){ VISIT.known[norm(it.produto)] = true; });
  tellsVisit({abre:true}); VISIT.clock = setInterval(function(){ if (!document.hidden) tellsVisit(); }, ASK_EVERY);
}
export function endsVisit(finished){
  var v = VISIT; if (!v) return;
  clearInterval(v.clock); VISIT = null;
  if (finished) sendJson('api/no-mercado', {chave:v.chave, fim:true}, '').catch(function(){});  // sem conexão: a ida sai sozinha depois
}
export function marksVisit(k, isIn){ if (VISIT){ VISIT.marks[k] = {sim:isIn, em:seconds()}; VISIT.by[k] = ''; tellsVisit(); } }
export function takenBy(k){ return VISIT && VISIT.by[k] || ''; }
function tellsVisit(more){
  var v = VISIT, c = PURCHASE; if (!v || !c || v.asking) return;
  v.asking = true;
  sendJson('api/no-mercado', Object.assign({chave:v.chave, loja:c.loja, nome:c.nome, lista:c.lista, marcas:v.marks}, more), '').then(function(j){
    v.asking = false; if (VISIT !== v || !PURCHASE) return;
    if (j.ida && takesVisit(v, j.ida)) return;
    if (Number(j.rev) > state.rev) pullState();
    joinsNewOnes(v);
  }, function(){ v.asking = false; });
}
/* O que veio dos outros, item por item, vale quando é mais novo que o daqui. Devolve true quando a compra acabou. */
export function takesVisit(v, trip){
  if (trip.fim){ var who = trip.acabou; endsVisit(); setPURCHASE(null); closeDialog(); toastAlone((who || 'Outra pessoa') + ' terminou esta compra'); setOthers(OTHERS.filter(function(t){ return t.chave !== v.chave; })); pullState(); return true; }
  var changed = false;
  Object.keys(trip.marcas).forEach(function(k){
    var m = trip.marcas[k], mine = v.marks[k], at = PURCHASE.ok.indexOf(k), other = m.por && norm(m.por) !== norm(user || '') ? m.por : '';
    if (mine && mine.em >= m.em) return;
    v.marks[k] = {sim:m.sim, em:m.em}; v.by[k] = m.sim ? other : '';
    if (!PURCHASE.itens.some(function(x){ return x.k === k; }) || m.sim === at >= 0) return;
    if (m.sim) PURCHASE.ok.push(k); else PURCHASE.ok.splice(at, 1);
    changed = true;
  });
  if (changed){ storePurchase(PURCHASE); marketHooks.does.draws(); }
  return false;
}
// o que alguém pôs na lista depois que esta compra abriu
function joinsNewOnes(v){
  var ids = listsOfKey(PURCHASE.lista), came = state.lista.filter(function(it){ var k = norm(it.produto), is = !v.known[k]; v.known[k] = true; return is && inLists(it, ids) && forNow(it) && !PURCHASE.itens.some(function(x){ return x.k === k; }); });
  if (!came.length) return;
  came.forEach(marketHooks.does.joins);
  toastAlone(came.length === 1 ? 'Entrou agora: ' + came[0].produto : 'Entraram agora ' + came.length + ' itens');
}

// ----- no Agora, para quem está em casa -----
export function setOthers(l){ var was = JSON.stringify(OTHERS); OTHERS = arr(l); if (JSON.stringify(OTHERS) !== was) renderAtMarket(); }
export function renderAtMarket(){
  var el = $('at-market'); if (!el || !state) return;
  var l = OTHERS.filter(function(t){ return !t.quem || norm(t.quem) !== norm(user || ''); });
  el.hidden = !l.length;
  draw(!l.length ? nothing : l.map(function(t, i){
    var n = Object.keys(t.marcas).filter(function(k){ return t.marcas[k].sim; }).length;
    return html`<div class="at-market-line"><span class="h-ic" aria-hidden="true">${drawIcon(IC_PICK[(G[t.loja] || {}).cat] || icons.SHOPPING_BASKET)}</span><span class="mb"><b>${t.quem || 'Alguém'} ${t.nome ? 'está no ' + t.nome : 'está comprando'}</b><span>${n ? n + (n === 1 ? ' item no carrinho' : ' itens no carrinho') : 'Nenhum item no carrinho'}</span></span><button
      type="button" class="ghost big" data-market="${i}">${drawIcon(icons.EYE, 'b-ic')}Ver a compra</button></div>`;
  }), el);
  el._trips = l;
}
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('[data-market]'), t = b && ($('at-market')._trips || [])[+b.dataset.market];
  if (t) marketHooks.does.opens(t.loja, t.lista);
});
