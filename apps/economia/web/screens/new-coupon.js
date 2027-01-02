/* Guardar um cupom escrevendo, dizer que já usou, e o que ele muda em cada parada do Roteiro. */
import { isTracking } from "../helpers/stores.js";
import { toast } from "../api/server.js";
import { bIc } from "../components/title-icons.js";
import { closeDialog, DLG, openDialog, photoJn } from "../components/window.js";
import { brl, $ } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { G, nameOfStoreId, state } from "../core/state.js";
import { cuts, norm, todayISO, yearDate } from "../helpers/format.js";
import { couponsToRemember, readCoupon } from "../helpers/own-discount.js";
import { fieldIcon, readNextDay } from "../components/item-fields.js";
import * as icons from "../shared/icon-set.js";
import { html, live } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { NAME } from "../shared/text-sizes.js";

/* Um cupom igual (a loja, o que dá e o código) já está guardado? */
export function hasCoupon(c){ return state.cupons_meus.some(function(k){ return k.rede === c.rede && norm(k.beneficio) === norm(c.beneficio) && (k.codigo || null) === (c.codigo || null); }); }
function readUntil(t){
  t = String(t || '').trim(); var today = yearDate(todayISO());
  return !t ? null : t === today || t === today.slice(0, 5) ? todayISO() : readNextDay(t);
}
/* c: o que já se sabe dele (o da foto), ou nada */
export function openNewCoupon(c){
  c = c || {};
  var ids = Object.keys(G).filter(function(id){ return isTracking(id) || id === c.rede; }).sort(function(a, b){ return G[a].nome.localeCompare(G[b].nome, 'pt-BR'); });
  var field = function(id, ic, name, value, more){ return html`<div class="window-field"><label class="window-heading" for="${id}">${fieldIcon(ic)}${name}</label><input class="field" id="${id}" type="text" maxlength="${NAME}" autocomplete="off" placeholder="${more}" .value=${value || ''}></div>`; };
  openDialog('Novo cupom', 'h-contas', html`<form class="window-form" id="new-coupon-form" novalidate><div class="window-field"><label class="window-heading" for="coupon-store">${fieldIcon(icons.STORE)}Loja</label><select class="field" id="coupon-store"><option value="">Escolha a loja</option>${
    ids.map(function(id){ return html`<option value="${id}" .selected=${live(id === c.rede)}>${G[id].nome}</option>`; })}</select></div>${
    field('coupon-gives', icons.TICKET, 'O que ele dá', c.beneficio, 'Ex.: 20% ou R$ 10 acima de R$ 150')}${field('coupon-product', icons.TAG, 'Para qual produto', c.produto, 'Em branco, para a compra toda')}${
    field('coupon-code', icons.HASH, 'Código', c.codigo, 'Se tiver')}${field('coupon-until', icons.CALENDAR, 'Vale até', c.valido_ate ? yearDate(c.valido_ate) : '', 'dd/mm')}<div
    class="set-row"><div><h3 class="set-t"><label for="coupon-once">Vale uma vez só</label></h3><p class="sec-meta">Depois de usar, toque em Já usei, e ele sai da conta.</p></div><input type="checkbox" class="switch" role="switch" id="coupon-once" .checked=${c.uma_vez !== false}></div><div
    class="row-form window-actions"><button type="submit" class="btn">${bIc('check')}Guardar</button></div></form>`);
  DLG.foto = photoJn(); DLG.salvar = function(){ $('new-coupon-form').requestSubmit(); };
  $('new-coupon-form').addEventListener('submit', function(e){
    e.preventDefault();
    var at = function(id){ return cuts($(id).value.replace(/\s+/g, ' ').trim(), NAME); }, until = readUntil($('coupon-until').value);
    var k = {id:'meu-' + Date.now().toString(36), rede:$('coupon-store').value, beneficio:at('coupon-gives'), codigo:at('coupon-code') || null, condicao:c.condicao || '', valido_ate:until, produto:at('coupon-product'), uma_vez:$('coupon-once').checked ? undefined : false, escrito:c.beneficio ? undefined : true, criado:todayISO()};
    if (!k.rede){ toast('Escolha a loja do cupom.'); refuse($('coupon-store')); return; }
    if (k.beneficio.length < 2){ toast('Escreva o que o cupom dá, como 20% ou R$ 10.'); refuse($('coupon-gives')); return; }
    if (until === ''){ toast('O cupom vale até uma data de hoje em diante, como 25/12.'); refuse($('coupon-until')); return; }
    if (hasCoupon(k)){ toast('Esse cupom já está guardado.'); return; }
    state.cupons_meus.push(k);
    DLG.foto = null; closeDialog();
    save(readCoupon(k) ? 'Cupom guardado' : 'Cupom guardado, só como lembrete: o que ele dá não entra na conta');
    everything();
  });
}
$('coupon-new').addEventListener('click', function(){ openNewCoupon(); });
/* O Já usei, no cupom que vale uma vez */
export function usedButton(k, i){ return k.uma_vez === false || k.usado ? '' : html`<button type="button" class="link" data-coupon-used="${i}" aria-label="${'Já usei o cupom ' + k.beneficio}">Já usei</button>`; }

/* Na parada: o cupom da compra toda, se ela alcança, e os que só dá para lembrar */
export function couponRows(id, lines, coupon){
  var row = function(txt){ return html`<p class="pack-offer stop-coupon num">${txt}</p>`; }, code = function(c){ return c.codigo ? ' (' + c.codigo + ')' : ''; };
  return html`${!coupon ? '' : row(coupon.falta ? 'Faltam ' + brl.format(coupon.falta) + ' para usar o cupom: ' + coupon.cupom.beneficio + code(coupon.cupom)
    : 'Com o seu cupom, ' + brl.format(coupon.vale) + ' a menos: ' + coupon.cupom.beneficio + code(coupon.cupom))}${couponsToRemember(id, lines).map(function(c){ return row('Você tem um cupom no ' + nameOfStoreId(id) + ': ' + c.beneficio + code(c)); })}`;
}
