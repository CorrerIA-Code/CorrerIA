/* Selecionar vários e mudar de uma vez. */
import { $, arr, esc } from "../core/boot.js";
import { histTela, poeEntrada } from "../core/navigation.js";
import { salvar } from "../core/save.js";
import { SETORES, estado } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { noSetor, setorDe } from "../helpers/price-math.js";
import { CMP, saiComparar } from "../screens/compare.js";
import { pintaHist, vaiProHistorico } from "../screens/history.js";
import { IC_SEL, INV_ANTES, SELL, SELL_VOLTA, compraHoje, compradosTxt, histSel, pintaLista, setINV_ANTES, setSELL, setSELL_DESFAZ, setSELL_INV, setSELL_VOLTA, toastDesfazer } from "../screens/list.js";
import { IC_L, icLista, listaAtual, listaObj, listasOn, nomeLista } from "../screens/lists.js";
import { pintaOfertasTela } from "../screens/offers.js";
import { maisPago, pagoDoItem } from "../screens/paid-price.js";
import { pintaReposicao } from "../screens/restock.js";
import { IC_PICK, icPick } from "./icons.js";
import { pintaLado } from "./nav.js";
import { T_IC } from "./title-icons.js";
import { JN, abreJanela, depoisDaJanela, fechaJanela, fotoJn } from "./window.js";

function selMarcados(){
  if (SELL && SELL.rep) return estado.reposicao.filter(function(r){ return SELL.sel[r.id]; });
  return estado.lista.filter(function(it){ return SELL && SELL.sel[norm(it.produto)]; });
}
function pintaSelTela(rep){ if (rep) pintaReposicao(); else pintaLista(); }
export function pintaSel(){
  document.documentElement.classList.toggle('selecionando', !!SELL);
  $('selBar').hidden = !SELL;
  // Como no OdisseIA e no InventarIA, o X, quantos e o Todos ficam na linha de cima da lista, no lugar da contagem e do Selecionar; embaixo, só os
  // botões, sem o cartão em volta
  var topo = $('selTopo'), lugar = SELL && $(SELL.rep ? 'repBarra' : 'listaBarra');
  topo.hidden = !SELL;
  if (lugar && topo.previousElementSibling !== lugar) lugar.after(topo);
  var bar = $('selBar'), fim = SELL && $(SELL.rep ? 'repLista' : 'wish');
  if (fim && bar.previousElementSibling !== fim) fim.after(bar);
  if (!SELL) return;
  var n = selMarcados().length, todos = n > 0 && arr(SELL.vis).every(function(k){ return SELL.sel[k]; });
  $('selN').textContent = n ? (n === 1 ? '1 selecionado' : n + ' selecionados') : 'Selecionar';
  $('selTodos').innerHTML = IC_SEL.todos + (todos ? 'Nenhum' : 'Todos');
  if (SELL.rep){  // Na Reposição, só o Apagar
    $('selAcoes').innerHTML = '<button type="button" class="ghost big perigo" id="selApagarRep"' + (n ? '' : ' disabled') + '>' + IC_SEL.apagar + 'Apagar</button>';
    return;
  }
  $('selAcoes').innerHTML = '<button type="button" class="ghost big" id="selComprei"' + (n ? '' : ' disabled') + '>' + IC_SEL.comprei + 'Comprei hoje</button><button type="button" class="btn" id="selAlterar"' + (n ? '' : ' disabled') + '>' + IC_SEL.alterar + (n ? 'Alterar ' + (n === 1 ? '1 item' : n + ' itens') : 'Alterar') + '</button>';
}
/* O Alterar abre uma janela, como no OdisseIA e no InventarIA. Cada campo começa em Manter; as escolhas são botões com a borda, do mesmo tamanho,
   numa grade até a borda do campo, a escolhida cheia na cor do app; embaixo, o Tirar da lista (ou o Tirar desta lista) e o Salvar, do mesmo tamanho.
   Mudou algo e fechou: «Salvar as mudanças?». */
var IC_IGUAL = '<path d="M5 9h14M5 15h14"/>';
var IC_ONDE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 9l1.5-5h15L21 9"/><path d="M4 9v11h16V9"/><path d="M3 9a3 3 0 0 0 6 0 3 3 0 0 0 6 0 3 3 0 0 0 6 0"/></svg>';
function corpoAlt(){
  var alt = SELL.alt, outras = estado.listas.filter(function(l){ return l.id !== listaAtual(); });
  var rot = listaAtual() ? 'Mover para a lista' : 'Pôr na lista';
  var bt = function(campo, v, nome, ic){ return '<button type="button" data-selcampo="' + campo + '" data-v="' + esc(v) + '" aria-pressed="' + (alt[campo] === v) + '">' + icPick(ic) + '<span>' + esc(nome) + '</span></button>'; };
  return '<div class="jn-form sel-alt">'
    + '<div class="jn-campo"><div class="jn-tit">' + IC_ONDE + 'Onde comprar</div><div class="seg escolhas" data-sc-grade role="group" aria-label="Onde comprar">'  // Até 3 por linha
      + bt('setor', '', 'Manter', IC_IGUAL) + bt('setor', 'auto', 'Automático', T_IC.zap)
      + Object.keys(SETORES).map(function(s){ return bt('setor', s, SETORES[s], IC_PICK[s]); }).join('') + '</div></div>'
    + (listasOn() && outras.length ? '<div class="jn-campo"><div class="jn-tit">' + IC_L.lista + rot + '</div><div class="seg escolhas" data-sc-grade role="group" aria-label="' + rot + '">'
      + bt('lista', '', 'Manter', IC_IGUAL) + outras.map(function(l){ return bt('lista', l.id, l.nome, icLista(l.id)); }).join('') + '</div></div>' : '')
    + '<div class="row-form jn-acoes"><button type="button" class="ghost big perigo" id="selRemover">' + IC_SEL.apagar + (listaAtual() ? 'Tirar desta lista' : 'Tirar da lista')
    + '</button><button type="button" class="btn" id="selSalvar" disabled>' + IC_SEL.salvar + 'Salvar</button></div></div>';
}
function abreAlt(){
  var n = selMarcados().length;
  if (!SELL || SELL.rep || !n) return;
  SELL.alt = {setor:'', lista:''};
  abreJanela('Alterar ' + (n === 1 ? '1 item' : n + ' itens'), '', corpoAlt(), function(e){ var b = e.target.closest('button'); if (b) cliqueSel(b); });
  $('jnIc').innerHTML = IC_SEL.alterar;
  JN.sel = true;
  JN.aoFechar = function(){ if (SELL) SELL.alt = null; };
  JN.fotoDe = function(){ return JSON.stringify(SELL && SELL.alt); };
  JN.foto = fotoJn();
  JN.salvar = function(){ cliqueSel($('selSalvar')); };
}
// fecha a janela do Alterar e faz depois de a entrada dela sair do histórico (a da seleção fica por baixo)
function depoisAlt(fn){ if (JN && JN.sel){ JN.foto = null; fechaJanela(); depoisDaJanela(fn); } else fn(); }
export function entraSel(k, rep){
  if (SELL) return;
  if (CMP) saiComparar();
  setSELL({sel:{}, alt:null, lista:listaAtual(), rep:!!rep});
  $('toast').hidden = true;
  if (k) SELL.sel[k] = true;
  if (!histSel()){ var s = SELL; poeEntrada(function(){ return {tela:histTela() || undefined, sell:true}; }, function(){ return SELL === s; }); }
  pintaSelTela(rep);
}
export function saiSel(){
  if (!SELL) return;
  var rep = SELL.rep;
  setSELL(null); pintaSel(); pintaSelTela(rep);
  if (histSel()){ setSELL_VOLTA(true); try { history.back(); } catch { setSELL_VOLTA(null); } }
}
// Tudo o que muda a lista num toque passa por aqui. O fazer muda e devolve o aviso; o que muda vira uma cópia antes (o Desfazer volta a lista, o
// histórico, as listas prontas e a Reposição como eram) mais: o outro botão do aviso (o Quanto pagou?), antes do Desfazer
export function mudaLista(fazer, mais){
  var antes = JSON.stringify({lista:estado.lista, historico:estado.historico, listas:estado.listas, reposicao:estado.reposicao});
  setINV_ANTES([]);
  var msg = fazer();
  setSELL_DESFAZ(antes);
  salvar(false); toastDesfazer(msg, mais);
  setSELL_INV(INV_ANTES);  // Os consumíveis avisados como comprados
  pintaLista(); pintaOfertasTela(); pintaHist(); pintaLado(); pintaReposicao();
}
function selFaz(msg, fazer, mais){
  var its = selMarcados();
  mudaLista(function(){ fazer(its); saiSel(); return msg; }, mais);
}
// o item em mais de uma lista pronta sai só da `a`; os outros saem de tudo e ficam no histórico
export function tiraDaLista(its, a){
  its.forEach(function(it){
    if (a && arr(it.listas).length > 1){ it.listas = arr(it.listas).filter(function(id){ return id !== a; }); return; }
    var i = estado.lista.indexOf(it); if (i >= 0) vaiProHistorico(estado.lista.splice(i, 1));
  });
}
$('selBtn').addEventListener('click', function(){ entraSel(); });
$('selFim').addEventListener('click', function(){ saiSel(); });
$('selTodos').addEventListener('click', function(){
  if (!SELL) return;
  var todos = arr(SELL.vis).every(function(k){ return SELL.sel[k]; });
  SELL.sel = {}; if (!todos) SELL.vis.forEach(function(k){ SELL.sel[k] = true; });
  pintaSelTela(SELL.rep);
});
$('selBar').addEventListener('click', function(e){ var b = e.target.closest('button'); if (b) cliqueSel(b); });
function cliqueSel(b){
  if (!b || !SELL) return;
  if (b.dataset.selcampo){
    SELL.alt[b.dataset.selcampo] = b.dataset.v;
    [].forEach.call(b.parentNode.children, function(x){ x.setAttribute('aria-pressed', String(x === b)); });
    $('selSalvar').disabled = !(SELL.alt.setor || SELL.alt.lista);
    return;
  }
  if (b.id === 'selAlterar'){ abreAlt(); return; }
  if (b.id === 'selApagarRep'){  // Os itens marcados saem da Reposição; o aviso tem o Desfazer
    var ms = selMarcados();
    if (!ms.length) return;
    selFaz(ms.length === 1 ? '"' + ms[0].nome + '" saiu da reposição' : ms.length + ' itens saíram da reposição', function(its){
      estado.reposicao = estado.reposicao.filter(function(r){ return its.indexOf(r) < 0; });
    });
    return;
  }
  if (b.id === 'selComprei'){
    var lo = listaObj(listaAtual()), ms = selMarcados(), n = ms.length;
    selFaz(compradosTxt(n), function(its){ compraHoje(its, lo); }, n === 1 ? maisPago(pagoDoItem(ms[0])) : null);
    return;
  }
  if (b.id === 'selRemover'){
    var a = listaAtual(), nr = selMarcados().length;
    depoisAlt(function(){ selFaz((nr === 1 ? '1 item saiu' : nr + ' itens saíram') + (a ? ' de ' + nomeLista(a) : ' da lista e ' + (nr === 1 ? 'ficou' : 'ficaram') + ' no histórico'), function(its){
      tiraDaLista(its, a);
    }); });
    return;
  }
  if (b.id === 'selSalvar'){
    var alt = SELL.alt, ns = selMarcados().length;
    if (!alt || (!alt.setor && !alt.lista)){ depoisAlt(function(){}); return; }
    depoisAlt(function(){ selFaz((ns === 1 ? '1 item alterado' : ns + ' itens alterados'), function(its){
      its.forEach(function(it){
        if (alt.setor === 'auto') delete it.setor; else if (alt.setor) it.setor = alt.setor;
        if (alt.setor && it.escolha && !noSetor(setorDe(it.produto))(it.escolha.rede)) delete it.escolha;  // a escolha de outro setor sai junto
        if (alt.lista){
          var ls = arr(it.listas).filter(function(id){ return id !== listaAtual(); });
          if (ls.indexOf(alt.lista) < 0) ls.push(alt.lista);
          it.listas = ls;
        }
      });
    }); });
  }
}
window.addEventListener('popstate', function(){
  if (SELL_VOLTA){ setSELL_VOLTA(null); return; }  // a entrada desfeita ao sair
  if (SELL && !histSel()){ var rp = SELL.rep; setSELL(null); pintaSel(); pintaSelTela(rp); }  // o Voltar do celular
});
// segurar o dedo num item (no celular, o contextmenu) começa o Selecionar com ele marcado
$('wish').addEventListener('contextmenu', function(e){
  var li = e.target.closest && e.target.closest('#wish li[data-k]');
  if (!li || SELL || CMP) return;
  e.preventDefault();
  if (navigator.vibrate) navigator.vibrate(12);
  entraSel(li.dataset.k);
});
