/* Lista: o que está nela e não é para comprar agora, em grupos que abrem: Pedidos (no alto), Em casa, Para mais tarde e Sem pressa. */
import { seasonLine, seasonSmall } from "./care.js";
import { openItemDetails } from "./item-back.js";
import { qtyOf } from "./compare.js";
import { amountBefore } from "../helpers/how-much.js";
import { changeList } from "../components/selection.js";
import { onOpen } from "../components/title-icons.js";
import { $, brl, arr } from "../core/boot.js";
import { state, DAYS } from "../core/state.js";
import { yearDate } from "../helpers/format.js";
import { startsTxt, WAITS, wantsNow } from "../helpers/item-wait.js";
import { itemEnd } from "../helpers/running-out.js";
import { pricesOf } from "../helpers/price-math.js";
import { draw, html, live, nothing } from "../shared/lit.js";
import { bIc } from "../components/title-icons.js";
import { goesToHistory } from "./history.js";
import { summaryPrice, purchaseToday } from "./list.js";
import { writeOffText } from "./list-item.js";
import { itemIcon } from "./lists.js";

var OPEN = {};
var WANT = {pedido:'Pôr', casa:'Acabou', depois:'Entrar já', calma:'Quero agora'};
function waitTxt(x){
  var it = x.it, why = x.espera;
  if (why === 'pedido') return (it.pedido.por || 'Alguém') + ' pediu';
  if (why === 'depois') return startsTxt(it);
  if (why === 'casa'){ var end = itemEnd(it, x.r); return end ? 'Deve durar até ' + yearDate(end.quando) : it.compras && it.compras.length ? 'Comprado em ' + yearDate(it.compras.toSorted().pop()) : 'Comprado'; }
  var r = summaryPrice(x, pricesOf(it.produto)), low = writeOffText(x);
  return [r ? brl.format(r.v) + ' · ' + r.onde : 'Sem preço', low].filter(Boolean).join(' · ');
}
function waitRow(x){
  return html`<li class="row wait-row">${itemIcon(x.it.produto)}<button type="button" class="r-name link-name" data-open-item="${x.i}">${x.it.produto}<small>${waitTxt(x)}</small></button><span class="wait-acts">${
    x.espera === 'pedido' ? html`<button type="button" class="ghost big" data-wait-no="${x.i}">${bIc('x')}Agora não</button>` : nothing}<button type="button" class="ghost big" data-wait-yes="${x.i}">${bIc('check')}${WANT[x.espera]}</button></span></li>`;
}
function group(why, title, xs){
  return !xs.length ? nothing : html`<details class="inactive" data-wait="${why}" ?open=${live(OPEN[why] == null ? why === 'pedido' : OPEN[why])}><summary>${title} (${xs.length})</summary><ul class="rows">${xs.map(waitRow)}</ul></details>`;
}
// o que se compra na feira: sem preço, num grupo só dele, que no dia dela sobe para o alto
function fairGroup(xs, today){
  return !xs.length ? nothing : html`<details class="inactive" data-wait="feira" ?open=${live(OPEN.feira == null ? true : OPEN.feira)}><summary>${today ? 'Hoje tem feira' : 'Feira'} (${xs.length})</summary>${seasonLine()}<ul class="rows">${xs.map(function(x){
    return html`<li class="row wait-row">${itemIcon(x.it.produto)}<button type="button" class="r-name link-name" data-open-item="${x.i}">${amountBefore(x.it, qtyOf(x.it))}${x.it.produto}${x.it.recado ? html`<small>${x.it.recado}</small>` : ''}${seasonSmall(x.it.produto)}</button><span class="wait-acts"><button type="button" class="ghost big" data-comprei="${x.i}">${bIc('check')}Comprei</button></span></li>`; })}</ul></details>`;
}
export function fairToday(){ return arr(state.cotidiano.feira).indexOf(DAYS[new Date().getDay()].id) >= 0; }
export function renderWaiting(items, fair){
  var of = function(k){ return items.filter(function(x){ return x.espera === k; }); }, today = fairToday(), stand = fairGroup(fair, today);
  draw(html`${group('pedido', WAITS[0][1], of('pedido'))}${today ? stand : nothing}`, $('wish-asked'));
  draw(html`${today ? nothing : stand}${WAITS.slice(1).map(function(w){ return group(w[0], w[1], of(w[0])); })}`, $('wish-bought'));
}
['wish-asked', 'wish-bought'].forEach(function(id){
  onOpen($(id), function(d, didOpen){ if (d.dataset.wait) OPEN[d.dataset.wait] = didOpen; });
  $(id).addEventListener('click', function(e){
    var b = e.target.closest('[data-wait-yes],[data-wait-no],[data-open-item],[data-comprei]'); if (!b) return;
    if (b.dataset.openItem != null){ var of = state.lista[Number(b.dataset.openItem)]; if (of && of.oculto == null) openItemDetails(of); return; }
    if (b.dataset.comprei != null){ var got = state.lista[Number(b.dataset.comprei)]; if (got) changeList(function(){ purchaseToday([got]); return got.produto + ' comprado'; }); return; }
    var no = b.dataset.waitNo != null, at = Number(no ? b.dataset.waitNo : b.dataset.waitYes), it = state.lista[at]; if (!it) return;
    changeList(function(){
      if (no) goesToHistory(state.lista.splice(at, 1)); else wantsNow(it);
      return '"' + it.produto + '" ' + (no ? 'não entrou na lista' : 'é para comprar');
    });
  });
});
