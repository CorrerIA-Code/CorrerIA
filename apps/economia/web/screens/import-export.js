/* Exportar e importar. */
import { newItem, KEPT_FIELDS } from "../helpers/price-math.js";
import { readCars } from "../helpers/refuels.js";
import { backup, errorMsg, isEqual, toast } from "../api/server.js";
import { $, arr } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { DATA, save, setIMPORT } from "../core/save.js";
import { MODE, state, normalizes, inSomeList } from "../core/state.js";
import { cuts, norm } from "../helpers/format.js";
import { storeVersion } from "./integrations.js";
import { ensureDefaultList, listId, joinWithAnd, listObj } from "./lists.js";
import { renderSettings } from "./settings-options.js";
import { NAME } from "../shared/text-sizes.js";

// exportar e importar a lista
['export-xlsx', 'export-json', 'export-of', 'export-bank'].forEach(function(id){
  $(id).addEventListener('click', function(e){
    if (MODE !== 'addon'){ e.preventDefault(); toast('No Home Assistant, este botão baixa o arquivo da sua lista.'); }
  });
});
$('imp-file').addEventListener('change', function(){
  var inp = this, f = inp.files && inp.files[0], msg = $('impMsg');
  if (!f) return;
  if (/\.xlsx$/i.test(f.name) || /spreadsheetml/.test(f.type || '')){ importSpreadsheet(f); inp.value = ''; return; }
  var reader = new FileReader();
  reader.onload = function(){
    inp.value = '';
    var datum;
    try { datum = JSON.parse(reader.result); } catch { msg.className = 'hint err'; msg.textContent = 'Este arquivo não é do EconomIA. Escolha o .json ou a planilha de um Exportar.'; return; }
    storeVersion('importar').then(function(){ matters(datum); }).catch(function(err){ msg.className = 'hint err'; msg.textContent = errorMsg(err); });
  };
  reader.readAsText(f);
});
// a planilha do Exportar (Excel): o servidor lê os itens e as datas de compra; daí é igual ao JSON
function importSpreadsheet(f){
  var msg = $('impMsg');
  if (MODE !== 'addon'){ msg.className = 'hint'; msg.textContent = 'No Home Assistant, a planilha do Exportar volta para a lista.'; return; }
  var reader = new FileReader();
  reader.onload = function(){
    var b64 = String(reader.result).split(',')[1] || '';
    fetch('api/importar/planilha', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({xlsx:b64})})
      .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui ler a planilha. Tente de novo.'); return j; }); })
      .then(function(datum){ return storeVersion('importar').then(function(){ matters(datum); }); })
      .catch(function(err){ msg.className = 'hint err'; msg.textContent = errorMsg(err); });
  };
  reader.readAsDataURL(f);
}
/* As compras do arquivo que o item daqui não tem; devolve quantas entraram */
function joinsPurchases(it, from){
  var added = from.compras.filter(function(x){ return it.compras.indexOf(x) < 0; });
  it.compras = it.compras.concat(added).sort();
  added.forEach(function(x){ var t = from.levou && from.levou[x]; if (t) it.levou = Object.assign({}, it.levou, {[x]:t}); });
  return added.length;
}
/* Voltam também a quantidade, a loja escolhida, o setor, as listas, o Histórico, a Reposição, os cupons e o perfil. O que a casa já tem fica como está: a lista de
   mesmo nome é a dela, e o perfil do arquivo só entra se o daqui está vazio */
export function matters(datum){
  var msg = $('impMsg'), uncooked = Array.isArray(datum) ? {lista:datum} : datum && typeof datum === 'object' ? datum : {}, blank = normalizes({});
  var has = function(l, field, v){ return l.some(function(x){ return norm(x[field]) === norm(v); }); };
  var d = normalizes({listas:uncooked.listas, historico:uncooked.historico, reposicao:uncooked.reposicao, cupons_meus:uncooked.cupons_meus, abastecimentos:uncooked.abastecimentos, carros:uncooked.carros, comida:uncooked.comida, perfil:uncooked.perfil, cotidiano:uncooked.cotidiano,
    lista:arr(uncooked.lista).filter(Boolean).map(function(i){ return typeof i === 'string' ? i : Object.assign({}, i, {qtd:i.qtd || i.quantidade}); })});
  var newOnes = 0, merged = 0, more = [], ids = {}, noLists = !state.listas.length;
  d.listas.forEach(function(l){
    var fromHere = state.listas.filter(function(x){ return norm(x.nome) === norm(l.nome); })[0];
    if (!fromHere){
      fromHere = Object.assign({}, l, {id:listObj(l.id) ? listId(l.nome) : l.id});
      if (!noLists) delete fromHere.padrao;  // a padrão é a da casa
      state.listas.push(fromHere);
    }
    ids[l.id] = fromHere.id;
  });
  if (noLists && state.listas.length){ ensureDefaultList(); inSomeList(state); }
  d.lista.forEach(function(i){
    var name = cuts(i.produto.trim(), NAME);
    if (name.length < 3) return;
    var purchases = i.compras.filter(function(x){ return /^\d{4}-\d{2}-\d{2}$/.test(x); });
    var ex = state.lista.filter(function(x){ return norm(x.produto) === norm(name); })[0];
    if (ex){ merged += joinsPurchases(ex, {compras:purchases, levou:i.levou}); return; }
    var ls = arr(i.listas).map(function(id){ return ids[id]; }).filter(Boolean), more = {compras:purchases, levou:i.levou, listas:ls.length ? ls : undefined};
    KEPT_FIELDS.forEach(function(f){ if (f !== 'foto') more[f] = i[f]; });  // a foto só vai no Backup
    state.lista.push(newItem(name, more)); newOnes++;
  });
  d.historico.forEach(function(h){  // o que já está aqui, na lista ou no Histórico, ganha as datas que faltam
    var ex = state.lista.concat(state.historico).filter(function(x){ return norm(x.produto) === norm(h.produto); })[0];
    if (ex) merged += joinsPurchases(ex, h);
  });
  var merge = function(k, newOnes, one, several){
    newOnes = newOnes.map(function(x, i){ return x.id && state[k].some(function(y){ return y.id === x.id; }) ? Object.assign({}, x, {id:'r' + i + Date.now().toString(36)}) : x; });
    state[k] = state[k].concat(newOnes);
    if (newOnes.length) more.push(newOnes.length === 1 ? '1 ' + one : newOnes.length + ' ' + several);
  };
  merge('historico', d.historico.filter(function(x){ return !has(state.historico, 'produto', x.produto) && !has(state.lista, 'produto', x.produto); }), 'item do Histórico', 'itens do Histórico');
  merge('reposicao', d.reposicao.filter(function(x){ return !has(state.reposicao, 'nome', x.nome); }), 'item da Reposição', 'itens da Reposição');
  merge('cupons_meus', d.cupons_meus.filter(function(c){ return !state.cupons_meus.some(function(x){ return x.rede === c.rede && norm(x.beneficio) === norm(c.beneficio) && (x.codigo || '') === (c.codigo || ''); }); }), 'cupom', 'cupons');
  merge('abastecimentos', d.abastecimentos.filter(function(x){ return !state.abastecimentos.some(function(y){ return y.id === x.id || y.dia === x.dia && y.litros === x.litros && y.valor === x.valor; }); }), 'abastecimento', 'abastecimentos');
  state.carros = readCars(state.carros.concat(d.carros));
  if (!state.comida.length && d.comida.length){ state.comida = d.comida; more.push('o que cada um não pode comer'); }
  var empty = function(c){ return ['perfil', 'cotidiano'].every(function(k){ return isEqual(backup(c[k]), backup(blank[k])); }); };
  if (empty(state) && !empty(d)){ state.perfil = d.perfil; state.cotidiano = d.cotidiano; more.push('o perfil'); }
  var unread = arr(uncooked.datas_nao_lidas).map(function(x){ return x.produto + ' («' + x.texto + '»)'; });
  var unreadTxt = unread.length ? ' Não consegui ler a data de compra de ' + joinWithAnd(unread) + '. Escreva como 05/12/2026.' : '';
  if (!newOnes && !merged && !more.length){ msg.className = 'hint err'; msg.textContent = 'Não achei itens novos nesse arquivo.' + unreadTxt; return; }
  msg.className = 'hint ok';
  var jt = merged ? merged + (merged === 1 ? ' data de compra foi juntada' : ' datas de compra foram juntadas') : '';
  msg.textContent = [newOnes ? (newOnes === 1 ? '1 item novo entrou' : newOnes + ' itens novos entraram') + ' na lista' + (jt ? ', e ' + jt : '') + '.' : jt && jt + '.',
    more.length ? (newOnes || jt ? 'Vieram também ' : 'Vieram ') + joinWithAnd(more) + '.' : ''].filter(Boolean).join(' ') + unreadTxt;
  setIMPORT(!!DATA.nao_abriu);
  save('Lista importada'); everything(); renderSettings();
}
