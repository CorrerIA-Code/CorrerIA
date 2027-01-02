/* Comprar agora e mandar a lista. */
import { openOtherDay } from "./past-purchases.js";
import { lastPaidTxt } from "../helpers/last-paid.js";
import { priceTimes, amountBefore } from "../helpers/how-much.js";
import { forNow } from "../helpers/item-wait.js";
import { backup, toast } from "../api/server.js";
import { changeList } from "../components/selection.js";
import { bIc } from "../components/title-icons.js";
import { DLG, openPhotoLb, openDialog, closeDialog } from "../components/window.js";
import { $, arr, brl } from "../core/boot.js";
import { G, state, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { todayISO, norm } from "../helpers/format.js";
import { inSector, departmentOf, watchedAt, pricesOf, priceSign } from "../helpers/price-math.js";
import { attrs, draw, html, live, chunks, repeat } from "../shared/lit.js";
import { freeChip, freeOf } from "./benefits.js";
import { onCellphone } from "./chat.js";
import { CHECK, purchaseToday, boughtTxt, setSELLTOGETHER } from "./list.js";
import { asList, itemIcon, currentList, listObj, listsOn, listName } from "./lists.js";
import { paidStores, morePaid, itemPaid } from "./paid-price.js";
import { PURCHASE, IC_BASKET, ITINERARY, purchaseButton, computeRoute, purchaseT, startedPurchases, stoppedHint, storePurchase, purchaseList, renderItinerary, setPURCHASE, setPurchaseT } from "./route.js";
import { photoOf, viewPhoto } from "./settings-extras.js";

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
  return {k:norm(x.it.produto), n:x.it.produto, q:n, a:x.it.quanto || '', o:x.it.recado || '', v:y ? y.v : 0, g:priceSign(y), d:y && other ? 'Sua escolha é no ' + other.nome : ''};
}
// os itens da compra nesta loja: os do Roteiro e, depois deles, os que ele não pôs em nenhuma
export function purchaseItems(id){
  var fromHere = arr(ITINERARY && ITINERARY.pl.lojas[id]).map(function(z){ return {k:norm(z.x.it.produto), n:z.x.it.produto, q:z.x.n, a:z.x.it.quanto || '', o:z.x.it.recado || '', v:z.y.v, g:priceSign(z.y), d:stoppedHint(z, id), s:watchedAt(z.x.it.produto, id)}; });
  // e os sem preço aqui, que a loja pode ter: os do tipo dela (um remédio não aparece no mercado)
  if (fromHere.length) fromHere = fromHere.concat(ITINERARY.pl.fora.concat(ITINERARY.sem).filter(function(x){ return inSector(departmentOf(x.it.produto))(id); }).map(function(x){ return priceHere(x, id); }));
  return fromHere;
}
export function openPurchase(id){
  var l = purchaseList(), key = id + '|' + l, g = startedPurchases()[key] || {itens:[], ok:[], nome:''}, stillMissing = {}, already = {}, now = {}, items = [];
  state.lista.forEach(function(it){ if ((!l || asList(it, l)) && forNow(it)) stillMissing[norm(it.produto)] = it; });
  var fromHere = purchaseItems(id);
  fromHere.forEach(function(x){ now[x.k] = x; });
  g.itens.concat(fromHere).forEach(function(x){ if (stillMissing[x.k] && !already[x.k]){ already[x.k] = 1; items.push(now[x.k] || x); } });
  var c = setPURCHASE({chave:key, loja:id, lista:l, nome:G[id] ? G[id].nome : g.nome, itens:items, ok:g.ok.filter(function(k){ return already[k]; })});
  if (!items.length){ setPURCHASE(null); if (ui.compras) delete ui.compras[key]; saveUI(); renderItinerary(); toast('Os itens desta compra não estão mais na lista.'); return; }
  c.fotos = {};
  items.forEach(function(x){ var f = photoOf(stillMissing[x.k]); if (f) c.fotos[x.k] = f; });
  c.hasPhotos = Object.keys(c.fotos).length > 0;
  openDialog('Compra em ' + c.nome, '', html`<div class="purchase-list${c.hasPhotos ? ' with-photo' : ''}" id="purchase-list" role="group" aria-label="Itens da compra"></div><div
    class="row-form window-actions purchase-footer"><p class="purchase-tot num" id="purchase-tot" aria-live="polite"></p><button type="button" class="ghost big" id="purchase-other-day">${bIc('history')}Foi outro dia</button><button type="button" class="btn" id="purchase-end">${bIc('check')}Terminar</button></div>`, purchaseClick);
  document.querySelector('#window .window').classList.add('purchase');
  draw(html`<svg viewBox="0 0 24 24" aria-hidden="true">${IC_BASKET}</svg>`, $('window-ic'));
  DLG.aoFechar = function(){ clearTimeout(purchaseT); setPURCHASE(null); screenOn(false); renderItinerary(); };
  renderPurchaseRows(); renderPurchaseFoot(); screenOn(true);
}
function purchaseRow(x){
  var f = PURCHASE.fotos[x.k];
  return html`<div class="purchase-line"><button type="button" class="purchase-l" role="checkbox" aria-checked="${live(String(PURCHASE.ok.indexOf(x.k) >= 0))}" data-cp="${x.k}"><span class="sel-brand" aria-hidden="true">${CHECK}</span><span
    class="purchase-t"><b>${x.n}${freeChip(freeOf(x.n))}</b>${x.a ? html`<small class="num">${x.a}${x.v && x.q !== 1 ? ' · ' + brl.format(x.v) + ' cada' : ''}</small>` : x.q > 1 ? html`<small class="num">${x.q}${x.v ? ' × ' + brl.format(x.v) : ' unidades'}</small>` : ''}${x.o ? html`<small class="i-note">${x.o}</small>` : ''}${x.d ? html`<small class="r-tip">${x.d}</small>` : ''}${x.v && x.g ? html`<small class="i-sign ${x.g.c}">${x.g.t}</small>` : ''}${x.s ? html`<small class="i-watched">${x.s}</small>` : ''}${lastPaidTxt(x.n) ? html`<small>${lastPaidTxt(x.n)}</small>` : ''}</span><span
    class="purchase-v num${x.v ? '' : ' no'}">${x.v ? brl.format(x.v * x.q) : 'sem preço'}</span></button>${
    f ? html`<button type="button" class="purchase-photo" ${attrs(viewPhoto(f))}><img src="${f.src}" alt="" width="48" height="48" decoding="async" data-foto="${f.id}"></button>` : PURCHASE.hasPhotos ? html`<span class="purchase-photo is-empty" aria-hidden="true">${itemIcon(x.n)}</span>` : ''}</div>`;
}
function purchaseClick(e){
  if (!PURCHASE) return;
  if (e.target.closest('#purchase-end')){ finishPurchase(); return; }
  if (e.target.closest('#purchase-other-day')){ endsOtherDay(); return; }
  var vf = e.target.closest('[data-ver-foto]'); if (vf){ openPhotoLb(vf.dataset.verFoto, vf.dataset.verTit, vf.dataset.verSub); return; }
  var b = e.target.closest('[data-cp]'); if (!b) return;
  var k = b.dataset.cp, i = PURCHASE.ok.indexOf(k);
  if (i < 0) PURCHASE.ok.push(k); else PURCHASE.ok.splice(i, 1);
  b.setAttribute('aria-checked', String(i < 0));
  storePurchase(PURCHASE); renderPurchaseFoot();
  // a linha desce um instante depois: um segundo toque no mesmo lugar não marca a de baixo
  clearTimeout(purchaseT); setPurchaseT(setTimeout(tidyPurchase, 450));
}
function sumPurchase(){
  return Math.round(PURCHASE.itens.reduce(function(s, x){ return PURCHASE.ok.indexOf(x.k) >= 0 ? s + x.v * x.q : s; }, 0) * 100) / 100;
}
function renderPurchaseFoot(){
  var n = PURCHASE.itens.length - PURCHASE.ok.length;
  draw(html`<b>${brl.format(sumPurchase())}</b><span>no carrinho · ${n > 1 ? 'faltam ' + n : n ? 'falta 1' : 'não falta nada'}</span>`, $('purchase-tot'));
  $('purchase-end').disabled = $('purchase-other-day').disabled = !PURCHASE.ok.length;
}
// a ordem: os que faltam, os que faltam sem preço nesta loja (embaixo do título deles) e, no fim, os marcados
export function renderPurchaseRows(){
  if (!PURCHASE || !$('purchase-list')) return;
  var findItem = function(k){ return PURCHASE.itens.filter(function(x){ return x.k === k; })[0]; }, missing = PURCHASE.itens.filter(function(x){ return PURCHASE.ok.indexOf(x.k) < 0; });
  var unpriced = missing.filter(function(x){ return !x.v; }), checked = PURCHASE.ok.map(findItem), heading = {k:''};
  var rows = missing.filter(function(x){ return x.v; }).concat(unpriced.length ? [heading].concat(unpriced, checked) : checked.concat(heading));
  draw(repeat(rows, function(x){ return x.k; }, function(x){ return x === heading ? html`<p class="purchase-sub" id="purchase-sub" ?hidden=${!unpriced.length}>Sem preço nesta loja</p>` : purchaseRow(x); }), $('purchase-list'));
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
  var c = PURCHASE, n = c.ok.length; if (!n) return;
  openOtherDay(n === 1 ? '1 item' : n + ' itens', function(day){ setPURCHASE(c); finishPurchase(day); setPURCHASE(null); });
}
function finishPurchase(day){
  var c = PURCHASE, theirs = {};
  state.lista.forEach(function(it){ theirs[norm(it.produto)] = it; });
  var done = c.ok.map(function(k){ return c.itens.filter(function(x){ return x.k === k; })[0]; }).filter(function(x){ return x && theirs[x.k]; }), its = done.map(function(x){ return theirs[x.k]; });
  if (!its.length) return;
  var stored = backup(startedPurchases()[c.chave] || null), msg = boughtTxt(its.length, day), paid, ok = function(id){ return !G[c.loja] || G[id].cat === G[c.loja].cat; };
  if (its.length === 1){
    paid = itemPaid(its[0], day);
    if (G[c.loja]){ paid.loja = c.loja; paid.precos[c.loja] = done[0].v; paid.lojas = paidStores([c.loja].concat(paid.lojas), ok); }
    paid.n = paid.itens[0].qtd = done[0].q; paid.msg = msg;
  } else paid = {nome:msg, msg:msg, total:sumPurchase(), data:day || todayISO(), loja:G[c.loja] ? c.loja : '', lojas:paidStores([c.loja], ok),
    itens:done.map(function(x){ return {produto:x.n, qtd:x.q, preco:x.v}; })};
  c.ok = []; storePurchase(c); closeDialog();
  changeList(function(){ purchaseToday(its, listObj(c.lista), day); return msg; }, morePaid(paid));
  setSELLTOGETHER(function(){ if (!stored) return; ui.compras = startedPurchases(); stored.em = Date.now(); ui.compras[c.chave] = stored; saveUI(); });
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

/* =====: o Mandar a lista: o que falta comprar na lista aberta, num texto simples, por loja (as paradas recomendadas do Roteiro, também com ele no
   Acabando), com o preço e o total; sem preço nenhum, a lista corrida. No celular, o compartilhar do aparelho; sem ele (ou no computador), copia */
export function hasToSend(id){ return state.lista.some(function(it){ return (!listsOn() || asList(it, id)) && forNow(it); }); }
// O frete que só se vê no carrinho, como no Roteiro
function moreShipping(its){ return its.some(function(z){ return z.y.carrinho; }) ? ' + frete' : ''; }
function listText(){
  var c = computeRoute(true, true), pl = c.rec && c.rec.pl, opened = currentList(), byNet = {};
  var name = 'Lista de compras' + (listObj(opened) ? ': ' + listName(opened) : ''), item = function(x){ return '- ' + amountBefore(x.it, x.n) + x.it.produto + (x.it.recado ? ' (' + x.it.recado + ')' : ''); };
  if (!pl || !pl.cobre) return name + '\n\n' + c.itens.map(item).join('\n');
  pl.online.forEach(function(z){ (byNet[z.y.id] = byNet[z.y.id] || []).push(z); });
  var groups = pl.ids.map(function(id){ return {nome:G[id].nome, its:pl.lojas[id]}; })
    .concat(Object.keys(byNet).map(function(id){ return {nome:G[id].nome + ' (online)', its:byNet[id]}; }));
  var without = pl.fora.concat(c.semPreco);
  return [name].concat(groups.map(function(g){
    var total = g.its.reduce(function(s, z){ return s + z.v; }, 0);
    return g.nome + (groups.length > 1 ? ': ' + brl.format(total) + moreShipping(g.its) : '') + '\n' + g.its.map(function(z){
      var e = z.x.it.escolha, obs = [z.y.clube ? 'clube' : '', z.y.carrinho ? '' : z.noFrete ? 'no mesmo frete' : z.y.frete ? 'com frete' : '', watchedAt(z.x.it.produto, z.y.id), !z.x.es ? '' : e.sim ? 'similar: ' + e.obs : e.q ? z.x.es.emb : ''].filter(Boolean).join(', ');
      return item(z.x) + ': ' + brl.format(z.v) + moreShipping([z]) + (obs ? ' (' + obs + ')' : '');
    }).join('\n');
  }), without.length ? [(pl.fora.length ? 'Sem preço nestas lojas' : 'Sem preço') + '\n' + without.map(item).join('\n')] : [], ['Total: ' + brl.format(pl.total) + moreShipping(pl.online)]).join('\n\n').replace(/\u00a0/g, ' ');
}
export function sendList(){
  var t = listText(), copy = function(){ textCopy(t, 'Lista copiada'); };
  if (!onCellphone() || !navigator.share) return copy();
  navigator.share({title:'Lista de compras', text:t}).catch(function(e){ if (!e || e.name !== 'AbortError') copy(); });  // fechou sem escolher: nada
}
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
