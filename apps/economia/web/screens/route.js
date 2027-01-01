/* O roteiro das compras. */
import { errorMsg, toast } from "../api/server.js";
import { IC_PICK, icPick } from "../components/icons.js";
import { T_IC, groupIcons } from "../components/title-icons.js";
import { DLG, openDialog } from "../components/window.js";
import { $, arr, brl } from "../core/boot.js";
import { save } from "../core/save.js";
import { G, STORE, MODE, NONE_OF_THEM, state, example, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { brDate, todayISO, km, norm } from "../helpers/format.js";
import { catOf, choiceOf, costOf, pctTxt, pricesOf, pace, departmentOf, watchedHtml } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, doMerge, live, chunks } from "../shared/lit.js";
import { bestSize, timesOf } from "./compare.js";
import { renderHero } from "./home.js";
import { bought, asList, icList, currentList, listObj, listsOn, listName, toBuy, hasNone } from "./lists.js";
import { renderDeals } from "./offers.js";
import { openLater } from "./restock.js";
import { limitOf, asksLimit } from "./settings-extras.js";
import { openPurchase, loosePurchases } from "./shopping.js";

// ===== Roteiro de compras: em até N lojas, onde comprar cada item =====
export var routeView = null;
export function setRouteView(v) { return (routeView = v); }  // plano que a pessoa tocou para ver (null = o recomendado)
// De carro: a ida da casa a cada loja, pelo Google, e a melhor ordem do Roteiro, pelo TomTom ou pelo Google
export var ROUTE_LIST = {}, ROUTES_ENABLED = false, ROUTES_ERROR = '', ROUTE_ROT = {};
export function loadsRoutes(){
  if (MODE !== 'addon' || example) return;
  fetch('api/rotas').then(function(r){ return r.ok ? r.json() : null; }).then(function(j){
    if (!j) return;
    ROUTE_LIST = j.lojas || {}; ROUTES_ENABLED = !!j.ligado; ROUTES_ERROR = j.erro || ''; ROUTE_ROT = {};
    var st = $('g-routes-st'); st.textContent = ROUTES_ERROR; st.hidden = !ROUTES_ERROR || !!j.tomtom;
    renderItinerary(); renderDeals();
  }).catch(function(){});
}
function minTxt(m){ return m < 60 ? m + ' min' : Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + String(m % 60).padStart(2, '0') : ''); }
function cartTxt(id){ var r = ROUTE_LIST[id]; return r ? km(r.km) + ' · ' + minTxt(r.min) + ' de carro' : ''; }
export function storeDist(id){ var r = ROUTE_LIST[id], l = STORE[id]; return r ? r.km : l && l.distancia_km != null ? l.distancia_km : 5; }
// a melhor ordem pelo TomTom ou pelo Google (um pedido por conjunto de lojas; o servidor guarda por 30 dias); sem ela, da mais perto
function googleOrder(ids){
  if (ids.length < 2 || !ROUTES_ENABLED || ROUTES_ERROR || MODE !== 'addon' || example) return null;
  var k = ids.toSorted().join('|'), r = ROUTE_ROT[k];
  if (r === undefined){
    ROUTE_ROT[k] = 'pede';
    fetch('api/rotas/roteiro', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ids:ids})})
      .then(function(x){ return x.ok ? x.json() : {}; })
      .then(function(j){ ROUTE_ROT[k] = j && arr(j.ordem).length ? j : null; if (j && j.erro){ ROUTES_ERROR = j.erro; } renderItinerary(); })
      .catch(function(){ ROUTE_ROT[k] = null; });
    return null;
  }
  return r && r !== 'pede' ? r : null;
}
// principal: os da lista aberta (o cupom do Início); senão, os das listas escolhidas no Roteiro (nenhuma: todos). Sem uma escolha sua, o
// tamanho que compensa mais (a Melhor compra da Minha lista, numa loja física) vale como escolhido no roteiro: o preço do pacote e a loja
// dele; a escolha com o ✓ continua mandando
function worthOf(it, p, r){
  if (it.escolha) return null;
  var mt = bestSize(it, r, p), dc = mt && mt.principal ? mt.dica : null;
  if (!dc || dc.online || !G[dc.id]) return null;
  return {y:{id:dc.id, v:dc.total, preco:dc.total, frete:0, online:false, obs:dc.como, link:dc.link || ''}, emb:dc.como, total:dc.total, q:1, auto:true};
}
// o que falta comprar da lista: numa lista pronta, o que não está marcado como comprado; sem ela, o que não foi comprado hoje (depois do Comprar
// agora, o que já veio continuava no roteiro)
export function leftToBuy(it, id){ return listObj(id) ? !bought(it, id) : arr(it.compras).indexOf(todayISO()) < 0; }
function routeItems(main, everything){
  var ls = listsOn() && state.listas.length ? [routeList()] : [];
  var res = state.lista.filter(function(it){ return main ? toBuy(it) && leftToBuy(it, currentList()) : (!ls.length || asList(it, ls[0])) && leftToBuy(it, ls[0]); }).map(function(it){ var p = pricesOf(it.produto), r = pace(it.compras), es = choiceOf(it, p) || worthOf(it, p, r); return {it:it, r:r, p:es ? [es.y] : p, n:timesOf(it, es), auto:!!(es && es.auto)}; })
    .filter(function(x){ return everything || state.roteiro.escopo !== 'acabando' || (x.r.dias != null && x.r.dias <= 7); });
  return res;
}
function cheapestFor(ys, n){ return ys.reduce(function(m, y){ return !m || costOf(y, n) < costOf(m, n) - 0.004 ? y : m; }, null); }
// O que cada linha custa (o z.v), com um frete por loja: os itens da mesma loja vão num pedido só, e o maior frete deles fica na linha dele
function orderLines(lines){
  var payer = {};
  lines.forEach(function(z){ var m = payer[z.y.id]; if (!m || (z.y.frete || 0) > (m.y.frete || 0)) payer[z.y.id] = z; });
  lines.forEach(function(z){ z.noFrete = !!z.y.frete && payer[z.y.id] !== z; z.v = Math.round((costOf(z.y, z.x.n) - (z.noFrete ? z.y.frete : 0)) * 100) / 100; });
  return lines;
}
function sumOf(lines){ return lines.reduce(function(s, z){ return s + z.v; }, 0); }
function ratesPlan(items, combo, online){
  var pl = {lojas:{}, online:[], fora:[], total:0, cobre:0};
  items.forEach(function(x){
    var store = x.p.filter(function(y){ return !y.online && combo.indexOf(y.id) >= 0; })[0];
    var net = online ? cheapestFor(x.p.filter(function(y){ return y.online; }), x.n) : null;
    if (net && (!store || costOf(net, x.n) < costOf(store, x.n))){ pl.online.push({x:x, y:net}); pl.cobre++; return; }
    if (!store){ pl.fora.push(x); return; }
    (pl.lojas[store.id] = pl.lojas[store.id] || []).push({x:x, y:store, v:costOf(store, x.n)}); pl.total += store.v * x.n; pl.cobre++;
  });
  pl.total += sumOf(orderLines(pl.online));
  pl.total = Math.round(pl.total * 100) / 100;
  pl.ids = Object.keys(pl.lojas).sort(function(a, b){ return storeDist(a) - storeDist(b); });
  pl.dist = pl.ids.reduce(function(s, id){ return s + storeDist(id); }, 0);
  pl.custo = pl.total;  // Só os produtos (o combustível da ida e volta saiu do Roteiro)
  return pl;
}
function bestPlan(a, b){
  if (!b) return true;
  if (a.cobre !== b.cobre) return a.cobre > b.cobre;
  if (Math.abs(a.custo - b.custo) > 0.004) return a.custo < b.custo;
  if (a.ids.length !== b.ids.length) return a.ids.length < b.ids.length;
  return a.dist < b.dist;
}
function plans(items, K, online){
  var note = {};
  items.forEach(function(x){
    var min = (x.p.filter(function(y){ return !y.online; })[0] || {}).v;
    x.p.forEach(function(y){ if (!y.online) note[y.id] = (note[y.id] || 0) + min / y.v; });
  });
  // no máximo 16 lojas candidatas, as que mais aparecem com bom preço
  var ids = Object.keys(note).sort(function(a, b){ return note[b] - note[a]; }).slice(0, 16);
  var byK = [], best = null;
  for (var k = 1; k <= Math.min(K, ids.length); k++){
    var c = [];
    (function goes(ini){
      if (c.length === k){ var pl = ratesPlan(items, c, online); if (bestPlan(pl, best)) best = pl; return; }
      for (var i = ini; i < ids.length; i++){ c.push(ids[i]); goes(i + 1); c.pop(); }
    })(0);
    byK.push({k:k, pl:best});
  }
  if (!byK.length) byK.push({k:0, pl:ratesPlan(items, [], online)});
  return byK;
}
export function economiaPlan(pl){
  var e = 0;
  pl.online.concat.apply(pl.online, pl.ids.map(function(id){ return pl.lojas[id]; })).forEach(function(z){
    var p = z.x.p; e += p.reduce(function(s, y){ return s + costOf(y, z.x.n); }, 0) / p.length - z.v;
  });
  return Math.max(0, Math.round(e * 100) / 100);
}
export function computeRoute(main, everything){
  var ro = state.roteiro, items = routeItems(main, everything), withPrice = items.filter(function(x){ return x.p.length; });
  var out = {itens:items, comPreco:withPrice, semPreco:items.filter(function(x){ return !x.p.length; })};
  if (!withPrice.length) return out;
  var online = state.categorias.indexOf('online') >= 0;
  out.porK = plans(withPrice, ro.paradas, online);
  var max = out.porK[out.porK.length - 1].pl;
  // menos paradas quando a parada a mais economiza pouco; Com o carro, o combustível conta (mais paradas podem custar mais)
  var best = out.porK.filter(function(r){ return r.pl.cobre === max.cobre; }).reduce(function(m, r){ return !m || r.pl.custo < m.custo - 0.004 ? r.pl : m; }, null);
  out.rec = out.porK.filter(function(r){ return r.pl.cobre === max.cobre && r.pl.custo - best.custo < Math.max(5, Math.min(15, best.custo * 0.03)); })[0];
  out.max = max; out.melhor = best;
  var ideal = 0, idealStores = {}, orders = [];
  withPrice.forEach(function(x){
    var y = cheapestFor(x.p.filter(function(z){ return online || !z.online; }), x.n);
    if (!y) return;
    if (y.online) orders.push({x:x, y:y});
    else { ideal += costOf(y, x.n); idealStores[y.id] = 1; }
  });
  out.ideal = {total:Math.round((ideal + sumOf(orderLines(orders))) * 100) / 100, n:Object.keys(idealStores).length};
  return out;
}
function routeLink(ids){
  var home = state.cep ? state.cep + ', Brasil' : '';
  var pts = ids.map(function(id){ var l = STORE[id] || {}; return G[id].nome + (l.endereco ? ', ' + l.endereco : '') + (state.cep ? ', ' + state.cep : ''); });
  var u = 'https://www.google.com/maps/dir/?api=1&travelmode=driving';
  if (home){ u += '&origin=' + encodeURIComponent(home) + '&destination=' + encodeURIComponent(home) + '&waypoints=' + pts.map(encodeURIComponent).join('%7C'); }
  else { u += '&destination=' + encodeURIComponent(pts[pts.length - 1]) + (pts.length > 1 ? '&waypoints=' + pts.slice(0, -1).map(encodeURIComponent).join('%7C') : ''); }
  return u;
}
export function stopsTxt(n){ return n + (n > 1 ? ' paradas' : ' parada'); }
function renderRouteCtrl(){
  var ro = state.roteiro;
  draw(chunks([1, 2, 3, 4].map(function(n){ return html`<button type="button" data-v="${n}" aria-pressed="${ro.paradas === n}">${n}</button>`; })), $('route-stops'));
  draw(chunks([['tudo', 'Lista toda', IC_PICK.lista], ['acabando', 'Acabando', IC_PICK.relogio]].map(function(t){ return html`<button type="button" data-v="${t[0]}" aria-pressed="${ro.escopo === t[0]}">${icPick(t[2])}<span>${t[1]}</span></button>`; })), $('route-scope'));
  var ls = listsOn() ? state.listas : [];
  $('route-lists-g').hidden = !ls.length;
  var sel = routeList();  // Uma lista ou Nenhuma, sem Todas
  draw(!ls.length ? '' : chunks(routeIds().map(function(id){ return html`<button type="button" data-rl="${id}" aria-pressed="${id === sel}">${icPick(icList(id))}<span>${listName(id)}</span></button>`; })), $('route-lists'));
}
// O carrinho de verdade no site da loja (as com busca direta), pelo CEP: em cada parada dessas lojas, o Simular carrinho põe os
// itens da parada no carrinho do site (sem comprar) e mostra o preço de agora, o que está fora do estoque, o frete de entregar e de retirar, o frete
// grátis e as promoções
var CART = {}, simulating = {};  // id da parada -> [{produto, quantidade}]; e as que esperam a resposta do site
var IC_CART = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SHOPPING_CART)}</svg>`;
var IC_MAP = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.MAP)}</svg>`;
export var CART_STORES = [];
export function setCARTSTORES(v) { return (CART_STORES = v); }  // os nomes que o servidor manda (as lojas com o carrinho no site)
function storeCart(id){
  if (MODE !== 'addon' || !state.cep || !G[id]) return false;
  var n = norm(G[id].nome || '');
  return CART_STORES.some(function(name){ var m = norm(name); return m && (n === m || n.indexOf(m + ' ') === 0); });
}
function cartButton(id, its){
  if (!storeCart(id)) return '';
  CART[id] = its.map(function(z){ return {produto: z.x.it.produto, quantidade: z.x.n}; });
  return html`<button type="button" class="ghost big" data-carrinho="${id}" ?disabled=${!!simulating[id]}>${IC_CART}<span>${simulating[id] ? 'Simulando…' : 'Simular carrinho'}</span></button>`;
}
export function purchaseButton(id){
  return html`<button type="button" class="ghost big" data-comprar="${id}"><svg viewBox="0 0 24 24" aria-hidden="true">${IC_BASKET}</svg><span>${
    startedPurchases()[id + '|' + purchaseList()] ? 'Continuar a compra' : 'Comprar agora'}</span></button>`;
}
// a dica do tamanho ou do similar, na parada e no Comprar agora
export function stoppedHint(z, id){
  var e = z.x.it.escolha, mt = e && e.sim || z.x.auto ? null : bestSize(z.x.it, z.x.r, z.x.p);
  return z.x.auto ? z.y.obs + ', o que compensa mais' : e && e.sim && e.rede === id ? 'Similar: ' + e.obs : mt && mt.dica && mt.dica.id === id ? 'Compensa levar ' + mt.dica.txt : '';
}
function htmlCart(j){
  var tot = j.subtotal || 0, h = doMerge(html`<ul class="cart-items">${arr(j.itens).map(function(x){
    return html`<li><span>${x.quantidade > 1 ? x.quantidade + ' × ' : ''}${x.produto}${x.de ? html` <small>de ${brl.format(x.de)}</small>` : ''}</span><span class="num">${brl.format(x.total)}</span></li>`;
  })}</ul><div class="route-total"><span class="lbl">No site</span><span class="via num">${brl.format(tot)}</span></div>`);
  var fr = [];
  if (j.retirada) fr.push('Retirar' + (j.retirada.onde ? ' (' + j.retirada.onde + ')' : '') + ': ' + (j.retirada.preco ? brl.format(j.retirada.preco) : 'grátis'));
  if (j.entrega) fr.push('Entregar: ' + (j.entrega.preco ? brl.format(j.entrega.preco) + ', total de ' + brl.format(tot + j.entrega.preco) : 'grátis'));
  h = doMerge(h, fr.length ? html`<p class="hint">${fr.join(' · ')}</p>` : '');
  h = doMerge(h, j.frete_gratis ? html`<p class="hint">${j.frete_gratis}.</p>` : '');
  h = doMerge(h, arr(j.promocoes).length ? html`<p class="hint">Promoções no carrinho: ${j.promocoes.join('; ')}.</p>` : '');
  h = doMerge(h, arr(j.fora).length ? html`<p class="hint">Fora do estoque agora: ${j.fora.join(', ')}.</p>` : '');
  h = doMerge(h, arr(j.sem_produto).length ? html`<p class="hint">Sem o produto achado no site: ${j.sem_produto.join(', ')}.</p>` : '');
  return h;
}
var CART_READY = {};  // id da parada -> {de: os itens do pedido, j: a resposta} do carrinho que ficou pronto com outra janela aberta
function showCart(j){ openDialog('Carrinho no ' + j.loja, 'roteiro', htmlCart(j), null, true); }
function simulatesCart(id){
  if (simulating[id] || !G[id]) return;
  var asked = JSON.stringify(CART[id]), ready = CART_READY[id];
  delete CART_READY[id];
  if (ready && ready.de === asked){ showCart(ready.j); return; }
  simulating[id] = true; renderItinerary();
  fetch('api/carrinho', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({loja: G[id].nome, itens: CART[id]})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'O site da loja não respondeu. Tente de novo.'); return j; }); })
    .then(function(j){
      if (!DLG){ showCart(j); return; }
      CART_READY[id] = {de:asked, j:j};  // por cima de outra janela, o que se escreve nela sumiria
      toast('O carrinho no ' + j.loja + ' está pronto. Toque em Simular carrinho para ver.');
    })
    .catch(function(e){ toast(errorMsg(e)); })
    .then(function(){ delete simulating[id]; renderItinerary(); });
}
export function renderItinerary(){
  renderRouteCtrl();
  var el = $('route-result'), ofList = purchaseList();
  ITINERARY = null;
  var empty = function(t){ draw(html`${loosePurchases([])}<p class="empty">${t}</p>`, el); };  // A compra começada continua à mão
  if (!state.lista.length) return empty('Adicione itens à lista para montar o roteiro.');
  if (!routeItems().length && state.roteiro.escopo !== 'acabando') return empty(state.lista.some(function(it){ return !ofList || asList(it, ofList); }) ? 'Tudo comprado.' : 'Nenhum item nas listas escolhidas.');
  var c = computeRoute();
  if (!c.itens.length) return empty('Nada acaba nos próximos 7 dias. Escolha "Lista toda" para montar o roteiro com tudo.');
  if (!c.porK) return empty('Os preços aparecem depois da próxima busca. Aí o roteiro fica pronto.');
  var view = c.rec;
  if (routeView != null) c.porK.forEach(function(r){ if (r.k === routeView) view = r; });
  var pl = view.pl, n = pl.ids.length, echo = economiaPlan(pl);
  ITINERARY = {pl:pl, sem:c.semPreco, limite:routeLimit(pl, c.semPreco)};
  var h = doMerge(loosePurchases(pl.ids), html`<div class="route-total"><span class="lbl">Total</span><span class="via num">${brl.format(pl.custo)}</span><span class="route-sub">${
    n ? 'em ' + stopsTxt(n) : 'sem sair de casa'}${pl.online.length && n ? ' + pedido online' : ''}${echo > 0 ? ' · economia de ' + brl.format(echo) + ' sobre o preço médio' : ''}</span></div>`, limitHtml(ITINERARY.limite));
  if (view === c.rec && c.max.ids.length > n && c.max.cobre === pl.cobre){
    var diff = pl.custo - c.max.custo;
    h = doMerge(h, html`<p class="i-note">${'Com ' + stopsTxt(c.max.ids.length) + ' a economia sobe só ' + brl.format(diff) + ', por isso recomendo ' + stopsTxt(n) + '. Compare as opções abaixo.'}</p>`);
  }
  var og = googleOrder(pl.ids), ids = og ? og.ordem.filter(function(id){ return pl.lojas[id]; }) : pl.ids;
  if (ids.length !== pl.ids.length){ ids = pl.ids; og = null; }  // uma loja sem o lugar no mapa fica fora da rota do Google
  var lis = ids.map(function(id, i){
    var its = pl.lojas[id], sub = sumOf(its), l = STORE[id];
    return html`<li class="stop"><div class="stop-h"><span class="stop-n">${i + 1}</span><b>${G[id].nome}</b><span class="chip">${G[id].singular}</span><span class="sub num">${ROUTE_LIST[id] ? cartTxt(id) + ' · ' : l && l.distancia_km != null ? km(l.distancia_km) + ' · ' : ''}${brl.format(sub)}</span></div><ul
      >${its.map(function(z){
        var hint = stoppedHint(z, id);
        return html`<li><span>${z.x.n > 1 ? z.x.n + ' × ' : ''}${z.x.it.produto}${hint ? html`<small class="r-tip">${hint}</small>` : ''}${watchedHtml(z.x.it.produto, id)}</span><span class="num">${brl.format(z.v)}${z.y.clube ? html` <small>clube</small>` : ''}${z.y.desc ? html` <small>−${pctTxt(z.y.desc)}%</small>` : ''}</span></li>`;
      })}</ul><div class="row-form cart-row">${purchaseButton(id)}${cartButton(id, its)}</div></li>`;
  });
  var byNet = {};  // um laço, não o Object.groupBy: num WebView antigo ele não existe
  pl.online.forEach(function(z){ (byNet[z.y.id] = byNet[z.y.id] || []).push(z); });
  Object.keys(byNet).forEach(function(id){
    var its = byNet[id], sub = sumOf(its), dueDate = Math.max.apply(null, its.map(function(z){ return z.y.prazo || 0; }));
    lis.push(html`<li class="stop"><div class="stop-h"><span class="chip">Online</span><b>${G[id].nome}</b><span class="sub num">${dueDate ? 'chega em ' + dueDate + (dueDate > 1 ? ' dias' : ' dia') + ' · ' : ''}${brl.format(sub)}</span></div><ul
      >${its.map(function(z){ return html`<li><span>${z.x.n > 1 ? z.x.n + ' × ' : ''}${z.x.it.produto}${watchedHtml(z.x.it.produto, id)}</span><span class="num">${brl.format(z.v)}${z.y.carrinho ? ' + frete' : z.noFrete ? ' no mesmo frete' : z.y.frete ? ' c/ frete' : ''}</span></li>`; })}</ul></li>`);
  });
  h = doMerge(h, html`<ol class="stops">${lis}</ol>`);
  h = doMerge(h, n ? [og ? html`<p class="hint">Ordem pelo ${og.credito ? 'TomTom' : 'Google'}, de carro: ${km(og.km)} e ${minTxt(og.min)}, ida e volta.${og.credito ? ` ${og.credito}` : ''}</p>` : '',
    ROUTES_ERROR ? html`<p class="hint">${ROUTES_ERROR}</p>` : '',
    html`<div class="row-form route-row"><a class="ghost big" href="${routeLink(ids)}" target="_blank" rel="noopener">${IC_MAP}<span>Abrir rota no Maps</span></a></div>`] : '');
  function noPriceBlock(title, items){
    if (!items.length) return '';
    var qtyCount = items.length + (items.length === 1 ? ' item' : ' itens');
    return html`<details class="route-notice" ?open=${live(false)}><summary><svg
      class="ra-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CIRCLE_ALERT)}</svg><span
      class="ra-t">${title}</span><span
      class="ra-n num">${qtyCount}</span><svg
      class="ra-ch" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_DOWN)}</svg></summary
      ><ul class="route-notice-list">${
      items.map(function(x){ return html`<li>${x.n > 1 ? x.n + ' × ' : ''}${x.it.produto}</li>`; })}</ul
      ></details>`;
  }
  h = doMerge(h, noPriceBlock('Sem preço nas lojas deste roteiro', pl.fora));
  h = doMerge(h, noPriceBlock('Sem preço em nenhuma loja', c.semPreco));
  var seenItems = {}, ops = [];
  c.porK.forEach(function(r){
    var keyP = r.pl.ids.toSorted().join('|') + '#' + r.pl.online.length;
    if (seenItems[keyP]) return; seenItems[keyP] = 1;
    var m = r.pl.ids.length, missing = c.comPreco.length - r.pl.cobre;
    ops.push(html`<li><button type="button" class="route-op" data-rotk="${r.k}" aria-pressed="${r === view}"><span><svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">${m ? T_IC.pin : IC_PICK.online}</svg>${m ? stopsTxt(m) : 'Só online'}${r === c.rec ? ' · recomendado' : ''}</span><span class="num">${brl.format(r.pl.custo)}${missing ? ' · sem ' + missing + (missing > 1 ? ' itens' : ' item') : economiaPlan(r.pl) > 0 ? ' · economia de ' + brl.format(economiaPlan(r.pl)) : ''}</span></button></li>`);
  });
  h = doMerge(h, (ops.length > 1) ? html`<div class="group"><h3>Compare</h3><ul class="route-ops">${ops}</ul></div>` : '');
  h = doMerge(h, (c.ideal.n > n && c.ideal.total < pl.total - 0.004) ? html`<p class="hint">Sem limite de paradas: ${c.ideal.n} lojas, ${brl.format(c.ideal.total)}.</p>` : '');
  draw(h, el); groupIcons(el);
}
$('route-stops').addEventListener('click', function(e){ var b = e.target.closest('button'); if (!b) return; state.roteiro.paradas = Number(b.dataset.v); routeView = null; save(); renderItinerary(); renderHero(); });
$('route-scope').addEventListener('click', function(e){ var b = e.target.closest('button'); if (!b) return; state.roteiro.escopo = b.dataset.v; routeView = null; save(); renderItinerary(); renderHero(); });
// a lista do roteiro: uma lista pronta ou Nenhuma (os itens sem lista), uma escolha só; sem Todas. Sem escolha guardada, a lista aberta na Minha
// lista, ou a primeira
function routeIds(){ return state.listas.map(function(l){ return l.id; }).concat(hasNone() ? [NONE_OF_THEM] : []); }
function routeList(){
  var ids = routeIds(), r = state.roteiro.listas[0];
  return ids.indexOf(r) >= 0 ? r : currentList() || ids[0];
}
$('route-lists').addEventListener('click', function(e){
  var b = e.target.closest('[data-rl]'); if (!b || !b.dataset.rl) return;
  state.roteiro.listas = [b.dataset.rl];
  routeView = null; save(); renderItinerary();
});
$('route-result').addEventListener('click', function(e){ var c = e.target.closest('[data-carrinho]'); if (c) return simulatesCart(c.dataset.carrinho); var cp = e.target.closest('[data-comprar]'); if (cp) return openPurchase(cp.dataset.comprar); if (e.target.closest('#route-later')) return openLater(); var b = e.target.closest('[data-rotk]'); if (!b) return; routeView = Number(b.dataset.rotk); renderItinerary(); });

/* =====: o Comprar agora de cada parada: a lista daquela loja numa tela só, para marcar com uma mão. O que está marcado fica neste aparelho, por
   loja e lista, até 12 horas depois do último toque: a tela pode fechar e a conexão cair. O Terminar é o Comprei hoje dos marcados, com o Desfazer
   (que devolve a compra como estava) e o Quanto pagou?. */
export var IC_BASKET = desenhoSvg(icons.SHOPPING_BASKET);
export var ITINERARY = null, PURCHASE = null, PURCHASE_MS = 12 * 3600000, purchaseT = null;
export function setPurchaseT(v) { return (purchaseT = v); }
export function setPURCHASE(v) { return (PURCHASE = v); }  // ROT: o que o Roteiro mostra, {pl, sem: os itens sem preço}
export function purchaseList(){ return listsOn() && state.listas.length ? routeList() : ''; }
// {'<loja>|<lista>': {loja, nome, lista, em, itens:[{k, n (o nome), q, v (o preço de cada um; 0: sem), d (a dica)}], ok:[k, na ordem dos toques]}}
export function startedPurchases(){
  var g = ui.compras && typeof ui.compras === 'object' ? ui.compras : {}, out = {};
  Object.keys(g).forEach(function(k){ var c = g[k]; if (c && arr(c.ok).length && arr(c.itens).length && Date.now() - Number(c.em) < PURCHASE_MS) out[k] = c; });
  return out;
}
export function storePurchase(c){
  ui.compras = startedPurchases();
  if (c.ok.length) ui.compras[c.chave] = {loja:c.loja, nome:c.nome, lista:c.lista, em:Date.now(), itens:c.itens, ok:c.ok.slice()};
  else delete ui.compras[c.chave];
  saveUI();
}
// o que o roteiro compra em mercado (o remédio e a ração têm outra categoria no GerencIA) contra o que sobra do limite; null: sem o que dizer
function routeLimit(pl, without){
  if (!state.repor.limite) return null;
  asksLimit();
  var l = limitOf(); if (!l || !(l.limite > 0) || !l.ate) return null;
  var its = [], everything = 0;
  pl.ids.forEach(function(id){ everything += pl.lojas[id].length; if (catOf(id) === 'mercados') its = its.concat(pl.lojas[id]); });
  pl.online.forEach(function(z){ everything++; if (['farmacias', 'petshops'].indexOf(departmentOf(z.x.it.produto)) < 0) its.push(z); });
  if (!its.length) return null;
  var n = pl.fora.concat(without).filter(function(x){ return ['farmacias', 'petshops'].indexOf(departmentOf(x.it.produto)) < 0; }).length;
  var cent = function(v){ return Math.round(v * 100) / 100; }, totalVal = cent(sumOf(its)), leftover = cent(l.limite - l.gasto);
  return {nome:l.nome, ate:l.ate, sobra:leftover, soma:totalVal, passa:cent(totalVal - leftover), so:its.length === everything, sem:n, itens:its};
}
function limitHtml(l){
  if (!l) return '';
  var until = ' até ' + brDate(l.ate) + '. ', ofIt = (l.so ? 'Esta lista dá ' : 'No mercado, esta lista dá ') + brl.format(l.soma), without = l.sem ? (l.sem === 1 ? ' 1 item sem preço fica' : ' ' + l.sem + ' itens sem preço ficam') + ' fora da conta.' : '';
  if (l.passa < 0.005) return html`<p class="hint route-fits" id="route-limit">${l.nome + ': sobram ' + brl.format(l.sobra) + ' do limite' + until + ofIt + ' e cabe.' + without}</p>`;
  return html`<div class="route-notice" id="route-limit"><div class="route-notice ra-line"><svg class="ra-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CIRCLE_ALERT)}</svg><span class="ra-t">${
    l.sobra > 0 ? 'Passa ' + brl.format(l.passa) + ' do limite do mês' : 'O limite do mês já ' + (l.sobra < 0 ? 'passou' : 'acabou')}</span></div><div class="route-notice-actions"><p class="route-lim-t">${
    l.nome + ': ' + (l.sobra > 0 ? 'sobram ' + brl.format(l.sobra) : l.sobra < 0 ? brl.format(-l.sobra) + ' acima' : 'nada sobra') + until + ofIt + '.' + without}</p><div
    class="row-form"><button type="button" class="ghost big" id="route-later">${icPick(IC_PICK.relogio)}<span>Deixar para depois</span></button></div></div></div>`;
}
