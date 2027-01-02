/* Onde dá para economizar: as trocas por um similar que deixam a lista mais barata, cada uma para marcar, com o total de como ela fica. Quem acha as trocas é
   o servidor (services/swaps.py); a troca é a escolha do similar no item, que se desfaz. */
import { noHA, toast } from "../api/server.js";
import { followSearch } from "../api/search.js";
import { fieldIcon } from "../components/item-fields.js";
import { changeList } from "../components/selection.js";
import { bIc } from "../components/title-icons.js";
import { afterWindow, closeDialog, DLG, openDialog } from "../components/window.js";
import { $, arr, brl } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { MODE, state } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { oneDraw } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { draw, html, live } from "../shared/lit.js";
import { CHECK } from "./list.js";
import { computeRoute } from "./route.js";

var SWAPS = null, SWAP_CHUNK = 8;  // quantos itens o servidor aceita por pedido de busca
export function swapsButton(){ return MODE === 'addon' ? html`<button type="button" class="ghost big" id="save-more">${fieldIcon(icons.ARROW_RIGHT_LEFT)}<span>Onde dá para economizar</span></button>` : ''; }
function itemOfSwap(s){ return state.lista.filter(function(i){ return norm(i.produto) === norm(s.item); })[0]; }
function choiceOfSwap(s){ return {rede:s.rede, q:s.quantidade, obs:s.por, sim:true}; }
function routeTotal(){ var c = computeRoute(); return c.rec ? c.rec.pl.total : 0; }
/* O total do Roteiro com estas trocas: a conta de sempre, com a escolha posta e tirada na mesma hora */
export function totalWith(swaps){
  var before = swaps.map(function(s){ var it = itemOfSwap(s), e = it && it.escolha; if (it) it.escolha = choiceOfSwap(s); return [it, e]; });
  try { return oneDraw(routeTotal); } finally { before.toReversed().forEach(function(b){ if (b[0]) b[0].escolha = b[1]; }); }
}
function markedSwaps(){ return SWAPS.trocas.filter(function(s){ return SWAPS.ok[s.item]; }); }
function swapRow(s, k){
  return html`<div class="purchase-line"><button type="button" class="purchase-l" role="checkbox" aria-checked="${live(String(!!SWAPS.ok[s.item]))}" data-swap="${k}"><span class="sel-brand" aria-hidden="true">${CHECK}</span><span
    class="purchase-t"><b>${s.item} por ${s.por}</b><small class="num">${brl.format(s.preco)} no ${s.loja}, em vez de ${brl.format(s.agora)}</small></span><span class="purchase-v num">−${brl.format(s.menos)}</span></button><button
    type="button" class="link swap-no" data-swap-no="${k}" aria-label="${'Não quero trocar ' + s.item + ' por ' + s.por}">Não quero</button></div>`;
}
function drawSwaps(){
  if (!SWAPS || !$('swap-rows')) return;
  var l = SWAPS.trocas, ok = markedSwaps(), total = totalWith(ok), less = Math.round((SWAPS.total - total) * 100) / 100, missing = SWAPS.faltam.length;
  draw(html`${l.length ? html`<p class="hint">Marque o que aceita trocar. Cada troca vira a sua escolha no item, e dá para desfazer.</p><div class="purchase-list">${l.map(swapRow)}</div>`
    : html`<p class="empty">Nenhuma troca por um similar deixa a lista mais barata agora.</p>`}${
    missing ? html`<p class="hint swap-missing">${missing === 1 ? 'Ninguém procurou similares de 1 item.' : 'Ninguém procurou similares de ' + missing + ' itens.'} A busca leva alguns minutos.</p><button type="button" class="ghost big ic-btn" id="swap-search">${bIc('search')}Procurar similares</button>` : ''}`, $('swap-rows'));
  draw(html`<b>${brl.format(total)}</b><span>${less >= 0.01 ? brl.format(less) + ' a menos no total' : 'o total de agora'}</span>`, $('swap-total'));
  $('swap-go').disabled = !ok.length;
}
function openSwaps(){
  fetch('api/trocas', {cache:'no-store'}).then(function(r){ return r.ok ? r.json() : Promise.reject(new Error()); }).then(function(j){
    var here = computeRoute().itens.map(function(x){ return norm(x.it.produto); }), inRoute = function(name){ return here.indexOf(norm(name)) >= 0; };
    SWAPS = {trocas:arr(j.trocas).filter(function(s){ return inRoute(s.item); }), faltam:arr(j.faltam).filter(inRoute), ok:{}, total:totalWith([])};
    openDialog('Onde dá para economizar', '', html`<div id="swap-rows"></div><div class="row-form window-actions purchase-footer"><p class="purchase-tot num" id="swap-total" aria-live="polite"></p><button type="button" class="btn" id="swap-go">${bIc('check')}Trocar as marcadas</button></div>`, clicksSwap);
    draw(fieldIcon(icons.ARROW_RIGHT_LEFT), $('window-ic'));
    DLG.aoFechar = function(){ SWAPS = null; };
    drawSwaps();
  }).catch(function(){ toast(noHA()); });
}
function clicksSwap(e){
  if (!SWAPS) return;
  var one = e.target.closest('[data-swap]'), no = e.target.closest('[data-swap-no]');
  if (one){ var s = SWAPS.trocas[Number(one.dataset.swap)]; if (SWAPS.ok[s.item]) delete SWAPS.ok[s.item]; else SWAPS.ok[s.item] = 1; drawSwaps(); return; }
  if (no){ refusesSwap(SWAPS.trocas[Number(no.dataset.swapNo)]); return; }
  if (e.target.closest('#swap-search')){ asksSimilars(SWAPS.faltam); return; }
  if (e.target.closest('#swap-go')) doesSwaps(markedSwaps());
}
function refusesSwap(s){
  var it = itemOfSwap(s);
  SWAPS.trocas = SWAPS.trocas.filter(function(x){ return x !== s; }); delete SWAPS.ok[s.item];
  if (it){ it.trocas_nao = arr(it.trocas_nao).filter(function(n){ return norm(n) !== norm(s.por); }).concat([s.por]).slice(-30); save(s.por + ' não volta a ser oferecido em ' + it.produto); }
  drawSwaps();
}
function doesSwaps(l){
  closeDialog();
  afterWindow(function(){
    changeList(function(){ l.forEach(function(s){ var it = itemOfSwap(s); if (it) it.escolha = choiceOfSwap(s); }); return l.length === 1 ? l[0].item + ' trocado por ' + l[0].por : l.length + ' itens trocados'; });
    everything();
  });
}
// de oito em oito, que é quanto cabe num pedido; a fila do servidor faz o resto
function asksSimilars(names){
  var parts = []; for (var i = 0; i < names.length; i += SWAP_CHUNK) parts.push(names.slice(i, i + SWAP_CHUNK));
  closeDialog();
  parts.reduce(function(before, part){
    return before.then(function(){ return fetch('api/buscar-itens', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({itens:part, similares:true})}).then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || ''); }); }); });
  }, Promise.resolve()).then(function(){ toast('Procurando similares. Quando a busca terminar, toque de novo em Onde dá para economizar.'); followSearch(false); })
    .catch(function(e){ toast(e.message || noHA()); });
}
$('route-result').addEventListener('click', function(e){ if (e.target.closest('#save-more')) openSwaps(); });
