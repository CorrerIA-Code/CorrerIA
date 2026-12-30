/* O campo com os atalhos e o Outro (número e unidade). */
import { $ } from "../core/boot.js";
import { cap } from "../core/state.js";
import { choicesHtml } from "../screens/compare.js";
import { picks } from "../screens/settings-look.js";
import { draw, html } from "../shared/lit.js";
import { IC_PICK } from "./icons.js";
import { T_IC } from "./title-icons.js";

/* -----: os prazos prontos em botões e, no fim, o Outro, com o lápis. Marcado, ele abre embaixo o número e a unidade; o guardado que não é um dos
   prontos abre com o Outro marcado; fora da faixa (DUE_DATE_MAX), a tela diz qual é e nada muda. A escolha é o `#id` (as .picks) e o `#idOutro`, numa
   .deadline. c: prontos ([{id, n, un}]; n 0 é Nunca, ou o que disser o zero), ic() (o ícone dos números), un (as unidades do Outro), rot (o nome do número, para o leitor de tela), valor (o de agora, {n,
   un}), guarda(p) ({n, un, id: o do pronto}) e, com `ok` (o botão que confirma), o número só vale por ele. faixa(un): [o menor, o maior], quando não
   é de 1 ao DUE_DATE_MAX ----- */
export var RESTOCK_UNIT = {dia:['dia', 'dias'], semana:['semana', 'semanas'], mes:['mês', 'meses']};
// o km também, com uma casa decimal (a vírgula ou o ponto)
var UNIT_DUE_DATE = {dia:RESTOCK_UNIT.dia, semana:RESTOCK_UNIT.semana, mes:RESTOCK_UNIT.mes, km:['km', 'km'], pagina:['página', 'páginas'], loja:['loja', 'lojas'], pct:['%', '%']};
export var DUE_DATE_MAX = {dia:365, semana:104, mes:120, km:100, pagina:200, loja:200, pct:90}, DUE_DATES = {};
export function comma(n){ return String(n).replace('.', ','); }
export function dueDateTxt(n, unit){ return unit === 'mes' && n % 12 === 0 ? n / 12 + (n > 12 ? ' anos' : ' ano') : comma(n) + (unit === 'pct' ? '%' : ' ' + UNIT_DUE_DATE[unit][n > 1 ? 1 : 0]); }
export function presetDays(l){ return l.map(function(n){ return {id:String(n), n:n, un:'dia'}; }); }
export function enableDueDate(id, c){
  var o = $(id + '-other'), one = c.un.length < 2, km = c.un[0] === 'km';
  DUE_DATES[id] = c; c.unOutro = c.un[0];
  draw(html`<div class="restock-every${one ? ' single' : ''}"><input class="field num" id="${id}-n" type="text" inputmode="${km ? 'decimal' : 'numeric'}" maxlength="${km ? 5 : 3}" autocomplete="off" enterkeyhint="done" placeholder="Ex.: ${c.ex || 10}" aria-label="${c.rot}" aria-describedby="${id}-strip">${
    one ? html`<span>${UNIT_DUE_DATE[c.un[0]][1]}</span>` : html`<div class="seg choices" role="group" aria-label="Dias, semanas ou meses">${choicesHtml(c.un.map(function(k){ return [k, cap(RESTOCK_UNIT[k][1]), IC_PICK.cal]; }), c.unOutro)}</div>`}</div><p class="hint err" id="${id}-strip" aria-live="polite"></p>`, o);
  c.escolhe = function(n, unit){
    var v = c.valor(), had = document.activeElement === $(id + '-n');
    c.aberto = false;
    if (c.ok || n !== v.n || (n && unit !== v.un)) c.guarda(c.prontos.filter(function(p){ return p.n === n && (!n || p.un === unit); })[0] || {n:n, un:unit});
    renderDueDate(id);
    if (had && o.hidden){ var m = $(id).querySelector('[aria-pressed="true"]'); if (m) m.focus({preventScroll:true}); }
  };
  c.tenta = function(){
    var t = $(id + '-n').value.trim(), n = (km ? /^\d+([.,]\d)?$/ : /^\d+$/).test(t) ? Number(t.replace(',', '.')) : 0, f = c.faixa ? c.faixa(c.unOutro) : [1, DUE_DATE_MAX[c.unOutro]], bom = n >= f[0] && n <= f[1];
    $(id + '-strip').textContent = bom ? '' : 'De ' + f[0] + ' a ' + f[1] + (c.unOutro === 'pct' ? '%.' : ' ' + UNIT_DUE_DATE[c.unOutro][1] + '.');
    if (bom) c.escolhe(n, c.unOutro); else { c.aberto = true; $(id + '-n').setAttribute('aria-invalid', 'true'); }
    return bom;
  };
  $(id).addEventListener('click', function(e){
    var b = e.target.closest('.pick'); if (!b) return;
    if (b.dataset.v === 'outro'){ if (o.hidden){ c.aberto = true; renderDueDate(id); } $(id + '-n').focus({preventScroll:true}); return; }
    var p = c.prontos.filter(function(x){ return x.id === b.dataset.v; })[0];
    c.escolhe(p.n, p.un);
  });
  o.addEventListener('click', function(e){
    var b = e.target.closest('button[data-v]'); if (!b) return;
    c.unOutro = b.dataset.v; markDueDate(b.parentNode, c.unOutro);
    if (!c.ok && $(id + '-n').value.trim()) c.tenta();
  });
  $(id + '-n').addEventListener('input', function(){ this.removeAttribute('aria-invalid'); $(id + '-strip').textContent = ''; });
  $(id + '-n').addEventListener('change', function(){ if (!c.ok && !o.hidden) c.tenta(); });
  $(id + '-n').addEventListener('keydown', function(e){ if (e.key === 'Enter'){ e.preventDefault(); c.tenta(); } });
  if (c.ok) $(c.ok).addEventListener('click', c.tenta);
}
// só a marca muda: refazer os botões perdia o toque que tirou o foco do número (o change grava antes do clique)
function markDueDate(g, v){ Array.prototype.forEach.call(g ? g.children : [], function(b){ b.setAttribute('aria-pressed', String(b.dataset.v === v)); }); }
export function renderDueDate(id){
  var c = DUE_DATES[id], v = c.valor(), p = c.prontos.filter(function(x){ return x.n === v.n && (!x.n || x.un === v.un); })[0], N = $(id + '-n');
  var ab = !!c.aberto || (!p && v.n > 0);
  if (!$(id).children.length) picks(id, c.prontos.map(function(x){ return {id:x.id, nome:x.n ? dueDateTxt(x.n, x.un) : c.zero || 'Nunca', ic:!x.n ? (c.zero ? IC_PICK.lista : IC_PICK.nunca) : c.ic ? c.ic() : x.un === 'km' ? T_IC.pin : IC_PICK.cal}; }).concat({id:'outro', nome:'Outro', ic:T_IC.edit}), []);
  markDueDate($(id), ab ? 'outro' : p ? p.id : '');
  $(id + '-other').hidden = !ab;
  if (c.ok) $(c.ok).hidden = !ab;
  // o número que a pessoa está escrevendo fica; sem isso, o guardado
  if (!ab || (!c.aberto && document.activeElement !== N)){
    N.value = ab ? comma(v.n) : ''; N.removeAttribute('aria-invalid'); $(id + '-strip').textContent = '';
    c.unOutro = ab ? v.un : c.un[0];
  }
  markDueDate($(id + '-other').querySelector('.choices'), c.unOutro);
}
// quem abriu o Outro e saiu da tela sem escrever o número acha a escolha de antes
export function closeDueDates(){ Object.keys(DUE_DATES).forEach(function(id){ if (DUE_DATES[id].aberto){ DUE_DATES[id].aberto = false; renderDueDate(id); } }); }
export function daysEach(v){ v = Math.round(Number(v)); return v >= 1 && v <= DUE_DATE_MAX.dia ? v : 0; }  // O EVERY_LIMIT do servidor (dias; 0: Nunca)
