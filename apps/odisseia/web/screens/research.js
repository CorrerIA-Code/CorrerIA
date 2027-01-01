/* As Pesquisas da IA. */
import { FOLD_CARDS, card, lbl, top } from "../components/header.js";
import { ic } from "../components/icons.js";
import { bq, searchField } from "../components/search.js";
import { titleRow } from "../components/title-row.js";
import { render } from "../core/render.js";
import { S, answered, api, askAgainIn } from "../core/state.js";
import { plural, noAccent, hasAll } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { attrs, html, live, chunks } from "../shared/lit.js";
import { again } from "./home.js";
import { BIG_NEWS, NEWS_KIND, newsDateOf, newsOf, newsNew, newsActive, newsTotal, byNews, whenNews } from "./more.js";
import { confirms } from "./settings-data.js";

export const SKEL = html`<p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:52%"></div><div class="skel-bar" style="width:86%"></div></div>`;
export function loadNews(force) {
  // deu erro: fica o erro (sem pedir de novo a cada desenho); abrir as Pesquisas da IA de novo tenta outra vez
  if (!newsActive() || S.novPedindo || ((S.nov || S.novErro) && !force)) return S.novPedindo;
  S.novPedindo = api.get('novidades').then(r => { byNews(r); S.novErro = ''; answered('novidades', true); return true; }, err => { S.novErro = err.message; answered('novidades', false); return false; })
    .finally(() => { S.novPedindo = false; watchNews(); render(); });
  return S.novPedindo;  // Quem espera por ele sabe se veio
}
// a conferência de todos roda no servidor: a tela pergunta como vai, de 2 em 2 segundos (e menos sem conexão), até acabar
export function watchNews() {
  clearTimeout(S.novTimer);
  if (S.nov && S.nov.job.ativo) S.novTimer = setTimeout(() => loadNews(true), askAgainIn('novidades'));
}
// abriu um jogo com novidade nova: ela deixa de ser nova (a ficha aberta ainda mostra o Novo desta vez; a lista, ao fechar). A linha do Agora e o
// número caem na hora; se o que este aparelho tem não é o de agora, ele lê antes de marcar, para a ficha mostrar o que é novo. Não gravou: a próxima
// conferida da revisão traz a linha de volta
export async function markNewsSeen(id) {
  const j = newsOf(id), n = S.novas[id] || 0, fromHere = j ? newsNew(j.res) : 0;
  if (!newsActive() || (!n && !fromHere)) return;
  S.novLidas.add(id);
  delete S.novas[id];
  if ((j && fromHere === n) || await loadNews(true)) await api.post('novidades', { acao: 'visto', id }).then(() => { S.novSujo = true; }).catch(() => {});
  S.novLidas.delete(id);
}
/* A novidade conta como lida quando aparece na tela. Pelo Agora e pelas Pesquisas da IA, a ficha abre direto na seção */
let NEWS_WATCHER = null;
export function lookNews(f, body) {
  if (NEWS_WATCHER) NEWS_WATCHER.disconnect();
  const c = f.tipo === 'titulo' && body.querySelector('.news-field'), n = c ? S.novas[f.id] || 0 : 0, fromHere = c ? newsNew((newsOf(f.id) || {}).res) : 0;
  const li = c && c.querySelector('.news-list > li');
  // rola até a seção; se a lista ainda está chegando, de novo com ela na tela (a seção curta não chegava ao alto)
  if (c && f.nov && !f.novRolou) { f.novRolou = !!(li || S.novErro || (S.nov && (!n || f.novConta === n))); c.scrollIntoView({ block: 'start' }); }
  // o que este aparelho tem não é o de agora: lê de novo, uma vez para cada conta, para a lista ter o que é novo
  if (n && S.nov && !S.novErro && f.novConta !== n && fromHere !== n) { f.novConta = n; loadNews(true); }
  if (!li || !(n || (fromHere && !f.novLeu))) return;  // a conta do estado ou, sem ela, a da lista (uma vez por janela)
  const eye = NEWS_WATCHER = new IntersectionObserver(xs => {
    if (!xs.some(x => x.intersectionRatio >= .5)) return;
    eye.disconnect();
    f.novLeu = true;
    markNewsSeen(f.id);
    render();  // a linha do Agora e o número saem na hora
  }, { threshold: .5 });
  eye.observe(li);
}
function newsList(r) {
  const l = r.novidades || [];
  return html`${l.length ? html`<ul class="news-list">${l.map(x => html`<li><div class="news-meta">${x.nova ? html`<span class="tag is-new">Novo</span>` : ''}<span class="tag${BIG_NEWS.includes(x.tipo) ? ' large' : ''}">${NEWS_KIND[x.tipo] || 'Novidade'}</span>${x.data ? html`<span class="news-date">${newsDateOf(x.data)}</span>` : ''}</div>
        <b>${x.titulo}</b>${x.resumo ? html`<p>${x.resumo}</p>` : ''}${site(x.fonte_url, html`${ic('globe', 'ic-s')}${x.site}`)}</li>`)}</ul>`
    : html`<p class="empty-text">Nada novo nos últimos 6 meses.</p>`}<p class="credit">Buscado ${whenNews(r.at)}, pela IA na internet.</p>`;
}
// na ficha do jogo: o que já foi achado aparece direto; Buscar novidades (ou Buscar de novo) procura ali mesmo, e o
// Acompanhar ou o Deixar de fora diz se a conferência de todos olha para ele
export function newsField(t) {
  if (t.tipo !== 'jogo' || !newsActive()) return '';
  loadNews();
  const j = newsOf(t.id), r = j && j.res, busy = S.novBusca === t.id;
  const body = busy ? html`<p class="empty-text">Procurando novidades na internet…</p>${SKEL}` : !S.nov ? (S.novErro ? again(S.novErro, 'nov-de-novo') : SKEL)
    : r ? newsList(r) : html`<p class="empty-text">${j && j.acompanhado ? 'Ainda não conferido.' : 'Fora das novidades. Marque Acompanhando para conferir este jogo.'}</p>`;
  const deleteBt = !S.nov ? '' : html`<button class="btn risk" data-a="nov-apagar" data-id="${t.id}" ?disabled=${busy || !r}>${ic('trash', 'ic-s')}Apagar</button>`;
  const nv = newsNew(r), tt = newsTotal(r);
  return html`<div class="form-field news-field" data-resumo="${!r ? '' : nv ? plural(nv, 'nova', 'novas') : tt ? plural(tt, 'novidade', 'novidades') : 'nada novo'}">${lbl('sparkles', 'Novidades')}${body}
      <div class="actions two-cols"><button class="btn out" data-a="nov-buscar" data-id="${t.id}" ?disabled=${busy || !S.nov}>${ic('refresh', 'ic-s')}${r ? 'Buscar de novo' : 'Buscar novidades'}</button>${deleteBt}</div></div>`;
}
// Mais › Pesquisas da IA: a aba Novidades (a única por enquanto: sem a barra das abas, como no InventarIA com uma só). Como no InventarIA, o
// Procurar no alto com o Abrir tudo e o Fechar tudo à direita; no Conferir novidades, o Todos e o Os que faltam, os dois de contorno; e o cartão
// Limpar. Procurando, só as listas (sem o Conferir e o Limpar)
export function researchScreen() {
  loadNews();
  const h = chunks([top('Pesquisas da IA', 'Mais'), searchField('pesq', 'Procurar nas pesquisas', FOLD_CARDS)]), N = S.nov;
  if (!N) return chunks([h, card('nov-jogos', 'gamepad', 'Novidades dos jogos', S.novErro ? again(S.novErro, 'nov-de-novo') : SKEL)]);
  const byId = new Map(S.e.titulos.map(t => [t.id, t]));
  const rank = j => (newsNew(j.res) ? 0 : newsTotal(j.res) ? 1 : !j.res ? 2 : 3);
  const order = (a, b) => rank(a) - rank(b) || newsNew(b.res) - newsNew(a.res) || byId.get(a.id).nome.localeCompare(byId.get(b.id).nome, 'pt-BR');
  const sec = N.jogos.filter(j => j.acompanhado && byId.has(j.id)).sort(order);
  const outside = N.jogos.filter(j => !j.acompanhado && j.escolha === false && byId.has(j.id)).sort(order);
  const sub = j => {
    const r = j.res, k = newsNew(r), n = newsTotal(r);
    return `${!r ? 'Ainda não conferido' : k ? `${plural(k, 'nova', 'novas')} de ${n}` : n ? plural(n, 'novidade', 'novidades') : 'Nada novo'}${r ? ` · ${whenNews(r.at)}` : ''}`;
  };
  const row = j => titleRow(byId.get(j.id), { sub: sub(j), dest: newsNew(j.res) > 0 });
  const itemList = chunks([sec.length ? html`<ul class="headings">${sec.map(row)}</ul>` : html`<p class="empty-text">Nenhum jogo acompanhado. Os jogos em Quero jogar entram sozinhos. Para outro, marque Acompanhando na ficha do jogo.</p>`, outside.length ? html`<details class="news-outside" ?open=${live(!!S.novForaAberto)}><summary>${ic('chev', 'ic-s')}${ic('archive', 'ic-s')}Deixados de fora (${outside.length})</summary><ul class="headings">${outside.map(row)}</ul></details>` : '']);
  const job = N.job, u = N.ultima;
  const status = job.ativo ? html`<p class="status manual" role="status">Conferindo… ${job.feitos} de ${job.total || '…'}</p>`
    : job.erro ? html`<p class="status error" role="status">${job.erro}</p>`
    : u ? html`<p class="status" role="status">${`Última conferência ${whenNews(u.at)}: ${plural(u.jogos, 'jogo', 'jogos')}, ${u.com ? plural(u.com, 'com novidade nova', 'com novidade nova') : 'nada novo'}.`}</p>` : '';
  const dis = job.ativo || !sec.length ? { disabled: true } : null, didFind = N.jogos.some(j => j.res);
  const clear = S.conf === 'nov-limpar' ? confirms('Apagar as novidades achadas de todos os jogos?', 'nov-limpar', 'trash', 'Limpar novidades', null, 'risk')
    : html`<div class="actions"><button class="btn risk" data-a="conf" data-v="nov-limpar" ?disabled=${job.ativo || !didFind}>${ic('trash', 'ic-s')}Limpar novidades</button></div>`;
  return chunks([h, card('nov-jogos', 'gamepad', html`Novidades dos jogos <span class="cont">${sec.length}</span>`, itemList, 'Novidades dos jogos'), card('nov-conferir', 'sparkles', 'Conferir novidades', html`<p class="lead">A IA acha as atualizações, temporadas, expansões, eventos e o fim dos servidores dos jogos acompanhados, até ${N.limite} por vez.</p>${status}
        <div class="actions two-cols"><button class="btn out" data-a="nov-conferir" data-todos="1" ${attrs(dis)}>${ic('list-checks', 'ic-s')}Todos</button><button class="btn out" data-a="nov-conferir" ${attrs(dis)}>${ic('sparkles', 'ic-s')}Os que faltam</button></div>`), card('nov-limpar', 'trash', 'Limpar', html`<p class="lead">Apaga as novidades achadas. Os jogos acompanhados continuam na lista.</p>${clear}`)]);
}
// Procurando, as linhas dos jogos que casam (o nome ou o «N novidades»); o Deixados de fora sem nenhum sai, e o Conferir novidades e o Limpar saem
export function searchResearches() {
  const q = noAccent(bq('pesq'));
  let someOne = false;
  document.querySelectorAll('#nov-jogos .headings > li').forEach(l => { const v = !q || hasAll(noAccent(l.textContent), q); l.hidden = !v; if (v) someOne = true; });
  const outside = document.querySelector('#nov-jogos details.news-outside');
  if (outside) outside.hidden = !!q && !outside.querySelector('.headings > li:not([hidden])');
  ['nov-conferir', 'nov-limpar'].forEach(id => { const c = document.getElementById(id); if (c) c.hidden = !!q; });
  document.querySelectorAll('[data-bq-empty="pesq"]').forEach(v => { v.hidden = !q || someOne; });
  document.querySelectorAll('[data-a="bq-limpar"][data-v="pesq"]').forEach(x => { x.hidden = !bq('pesq'); });
}
