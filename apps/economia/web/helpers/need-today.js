/* O Preciso hoje: as lojas da rua que têm o item, ou que vendem aquele tipo de coisa, da mais perto para a mais longe; as fechadas agora, no fim (o services/need_today.py). */
import { STORE, G, state } from "../core/state.js";
import { byName } from "./find-item.js";
import { priceTimes } from "./how-much.js";
import { stateAt, stateTxt } from "./opening-hours.js";
import { catOf, costOf, departmentOf, pricesOf } from "./price-math.js";
import { contactOf } from "./store-contact.js";
import { notBoughtAt, partOfMarket } from "./store-parts.js";
import { isTracking, activeCategory } from "./stores.js";

var KIND_OF_PART = {remedio:'farmacias', carne:'mercados', hortifruti:'mercados', padaria:'mercados'};
export function storesToday(product, now){
  now = now || new Date();
  var it = byName(state.lista, product), n = it ? priceTimes(it) : 1, kind = departmentOf(product) || KIND_OF_PART[partOfMarket(product)] || '', priced = {};
  pricesOf(product, n).forEach(function(y){ if (!y.online && !y.parecido) priced[y.id] = costOf(y, n); });
  return Object.keys(STORE).filter(function(id){
    return G[id] && catOf(id) !== 'online' && activeCategory(id) && isTracking(id) && (id in priced || (!kind || catOf(id) === kind) && !notBoughtAt(id, product));
  }).map(function(id){
    var l = STORE[id], c = contactOf(id), st = stateAt(c.horas, now), t = stateTxt(st, now);
    return {rede:id, nome:G[id].nome, dist:l.distancia_km == null ? null : l.distancia_km, preco:priced[id] || null, aberta:st.aberta, horario:t && c.conferir && !/confira/.test(t) ? t + ' (confira)' : t, fone:c.fone || c.zap, endereco:l.endereco || ''};
  }).sort(function(a, b){ return (a.aberta === false) - (b.aberta === false) || (a.dist == null ? 99 : a.dist) - (b.dist == null ? 99 : b.dist); });
}
