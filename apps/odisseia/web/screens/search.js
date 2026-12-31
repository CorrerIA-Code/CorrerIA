/* A tela Buscar e os Concluídos. */
import { stashes } from "../components/fields.js";
import { ages, untilAge, hdr, card, opsAge, hasAge, top } from "../components/header.js";
import { openFilters, ic } from "../components/icons.js";
import { FOLD_GROUPS, rowsTop, tabBar, selList } from "../components/list-blocks.js";
import { PASTE, followingGame, catOf, titleRow, sortBy } from "../components/title-row.js";
import { IC_KIND, NAMES, S, isTV, statusName, ref } from "../core/state.js";
import { colorStyle } from "../core/theme.js";
import { cronColor, closedList, enabled, hasName, searchFor, noAccent } from "../helpers/format.js";
import { html, doMerge, nothing, chunks, valorVivo } from "../shared/lit.js";
import { hasWhere } from "./draw-title.js";
import { didNotOpenCard, staysQuiet } from "./home.js";

/* ---------- Buscar */
// A Situação dos Filtros separa também o que está em andamento e o Acompanhando, como os cartões do Agora
const statusOf = t => t.situacao === 'visto' ? 'visto' : followingGame(t) ? 'acompanhando' : staysQuiet(t) ? 'quero' : 'andamento';
const ADVANCES = { serie: 'Vendo', jogo: 'Jogando', livro: 'Lendo' };
function opsStatus() {
  const l = enabled(), whichOnes = l.includes(S.busca.tipo) ? [S.busca.tipo] : l, advances = whichOnes.map(k => ADVANCES[k]).filter(Boolean);
  return [['quero', statusName('quero', whichOnes), 'bookmark'], advances.length && ['andamento', advances.length > 1 ? 'Em andamento' : advances[0], 'play'],
    whichOnes.includes('jogo') && ['acompanhando', 'Acompanhando', 'sparkles'], stashes() && ['visto', statusName('visto', whichOnes), 'visto']].filter(Boolean);
}
/* Os Streamings da casa, nas Opções: o que a pessoa marcou ou desmarcou manda; no resto, vale o que o GerencIA diz. Com algum marcado, O que ver
   hoje sorteia só o que está neles, e o Filtros das Mídias ganha o Dá para ver agora */
export const streamOn = n => { const a = S.e.ajustes, v = (a.servicos || {})[n]; return typeof v === 'boolean' ? v : (a.servicos_gerencia || []).includes(n); };
export const hasStream = () => enabled().some(isTV) && (S.e.streamings || []).some(streamOn);
export const usAtHome = t => isTV(t.tipo) ? [...new Set(hasWhere(t))].filter(streamOn) : [];
// o livro e o jogo não têm streaming: num filtro só deles, o Dá para ver agora não aparece nem vale
const tvOnly = () => !enabled().includes(S.busca.tipo) || isTV(S.busca.tipo), fitsNow = () => hasStream() && tvOnly();
export const onlyNow = () => S.busca.agora === '1' && fitsNow();
// O Até da Idade: o título sem a idade fica de fora (e o jogo e o livro, que não têm); num filtro só deles, some
const untilNow = () => hasAge() && tvOnly() && ages().includes(S.busca.ate) ? S.busca.ate : '';
function filtered() {
  const b = S.busca, target = noAccent(b.texto.trim()), cat = searchCat(), who = searchWho(), status = opsStatus().some(([k]) => k === b.situacao) ? b.situacao : '', ag = onlyNow(), until = untilNow();
  return S.e.titulos.filter(t => (!target || hasName(t, target))
    && (!b.tipo || t.tipo === b.tipo || !enabled().includes(b.tipo)) && (!who || t.quem.includes(who))
    && (!status || statusOf(t) === status) && (!ag || usAtHome(t).length > 0) && (!until || untilAge(t, until)) && (!cat || (cat === 'sem' ? !catOf(t) : t.categoria === cat)));
}
// a categoria só vale com um tipo escolhido (ou um tipo só ligado) e enquanto existe. Com as Categorias únicas, uma lista só vale para todos os tipos
export const uniqueOnes = () => !!S.e.ajustes.cat_unicas;
export function searchCat() {
  const l = enabled(), kind = uniqueOnes() || l.length === 1 ? l[0] : l.includes(S.busca.tipo) ? S.busca.tipo : '', c = S.busca.categoria;
  return kind && (c === 'sem' || (S.e.categorias[kind] || []).some(x => x.id === c)) ? c : '';
}
// a pessoa do filtro, enquanto ele aparece: com o Marcar quem vê desligado, uma pessoa só ou a que saiu da casa, vale Todos
export const searchWho = () => S.e.ajustes.quem && S.e.pessoas.length > 1 && S.e.pessoas.some(p => p.id === S.busca.quem) ? S.busca.quem : '';
// A busca, o Filtros que fecha e abre (o aparelho lembra) e as caixas de seleção lado a lado, como no InventarIA e no ResolvIA: o Filtros
// fechado diz o que está escolhido em cada caixa (fora o «todos» do começo)
export function filtersSummary(groups) {
  const v = groups.map(g => g.ativo).filter(Boolean);
  const t = v.length ? v.join(', ') : (groups[0] ? groups[0].todos : '');
  return t ? html`<span class="filters-val"> · ${t}</span>` : '';
}
// embaixo: o que o grupo abre depois dos botões (o De e o Até do Período). O id de cada botão é o que devolve o foco a ele quando a tela se
// redesenha. O Período fica em quatro e três também no computador (o data-choice-grid do no-clipping.js): os sete numa linha só quebravam o nome de dois
export function groupFilter(k, iconMarkup, labelText, options, current, underneath = '') {
  return html`<div class="fg"><span class="fg-l">${ic(iconMarkup, 'ic-s')}${labelText}</span><div class="fg-ops" role="group" aria-label="${labelText}" ?data-choice-grid=${k === 'g-periodo'}>${options.map(([v, n, extra, color]) => html`<button type="button" id="fs-${k}-${v}" class="f-chip${color ? ' color' : ''}${v === current ? ' on' : ''}" style=${color ? colorStyle(color) : nothing} data-a="filtro-set" data-k="${k}" data-v="${v}" aria-pressed="${v === current}">${color ? html`<span class="dot"></span>` : extra || ''}${n}</button>`)}</div>${underneath}</div>`;
}
export const opsKind = () => [['', 'Todos', ic('layers', 'ic-s')]].concat(enabled().map(k => [k, NAMES[k], ic(IC_KIND[k], 'ic-s')]));
/* Qual streaming vale este mês: em Mídias, quantos dos filmes e das séries por ver estão em cada streaming: os da casa, também o que não tem nada da
   lista, e os outros que têm algum. Começa fechado; o toque numa linha mostra os títulos */
const toView = () => S.e.titulos.filter(t => isTV(t.tipo) && t.situacao === 'quero' && ref(t));
function streamsBill() {
  const m = new Map((S.e.streamings || []).filter(streamOn).map(n => [n, 0]));
  toView().forEach(t => new Set((t.onde || {}).assinatura || []).forEach(n => m.set(n, (m.get(n) || 0) + 1)));
  return [...m].map(([n, q]) => ({ n, q, casa: streamOn(n) })).sort((x, y) => y.q - x.q || y.casa - x.casa || PASTE.compare(x.n, y.n));
}
const STREAMS_OPEN = 'streams-aberto';
function streamsCard() {
  if (!hasStream() || !toView().length) return '';
  const total = toView().length, isOpen = closedList().has(STREAMS_OPEN);
  const inner = x => html`<span class="rot-ic">${ic('tv')}</span><span class="line-t"><b>${x.n}</b><small>${x.q ? `${x.q} de ${total} por ver` : 'Nada da sua lista'}${x.casa ? ' · a casa assina' : ''}</small></span>${x.q ? ic('chev', 'ic-s chev') : ''}`;
  const row = x => x.q ? html`<button type="button" class="line" data-a="stream-ver" data-v="${x.n}">${inner(x)}</button>` : html`<div class="line">${inner(x)}</div>`;
  return html`<section class="card streams${isOpen ? '' : ' folded'}" id="streams">${hdr('tv', 'Qual streaming vale este mês', STREAMS_OPEN, '', { aberta: isOpen })}<div class="streams-l">${streamsBill().map(row)}</div></section>`;
}
export function streamSheet(f) {
  const ts = toView().filter(t => ((t.onde || {}).assinatura || []).includes(f.nome)).sort((x, y) => PASTE.compare(x.nome, y.nome));
  return { titulo: f.nome, icone: 'tv', corpo: html`<p class="lead">${ts.length ? `${ts.length} de ${toView().length} por ver.` : 'Nada da sua lista.'}</p><ul class="headings">${ts.map(t => titleRow(t))}</ul>` };
}
export function searchScreen() {
  const b = S.busca, e = S.e, kinds = enabled(), isOpen = openFilters('odisseia-filtros');
  const kindOne = uniqueOnes() ? kinds[0] : kinds.length === 1 ? kinds[0] : kinds.includes(b.tipo) ? b.tipo : '';
  const cats = kindOne ? e.categorias[kindOne] || [] : [];
  const groups = [];
  const allItems = kinds.map((k, i) => i ? NAMES[k].toLowerCase() : NAMES[k]), kind = kinds.includes(b.tipo) ? b.tipo : '';
  // Todos os botões com o ícone da opção (ou o pontinho da cor), em colunas iguais
  const mini = n => ic(n, 'ic-s');
  if (kinds.length > 1) {
    groups.push({ html: groupFilter('tipo', 'layers', 'Tipo', opsKind(), kind), ativo: kind ? NAMES[kind] : '', todos: allItems.slice(0, -1).join(', ') + ' e ' + allItems[allItems.length - 1] });
  }
  const statusList = opsStatus();
  if (statusList.length > 1) {
    const ops = [['', 'Todas', mini('layers')], ...statusList.map(([k, n, i]) => [k, n, mini(i)])], on = statusList.find(([k]) => k === b.situacao);
    groups.push({ html: groupFilter('situacao', 'bookmark', 'Situação', ops, on ? on[0] : ''), ativo: on ? on[1] : '', todos: 'Todas as situações' });
  }
  if (kindOne) {
    const ops = [['', 'Todas', mini('layers')]].concat(cats.map(c => [c.id, c.nome, '', c.cor])).concat([['sem', 'Sem categoria', mini('x')]]);
    if (!cats.length) ops.push(['__criar', 'Criar categorias…', mini('plus')]);
    const cat = searchCat(), catTitle = cat === 'sem' ? 'Sem categoria' : ((cats.find(c => c.id === cat) || {}).nome || '');
    groups.push({ html: groupFilter('categoria', 'tag', 'Categoria', ops, cat), ativo: catTitle, todos: 'Todas as categorias' });
  }
  if (e.ajustes.quem && e.pessoas.length > 1) {
    const ops = [['', 'Todos', mini('layers')]].concat(e.pessoas.map(p => [p.id, p.nome.split(' ')[0], cronColor(p.id) ? '' : mini('user'), cronColor(p.id)]));
    const who = searchWho(), pName = ((e.pessoas.find(p => p.id === who) || {}).nome || '').split(' ')[0];
    groups.push({ html: groupFilter('quem', 'users', 'Quem', ops, who), ativo: pName, todos: 'Todas as pessoas' });
  }
  if (fitsNow()) {
    const ag = onlyNow();
    groups.push({ html: groupFilter('agora', 'tv', 'Onde assistir', [['', 'Todos', mini('layers')], ['1', 'Dá para ver agora', mini('play')]], ag ? '1' : ''), ativo: ag ? 'Dá para ver agora' : '', todos: 'Em todo lugar' });
  }
  if (hasAge() && tvOnly()) {
    const until = untilNow();
    groups.push({ html: groupFilter('ate', 'baby', 'Idade', [['', 'Todas', mini('layers')], ...opsAge()], until), ativo: until && (until === 'L' ? 'Livre' : `Até ${until} anos`), todos: 'Todas as idades' });
  }
  const ts = sortBy(filtered());
  let h = doMerge(top('Mídias'));
  if (e.nao_abriu) return doMerge(h, didNotOpenCard());
  h = doMerge(h, html`<section class="sbar"><div class="search-line"><label class="search">${ic('search')}<input id="b-text" type="search" placeholder="Procurar" aria-label="${searchFor()}" .value=${valorVivo(b.texto)} enterkeyhint="search" autocomplete="off"><kbd aria-hidden="true">/</kbd>${b.texto ? html`<button class="clear" data-a="b-limpar" aria-label="Limpar">${ic('x', 'ic-s')}</button>` : ''}</label>${FOLD_GROUPS}</div>
      <div class="upper-card"><button class="filters-h" tabindex="-1" data-a="filtros" aria-expanded="${isOpen}">${ic('sliders', 'ic-s')}<span>Filtros${isOpen ? '' : filtersSummary(groups)}</span>${ic('chev', 'ic-s arrow')}</button>
      <div class="sfiltros-chips" ?hidden=${!isOpen}>${groups.map(g => g.html)}</div>${ts.length ? rowsTop(ts) : ''}</div></section>`);
  h = doMerge(h, !b.texto && !S.sel ? streamsCard() : '');
  if (ts.length) return doMerge(h, selList(ts, { mais1: true, sits: true, comSit: true, id: 'resultado' }));
  // Sem nada para mostrar, o que houve e o próximo passo
  const [sentence, bt] = !e.titulos.length ? ['A lista está vazia.', html`<button class="btn new-button" data-a="adicionar">${ic('plus', 'ic-s')}Adicionar</button>`]
    : groups.some(g => g.ativo) ? ['Nenhum título com esses filtros.', html`<button class="btn out" data-a="b-limpar-filtros">${ic('x', 'ic-s')}Limpar os filtros</button>`]
      : ['Nada com esse nome. Tente outra palavra.', html`<button class="btn out" data-a="b-limpar">${ic('x', 'ic-s')}Limpar</button>`];
  return doMerge(h, card('resultado', 'list', 'Títulos', html`<p class="lead">${sentence}</p><div class="actions">${bt}</div>`, 'Títulos'));
}

/* ---------- Vistos: o que está salvo como visto (jogado), numa aba para cada tipo, com o filtro da categoria; o mais recente primeiro */
const MEASURE_UNIT = { serie: ['série', 'séries'], filme: ['filme', 'filmes'], jogo: ['jogo', 'jogos'], livro: ['livro', 'livros'] };
// A mesma ordem dos tipos em toda tela: Filmes, Séries, Jogos e Livros
export const WATCHED_ITEMS = [['filme', 'Filmes', 'film', 'Filmes vistos', 'Nenhum filme visto'], ['serie', 'Séries', 'tv', 'Séries vistas', 'Nenhuma série vista'], ['jogo', 'Jogos', 'gamepad', 'Jogos jogados', 'Nenhum jogo jogado'], ['livro', 'Livros', 'book-open', 'Livros lidos', 'Nenhum livro lido']];
export function watchedScreen() {
  if (S.e.nao_abriu) return chunks([top('Concluídos'), didNotOpenCard()]);
  const tabs = WATCHED_ITEMS.filter(([k]) => enabled().includes(k));
  const [tab, tabName, iconName, title, empty] = tabs.find(([k]) => k === S.hist) || tabs[0];
  const cats = S.e.categorias[tab] || [], allItems = S.e.titulos.filter(t => t.situacao === 'visto' && t.tipo === tab);
  const noCat = allItems.some(t => !catOf(t)), fc = S.vcat[tab] || '', target = noAccent(S.vtexto.trim());
  const f = fc === 'sem' ? (noCat ? 'sem' : '') : cats.some(c => c.id === fc) ? fc : '';
  const ts = sortBy(allItems.filter(t => (!f || (f === 'sem' ? !catOf(t) : t.categoria === f)) && (!target || hasName(t, target))));
  let h = doMerge(top('Concluídos'), tabs.length < 2 ? '' : tabBar(chunks(tabs.map(([k, n, i]) => html`<button role="tab" aria-selected="${tab === k}" class="${tab === k ? 'on' : ''}" data-a="hist" data-v="${k}">${ic(i, 'ic-s')}${n}</button>`))));
  if (!allItems.length) return doMerge(h, card('nada-visto', iconName, empty, html`<p class="lead">O que a casa ${tab === 'jogo' ? 'jogou' : tab === 'livro' ? 'leu' : 'viu'} aparece aqui.</p>
      <div class="actions"><button class="btn new-button" data-a="adicionar">${ic('plus', 'ic-s')}Adicionar</button></div>`, 'nada-visto'));
  // a categoria dentro do Filtros, que fecha (o aparelho lembra; fechado, a escolhida ao lado), e o Agrupar por logo embaixo. A categoria
  // numa caixa, como no Buscar e nos Filtros dos outros apps (sem as pílulas com a bolinha). O Procurar no alto, como em toda lista
  const vf = !openFilters('odisseia-vistos-filtros'), mini = n => ic(n, 'ic-s');
  const opsCat = [['', 'Todas', mini('layers')]].concat(cats.map(c => [c.id, c.nome, '', c.cor])).concat(cats.length && noCat ? [['sem', 'Sem categoria', mini('x')]] : []).concat(cats.length ? [] : [['__criar', 'Criar categorias…', mini('plus')]]);
  const activeCat = f === 'sem' ? 'Sem categoria' : ((cats.find(c => c.id === f) || {}).nome || '');
  const grCat = [{ html: groupFilter('vcat', 'tag', 'Categoria', opsCat, f), ativo: activeCat, todos: 'Todas as categorias' }];
  h = doMerge(h, html`<section class="sbar"><div class="search-line"><label class="search">${ic('search')}<input id="v-text" type="search" placeholder="Procurar" aria-label="${searchFor(tab)}" .value=${valorVivo(S.vtexto)} enterkeyhint="search" autocomplete="off"><kbd aria-hidden="true">/</kbd>${S.vtexto ? html`<button class="clear" data-a="v-limpar" aria-label="Limpar">${ic('x', 'ic-s')}</button>` : ''}</label>${FOLD_GROUPS}</div>
      <div class="upper-card"><button class="filters-h" id="watched-filters" tabindex="-1" data-a="vistos-filtros" aria-expanded="${!vf}">${ic('sliders', 'ic-s')}<span>Filtros${vf ? filtersSummary(grCat) : ''}</span>${ic('chev', 'ic-s arrow')}</button>
      <div class="sfiltros-chips" ?hidden=${vf}>${grCat[0].html}</div>${ts.length ? rowsTop(ts) : ''}</div></section>`);
  if (ts.length) return doMerge(h, selList(ts, { unidade: MEASURE_UNIT[tab], nome: tabName, icone: iconName, id: 'vistos', comData: true, semTipo: true }));
  const [sentence, a, labelText] = f ? ['Nenhum com essa categoria.', 'v-limpar-filtros', 'Limpar os filtros'] : ['Nada com esse nome. Tente outra palavra.', 'v-limpar', 'Limpar'];
  return doMerge(h, card('vistos', iconName, title, html`<p class="lead">${sentence}</p><div class="actions"><button class="btn out" data-a="${a}">${ic('x', 'ic-s')}${labelText}</button></div>`, 'vistos-' + tab));
}
