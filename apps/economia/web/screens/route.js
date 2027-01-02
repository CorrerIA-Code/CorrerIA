/* O roteiro das compras. */
import { lookAheadDay } from "../helpers/next-trip.js";
import { pace } from "../helpers/pace.js";
import { waitingHtml, agendaButton } from "./after-purchase.js";
import { sendButton } from "./send-list.js";
import { hoursNotice } from "../components/store-calls.js";
import { viaHtml, weightHtml, stopCard } from "./route-stop.js";
import { moneyHtml } from "./route-money.js";
import { reaches, within, wayOf } from "../helpers/travel.js";
import { usualOfList, usualStops } from "../helpers/usual-store.js";
import { wayNow, routeLists, inLists, isLeftForLater, timesInLists, takesCommon, trip, purchaseList, renderRouteCtrl } from "./route-prep.js";
import { amountBefore, priceTimes } from "../helpers/how-much.js";
import { forNow } from "../helpers/item-wait.js";
import { CART_STORES, SAVED_YES, SIMILAR_ONES } from "../core/server-data.js";
import { asList, currentList } from "../helpers/lists.js";
import { togglesChoice } from "./list-events.js";
import { packOffer, packTaken } from "../components/pack-offer.js";
import { takeOf, plansOf, recommended } from "../helpers/shopping-account.js";
import { isRunningOut } from "../helpers/running-out.js";
import { errorMsg, toast, sendJson, getJson } from "../api/server.js";
import { IC_PICK, icPick, drawIcon } from "../components/icons.js";
import { T_IC, groupIcons } from "../components/title-icons.js";
import { DLG, openDialog } from "../components/window.js";
import { arr, brl, $ } from "../core/boot.js";
import { G, STORE, MODE, state, example, ui, D, FAIR } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { routeVoucher, voucherPasses, voucherSaid } from "../helpers/vouchers.js";
import { brDate, todayISO, km, norm } from "../helpers/format.js";
import { catOf, orderLines, pricesOf, departmentOf, sumOf, oneDraw, costOf } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, doMerge, live } from "../shared/lit.js";
import { bestSize } from "./compare.js";
import { toBuy } from "./lists.js";
import { renderDeals } from "./offers.js";
import { openLater } from "./restock.js";
import { limitOf, asksLimit } from "./settings-extras.js";
import { openPurchase, loosePurchases } from "./shopping.js";
import { swapsButton } from "./save-more.js";
import { nextTierTxt } from "../helpers/price-tiers.js";

// ===== Roteiro de compras: em até N lojas, onde comprar cada item =====
export var routeView = null;
export function setRouteView(v) { return (routeView = v); }  // plano que a pessoa tocou para ver (null = o recomendado)
// De carro: a ida da casa a cada loja, pelo Google, e a melhor ordem do Roteiro, pelo TomTom ou pelo Google
export var ROUTE_LIST = {}, ROUTES_ENABLED = false, ROUTES_ERROR = '', ROUTE_ROT = {};
export function loadsRoutes(){
  if (MODE !== 'addon' || example) return;
  getJson('api/rotas', '').then(function(j){
    if (!j) return;
    ROUTE_LIST = j.lojas || {}; ROUTES_ENABLED = !!j.ligado; ROUTES_ERROR = j.erro || ''; ROUTE_ROT = {};
    var st = $('g-routes-st'); st.textContent = ROUTES_ERROR; st.hidden = !ROUTES_ERROR || !!j.tomtom;
    renderItinerary(); renderDeals();
  }).catch(function(){});
}
function minTxt(m){ return m < 60 ? m + ' min' : Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + String(m % 60).padStart(2, '0') : ''); }
function cartTxt(id){ var r = wayNow() === 'carro' && ROUTE_LIST[id]; return r ? km(r.km) + ' · ' + minTxt(r.min) + ' de carro' : ''; }
export function storeDist(id){ var r = ROUTE_LIST[id], l = STORE[id]; return r ? r.km : l && l.distancia_km != null ? l.distancia_km : 5; }
// a melhor ordem pelo TomTom ou pelo Google (um pedido por conjunto de lojas; o servidor guarda por 30 dias); sem ela, da mais perto
function googleOrder(ids){
  if (ids.length < 2 || !ROUTES_ENABLED || ROUTES_ERROR || MODE !== 'addon' || example) return null;
  var k = ids.toSorted().join('|'), r = ROUTE_ROT[k];
  if (r === undefined){
    ROUTE_ROT[k] = 'pede';
    sendJson('api/rotas/roteiro', {ids:ids}, '')
      .then(function(j){ ROUTE_ROT[k] = j && arr(j.ordem).length ? j : null; if (j && j.erro){ ROUTES_ERROR = j.erro; } renderItinerary(); })
      .catch(function(){ ROUTE_ROT[k] = null; });
    return null;
  }
  return r && r !== 'pede' ? r : null;
}
// o que é para comprar agora (o item-wait.js): fora o que já está em casa, o que espera e o da feira, que não tem preço
export function leftToBuy(it){ return forNow(it) && it.setor !== FAIR; }
// principal: os da lista aberta (o cupom do Início); senão, os das listas escolhidas no Roteiro (nenhuma: todos)
function routeItems(main, everything, without){
  var ls = routeLists();
  var res = state.lista.filter(function(it){ return main ? toBuy(it) && leftToBuy(it) : inLists(it, ls) && leftToBuy(it) && !isLeftForLater(it); })
    .filter(function(it){ return arr(without).indexOf(norm(it.produto)) < 0; })
    .map(function(it){ return Object.assign(main ? takeOf(it) : takeForRoute(it, ls), {r:pace(it)}); })
    .filter(function(x){ return everything || state.roteiro.escopo !== 'acabando' || isRunningOut(x.it, x.r); });
  return main ? res : inReach(whereVoucherPasses(res));
}
// na ida de hoje: a embalagem comum no lugar da grande (o Quanto tenho hoje) e a quantidade de cada lista marcada
// só as lojas onde passa o vale escolhido na Preparação
function whereVoucherPasses(items){
  var v = routeVoucher(); if (!v) return items;
  return items.map(function(x){ var p = x.p.filter(function(y){ return voucherPasses(y.id, v); }), y = p[0] || null; return Object.assign({}, x, {p:p, y:y, v:y ? costOf(y, x.n) : 0}); });
}
function takeForRoute(it, ls){
  var times = timesInLists(it, ls), v = routeVoucher(), as = takesCommon(it) || v && it.escolha && !voucherPasses(it.escolha.rede, v) ? Object.assign({}, it, {escolha:undefined}) : it;
  if (times < 2) return Object.assign(takeOf(as), {it:it});
  var n = Math.min(99, priceTimes(as) * times), x = takeOf(Object.assign({}, as, {quanto:undefined, qtd:n}));
  return Object.assign(x, {it:it, somado:times});
}
// sem carro, só as lojas aonde dá para ir; a escolhida pela pessoa fica
function inReach(items){
  var way = wayNow(), at = {}; if (way === 'carro') return items;
  items.forEach(function(x){ if (!x.es) x.p.forEach(function(y){ if (!y.online) at[y.id] = storeDist(y.id); }); });
  var ok = within(at, way);
  return items.map(function(x){
    if (x.es) return x;
    var p = x.p.filter(function(y){ return y.online || ok.indexOf(y.id) >= 0; }), y = p[0] || null;
    return Object.assign({}, x, {p:p, y:y, v:y ? costOf(y, x.n) : 0});
  });
}
// Quanto esta compra economiza contra o preço médio de cada item: o único número de economia da tela, no cupom e aqui
export function economiaPlan(pl){
  // As outras lojas de cada item pagam um frete só também, e o pedido que o plano já faz nelas conta
  var lines = pl.online.concat.apply(pl.online, pl.ids.map(function(id){ return pl.lojas[id]; })), other = [], e = 0;
  lines.forEach(function(z){ z.x.p.forEach(function(y){ if (y !== z.y) other.push({x:z.x, y:y, n:z.x.p.length}); }); });
  orderLines(lines.map(function(z){ return {x:z.x, y:z.y}; }).concat(other));
  lines.forEach(function(z){ e += z.v / z.x.p.length - z.v; });
  other.forEach(function(o){ e += o.v / o.n; });
  return Math.max(0, Math.round((e + pl.desconto) * 100) / 100);
}
// O Roteiro é pedido duas vezes a cada toque (aqui e no cupom): fica guardado até a lista, os preços ou as escolhas mudarem
var ROUTES_KEPT = {}, KEPT_OF = [];
export function computeRoute(main, everything, without){
  if (state.roteiro.escopo === 'acabando') return countsRoute(main, everything, without);  // quem está acabando muda também com o InventarIA
  var of = [D, D && D.lista, state, state.lista, SIMILAR_ONES, SAVED_YES, ROUTE_LIST, todayISO(), currentList(), JSON.stringify(state), JSON.stringify(ui.ida)], k = JSON.stringify([!!main, !!everything, arr(without)]);
  if (of.some(function(v, i){ return v !== KEPT_OF[i]; })){ KEPT_OF = of; ROUTES_KEPT = {}; }
  return ROUTES_KEPT[k] = ROUTES_KEPT[k] || countsRoute(main, everything, without);
}
function countsRoute(main, everything, without){
  var ro = state.roteiro, items = routeItems(main, everything, without), withPrice = items.filter(function(x){ return x.p.length; });
  var out = {itens:items, comPreco:withPrice, semPreco:items.filter(function(x){ return !x.p.length; })};
  if (!withPrice.length) return out;
  var online = state.categorias.indexOf('online') >= 0;
  out.porK = plansOf(withPrice, ro.paradas, online, storeDist, main ? [] : trip().passo);
  out.rec = recommended(out.porK);
  out.max = out.porK[out.porK.length - 1].pl;
  var ideal = withPrice.map(function(x){ return {x:x, y:x.p.filter(function(z){ return online || !z.online; })[0]}; }).filter(function(z){ return z.y; }), idealStores = {};
  ideal.forEach(function(z){ if (!z.y.online) idealStores[z.y.id] = 1; });
  out.ideal = {total:sumOf(orderLines(ideal)), n:Object.keys(idealStores).length};
  return out;
}
function routeLink(ids){
  var home = state.cep ? state.cep + ', Brasil' : '';
  var pts = ids.map(function(id){ var l = STORE[id] || {}; return G[id].nome + (l.endereco ? ', ' + l.endereco : '') + (state.cep ? ', ' + state.cep : ''); });
  var u = 'https://www.google.com/maps/dir/?api=1&travelmode=' + wayOf(wayNow())[4];
  if (home){ u += '&origin=' + encodeURIComponent(home) + '&destination=' + encodeURIComponent(home) + '&waypoints=' + pts.map(encodeURIComponent).join('%7C'); }
  else { u += '&destination=' + encodeURIComponent(pts[pts.length - 1]) + (pts.length > 1 ? '&waypoints=' + pts.slice(0, -1).map(encodeURIComponent).join('%7C') : ''); }
  return u;
}
/* Quanto dá a compra numa loja, já com o cupom da compra toda */
export function stopSum(pl, id, its){ var c = pl.cupons[id]; return Math.round((sumOf(its) - (c ? c.vale : 0)) * 100) / 100; }
export function stopsTxt(n){ return n + (n > 1 ? ' paradas' : ' parada'); }
// O carrinho de verdade no site da loja (as com busca direta), pelo CEP: em cada parada dessas lojas, o Simular carrinho põe os
// itens da parada no carrinho do site (sem comprar) e mostra o preço de agora, o que está fora do estoque, o frete de entregar e de retirar, o frete
// grátis e as promoções
var CART = {}, simulating = {};  // id da parada -> [{produto, quantidade}]; e as que esperam a resposta do site
var IC_CART = drawIcon(icons.SHOPPING_CART);
var IC_MAP = drawIcon(icons.MAP);
function storeCart(id){
  if (MODE !== 'addon' || !state.cep || !G[id]) return false;
  var n = norm(G[id].nome || '');
  return CART_STORES.some(function(name){ var m = norm(name); return m && (n === m || n.indexOf(m + ' ') === 0); });
}
export function cartButton(id, its){
  if (!storeCart(id)) return '';
  CART[id] = its.map(function(z){ return {produto: z.x.it.produto, quantidade: z.x.n}; });
  return html`<button type="button" class="ghost big" data-carrinho="${id}" ?disabled=${!!simulating[id]}>${IC_CART}<span>${simulating[id] ? 'Simulando…' : 'Simular carrinho'}</span></button>`;
}
export function purchaseButton(id){
  return html`<button type="button" class="ghost big" data-comprar="${id}">${drawIcon(IC_BASKET)}<span>${
    startedPurchases()[id + '|' + purchaseList()] ? 'Continuar a compra' : 'Comprar agora'}</span></button>`;
}
// a dica do tamanho ou do similar, no Comprar agora
export function stoppedHint(z, id){
  var e = z.x.it.escolha;
  if (z.x.es) return e.sim ? 'Similar: ' + e.obs : e.q ? z.x.es.emb : '';
  var dc = packTip(z.x);
  return dc && dc.id === id ? 'Compensa levar ' + dc.txt : nextTierTxt(z.y, z.x.n);
}
// embaixo do item: a embalagem que compensa, para quem quiser, ou a que a pessoa escolheu
export function packRow(z){ var row = packOffer(z.x, packTip(z.x)) || packTaken(z.x); return row && html`<li class="pack-row">${row}</li>`; }
function packTip(x){ var mt = x.es ? null : bestSize(x.it, x.r, pricesOf(x.it.produto, x.n)); return mt && mt.principal ? mt.dica : null; }
function htmlCart(j){
  var tot = j.subtotal || 0, h = doMerge(html`<ul class="cart-items">${arr(j.itens).map(function(x){
    return html`<li><span>${x.quantidade > 1 ? x.quantidade + ' × ' : ''}${x.produto}${x.de ? html` <small>de ${brl.format(x.de)}</small>` : ''}</span><span class="num">${brl.format(x.total)}</span></li>`;
  })}</ul><div class="route-total"><span class="lbl">No site</span><span class="via num">${brl.format(tot)}</span></div>`);
  var fr = [];
  if (j.retirada) fr.push('Retirar' + (j.retirada.onde ? ' (' + j.retirada.onde + ')' : '') + ': ' + (j.retirada.preco ? brl.format(j.retirada.preco) : 'grátis'));
  if (j.entrega) fr.push('Entregar: ' + (j.entrega.preco ? brl.format(j.entrega.preco) + ', total de ' + brl.format(tot + j.entrega.preco) : 'grátis'));
  h = doMerge(h, fr.length ? html`<p class="hint">${fr.join(' · ')}</p>` : '');
  h = doMerge(h, arr(j.sem_entrega).length ? html`<p class="hint">Não entrega no seu endereço: ${j.sem_entrega.join(', ')}.</p>` : '');
  h = doMerge(h, j.frete_gratis ? html`<p class="hint">${j.frete_gratis}.</p>` : '');
  h = doMerge(h, arr(j.promocoes).length ? html`<p class="hint">Promoções no carrinho: ${j.promocoes.join('; ')}.</p>` : '');
  h = doMerge(h, arr(j.fora).length ? html`<p class="hint">Fora do estoque agora: ${j.fora.join(', ')}.</p>` : '');
  h = doMerge(h, arr(j.sem_produto).length ? html`<p class="hint">Sem o produto achado no site: ${j.sem_produto.join(', ')}.</p>` : '');
  var isWeb = function(u){ return /^https:\/\//.test(u || '') ? u : ''; }, site = isWeb(j.site), ready = isWeb(j.carrinho_pronto);
  return doMerge(h, site ? html`<p class="hint">O EconomIA não compra: entre na sua conta, confira e pague lá.</p><div class="row-form window-actions"><a class="ghost big" href="${site}" target="_blank" rel="noopener">${icPick(T_IC.pin)}<span>Só abrir o site</span></a>${
    ready ? html`<a class="btn" href="${ready}" target="_blank" rel="noopener">${IC_CART}<span>Abrir com tudo no carrinho</span></a>` : ''}</div>` : '');
}
var CART_READY = {};  // id da parada -> {de: os itens do pedido, j: a resposta} do carrinho que ficou pronto com outra janela aberta
function showCart(j){ openDialog('Carrinho no ' + j.loja, 'roteiro', htmlCart(j), null, true); }
function simulatesCart(id){
  if (simulating[id] || !G[id]) return;
  var asked = JSON.stringify(CART[id]), ready = CART_READY[id];
  delete CART_READY[id];
  if (ready && ready.de === asked){ showCart(ready.j); return; }
  simulating[id] = true; renderItinerary();
  sendJson('api/carrinho', {loja: G[id].nome, itens: CART[id]}, 'O site da loja não respondeu. Tente de novo.')
    .then(function(j){
      if (!DLG){ showCart(j); return; }
      CART_READY[id] = {de:asked, j:j};  // por cima de outra janela, o que se escreve nela sumiria
      toast('O carrinho no ' + j.loja + ' está pronto. Toque em Simular carrinho para ver.');
    })
    .catch(function(e){ toast(errorMsg(e)); })
    .then(function(){ delete simulating[id]; renderItinerary(); });
}
function usualListHtml(){ var u = usualOfList(); return u ? html`<p class="i-note num">Nos últimos três meses, a loja que mais vezes teve o menor preço dos seus itens foi ${u.loja}: ${u.vezes} de ${u.de}.</p>` : ''; }
// O plano com o item sem preço na loja em que ele costuma sair mais barato (o costuma: {loja: [{x, u}]}), que pode ser uma parada a mais
function withUsual(c, pl){
  var there = usualStops(c.semPreco, pl.ids, state.roteiro.paradas, function(id){ return reaches(storeDist(id), wayNow()); }), more = Object.keys(there).filter(function(id){ return pl.ids.indexOf(id) < 0; }), stores = Object.assign({}, pl.lojas);
  more.forEach(function(id){ stores[id] = []; });
  return Object.assign({}, pl, {costuma:there, ids:pl.ids.concat(more), lojas:stores});
}
// O plano que fica na tela: o que a pessoa tocou ou o recomendado
function viewOf(c){ return c.porK.filter(function(r){ return r.k === routeView; })[0] || c.rec; }
// O limite do mercado sem estes itens (os nomes): a conta do Roteiro outra vez. Tirar só o valor da linha tirava junto o frete que os outros da loja
// ainda pagam
export function limitWithout(names){
  var c = computeRoute(false, false, names);
  return c.porK ? routeLimit(viewOf(c).pl, c.semPreco) : null;
}
export function renderItinerary(){ oneDraw(drawItinerary); }
function drawItinerary(){
  renderRouteCtrl();
  var el = $('route-result'), ofList = purchaseList();
  ITINERARY = null;
  var empty = function(t){ draw(html`${waitingHtml()}${loosePurchases([])}<p class="empty">${t}</p>`, el); };  // A compra começada continua à mão
  if (!state.lista.length) return empty('Adicione itens à lista para montar o roteiro.');
  if (!routeItems().length && state.roteiro.escopo !== 'acabando') return empty(state.lista.some(function(it){ return !ofList || asList(it, ofList); }) ? 'Tudo comprado.' : 'Nenhum item nas listas escolhidas.');
  var c = computeRoute();
  if (!c.itens.length) return empty('Nada acaba ' + (lookAheadDay() ? 'antes da compra de ' + brDate(lookAheadDay()) : 'nos próximos 7 dias') + '. Escolha "Lista toda" para montar o roteiro com tudo.');
  if (!c.porK && routeVoucher()) return empty('Nenhuma loja onde passa o ' + voucherSaid(routeVoucher()) + ' tem preço destes itens. Marque outras em Mais › Lojas, ou troque em Preparação.');
  if (!c.porK) return empty('Os preços aparecem depois da próxima busca. Aí o roteiro fica pronto.');
  var view = viewOf(c), pl = withUsual(c, view.pl), n = view.pl.ids.length, echo = economiaPlan(pl), left = pl.fora.length + c.semPreco.length;
  ITINERARY = {pl:pl, sem:c.semPreco, limite:routeLimit(pl, c.semPreco)};
  var h = doMerge(waitingHtml(), loosePurchases(pl.ids), html`<div class="route-total"><span class="lbl">Total</span><span class="via num">${brl.format(pl.total)}</span><span class="route-sub">${
    n ? 'em ' + stopsTxt(n) : 'sem sair de casa'}${pl.online.length && n ? ' + pedido online' : ''}${echo > 0 ? ' · economia de ' + brl.format(echo) + ' sobre o preço médio' : ''}${left ? html`<span class="route-left">${left === 1 ? 'Falta 1 item, sem preço, nesta conta' : 'Faltam ' + left + ' itens, sem preço, nesta conta'}</span>` : ''}</span></div>`, html`<div class="row-form route-save">${swapsButton()}</div>`, limitHtml(ITINERARY.limite), hoursNotice(pl.ids), moneyHtml(c, pl), viaHtml(c, view), weightHtml(c), usualListHtml());
  if (view === c.rec && c.max.ids.length > n && c.max.cobre === pl.cobre){
    var diff = pl.total - c.max.total;
    h = doMerge(h, html`<p class="i-note">${'Com ' + stopsTxt(c.max.ids.length) + ' a economia sobe só ' + brl.format(diff) + ', por isso recomendo ' + stopsTxt(n) + '. Compare as opções abaixo.'}</p>`);
  }
  var og = wayNow() === 'carro' && !trip().passo.length ? googleOrder(pl.ids) : null, ids = og ? og.ordem.filter(function(id){ return pl.lojas[id]; }) : pl.ids;
  if (ids.length !== pl.ids.length){ ids = pl.ids; og = null; }  // uma loja sem o lugar no mapa fica fora da rota do Google
  var lis = ids.map(function(id, i){ return stopCard(pl, id, i + 1, pl.lojas[id], [cartTxt(id) || (STORE[id] && STORE[id].distancia_km != null ? km(STORE[id].distancia_km) : '')]); });
  var byNet = {};  // um laço, não o Object.groupBy: num WebView antigo ele não existe
  pl.online.forEach(function(z){ (byNet[z.y.id] = byNet[z.y.id] || []).push(z); });
  Object.keys(byNet).forEach(function(id){
    var dueDate = Math.max.apply(null, byNet[id].map(function(z){ return z.y.prazo || 0; }));
    lis.push(stopCard(pl, id, 0, byNet[id], [dueDate ? 'chega em ' + dueDate + (dueDate > 1 ? ' dias' : ' dia') : '']));
  });
  h = doMerge(h, html`<ol class="stops">${lis}</ol>`);
  h = doMerge(h, pl.ids.length ? [og ? html`<p class="hint">Ordem pelo ${og.credito ? 'TomTom' : 'Google'}, de carro: ${km(og.km)} e ${minTxt(og.min)}, ida e volta.${og.credito ? ` ${og.credito}` : ''}</p>` : '',
    ROUTES_ERROR ? html`<p class="hint">${ROUTES_ERROR}</p>` : '',
    html`<div class="row-form route-row"><a class="ghost big" href="${routeLink(ids)}" target="_blank" rel="noopener">${IC_MAP}<span>Abrir rota no Maps</span></a>${sendButton('')}${agendaButton(ids)}</div>`] : '');
  function noPriceBlock(title, items){
    if (!items.length) return '';
    var qtyCount = items.length + (items.length === 1 ? ' item' : ' itens');
    return html`<details class="route-notice" ?open=${live(false)}><summary>${drawIcon(icons.CIRCLE_ALERT, 'ra-ic')}<span
      class="ra-t">${title}</span><span
      class="ra-n num">${qtyCount}</span>${drawIcon(icons.CHEVRON_DOWN, 'ra-ch')}</summary
      ><ul class="route-notice-list">${
      items.map(function(x){ return html`<li>${amountBefore(x.it, x.n)}${x.it.produto}</li>`; })}</ul
      ></details>`;
  }
  h = doMerge(h, noPriceBlock('Sem preço nas lojas deste roteiro', pl.fora));
  var placed = [].concat.apply([], Object.keys(pl.costuma).map(function(id){ return pl.costuma[id].map(function(z){ return z.x; }); }));
  h = doMerge(h, noPriceBlock(routeVoucher() ? 'Sem preço onde passa o ' + voucherSaid(routeVoucher()) : 'Sem preço em nenhuma loja', c.semPreco.filter(function(x){ return placed.indexOf(x) < 0; })));
  var seenItems = {}, ops = [];
  c.porK.forEach(function(r){
    var keyP = r.pl.ids.toSorted().join('|') + '#' + r.pl.online.length;
    if (seenItems[keyP]) return; seenItems[keyP] = 1;
    var m = r.pl.ids.length, missing = c.comPreco.length - r.pl.cobre;
    ops.push(html`<li><button type="button" class="route-op" data-rotk="${r.k}" aria-pressed="${r === view}"><span>${drawIcon(m ? T_IC.pin : IC_PICK.online, 'b-ic')}${m ? stopsTxt(m) : 'Só online'}${r === c.rec ? ' · recomendado' : ''}</span><span class="num">${brl.format(r.pl.total)}${missing ? ' · sem ' + missing + (missing > 1 ? ' itens' : ' item') : economiaPlan(r.pl) > 0 ? ' · economia de ' + brl.format(economiaPlan(r.pl)) : ''}</span></button></li>`);
  });
  h = doMerge(h, (ops.length > 1) ? html`<div class="group route-compare"><h3>Compare</h3><ul class="route-ops">${ops}</ul></div>` : '');
  h = doMerge(h, (c.ideal.n > n && c.ideal.total < pl.total - 0.004) ? html`<p class="hint">Sem limite de paradas: ${c.ideal.n} lojas, ${brl.format(c.ideal.total)}.</p>` : '');
  draw(h, el); groupIcons(el);
}
$('route-result').addEventListener('click', function(e){ var esc = e.target.closest('[data-esc-i], [data-desescolher]'); if (esc) return togglesChoice(esc.dataset); var c = e.target.closest('[data-carrinho]'); if (c) return simulatesCart(c.dataset.carrinho); var cp = e.target.closest('[data-comprar]'); if (cp) return openPurchase(cp.dataset.comprar); if (e.target.closest('#route-later')) return openLater(); var b = e.target.closest('[data-rotk]'); if (!b) return; routeView = Number(b.dataset.rotk); renderItinerary(); });

/* =====: o Comprar agora de cada parada: a lista daquela loja numa tela só, para marcar com uma mão. O que está marcado fica neste aparelho, por
   loja e lista, até 12 horas depois do último toque: a tela pode fechar e a conexão cair. O Terminar é o Comprei hoje dos marcados, com o Desfazer
   (que devolve a compra como estava) e o Quanto pagou?. */
export var IC_BASKET = desenhoSvg(icons.SHOPPING_BASKET);
export var ITINERARY = null, PURCHASE = null, PURCHASE_MS = 12 * 3600000;
export function setPURCHASE(v) { return (PURCHASE = v); }  // ROT: o que o Roteiro mostra, {pl, sem: os itens sem preço}
// {'<loja>|<lista>': {loja, nome, lista, em, itens:[{k, n (o nome), q, v (o preço de cada um; 0: sem), d (a dica)}], ok:[k, na ordem dos toques]}}
export function startedPurchases(){
  var g = ui.compras && typeof ui.compras === 'object' ? ui.compras : {}, out = {};
  Object.keys(g).forEach(function(k){ var c = g[k]; if (c && (arr(c.ok).length || arr(c.extras).length) && arr(c.itens).length && Date.now() - Number(c.em) < PURCHASE_MS) out[k] = c; });
  return out;
}
export function storePurchase(c){
  ui.compras = startedPurchases();
  if (c.ok.length || arr(c.extras).length) ui.compras[c.chave] = {loja:c.loja, nome:c.nome, lista:c.lista, em:Date.now(), itens:c.itens, ok:c.ok.slice(), extras:arr(c.extras)};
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
  var cent = function(v){ return Math.round(v * 100) / 100; }, totalVal = sumOf(its), leftover = cent(l.limite - l.gasto);
  return {nome:l.nome, ate:l.ate, sobra:leftover, soma:totalVal, passa:cent(totalVal - leftover), so:its.length === everything, sem:n, itens:its};
}
function limitHtml(l){
  if (!l) return '';
  var until = ' até ' + brDate(l.ate) + '. ', ofIt = (l.so ? 'Esta lista dá ' : 'No mercado, esta lista dá ') + brl.format(l.soma), without = l.sem ? (l.sem === 1 ? ' 1 item sem preço fica' : ' ' + l.sem + ' itens sem preço ficam') + ' fora da conta.' : '';
  if (l.passa < 0.005) return html`<p class="hint route-fits" id="route-limit">${l.nome + ': sobram ' + brl.format(l.sobra) + ' do limite' + until + ofIt + ' e cabe.' + without}</p>`;
  return html`<div class="route-notice" id="route-limit"><div class="route-notice ra-line">${drawIcon(icons.CIRCLE_ALERT, 'ra-ic')}<span class="ra-t">${
    l.sobra > 0 ? 'Passa ' + brl.format(l.passa) + ' do limite do mês' : 'O limite do mês já ' + (l.sobra < 0 ? 'passou' : 'acabou')}</span></div><div class="route-notice-actions"><p class="route-lim-t">${
    l.nome + ': ' + (l.sobra > 0 ? 'sobram ' + brl.format(l.sobra) : l.sobra < 0 ? brl.format(-l.sobra) + ' acima' : 'nada sobra') + until + ofIt + '.' + without}</p><div
    class="row-form"><button type="button" class="ghost big" id="route-later">${icPick(IC_PICK.relogio)}<span>Deixar para depois</span></button></div></div></div>`;
}
