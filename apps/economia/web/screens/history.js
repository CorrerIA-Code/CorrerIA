/* O histórico da lista. */
import { changeList } from "../components/selection.js";
import { toast } from "../api/server.js";
import { $, arr } from "../core/boot.js";
import { tidiesTiles } from "../core/new-from-correria.js";
import { save } from "../core/save.js";
import { DEPARTMENTS, state } from "../core/state.js";
import { brDate, todayISO, norm } from "../helpers/format.js";
import { markSince } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, chunks } from "../shared/lit.js";
import { hasAll } from "./ai-memory.js";
import { qtyOf } from "./compare.js";
import { addList } from "./item-window.js";
import { closePanels } from "./list-photo.js";
import { renderList } from "./list.js";
import { asList, canPut, byBlocked } from "./lists.js";
import { likeOnList } from "./same-question.js";
import { renderScreenOffers } from "./offers.js";

// ===== Histórico: o que já esteve na lista (removido ou limpo), do mais comprado para o menos =====
// O que o item leva para o Histórico e traz de volta (o KEPT_FIELDS do item_record.py); o código e a foto de antes continuam valendo
var KEPT_FIELDS = ['ean', 'foto', 'similares', 'setor', 'qtd', 'escolha'];
export function goesToHistory(items){
  var today = todayISO();
  items.forEach(function(it){
    var k = norm(it.produto), h = state.historico.filter(function(x){ return norm(x.produto) === k; })[0];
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
  var target = addList(), k = norm(name), h = state.historico.filter(function(x){ return norm(x.produto) === k; })[0];
  state.historico = state.historico.filter(function(x){ return norm(x.produto) !== k; });
  var it = {produto:h ? h.produto : name, compras:h ? h.compras.toSorted() : [], levou:h ? h.levou : undefined, listas:target ? [target] : undefined, desde:markSince()};  // o preço de antes não aparece
  KEPT_FIELDS.forEach(function(f){ if (h && h[f]) it[f] = h[f]; });
  if (DEPARTMENTS[department]) it.setor = department;
  if (qtyCount > 0) it.qtd = qtyCount > 1 ? qtyCount : undefined;
  if (!two) it.parecido_com = likeOnList(it.produto) || undefined;
  state.lista.push(it);
  return !!h;
}
// O item que já está em outra lista (ou em nenhuma) entra também na escolhida, com a quantidade maior; devolve o item, ou null
export function isElsewhere(it){ var target = addList(); return !!it && !!target && !asList(it, target); }
export function joinsList(name, qtyCount){
  var k = norm(name), it = state.lista.filter(function(x){ return norm(x.produto) === k; })[0];
  if (!isElsewhere(it)) return null;
  it.listas = arr(it.listas).concat([addList()]);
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
      type="button" class="hist-more hist-remove" data-hist-rm="${i}" tabindex="-1" aria-label="Tirar ${x.produto} do histórico" title="Tirar do histórico"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg></button></li>`;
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
