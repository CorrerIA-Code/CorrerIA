/* Selecionar vários e mudar de uma vez. */
import { openOtherDay } from "../screens/past-purchases.js";
import { openDaysOf } from "../screens/restock-form.js";
import { $, arr } from "../core/boot.js";
import { histScreen, putEntry } from "../core/navigation.js";
import { save } from "../core/save.js";
import { DEPARTMENTS, state } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { inSector, departmentOf } from "../helpers/price-math.js";
import { CMP, leaveCompare } from "../screens/compare.js";
import { renderHist, goesToHistory } from "../screens/history.js";
import { IC_SEL, INV_BEFORE, SELL, SELL_BACK, purchaseToday, boughtTxt, histSel, renderList, setINVBEFORE, setSELL, setSELLUNDO, setSELLINV, setSELLBACK, toastUndo } from "../screens/list.js";
import { IC_L, icList, currentList, listObj, listsOn, listName } from "../screens/lists.js";
import { renderScreenOffers } from "../screens/offers.js";
import { morePaid, itemPaid } from "../screens/paid-price.js";
import { renderRestock, putAll } from "../screens/restock.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html } from "../shared/lit.js";
import { IC_PICK, icPick } from "./icons.js";
import { renderSide } from "./nav.js";
import { T_IC, bIc } from "./title-icons.js";
import { DLG, openDialog, afterWindow, closeDialog, photoJn } from "./window.js";

function selMarked(){
  if (SELL && SELL.rep) return state.reposicao.filter(function(r){ return SELL.sel[r.id]; });
  return state.lista.filter(function(it){ return SELL && SELL.sel[norm(it.produto)]; });
}
function renderScreenSel(rep){ if (rep) renderRestock(); else renderList(); }
export function renderSel(){
  document.documentElement.classList.toggle('selection-on', !!SELL);
  $('selBar').hidden = !SELL;
  // Como no OdisseIA e no InventarIA, o X, quantos e o Todos ficam na linha de cima da lista, no lugar da contagem e do Selecionar; embaixo, só os
  // botões, sem o cartão em volta
  var top = $('sel-top'), place = SELL && $(SELL.rep ? 'restock-bar' : 'list-bar');
  top.hidden = !SELL;
  if (place && top.previousElementSibling !== place) place.after(top);
  var bar = $('selBar'), end = SELL && $(SELL.rep ? 'restock-items' : 'wish');
  if (end && bar.previousElementSibling !== end) end.after(bar);
  if (!SELL) return;
  var n = selMarked().length, allItems = n > 0 && arr(SELL.vis).every(function(k){ return SELL.sel[k]; });
  $('selN').textContent = n ? (n === 1 ? '1 selecionado' : n + ' selecionados') : 'Selecionar';
  draw([IC_SEL.todos, allItems ? 'Nenhum' : 'Todos'], $('sel-all'));
  if (SELL.rep){
    draw(html`<button type="button" class="btn" id="sel-put-rep" ?disabled=${!n}>${bIc('plus')}Pôr na lista</button><button type="button" class="ghost big" id="sel-days-rep" ?disabled=${!n}>${bIc('clock')}Mudar os dias</button><button type="button" class="ghost big risk" id="sel-delete-rep" ?disabled=${!n}>${IC_SEL.apagar}Apagar</button>`, $('sel-actions'));
    return;
  }
  draw(html`<button type="button" class="ghost big" id="sel-bought" ?disabled=${!n}>${IC_SEL.comprei}Comprei hoje</button><button type="button" class="ghost big" id="sel-other-day" ?disabled=${!n}>${bIc('history')}Foi outro dia</button><button type="button" class="btn" id="sel-edit" ?disabled=${!n}>${IC_SEL.alterar}${n ? 'Alterar ' + (n === 1 ? '1 item' : n + ' itens') : 'Alterar'}</button>`, $('sel-actions'));
}
/* O Alterar abre uma janela, como no OdisseIA e no InventarIA. Cada campo começa em Manter; as escolhas são botões com a borda, do mesmo tamanho,
   numa grade até a borda do campo, a escolhida cheia na cor do app; embaixo, o Tirar da lista (ou o Tirar desta lista) e o Salvar, do mesmo tamanho.
   Mudou algo e fechou: «Salvar as mudanças?». */
var IC_SAME = desenhoSvg(icons.EQUAL);
var IC_WHERE = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.STORE)}</svg>`;
function altBody(){
  var alt = SELL.alt, otherOnes = state.listas.filter(function(l){ return l.id !== currentList(); });
  var labelText = currentList() ? 'Mover para a lista' : 'Pôr na lista';
  var bt = function(field, v, name, ic){ return html`<button type="button" data-selcampo="${field}" data-v="${v}" aria-pressed="${alt[field] === v}">${icPick(ic)}<span>${name}</span></button>`; };
  return html`<div class="window-form sel-alt"><div
    class="window-field"><div class="window-heading">${IC_WHERE}Onde comprar</div><div class="seg choices" data-choice-grid role="group" aria-label="Onde comprar">${
      // Até 3 por linha
      bt('setor', '', 'Manter', IC_SAME)}${bt('setor', 'auto', 'Automático', T_IC.zap)}${
      Object.keys(DEPARTMENTS).map(function(s){ return bt('setor', s, DEPARTMENTS[s], IC_PICK[s]); })}</div></div>${
    listsOn() && otherOnes.length ? html`<div class="window-field"><div class="window-heading">${IC_L.lista}${labelText}</div><div class="seg choices" data-choice-grid role="group" aria-label="${labelText}">${
      bt('lista', '', 'Manter', IC_SAME)}${otherOnes.map(function(l){ return bt('lista', l.id, l.nome, icList(l.id)); })}</div></div>` : ''}<div
    class="row-form window-actions"><button type="button" class="ghost big risk" id="sel-remove">${IC_SEL.apagar}${currentList() ? 'Tirar desta lista' : 'Tirar da lista'}</button
    ><button type="button" class="btn" id="sel-save" disabled>${IC_SEL.salvar}Salvar</button></div></div>`;
}
function openAlt(){
  var n = selMarked().length;
  if (!SELL || SELL.rep || !n) return;
  SELL.alt = {setor:'', lista:''};
  openDialog('Alterar ' + (n === 1 ? '1 item' : n + ' itens'), '', altBody(), function(e){ var b = e.target.closest('button'); if (b) selClick(b); });
  draw(IC_SEL.alterar, $('window-ic'));
  DLG.sel = true;
  DLG.aoFechar = function(){ if (SELL) SELL.alt = null; };
  DLG.fotoDe = function(){ return JSON.stringify(SELL && SELL.alt); };
  DLG.foto = photoJn();
  DLG.salvar = function(){ selClick($('sel-save')); };
}
// fecha a janela do Alterar e faz depois de a entrada dela sair do histórico (a da seleção fica por baixo)
function afterAlt(fn){ if (DLG && DLG.sel){ DLG.foto = null; closeDialog(); afterWindow(fn); } else fn(); }
export function enterSel(k, rep){
  if (SELL) return;
  if (CMP) leaveCompare();
  setSELL({sel:{}, alt:null, lista:currentList(), rep:!!rep});
  $('toast').hidden = true;
  if (k) SELL.sel[k] = true;
  if (!histSel()){ var s = SELL; putEntry(function(){ return {tela:histScreen() || undefined, sell:true}; }, function(){ return SELL === s; }); }
  renderScreenSel(rep);
}
export function leaveSel(){
  if (!SELL) return;
  var rep = SELL.rep;
  setSELL(null); renderSel(); renderScreenSel(rep);
  if (histSel()){ setSELLBACK(true); try { history.back(); } catch { setSELLBACK(null); } }
}
// Tudo o que muda a lista num toque passa por aqui. O fazer muda e devolve o aviso; o que muda vira uma cópia antes (o Desfazer volta a lista, o
// histórico, as listas prontas e a Reposição como eram) mais: o outro botão do aviso (o Quanto pagou?), antes do Desfazer
export function changeList(make, more){
  var photo = function(){ return JSON.stringify({lista:state.lista, historico:state.historico, listas:state.listas, reposicao:state.reposicao}); }, before = photo();
  setINVBEFORE([]);
  var msg = make();
  if (photo() === before && !$('toast').hidden && $('sel-undo')) return;  // O segundo toque não mudou nada: fica o Desfazer do primeiro
  setSELLUNDO(before);
  save(false); toastUndo(msg, more);
  setSELLINV(INV_BEFORE);  // Os consumíveis avisados como comprados
  renderList(); renderScreenOffers(); renderHist(); renderSide(); renderRestock();
}
function selDoes(msg, make, more){
  var its = selMarked();
  changeList(function(){ make(its); leaveSel(); return msg; }, more);
}
// o item em mais de uma lista pronta sai só da `a`; os outros saem de tudo e ficam no histórico
export function removeFromList(its, a){
  its.forEach(function(it){
    if (a && arr(it.listas).length > 1){ it.listas = arr(it.listas).filter(function(id){ return id !== a; }); return; }
    var i = state.lista.indexOf(it); if (i >= 0) goesToHistory(state.lista.splice(i, 1));
  });
}
$('selBtn').addEventListener('click', function(){ enterSel(); });
$('sel-end').addEventListener('click', function(){ leaveSel(); });
$('sel-all').addEventListener('click', function(){
  if (!SELL) return;
  var allItems = arr(SELL.vis).every(function(k){ return SELL.sel[k]; });
  SELL.sel = {}; if (!allItems) SELL.vis.forEach(function(k){ SELL.sel[k] = true; });
  renderScreenSel(SELL.rep);
});
$('selBar').addEventListener('click', function(e){ var b = e.target.closest('button'); if (b) selClick(b); });
function selClick(b){
  if (!b || !SELL) return;
  if (b.dataset.selcampo){
    SELL.alt[b.dataset.selcampo] = b.dataset.v;
    [].forEach.call(b.parentNode.children, function(x){ x.setAttribute('aria-pressed', String(x === b)); });
    $('sel-save').disabled = !(SELL.alt.setor || SELL.alt.lista);
    return;
  }
  if (b.id === 'sel-edit'){ openAlt(); return; }
  if (b.id === 'sel-put-rep'){ var put = selMarked().map(function(r){ return r.nome; }); leaveSel(); putAll(put); return; }
  if (b.id === 'sel-days-rep'){ openDaysOf(selMarked()); return; }
  if (b.id === 'sel-delete-rep'){  // Os itens marcados saem da Reposição; o aviso tem o Desfazer
    var ms = selMarked();
    if (!ms.length) return;
    selDoes(ms.length === 1 ? '"' + ms[0].nome + '" saiu da reposição' : ms.length + ' itens saíram da reposição', function(its){
      state.reposicao = state.reposicao.filter(function(r){ return its.indexOf(r) < 0; });
    });
    return;
  }
  if (b.id === 'sel-bought'){
    var lo = listObj(currentList()), ms = selMarked(), n = ms.length;
    selDoes(boughtTxt(n), function(its){ purchaseToday(its, lo); }, n === 1 ? morePaid(itemPaid(ms[0])) : null);
    return;
  }
  if (b.id === 'sel-other-day'){
    var at = listObj(currentList()), picked = selMarked(), many = picked.length;
    openOtherDay(many === 1 ? picked[0].produto : many + ' itens', function(day){
      selDoes(boughtTxt(many, day), function(its){ purchaseToday(its, at, day); }, many === 1 ? morePaid(itemPaid(picked[0], day)) : null);
    });
    return;
  }
  if (b.id === 'sel-remove'){
    var a = currentList(), nr = selMarked().length;
    afterAlt(function(){ selDoes((nr === 1 ? '1 item saiu' : nr + ' itens saíram') + (a ? ' de ' + listName(a) : ' da lista e ' + (nr === 1 ? 'ficou' : 'ficaram') + ' no histórico'), function(its){
      removeFromList(its, a);
    }); });
    return;
  }
  if (b.id === 'sel-save'){
    var alt = SELL.alt, ns = selMarked().length;
    if (!alt || (!alt.setor && !alt.lista)){ afterAlt(function(){}); return; }
    afterAlt(function(){ selDoes((ns === 1 ? '1 item alterado' : ns + ' itens alterados'), function(its){
      its.forEach(function(it){
        if (alt.setor === 'auto') delete it.setor; else if (alt.setor) it.setor = alt.setor;
        if (alt.setor && it.escolha && !inSector(departmentOf(it.produto))(it.escolha.rede)) delete it.escolha;  // a escolha de outro setor sai junto
        if (alt.lista){
          var ls = arr(it.listas).filter(function(id){ return id !== currentList(); });
          if (ls.indexOf(alt.lista) < 0) ls.push(alt.lista);
          it.listas = ls;
        }
      });
    }); });
  }
}
window.addEventListener('popstate', function(){
  if (SELL_BACK){ setSELLBACK(null); return; }  // a entrada desfeita ao sair
  if (SELL && !histSel()){ var rp = SELL.rep; setSELL(null); renderSel(); renderScreenSel(rp); }  // o Voltar do celular
});
// segurar o dedo num item (no celular, o contextmenu) começa o Selecionar com ele marcado
$('wish').addEventListener('contextmenu', function(e){
  var li = e.target.closest && e.target.closest('#wish li[data-k]');
  if (!li || SELL || CMP) return;
  e.preventDefault();
  if (navigator.vibrate) navigator.vibrate(12);
  enterSel(li.dataset.k);
});
