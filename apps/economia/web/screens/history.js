/* O histórico da lista. */
import { toast } from "../api/server.js";
import { $, arr } from "../core/boot.js";
import { arrumaTiles } from "../core/new-from-correria.js";
import { salvar } from "../core/save.js";
import { SETORES, estado } from "../core/state.js";
import { dataBR, hojeSP, norm } from "../helpers/format.js";
import { marcaDesde } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { desenhar, desenhoSvg, html, pedacos } from "../shared/lit.js";
import { temTudo } from "./ai-memory.js";
import { listaDoAdd } from "./item-window.js";
import { fechaPaineis } from "./list-photo.js";
import { pintaLista } from "./list.js";
import { podePor, porBloqueado } from "./lists.js";
import { pintaOfertasTela } from "./offers.js";

// ===== Histórico: o que já esteve na lista (removido ou limpo), do mais comprado para o menos =====
export function vaiProHistorico(itens){
  var hoje = hojeSP();
  itens.forEach(function(it){
    var k = norm(it.produto), h = estado.historico.filter(function(x){ return norm(x.produto) === k; })[0];
    // Os similares ligados também (o item volta com eles, e os guardados aparecem sem outra busca)
    if (h){ arr(it.compras).forEach(function(d){ if (h.compras.indexOf(d) < 0) h.compras.push(d); }); h.saiu = hoje; if (it.ean) h.ean = it.ean; if (it.foto) h.foto = it.foto; h.similares = it.similares ? true : undefined; h.setor = it.setor || undefined; }
    else estado.historico.push({produto:it.produto, compras:arr(it.compras).slice(), saiu:hoje, ean:it.ean, foto:it.foto, similares:it.similares ? true : undefined, setor:it.setor || undefined});
  });
  if (estado.historico.length > 300){  // fica o que foi mais comprado e saiu por último
    estado.historico.sort(function(a, b){ return (a.compras.length - b.compras.length) || String(a.saiu).localeCompare(String(b.saiu)); });
    estado.historico = estado.historico.slice(-300);
  }
}
export function entraNaLista(nome, setor, qtd){  // item novo ou de volta do histórico, com as compras de antes (só com uma lista aberta: podePor)
  if (!podePor()) return null;
  var alvo = listaDoAdd(), k = norm(nome), h = estado.historico.filter(function(x){ return norm(x.produto) === k; })[0];
  estado.historico = estado.historico.filter(function(x){ return norm(x.produto) !== k; });
  estado.lista.push({produto:h ? h.produto : nome, compras:h ? h.compras.toSorted() : [], ean:h && h.ean ? h.ean : undefined, foto:h && h.foto ? h.foto : undefined, listas:alvo ? [alvo] : undefined, similares:h && h.similares ? true : undefined,
    desde:marcaDesde(),  // O preço de antes (de quando estava na lista) não aparece
    setor:SETORES[setor] ? setor : h && SETORES[h.setor] ? h.setor : undefined,  // O setor escolhido ao adicionar (ou o de antes)
    qtd:qtd > 1 ? qtd : undefined});
  return !!h;
}
export var HIST_ABERTO = false;
export function setHIST_ABERTO(v) { return (HIST_ABERTO = v); }
export function ordemHist(){
  var ult = function(x){ return x.compras.length ? x.compras.toSorted().pop() : ''; };
  return estado.historico.filter(function(x){ return !estado.lista.some(function(i){ return norm(i.produto) === norm(x.produto); }); })
    .sort(function(a, b){ return (b.compras.length - a.compras.length) || ult(b).localeCompare(ult(a)) || String(b.saiu).localeCompare(String(a.saiu)); });
}
export function pintaHist(){
  var todos = ordemHist(), q = norm($('novoItem').value || '');
  $('histN').hidden = !todos.length; $('histN').textContent = todos.length > 99 ? '99+' : String(todos.length);
  // O Histórico só com itens, sem a explicação
  if (!todos.length) HIST_ABERTO = false;
  $('histBtn').hidden = !todos.length; arrumaTiles();
  $('histBtn').setAttribute('aria-expanded', String(HIST_ABERTO));
  $('histBox').hidden = !HIST_ABERTO;
  if (!HIST_ABERTO) return;
  var lst = q ? todos.filter(function(x){ return temTudo(norm(x.produto), q); }) : todos;
  $('histMeta').textContent = q ? (lst.length ? 'Com "' + $('novoItem').value.trim() + '":' : 'Nada com "' + $('novoItem').value.trim() + '" no histórico.') : 'Do que você mais compra para o que menos compra. Toque para pôr na lista.';
  desenhar(pedacos(lst.slice(0, 40).map(function(x){
    var n = x.compras.length, ult = n ? x.compras.toSorted().pop() : '';
    var sub = n ? (n === 1 ? 'Comprou 1 vez' : 'Comprou ' + n + ' vezes') + ', a última em ' + dataBR(ult) : 'Saiu da lista em ' + dataBR(x.saiu);
    var i = estado.historico.indexOf(x);
    // o tirar do histórico no mesmo padrão do +, com o ícone de tirar
    return html`<li class="hist-row"><button type="button" class="hist-add" data-hist="${i}"><b>${x.produto}</b><small>${sub}</small></button><button
      type="button" class="hist-mais" data-hist="${i}" aria-label="Pôr ${x.produto} na lista">+</button><button
      type="button" class="hist-mais hist-tirar" data-hist-rm="${i}" tabindex="-1" aria-label="Tirar ${x.produto} do histórico" title="Tirar do histórico"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg></button></li>`;
  })), $('histLista'));
}
$('histBtn').addEventListener('click', function(){ if (!HIST_ABERTO) fechaPaineis('hist'); HIST_ABERTO = !HIST_ABERTO; pintaHist(); });
$('novoItem').addEventListener('input', function(){ if (HIST_ABERTO) pintaHist(); });
$('histLista').addEventListener('click', function(e){
  var rm = e.target.closest('[data-hist-rm]');
  if (rm){ var t = estado.historico[Number(rm.dataset.histRm)]; estado.historico.splice(Number(rm.dataset.histRm), 1); salvar('"' + t.produto + '" saiu do histórico'); pintaHist(); return; }
  var b = e.target.closest('[data-hist]'); if (!b) return;
  var h = estado.historico[Number(b.dataset.hist)]; if (!h) return;
  if (entraNaLista(h.produto) === null){ toast(porBloqueado()); return; }
  $('novoItem').value = '';
  $('addMsg').className = 'hint ok'; $('addMsg').textContent = '"' + h.produto + '" voltou para a lista.';
  salvar('"' + h.produto + '" voltou para a lista'); pintaLista(); pintaOfertasTela(); pintaHist();
});
