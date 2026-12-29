/* As Pesquisas da IA. */
import { DOBRAR_CARTOES, card, lbl, topo } from "../components/header.js";
import { ic } from "../components/icons.js";
import { bq, campoBusca } from "../components/search.js";
import { linhaTit } from "../components/title-row.js";
import { render } from "../core/render.js";
import { site } from "../core/shared-html.js";
import { S, api } from "../core/state.js";
import { plural, semAcento, temTudo } from "../helpers/format.js";
import { attrs, html, live, pedacos } from "../shared/lit.js";
import { deNovo } from "./home.js";
import { NOV_GRANDES, NOV_TIPO, novData, novDe, novNovas, novOn, novTotal, porNov, quandoNov } from "./more.js";
import { confirma } from "./settings-data.js";

export const SKEL = html`<p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:52%"></div><div class="skel-bar" style="width:86%"></div></div>`;
export function carregarNov(forcar) {
  // deu erro: fica o erro (sem pedir de novo a cada desenho); abrir as Pesquisas da IA de novo tenta outra vez
  if (!novOn() || S.novPedindo || ((S.nov || S.novErro) && !forcar)) return S.novPedindo;
  S.novPedindo = api.get('novidades').then(r => { porNov(r); S.novErro = ''; return true; }, err => { S.novErro = err.message; return false; })
    .finally(() => { S.novPedindo = false; vigiarNov(); render(); });
  return S.novPedindo;  // Quem espera por ele sabe se veio
}
// a conferência de todos roda no servidor: a tela pergunta como vai, de 2 em 2 segundos, até acabar
export function vigiarNov() {
  clearTimeout(S.novTimer);
  if (S.nov && S.nov.job.ativo) S.novTimer = setTimeout(() => carregarNov(true), 2000);
}
// abriu um jogo com novidade nova: ela deixa de ser nova (a ficha aberta ainda mostra o Novo desta vez; a lista, ao fechar). A linha do Agora e o
// número caem na hora; se o que este aparelho tem não é o de agora, ele lê antes de marcar, para a ficha mostrar o que é novo. Não gravou: a próxima
// conferida da revisão traz a linha de volta
export async function novVisto(id) {
  const j = novDe(id), n = S.novas[id] || 0, daqui = j ? novNovas(j.res) : 0;
  if (!novOn() || (!n && !daqui)) return;
  S.novLidas.add(id);
  delete S.novas[id];
  if ((j && daqui === n) || await carregarNov(true)) await api.post('novidades', { acao: 'visto', id }).then(() => { S.novSujo = true; }).catch(() => {});
  S.novLidas.delete(id);
}
/* A novidade conta como lida quando aparece na tela. Pelo Agora e pelas Pesquisas da IA, a ficha abre direto na seção */
let NOV_OLHO = null;
export function olharNov(f, corpo) {
  if (NOV_OLHO) NOV_OLHO.disconnect();
  const c = f.tipo === 'titulo' && corpo.querySelector('.nov-campo'), n = c ? S.novas[f.id] || 0 : 0, daqui = c ? novNovas((novDe(f.id) || {}).res) : 0;
  const li = c && c.querySelector('.nov-lista > li');
  // rola até a seção; se a lista ainda está chegando, de novo com ela na tela (a seção curta não chegava ao alto)
  if (c && f.nov && !f.novRolou) { f.novRolou = !!(li || S.novErro || (S.nov && (!n || f.novConta === n))); c.scrollIntoView({ block: 'start' }); }
  // o que este aparelho tem não é o de agora: lê de novo, uma vez para cada conta, para a lista ter o que é novo
  if (n && S.nov && !S.novErro && f.novConta !== n && daqui !== n) { f.novConta = n; carregarNov(true); }
  if (!li || !(n || (daqui && !f.novLeu))) return;  // a conta do estado ou, sem ela, a da lista (uma vez por janela)
  const olho = NOV_OLHO = new IntersectionObserver(xs => {
    if (!xs.some(x => x.intersectionRatio >= .5)) return;
    olho.disconnect();
    f.novLeu = true;
    novVisto(f.id);
    render();  // a linha do Agora e o número saem na hora
  }, { threshold: .5 });
  olho.observe(li);
}
function listaNov(r) {
  const l = r.novidades || [];
  return html`${l.length ? html`<ul class="nov-lista">${l.map(x => html`<li><div class="nov-meta">${x.nova ? html`<span class="tag novo">Novo</span>` : ''}<span class="tag${NOV_GRANDES.includes(x.tipo) ? ' grande' : ''}">${NOV_TIPO[x.tipo] || 'Novidade'}</span>${x.data ? html`<span class="nov-data">${novData(x.data)}</span>` : ''}</div>
        <b>${x.titulo}</b>${x.resumo ? html`<p>${x.resumo}</p>` : ''}${site(x.fonte_url, html`${ic('globe', 'ic-s')}${x.site}`)}</li>`)}</ul>`
    : html`<p class="vazio">Nada novo nos últimos 6 meses.</p>`}<p class="credito">Buscado ${quandoNov(r.at)}, pela IA na internet.</p>`;
}
// na ficha do jogo: o que já foi achado aparece direto; Buscar novidades (ou Buscar de novo) procura ali mesmo, e o
// Acompanhar ou o Deixar de fora diz se a conferência de todos olha para ele
export function campoNovidades(t) {
  if (t.tipo !== 'jogo' || !novOn()) return '';
  carregarNov();
  const j = novDe(t.id), r = j && j.res, busy = S.novBusca === t.id;
  const corpo = busy ? html`<p class="vazio">Procurando novidades na internet…</p>${SKEL}` : !S.nov ? (S.novErro ? deNovo(S.novErro, 'nov-de-novo') : SKEL)
    : r ? listaNov(r) : html`<p class="vazio">${j && j.acompanhado ? 'Ainda não conferido.' : 'Fora das novidades. Marque Acompanhando para conferir este jogo.'}</p>`;
  const apagarBt = !S.nov ? '' : html`<button class="btn perigo" data-a="nov-apagar" data-id="${t.id}" ?disabled=${busy || !r}>${ic('trash', 'ic-s')}Apagar</button>`;
  const nv = novNovas(r), tt = novTotal(r);
  return html`<div class="campo nov-campo" data-resumo="${!r ? '' : nv ? plural(nv, 'nova', 'novas') : tt ? plural(tt, 'novidade', 'novidades') : 'nada novo'}">${lbl('sparkles', 'Novidades')}${corpo}
      <div class="acoes dois"><button class="btn out" data-a="nov-buscar" data-id="${t.id}" ?disabled=${busy || !S.nov}>${ic('refresh', 'ic-s')}${r ? 'Buscar de novo' : 'Buscar novidades'}</button>${apagarBt}</div></div>`;
}
// Mais › Pesquisas da IA: a aba Novidades (a única por enquanto: sem a barra das abas, como no InventarIA com uma só). Como no InventarIA, o
// Procurar no alto com o Abrir tudo e o Fechar tudo à direita; no Conferir novidades, o Todos e o Os que faltam, os dois de contorno; e o cartão
// Limpar. Procurando, só as listas (sem o Conferir e o Limpar)
export function telaPesquisas() {
  carregarNov();
  const h = pedacos([topo('Pesquisas da IA', 'Mais'), campoBusca('pesq', 'Procurar nas pesquisas', DOBRAR_CARTOES)]), N = S.nov;
  if (!N) return pedacos([h, card('nov-jogos', 'gamepad', 'Novidades dos jogos', S.novErro ? deNovo(S.novErro, 'nov-de-novo') : SKEL)]);
  const porId = new Map(S.e.titulos.map(t => [t.id, t]));
  const rank = j => (novNovas(j.res) ? 0 : novTotal(j.res) ? 1 : !j.res ? 2 : 3);
  const ordem = (a, b) => rank(a) - rank(b) || novNovas(b.res) - novNovas(a.res) || porId.get(a.id).nome.localeCompare(porId.get(b.id).nome, 'pt-BR');
  const seg = N.jogos.filter(j => j.acompanhado && porId.has(j.id)).sort(ordem);
  const fora = N.jogos.filter(j => !j.acompanhado && j.escolha === false && porId.has(j.id)).sort(ordem);
  const sub = j => {
    const r = j.res, k = novNovas(r), n = novTotal(r);
    return `${!r ? 'Ainda não conferido' : k ? `${plural(k, 'nova', 'novas')} de ${n}` : n ? plural(n, 'novidade', 'novidades') : 'Nada novo'}${r ? ` · ${quandoNov(r.at)}` : ''}`;
  };
  const linha = j => linhaTit(porId.get(j.id), { sub: sub(j), dest: novNovas(j.res) > 0 });
  const lista = pedacos([seg.length ? html`<ul class="titulos">${seg.map(linha)}</ul>` : html`<p class="vazio">Nenhum jogo acompanhado. Os jogos em Quero jogar entram sozinhos. Para outro, marque Acompanhando na ficha do jogo.</p>`, fora.length ? html`<details class="nov-fora" ?open=${live(!!S.novForaAberto)}><summary>${ic('chev', 'ic-s')}${ic('archive', 'ic-s')}Deixados de fora (${fora.length})</summary><ul class="titulos">${fora.map(linha)}</ul></details>` : '']);
  const job = N.job, u = N.ultima;
  const status = job.ativo ? html`<p class="status manual" role="status">Conferindo… ${job.feitos} de ${job.total || '…'}</p>`
    : job.erro ? html`<p class="status erro" role="status">${job.erro}</p>`
    : u ? html`<p class="status" role="status">${`Última conferência ${quandoNov(u.at)}: ${plural(u.jogos, 'jogo', 'jogos')}, ${u.com ? plural(u.com, 'com novidade nova', 'com novidade nova') : 'nada novo'}.`}</p>` : '';
  const dis = job.ativo || !seg.length ? { disabled: true } : null, achou = N.jogos.some(j => j.res);
  const limpar = S.conf === 'nov-limpar' ? confirma('Apagar as novidades achadas de todos os jogos?', 'nov-limpar', 'trash', 'Limpar novidades', null, 'perigo')
    : html`<div class="acoes"><button class="btn perigo" data-a="conf" data-v="nov-limpar" ?disabled=${job.ativo || !achou}>${ic('trash', 'ic-s')}Limpar novidades</button></div>`;
  return pedacos([h, card('nov-jogos', 'gamepad', html`Novidades dos jogos <span class="cont">${seg.length}</span>`, lista, 'Novidades dos jogos'), card('nov-conferir', 'sparkles', 'Conferir novidades', html`<p class="lead">A IA acha as atualizações, temporadas, expansões, eventos e o fim dos servidores dos jogos acompanhados, até ${N.limite} por vez.</p>${status}
        <div class="acoes dois"><button class="btn out" data-a="nov-conferir" data-todos="1" ${attrs(dis)}>${ic('list-checks', 'ic-s')}Todos</button><button class="btn out" data-a="nov-conferir" ${attrs(dis)}>${ic('sparkles', 'ic-s')}Os que faltam</button></div>`), card('nov-limpar', 'trash', 'Limpar', html`<p class="lead">Apaga as novidades achadas. Os jogos acompanhados continuam na lista.</p>${limpar}`)]);
}
// Procurando, as linhas dos jogos que casam (o nome ou o «N novidades»); o Deixados de fora sem nenhum sai, e o Conferir novidades e o Limpar saem
export function buscaPesquisas() {
  const q = semAcento(bq('pesq'));
  let algum = false;
  document.querySelectorAll('#nov-jogos .titulos > li').forEach(l => { const v = !q || temTudo(semAcento(l.textContent), q); l.hidden = !v; if (v) algum = true; });
  const fora = document.querySelector('#nov-jogos details.nov-fora');
  if (fora) fora.hidden = !!q && !fora.querySelector('.titulos > li:not([hidden])');
  ['nov-conferir', 'nov-limpar'].forEach(id => { const c = document.getElementById(id); if (c) c.hidden = !!q; });
  document.querySelectorAll('[data-bq-vazio="pesq"]').forEach(v => { v.hidden = !q || algum; });
  document.querySelectorAll('[data-a="bq-limpar"][data-v="pesq"]').forEach(x => { x.hidden = !bq('pesq'); });
}
