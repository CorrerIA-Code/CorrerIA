/* O que a última busca não conseguiu: quem não respondeu, o que continua valendo, um botão para buscar só essas e o X. */
import { sendJson, toast } from "../api/server.js";
import { followSearch } from "../api/search.js";
import { drawIcon } from "../components/icons.js";
import { joinWithAnd } from "../helpers/format.js";
import { arr, $ } from "../core/boot.js";
import * as icons from "../shared/icon-set.js";
import { draw, html, nothing } from "../shared/lit.js";

var CLOSED = '';  // a busca cujo aviso foi fechado: não volta até a próxima
function closeX(st){ return html`<button type="button" class="notice-x" data-close-search="${st.terminou_em || 'x'}" aria-label="Fechar o aviso">${drawIcon(icons.X)}</button>`; }
// «Pet shops e Online não responderam» / «Os preços de antes continuam. Farmácias e Mercados estão em dia.»
export function whoFailedTxt(st){
  var out = arr(st.falhou).map(function(c){ return c.nome; }), fine = arr(st.em_dia).map(function(c){ return c.nome; });
  var why = arr(st.falhou).map(function(c){ return c.motivo; }).filter(function(m, i, all){ return m && !/^A IA (recusou|não respondeu)/.test(m) && all.indexOf(m) === i; }).join(' ');
  return {title:joinWithAnd(out) + (out.length > 1 ? ' não responderam' : ' não respondeu'), text:(why ? why + ' ' : '') + 'Os preços de antes continuam.' + (fine.length ? ' ' + joinWithAnd(fine) + (fine.length > 1 ? ' estão' : ' está') + ' em dia.' : ''),
    button:out.length > 1 ? 'Buscar só essas ' + (out.length === 2 ? 'duas' : out.length) : 'Buscar só essa'};
}
export function showSearchNotice(st){
  var m = $('search-msg'), notices = arr(st.avisos), failed = arr(st.falhou).length, said = failed && whoFailedTxt(st);
  m.hidden = !(st.erro || failed || notices.length) || CLOSED === (st.terminou_em || 'x');
  if (m.hidden){ draw(nothing, m); return; }
  m.className = 'search-msg ' + (st.erro ? 'err' : 'ok');
  var list = notices.length > 1 || failed && notices.length ? html`<ul class="notice-list">${notices.map(function(a){ return html`<li>${a}</li>`; })}</ul>` : '';
  draw(html`<div class="search-notice">${drawIcon(icons.CIRCLE_ALERT, 'ra-ic')}<div><b>${st.erro || (said ? said.title : notices.length > 1 ? 'Avisos da busca' : notices[0])}</b>${said && !st.erro ? html`<p>${said.text}</p>` : ''}${st.erro ? '' : list}</div>${closeX(st)}${
    said && !st.erro ? html`<button type="button" class="ghost big" data-search-only="${arr(st.falhou).map(function(c){ return c.id; }).join(' ')}">${drawIcon(icons.ROTATE_CW, 'b-ic')}${said.button}</button>` : ''}</div>`, m);
}
$('search-msg').addEventListener('click', function(e){
  var x = e.target.closest('[data-close-search]'), only = e.target.closest('[data-search-only]');
  if (x){ CLOSED = x.dataset.closeSearch; this.hidden = true; draw(nothing, this); return; }
  if (!only) return;
  only.disabled = true;
  sendJson('api/buscar', {tipos:only.dataset.searchOnly.split(' ')}, 'Não consegui começar a busca. Tente de novo.')
    .then(function(j){ toast(j.fila ? 'Na fila: começa quando a busca de agora terminar.' : 'Buscando só o que faltou.'); followSearch(false); })
    .catch(function(err){ only.disabled = false; toast(err.message); });
});
