/* O Adicionar aberto pelo CorrerIA. */
import { DLG, closeDialog, asksClose, leaveOpen } from "../components/window.js";
import { putSectorAdd } from "../screens/compare.js";
import { openItemDialog, renderListAdd, setADDLIST } from "../screens/item-window.js";
import { readForList } from "../screens/list-photo.js";
import { OTHER_NOTICE, openRepeat, setOTHERNOTICE } from "../screens/restock-form.js";
import { NEW, $ } from "./boot.js";
import { backup } from "./merge.js";
import { everything } from "./navigation.js";
import { BASE, RECORDING } from "./save.js";
import { state, setState } from "./state.js";

$('new-list-choice').addEventListener('click', function(e){ var b = e.target.closest('button[data-v]'); if (b){ setADDLIST(b.dataset.v); renderListAdd(); readForList(); } });
$('new-aisle-choice').addEventListener('click', function(e){ var b = e.target.closest('button[data-v]'); if (b) putSectorAdd(b.dataset.v); });
// os campos da janela que fecham pelo título (o aparelho lembra os fechados, como o A cada da Reposição)
// só o nome e a quantidade à vista: cada um dos outros é uma linha com o valor, que abre no toque (o aparelho lembra os abertos)
var OPEN_KEY = 'economia.campos-abertos';
function openFields(){ try { return JSON.parse(localStorage.getItem(OPEN_KEY) || '[]'); } catch { return []; } }
export function renderAddFields(){
  var open = openFields();
  Array.prototype.forEach.call($('addArea').querySelectorAll('[data-add-field]'), function(c){
    var k = c.dataset.addField, fe = open.indexOf(k) < 0, tt = c.querySelector('[data-adobra]'), v = tt.querySelector('.fl-val'), s = c.querySelector('.choices');
    c.classList.toggle('is-closed', fe); tt.setAttribute('aria-expanded', String(!fe));
    if (v && s) v.textContent = '· ' + ((s.querySelector('[aria-pressed="true"]') || {}).textContent || 'Nenhuma');
  });
}
export function openAddField(k){ var c = $('addArea').querySelector('[data-add-field="' + k + '"]'); if (c){ c.classList.remove('is-closed'); c.querySelector('[data-adobra]').setAttribute('aria-expanded', 'true'); } }
function foldAddField(tt){
  var k = tt.dataset.adobra, l = openFields().filter(function(x){ return x !== k; });
  if (tt.getAttribute('aria-expanded') !== 'true') l.push(k);
  try { localStorage.setItem(OPEN_KEY, JSON.stringify(l)); } catch { /* sem localStorage */ }
  renderAddFields();
}
$('addArea').addEventListener('click', function(e){ var tt = e.target.closest('[data-adobra]'); if (tt) foldAddField(tt); });
$('addArea').addEventListener('keydown', function(e){ var tt = e.target.closest('[data-adobra]'); if (tt && (e.key === 'Enter' || e.key === ' ')){ e.preventDefault(); foldAddField(tt); } });
// dois por linha; com um número ímpar à vista (sem a IA, sem o Falar, sem o Histórico), o último ocupa a linha
export function tidiesTiles(){
  var ts = [].filter.call(document.querySelectorAll('.read-tiles > .read-tile'), function(x){ x.style.gridColumn = ''; return !x.hidden && getComputedStyle(x).display !== 'none'; });
  if (ts.length % 2) ts[ts.length - 1].style.gridColumn = '1 / -1';
}
function openRepeatDialog(){
  var before = state.reposicao.map(function(r){ return r.id; });
  openRepeat(null);
  return function(){ return state.reposicao.filter(function(r){ return before.indexOf(r.id) < 0; }).map(function(r){ return r.nome; }); };
}
var NEW_OPENS = {item:openItemDialog, reposicao:openRepeatDialog};
function notifiesNew(o){ if (window.parent !== window) window.parent.postMessage(o, location.origin); }
/* nessa janela, o que limpa ou fecha espera gravar (aoGravar). Sem gravar, ela fica com o que a pessoa escreveu e com o aviso, como nos
   outros apps; fechada no meio, vai o erro 'salvar', e o CorrerIA avisa */
export function onWrite(fn){ if (NEW) NEW.aoGravar = fn; else fn(); }
if (NEW) ['click', 'submit'].forEach(function(ev){  // gravando, o segundo toque não vale; o X, sim
  $('window-body').addEventListener(ev, function(e){ if (RECORDING){ e.stopPropagation(); e.preventDefault(); } }, true);
});
function newEnd(ev, names, error){
  if (NEW.fim) return;
  NEW.fim = true;
  var o = {novo:ev, tipo:NEW.tipo};
  if (error) o.erro = error;
  if (names) o.nome = names.length === 1 ? names[0] : names.length + ' itens';
  notifiesNew(o);
  closeDialog();
}
export function opensNew(){
  if (!NEW_OPENS.hasOwnProperty(NEW.tipo)){ NEW.fim = true; notifiesNew({novo:'fechou', tipo:NEW.tipo, erro:'tipo'}); return; }
  NEW.novos = NEW_OPENS[NEW.tipo]();
  var after = DLG.aoFechar;
  // fechou sem nada novo: o X, o Cancelar, o Descartar, o Esc; com algo ainda gravando, quem avisa é o newSaved,
  // e em 3 s sem resposta vai o erro: a janela em branco não fica por cima do CorrerIA
  DLG.aoFechar = function(){
    after();
    if (!unseenNew().length) newEnd('fechou');
    else setTimeout(function(){ newEnd('fechou', null, 'salvar'); }, 3000);
  };
  notifiesNew({novo:'pronto', tipo:NEW.tipo});
}
// depois de cada gravação (o salvar): o que entrou desde que a janela abriu foi salvo; sem gravar, nada entrou. O que entrou e ainda não
// foi avisado (o Adicionar e abrir outro avisa o adicionado e deixa a janela aberta)
function unseenNew(){
  var v = NEW.vistos || (NEW.vistos = {});
  return NEW.novos().filter(function(x){ return !v[x]; });
}
export function newSaved(ok){
  var other = OTHER_NOTICE; setOTHERNOTICE(false);
  if (!NEW || !NEW.novos || NEW.fim) return;
  var written = NEW.aoGravar; NEW.aoGravar = null;
  if (!ok){
    setState(backup(BASE)); $('addMsg').textContent = ''; everything();
    if (!DLG) newEnd('fechou', null, 'salvar');
    return;
  }
  if (written) written();
  var n = unseenNew();
  if (n.length && other && DLG){
    n.forEach(function(x){ NEW.vistos[x] = true; });
    notifiesNew({novo:'adicionado', tipo:NEW.tipo, nome:n.length === 1 ? n[0] : n.length + ' itens'});
    return;
  }
  if (n.length) newEnd('salvo', n);
  else if (!DLG) newEnd('fechou');
}
window.addEventListener('message', function(e){
  if (!NEW || e.source !== window.parent || e.origin !== location.origin || !e.data || e.data.novo !== 'fechar') return;
  if (leaveOpen()){ $('leave-window').hidden = true; DLG.foto = null; closeDialog(); }
  else if (DLG) asksClose();
  else if (NEW.novos) newEnd('fechou', null, 'salvar');  // fechada, e a gravação sem resposta
});
