/* De que loja se fala: a da internet, a da região e até onde ela entrega. */
import { G, MKT, STORE, state, TWIN_ONE } from "../core/state.js";
import { norm, storeKey } from "./format.js";
// Até quantos km procurar os mercados que entregam (só as distâncias maiores que a da casa); Em botões, e pelo Outro qualquer uma maior que a da
// casa, até o DELIVERY_MAX (o do stores/region.py)
export var DELIVERY_MAX = 200;
export function mktOf(name){
  var n = norm(name);
  if (/magazine luiza/.test(n)) return 'magalu';
  for (var i = 0; i < MKT.length; i++) if (n.indexOf(norm(MKT[i].nome)) >= 0) return MKT[i].id;
  return '';
}
// Mercado da região: se entrega no CEP (pelo site, ou confirmado por você), com o Como foi testado
export function simDelivery(id){
  var n = G[id] ? storeKey(G[id].nome) : '';
  return !!n && state.online.entrega_sim.some(function(x){ return storeKey(x) === n; });
}
export function regional(id){ return !!(STORE[id] && STORE[id].regional); }
export function deliveryKms(){ return [10, 15, 20, 30, 50].filter(function(k){ return k > state.raio_km; }); }
export function deliveryKm(){ var ks = deliveryKms(), k = state.online.entrega_km; return k > state.raio_km && k <= DELIVERY_MAX ? k : ks.indexOf(15) >= 0 ? 15 : ks[0]; }
export function isTracking(id){
  if (state.lojas.ignorar.indexOf(id) >= 0) return false;
  if (G[id] && G[id].cat === 'online'){  // desligados em Online: o marketplace fora da busca e os mercados da região
    if (regional(id) && !state.online.mercados_entrega) return false;
    var mk = mktOf(G[id].nome);
    if (mk && state.online.marketplaces.indexOf(mk) < 0) return false;
    var lr = STORE[id];  // O site disse que não entrega no CEP e você não confirmou
    if (regional(id) && lr && lr.entrega && lr.entrega.atende === false && !simDelivery(id)) return false;
  }
  if (state.lojas.manter.indexOf(id) >= 0) return true;
  var l = STORE[id];
  if (!l && G[id] && G[id].cat !== 'online'){  // a rede ficou sem loja (o mapa tirou: de outra categoria ou duplicada)
    var gm = TWIN_ONE[G[id].cat + '|' + storeKey(G[id].nome)];
    return gm && gm !== id ? isTracking(gm) : false;
  }
  return l ? (l.distancia_km == null || l.distancia_km <= radiusOf(id)) : true;
}
export function activeCategory(id){ return G[id] && state.categorias.indexOf(G[id].cat) >= 0; }
// o raio que vale para a loja: o da casa; para o mercado da região que entrega (em Online), o de entrega
export function radiusOf(id){ return G[id] && G[id].cat === 'online' ? (deliveryKm() || state.raio_km) : state.raio_km; }
