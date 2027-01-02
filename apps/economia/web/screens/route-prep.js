/* A Preparação do Roteiro: quantas paradas, de quais listas, onde já se vai passar, como se vai e quanto se tem hoje. */
import { asList, currentList, listName, listsOn } from "../helpers/lists.js";
import { activeCategory, isTracking } from "../helpers/stores.js";
import { fitMoney } from "./route-money.js";
import { icPick, IC_PICK } from "../components/icons.js";
import { arr, brl, $ } from "../core/boot.js";
import { save } from "../core/save.js";
import { G, STORE, state, ui, user } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { norm, todayISO, km, joinWithAnd } from "../helpers/format.js";
import { pricesOf } from "../helpers/price-math.js";
import { routeVoucher, voucherNames, voucherSaid } from "../helpers/vouchers.js";
import { WAYS, wayOf } from "../helpers/travel.js";
import * as icons from "../shared/icon-set.js";
import { chunks, desenhoSvg, draw, html } from "../shared/lit.js";
import { readBrl } from "./list.js";
import { icList } from "./lists.js";
import { renderHero } from "./home.js";
import { renderItinerary, setRouteView, storeDist, leftToBuy } from "./route.js";

var WAY_ICONS = {pe:icons.FOOTPRINTS, bici:icons.BIKE, onibus:icons.BUS, carro:icons.CAR};
/* A ida de hoje, só neste aparelho e só até a meia-noite: {dia, passo: as lojas em que a pessoa já vai passar, tenho: quanto ela tem, fora: o que ficou
   para depois, comum: o que vai na embalagem comum} */
export function trip(){
  var t = ui.ida && ui.ida.dia === todayISO() ? ui.ida : null;
  return t || {dia:todayISO(), passo:[], tenho:0, fora:[], comum:[]};
}
export function setTrip(change){ ui.ida = Object.assign({}, trip(), change); saveUI(); }
// como cada pessoa vai às compras, guardado com ela
function whoKey(){ return (user && user.id) || 'casa'; }
export function wayNow(){ return state.roteiro.como[whoKey()] || 'carro'; }

// as listas do roteiro: uma ou mais das prontas, ou Nenhuma (os itens sem lista). Sem escolha guardada, a lista aberta no Agora, ou a primeira
function routeIds(){ return state.listas.map(function(l){ return l.id; }); }
export function routeLists(){
  if (!listsOn() || !state.listas.length) return [];
  var ids = routeIds(), chosen = state.roteiro.listas.filter(function(id){ return ids.indexOf(id) >= 0; });
  return chosen.length ? chosen : [currentList() || ids[0]];
}
// a chave da compra começada: a loja e as listas («semanal+churrasco»)
export function purchaseList(){ return routeLists().join('+'); }
export function listsOfKey(key){ return key ? key.split('+') : []; }
export function inLists(it, ids){ return !ids.length || ids.some(function(id){ return asList(it, id); }); }
// o item que está em duas das listas marcadas vai uma vez, com a quantidade das duas
export function timesInLists(it, ids){ return Math.max(1, ids.filter(function(id){ return asList(it, id); }).length); }

function storesToPass(){
  var has = {}, ls = routeLists();
  state.lista.forEach(function(it){ if (inLists(it, ls) && leftToBuy(it)) pricesOf(it.produto).forEach(function(y){ has[y.id] = true; }); });
  return Object.keys(STORE).filter(function(id){ return G[id] && G[id].cat !== 'online' && activeCategory(id) && isTracking(id) && has[id]; })
    .sort(function(a, b){ return storeDist(a) - storeDist(b); });
}
export function renderRouteCtrl(){
  var ro = state.roteiro, t = trip(), ls = routeLists(), way = wayNow();
  draw(chunks([1, 2, 3, 4].map(function(n){ return html`<button type="button" data-v="${n}" aria-pressed="${ro.paradas === n}">${n}</button>`; })), $('route-stops'));
  draw(chunks([['tudo', 'Lista toda', IC_PICK.lista], ['acabando', 'Acabando', IC_PICK.relogio]].map(function(o){ return html`<button type="button" data-v="${o[0]}" aria-pressed="${ro.escopo === o[0]}">${icPick(o[2])}<span>${o[1]}</span></button>`; })), $('route-scope'));
  $('route-lists-g').hidden = !ls.length;
  draw(!ls.length ? '' : chunks(routeIds().map(function(id){ return html`<button type="button" data-rl="${id}" aria-pressed="${ls.indexOf(id) >= 0}">${icPick(icList(id))}<span>${listName(id)}</span></button>`; })), $('route-lists'));
  var stores = storesToPass(), passing = t.passo.filter(function(id){ return G[id]; });
  $('route-via-g').hidden = !stores.length;
  $('route-via-val').textContent = '· ' + (passing.length ? joinWithAnd(passing.map(function(id){ return G[id].nome; })) : 'Nenhuma loja');
  draw(chunks(stores.map(function(id){ return html`<button type="button" class="pick" data-via="${id}" aria-pressed="${passing.indexOf(id) >= 0}">${icPick(desenhoSvg(icons.STORE))}<span>${G[id].nome}${STORE[id].distancia_km != null ? ' · ' + km(STORE[id].distancia_km).replace(' ', '\u00a0') : ''}</span></button>`; })), $('route-via'));
  draw(chunks(WAYS.map(function(w){ return html`<button type="button" data-way="${w[0]}" aria-pressed="${way === w[0]}">${icPick(desenhoSvg(WAY_ICONS[w[0]]))}<span>${w[1]}</span></button>`; })), $('route-way'));
  var paid = routeVoucher(), known = voucherNames();
  $('route-voucher-g').hidden = !known.length;
  draw(chunks([['', 'Qualquer loja', icons.STORE]].concat(known.map(function(n){ return [n, n, icons.WALLET]; })).map(function(o){ return html`<button type="button" data-voucher="${o[0]}" aria-pressed="${paid === o[0]}">${icPick(desenhoSvg(o[2]))}<span>${o[1]}</span></button>`; })), $('route-voucher'));
  if (document.activeElement !== $('route-money')) $('route-money').value = t.tenho ? t.tenho.toFixed(2).replace('.', ',') : '';
  $('route-prep-val').textContent = '· ' + ['Até ' + ro.paradas + (ro.paradas > 1 ? ' paradas' : ' parada'), ls.length > 1 ? joinWithAnd(ls.map(listName)) : '', ro.escopo === 'acabando' ? 'só o que acaba' : 'lista toda',
    passing.length ? 'passando em ' + joinWithAnd(passing.map(function(id){ return G[id].nome; })) : '', way !== 'carro' ? wayOf(way)[1].toLowerCase() : '', paid ? 'só onde passa o ' + voucherSaid(paid) : '', t.tenho ? 'com ' + brl.format(t.tenho) : ''].filter(Boolean).join(', ');
}
function redo(){ setRouteView(null); renderItinerary(); renderHero(); }
function clicks(id, fn){ $(id).addEventListener('click', function(e){ var b = e.target.closest('button'); if (b){ fn(b.dataset); redo(); } }); }
clicks('route-stops', function(d){ state.roteiro.paradas = Number(d.v); save(); });
clicks('route-scope', function(d){ state.roteiro.escopo = d.v; save(); });
// marcar outra lista junta as duas; a última não desmarca
clicks('route-lists', function(d){
  var now = routeLists(), i = now.indexOf(d.rl), next = i < 0 ? now.concat([d.rl]) : now.length > 1 ? now.filter(function(id){ return id !== d.rl; }) : now;
  state.roteiro.listas = routeIds().filter(function(id){ return next.indexOf(id) >= 0; }); save();
});
// uma ou duas lojas; a terceira tira a primeira
clicks('route-via', function(d){
  var now = trip().passo;
  setTrip({passo:now.indexOf(d.via) >= 0 ? now.filter(function(id){ return id !== d.via; }) : now.concat([d.via]).slice(-2)});
});
clicks('route-voucher', function(d){ state.roteiro.vale = d.voucher || undefined; save(); });
clicks('route-way', function(d){ state.roteiro.como[whoKey()] = d.way === 'carro' ? undefined : d.way; save(); });
$('route-money').addEventListener('change', function(){
  setTrip({tenho:readBrl(this.value), fora:[], comum:[]}); fitMoney(); redo();
});
export function isLeftForLater(it){ return trip().fora.indexOf(norm(it.produto)) >= 0; }
export function takesCommon(it){ return arr(trip().comum).indexOf(norm(it.produto)) >= 0; }
