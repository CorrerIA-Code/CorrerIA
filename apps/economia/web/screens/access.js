/* Quem pode mexer nas Configurações. */
import { errorMsg, read, noHA, toast } from "../api/server.js";
import { bIc } from "../components/title-icons.js";
import { $ } from "../core/boot.js";
import { MODE } from "../core/state.js";
import { manages } from "../shared/home-assistant.js";
import * as icons from "../shared/icon-set.js";
import { attrs, draw, desenhoSvg, html } from "../shared/lit.js";
import { IC_PERSON, ICON_USERS_BUTTON } from "./fuel.js";
import { toastDoes } from "./list.js";

document.addEventListener('click', function(e){
  if (!e.target.closest || !e.target.closest('#option-shortcut-copy')) return;
  var inp = document.getElementById('option-shortcut-c');
  var failed = function(){ inp.focus(); inp.select(); toast('Toque e segure no texto para copiar'); };
  try {
    navigator.clipboard.writeText(inp.value).then(function(){ toast('Caminho copiado'); }, failed);
  } catch { failed(); }
});
// Os logins do Home Assistant que abrem o EconomIA. Só quem administra vê e muda, e entra sempre. O servidor confere cada pedido (o access_control.py)
var ACCESS = null, ACCESS_GOING = false;
function renderAccess(error){
  var A = ACCESS, sec = $('opAcesso');
  sec.hidden = MODE !== 'addon' || !manages() || !!(A && !A.administra);
  if (sec.hidden) return;
  if (!A){ draw(error ? html`<p class="sec-meta">${error}</p><div class="row-form"><button type="button" class="ghost big" data-acesso-de-novo>${bIc('refresh')}Tentar de novo</button></div>`
    : html`<p class="sec-meta">Procurando os logins da casa…</p>`, $('option-access-c')); return; }
  var bt = function(a, v, on, ic, name, stuck){ return html`<button type="button" class="pick" ${attrs({['data-' + a]:v})} aria-pressed="${on}" ?disabled=${stuck}>${ic}<span>${name}</span></button>`; };
  var cad = html`<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.LOCK)}</svg>`;
  draw(html`<div class="picks c2" role="group" aria-label="Quem abre este módulo">${bt('acesso-todos', '1', A.todos, ICON_USERS_BUTTON, 'Todos da casa')}${bt('acesso-todos', '', !A.todos, IC_PERSON, 'Só alguns')}</div>${
    A.todos ? '' : html`<div class="sub-op"><div class="sub-box"><div class="group"><h3 id="lbl-op-access">Quem pode abrir</h3><div class="picks" role="group" aria-labelledby="lbl-op-access">${
      A.logins.map(function(u){ return bt('acesso-quem', u.id, u.pode, u.admin ? cad : IC_PERSON, u.nome, u.admin); })}</div
      ><p class="sec-meta op-why">Quem administra sempre abre. Os outros veem só um aviso, sem nenhum dado.</p></div></div></div>`}`, $('option-access-c'));
}
export function loadsAccess(){
  renderAccess();
  if (ACCESS || ACCESS_GOING || $('opAcesso').hidden) return;
  ACCESS_GOING = true;
  fetch('api/acesso', {cache:'no-store'}).then(function(r){ return read(r, noHA()); }).then(function(j){ ACCESS = j; renderAccess(); }, function(e){ renderAccess(errorMsg(e)); })
    .then(function(){ ACCESS_GOING = false; });
}
var QUEUE = Promise.resolve(), TURN = 0, WAITING = 0, SAVED = null; // SAVED: o que o servidor confirmou por último
// A escolha aparece no toque, e o toque seguinte parte dela; os pedidos vão um de cada vez, na ordem (como no shared/web/parts/access.js)
function changeAccess(body, msg, noUndo){
  var A = ACCESS, before = {todos:A.todos, quem:A.logins.filter(function(u){ return u.pode && !u.admin; }).map(function(u){ return u.id; })};
  var d = Object.assign({}, before, body), mine = ++TURN;
  if (!WAITING++) SAVED = A;
  ACCESS = Object.assign({}, A, {todos:d.todos, logins:A.logins.map(function(u){ return Object.assign({}, u, {pode:u.admin || d.quem.includes(u.id)}); })});
  renderAccess();
  var arrived = function(j){ if (j) SAVED = j; WAITING--; if (mine === TURN){ ACCESS = SAVED; renderAccess(); } };
  QUEUE = QUEUE.then(function(){ return fetch('api/acesso', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)}); }).then(function(r){ return read(r, noHA()); })
    .then(function(j){ arrived(j); if (noUndo) toast(msg); else toastDoes(msg, 'Desfazer', function(){ changeAccess(before, 'Desfeito', true); }); }, function(e){ arrived(null); toast(errorMsg(e)); });
}
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('#option-access-c button');
  if (!b) return;
  if (b.dataset.acessoDeNovo != null){ loadsAccess(); return; }
  if (b.dataset.acessoTodos != null){ var t = !!b.dataset.acessoTodos; if (t !== ACCESS.todos) changeAccess({todos:t}, t ? 'Todos da casa abrem o EconomIA' : 'Só quem você escolher abre o EconomIA'); return; }
  var u = ACCESS.logins.filter(function(x){ return x.id === b.dataset.acessoQuem; })[0];
  if (u) changeAccess({quem:ACCESS.logins.filter(function(x){ return !x.admin && (x === u ? !x.pode : x.pode); }).map(function(x){ return x.id; })}, u.pode ? u.nome + ' não abre mais o EconomIA' : u.nome + ' abre o EconomIA');
});
