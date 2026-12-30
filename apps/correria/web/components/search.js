/* O campo de busca e a busca dentro das Configurações. */
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { closedList } from "../core/theme.js";
import { noAccent, hasAll } from "../screens/rounds.js";
import { noSkip } from "../shared/keep-scroll.js";
import { html, live, valorVivo } from "../shared/lit.js";
import { stash, ic } from "./icons.js";
import { mosaicLater } from "./mosaic.js";

/* O campo fica sempre no alto da lista e filtra enquanto se escreve, sem acento nem maiúscula; o X limpa e a lista volta inteira. S.busca: o que
   está escrito em cada busca. O que se filtra tem data-bq (a chave) e data-bt (o texto); um grupo, data-bq-group; o «Nada encontrado»,
   data-bq-empty. O filtro é feito na página, sem desenhar de novo (o teclado não fecha). */
export const searchTxt = k => (S.busca && S.busca[k]) || '';
// Lado, o que vai na mesma linha, à direita do campo: dentro do campo, só «Procurar»; o ph é o nome para o leitor de tela («Procurar
// etapa»). Sem nada com o que se procura, a mesma frase em toda tela e o Limpar embaixo
export const NOTHING_FOUND = 'Nada com esse nome. Tente outra palavra.';
export const clearSearch = k => html`<button type="button" class="btn out" data-a="busca-limpar" data-v="${k}">${ic('x', 'ic-s')}Limpar</button>`;
export const nothingFound = k => html`<p class="lead">${NOTHING_FOUND}</p>${clearSearch(k)}`;
export const searchField = (k, ph, side = '') => {
  const field = html`<div class="search-quick"><span class="br-ic" aria-hidden="true">${ic('busca', 'ic-s')}</span>
      <input id="search-${k}" class="inp" type="search" autocomplete="off" enterkeyhint="search" data-busca="${k}" placeholder="Procurar" aria-label="${ph}" .value=${valorVivo(searchTxt(k))}>${['conv', 'casa', 'config', 'rondas', 'quadros'].includes(k) ? html`<kbd aria-hidden="true">/</kbd>` : ''}
      <button type="button" class="search-x" data-a="busca-limpar" data-v="${k}" aria-label="Limpar a busca" ?hidden=${live(!searchTxt(k))}>${ic('x', 'ic-s')}</button></div>`;
  return html`${side ? html`<div class="search-line">${field}${side}</div>` : field}
    <div class="bq-empty" data-bq-empty="${k}" hidden>${nothingFound(k)}</div>`;
};
export const bqAttr = (k, ...txt) => ({ 'data-bq': k, 'data-bt': noAccent(txt.join(' ')) });
export function applySearches() {
  document.querySelectorAll('input[data-busca]').forEach(inp => {
    const k = inp.dataset.busca, q = noAccent(searchTxt(k));
    const x = inp.parentNode.querySelector('.search-x');
    if (x) x.hidden = !searchTxt(k);
    if (k === 'conv' || k === 'casa') return;  // As conversas são procuradas no servidor (também dentro das mensagens); A casa toda, em cada app
    if (k === 'config') document.querySelectorAll('#app > .cfg-grid > section.card').forEach(c => { c.dataset.bq = 'config'; });
    let someOne = false;
    document.querySelectorAll(`[data-bq="${k}"]`).forEach(x => {
      const v = !q || hasAll(x.dataset.bt != null ? x.dataset.bt : noAccent(x.textContent), q);
      x.hidden = !v;
      if (v) someOne = true;
    });
    document.querySelectorAll(`[data-bq-group="${k}"]`).forEach(g => {
      g.hidden = !!q && !g.querySelector(`[data-bq="${k}"]:not([hidden])`);
      g.classList.toggle('searching', !!q);
    });
    document.querySelectorAll(`[data-bq-empty="${k}"]`).forEach(v => { v.hidden = !q || someOne; });
  });
  if (document.querySelector('#app .cfg-grid')) mosaicLater();  // O cartão que a busca deixou sozinho, na largura toda
}
export function fold(labelText) {
  const t = labelText.dataset.fold, F = closedList(), close = !F.has(t);
  if (close) F.add(t); else F.delete(t);
  stash('correria-fechadas', JSON.stringify([...F]));
  // O título tocado fica no mesmo lugar da tela, aberto ou fechado
  noSkip(`.rot[data-fold="${CSS.escape(t)}"]`, render);
}
