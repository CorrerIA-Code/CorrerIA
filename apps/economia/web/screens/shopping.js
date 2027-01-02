/* Comprar agora e mandar a lista. */
import { endsVisit, startsVisit, takenBy, marksVisit, marketHooks } from "./at-market.js";
import { closesShelf, shelfButton, shelfStrip, shelfClick, renderBeforePaying } from "./at-the-shelf.js";
import { openAisles } from "./aisle-order.js";
import * as icons from "../shared/icon-set.js";
import { inAisles, aisleOf, aisleName } from "../helpers/aisles.js";
import { takeOf } from "../helpers/shopping-account.js";
import { forgottenHtml, forgottenClick } from "./forgotten.js";
import { closesExtra, renderExtras, purchaseExtraClick, extrasSum, extrasOf, waitsPrice, extrasBought, paidAnswered } from "./after-purchase.js";
import { inLists, listsOfKey, purchaseList } from "./route-prep.js";
import { openOtherDay } from "./past-purchases.js";
import { lastPaidTxt, missingToday } from "../helpers/last-paid.js";
import { priceTimes } from "../helpers/how-much.js";
import { forNow } from "../helpers/item-wait.js";
import { toast } from "../api/server.js";
import { invoiceNote } from "../components/invoice-note.js";
import { drawIcon } from "../components/icons.js";
import { changeList } from "../components/selection.js";
import { bIc } from "../components/title-icons.js";
import { DLG, openPhotoLb, openDialog, closeDialog } from "../components/window.js";
import { arr, brl, $ } from "../core/boot.js";
import { backup } from "../core/merge.js";
import { G, state, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { todayISO, norm } from "../helpers/format.js";
import { inSector, departmentOf, watchedAt, pricesOf, priceSign, priceEach } from "../helpers/price-math.js";
import { listObj } from "../helpers/lists.js";
import { attrs, draw, html, live, chunks, repeat } from "../shared/lit.js";
import { freeChip, freeOf } from "./benefits.js";
import { CHECK, purchaseToday, boughtTxt, setSELLTOGETHER } from "./list.js";
import { itemIcon } from "./lists.js";
import { paidStores, morePaid, itemPaid } from "./paid-price.js";
import { PURCHASE, IC_BASKET, ITINERARY, purchaseButton, startedPurchases, stoppedHint, storePurchase, renderItinerary, setPURCHASE } from "./route.js";
import { photoOf, viewPhoto } from "./settings-extras.js";
import { openTierNote, tierNoteButton } from "./own-price.js";
import { openWhich, whichButton } from "./which-cheaper.js";
var purchaseT = null;

// a compra começada numa loja que saiu das paradas (os preços mudaram, outra busca)
export function loosePurchases(ids){
  var g = startedPurchases(), l = purchaseList();
  return chunks(Object.keys(g).filter(function(k){ return g[k].lista === l && ids.indexOf(g[k].loja) < 0; }).map(function(k){
    var c = g[k], n = c.ok.length;
    return html`<div class="stop"><div class="stop-h"><b>${c.nome}</b><span class="sub num">${n}${n === 1 ? ' item marcado' : ' itens marcados'}</span></div><div class="row-form cart-row">${purchaseButton(c.loja)}</div></div>`;
  }));
}
// o item que o Roteiro não pôs aqui (a escolha da pessoa é outra loja) pode ter preço nesta
function priceHere(x, id){
  var n = priceTimes(x.it), y = pricesOf(x.it.produto, n).filter(function(z){ return z.id === id; })[0], other = x.es && x.es.y.id !== id ? G[x.es.y.id] : null;
  return {k:norm(x.it.produto), n:x.it.produto, q:n, a:x.it.quanto || '', o:x.it.recado || '', v:y ? priceEach(y, n) : 0, g:priceSign(y), d:y && other ? 'Sua escolha é no ' + other.nome : ''};
}
// os itens da compra nesta loja: os do Roteiro e, depois deles, os que ele não pôs em nenhuma
export function purchaseItems(id, key){
  var fromHere = arr(ITINERARY && ITINERARY.pl.lojas[id]).map(function(z){ return {k:norm(z.x.it.produto), n:z.x.it.produto, q:z.x.n, a:z.x.it.quanto || '', o:z.x.it.recado || '', v:priceEach(z.y, z.x.n), g:priceSign(z.y), d:stoppedHint(z, id), s:watchedAt(z.x.it.produto, id)}; });
  // e os sem preço aqui, que a loja pode ter: os do tipo dela (um remédio não aparece no mercado)
  if (fromHere.length || (ITINERARY && ITINERARY.pl.costuma[id])) fromHere = fromHere.concat(ITINERARY.pl.fora.concat(ITINERARY.sem).filter(function(x){ return inSector(departmentOf(x.it.produto))(id); }).map(function(x){ return priceHere(x, id); }));
  // a loja que o Roteiro não pôs, ou nenhuma: a lista toda, com o preço que houver ali
  else fromHere = state.lista.filter(function(it){ return inLists(it, listsOfKey(key)) && forNow(it); }).map(function(it){ return priceHere(takeOf(it), id); }).filter(function(x){ return !id || x.v || inSector(departmentOf(x.n))(id); });
  return inAisles(fromHere, function(x){ return x.n; }, id);
}
export function openPurchase(id, list){
  var l = list === undefined ? purchaseList() : list, key = id + '|' + l, g = startedPurchases()[key] || {itens:[], ok:[], nome:''}, stillMissing = {}, already = {}, now = {}, items = []; closesShelf();
  state.lista.forEach(function(it){ if (inLists(it, listsOfKey(l)) && forNow(it)) stillMissing[norm(it.produto)] = it; });
  var fromHere = purchaseItems(id, l);
  fromHere.forEach(function(x){ now[x.k] = x; });
  g.itens.concat(fromHere).forEach(function(x){ if (stillMissing[x.k] && !already[x.k] && !missingToday(stillMissing[x.k], id)){ already[x.k] = 1; items.push(now[x.k] || x); } });
  var c = setPURCHASE({chave:key, loja:id, lista:l, nome:G[id] ? G[id].nome : id ? g.nome : '', itens:items, ok:g.ok.filter(function(k){ return already[k]; }), extras:arr(g.extras)}); closesExtra();
  if (!items.length){ setPURCHASE(null); if (ui.compras) delete ui.compras[key]; saveUI(); renderItinerary(); toast('Os itens desta compra não estão mais na lista.'); return; }
  c.fotos = {};
  items.forEach(function(x){ var f = photoOf(stillMissing[x.k]); if (f) c.fotos[x.k] = f; });
  c.hasPhotos = Object.keys(c.fotos).length > 0;
  openDialog(c.nome ? 'Compra em ' + c.nome : 'Compra', '', html`${invoiceNote()}<div class="purchase-list${c.hasPhotos ? ' with-photo' : ''}" id="purchase-list" role="group" aria-label="Itens da compra"></div><details class="source-detail purchase-tools"><summary>Mais opções</summary><div class="row-form">${id ? tierNoteButton() : ''}<button type="button" class="ghost big ic-btn" id="purchase-aisles">${drawIcon(icons.ARROW_UP_DOWN, 'b-ic')}Ordem dos corredores</button>${whichButton()}</div></details><div id="purchase-extra"></div><div id="purchase-forgot"></div><div id="purchase-before"></div><div
    class="row-form window-actions purchase-footer"><p class="purchase-tot num" id="purchase-tot" aria-live="polite"></p><button type="button" class="ghost big" id="purchase-other-day">${bIc('history')}Foi outro dia</button><button type="button" class="btn" id="purchase-end">${bIc('check')}Terminar</button></div>`, purchaseClick);
  document.querySelector('#window .window').classList.add('purchase');
  draw(drawIcon(IC_BASKET), $('window-ic'));
  DLG.aoFechar = function(){ clearTimeout(purchaseT); endsVisit(); setPURCHASE(null); screenOn(false); renderItinerary(); };
  renderPurchaseRows(); renderExtras(); renderForgotten(); renderPurchaseFoot(); screenOn(true);
  startsVisit(c, g.em);
}
function purchaseRow(x){
  var f = PURCHASE.fotos[x.k];
  return html`<div class="purchase-line"><button type="button" class="purchase-l" role="checkbox" aria-checked="${live(String(PURCHASE.ok.indexOf(x.k) >= 0))}" data-cp="${x.k}"><span class="sel-brand" aria-hidden="true">${CHECK}</span><span
    class="purchase-t"><b>${x.n}${freeChip(freeOf(x.n))}</b>${x.a ? html`<small class="num">${x.a}${x.v && x.q !== 1 ? ' · ' + brl.format(x.v) + ' cada' : ''}</small>` : x.q > 1 ? html`<small class="num">${x.q}${x.v ? ' × ' + brl.format(x.v) : ' unidades'}</small>` : ''}${x.o ? html`<small class="i-note">${x.o}</small>` : ''}${takenBy(x.k) ? html`<small class="r-tip">${takenBy(x.k)} pegou</small>` : ''}${x.d ? html`<small class="r-tip">${x.d}</small>` : ''}${x.v && x.g ? html`<small class="i-sign ${x.g.c}">${x.g.t}</small>` : ''}${x.s ? html`<small class="i-watched">${x.s}</small>` : ''}${lastPaidTxt(x.n) ? html`<small>${lastPaidTxt(x.n)}</small>` : ''}</span><span
    class="purchase-v num${x.v ? '' : ' no'}">${x.v ? brl.format(x.v * x.q) : 'sem preço'}</span></button>${
    f ? html`<button type="button" class="purchase-photo" ${attrs(viewPhoto(f))}><img src="${f.src}" alt="" width="48" height="48" decoding="async" data-foto="${f.id}"></button>` : PURCHASE.hasPhotos ? html`<span class="purchase-photo is-empty" aria-hidden="true">${itemIcon(x.n)}</span>` : ''}${shelfButton(x)}${shelfStrip(x)}</div>`;
}
function renderForgotten(){ if ($('purchase-forgot')) draw(forgottenHtml(), $('purchase-forgot')); }
// o esquecido entra na lista e nesta compra
function joinsPurchase(name){
  var it = name && state.lista.filter(function(i){ return norm(i.produto) === norm(name); })[0];
  if (it) PURCHASE.itens.push(priceHere(takeOf(it), PURCHASE.loja));
  renderPurchaseRows(); renderForgotten(); renderPurchaseFoot();
}
function purchaseClick(e){
  if (!PURCHASE || shelfClick(e, function(){ renderPurchaseRows(); renderPurchaseFoot(); }) || purchaseExtraClick(e) || forgottenClick(e, joinsPurchase)) return;
  if (e.target.closest('#purchase-end')){ finishPurchase(); return; }
  if (e.target.closest('#purchase-other-day')){ endsOtherDay(); return; }
  var vf = e.target.closest('[data-ver-foto]'); if (vf){ openPhotoLb(vf.dataset.verFoto, vf.dataset.verTit, vf.dataset.verSub); return; }
  if (e.target.closest('#purchase-tier')){ var store = PURCHASE.loja, same = PURCHASE.lista; openTierNote(PURCHASE.itens.map(function(x){ return x.k; }), store, function(){ openPurchase(store, same); }); return; }
  if (e.target.closest('#purchase-aisles')){ var at = PURCHASE.loja, of = PURCHASE.lista; openAisles(at, function(){ openPurchase(at, of); }); return; }
  if (e.target.closest('#purchase-which')){ var here = PURCHASE.loja, whose = PURCHASE.lista; openWhich(function(){ openPurchase(here, whose); }); return; }
  var b = e.target.closest('[data-cp]'); if (!b) return;
  var k = b.dataset.cp, i = PURCHASE.ok.indexOf(k);
  if (i < 0) PURCHASE.ok.push(k); else PURCHASE.ok.splice(i, 1);
  b.setAttribute('aria-checked', String(i < 0));
  storePurchase(PURCHASE); marksVisit(k, i < 0); renderPurchaseFoot();
  // a linha desce um instante depois: um segundo toque no mesmo lugar não marca a de baixo
  clearTimeout(purchaseT); purchaseT = setTimeout(tidyPurchase, 450);
}
function sumPurchase(){
  return Math.round(PURCHASE.itens.reduce(function(s, x){ return PURCHASE.ok.indexOf(x.k) >= 0 ? s + x.v * x.q : s; }, extrasSum(PURCHASE)) * 100) / 100;
}
export function renderPurchaseFoot(){
  renderBeforePaying();
  var n = PURCHASE.itens.length - PURCHASE.ok.length, total = PURCHASE.itens.reduce(function(s, x){ return s + x.v * x.q; }, 0);
  draw(html`<b>${brl.format(sumPurchase())}</b><span>${total ? 'de ' + brl.format(total) : 'no carrinho'} · ${n > 1 ? 'faltam ' + n : n ? 'falta 1' : 'não falta nada'}</span>`, $('purchase-tot'));
  $('purchase-end').disabled = $('purchase-other-day').disabled = !PURCHASE.ok.length && !extrasOf(PURCHASE).length;
}
// a ordem: os que faltam, por corredor, e, no fim, os marcados
export function renderPurchaseRows(){
  if (!PURCHASE || !$('purchase-list')) return;
  var findItem = function(k){ return PURCHASE.itens.filter(function(x){ return x.k === k; })[0]; }, missing = PURCHASE.itens.filter(function(x){ return PURCHASE.ok.indexOf(x.k) < 0; });
  var aisle = '', rows = inAisles(missing, function(x){ return x.n; }, PURCHASE.loja).flatMap(function(x){
    var a = aisleOf(x.n), first = a !== aisle; aisle = a;
    return first ? [{k:'#' + a, corredor:aisleName(a)}, x] : [x];
  }).concat(PURCHASE.ok.map(findItem));
  draw(repeat(rows, function(x){ return x.k; }, function(x){ return x.corredor ? html`<p class="purchase-sub">${x.corredor}</p>` : purchaseRow(x); }), $('purchase-list'));
}
// as linhas mudam de lugar à vista
function tidyPurchase(){
  var ul = $('purchase-list'); if (!PURCHASE || !ul) return;
  var rows = {}, before = {}, focus = document.activeElement;
  [].forEach.call(ul.querySelectorAll('[data-cp]'), function(b){ rows[b.dataset.cp] = b.parentNode; before[b.dataset.cp] = b.getBoundingClientRect().top; });
  renderPurchaseRows();
  if (focus && focus.dataset && focus.dataset.cp && focus !== document.activeElement) focus.focus({preventScroll:true});
  if (!ul.animate || window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  Object.keys(rows).forEach(function(k){
    var d = before[k] - rows[k].getBoundingClientRect().top;
    if (Math.abs(d) > 1) rows[k].animate([{transform:'translateY(' + d + 'px)'}, {transform:'none'}], {duration:220, easing:'ease'});
  });
}
// o Foi outro dia troca a janela pela do dia; a compra guardada volta inteira se ela fechar sem escolher
function endsOtherDay(){
  var c = PURCHASE, n = c.ok.length + extrasOf(c).length; if (!n) return;
  openOtherDay(n === 1 ? '1 item' : n + ' itens', function(day){ setPURCHASE(c); finishPurchase(day); setPURCHASE(null); });
}
function finishPurchase(day){
  var c = PURCHASE, theirs = {};
  state.lista.forEach(function(it){ theirs[norm(it.produto)] = it; });
  var done = c.ok.map(function(k){ return c.itens.filter(function(x){ return x.k === k; })[0]; }).filter(function(x){ return x && theirs[x.k]; }), its = done.map(function(x){ return theirs[x.k]; });
  var extras = extrasOf(c), lines = done.map(function(x){ return {produto:x.n, qtd:x.q, preco:x.v}; }).concat(extras.map(function(x){ return {produto:x.n, qtd:1, preco:x.v}; }));
  if (!lines.length) return;
  var stored = backup(startedPurchases()[c.chave] || null), outside = extrasSum(c), paid, ok = function(id){ return !G[c.loja] || G[id].cat === G[c.loja].cat; };
  var msg = boughtTxt(lines.length, day) + (extras.length ? ', ' + (outside ? brl.format(outside) + ' fora da lista' : extras.length + ' fora da lista') : '');
  if (its.length === 1 && !extras.length){
    paid = itemPaid(its[0], day);
    if (G[c.loja]){ paid.loja = c.loja; paid.precos[c.loja] = done[0].v; paid.lojas = paidStores([c.loja].concat(paid.lojas), ok); }
    paid.n = paid.itens[0].qtd = done[0].q; paid.msg = msg;
  } else paid = {nome:msg, msg:msg, total:sumPurchase(), data:day || todayISO(), loja:G[c.loja] ? c.loja : '', lojas:paidStores([c.loja], ok), itens:lines};
  c.ok = []; c.extras = []; storePurchase(c); endsVisit(true); closeDialog(); waitsPrice(paid);
  changeList(function(){ purchaseToday(its, listsOfKey(c.lista).map(listObj), day); extrasBought({extras:extras}, day || todayISO()); return msg; }, morePaid(paid));
  setSELLTOGETHER(function(){ paidAnswered(paid); if (!stored) return; ui.compras = startedPurchases(); stored.em = Date.now(); ui.compras[c.chave] = stored; saveUI(); });
}
// a tela acesa enquanto se compra: o Wake Lock do navegador. Sem ele (o app aberto em http, um iPhone antigo) ou recusado, um
// vídeo mudo de um quadro parado, que o navegador trata como vídeo na tela; sem os dois, a tela apaga como sempre
var LIT = null;
function screenOn(turnsOn){
  var a = LIT;
  if (!turnsOn){
    LIT = null;
    if (a && a.trava) a.trava.release().catch(function(){});
    if (a && a.video){ a.video.srcObject.getTracks().forEach(function(t){ t.stop(); }); a.video.remove(); }
    return;
  }
  if (a && (a.video || a.pedindo || a.trava && !a.trava.released)) return;
  a = LIT = {pedindo:true};
  var withVideo = function(){
    a.pedindo = false;
    if (LIT !== a) return;
    try {
      var cv = document.createElement('canvas'), v = document.createElement('video');
      cv.width = cv.height = 2; cv.getContext('2d').fillRect(0, 0, 2, 2);
      v.muted = true; v.setAttribute('playsinline', ''); v.setAttribute('aria-hidden', 'true'); v.tabIndex = -1; v.className = 'screen-awake';
      v.srcObject = cv.captureStream(1);
      document.body.appendChild(v); a.video = v;
      v.play().catch(function(){});
    } catch { /* sem vídeo de canvas: a tela apaga como sempre */ }
  };
  if (!navigator.wakeLock) return withVideo();
  navigator.wakeLock.request('screen').then(function(t){ a.pedindo = false; if (LIT === a) a.trava = t; else t.release().catch(function(){}); }, withVideo);
}
// o navegador solta a trava quando o app sai da tela: na volta, pede de novo
document.addEventListener('visibilitychange', function(){ if (!document.hidden && PURCHASE) screenOn(true); });
marketHooks({opens:openPurchase, draws:function(){ renderPurchaseRows(); renderPurchaseFoot(); },
  joins:function(it){ var x = priceHere(takeOf(it), PURCHASE.loja); x.d = 'Entrou agora na lista'; PURCHASE.itens.push(x); renderPurchaseRows(); renderPurchaseFoot(); }});
