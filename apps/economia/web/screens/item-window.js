/* A janela de um item. */
import { splitMessage } from "../helpers/split-message.js";
import { fieldsOf, amountField, moreFields, bindFields, readAmount } from "../components/item-fields.js";
import { choicesHtml } from "../components/choices.js";
import { sugClosing } from "../components/suggestions.js";
import { DLG, openDialog, photoJn } from "../components/window.js";
import { arr, $ } from "../core/boot.js";
import { renderAddFields } from "../core/new-from-correria.js";
import { MODE, state } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { currentList, defaultList, listsOn } from "../helpers/lists.js";
import { draw } from "../shared/lit.js";
import { renderSectorAdd } from "./compare.js";
import { renderHist } from "./history.js";
import { closePanels } from "./list-photo.js";
import { icList } from "./lists.js";
import { setADDOTHER } from "./restock-form.js";
import { tasteHint, readTastesPg } from "./review.js";
import { clearNewAsk } from "./same-question.js";
import { NEW_PHOTO, renderNewPhoto, setNEWPHOTO } from "./settings-extras.js";

/* ----- o Adicionar do CorrerIA (?novo=<tipo>&janela=1). A janela de cadastro sozinha (a página é a janela) e os avisos à página em
   volta, só para o window.parent e com a origem desta: {novo: 'pronto', tipo} quando a janela está desenhada, {novo: 'salvo', tipo,
   nome} depois de gravar e {novo: 'fechou', tipo} quando fecha sem salvar (um tipo que o app não tem: {novo: 'fechou', tipo, erro:
   'tipo'}). A ordem {novo: 'fechar'} da página em volta é o X (com a pergunta já aberta, fecha sem salvar, como o Voltar). Cada tipo
   abre a janela e devolve a função que diz o que entrou desde então (os nomes). ----- */
export var ADD_LIST = null, ADD_SPEECH = false;
export function setADDLIST(v) { return (ADD_LIST = v); }
export function setADDSPEECH(v) { return (ADD_SPEECH = v); }
export function addList(){ return DLG && DLG.add && ADD_LIST != null ? ADD_LIST : currentList(); }
function itemsByList(){  // produto em cada lista (ou sem lista): o que entrou desde que a janela abriu
  var o = {};
  state.lista.forEach(function(i){ (listsOn() && arr(i.listas).length ? i.listas : ['']).forEach(function(l){ o[norm(i.produto) + '|' + l] = i.produto; }); });
  return o;
}
// a quantidade ao lado do nome e, fechados, o recado, quando comprar e a surpresa
export var NEW_FIELDS = fieldsOf(), NEW_OPEN = {};
export function renderNewFields(){ draw(amountField(NEW_FIELDS), $('new-much')); draw(moreFields(NEW_FIELDS, NEW_OPEN), $('new-more')); }
export function clearNewFields(){ NEW_FIELDS = fieldsOf(); Object.keys(NEW_OPEN).forEach(function(k){ delete NEW_OPEN[k]; }); $('new-much-note').hidden = true; renderNewFields(); }
['new-much', 'new-more'].forEach(function(id){ bindFields($(id), function(){ return NEW_FIELDS; }, NEW_OPEN, renderNewFields); });
// «2 detergente»: o 2 escrito na frente vira a quantidade
$('new-item').addEventListener('change', function(){
  var said = this.value.trim(), got = splitMessage(said)[0];
  if (!got || !got.quantidade || !/^\d/.test(said) || norm(got.produto) === norm(said)) return;
  var much = got.quantidade.replace(/\s*(x|un\.?|unid\.?|unidades?)$/i, '');
  if (!readAmount(much)) return;
  NEW_FIELDS.much = much; this.value = got.produto; renderNewFields();
  $('new-much-note').textContent = 'Você escreveu «' + said + '»: o ' + much + ' virou a quantidade.'; $('new-much-note').hidden = false;
});
export function openItemDialog(){  // o Adicionar item (os quadrinhos, o Item, o Onde comprar e a Lista) na janela Novo item
  var before = itemsByList();
  var pad = defaultList();
  ADD_LIST = currentList() || (listsOn() && pad ? pad.id : '');
  openDialog('Novo item', 'h-lista', $('addArea'), null, true);
  DLG.add = true;
  $('addMsg').textContent = ''; $('addMsg').className = 'hint'; clearNewAsk();
  readTastesPg(); tasteHint();  // A dica do amado e do odiado
  if (ADD_SPEECH) ADD_SPEECH = false; else closePanels();  // Tudo fechado, menos o que o Falar trouxe para conferir
  renderSectorAdd(); renderListAdd(); renderHist(); renderNewPhoto(); clearNewFields();
  $('add-photo').hidden = !state.repor.fotos || MODE !== 'addon';
  DLG.aoFechar = function(){
    sugClosing(); setADDOTHER(false);
    closePanels();
    $('add-house').appendChild($('addArea')); ADD_LIST = null;
    setNEWPHOTO(''); renderNewPhoto();
    $('new-item').value = ''; $('new-aisle').value = '';  // O Descartar descarta (o texto voltava na próxima vez)
  };
  DLG.fotoDe = function(){ return [$('new-item').value, $('new-aisle').value, $('new-list').value, NEW_PHOTO, JSON.stringify(NEW_FIELDS)].join('|'); };
  DLG.foto = photoJn(); DLG.salvar = function(){ $('addForm').requestSubmit(); };
  return function(){ var now = itemsByList(), n = []; Object.keys(now).forEach(function(k){ if (!before[k] && n.indexOf(now[k]) < 0) n.push(now[k]); }); return n; };
}
// a Lista da janela: com as listas ligadas e mais de uma; fechado, «· o nome» ao lado do título
export function renderListAdd(){
  var ls = listsOn() ? state.listas : [];
  $('add-list').hidden = ls.length < 2;
  $('new-list').value = ls.some(function(l){ return l.id === ADD_LIST; }) ? ADD_LIST : '';
  draw(choicesHtml(ls.map(function(l){ return [l.id, l.nome, icList(l.id)]; }), ADD_LIST), $('new-list-choice'));
  renderAddFields();
}
