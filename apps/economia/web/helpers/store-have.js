/* O que a casa tem numa loja, para a linha «O que eu tenho aqui»: o clube, a carteirinha, o desconto, o vale e os cupons. */
import { arr } from "../core/boot.js";
import { BEN_CLUBS } from "../core/server-data.js";
import { G, MKT, state, SUBS } from "../core/state.js";
import { norm, storeKey } from "./format.js";
import { couponsAt } from "./own-discount.js";
import { discountKey, discountOf, pctTxt } from "./price-math.js";
import { voucherSaid, vouchersAt } from "./vouchers.js";

/* {numero, qr?} da carteirinha do clube desta loja; null sem ela. O número fica só na configuração da casa: nem a IA nem o Registro o veem */
export function cardAt(id){ return (state.lojas.cartoes || {})[id] || null; }
function marketOf(id){ return MKT.filter(function(m){ return 'mkt:' + m.id === id; })[0]; }
export function storeTitle(id){ var m = marketOf(id); return G[id] ? G[id].nome : m ? m.nome : ''; }
export function discountAt(id){ return discountOf(G[id] ? id : discountKey(storeTitle(id))); }
// a assinatura com frete grátis da loja da internet, quando a casa a tem
function subscribed(id){
  var n = norm(storeTitle(id)), m = MKT.filter(function(x){ return n.indexOf(norm(x.nome)) === 0; })[0], a = m && SUBS.filter(function(x){ return x.loja === m.id; })[0];
  return !!a && state.online.assinaturas.indexOf(a.id) >= 0;
}
/* «Clube, 5% (cartão da loja), 2 cupons»; '' sem nada */
export function haveTxt(id){
  var d = discountAt(id), n = couponsAt(id).length, v = vouchersAt(id), b = BEN_CLUBS[storeKey(storeTitle(id))];
  var t = [state.clubes.indexOf(id) >= 0 || subscribed(id) ? 'clube' : '', cardAt(id) ? 'carteirinha' : '', d ? pctTxt(d.pct) + '%' + (d.como ? ' (' + d.como + ')' : ' de desconto') : '', v.length ? v.map(voucherSaid).join(' e ') : '', n ? n + (n > 1 ? ' cupons' : ' cupom') : '',
    b && arr(b.beneficios).length ? 'benefícios' : ''].filter(Boolean).join(', ');
  return t && t.charAt(0).toUpperCase() + t.slice(1);
}
