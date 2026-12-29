/* As sugestões embaixo de um campo. */
import { $, arr } from "../core/boot.js";
import { MODO, estado } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { HIST_ABERTO, ordemHist } from "../screens/history.js";
import { ICO_MAIS, MAX_FOTOS } from "../screens/list-photo.js";
import { listaAtual, naListaAtual } from "../screens/lists.js";
import { desenhar, html, pedacos } from "../shared/lit.js";

// ===== Sugestões no visual do app, no lugar da lista do celular (<datalist>, que no Android abre fora do padrão): o campo
// com data-sug="<nome>" mostra logo abaixo até 6 sugestões de SUG_FONTES[nome]() que combinam com o que foi digitado
// (sem acento). Tocar numa preenche o campo (com os eventos input e change de sempre); sair do campo ou escolher fecha.
export var SUG_FONTES = {}, SUG = null;
// Cada palavra digitada é o começo de uma palavra da sugestão, na mesma ordem ("sabao omo" em "sabao em po omo")
function emOrdem(k, q){
  var kw = k.split(' '), qw = q.split(' '), j = 0;
  for (var i = 0; i < qw.length; i++){
    while (j < kw.length && kw[j].indexOf(qw[i]) !== 0) j++;
    if (j >= kw.length) return false;
    j++;
  }
  return true;
}
export function sugFechar(){ if (SUG){ if (SUG.box.parentNode) SUG.box.parentNode.removeChild(SUG.box); SUG = null; } }
function sugMostrar(inp){
  var fonte = SUG_FONTES[inp.dataset.sug], q = norm(inp.value), vistos = {};
  var ops = (fonte ? fonte(inp) : []).filter(function(v){
    var k = norm(v);
    if (!k || vistos[k] || k === q || (q && !emOrdem(k, q))) return false;
    vistos[k] = true; return true;
  }).slice(0, 6);
  if (!ops.length){ sugFechar(); return; }
  if (!SUG || SUG.inp !== inp || !SUG.box.parentNode){
    sugFechar();
    var box = document.createElement('div'), lab = inp.closest('label, .row-form') || inp;
    box.className = 'sug-box'; box.setAttribute('role', 'listbox'); box.setAttribute('aria-label', 'Sugestões');
    lab.parentNode.insertBefore(box, lab.nextSibling);  // embaixo do campo (ou do rótulo dele, ou da linha com os botões)
    SUG = {inp:inp, box:box};
  }
  desenhar(pedacos(ops.map(function(v){ return html`<button type="button" class="sug-op" role="option" data-sugv="${v}">${v}</button>`; })), SUG.box);
  // a lista aparece inteira, acima da barra de baixo e do teclado: rola só o que falta, sem tirar o campo da tela
  var r = SUG.box.getBoundingClientRect(), bar = document.querySelector('.tabbar'), fim = bar && bar.getClientRects().length ? bar.getBoundingClientRect().top : innerHeight;  // a barra é fixa (sem offsetParent)
  var jc = inp.closest('.jn-corpo');  // Na janela (o Novo item), rola o corpo dela
  if (jc) fim = Math.min(jc.getBoundingClientRect().bottom, window.visualViewport ? visualViewport.height : innerHeight);
  var falta = Math.min(r.bottom + 8 - fim, inp.getBoundingClientRect().top - (jc ? jc.getBoundingClientRect().top : 0) - 12);
  if (falta > 0) (jc || window).scrollBy(0, falta);
}
function ehSug(e){ return e.target && e.target.matches && e.target.matches('input[data-sug]'); }
// O cursor que a janela já traz (o accessibility.js) não abre a lista por cima dela: ela espera a pessoa escrever ou tocar no campo
document.addEventListener('focusin', function(e){ if (ehSug(e) && !(window.accessibility && window.accessibility.placing)) sugMostrar(e.target); });
document.addEventListener('click', function(e){ if (!SUG && ehSug(e)) sugMostrar(e.target); });
document.addEventListener('input', function(e){ if (ehSug(e)) sugMostrar(e.target); });
document.addEventListener('focusout', function(e){ if (SUG && e.target === SUG.inp) setTimeout(function(){ if (SUG && document.activeElement !== SUG.inp) sugFechar(); }, 150); });
document.addEventListener('keydown', function(e){ if (SUG && e.key === 'Escape' && e.target === SUG.inp) sugFechar(); });
// tocar na sugestão não tira o foco do campo; a escolha entra no clique (a lista some só depois, sem o toque cair no que estava embaixo)
document.addEventListener('pointerdown', function(e){ if (e.target.closest && e.target.closest('.sug-op')) e.preventDefault(); }, true);
document.addEventListener('mousedown', function(e){ if (e.target.closest && e.target.closest('.sug-op')) e.preventDefault(); }, true);
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('.sug-op'); if (!b || !SUG) return;
  var inp = SUG.inp;
  inp.value = b.dataset.sugv;
  sugFechar();
  inp.dispatchEvent(new Event('input', {bubbles:true}));
  inp.dispatchEvent(new Event('change', {bubbles:true}));
  sugFechar();
});

// ===== Encarte ou print de preços: a IA lê e os preços entram nas ofertas e na lista
export var encSel = [], encT = null;
export function setEncT(v) { return (encT = v); }
export function setEncSel(v) { return (encSel = v); }
export function pintaEnc(){
  $('encBox').hidden = !encSel.length;
  desenhar(pedacos([encSel.map(function(u, i){ return html`<div class="foto-th"><img src="${u}" alt="Foto ${i + 1}" width="96" height="96" decoding="async"><button type="button" class="foto-rm" data-i="${i}" aria-label="Tirar a foto ${i + 1}">×</button></div>`; }), encSel.length && encSel.length < MAX_FOTOS ? html`<label class="foto-add" for="encArq">${ICO_MAIS}Mais fotos</label>` : '']), $('encPrev'));
}
// as sugestões do nome do item, a partir de 2 letras: primeiro o que já esteve na lista (do que mais compra para o que
// menos compra), depois os nomes genéricos dos produtos vistos nas lojas (sem marca e sem tamanho: "arroz" → Arroz
// integral, Arroz parboilizado…), que o servidor tira do vocabulário aprendido. Guardados por texto digitado: enquanto a
// resposta não vem, valem os do começo do texto (o filtro de sempre tira os que não combinam mais).
var SUG_NOMES = {}, SUG_NOMES_N = [], SUG_T = null;
SUG_FONTES.itens = function(inp){
  var q = norm(inp.value), noLista = {};
  if (q.length < 2) return [];
  estado.lista.filter(naListaAtual).forEach(function(i){ noLista[norm(i.produto)] = true; });
  var deTodas = listaAtual() ? estado.lista.filter(function(i){ return !naListaAtual(i); }).map(function(i){ return i.produto; }) : [];
  var meus = deTodas.concat(HIST_ABERTO ? [] : ordemHist().map(function(x){ return x.produto; }));  // com o Histórico aberto, ele já mostra os da pessoa
  var k = q; while (k && !SUG_NOMES[k]) k = k.slice(0, -1);
  return meus.concat(k ? SUG_NOMES[k] : []).filter(function(v){ return !noLista[norm(v)]; });
};
function buscaSugNomes(inp){
  var q = norm(inp.value);
  if (MODO !== 'addon' || q.length < 2 || SUG_NOMES[q]) return;
  clearTimeout(SUG_T);
  SUG_T = setTimeout(function(){
    fetch('api/sugestoes?q=' + encodeURIComponent(inp.value.trim()), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      SUG_NOMES[q] = arr(j && j.nomes); SUG_NOMES_N.push(q);
      if (SUG_NOMES_N.length > 60) delete SUG_NOMES[SUG_NOMES_N.shift()];
      if (document.activeElement === inp && norm(inp.value) === q) sugMostrar(inp);
    }).catch(function(){});
  }, 180);
}
// só o que a pessoa digita (a sugestão escolhida também avisa o input, mas não abre outras)
$('novoItem').addEventListener('input', function(e){ if (e.isTrusted) buscaSugNomes(this); });
