/* A barra lateral e a de baixo. */
import { nBehind, nBehindB } from "../core/navigation.js";
import { S, loadingList, lateral } from "../core/state.js";
import { withSearch } from "../screens/add-menu.js";
import { moreButton } from "../screens/chat-pages.js";
import { howManyTalks, loadList, when } from "../screens/conversations.js";
import { iaOn, roundsOn } from "../screens/rounds-ask.js";
import { noAccent } from "../screens/rounds.js";
import { draw, html, keyedRow, keyedRows, nothing, chunks, renderInto } from "../shared/lit.js";
import { SHORT, foldsSide } from "../shared/side-menu.js";
import { ic } from "./icons.js";
import { WAS_MISSING, newB, why, attemptTo } from "./news-badge.js";
import { NOTHING_FOUND, searchTxt, searchField, clearSearch } from "./search.js";

export function paintSide() {
  let el = document.getElementById('sidebar');
  document.body.classList.toggle('side-short', SHORT && lateral());
  if (!lateral()) { if (el) el.remove(); return; }
  if (!el) { el = document.createElement('aside'); el.id = 'sidebar'; el.setAttribute('aria-label', 'Menu'); document.body.prepend(el); }
  const withAI = iaOn(S.e);  // Sem a IA, o Agora no lugar da Conversa, e sem a lista das conversas
  if (withAI && S.ch.lista === undefined && !loadingList) loadList();
  const t = S.tela, inConversation = !t || t === 'conversas';
  // O data-caminho do new-tab.js
  const link = (k, n, i, on, num = '') => html`<button class="side-link" data-a="lado-ir" data-v="${k}" data-caminho="/${k}" aria-current=${on ? 'page' : nothing} title=${SHORT ? n : nothing}>${ic(i)}<span>${n}</span>${num}</button>`;
  const withRounds = withAI && S.e && (S.e.apps || []).length && roundsOn(S.e), inChoice = t === 'ronda-escolha';
  // O ponto dos atrasados vem para cá
  const rounds = withRounds ? html`<button class="side-link${nBehind(S.e) ? ' notice' : ''}" data-a="rondas-lado" data-caminho="/rondas" aria-current=${inChoice ? 'page' : nothing} aria-label=${nBehind(S.e) ? `Roteiros: ${nBehind(S.e)} ${nBehind(S.e) === 1 ? 'ronda atrasada' : 'rondas atrasadas'}` : nothing} title=${SHORT ? 'Roteiros' : nothing}>${ic('ronda')}<span>Roteiros</span>${nBehindB(nBehind(S.e))}</button>` : '';
  const proc = withSearch(S.e) ? link('procurar', 'Procurar', 'busca', t === 'procurar') : '';
  const rel = withRounds ? link('relatorio', 'Relatório', 'relatorio', t === 'relatorio') : '';
  draw(html`<div class="side-upper"><button type="button" class="side-brand go-start" data-a="lado-ir" data-v="" tabindex="-1" aria-label="CorrerIA: ir para o início" title="Início"><span class="side-bolt" aria-hidden="true">${ic('zap')}</span>${SHORT ? '' : html`<span>Correr<b>IA</b></span>`}</button>${foldsSide()}</div>
      <nav class="side-nav" aria-label="Seções">${withAI ? chunks([link('', 'Conversa', 'chat', inConversation, newB()), proc, rounds, link('agora', 'Gráficos', 'chart', t === 'agora')]) : chunks([link('', 'Gráficos', 'chart', !t), proc])}${rel}${link('mais', 'Mais', 'mais', t !== 'procurar' && t !== 'relatorio' && (withAI ? !inConversation && t !== 'agora' && !inChoice : !!t))}${SHORT && withAI ? html`<button class="side-link" data-a="ch-nova" title="Nova conversa">${ic('plus')}<span>Nova conversa</span></button>` : ''}</nav>
      ${withAI ? html`<div class="side-h"><span>Conversas</span><button class="side-new" data-a="ch-nova" aria-label="Nova conversa" title="Nova conversa">${ic('pencil', 'ic-s')}</button></div>
      <div class="side-search">${searchField('conv', 'Procurar nas conversas')}</div>
      <div class="side-items" id="side-body" data-results ${renderInto(listSide(inConversation))}></div>` : html`<div class="side-items"></div>`}
      <apps-do-site></apps-do-site>
      <p class="side-foot">CorrerIA ${(S.e && S.e.versao) || ''}</p>`, el);
}
/* A lista da barra lateral, com a busca (as achadas pelo servidor) e a pergunta do Apagar todas */
export function listSide(inConversation) {
  const q = noAccent(searchTxt('conv')), found = q && S.convAchadas && S.convAchadas.q === q ? S.convAchadas.lista : null;
  if (q && !found) return html`<p class="side-empty">Procurando…</p>`;
  if (q && !found.length) return html`<p class="side-empty">${NOTHING_FOUND}</p>${clearSearch('conv')}`;
  const L = found || S.ch.lista;
  if (L === undefined) return html`<p class="side-empty">Carregando…</p>`;
  if (!L.length && WAS_MISSING.conversas) return html`<p class="side-empty">${why('conversas')}</p>${attemptTo('conversas')}`;
  if (!L.length) return html`<p class="side-empty">Nenhuma conversa.</p>`;
  const items = keyedRows(L.map(x => { const on = x.aberta && inConversation; return keyedRow(x.id, html`<div class="side-conv${on ? ' on' : ''}"><button class="side-item" data-resultado data-a="conv-abrir" data-v="${x.id}" data-caminho="/conversa/${encodeURIComponent(x.id)}" aria-current=${on ? 'page' : nothing}>
          <span class="sl-l"><span class="sl-name">${x.titulo}</span>${newB(x.id)}</span>${x.trecho ? html`<i class="sl-excerpt">${x.trecho}</i>` : ''}<small>${when(x.atualizada)}</small></button>
          <button class="side-x" data-a="conv-apagar" data-v="${x.id}" tabindex="-1" aria-label="Apagar ${x.titulo}" title="Apagar">${ic('trash', 'ic-s')}</button></div>`); }));
  const more = moreButton(!!found);
  if (found) return chunks([items, more]);
  return chunks([items, more, S.ladoTodas
    ? html`<div class="side-confirm"><p>Apagar ${howManyTalks()}?</p>
          <div class="side-confirm-bts"><button class="btn out" data-a="lado-todas-nao">${ic('x', 'ic-s')}Cancelar</button>
          <button class="btn risk" data-a="conv-apagar-todas">${ic('trash', 'ic-s')}Apagar</button></div></div>`
    : html`<button class="side-all" data-a="conv-todas-lado">${ic('trash', 'ic-s')}<span>Apagar todas</span></button>`]);
}
