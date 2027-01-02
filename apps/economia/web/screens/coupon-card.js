/* O cupom do Agora: cada loja, quanto a lista dá e de quando são os preços. Um toque abre o Roteiro. */
import { brl, $ } from "../core/boot.js";
import { D, G } from "../core/state.js";
import { brDate, daysUntil, fmtDayISO, todayISO } from "../helpers/format.js";
import { draw, html, nothing } from "../shared/lit.js";
import { sumOf } from "../helpers/price-math.js";
import { stopSum } from "./route.js";

var CLOCK_FMT = new Intl.DateTimeFormat("pt-BR", {hour:"numeric", minute:"2-digit"});

// «Preços de hoje, 7h52» ou «Preços de 30/10, há 3 dias»
export function pricesFrom(){
  var at = D.gerado_em && new Date(D.gerado_em); if (!at || !+at) return '';
  var day = fmtDayISO.format(at), n = -daysUntil(day);
  if (day === todayISO()) return 'Preços de hoje, ' + CLOCK_FMT.format(at).replace(':', 'h');
  return n === 1 ? 'Preços de ontem' : 'Preços de ' + brDate(day).slice(0, 5) + ', há ' + n + ' dias';
}
// as paradas e, no fim, cada loja da internet com o pedido dela: [[nome, quanto]]
export function couponStores(pl){
  var by = {};
  pl.online.forEach(function(z){ (by[z.y.id] = by[z.y.id] || []).push(z); });
  return pl.ids.map(function(id){ return [G[id].nome, stopSum(pl, id, pl.lojas[id])]; })
    .concat(Object.keys(by).map(function(id){ return [(G[id] || {}).nome + ', online', sumOf(by[id])]; }));
}
// route: o Roteiro da lista aberta; economy: quanto ele fica abaixo do preço médio; why: o que dizer quando nada tem preço
export function drawCoupon(route, economy, why){
  var pl = route.rec && route.rec.pl, without = pl ? route.semPreco.length : 0, value = $('hero-value'), sub = $('heroSub');
  draw(pl ? couponStores(pl).map(function(s){ return html`<p class="receipt-store"><span>${s[0]}</span><i></i><b class="num">${brl.format(s[1])}</b></p>`; }) : nothing, $('receipt-stores'));
  $('heroK').textContent = pl ? 'Sua lista dá' : 'Bem-vindo ao';
  value.textContent = pl ? brl.format(pl.total) : 'EconomIA';
  value.style.setProperty('--letters', value.textContent.length);
  draw(!pl ? why : html`${[pricesFrom(), without ? without + (without > 1 ? ' itens' : ' item') + ' sem preço' : ''].filter(Boolean).join(' · ')}${
    economy > 0 ? html`<br>${brl.format(economy)} abaixo da média das lojas` : ''}`, sub);
  $('receipt-open').hidden = !pl;
}
