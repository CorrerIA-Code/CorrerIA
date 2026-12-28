/* O campo com os atalhos e o Outro (número e unidade). */
import { $ } from "../core/boot.js";
import { cap } from "../core/state.js";
import { escolhasHtml } from "../screens/compare.js";
import { picks } from "../screens/settings-look.js";
import { IC_PICK } from "./icons.js";
import { T_IC } from "./title-icons.js";

/* -----: os prazos prontos em botões e, no fim, o Outro, com o lápis. Marcado, ele abre embaixo o número e a unidade; o guardado que não é um dos
   prontos abre com o Outro marcado; fora da faixa (PRAZO_MAX), a tela diz qual é e nada muda. A escolha é o `#id` (as .picks) e o `#idOutro`, numa
   .prazo. c: prontos ([{id, n, un}]; n 0 é Nunca), un (as unidades do Outro), rot (o nome do número, para o leitor de tela), valor (o de agora, {n,
   un}), guarda(p) ({n, un, id: o do pronto}) e, com `ok` (o botão que confirma), o número só vale por ele. faixa(un): [o menor, o maior], quando não
   é de 1 ao PRAZO_MAX ----- */
export var REP_UN = {dia:['dia', 'dias'], semana:['semana', 'semanas'], mes:['mês', 'meses']};
// 1.151.0 (a distância das lojas em botões, com o Outro): o km também, com uma casa decimal (a vírgula ou o ponto)
var UN_PRAZO = {dia:REP_UN.dia, semana:REP_UN.semana, mes:REP_UN.mes, km:['km', 'km']};
export var PRAZO_MAX = {dia:365, semana:104, mes:120, km:30}, PRAZOS = {};
export function virgula(n){ return String(n).replace('.', ','); }
export function prazoTxt(n, un){ return un === 'mes' && n % 12 === 0 ? n / 12 + (n > 12 ? ' anos' : ' ano') : virgula(n) + ' ' + UN_PRAZO[un][n > 1 ? 1 : 0]; }
export function prontosDias(l){ return l.map(function(n){ return {id:String(n), n:n, un:'dia'}; }); }
export function ligaPrazo(id, c){
  var o = $(id + 'Outro'), um = c.un.length < 2, km = c.un[0] === 'km';
  PRAZOS[id] = c; c.unOutro = c.un[0];
  o.innerHTML = '<div class="rep-cada' + (um ? ' uma' : '') + '"><input class="field num" id="' + id + 'N" type="text" inputmode="' + (km ? 'decimal" maxlength="4' : 'numeric" maxlength="3') + '" autocomplete="off" enterkeyhint="done" placeholder="Ex.: ' + (c.ex || 10) + '" aria-label="' + c.rot + '" aria-describedby="' + id + 'Faixa">'
    + (um ? '<span>' + UN_PRAZO[c.un[0]][1] + '</span>' : '<div class="seg escolhas" role="group" aria-label="Dias, semanas ou meses">' + escolhasHtml(c.un.map(function(k){ return [k, cap(REP_UN[k][1]), IC_PICK.cal]; }), c.unOutro) + '</div>') + '</div><p class="hint err" id="' + id + 'Faixa" aria-live="polite"></p>';
  c.escolhe = function(n, un){
    var v = c.valor(), tinha = document.activeElement === $(id + 'N');
    c.aberto = false;
    if (c.ok || n !== v.n || (n && un !== v.un)) c.guarda(c.prontos.filter(function(p){ return p.n === n && (!n || p.un === un); })[0] || {n:n, un:un});
    pintaPrazo(id);
    if (tinha && o.hidden){ var m = $(id).querySelector('[aria-pressed="true"]'); if (m) m.focus({preventScroll:true}); }
  };
  c.tenta = function(){
    var t = $(id + 'N').value.trim(), n = (km ? /^\d+([.,]\d)?$/ : /^\d+$/).test(t) ? Number(t.replace(',', '.')) : 0, f = c.faixa ? c.faixa(c.unOutro) : [1, PRAZO_MAX[c.unOutro]], bom = n >= f[0] && n <= f[1];
    $(id + 'Faixa').textContent = bom ? '' : 'De ' + f[0] + ' a ' + f[1] + ' ' + UN_PRAZO[c.unOutro][1] + '.';
    if (bom) c.escolhe(n, c.unOutro); else { c.aberto = true; $(id + 'N').setAttribute('aria-invalid', 'true'); }
    return bom;
  };
  $(id).addEventListener('click', function(e){
    var b = e.target.closest('.pick'); if (!b) return;
    if (b.dataset.v === 'outro'){ if (o.hidden){ c.aberto = true; pintaPrazo(id); } $(id + 'N').focus({preventScroll:true}); return; }
    var p = c.prontos.filter(function(x){ return x.id === b.dataset.v; })[0];
    c.escolhe(p.n, p.un);
  });
  o.addEventListener('click', function(e){
    var b = e.target.closest('button[data-v]'); if (!b) return;
    c.unOutro = b.dataset.v; marcaPrazo(b.parentNode, c.unOutro);
    if (!c.ok && $(id + 'N').value.trim()) c.tenta();
  });
  $(id + 'N').addEventListener('input', function(){ this.removeAttribute('aria-invalid'); $(id + 'Faixa').textContent = ''; });
  $(id + 'N').addEventListener('change', function(){ if (!c.ok && !o.hidden) c.tenta(); });
  $(id + 'N').addEventListener('keydown', function(e){ if (e.key === 'Enter'){ e.preventDefault(); c.tenta(); } });
  if (c.ok) $(c.ok).addEventListener('click', c.tenta);
}
// só a marca muda: refazer os botões perdia o toque que tirou o foco do número (o change grava antes do clique)
function marcaPrazo(g, v){ Array.prototype.forEach.call(g ? g.children : [], function(b){ b.setAttribute('aria-pressed', String(b.dataset.v === v)); }); }
export function pintaPrazo(id){
  var c = PRAZOS[id], v = c.valor(), p = c.prontos.filter(function(x){ return x.n === v.n && (!x.n || x.un === v.un); })[0], N = $(id + 'N');
  var ab = !!c.aberto || (!p && v.n > 0);
  if (!$(id).firstChild) picks(id, c.prontos.map(function(x){ return {id:x.id, nome:x.n ? prazoTxt(x.n, x.un) : 'Nunca', ic:!x.n ? IC_PICK.nunca : x.un === 'km' ? T_IC.pin : IC_PICK.cal}; }).concat({id:'outro', nome:'Outro', ic:T_IC.edit}), []);
  marcaPrazo($(id), ab ? 'outro' : p ? p.id : '');
  $(id + 'Outro').hidden = !ab;
  if (c.ok) $(c.ok).hidden = !ab;
  // o número que a pessoa está escrevendo fica; sem isso, o guardado
  if (!ab || (!c.aberto && document.activeElement !== N)){
    N.value = ab ? virgula(v.n) : ''; N.removeAttribute('aria-invalid'); $(id + 'Faixa').textContent = '';
    c.unOutro = ab ? v.un : c.un[0];
  }
  marcaPrazo($(id + 'Outro').querySelector('.escolhas'), c.unOutro);
}
// quem abriu o Outro e saiu da tela sem escrever o número acha a escolha de antes
export function fechaPrazos(){ Object.keys(PRAZOS).forEach(function(id){ if (PRAZOS[id].aberto){ PRAZOS[id].aberto = false; pintaPrazo(id); } }); }
export function diasCada(v){ v = Math.round(Number(v)); return v >= 1 && v <= PRAZO_MAX.dia ? v : 0; }  // O CADA_MAX do servidor (dias; 0: Nunca)
