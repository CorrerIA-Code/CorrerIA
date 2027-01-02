/* O telefone e o horário que valem numa loja: o que a casa escreveu e, sem isso, o do mapa (o of_store do app/stores/store_contact.py). */
import { HOUSE_DIAL } from "../core/server-data.js";
import { G, STORE, state } from "../core/state.js";
import { checkedHours, stateAt, stateTxt } from "./opening-hours.js";
import { discountKey } from "./price-math.js";

// a loja posta à mão ainda não tem id: o que se escreveu nela fica pelo nome, como o desconto
export function houseContact(id){ var all = state.lojas.contato || {}; return all[id] || G[id] && all[discountKey(G[id].nome)] || {}; }
/* {fone, zap, horas, conferir: o horário é o do mapa} */
export function contactOf(id, row){
  var mine = houseContact(id), theirs = row || STORE[id] || {}, map = checkedHours(theirs.horas), written = checkedHours(mine.horas);
  return {fone:mine.fone || theirs.fone || '', zap:mine.zap || (mine.fone ? '' : theirs.zap || ''), horas:Object.assign({}, map, written), conferir:Object.keys(map).length > 0 && !Object.keys(written).length};
}
/* os números do telefone com o código do país; '' quando falta o DDD ou é um 0800 */
export function wholePhone(said){
  var n = String(said || '').replace(/\D/g, '');
  if (!n || /^\s*\+/.test(said)) return n;
  if (n[0] === '0') return '';
  if (HOUSE_DIAL === '55') return n.length === 10 || n.length === 11 ? '55' + n : n.length > 11 ? n : '';
  return n.indexOf(HOUSE_DIAL) === 0 && n.length - HOUSE_DIAL.length >= 8 ? n : n.length >= 6 ? HOUSE_DIAL + n : '';
}
export function callLink(said){ var n = wholePhone(said); return 'tel:' + (n ? '+' + n : String(said).replace(/\D/g, '')); }
/* a conversa com a mensagem já escrita; '' sem um número que sirva */
export function chatLink(c, message){ var n = wholePhone(c.zap || c.fone); return n ? 'https://wa.me/' + n + (message ? '?text=' + encodeURIComponent(message) : '') : ''; }
export function openNow(id, now){ return stateAt(contactOf(id).horas, now || new Date()); }
// «Aberta, fecha às 20h · confira»; '' quando ninguém sabe o horário
export function openTxt(id){
  var now = new Date(), t = stateTxt(openNow(id, now), now);
  return t && contactOf(id).conferir && !/confira/.test(t) ? t + ' (confira)' : t;
}
// o Mapa abre a loja no Google Maps (pelo lugar do Google, pelas coordenadas ou pelo endereço)
export function mapUrl(l, name){
  var q = 'https://www.google.com/maps/search/?api=1&query=';
  if (l.place_id) return q + encodeURIComponent(name) + '&query_place_id=' + encodeURIComponent(l.place_id);
  if (l.lat != null && l.lon != null) return q + l.lat + ',' + l.lon;
  if (l.endereco && /\d/.test(l.endereco)) return q + encodeURIComponent(name + ', ' + l.endereco);
  return '';
}
