/* O que só esta casa sabe do preço de um item: o «Não é este», o Tenho desconto neste e o preço por quantidade, anotado na loja. */
import { toast } from "../api/server.js";
import { fieldIcon } from "../components/item-fields.js";
import { changeList } from "../components/selection.js";
import { bIc } from "../components/title-icons.js";
import { afterWindow, closeDialog, DLG, openDialog, photoJn } from "../components/window.js";
import { $, arr, brl } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { isTracking, save } from "../core/save.js";
import { G, nameOfStoreId, state } from "../core/state.js";
import { cuts, norm, todayISO } from "../helpers/format.js";
import { productOf } from "../helpers/not-this.js";
import { moneyOf, plainText } from "../helpers/own-discount.js";
import { inSector, departmentOf, itemOf, pctTxt } from "../helpers/price-math.js";
import { nextTierTxt, notedTiers, TIER_DAYS } from "../helpers/price-tiers.js";
import * as icons from "../shared/icon-set.js";
import { draw, html } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { NAME } from "../shared/text-sizes.js";


// ----- Não é este -----
// o botão em cada preço; q: o tamanho, quando não é o de sempre
export function notThisButton(it, id, q, obs, cls){
  var label = 'Não é este produto: ' + (obs || it.produto) + ' no ' + nameOfStoreId(id);
  return html`<button type="button" class="${cls || 'choice-btn'} not-this" data-not-this="${state.lista.indexOf(it)}" data-not-store="${id}" data-not-size="${q || ''}" data-not-obs="${obs || ''}" aria-label="${label}" title="Não é este produto">${fieldIcon(icons.BAN)}</button>`;
}
function productAt(it, id, q, obs){
  var info = itemOf(it.produto) || {}, size = q && arr(info.tamanhos).filter(function(t){ return t.rede === id && Number(t.quantidade) === Number(q) && (!obs || t.embalagem === obs); })[0];
  return size ? productOf(size) : productOf((info.precos || {})[id], (info.links || {})[id]);
}
function refuseProduct(it, id, q, obs){
  var p = productAt(it, id, q, obs), e = it.escolha;
  changeList(function(){
    it.recusados = arr(it.recusados).concat([{rede:id, nome:cuts(p.nome, NAME), link:p.link, em:todayISO()}]).slice(-30);
    if (e && !e.sim && e.rede === id && Number(e.q || 0) === Number(q || 0)) it.escolha = undefined;
    return (p.nome || 'O produto do ' + nameOfStoreId(id)) + ': fora da conta de ' + it.produto;
  });
  everything();
}
// no fim do item, o que foi tirado, para voltar atrás
export function refusedRow(x){
  var l = arr(x.it.recusados); if (!l.length) return '';
  return html`<p class="i-sub i-refused"><span>Não é este:</span>${l.map(function(r, k){ return html` <span class="i-refused-one">${r.nome || 'o produto sem nome'} (${nameOfStoreId(r.rede)}) <button type="button" class="link" data-not-back="${x.i}" data-not-k="${k}" aria-label="${'Voltar a contar ' + (r.nome || 'o produto') + ' do ' + nameOfStoreId(r.rede)}">Voltar</button></span>`; })}</p>`;
}
// embaixo do preço: «com mais 1, cada um sai R$ 5,99»
export function tierRow(t){ var txt = t.y ? nextTierTxt(t.y, t.n) : ''; return txt ? html`<p class="i-sub i-tier num">${txt.charAt(0).toUpperCase() + txt.slice(1)}.</p>` : ''; }

// ----- Tenho desconto neste -----
function discountTxt(d){ return d.pct ? pctTxt(d.pct) + '%' : brl.format(d.valor); }
export function ownDiscountButton(x){
  var d = x.it.desconto;
  return html`<button type="button" class="ghost big ic-btn" data-own-discount="${x.i}" aria-pressed="${!!d}">${fieldIcon(icons.PERCENT)}${d ? 'Desconto: ' + discountTxt(d) : 'Tenho desconto neste'}</button>`;
}
// «10%», «7,5» e «R$ 5,00» → {pct} ou {valor}; null sem entender
export function readDiscount(t){
  var said = plainText(t), n = moneyOf(said); if (!n) return null;
  return /r\$|reais/.test(said) ? (n <= 9999 ? {valor:n} : null) : n <= 95 ? {pct:n} : null;
}
function storesOf(product){ return Object.keys(G).filter(function(id){ return isTracking(id) && inSector(departmentOf(product))(id); }).sort(function(a, b){ return G[a].nome.localeCompare(G[b].nome, 'pt-BR'); }); }
function openOwnDiscount(it){
  var d = it.desconto || {}, ids = storesOf(it.produto);
  if (d.rede && ids.indexOf(d.rede) < 0) ids.push(d.rede);
  openDialog('Tenho desconto neste', '', html`<form class="window-form" id="own-discount-form" novalidate><p class="hint">${it.produto}: o do laboratório, o do plano de saúde, o de quem assina. A lista e o Roteiro passam a contar com ele.</p><div
    class="window-field"><label class="window-heading" for="own-discount-much">${fieldIcon(icons.PERCENT)}Quanto</label><input class="field num" id="own-discount-much" type="text" maxlength="12" autocomplete="off" placeholder="Ex.: 10% ou R$ 5,00" .value=${d.pct || d.valor ? discountTxt(d) : ''}><p
    class="hint">Em porcentagem, ou em reais a menos em cada unidade.</p></div><div class="window-field"><label class="window-heading" for="own-discount-store">${fieldIcon(icons.STORE)}Em qual loja</label><select class="field" id="own-discount-store"><option value="">Todas</option>${
    ids.map(function(id){ return html`<option value="${id}" ?selected=${d.rede === id}>${nameOfStoreId(id)}</option>`; })}</select></div><div
    class="window-field"><label class="window-heading" for="own-discount-how">${fieldIcon(icons.CREDIT_CARD)}Como se consegue</label><input class="field" id="own-discount-how" maxlength="${NAME}" autocomplete="off" placeholder="Ex.: dizer o CPF no caixa" .value=${d.como || ''}></div><div
    class="row-form window-actions">${it.desconto ? html`<button type="button" class="ghost big risk" id="own-discount-remove">${bIc('trash')}Tirar</button>` : ''}<button type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`, function(e){
    if (!e.target.closest('#own-discount-remove')) return;
    DLG.foto = null; closeDialog();
    afterWindow(function(){ changeList(function(){ it.desconto = undefined; return 'Sem desconto em ' + it.produto; }); everything(); });
  });
  draw(fieldIcon(icons.PERCENT), $('window-ic'));
  DLG.foto = photoJn(); DLG.salvar = function(){ $('own-discount-form').requestSubmit(); };
  $('own-discount-form').addEventListener('submit', function(e){
    e.preventDefault();
    var got = readDiscount($('own-discount-much').value), store = $('own-discount-store').value, how = cuts($('own-discount-how').value.trim(), NAME);
    if (!got){ toast('O desconto é uma porcentagem ou um valor, como 10% ou R$ 5,00.'); refuse($('own-discount-much')); return; }
    DLG.foto = null; closeDialog();
    afterWindow(function(){
      changeList(function(){ it.desconto = Object.assign(got, {rede:store || undefined, como:how || undefined}); return 'Desconto de ' + discountTxt(got) + ' em ' + it.produto; });
      everything();
    });
  });
}
$('wish').addEventListener('click', function(e){
  var no = e.target.closest('[data-not-this]'), back = e.target.closest('[data-not-back]'), off = e.target.closest('[data-own-discount]');
  if (!no && !back && !off) return;
  e.preventDefault();
  var it = state.lista[Number(no ? no.dataset.notThis : back ? back.dataset.notBack : off.dataset.ownDiscount)]; if (!it) return;
  if (no) return refuseProduct(it, no.dataset.notStore, no.dataset.notSize, no.dataset.notObs);
  if (off) return openOwnDiscount(it);
  changeList(function(){
    var gone = arr(it.recusados)[Number(back.dataset.notK)]; it.recusados = arr(it.recusados).filter(function(r){ return r !== gone; });
    if (!it.recusados.length) it.recusados = undefined;
    return ((gone && gone.nome) || 'O produto') + ': de volta na conta de ' + it.produto;
  });
  everything();
});

// ----- O preço por quantidade, no Comprar agora -----
export function tierNoteButton(){ return html`<button type="button" class="ghost big ic-btn" id="purchase-tier">${fieldIcon(icons.LAYERS)}Preço por quantidade</button>`; }
/* ks: os itens da compra; back: o que abrir depois (a compra de onde a pessoa veio) */
export function openTierNote(ks, id, back){
  var its = state.lista.filter(function(i){ return ks.indexOf(norm(i.produto)) >= 0; }), at = function(){ return its[Number($('tier-item').value)]; };
  var put = function(it, rows, msg){ var l = arr(it.faixas).filter(function(t){ return t.rede !== id; }).concat(rows.map(function(t){ return {rede:id, n:t.n, preco:t.preco, em:todayISO()}; })); it.faixas = l.length ? l : undefined; DLG.foto = null; closeDialog(); save(msg); everything(); };
  openDialog('Preço por quantidade', '', html`<form class="window-form" id="tier-form" novalidate><p class="hint">Quando levar mais deixa cada um mais barato no ${nameOfStoreId(id)}. Vale por ${TIER_DAYS} dias.</p><div
    class="window-field"><label class="window-heading" for="tier-item">${fieldIcon(icons.LIST)}Item</label><select class="field" id="tier-item">${its.map(function(it, k){ return html`<option value="${k}">${it.produto}</option>`; })}</select></div><div
    class="window-field"><label class="window-heading" for="tier-n">${fieldIcon(icons.LAYERS)}A partir de quantas unidades</label><input class="field num" id="tier-n" type="text" inputmode="numeric" maxlength="2" autocomplete="off" placeholder="Ex.: 3"></div><div
    class="window-field"><label class="window-heading" for="tier-price">${fieldIcon(icons.TAG)}Quanto sai cada uma</label><input class="field num" id="tier-price" type="text" inputmode="decimal" maxlength="12" autocomplete="off" placeholder="Ex.: 5,99"></div><div id="tier-kept"></div><div
    class="row-form window-actions"><button type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`, function(e){
    var off = e.target.closest('[data-tier-off]'); if (off) put(at(), notedTiers(at(), id).filter(function(t){ return t.n !== Number(off.dataset.tierOff); }), 'Preço por quantidade tirado');
  });
  draw(fieldIcon(icons.LAYERS), $('window-ic'));
  var showKept = function(){
    var kept = at() ? notedTiers(at(), id) : [];
    draw(kept.length ? html`<ul class="rows">${kept.map(function(t){ return html`<li class="row"><span class="r-name num">A partir de ${t.n}, ${brl.format(t.preco)} cada</span><button type="button" class="link" data-tier-off="${t.n}">Tirar</button></li>`; })}</ul>` : '', $('tier-kept'));
  };
  $('tier-item').addEventListener('change', showKept); showKept();
  DLG.foto = photoJn(); DLG.salvar = function(){ $('tier-form').requestSubmit(); }; DLG.aoFechar = function(){ afterWindow(back); };
  $('tier-form').addEventListener('submit', function(e){
    e.preventDefault();
    var n = Number($('tier-n').value.trim()), price = moneyOf($('tier-price').value);
    if (!(Number.isInteger(n) && n > 1)){ toast('Escreva a partir de quantas unidades, de 2 em diante.'); refuse($('tier-n')); return; }
    if (!price){ toast('Escreva quanto sai cada uma, como 5,99.'); refuse($('tier-price')); return; }
    put(at(), notedTiers(at(), id).filter(function(t){ return t.n !== n; }).concat([{n:n, preco:price}]), 'A partir de ' + n + ', ' + brl.format(price) + ' cada');
  });
}
