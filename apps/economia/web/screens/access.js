/* Quem pode mexer nas Configurações. */
import { erroMsg, lida, semHA, toast } from "../api/server.js";
import { bIc } from "../components/title-icons.js";
import { $ } from "../core/boot.js";
import { MODO } from "../core/state.js";
import { administra } from "../shared/home-assistant.js";
import { attrs, desenhar, html } from "../shared/lit.js";
import { IC_PESSOA, ICON_USERS_BUTTON } from "./fuel.js";
import { toastFaz } from "./list.js";

document.addEventListener('click', function(e){
  if (!e.target.closest || !e.target.closest('#opAtalhoCopiar')) return;
  var inp = document.getElementById('opAtalhoC');
  var falhou = function(){ inp.focus(); inp.select(); toast('Toque e segure no texto para copiar'); };
  try {
    navigator.clipboard.writeText(inp.value).then(function(){ toast('Caminho copiado'); }, falhou);
  } catch { falhou(); }
});
// Os logins do Home Assistant que abrem o EconomIA. Só quem administra vê e muda, e entra sempre. O servidor confere cada pedido (o access_control.py)
var ACESSO = null, ACESSO_INDO = false;
function pintaAcesso(erro){
  var A = ACESSO, sec = $('opAcesso');
  sec.hidden = MODO !== 'addon' || !administra() || !!(A && !A.administra);
  if (sec.hidden) return;
  if (!A){ desenhar(erro ? html`<p class="sec-meta">${erro}</p><div class="row-form"><button type="button" class="ghost big" data-acesso-de-novo>${bIc('refresh')}Tentar de novo</button></div>`
    : html`<p class="sec-meta">Procurando os logins da casa…</p>`, $('opAcessoC')); return; }
  var bt = function(a, v, on, ic, nome, travado){ return html`<button type="button" class="pick" ${attrs({['data-' + a]:v})} aria-pressed="${on}" ?disabled=${travado}>${ic}<span>${nome}</span></button>`; };
  var cad = html`<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true"><rect width="18" height="11" x="3" y="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>`;
  desenhar(html`<div class="picks c2" role="group" aria-label="Quem abre este módulo">${bt('acesso-todos', '1', A.todos, ICON_USERS_BUTTON, 'Todos da casa')}${bt('acesso-todos', '', !A.todos, IC_PESSOA, 'Só alguns')}</div>${
    A.todos ? '' : html`<div class="sub-op"><div class="sub-box"><div class="group"><h3 id="lbl-opAcesso">Quem pode abrir</h3><div class="picks" role="group" aria-labelledby="lbl-opAcesso">${
      A.logins.map(function(u){ return bt('acesso-quem', u.id, u.pode, u.admin ? cad : IC_PESSOA, u.nome, u.admin); })}</div
      ><p class="sec-meta op-porque">Quem administra sempre abre. Os outros veem só um aviso, sem nenhum dado.</p></div></div></div>`}`, $('opAcessoC'));
}
export function carregaAcesso(){
  pintaAcesso();
  if (ACESSO || ACESSO_INDO || $('opAcesso').hidden) return;
  ACESSO_INDO = true;
  fetch('api/acesso', {cache:'no-store'}).then(function(r){ return lida(r, semHA()); }).then(function(j){ ACESSO = j; pintaAcesso(); }, function(e){ pintaAcesso(erroMsg(e)); })
    .then(function(){ ACESSO_INDO = false; });
}
function mudaAcesso(corpo, msg){
  var volta = {todos:ACESSO.todos, quem:ACESSO.logins.filter(function(u){ return u.pode && !u.admin; }).map(function(u){ return u.id; })};
  var vai = function(c, m, desfaz){
    fetch('api/acesso', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(c)}).then(function(r){ return lida(r, semHA()); })
      .then(function(j){ ACESSO = j; pintaAcesso(); if (desfaz) toastFaz(m, 'Desfazer', desfaz); else toast(m); }, function(e){ toast(erroMsg(e)); });
  };
  vai(corpo, msg, function(){ vai(volta, 'Desfeito'); });
}
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('#opAcessoC button');
  if (!b) return;
  if (b.dataset.acessoDeNovo != null){ carregaAcesso(); return; }
  if (b.dataset.acessoTodos != null){ var t = !!b.dataset.acessoTodos; if (t !== ACESSO.todos) mudaAcesso({todos:t}, t ? 'Todos da casa abrem o EconomIA' : 'Só quem você escolher abre o EconomIA'); return; }
  var u = ACESSO.logins.filter(function(x){ return x.id === b.dataset.acessoQuem; })[0];
  if (u) mudaAcesso({quem:ACESSO.logins.filter(function(x){ return !x.admin && (x === u ? !x.pode : x.pode); }).map(function(x){ return x.id; })}, u.pode ? u.nome + ' não abre mais o EconomIA' : u.nome + ' abre o EconomIA');
});
