/* O histórico da lista. */
import { forNow, wantsNow } from "../helpers/item-wait.js";
import { newItem, KEPT_FIELDS, markSince, ofHistory } from "../helpers/price-math.js";
import { drawIcon } from "../components/icons.js";
import { everything } from "../core/navigation.js";
import { byName, itemFromList } from "../helpers/find-item.js";
import { asList, byBlocked } from "../helpers/lists.js";
import { changeList } from "../components/selection.js";
import { toast } from "../api/server.js";
import { arr, $ } from "../core/boot.js";
import { tidiesTiles } from "../core/new-from-correria.js";
import { save } from "../core/save.js";
import { DEPARTMENTS, state, FAIR } from "../core/state.js";
import { brDate, todayISO, norm, hasAll } from "../helpers/format.js";
import { qtyOf } from "../helpers/quantity.js";
import * as icons from "../shared/icon-set.js";
import { draw, html, chunks } from "../shared/lit.js";
import { addList } from "./item-window.js";
import { closePanels } from "./list-photo.js";
import { renderList } from "./list.js";
import { canPut } from "./lists.js";
import { likeOnList } from "./same-question.js";
import { renderScreenOffers } from "./offers.js";

// ===== Histórico: o que já esteve na lista (removido ou limpo), do mais comprado para o menos =====
export function goesToHistory(items){
  var today = todayISO();
  items.forEach(function(it){
    var h = byName(state.historico, it.produto);
    if (!h){ h = {produto:it.produto, compras:[]}; state.historico.push(h); }
    arr(it.compras).forEach(function(d){ if (h.compras.indexOf(d) < 0) h.compras.push(d); });
    if (it.levou) h.levou = Object.assign({}, it.levou, h.levou);
    h.saiu = today;
    KEPT_FIELDS.forEach(function(f){ if (it[f]) h[f] = it[f]; else if (f !== 'ean' && f !== 'foto') h[f] = undefined; });
  });
}
// two: a pessoa já disse que é outro item. Sem isso, o que se parece com um da lista leva a pergunta junto
export function goesOnList(name, department, qtyCount, two){  // item novo ou de volta do histórico, com as compras de antes (só com uma lista aberta: canPut)
  if (!canPut()) return null;
  var target = addList(), wasThere = !!byName(state.historico, name), it = newItem(name, {listas:target ? [target] : undefined});
  if (DEPARTMENTS[department] || department === FAIR) it.setor = department;
  if (qtyCount > 0) it.qtd = qtyCount > 1 ? qtyCount : undefined;
  if (!two) it.parecido_com = likeOnList(it.produto) || undefined;
  state.lista.push(it);
  return wasThere;
}
// O item que já está em outra lista (ou em nenhuma), ou que espera (em casa, sem pressa, mais tarde), entra também na escolhida, com a quantidade maior; devolve o item, ou null
export function isElsewhere(it){ var target = addList(); return !!it && (!forNow(it) || (!!target && !asList(it, target))); }
export function joinsList(name, qtyCount){
  var it = byName(state.lista, name);
  if (!isElsewhere(it)) return null;
  if (addList() && !asList(it, addList())) it.listas = arr(it.listas).concat([addList()]);
  if (!forNow(it)) wantsNow(it);
  if (qtyCount > qtyOf(it)) it.qtd = qtyCount;
  return it;
}
export var HIST_OPEN = false;
export function setHISTOPEN(v) { return (HIST_OPEN = v); }
export function historyOrder(){
  var last = function(x){ return x.compras.length ? x.compras.toSorted().pop() : ''; };
  var inList = new Set(state.lista.map(function(i){ return norm(i.produto); }));
  return state.historico.filter(function(x){ return !inList.has(norm(x.produto)); })
    .sort(function(a, b){ return (b.compras.length - a.compras.length) || last(b).localeCompare(last(a)) || String(b.saiu).localeCompare(String(a.saiu)); });
}
export function renderHist(){
  var allItems = historyOrder(), q = norm($('new-item').value || '');
  $('histN').hidden = !allItems.length; $('histN').textContent = allItems.length > 99 ? '99+' : String(allItems.length);
  // O Histórico só com itens, sem a explicação
  if (!allItems.length) HIST_OPEN = false;
  $('histBtn').hidden = !allItems.length; tidiesTiles();
  $('histBtn').setAttribute('aria-expanded', String(HIST_OPEN));
  $('histBox').hidden = !HIST_OPEN;
  if (!HIST_OPEN) return;
  var lst = q ? allItems.filter(function(x){ return hasAll(norm(x.produto), q); }) : allItems;
  $('histMeta').textContent = q ? (lst.length ? 'Com "' + $('new-item').value.trim() + '":' : 'Nada com "' + $('new-item').value.trim() + '" no histórico.') : 'Do que você mais compra para o que menos compra. Toque para pôr na lista.';
  draw(chunks(lst.map(function(x){
    var n = x.compras.length, last = n ? x.compras.toSorted().pop() : '';
    var sub = n ? (n === 1 ? 'Comprou 1 vez' : 'Comprou ' + n + ' vezes') + ', a última em ' + brDate(last) : 'Saiu da lista em ' + brDate(x.saiu);
    var i = state.historico.indexOf(x);
    // o tirar do histórico no mesmo padrão do +, com o ícone de tirar
    return html`<li class="hist-row"><button type="button" class="hist-add" data-hist="${i}"><b>${x.produto}</b><small>${sub}</small></button><button
      type="button" class="hist-more" data-hist="${i}" aria-label="Pôr ${x.produto} na lista">+</button><button
      type="button" class="hist-more hist-remove" data-hist-rm="${i}" tabindex="-1" aria-label="Tirar ${x.produto} do histórico" title="Tirar do histórico">${drawIcon(icons.X)}</button></li>`;
  })), $('hist-list'));
}
$('histBtn').addEventListener('click', function(){ if (!HIST_OPEN) closePanels('hist'); HIST_OPEN = !HIST_OPEN; renderHist(); });
$('new-item').addEventListener('input', function(){ if (HIST_OPEN) renderHist(); });
$('hist-list').addEventListener('click', function(e){
  var rm = e.target.closest('[data-hist-rm]');
  if (rm){
    var t = state.historico[Number(rm.dataset.histRm)]; if (!t) return;
    changeList(function(){ state.historico.splice(state.historico.indexOf(t), 1); return '"' + t.produto + '" saiu do histórico'; });  // as compras dele voltam no Desfazer
    return;
  }
  var b = e.target.closest('[data-hist]'); if (!b) return;
  var h = state.historico[Number(b.dataset.hist)]; if (!h) return;
  if (goesOnList(h.produto) === null){ toast(byBlocked()); return; }
  $('new-item').value = '';
  $('addMsg').className = 'hint ok'; $('addMsg').textContent = '"' + h.produto + '" voltou para a lista.';
  save('"' + h.produto + '" voltou para a lista'); renderList(); renderScreenOffers(); renderHist();
});
export function swapForSimilar(it, nt){
  if (itemFromList(nt) >= 0){ toast('"' + nt + '" já está na lista'); return; }
  var stale = it.produto;
  goesToHistory([Object.assign({}, it, {produto:stale})]);
  ofHistory(it, nt);
  state.listas.forEach(function(l){ l.comprados = arr(l.comprados).map(function(k){ return k === norm(stale) ? norm(nt) : k; }); });
  it.produto = nt; it.desde = markSince(); delete it.escolha; delete it.similares; delete it.ean; delete it.foto; delete it.recusados; delete it.desconto; delete it.faixas; delete it.trocas_nao; delete it.congela; delete it.estragou;
  save('"' + stale + '" trocado por "' + nt + '"'); everything(); renderHist();
}
