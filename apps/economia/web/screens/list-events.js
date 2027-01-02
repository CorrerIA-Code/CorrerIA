/* Lista: os cliques. */
import { searchPrice } from "../api/search.js";
import { errorMsg, toast } from "../api/server.js";
import { SIMILAR, SEARCHED_ONES, searchItem } from "../components/nav.js";
import { changeList } from "../components/selection.js";
import { openPhotoLb } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { D, G, MODE, DEPARTMENTS, state } from "../core/state.js";
import { brDate, daysUntil, norm } from "../helpers/format.js";
import { isChoice, isYes, sameQ, itemOf, inSector, itemName, departmentOf, swapForSimilar } from "../helpers/price-math.js";
import { travar } from "../shared/lit.js";
import { swapName } from "./add-item.js";
import { YES_NAME, SAVED_YES } from "./benefits.js";
import { itemFromList } from "./chat.js";
import { CMP, CMP_RETURN, histCmp, renderCmp, qtyOf, setCMP, setCMPBACK } from "./compare.js";
import { goesOnList, renderHist, goesToHistory } from "./history.js";
import { storeVersion } from "./integrations.js";
import { DET_OPEN } from "./list-item.js";
import { SELL, purchaseToday, renderList, setSELLUNDO, toastUndo } from "./list.js";
import { currentList, listObj, listsOn, inCurrentList, listName, byBlocked } from "./lists.js";
import { renderScreenOffers } from "./offers.js";
import { morePaid, itemPaid } from "./paid-price.js";
import { openRating } from "./review.js";
import { sendList } from "./shopping.js";

window.addEventListener('popstate', function(){
  if (CMP_RETURN){ var f = CMP_RETURN; setCMPBACK(null); f(); return; }  // a entrada desfeita ao sair
  if (CMP && !histCmp()){ setCMP(null); renderCmp(); }  // o Voltar do celular
});
$('wish').addEventListener('click', function(e){
  var b = e.target.closest('[data-setor] > button'); if (!b) return;
  var i = b.parentNode.dataset.setor, v = b.dataset.v, it = state.lista[Number(i)]; if (!it || (it.setor || '') === v) return;
  if (v) it.setor = v; else delete it.setor;
  if (it.escolha && !inSector(departmentOf(it.produto))(it.escolha.rede)) delete it.escolha;  // a escolha de outro setor sai junto
  var focus = document.activeElement === b;
  save(it.produto + ': ' + (it.setor ? 'só ' + DEPARTMENTS[it.setor].toLowerCase() : 'automático')); renderList();
  if (focus){ b = document.querySelector('#wish [data-setor="' + i + '"] > [data-v="' + v + '"]'); if (b) b.focus({preventScroll:true}); }
});
$('wish').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.dataset.avaliar != null){ openRating(b.dataset.avaliar, b.dataset.avaliarAtual || ''); return; }
  if (b.dataset.selit != null && SELL){
    if (SELL.sel[b.dataset.selit]) delete SELL.sel[b.dataset.selit]; else SELL.sel[b.dataset.selit] = true;
    renderList(); return;
  }
  if (b.dataset.escI != null){ togglesChoice(b.dataset); return; }
  if (b.classList.contains('fix-btn')){ swapName(b.dataset.de, b.dataset.para); return; }
  if (b.dataset.qtd != null){
    var iq = state.lista[Number(b.dataset.qtd)]; if (!iq) return;
    var nq = Math.max(1, Math.min(99, qtyOf(iq) + Number(b.dataset.d)));
    if (nq > 1) iq.qtd = nq; else delete iq.qtd;
    save(iq.produto + ': ' + nq + (nq > 1 ? ' unidades' : ' unidade')); everything(); return;
  }
  // O similar vai para a lista só como o item, sem a marca, o tamanho e a embalagem (a busca ainda compara as lojas)
  if (b.dataset.simpor != null){  // O similar entra na lista (na lista aberta) como um item novo
    var orig = state.lista[Number(b.dataset.simpor)], similarName = b.dataset.simNome;  // lido já: depois da espera, o botão pode ser o de outro
    itemName(similarName).then(function(np){
      YES_NAME[norm(similarName)] = np;
      var already = itemFromList(np);
      // O similar que entrou como outro item sai pelo mesmo botão, com o Desfazer; o que é o próprio item (o nome sem a marca é o dele) continua com
      // o aviso
      if (already >= 0 && state.lista[already] !== orig){
        setSELLUNDO(JSON.stringify({lista:state.lista, historico:state.historico, listas:state.listas, reposicao:state.reposicao}));
        var a = currentList(), it = state.lista[already];
        if (a && arr(it.listas).length > 1) it.listas = arr(it.listas).filter(function(id){ return id !== a; });
        else goesToHistory(state.lista.splice(already, 1));
        save(false); toastUndo('"' + np + '" saiu da lista'); renderList(); renderScreenOffers(); renderHist();
        return;
      }
      if (already >= 0){ toast('"' + np + '" já está na lista'); return; }
      if (goesOnList(np, orig && orig.setor) === null){ toast(byBlocked()); return; }
      save('"' + np + '" entrou na lista'); renderList(); renderScreenOffers(); renderHist();
    }); return;
  }
  if (b.dataset.simtroca != null){  // O item passa a ser o similar (as compras e as listas ficam; o nome de antes vai para o histórico)
    var it0 = state.lista[Number(b.dataset.simtroca)]; if (!it0) return;
    itemName(b.dataset.simNome).then(function(nt){ swapForSimilar(it0, nt); }); return;
  }
  if (b.dataset.sim != null){
    var isim = state.lista[Number(b.dataset.sim)]; if (!isim) return;
    if (isim.similares){ delete isim.similares; if (isim.escolha && isim.escolha.sim) delete isim.escolha; save('Similares escondidos em ' + isim.produto); everything(); return; }
    isim.similares = true; everything();
    // os achados há até 7 dias aparecem na hora, sem outra busca (Buscar de novo atualiza)
    var sv = SAVED_YES[isim.produto];
    if (sv && arr(sv.itens).length && daysUntil(sv.em) >= -7){ DET_OPEN['sim|' + norm(isim.produto)] = true; save('Similares da busca de ' + brDate(sv.em)); everything(); return; }
    // Buscar similares: grava (o servidor vê quais itens querem similares) e já busca este item; o grupo abre com o que vier
    DET_OPEN['sim|' + norm(isim.produto)] = true;
    save(false).then(function(){ searchPrice(isim.produto); }); return;
  }
  if (b.dataset.escSim != null){
    var ies = state.lista[Number(b.dataset.escSim)]; if (!ies) return;
    var target = {rede:b.dataset.escRede, nome:b.dataset.escObs};
    if (isYes(ies, target)) delete ies.escolha;
    else ies.escolha = {rede:b.dataset.escRede, q:Number(b.dataset.escQ) || null, obs:b.dataset.escObs, sim:true};
    save(ies.escolha ? 'Escolhido o similar ' + ies.escolha.obs : 'Escolha desfeita');
    everything(); return;
  }
  if (b.dataset.desescolher != null){ togglesChoice(b.dataset); return; }
  if (b.dataset.limparPreco != null){
    var il = state.lista[Number(b.dataset.limparPreco)];
    if (!il) return;
    var prodL = il.produto, kL = norm(prodL);
    var clearLocal = function(){
      var hadEsc = state.lista.filter(function(it){ return norm(it.produto) === kL && it.escolha; }).map(function(it){ return delete it.escolha; }).length;
      if (D && Array.isArray(D.lista)) D.lista = D.lista.filter(function(it){ return norm(it.produto) !== kL; });
      if (D && D.relatorio){
        if (Array.isArray(D.relatorio.sem_preco)) D.relatorio.sem_preco = D.relatorio.sem_preco.filter(function(x_){ return norm(x_) !== kL; });
        if (D.relatorio.sugestoes) Object.keys(D.relatorio.sugestoes).forEach(function(sk){ if (norm(sk) === kL) delete D.relatorio.sugestoes[sk]; });
      }
      [SIMILAR, SEARCHED_ONES, SAVED_YES].forEach(function(m_){ if (m_) Object.keys(m_).forEach(function(rk){ if (norm(rk) === kL) delete m_[rk]; }); });
      if (hadEsc) save(false);
      everything();
      toast('Preços limpos: ' + prodL);
    };
    if (MODE === 'addon'){
      fetch('api/limpar-preco', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({produto:prodL})})
        .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui limpar. Tente de novo.'); return j; }); })
        .then(clearLocal)
        .catch(function(err){ toast(errorMsg(err)); });
    } else clearLocal();
    return;
  }
  if (b.dataset.verFoto){ openPhotoLb(b.dataset.verFoto, b.dataset.verTit || '', b.dataset.verSub); return; }
  if (b.dataset.buscapreco != null){ searchPrice(state.lista[Number(b.dataset.buscapreco)].produto); return; }
  if (b.dataset.buscaitem != null){ searchItem(state.lista[Number(b.dataset.buscaitem)].produto); return; }
  if (b.dataset.comprei != null){
    var it = state.lista[Number(b.dataset.comprei)], lo = listObj(currentList());
    changeList(function(){ purchaseToday([it], lo); return 'Comprado: ' + it.produto; }, morePaid(itemPaid(it)));
    return;
  }
  // numa lista pronta, sai só dela; se não está em outra, sai da lista e fica no histórico (nada vai para Nenhuma)
  if (b.dataset.rm != null){
    var goTo = state.lista[Number(b.dataset.rm)], src = currentList(); if (!goTo) return;
    changeList(function(){
      if (src && arr(goTo.listas).length > 1){ goTo.listas = arr(goTo.listas).filter(function(id){ return id !== src; }); return '"' + goTo.produto + '" saiu de ' + listName(src); }
      goesToHistory(state.lista.splice(state.lista.indexOf(goTo), 1));
      return '"' + goTo.produto + '" saiu da lista e ficou no histórico';
    });
  }
});
$('clear').addEventListener('click', function(){
  var n = state.lista.filter(inCurrentList).length; if (!n) return;
  $('clear-txt').textContent = 'Tirar ' + (n === 1 ? 'o item' : 'os ' + n + ' itens') + (listsOn() ? ' de Nenhuma? ' : ' da lista? ') + (n === 1 ? 'Ele fica' : 'Eles ficam') + ' no Histórico, com as compras.' + (state.sync.ativo ? ' A lista do Home Assistant não muda.' : '');
  $('clear-confirm').hidden = false; $('clear-line').hidden = true; $('clear-yes').focus();
});
$('send-list').addEventListener('click', sendList);
$('clear-no').addEventListener('click', function(){ $('clear-confirm').hidden = true; $('clear-line').hidden = false; });
$('clear-yes').addEventListener('click', function(){
  // A lista só sai depois da cópia: com o servidor ocupado, a mudança chegava antes, e a cópia guardava a lista já vazia
  var yes = this; if (yes.disabled) return;
  travar(yes);
  storeVersion('limpar').catch(function(){}).then(function(){
    yes.disabled = false;
    $('clear-confirm').hidden = true;
    // O Desfazer no aviso, como nas outras (ficava na janela Novo item, fechada, onde ninguém via)
    changeList(function(){
      goesToHistory(state.lista.filter(inCurrentList));
      state.lista = state.lista.filter(function(it){ return !inCurrentList(it); });
      return 'Lista limpa';
    });
  });
});
// O Escolher esse, o Levar da embalagem que compensa e o Desfazer, venham da lista ou do Roteiro
export function togglesChoice(d){
  var it = state.lista[Number(d.escI != null ? d.escI : d.desescolher)]; if (!it) return;
  var info = itemOf(it.produto), q0 = info && info.base ? Number(info.base.quantidade) : null, q = Number(d.escQ) || null;
  if (q && q0 && sameQ(q, q0)) q = null;  // o tamanho de sempre: vale a loja
  if (d.escI == null || isChoice(it, d.escRede, q, d.escObs)) delete it.escolha;
  else it.escolha = {rede:d.escRede, q:q, q_base:q ? q0 || undefined : undefined, obs:q ? d.escObs : ''};
  save(it.escolha ? 'Escolhido: ' + G[it.escolha.rede].nome + ' para ' + it.produto : 'Escolha desfeita');
  everything();
}
