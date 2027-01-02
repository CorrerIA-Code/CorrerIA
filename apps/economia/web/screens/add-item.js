/* Adicionar um item e corrigir o nome. */
import { applyFields } from "../components/item-fields.js";
import { toast } from "../api/server.js";
import { sugClosing } from "../components/suggestions.js";
import { REC } from "../components/voice.js";
import { DLG, closeDialog, photoJn } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { onWrite, renderAddFields } from "../core/new-from-correria.js";
import { save } from "../core/save.js";
import { MODE, state, setToastT, toastT } from "../core/state.js";
import { cuts, norm } from "../helpers/format.js";
import { markSince } from "../helpers/price-math.js";
import { draw, html, keyed } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { REC_RETURN, histWrite, toVoiceChat, setRECBACK } from "./chat.js";
import { putSectorAdd } from "./compare.js";
import { goesOnList, joinsList, renderHist } from "./history.js";
import { addList, NEW_FIELDS, clearNewFields } from "./item-window.js";
import { opensPhoto, readAsks } from "./list-photo.js";
import { renderList } from "./list.js";
import { listsOn, listName, canPut, byBlocked } from "./lists.js";
import { renderScreenOffers } from "./offers.js";
import { ADD_OTHER, setADDOTHER, setOTHERNOTICE } from "./restock-form.js";
import { PHOTO_GOES, NEW_PHOTO, renderNewPhoto, setNEWPHOTO } from "./settings-extras.js";
import { asksBefore, clearNewAsk, onNewAnswer, putAgain } from "./same-question.js";
import { CHAT, stopSpeech, renderRecording } from "./speak.js";
import { NAME } from "../shared/text-sizes.js";

window.addEventListener('popstate', function(){
  if (REC_RETURN){ setRECBACK(false); return; }
  if (histWrite()) return;
  if (CHAT.grav) toVoiceChat(true);
  if (REC){ stopSpeech(true); renderRecording(); }
});

$('photo-add').addEventListener('click', function(){
  var newOnes = 0;
  if (readAsks()){ $('photo-msg').className = 'hint err'; $('photo-msg').textContent = 'Há itens parecidos com os da lista. Responda É o mesmo ou São dois.'; return; }
  if (!canPut()){ $('photo-msg').className = 'hint err'; $('photo-msg').textContent = byBlocked(); return; }
  [].forEach.call($('photo-items').querySelectorAll('li'), function(li){
    var c = li.querySelector('input[type=checkbox]'), name = cuts(li.querySelector('textarea').value.trim(), NAME);
    if (!c.checked || c.disabled || name.length < 2) return;
    var qtyCount = Number(li.querySelector('.quantity b').textContent);
    if (joinsList(name, qtyCount)){ newOnes++; return; }
    if (state.lista.some(function(x){ return norm(x.produto) === norm(name); })) return;
    goesOnList(name, '', qtyCount, true); newOnes++;
  });
  if (!newOnes){ $('photo-msg').className = 'hint err'; $('photo-msg').textContent = 'Marque pelo menos um item.'; return; }
  var entered = (newOnes > 1 ? newOnes + ' itens entraram' : '1 item entrou') + ' na lista. Os preços aparecem depois da próxima busca.';
  addReady(false, entered, function(){ opensPhoto(false); $('addMsg').className = 'hint ok'; $('addMsg').textContent = entered; }); renderScreenOffers();
});

onNewAnswer(function(name, other){
  if (!canPut()){ $('addMsg').className = 'hint err'; $('addMsg').textContent = byBlocked(); return; }
  var joined = putAgain(name), said = '"' + name + '" ' + (joined ? 'entrou em ' + listName(addList()) : 'já está na lista') + '.';
  addReady(other, said.slice(0, -1), function(){ $('new-item').value = ''; sugClosing(); clearNewAsk(); $('addMsg').className = 'hint ok'; $('addMsg').textContent = said; });
  renderScreenOffers();
});
$('addForm').addEventListener('submit', function(e){
  e.preventDefault();
  if (PHOTO_GOES){ PHOTO_GOES.then(function(){ $('addForm').requestSubmit(); }); return; }  // A foto a caminho
  var other = ADD_OTHER; setADDOTHER(false);
  var name = $('new-item').value.trim(), msg = $('addMsg'), target = addList();
  if (name.length < 3){ msg.className = 'hint err'; msg.textContent = 'Escreva o nome do produto, com tamanho ou dosagem se tiver.'; refuse($('new-item')); return; }
  if (!canPut()){ msg.className = 'hint err'; msg.textContent = byBlocked(); return; }
  var alreadyHas = state.lista.filter(function(i){ return norm(i.produto) === norm(name); })[0];
  if (joinsList(name)){
    applyFields(alreadyHas, NEW_FIELDS);
    if (NEW_PHOTO) alreadyHas.foto = NEW_PHOTO;
    addReady(other, other ? 'Adicionado. Pode adicionar o próximo.' : 'Adicionado ' + (target ? 'a ' + listName(target) : 'à lista'), function(){
      $('new-item').value = ''; sugClosing(); clearNewFields();
      msg.className = 'hint ok'; msg.textContent = '"' + alreadyHas.produto + '" entrou ' + (target ? 'em ' + listName(target) : 'na lista') + '.';
    });
    return;
  }
  if (alreadyHas){ msg.className = 'hint err'; msg.textContent = listsOn() && arr(alreadyHas.listas).length ? 'Esse produto já está em ' + alreadyHas.listas.map(listName).join(', ') + '.' : 'Esse produto já está na lista.'; return; }
  if (asksBefore(other)) return;
  var wrong = applyFields({}, NEW_FIELDS);
  if (wrong){ msg.className = 'hint err'; msg.textContent = wrong; return; }
  var cameBack = goesOnList(name, $('new-aisle').value, 0, true);
  applyFields(state.lista[state.lista.length - 1], NEW_FIELDS);
  if (NEW_PHOTO) state.lista[state.lista.length - 1].foto = NEW_PHOTO;
  var wrote = addReady(other, other ? 'Adicionado. Pode adicionar o próximo.' : cameBack ? '"' + name + '" voltou para a lista' : target ? 'Adicionado a ' + listName(target) : 'Adicionado à lista', function(){
    $('new-item').value = ''; putSectorAdd(''); sugClosing(); clearNewFields();
    msg.className = 'hint ok'; msg.textContent = '"' + name + '" ' + (cameBack ? 'voltou para a lista, com as compras de antes.' : 'entrou na lista.'); renderHist();
  });
  renderScreenOffers();
  // o «Quis dizer…?» depois do aviso do salvo (com a janela fechada, ele vem no mesmo lugar e não pode ser coberto)
  if (!cameBack) wrote.then(function(){ askCorrection(name); });
});
// O Adicionar (e o Pôr na lista do código e o Adicionar à lista da foto) fecha a janela Novo item antes de gravar; o Adicionar e abrir outro deixa a
// janela aberta, limpa (o aviso por cima dela). No CorrerIA, o newSaved avisa o salvo limpa: tira da janela o que já entrou
export function addReady(other, notice, clean){
  if (other) setOTHERNOTICE(true);
  onWrite(function(){
    clean(); setNEWPHOTO(''); renderNewPhoto();
    if (other){ renderAddFields(); if (DLG) DLG.foto = photoJn(); }
    else if (DLG && DLG.add){ DLG.foto = null; closeDialog(); }
  });
  var p = save(notice); renderList();
  return Promise.resolve(p);
}
// ===== "Quis dizer…?": palavra que nenhum produto das lojas usa, trocada pela mais parecida do vocabulário aprendido =====
function askCorrection(name){
  if (MODE !== 'addon') return;
  fetch('api/corrigir?texto=' + encodeURIComponent(name), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    if (!j || !j.texto || norm(j.texto) === norm(name) || !state.lista.some(function(i){ return i.produto === name; })) return;
    var bt = html`<button type="button" class="link toast-a fix-btn" data-de="${name}" data-para="${j.texto}">${j.texto}</button>`;
    if (!(DLG && DLG.add)){
      var tt = $('toast'); draw(keyed({}, html`<span>"${name}" entrou na lista. Quis dizer ${bt}?</span>`), tt);  // Numa linha só, com o aviso em flex
      tt.hidden = false; tt.classList.add('with-action'); clearTimeout(toastT); setToastT(setTimeout(function(){ tt.hidden = true; tt.classList.remove('with-action'); }, 9000));
      return;
    }
    var msg = $('addMsg');
    msg.className = 'hint';
    draw(html`"${name}" entrou na lista. Quis dizer <button type="button" class="link fix-btn" data-de="${name}" data-para="${j.texto}">${j.texto}</button>?`, msg);
  }).catch(function(){});
}
export function swapName(src, to){
  var it = state.lista.filter(function(i){ return i.produto === src; })[0];
  if (!it) return false;
  if (state.lista.some(function(i){ return i !== it && norm(i.produto) === norm(to); })){ toast('"' + to + '" já está na lista'); return false; }
  it.produto = to; it.desde = markSince(); delete it.parecido_com;
  save('Trocado para "' + to + '"'); renderList(); renderScreenOffers();
  return true;
}
$('toast').addEventListener('click', function(e){
  var b = e.target.closest('.fix-btn'); if (!b) return;
  this.hidden = true; this.classList.remove('with-action'); swapName(b.dataset.de, b.dataset.para);
});
$('addMsg').addEventListener('click', function(e){
  var b = e.target.closest('.fix-btn'); if (!b) return;
  if (swapName(b.dataset.de, b.dataset.para)){ $('addMsg').className = 'hint ok'; $('addMsg').textContent = 'Trocado para "' + b.dataset.para + '".'; }
});
