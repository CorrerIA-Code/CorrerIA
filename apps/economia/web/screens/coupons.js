/* Os cupons. */
import { awaitReading } from "../api/ai-reading.js";
import { errorMsg, sendJson } from "../api/server.js";
import { openCam, camCan } from "../components/barcode.js";
import { drawIcon } from "../components/icons.js";
import { onOpen, NOTHING_FOUND } from "../components/title-icons.js";
import { arr, $ } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { CAT, G, MODE, state, sourceLink, nameOfStoreId, iaOn } from "../core/state.js";
import { cuts, brDate, daysUntil, todayISO, norm, total, validity, joinWithAnd } from "../helpers/format.js";
import { isTracking } from "../helpers/stores.js";
import * as icons from "../shared/icon-set.js";
import { draw, asText, html, live, nothing, chunks, travar, valorVivo } from "../shared/lit.js";
import { renderHero } from "./home.js";
import { ICO_MORE, noteLeftOut, shrinksAll } from "./list-photo.js";
import { toastUndo, keepForUndo, undoCopy } from "./list.js";
import { IC_L } from "./lists.js";
import { OF_SEARCH, findCoupon, renderScreenOffers } from "./offers.js";
import { NAME } from "../shared/text-sizes.js";
import { hasCoupon, openNewCoupon, usedButton } from "./new-coupon.js";
var OVERDUE_OPEN = false;

export function myCoupons(cat){
  return state.cupons_meus.map(function(k, i){ return Object.assign({i:i}, k); }).filter(function(k){ return G[k.rede] && !k.usado && (!cat || G[k.rede].cat === cat) && (!k.valido_ate || daysUntil(k.valido_ate) >= 0); })
    .map(function(k){ return {rede:k.rede, codigo:k.codigo || null, beneficio:k.beneficio, condicao:k.condicao || (k.produto ? 'Em ' + k.produto : k.escrito ? '' : 'Da sua conta no app'), valido_ate:k.valido_ate || null, status:'confirmado', meu:true, escrito:k.escrito, i:k.i, k:state.cupons_meus[k.i]}; });
}
export function renderCoupons(){
  var allItems = myCoupons(CAT.id).concat(arr(CAT.cupons).filter(function(c){ return isTracking(c.rede); })).filter(findCoupon);
  // os vencidos no fim, em Vencidos (N), recolhidos até um toque
  var expired = function(c){ return !!c.valido_ate && daysUntil(c.valido_ate) < 0; };
  var itemList = allItems.filter(function(c){ return !expired(c) && c.status !== 'login'; }), dueD = allItems.filter(expired);
  // Os que só estão no app da loja numa linha, com o nome delas: o print entra pelos botões de cima
  var noApp = iaOn() ? allItems.filter(function(c){ return c.status === 'login'; }).map(function(c){ return G[c.rede].nome; }).filter(function(n, i, a){ return a.indexOf(n) === i; }) : [];
  $('tickets-app').hidden = !noApp.length;
  $('tickets-app').textContent = noApp.length ? joinWithAnd(noApp) + (noApp.length > 1 ? ' têm cupons no app delas.' : ' tem cupons no app dela.') : '';
  var ticket = function(c, i){
    var v = validity(c);
    var stub = c.codigo
      ? html`<code class="code" id="code-${i}">${c.codigo}</code><button type="button" class="copy" data-code="${c.codigo}" data-target="code-${i}">${drawIcon(icons.COPY, 'b-ic')}Copiar</button>`
      : html`<span class="lock">${c.meu && !c.escrito ? 'Já está no app da loja' : 'Sem código próprio'}</span>`;
    return html`<article class="ticket ${c.status}"><div
      class="t-main"><p class="t-network">${G[c.rede].nome}${c.meu ? html` <span class="chip seal">Seu cupom</span>` : ''}</p><p class="t-ben num">${c.beneficio}</p><p class="t-cond num">${c.condicao}${sourceLink(c.fonte) ? html` · ${sourceLink(c.fonte)}` : ''}</p></div><div
      class="stub" data-resultado>${stub}<span class="chip ${v.k}">${v.t}</span></div>${c.meu ? html`<details class="ticket-more"><summary>Ações</summary><div class="ticket-acts">${usedButton(c.k, c.i)}${deleteCoupon(c.i, c.beneficio)}</div></details>` : ''}</article>`;
  };
  renderOtherCoupons(dueD.map(function(c, i){ return ticket(c, itemList.length + i); }));
  $('open-coupons-n').textContent = itemList.length ? ' (' + itemList.length + ')' : '';
  draw(itemList.length ? itemList.map(ticket) : OF_SEARCH ? html`<p class="search-nothing">${NOTHING_FOUND}</p>` : html`<p class="empty">${dueD.length ? 'Nenhum cupom válido agora.' : 'Nenhum cupom das lojas que você acompanha.'}</p>`, $('tickets'));
}
onOpen($('tickets-inactive'), function(d, didOpen){ if (d.dataset.inat === 'cupons') OVERDUE_OPEN = didOpen; });
document.addEventListener('click', function(e){
  var b = e.target.closest('.copy'); if (!b) return;
  var codeElement = $(b.dataset.target), ic = b.querySelector('svg'), says = function(t){ b.textContent = t; if (ic) b.prepend(ic); };  // O ícone fica (sumia depois do primeiro toque)
  function back(){ setTimeout(function(){ says('Copiar'); }, 1600); }
  function selects(){
    var r = document.createRange(); r.selectNodeContents(codeElement);
    var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
    says('Selecionado'); back();
  }
  try { navigator.clipboard.writeText(b.dataset.code).then(function(){ says('Copiado'); back(); }, selects); } catch { selects(); }
});


// ===== Cupons do app pelo print =====
export var couponPhotos = [], coupT = null;
var COUP_READ = [], COUP_REST = false;  // os cupons já lidos, e se a leitura parou no meio: os prints que faltaram ficam para o próximo toque
var COUP_TURN = 0;  // a leitura de agora: o Fechar larga a de antes
function couponCloses(){
  clearTimeout(coupT); COUP_TURN++; couponPhotos = []; COUP_READ = []; COUP_REST = false;
  $('coupon-box').hidden = true; draw(nothing, $('coupon-prev')); draw(nothing, $('coupon-items')); $('coupon-add-row').hidden = true; $('coupon-msg').textContent = ''; $('coupon-read').disabled = false;
}
export function renderCouponPhotos(){
  var n = couponPhotos.length;
  $('coupon-box').hidden = false; draw(nothing, $('coupon-items')); $('coupon-add-row').hidden = true; $('coupon-read').disabled = !n;
  draw(chunks([couponPhotos.map(function(u, i){ return html`<div class="photo-th"><img src="${u}" alt="Print ${i + 1}" width="96" height="96" decoding="async"><button type="button" class="photo-rm" data-i="${i}" aria-label="Tirar o print ${i + 1}">×</button></div>`; }), n ? html`<label class="photo-add" for="coupon-file">${ICO_MORE}Mais prints</label>` : '']), $('coupon-prev'));
  $('coupon-msg').className = 'hint';
  $('coupon-msg').textContent = n ? (n > 1 ? n + ' prints.' : '1 print.') + ' Junte todos e toque em Digitalizar com IA.' : 'Escolha os prints da carteira de cupons.';
}
$('coupon-file').addEventListener('change', function(){
  var inp = this, fileList = [].slice.call(inp.files || []);
  if (!fileList.length){ inp.value = ''; return; }
  shrinksAll(fileList).then(function(r){ couponPhotos = couponPhotos.concat(r.fotos); inp.value = ''; renderCouponPhotos(); noteLeftOut('coupon-msg', r.fora); },
    function(e){ inp.value = ''; $('coupon-msg').className = 'hint err'; $('coupon-msg').textContent = e.message; });
});
$('coupon-prev').addEventListener('click', function(e){
  var b = e.target.closest('.photo-rm'); if (!b) return;
  couponPhotos.splice(Number(b.dataset.i), 1); renderCouponPhotos();
});
$('coupon-close').addEventListener('click', couponCloses);
$('coupon-photo').addEventListener('click', function(){
  if (!camCan()){ $('coupon-file').click(); return; }
  openCam('cupom');
});
function nameChain(name){
  var k = norm(name || ''), ids = Object.keys(G);
  return ids.filter(function(id){ return norm(G[id].nome) === k; })[0] || ids.filter(function(id){ return k && (norm(G[id].nome).indexOf(k) >= 0 || k.indexOf(norm(G[id].nome)) >= 0); })[0] || '';
}
function readCoupons(res){
  COUP_READ = (COUP_REST ? COUP_READ : []).concat(arr(res.cupons)); COUP_REST = !!res.resto;
  if (COUP_REST){ couponPhotos = couponPhotos.slice(res.resto.fotos); renderCouponPhotos(); }
  showReadCoupons(COUP_READ);
  if (COUP_REST){ var msg = $('coupon-msg'); msg.className = 'hint err'; msg.textContent += ' A IA parou no meio: ' + (couponPhotos.length > 1 ? 'faltam ' + couponPhotos.length + ' prints' : 'falta 1 print') + '. Toque em Digitalizar com IA de novo. ' + (res.falhou || ''); }
}
function showReadCoupons(coups){
  var msg = $('coupon-msg');
  coups = arr(coups).filter(function(c){ return c && c.beneficio; });
  if (coups.length === 1 && !COUP_REST){ couponCloses(); openNewCoupon(Object.assign({}, coups[0], {rede:G[coups[0].rede] ? coups[0].rede : nameChain(coups[0].loja)})); return; }  // um só: a janela dele, já preenchida
  if (!coups.length){ msg.className = 'hint err'; msg.textContent = 'Não achei cupons nesses prints. Tente um print da tela de cupons do app.'; return; }
  msg.className = 'hint ok'; msg.textContent = (coups.length > 1 ? 'Achei ' + coups.length + ' cupons.' : 'Achei 1 cupom.') + ' Confira a loja de cada um e guarde.';
  var stores = Object.keys(G).filter(function(id){ return state.categorias.indexOf(G[id].cat) >= 0; }).sort(function(a, b){ return G[a].nome.localeCompare(G[b].nome); });
  draw(chunks(coups.map(function(c, i){
    var network = (c.rede && G[c.rede]) ? c.rede : nameChain(c.loja);
    return html`<li data-k="${i}"><input type="checkbox" class="circle" .checked=${live(!!network)} aria-label="Guardar cupom"><textarea
      class="field grow" rows="1" aria-label="Benefício" .value=${valorVivo(c.beneficio)}></textarea><select
      class="field" aria-label="Loja"><option value="">Qual loja?${c.loja ? ' (' + asText(c.loja) + ')' : ''}</option>${stores.map(function(id){ return html`<option value="${id}" .selected=${live(id === network)}>${G[id].nome}</option>`; })}</select>${
      c.codigo ? html`<span class="chip">${c.codigo}</span>` : ''}${c.valido_ate ? html`<span class="chip warn">Até ${brDate(c.valido_ate)}</span>` : ''}</li>`;
  })), $('coupon-items'));
  $('coupon-items').dataset.lidos = JSON.stringify(coups);
  $('coupon-add-row').hidden = false;
}
$('coupon-items').addEventListener('change', function(e){
  var sel = e.target.closest('select'); if (!sel) return;
  sel.parentNode.querySelector('input[type=checkbox]').checked = !!sel.value;
});
$('coupon-read').addEventListener('click', function(){
  var b = this, msg = $('coupon-msg');
  if (!couponPhotos.length) return;
  travar(b); msg.className = 'hint'; msg.textContent = 'A IA está lendo ' + (couponPhotos.length > 1 ? 'os prints…' : 'o print…');
  if (MODE !== 'addon'){
    coupT = setTimeout(function(){
      b.disabled = false;
      showReadCoupons([{loja:'Drogaria Lua', beneficio:'15% em vitamina C', condicao:'Ativado no app da loja', valido_ate:total(todayISO(), 9)}, {loja:'Atacado Estrela', codigo:'ESTRELA10', beneficio:'R$ 10 acima de R$ 150', valido_ate:total(todayISO(), 5)}]);
      msg.textContent += ' No Home Assistant, a IA lê seus prints de verdade.';
    }, 900);
    return;
  }
  var turn = ++COUP_TURN;
  sendJson('api/ler-lista', {imagens:couponPhotos, tipo:'cupons'}, 'Não consegui enviar. Os prints podem estar grandes demais.')
    .then(function(j){ if (turn === COUP_TURN) awaitReading(j.id, {isCurrent:function(){ return turn === COUP_TURN; }, ready:function(res){ b.disabled = false; readCoupons(res); },
      failure:function(err){ b.disabled = false; msg.className = 'hint err'; msg.textContent = err; }}); })
    .catch(function(e){ if (turn !== COUP_TURN) return; b.disabled = false; msg.className = 'hint err'; msg.textContent = errorMsg(e); });
});
$('coupon-add').addEventListener('click', function(){
  var readSet = JSON.parse($('coupon-items').dataset.lidos || '[]'), newOnes = 0;
  [].forEach.call($('coupon-items').querySelectorAll('li'), function(li){
    var c = readSet[Number(li.dataset.k)], network = li.querySelector('select').value, ben = cuts(li.querySelector('textarea').value.trim(), NAME);
    if (!c || !li.querySelector('input[type=checkbox]').checked || !network || ben.length < 2) return;
    if (hasCoupon({rede:network, beneficio:ben, codigo:c.codigo})) return;
    state.cupons_meus.push({id:'meu-' + Date.now().toString(36) + '-' + newOnes, rede:network, beneficio:ben, codigo:c.codigo || null, condicao:c.condicao || '', valido_ate:c.valido_ate || null, produto:c.produto || '', criado:todayISO()});
    newOnes++;
  });
  if (!newOnes){ $('coupon-msg').className = 'hint err'; $('coupon-msg').textContent = 'Marque pelo menos um cupom e escolha a loja.'; return; }
  couponCloses();
  save(newOnes > 1 ? newOnes + ' cupons guardados' : 'Cupom guardado');
  renderScreenOffers(); renderHero();
});
function deleteCoupon(i, what){ return html`<button type="button" class="ghost big risk" data-cup="${i}" aria-label="Apagar o cupom ${what}">${IC_L.lixo}Apagar</button>`; }
/* Os cupons da casa que não são desta aba: os de outro tipo de loja e, no fim, recolhidos, os vencidos e os já usados */
function renderOtherCoupons(storesDue){
  var isOver = function(k){ return !!k.usado || !!k.valido_ate && daysUntil(k.valido_ate) < 0; }, here = myCoupons(CAT.id).map(function(c){ return c.i; });
  var all = state.cupons_meus.map(function(k, i){ return {k:k, i:i}; }).filter(function(x){ return findCoupon(x.k); }).sort(function(a, b){ return (a.k.valido_ate || '9999') < (b.k.valido_ate || '9999') ? -1 : 1; });
  var row = function(x){
    var k = x.k, v = validity({valido_ate:k.valido_ate, status:'confirmado'});
    return html`<li class="row coupon-row"><span class="r-name">${k.beneficio}<small>${nameOfStoreId(k.rede)}${k.produto ? ' · para ' + asText(k.produto) : ''}${k.codigo ? ' · código ' + asText(k.codigo) : k.escrito ? '' : ' · já está no app'}</small>${isOver(k) ? '' : usedButton(k, x.i)}</span><span
      class="coupon-end"><span class="chip ${k.usado ? '' : v.k}">${k.usado ? 'Usado' : v.t}</span>${deleteCoupon(x.i, k.beneficio)}</span></li>`;
  };
  var others = all.filter(function(x){ return !isOver(x.k) && here.indexOf(x.i) < 0; }), over = all.filter(function(x){ return isOver(x.k); });
  draw(others.length ? html`<h3>De outras lojas</h3><ul class="rows">${others.map(row)}</ul>` : '', $('coupon-list'));
  draw(storesDue.length || over.length ? html`<details class="inactive" data-inat="cupons" ?open=${live(!!OVERDUE_OPEN)}><summary>${over.some(function(x){ return x.k.usado; }) ? 'Vencidos e usados' : 'Vencidos'} (${storesDue.length + over.length})</summary>${
    storesDue.length ? html`<div class="tickets">${storesDue}</div>` : ''}<ul class="rows">${over.map(row)}</ul></details>` : '', $('tickets-inactive'));
}
/* Cupons e clubes: a um toque e, no monitor largo, sempre ao lado das ofertas */
export function showCoupons(open, goes){
  var b = $('open-coupons'); b.setAttribute('aria-expanded', String(open)); $('v-ofertas').classList.toggle('shows-coupons', open);
  if (open && goes) $('cupSec').scrollIntoView({block:'start', behavior:'smooth'});
}
$('open-coupons').addEventListener('click', function(){ showCoupons(this.getAttribute('aria-expanded') !== 'true', true); });
/* o cupom que já foi usado sai da conta */
export function usesCoupon(i){
  var c = state.cupons_meus[i]; if (!c) return;
  keepForUndo(undoCopy(['cupons_meus'])); c.usado = todayISO(); save(false); toastUndo('Cupom usado: fora da conta'); everything();
}
$('cupSec').addEventListener('click', function(e){
  var used = e.target.closest('[data-coupon-used]'); if (used) return usesCoupon(Number(used.dataset.couponUsed));
  var b = e.target.closest('[data-cup]'); if (!b) return;
  keepForUndo(undoCopy(['cupons_meus']));
  state.cupons_meus.splice(Number(b.dataset.cup), 1);
  save(false); toastUndo('Cupom apagado'); renderScreenOffers(); renderHero();
});
