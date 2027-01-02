/* Dentro do item da lista: a linha Volta a cada (a Reposição dele) e o Mudar o nome. */
import { paidFollows } from "./past-purchases.js";
import { whereChoices } from "./compare.js";
import { fieldsOf, amountField, moreFields, bindFields, applyFields } from "../components/item-fields.js";
import { toast } from "../api/server.js";
import { bIc } from "../components/title-icons.js";
import { changeList } from "../components/selection.js";
import { afterWindow, closeDialog, openDialog, DLG, photoJn } from "../components/window.js";
import { $ } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { state } from "../core/state.js";
import { cuts, norm } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, html, draw } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { NAME } from "../shared/text-sizes.js";
import { itemFromList } from "./chat.js";
import { openRepeat } from "./restock-form.js";
import { everyOf } from "./restock-rhythm.js";
import { consOf, repFromName, restockWhenTxt } from "./restock.js";

var IC_BACK = html`<svg class="detail-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.REPEAT)}</svg>`, ARROW = html`<svg class="i-back-arrow" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_RIGHT)}</svg>`;
export function backRow(x){
  var r = repFromName(x.it.produto, consOf(x.it.produto));
  return html`<button type="button" class="i-back" data-back-every="${x.i}">${IC_BACK}<span>Volta a cada <span class="i-back-val">· ${r ? everyOf(r) + ', ' + restockWhenTxt(r).toLowerCase() : x.r.media ? 'só pelo ritmo das compras' : 'Nenhum'}</span></span>${ARROW}</button>`;
}
/* O mesmo item com outro nome: as compras, a quantidade, as listas e a Reposição continuam com ele */
export function renameItem(it, name){
  var stale = it.produto, k = norm(stale);
  it.produto = name;
  if (norm(name) !== k){ it.escolha = undefined; it.similares = undefined; it.ean = undefined; }
  state.listas.forEach(function(l){ l.comprados = l.comprados.map(function(c){ return c === k ? norm(name) : c; }); });
  state.reposicao.forEach(function(r){ if (norm(r.item || '') === k) r.item = name; });
}
function openRename(it){
  openDialog('Mudar o nome', '', html`<form class="window-form" id="rename-form" novalidate><input class="field" id="rename-in" maxlength="${NAME}" .value=${it.produto} aria-label="Nome do item" autocomplete="off" enterkeyhint="done"><p
    class="hint">As compras e a conta de quando acaba continuam com ele.</p><div class="row-form window-actions"><button type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`);
  var field = $('rename-in'); field.focus({preventScroll:true}); field.select();
  $('rename-form').addEventListener('submit', function(e){
    e.preventDefault();
    var name = cuts(field.value.replace(/\s+/g, ' ').trim(), NAME), other = itemFromList(name);
    if (!norm(name)){ toast('Escreva o nome.'); refuse(field); return; }
    if (other >= 0 && state.lista[other] !== it){ toast('"' + state.lista[other].produto + '" já está na lista'); refuse(field); return; }
    closeDialog();
    if (name !== it.produto) afterWindow(function(){ paidFollows(it.produto, name); changeList(function(){ renameItem(it, name); return 'Agora é ' + name; }); everything(); });
  });
}
// o recado, quando comprar, a surpresa e a quantidade de um item que já está na lista
export function openItemDetails(it){
  var v = Object.assign(fieldsOf(it), {setor:it.setor || ''}), open = {note:true, when:true, secret:!!v.secret};
  openDialog(it.produto, 'h-lista', html`<form class="window-form" id="details-form" novalidate><div class="window-field"><div class="window-heading">${bIc('list')}Quantidade</div><div id="details-much"></div></div><div class="window-field"><div class="window-heading">${bIc('store')}Onde comprar</div><div class="seg choices" id="details-where" role="group" aria-label="Onde comprar"></div></div><div id="details-more"></div><div
    class="row-form window-actions"><button type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`);
  var paint = function(){ draw(amountField(v, it.produto), $('details-much')); draw(moreFields(v, open), $('details-more')); draw(whereChoices(v.setor), $('details-where')); };
  $('details-where').addEventListener('click', function(e){ var b = e.target.closest('[data-v]'); if (b){ v.setor = b.dataset.v; paint(); } });
  paint(); bindFields($('details-form'), function(){ return v; }, open, paint);
  DLG.fotoDe = function(){ return JSON.stringify(v); }; DLG.foto = photoJn(); DLG.salvar = function(){ $('details-form').requestSubmit(); };
  $('details-form').addEventListener('submit', function(e){
    e.preventDefault();
    var wrong = applyFields({}, v); if (wrong){ toast(wrong); return; }
    closeDialog();
    afterWindow(function(){ changeList(function(){ applyFields(it, v); it.setor = v.setor || undefined; return it.produto + ': mudou'; }); everything(); });
  });
}
$('wish').addEventListener('click', function(e){
  var more = e.target.closest('[data-more-of]');
  if (more){ var of = state.lista[Number(more.dataset.moreOf)]; if (of) openItemDetails(of); return; }
  var back = e.target.closest('[data-back-every]'), rename = e.target.closest('[data-rename]');
  var it = state.lista[Number(back ? back.dataset.backEvery : rename ? rename.dataset.rename : -1)];
  if (!it) return;
  if (rename) openRename(it);
  else openRepeat(repFromName(it.produto, consOf(it.produto)), it.produto);
});
