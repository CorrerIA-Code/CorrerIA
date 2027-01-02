/* Quando um item da Reposição volta, e qual consumível do InventarIA é ele. */
import { pushed } from "./away.js";
import { closestName } from "./same-item.js";
import { norm, utc, todayISO } from "./format.js";
import { arr } from "../core/boot.js";
import { MODE, state } from "../core/state.js";

export var RESTOCK_KEPT = {all:null};  // o que o InventarIA e o CronologIA disseram; null antes da primeira resposta
var RESTOCK_EX = {cronologia:[{nome:'Vitamina C', detalhe:'1 comprimido'}, {nome:'Vitamina D', detalhe:'1 comprimido'}], inventario:[{nome:'Pilhas AA', detalhe:'Pilhas e eletrônicos', dias:180, dura_ate:'2020-01-01'}, {nome:'Filtro de café', detalhe:'Cozinha e despensa'}]};
// O consumível do InventarIA que é o item deste nome: o de nome igual; o que já teve esse nome ou foi juntado com quem tinha (tambem); ou o
// parecido. A mesma escolha do consumivel_de do servidor
var CONS_OF = {de:null, m:{}};
export function consOf(name){
  var cs = restockSources().inventario.itens, k = norm(name), n;
  if (CONS_OF.de !== cs) CONS_OF = {de:cs, m:{}};
  if (k in CONS_OF.m) return CONS_OF.m[k];
  var c = cs.filter(function(c){ return c && norm(c.nome) === k; })[0]
    || cs.filter(function(c){ return c && arr(c.tambem).some(function(t){ return norm(t) === k; }); })[0];
  if (!c && (n = closestName(name, cs.map(function(c){ return c.nome; })))) c = cs.filter(function(c){ return c.nome === n; })[0];
  return CONS_OF.m[k] = c || null;
}
// De onde o item conta: o desde dele ou, no que veio do InventarIA, a compra anotada lá depois (o Dura até menos a duração), como o
// repor_desde do servidor.
export function restockSince(r){
  var c = r.origem === 'inventario' ? consOf(r.nome) : null;
  if (!c || !(c.dias > 0) || !/^\d{4}-\d{2}-\d{2}$/.test(String(c.dura_ate || ''))) return r.desde;
  var account = new Date(utc(c.dura_ate) - c.dias * 86400000).toISOString().slice(0, 10);
  return account > r.desde && account <= todayISO() ? account : r.desde;
}
// O Já tenho «por mais uma semana» deixa o item quieto até o dia dito (o postponed do servidor)
export function postponedTo(r){ return /^\d{4}-\d{2}-\d{2}$/.test(String(r.adiado || '')) && r.adiado > r.desde ? r.adiado : ''; }
// de: contando deste dia, no lugar do desde do item. Quem levou 3 no lugar de 1 espera 3 vezes o intervalo (o times_of do servidor)
export function restockUpcoming(r, src){
  if (!src && postponedTo(r)) return r.adiado;
  var since = src || restockSince(r);
  return pushed(since, countedEnd(r, since));
}
function countedEnd(r, since){
  var a = since.split('-').map(Number), every = r.cada * (r.vezes || 1), d;
  if (r.unidade === 'mes' && every === Math.floor(every)){  // o mesmo dia do mês (ou o último dele: 31 de janeiro + 1 mês = 28 de fevereiro)
    d = new Date(Date.UTC(a[0], a[1] - 1 + every, 1));
    d.setUTCDate(Math.min(a[2], new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate()));
  } else d = new Date(Date.UTC(a[0], a[1] - 1, a[2] + Math.round(every * UNIT_DAYS[r.unidade])));
  return d.toISOString().slice(0, 10);
}
var UNIT_DAYS = {dia:1, semana:7, mes:30};
export function restockSources(){  // os itens de cada app com a chave ligada (no exemplo, uma casa inventada)
  var f = MODE === 'addon' ? RESTOCK_KEPT.all || {} : {cronologia:{tem:true, itens:RESTOCK_EX.cronologia, aviso:''}, inventario:{tem:true, itens:RESTOCK_EX.inventario, aviso:''}};
  var out = {};
  ['cronologia', 'inventario'].forEach(function(app){
    var x = f[app] || {};
    out[app] = {tem:!!x.tem, aviso:String(x.aviso || ''), itens:state.repor[app] ? arr(x.itens) : [], lido:MODE !== 'addon' || !!RESTOCK_KEPT.all};
  });
  return out;
}
// O item da Reposição do que foi comprado: o de nome igual ou o parecido, nunca o de outro consumível do InventarIA (a compra do Shampoo Kids
// recomeçava a do Shampoo). A mesma escolha do _restockFromName do servidor. O que só se parece com o consumível não leva os parecidos dele (o
// Sabonete Dove recomeçava o Sabonete líquido)
export function repFromName(product, con){
  var linked = state.reposicao.filter(function(r){ return r.item && norm(r.item) === norm(product); })[0];  // o sabão da lista é este, com outro nome aqui
  if (linked) return linked;
  var yours = con ? [product, con.nome].concat(arr(con.tambem)) : [product], equal = yours.map(norm), names = state.reposicao.map(function(r){ return r.nome; });
  var n = names.filter(function(x){ return norm(x) === equal[0]; })[0] || names.filter(function(x){ return equal.indexOf(norm(x)) >= 0; })[0];
  if (!n){
    var thereOnes = restockSources().inventario.itens.map(function(c){ return norm(c.nome); });
    names = names.filter(function(x){ return thereOnes.indexOf(norm(x)) < 0; });
    (equal.indexOf(equal[0], 1) > 0 ? yours : [product]).some(function(s){ return (n = closestName(s, names)); });
  }
  return n ? state.reposicao.filter(function(r){ return r.nome === n; })[0] : null;
}
