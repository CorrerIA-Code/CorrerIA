/* As listas prontas: qual está aberta, e que itens são dela. */
import { arr } from "../core/boot.js";
import { NONE_OF_THEM, state, ui } from "../core/state.js";
import { norm } from "./format.js";
// preços e o histórico de cada um); as listas são atalhos no alto da Minha lista, e um item pode estar em mais de uma. A tela toda (a lista, o cupom
// de economia) segue a lista aberta, que fica no aparelho. Com as listas ligadas não há "Todas": a lista aberta é uma lista pronta ou Nenhuma, os
// itens que não estão em lista nenhuma ('' em ui.listaAtual; no roteiro, NENHUMA). Com as listas ligadas, todo item fica numa lista: Nenhuma só
// aparece enquanto tem item (os de antes de ligar, os de uma lista apagada), para passar para uma lista com Mover itens; sem lista aberta, nada
// entra (canPut).
export function listsOn(){ return !!state.opcoes.listas; }
// A lista pronta é fixa; o que já foi comprado nesta rodada fica marcado (lista.comprados) até Começar de novo
export function listObj(id){ return state.listas.filter(function(l){ return l.id === id; })[0] || null; }
export function asList(it, id){ return id && id !== NONE_OF_THEM ? arr(it.listas).indexOf(id) >= 0 : !arr(it.listas).length; }
export function hasNone(){ return state.lista.some(function(it){ return !arr(it.listas).length; }); }
export function defaultList(){ return ensureDefaultList(); }
export function currentList(){
  if (!listsOn()) return '';
  var id = ui.listaAtual || '';
  if (state.listas.some(function(l){ return l.id === id; })) return id;
  var pad = defaultList();
  return id === '' && hasNone() || !pad ? '' : pad.id;
}
export function inCurrentList(it){ return !listsOn() || asList(it, currentList()); }
export function listName(id){ var l = state.listas.filter(function(x){ return x.id === id; })[0]; return l ? l.nome : id === NONE_OF_THEM || id === '' ? 'Nenhuma' : ''; }
export function byBlocked(){ return state.listas.length ? 'Abra uma lista para pôr itens.' : 'Crie uma lista para pôr itens.'; }
export function bought(it, id){ var l = id && listObj(id); return !!l && arr(l.comprados).indexOf(norm(it.produto)) >= 0; }
export function ensureDefaultList(preferredId){
  if (!state.listas.length) return null;
  var pad = (preferredId && listObj(preferredId)) || state.listas.filter(function(l){ return l.padrao === true; })[0] || state.listas[0];
  state.listas.forEach(function(l){ if (l === pad) l.padrao = true; else delete l.padrao; });
  return pad;
}
