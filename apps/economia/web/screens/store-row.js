/* Uma loja, uma linha: no celular, a distância, o clube e se tem preço; no computador, a tabela com o clube e o desconto que mudam ali mesmo. O resto abre no toque. */
import { toast } from "../api/server.js";
import { drawIcon } from "../components/icons.js";
import { $ } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { G, state } from "../core/state.js";
import { discountOf, pctTxt } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { html, live, nothing } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { removeDiscount, renderStores, switchClub } from "./stores.js";
import { setRouteView } from "./route.js";

export var STORE_OPEN = {};  // as abertas, até sair do app

// s: {id, name, on, mark: o atributo da caixa, far: «0,6 km», when: o horário, has: tem preço, said: «Mais longe, mas você acompanha», web, own: o clube e o desconto são desta casa}
export function storeRowHead(s){
  var club = state.clubes.indexOf(s.id) >= 0, off = discountOf(s.id), open = !!STORE_OPEN[s.id], label = s.has ? 'tem preço' : 'sem preços';
  var small = [s.far, club ? 'clube' : '', off ? pctTxt(off.pct) + '% seu' : '', s.on ? label : ''].filter(Boolean).join(' · ');
  return html`<label class="track"><input type="checkbox" class="circle" data-rede=${s.mark ? nothing : s.id} data-mkt=${s.mark || nothing} .checked=${live(!!s.on)} aria-label="Acompanhar ${s.name}"></label><button
    type="button" class="store-line" data-store-open="${s.id}" aria-expanded="${open}"><span class="store-name"><b class="r-name">${s.name}</b><small class="on-phone">${small}</small>${
    s.said ? html`<small class="on-wide">${s.said}</small>` : ''}</span>${drawIcon(icons.CHEVRON_RIGHT, 'store-arrow')}</button><span
    class="r-val num on-wide">${s.far}</span><span class="on-wide">${s.on && s.own ? html`<input type="checkbox" class="switch" role="switch" data-club-of="${s.id}" .checked=${live(club)} aria-label="Sou do clube de ${s.name}">` : ''}</span><span
    class="on-wide store-pct">${s.on && s.own ? html`<input class="field num" inputmode="decimal" maxlength="5" autocomplete="off" data-pct-of="${s.id}" .value=${live(off ? pctTxt(off.pct) + '%' : '')} placeholder="0%" aria-label="Desconto fixo em ${s.name}, em %">` : ''}</span><span
    class="on-wide store-from">${s.on ? html`<span class="chip ${s.has ? 'seal' : 'warn'}">${s.has ? s.from || 'Tem preço' : 'Sem preços'}</span>` : ''}</span>`;
}
export function storeHeadings(own){
  return html`<li class="row store-row store-heads on-wide" aria-hidden="true"><span></span><span>Loja</span><span>Distância</span><span>${own ? 'Clube' : ''}</span><span>${own ? 'Desconto fixo' : ''}</span><span>De onde vem o preço</span></li>`;
}
// «7,5%» → 7,5; vazio ou zero tira o desconto; null sem entender
export function readPct(said){
  var t = String(said || '').replace('%', '').replace(',', '.').trim(), n = Math.round(Number(t) * 10) / 10;
  return !t || n === 0 ? 0 : n >= 0.5 && n <= 50 ? n : null;
}
export function keepPct(id, said){
  var n = readPct(said), old = discountOf(id); if (n == null) return false;
  if (!n && !old || old && old.pct === n) return true;
  removeDiscount(id); if (n) state.descontos[id] = {pct:n, como:old ? old.como : ''};
  save(n ? 'Desconto de ' + pctTxt(n) + '% em ' + G[id].nome : 'Sem desconto fixo: ' + G[id].nome);
  setRouteView(null); return true;
}
$('stores-cats').addEventListener('click', function(e){
  var b = e.target.closest('[data-store-open]'); if (!b) return;
  STORE_OPEN[b.dataset.storeOpen] = !STORE_OPEN[b.dataset.storeOpen]; renderStores();
});
$('stores-cats').addEventListener('change', function(e){
  var club = e.target.closest('[data-club-of]'), pct = e.target.closest('[data-pct-of]');
  if (club){ switchClub(club.dataset.clubOf); return; }
  if (!pct) return;
  if (keepPct(pct.dataset.pctOf, pct.value)) everything();
  else { toast('O desconto vai de 0,5% a 50%.'); refuse(pct); }
});
