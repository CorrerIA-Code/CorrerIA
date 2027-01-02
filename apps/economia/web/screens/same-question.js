/* «Já há Leite integral 1 L. É o mesmo?»: o nome novo que se parece com um da lista. Nunca junta sozinho. O mesmo do services/same_question.py. */
import { $, arr } from "../core/boot.js";
import { save } from "../core/save.js";
import { state } from "../core/state.js";
import { itemFromList } from "../helpers/find-item.js";
import { cuts, norm } from "../helpers/format.js";
import { resemblingName } from "../helpers/same-item.js";
import { draw, html, nothing } from "../shared/lit.js";
import { NAME } from "../shared/text-sizes.js";
import { joinsList, renderHist } from "./history.js";
import { addList } from "./item-window.js";
import { renderList, setSELLUNDO, toastUndo } from "./list.js";
import { listObj } from "./lists.js";
import { renderScreenOffers } from "./offers.js";
import { setADDOTHER } from "./restock-form.js";
import { renderRestock } from "./restock.js";

/* O item da lista que pode ser este nome, ou ''. O de nome igual não é pergunta: já é ele */
export function likeOnList(name){
  var k = norm(name);
  if (!k || itemFromList(name) >= 0) return '';
  return resemblingName(name, state.lista.map(function(i){ return i.produto; })) || '';
}
export function sameAsk(like, name){
  return html`<div class="same-ask"><p class="hint">${name ? html`<b>${name}</b> entrou na lista. ` : ''}Já há <b>${like}</b>. É o mesmo?</p><div class="row-form"><button
    type="button" class="ghost big" data-same="yes">É o mesmo</button><button type="button" class="ghost big" data-same="two">São dois</button></div></div>`;
}
/* O item que já estava entra na lista da janela e, comprado nesta rodada, volta a faltar */
export function putAgain(name){
  var joined = joinsList(name), ready = listObj(addList());
  if (ready) ready.comprados = arr(ready.comprados).filter(function(k){ return k !== norm(name); });
  return joined;
}

// ----- a janela Novo item: a pergunta embaixo do nome -----
var TWO = '', WAITS = null, askT = null;  // WAITS: {k, other}, o Adicionar que espera a resposta
function typed(){ return cuts($('new-item').value.trim(), NAME); }
function renderNewAsk(){
  var name = typed(), like = name.length > 2 && norm(name) !== TWO ? likeOnList(name) : '';
  if (!like) WAITS = null;
  draw(like ? sameAsk(like) : nothing, $('new-same'));
  $('new-same').hidden = !like;
  return like;
}
/* Antes de o item entrar: true com a pergunta ainda sem resposta */
export function asksBefore(other){
  var like = renderNewAsk();
  if (like){ WAITS = {k:norm(typed()), other:other}; $('new-same').scrollIntoView({block:'nearest'}); }
  return !!like;
}
export function clearNewAsk(){ TWO = ''; WAITS = null; clearTimeout(askT); draw(nothing, $('new-same')); $('new-same').hidden = true; }
$('new-item').addEventListener('input', function(){ clearTimeout(askT); askT = setTimeout(renderNewAsk, 300); });
/* onSame(nome, abrir outro): o que fazer com o item que já estava, quando a pessoa diz que é ele */
export function onNewAnswer(onSame){
  $('new-same').addEventListener('click', function(e){
    var b = e.target.closest('[data-same]'); if (!b) return;
    var like = likeOnList(typed()), waited = WAITS && WAITS.k === norm(typed()) ? WAITS : null;
    if (b.dataset.same === 'yes'){ if (like) onSame(like, !!waited && waited.other); return; }
    TWO = norm(typed()); renderNewAsk();
    if (waited){ setADDOTHER(waited.other); $('addForm').requestSubmit(); }
  });
}

// ----- o que entrou sem ninguém para responder (a lista do Home Assistant, outro módulo): a pergunta em cima da lista -----
function waitingItems(){
  return state.lista.filter(function(i){ return i.parecido_com && norm(i.parecido_com) !== norm(i.produto) && itemFromList(i.parecido_com) >= 0; });
}
export function renderSameAsks(){
  var items = waitingItems(), el = $('list-same');
  el.hidden = !items.length;
  draw(items.map(function(i){ return html`<div data-k="${norm(i.produto)}">${sameAsk(state.lista[itemFromList(i.parecido_com)].produto, i.produto)}</div>`; }), el);
}
/* É o mesmo: o novo sai, e o que já estava fica com as listas e as compras dele, e volta a faltar */
export function joinItems(item, kept){
  var lists = arr(item.listas), days = arr(kept.compras).concat(arr(item.compras).filter(function(d){ return arr(kept.compras).indexOf(d) < 0; }));
  kept.compras = days.sort();
  if (item.levou) kept.levou = Object.assign({}, item.levou, kept.levou);
  if (lists.length) kept.listas = arr(kept.listas).concat(lists.filter(function(l){ return arr(kept.listas).indexOf(l) < 0; }));
  state.listas.forEach(function(l){ if (lists.indexOf(l.id) >= 0) l.comprados = arr(l.comprados).filter(function(k){ return k !== norm(kept.produto); }); });
  state.lista = state.lista.filter(function(i){ return i !== item; });
}
$('list-same').addEventListener('click', function(e){
  var b = e.target.closest('[data-same]'), row = b && b.closest('[data-k]'), item = row && state.lista[itemFromList(row.dataset.k)];
  if (!item || !item.parecido_com) return;
  if (b.dataset.same === 'two'){ delete item.parecido_com; save('"' + item.produto + '" continua na lista'); renderList(); return; }
  var kept = state.lista[itemFromList(item.parecido_com)]; if (!kept) return;
  setSELLUNDO(JSON.stringify({lista:state.lista, historico:state.historico, listas:state.listas, reposicao:state.reposicao}));
  joinItems(item, kept);
  save(false); toastUndo('Ficou só "' + kept.produto + '"'); renderList(); renderScreenOffers(); renderHist(); renderRestock();
});
