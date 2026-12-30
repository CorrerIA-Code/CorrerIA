/* As sugestões embaixo de um campo. */
import { $, arr } from "../core/boot.js";
import { MODE, state } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { HIST_OPEN, historyOrder } from "../screens/history.js";
import { ICO_MORE, MAX_PHOTO_COUNT } from "../screens/list-photo.js";
import { currentList, inCurrentList } from "../screens/lists.js";
import { draw, html, chunks } from "../shared/lit.js";

// ===== Sugestões no visual do app, no lugar da lista do celular (<datalist>, que no Android abre fora do padrão): o campo
// com data-sug="<nome>" mostra logo abaixo até 6 sugestões de SUG_SOURCES[nome]() que combinam com o que foi digitado
// (sem acento). Tocar numa preenche o campo (com os eventos input e change de sempre); sair do campo ou escolher fecha.
export var SUG_SOURCES = {}, SUG = null;
// Cada palavra digitada é o começo de uma palavra da sugestão, na mesma ordem ("sabao omo" em "sabao em po omo")
function inOrder(k, q){
  var kw = k.split(' '), qw = q.split(' '), j = 0;
  for (var i = 0; i < qw.length; i++){
    while (j < kw.length && kw[j].indexOf(qw[i]) !== 0) j++;
    if (j >= kw.length) return false;
    j++;
  }
  return true;
}
export function sugClosing(){ if (SUG){ if (SUG.box.parentNode) SUG.box.parentNode.removeChild(SUG.box); SUG = null; } }
function sugShowList(inp){
  var source = SUG_SOURCES[inp.dataset.sug], q = norm(inp.value), seenItems = {};
  var ops = (source ? source(inp) : []).filter(function(v){
    var k = norm(v);
    if (!k || seenItems[k] || k === q || (q && !inOrder(k, q))) return false;
    seenItems[k] = true; return true;
  }).slice(0, 6);
  if (!ops.length){ sugClosing(); return; }
  if (!SUG || SUG.inp !== inp || !SUG.box.parentNode){
    sugClosing();
    var box = document.createElement('div'), lab = inp.closest('label, .row-form') || inp;
    box.className = 'sug-box'; box.setAttribute('role', 'listbox'); box.setAttribute('aria-label', 'Sugestões');
    lab.parentNode.insertBefore(box, lab.nextSibling);  // embaixo do campo (ou do rótulo dele, ou da linha com os botões)
    SUG = {inp:inp, box:box};
  }
  draw(chunks(ops.map(function(v){ return html`<button type="button" class="sug-op" role="option" data-sugv="${v}">${v}</button>`; })), SUG.box);
  // a lista aparece inteira, acima da barra de baixo e do teclado: rola só o que falta, sem tirar o campo da tela
  var r = SUG.box.getBoundingClientRect(), bar = document.querySelector('.tabbar'), end = bar && bar.getClientRects().length ? bar.getBoundingClientRect().top : innerHeight;  // a barra é fixa (sem offsetParent)
  var jc = inp.closest('.window-body');  // Na janela (o Novo item), rola o corpo dela
  if (jc) end = Math.min(jc.getBoundingClientRect().bottom, window.visualViewport ? visualViewport.height : innerHeight);
  var missing = Math.min(r.bottom + 8 - end, inp.getBoundingClientRect().top - (jc ? jc.getBoundingClientRect().top : 0) - 12);
  if (missing > 0) (jc || window).scrollBy(0, missing);
}
function isSug(e){ return e.target && e.target.matches && e.target.matches('input[data-sug]'); }
// O cursor que a janela já traz (o accessibility.js) não abre a lista por cima dela: ela espera a pessoa escrever ou tocar no campo
document.addEventListener('focusin', function(e){ if (isSug(e) && !(window.accessibility && window.accessibility.placing)) sugShowList(e.target); });
document.addEventListener('click', function(e){ if (!SUG && isSug(e)) sugShowList(e.target); });
document.addEventListener('input', function(e){ if (isSug(e)) sugShowList(e.target); });
document.addEventListener('focusout', function(e){ if (SUG && e.target === SUG.inp) setTimeout(function(){ if (SUG && document.activeElement !== SUG.inp) sugClosing(); }, 150); });
document.addEventListener('keydown', function(e){ if (SUG && e.key === 'Escape' && e.target === SUG.inp) sugClosing(); });
// tocar na sugestão não tira o foco do campo; a escolha entra no clique (a lista some só depois, sem o toque cair no que estava embaixo)
document.addEventListener('pointerdown', function(e){ if (e.target.closest && e.target.closest('.sug-op')) e.preventDefault(); }, true);
document.addEventListener('mousedown', function(e){ if (e.target.closest && e.target.closest('.sug-op')) e.preventDefault(); }, true);
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('.sug-op'); if (!b || !SUG) return;
  var inp = SUG.inp;
  inp.value = b.dataset.sugv;
  sugClosing();
  inp.dispatchEvent(new Event('input', {bubbles:true}));
  inp.dispatchEvent(new Event('change', {bubbles:true}));
  sugClosing();
});

// ===== Encarte ou print de preços: a IA lê e os preços entram nas ofertas e na lista
export var encSel = [], encT = null;
export function setEncT(v) { return (encT = v); }
export function setEncSel(v) { return (encSel = v); }
export function renderEnc(){
  $('flyer-box').hidden = !encSel.length;
  draw(chunks([encSel.map(function(u, i){ return html`<div class="photo-th"><img src="${u}" alt="Foto ${i + 1}" width="96" height="96" decoding="async"><button type="button" class="photo-rm" data-i="${i}" aria-label="Tirar a foto ${i + 1}">×</button></div>`; }), encSel.length && encSel.length < MAX_PHOTO_COUNT ? html`<label class="photo-add" for="flyer-file">${ICO_MORE}Mais fotos</label>` : '']), $('flyer-prev'));
}
// as sugestões do nome do item, a partir de 2 letras: primeiro o que já esteve na lista (do que mais compra para o que
// menos compra), depois os nomes genéricos dos produtos vistos nas lojas (sem marca e sem tamanho: "arroz" → Arroz
// integral, Arroz parboilizado…), que o servidor tira do vocabulário aprendido. Guardados por texto digitado: enquanto a
// resposta não vem, valem os do começo do texto (o filtro de sempre tira os que não combinam mais).
var SUG_NAMES = {}, SUG_NAMES_N = [], SUG_T = null;
SUG_SOURCES.itens = function(inp){
  var q = norm(inp.value), onList = {};
  if (q.length < 2) return [];
  state.lista.filter(inCurrentList).forEach(function(i){ onList[norm(i.produto)] = true; });
  var ofAll = currentList() ? state.lista.filter(function(i){ return !inCurrentList(i); }).map(function(i){ return i.produto; }) : [];
  var mineList = ofAll.concat(HIST_OPEN ? [] : historyOrder().map(function(x){ return x.produto; }));  // com o Histórico aberto, ele já mostra os da pessoa
  var k = q; while (k && !SUG_NAMES[k]) k = k.slice(0, -1);
  return mineList.concat(k ? SUG_NAMES[k] : []).filter(function(v){ return !onList[norm(v)]; });
};
function searchNameSug(inp){
  var q = norm(inp.value);
  if (MODE !== 'addon' || q.length < 2 || SUG_NAMES[q]) return;
  clearTimeout(SUG_T);
  SUG_T = setTimeout(function(){
    fetch('api/sugestoes?q=' + encodeURIComponent(inp.value.trim()), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      SUG_NAMES[q] = arr(j && j.nomes); SUG_NAMES_N.push(q);
      if (SUG_NAMES_N.length > 60) delete SUG_NAMES[SUG_NAMES_N.shift()];
      if (document.activeElement === inp && norm(inp.value) === q) sugShowList(inp);
    }).catch(function(){});
  }, 180);
}
// só o que a pessoa digita (a sugestão escolhida também avisa o input, mas não abre outras)
$('new-item').addEventListener('input', function(e){ if (e.isTrusted) searchNameSug(this); });
