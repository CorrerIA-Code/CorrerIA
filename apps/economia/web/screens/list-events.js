/* Lista: os cliques. */
import { buscaPreco } from "../api/search.js";
import { erroMsg, toast } from "../api/server.js";
import { PARECIDOS, PROCURADOS, buscarItem } from "../components/nav.js";
import { mudaLista } from "../components/selection.js";
import { abreFotoLb } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { tudo } from "../core/navigation.js";
import { salvar } from "../core/save.js";
import { D, G, MODO, SETORES, estado } from "../core/state.js";
import { dataBR, diasAte, norm } from "../helpers/format.js";
import { ehEscolha, ehSim, igualQ, itemDe, noSetor, nomeDoItem, setorDe, trocaPorSimilar } from "../helpers/price-math.js";
import { travar } from "../shared/lit.js";
import { trocaNome } from "./add-item.js";
import { SIM_NOME, SIM_SALVOS } from "./benefits.js";
import { itemDaLista } from "./chat.js";
import { CMP, CMP_VOLTA, histCmp, pintaCmp, qtdDe, setCMP, setCMP_VOLTA } from "./compare.js";
import { entraNaLista, pintaHist, vaiProHistorico } from "./history.js";
import { guardarVersao } from "./integrations.js";
import { DET_ABERTO } from "./list-item.js";
import { SELL, compraHoje, pintaLista, setSELL_DESFAZ, toastDesfazer } from "./list.js";
import { listaAtual, listaObj, listasOn, naListaAtual, nomeLista, porBloqueado } from "./lists.js";
import { pintaOfertasTela } from "./offers.js";
import { maisPago, pagoDoItem } from "./paid-price.js";
import { abreAvaliacao } from "./review.js";
import { mandaLista } from "./shopping.js";

window.addEventListener('popstate', function(){
  if (CMP_VOLTA){ var f = CMP_VOLTA; setCMP_VOLTA(null); f(); return; }  // a entrada desfeita ao sair
  if (CMP && !histCmp()){ setCMP(null); pintaCmp(); }  // o Voltar do celular
});
$('wish').addEventListener('click', function(e){
  var b = e.target.closest('[data-setor] > button'); if (!b) return;
  var i = b.parentNode.dataset.setor, v = b.dataset.v, it = estado.lista[Number(i)]; if (!it || (it.setor || '') === v) return;
  if (v) it.setor = v; else delete it.setor;
  if (it.escolha && !noSetor(setorDe(it.produto))(it.escolha.rede)) delete it.escolha;  // a escolha de outro setor sai junto
  var foco = document.activeElement === b;
  salvar(it.produto + ': ' + (it.setor ? 'só ' + SETORES[it.setor].toLowerCase() : 'automático')); pintaLista();
  if (foco){ b = document.querySelector('#wish [data-setor="' + i + '"] > [data-v="' + v + '"]'); if (b) b.focus({preventScroll:true}); }
});
$('wish').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.dataset.avaliar != null){ abreAvaliacao(b.dataset.avaliar, b.dataset.avaliarAtual || ''); return; }
  if (b.dataset.selit != null && SELL){
    if (SELL.sel[b.dataset.selit]) delete SELL.sel[b.dataset.selit]; else SELL.sel[b.dataset.selit] = true;
    pintaLista(); return;
  }
  if (b.dataset.escI != null){
    var ie = estado.lista[Number(b.dataset.escI)]; if (!ie) return;
    var info = itemDe(ie.produto), q0 = info && info.base ? Number(info.base.quantidade) : null, q = Number(b.dataset.escQ) || null;
    if (q && q0 && igualQ(q, q0)) q = null;  // o tamanho de sempre: vale a loja
    if (ehEscolha(ie, b.dataset.escRede, q, b.dataset.escObs)) delete ie.escolha;
    else ie.escolha = {rede:b.dataset.escRede, q:q, obs:q ? b.dataset.escObs : ''};
    salvar(ie.escolha ? 'Escolhido: ' + G[ie.escolha.rede].nome + ' para ' + ie.produto : 'Escolha desfeita');
    tudo(); return;
  }
  if (b.classList.contains('corr-btn')){ trocaNome(b.dataset.de, b.dataset.para); return; }
  if (b.dataset.qtd != null){
    var iq = estado.lista[Number(b.dataset.qtd)]; if (!iq) return;
    var nq = Math.max(1, Math.min(99, qtdDe(iq) + Number(b.dataset.d)));
    if (nq > 1) iq.qtd = nq; else delete iq.qtd;
    salvar(iq.produto + ': ' + nq + (nq > 1 ? ' unidades' : ' unidade')); tudo(); return;
  }
  // O similar vai para a lista só como o item, sem a marca, o tamanho e a embalagem (a busca ainda compara as lojas)
  if (b.dataset.simpor != null){  // O similar entra na lista (na lista aberta) como um item novo
    var orig = estado.lista[Number(b.dataset.simpor)], similarName = b.dataset.simNome;  // lido já: depois da espera, o botão pode ser o de outro
    nomeDoItem(similarName).then(function(np){
      SIM_NOME[norm(similarName)] = np;
      var ja = itemDaLista(np);
      // O similar que entrou como outro item sai pelo mesmo botão, com o Desfazer; o que é o próprio item (o nome sem a marca é o dele) continua com
      // o aviso
      if (ja >= 0 && estado.lista[ja] !== orig){
        setSELL_DESFAZ(JSON.stringify({lista:estado.lista, historico:estado.historico, listas:estado.listas, reposicao:estado.reposicao}));
        var a = listaAtual(), it_ = estado.lista[ja];
        if (a && arr(it_.listas).length > 1) it_.listas = arr(it_.listas).filter(function(id){ return id !== a; });
        else vaiProHistorico(estado.lista.splice(ja, 1));
        salvar(false); toastDesfazer('"' + np + '" saiu da lista'); pintaLista(); pintaOfertasTela(); pintaHist();
        return;
      }
      if (ja >= 0){ toast('"' + np + '" já está na lista'); return; }
      if (entraNaLista(np, orig && orig.setor) === null){ toast(porBloqueado()); return; }
      salvar('"' + np + '" entrou na lista'); pintaLista(); pintaOfertasTela(); pintaHist();
    }); return;
  }
  if (b.dataset.simtroca != null){  // O item passa a ser o similar (as compras e as listas ficam; o nome de antes vai para o histórico)
    var it0 = estado.lista[Number(b.dataset.simtroca)]; if (!it0) return;
    nomeDoItem(b.dataset.simNome).then(function(nt){ trocaPorSimilar(it0, nt); }); return;
  }
  if (b.dataset.sim != null){
    var isim = estado.lista[Number(b.dataset.sim)]; if (!isim) return;
    if (isim.similares){ delete isim.similares; if (isim.escolha && isim.escolha.sim) delete isim.escolha; salvar('Similares escondidos em ' + isim.produto); tudo(); return; }
    isim.similares = true; tudo();
    // os achados há até 7 dias aparecem na hora, sem outra busca (Buscar de novo atualiza)
    var sv = SIM_SALVOS[isim.produto];
    if (sv && arr(sv.itens).length && diasAte(sv.em) >= -7){ DET_ABERTO['sim|' + norm(isim.produto)] = true; salvar('Similares da busca de ' + dataBR(sv.em)); tudo(); return; }
    // Buscar similares: grava (o servidor vê quais itens querem similares) e já busca este item; o grupo abre com o que vier
    DET_ABERTO['sim|' + norm(isim.produto)] = true;
    salvar(false).then(function(){ buscaPreco(isim.produto); }); return;
  }
  if (b.dataset.escSim != null){
    var ies = estado.lista[Number(b.dataset.escSim)]; if (!ies) return;
    var alvo = {rede:b.dataset.escRede, nome:b.dataset.escObs};
    if (ehSim(ies, alvo)) delete ies.escolha;
    else ies.escolha = {rede:b.dataset.escRede, q:Number(b.dataset.escQ) || null, obs:b.dataset.escObs, sim:true};
    salvar(ies.escolha ? 'Escolhido o similar ' + ies.escolha.obs : 'Escolha desfeita');
    tudo(); return;
  }
  if (b.dataset.desescolher != null){
    var idd = estado.lista[Number(b.dataset.desescolher)]; if (idd) delete idd.escolha;
    salvar('Escolha desfeita'); tudo(); return;
  }
  if (b.dataset.limparPreco != null){
    var il = estado.lista[Number(b.dataset.limparPreco)];
    if (!il) return;
    var prodL = il.produto, kL = norm(prodL);
    var limparLocal = function(){
      var tinhaEsc = estado.lista.filter(function(it_){ return norm(it_.produto) === kL && it_.escolha; }).map(function(it_){ return delete it_.escolha; }).length;
      if (D && Array.isArray(D.lista)) D.lista = D.lista.filter(function(it_){ return norm(it_.produto) !== kL; });
      if (D && D.relatorio){
        if (Array.isArray(D.relatorio.sem_preco)) D.relatorio.sem_preco = D.relatorio.sem_preco.filter(function(x_){ return norm(x_) !== kL; });
        if (D.relatorio.sugestoes) Object.keys(D.relatorio.sugestoes).forEach(function(sk){ if (norm(sk) === kL) delete D.relatorio.sugestoes[sk]; });
      }
      [PARECIDOS, PROCURADOS, SIM_SALVOS].forEach(function(m_){ if (m_) Object.keys(m_).forEach(function(rk){ if (norm(rk) === kL) delete m_[rk]; }); });
      if (tinhaEsc) salvar(false);
      tudo();
      toast('Preços limpos: ' + prodL);
    };
    if (MODO === 'addon'){
      fetch('api/limpar-preco', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({produto:prodL})})
        .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui limpar. Tente de novo.'); return j; }); })
        .then(limparLocal)
        .catch(function(err){ toast(erroMsg(err)); });
    } else limparLocal();
    return;
  }
  if (b.dataset.verFoto){ abreFotoLb(b.dataset.verFoto, b.dataset.verTit || '', b.dataset.verSub); return; }
  if (b.dataset.buscapreco != null){ buscaPreco(estado.lista[Number(b.dataset.buscapreco)].produto); return; }
  if (b.dataset.buscaitem != null){ buscarItem(estado.lista[Number(b.dataset.buscaitem)].produto); return; }
  if (b.dataset.comprei != null){
    var it = estado.lista[Number(b.dataset.comprei)], lo = listaObj(listaAtual());
    mudaLista(function(){ compraHoje([it], lo); return 'Comprado: ' + it.produto; }, maisPago(pagoDoItem(it)));
    return;
  }
  // numa lista pronta, sai só dela; se não está em outra, sai da lista e fica no histórico (nada vai para Nenhuma)
  if (b.dataset.rm != null){
    var ir = estado.lista[Number(b.dataset.rm)], de = listaAtual(); if (!ir) return;
    mudaLista(function(){
      if (de && arr(ir.listas).length > 1){ ir.listas = arr(ir.listas).filter(function(id){ return id !== de; }); return '"' + ir.produto + '" saiu de ' + nomeLista(de); }
      vaiProHistorico(estado.lista.splice(estado.lista.indexOf(ir), 1));
      return '"' + ir.produto + '" saiu da lista e ficou no histórico';
    });
  }
});
$('limpar').addEventListener('click', function(){
  var n = estado.lista.filter(naListaAtual).length; if (!n) return;
  $('limparTxt').textContent = 'Tirar ' + (n === 1 ? 'o item' : 'os ' + n + ' itens') + (listasOn() ? ' de Nenhuma? ' : ' da lista? ') + (n === 1 ? 'Ele fica' : 'Eles ficam') + ' no Histórico, com as compras.' + (estado.sync.ativo ? ' A lista do Home Assistant não muda.' : '');
  $('limparConf').hidden = false; $('limparLinha').hidden = true; $('limparSim').focus();
});
$('mandarLista').addEventListener('click', mandaLista);
$('limparNao').addEventListener('click', function(){ $('limparConf').hidden = true; $('limparLinha').hidden = false; });
$('limparSim').addEventListener('click', function(){
  // A lista só sai depois da cópia: com o servidor ocupado, a mudança chegava antes, e a cópia guardava a lista já vazia
  var sim = this; if (sim.disabled) return;
  travar(sim);
  guardarVersao('limpar').catch(function(){}).then(function(){
    sim.disabled = false;
    $('limparConf').hidden = true;
    // O Desfazer no aviso, como nas outras (ficava na janela Novo item, fechada, onde ninguém via)
    mudaLista(function(){
      vaiProHistorico(estado.lista.filter(naListaAtual));
      estado.lista = estado.lista.filter(function(it){ return !naListaAtual(it); });
      return 'Lista limpa';
    });
  });
});
