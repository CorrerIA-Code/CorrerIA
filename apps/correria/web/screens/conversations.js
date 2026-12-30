/* A lista das conversas. */
import { api, askFor } from "../api/server.js";
import { ic } from "../components/icons.js";
import { listSide } from "../components/nav.js";
import { WAS_MISSING, cardAgain, newB, came } from "../components/news-badge.js";
import { applySearches, searchTxt, searchField, nothingFound } from "../components/search.js";
import { render } from "../core/render.js";
import { S, lateral, setLoadingList } from "../core/state.js";
import { draw, html, keyedRow, keyedRows, nothing, renderInto } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { searchHome } from "./find-things.js";
import { inList, moreButton, showList, watchEnds } from "./chat-pages.js";
import { screenTop } from "./more.js";
import { noAccent } from "./rounds.js";
import { confirms } from "./settings-data.js";

/* ---------- Conversas: a lista das conversas com a IA, como nos chats de sempre (a mais recente primeiro) */
export function when(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return '';
  const today = new Date(), yesterday = new Date(Date.now() - 864e5), hm = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  const day = x => x.toDateString();
  return day(d) === day(today) ? `hoje às ${hm}` : day(d) === day(yesterday) ? `ontem às ${hm}` : d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' }) + ` às ${hm}`;
}
export const howManyTalks = () => (n => n === 1 ? 'a conversa' : `as ${n} conversas`)(Math.max(S.ch.total || 0, S.ch.lista.length));
function conversationList() {
  // Com algo escrito, as que o servidor achou no nome ou nas mensagens, com o trecho da mensagem
  const q = noAccent(searchTxt('conv')), found = q && S.convAchadas && S.convAchadas.q === q ? S.convAchadas.lista : null;
  if (q) {
    if (!found) return html`<p class="empty-text">Procurando…</p>`;
    if (!found.length) return html`<div class="bq-empty">${nothingFound('conv')}</div>`;
  }
  const L = found || S.ch.lista;
  return L === undefined ? html`<p class="empty-text">Carregando…</p>` : !L.length && WAS_MISSING.conversas ? cardAgain('conversas') : !L.length ? html`<p class="empty-text">Nenhuma conversa.</p>`
    : html`<ul class="conv-list" data-results>${keyedRows(L.map(x => keyedRow(x.id, html`<li class="conv${x.aberta ? ' is-open' : ''}"><button class="conv-open" data-a="conv-abrir" data-v="${x.id}" aria-current=${x.aberta ? 'true' : nothing}>
          <b><i>${x.titulo}</i>${newB(x.id)}</b>${x.trecho ? html`<i class="conv-excerpt">${x.trecho}</i>` : ''}<span>${when(x.atualizada)} · ${x.mensagens} ${x.mensagens === 1 ? 'mensagem' : 'mensagens'}${x.aberta ? ' · aberta' : ''}</span></button>
          <button class="bt-icon small risk" data-a="conv-apagar" data-v="${x.id}" tabindex="-1" aria-label="Apagar ${x.titulo}" title="Apagar">${ic('trash', 'ic-s')}</button></li>`)))}</ul>
        ${(m => m ? html`<div class="data-actions conv-all">${m}</div>` : '')(moreButton(!!found))}${found ? '' : S.confirma === 'conv-todas' ? confirms('conv-apagar-todas', `Apagar ${howManyTalks()}?`, 'trash', 'Apagar todas')
        : html`<div class="data-actions conv-all"><button class="btn risk" data-a="dados-pedir" data-v="conv-todas">${ic('trash', 'ic-s')}Apagar todas</button></div>`}`;
}
// O Procurar das conversas fica à vista com qualquer número delas, aqui e na barra lateral
export function conversationsScreen() {
  const L = S.ch.lista, q = noAccent(searchTxt('conv'));
  if (q && !(S.convAchadas && S.convAchadas.q === q)) setTimeout(searchConversations, 0);  // voltou à tela com algo escrito
  return html`${screenTop('Conversas', 'Conversa')}<div class="conv-page">
      ${L && !lateral() ? searchField('conv', 'Procurar nas conversas') : ''}<div id="conv-body" ${renderInto(conversationList())}></div></div>`;
}
// Só a lista é desenhada de novo (o campo da busca fica, com o teclado aberto)
export function renderConversations() {
  const c = document.getElementById('conv-body');
  if (c) draw(conversationList(), c);
  const l = document.getElementById('side-body');  // A lista da barra lateral também
  if (l && lateral()) draw(listSide(!S.tela || S.tela === 'conversas'), l);
  watchEnds();
}
let convTimer = 0;
function searchConversations() {
  clearTimeout(convTimer);
  const q = noAccent(searchTxt('conv'));
  if (!q) { S.convAchadas = null; renderConversations(); return; }
  convTimer = setTimeout(() => {
    searchAgain(0).catch(err => toast(err.message));
  }, 250);
  renderConversations();
}
export async function searchAgain(howMany) {
  const q = noAccent(searchTxt('conv')), r = await askFor(`conversas?q=${encodeURIComponent(q)}${howMany ? '&quantas=' + howMany : ''}`);
  if (noAccent(searchTxt('conv')) === q) { S.convAchadas = { q, lista: r.conversas || [], mais: !!r.mais }; renderConversations(); }
}
// O que se escreve num campo de busca rápida. Nas Configurações, o primeiro caractere (e o campo vazio de novo) troca a aba pelos cartões de todas:
// a tela é desenhada de novo e o campo volta com o cursor onde estava
export function searchChanged(el) {
  const k = el.dataset.busca, before = !!noAccent(searchTxt(k));
  S.busca[k] = el.value;
  if (k === 'conv') { applySearches(); searchConversations(); return; }
  if (k === 'casa') { applySearches(); searchHome(); return; }
  if (k === 'config' && before !== !!noAccent(el.value)) {
    const pos = el.selectionStart;
    render();
    const i = document.getElementById('search-config');
    if (i) { i.focus(); try { i.setSelectionRange(pos, pos); } catch { /* um campo de busca sem cursor */ } }
    return;
  }
  applySearches();
}
export function loadList() {
  setLoadingList(true);
  const paint = () => { setLoadingList(false); if (S.tela === 'conversas' || lateral()) render(); };
  return api.conversas(S.ch.quantas ? inList() : {}).then(r => { showList(r); came('conversas'); paint(); })
    .catch(err => { S.ch.lista = S.ch.lista || []; WAS_MISSING.conversas = err; if (S.ch.lista.length) toast(err.message); paint(); });
}
