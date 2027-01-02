/* Pôr uma oferta na lista com um toque: o item leva o preço dela, até o dia em que ela vale, e a loja. O mesmo do services/offer_on_list.py. */
import { byName } from "../helpers/find-item.js";
import { toast } from "../api/server.js";
import { drawIcon } from "../components/icons.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { G, state } from "../core/state.js";
import { todayISO } from "../helpers/format.js";
import { byBlocked } from "../helpers/lists.js";
import * as icons from "../shared/icon-set.js";
import { html } from "../shared/lit.js";
import { goesOnList, goesToHistory, isElsewhere, joinsList } from "./history.js";
import { keepForUndo, toastUndo } from "./list.js";
import { canPut } from "./lists.js";

export function offerPrice(o){ return Number(o.preco_oferta) + (typeof o.frete === 'number' ? o.frete : 0); }
// a oferta já está na lista aberta, para comprar
export function offerOnList(o){ var it = byName(state.lista, o.produto); return !!it && !isElsewhere(it); }
export function offerFields(it, o){
  var seen = {preco:Math.round(offerPrice(o) * 100) / 100, em:todayISO(), oferta:true}; if (o.valido_ate) seen.ate = o.valido_ate;
  return {prateleira:Object.assign({}, it.prateleira, {[o.rede]:seen}), escolha:{rede:o.rede, obs:''}};
}
export function putOfferButton(o, id){
  var on = offerOnList(o);
  return html`<button type="button" class="ghost big ic-btn d-btn d-put" data-act="por" data-id="${id}" aria-pressed="${on}">${drawIcon(on ? icons.CHECK : icons.PLUS)}${on ? 'Na lista' : 'Pôr na lista'}</button>`;
}
export function putOffer(o){
  var it = byName(state.lista, o.produto);
  if (!canPut()){ toast(byBlocked()); return; }
  keepForUndo();
  if (offerOnList(o)){  // o segundo toque tira
    goesToHistory([it]); state.lista = state.lista.filter(function(i){ return i !== it; });
    save(false); toastUndo('"' + o.produto + '" saiu da lista'); everything(); return;
  }
  if (it) joinsList(o.produto); else goesOnList(o.produto);
  it = byName(state.lista, o.produto); Object.assign(it, offerFields(it, o));
  save(false); toastUndo('"' + o.produto + '" entrou na lista, com o preço no ' + G[o.rede].nome); everything();
}
