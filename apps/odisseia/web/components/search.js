/* O campo de busca e a busca dentro das Configurações. */
import { S } from "../core/state.js";
import { noAccent, hasAll } from "../helpers/format.js";
import { searchResearches } from "../screens/research.js";
import { html, valorVivo } from "../shared/lit.js";
import { ic } from "./icons.js";
import { mosaic } from "./mosaic.js";

/* O campo no alto, sempre à vista; filtra enquanto se escreve, sem acento nem maiúscula. Nas Configurações, com algo escrito, os cartões de todas as
   abas, sem as abas */
export const bq = k => (S.bq && S.bq[k]) || '';
// Lado, o que vai na mesma linha, à direita do campo. Sem achar nada, a mesma frase em toda busca, com o Limpar ao lado
export const searchField = (k, ph, side = '') => {
  const field = html`<div class="busca-rapida"><span class="br-ic" aria-hidden="true">${ic('search', 'ic-s')}</span>
      <input id="bq-${k}" class="inp" type="search" autocomplete="off" enterkeyhint="search" data-bq-campo="${k}" placeholder="Procurar" aria-label="${ph}" .value=${valorVivo(bq(k))}>${k === 'mem' ? '' : html`<kbd aria-hidden="true">/</kbd>`}
      <button type="button" class="busca-x" data-a="bq-limpar" data-v="${k}" aria-label="Limpar a busca" ?hidden=${!bq(k)}>${ic('x', 'ic-s')}</button></div>`;
  return html`${side ? html`<div class="busca-linha">${field}${side}</div>` : field}
    <div class="bq-vazio" data-bq-vazio="${k}" hidden><p class="lead">Nada com esse nome. Tente outra palavra.</p><button type="button" class="btn out" data-a="bq-limpar" data-v="${k}">${ic('x', 'ic-s')}Limpar</button></div>`;
};
export function applySearches() {
  const isValid = (k, els) => {
    const q = noAccent(bq(k));
    let someOne = false;
    els.forEach(x => { const v = !q || hasAll(noAccent(x.textContent), q); x.hidden = !v; if (v) someOne = true; });
    document.querySelectorAll(`[data-bq-vazio="${k}"]`).forEach(v => { v.hidden = !q || someOne; });
    document.querySelectorAll(`[data-a="bq-limpar"][data-v="${k}"]`).forEach(x => { x.hidden = !bq(k); });
  };
  if (document.getElementById('bq-config')) isValid('config', document.querySelectorAll('#app > .cfg-grade > section.card'));
  if (document.getElementById('bq-mem')) isValid('mem', document.querySelectorAll('.mem-lista > li'));
  if (document.getElementById('bq-bib')) isValid('bib', document.querySelectorAll('.bib-lista > li'));
  if (document.getElementById('bq-cat')) searchCategories();
  if (document.getElementById('bq-pesq')) searchResearches();  // As Pesquisas da IA
  if (document.querySelector('#app .cfg-grade')) mosaic();  // As Configurações em duas colunas (também depois da busca)
}
// Nas Categorias, as linhas que casam (o nome ou «N títulos»); o cartão do tipo que casa (Filmes, Séries…) fica inteiro; o que fica sem nada sai
function searchCategories() {
  const q = noAccent(bq('cat'));
  let someOne = false;
  document.querySelectorAll('#app > section.card').forEach(c => {
    const h = c.querySelector(':scope > .rot h2'), todo = !q || hasAll(noAccent(h ? h.dataset.nome || h.textContent : ''), q);
    let n = 0;
    c.querySelectorAll('.cat-linha').forEach(l => { const v = todo || hasAll(noAccent(l.textContent), q); l.hidden = !v; if (v) n++; });
    c.hidden = !todo && !n;
    if (!c.hidden) someOne = true;
  });
  document.querySelectorAll('[data-bq-vazio="cat"]').forEach(v => { v.hidden = !q || someOne; });
  document.querySelectorAll('[data-a="bq-limpar"][data-v="cat"]').forEach(x => { x.hidden = !bq('cat'); });
}
