/* A linha e a capa de um título nas listas. */
import { S, STATUS, KIND, isGame, statusN } from "../core/state.js";
import { colorStyle, tagCat, tagCatTap } from "../core/theme.js";
import { personColor, durationLen, ep, stillMissing, todayISO, initial, enabled, hasStopped, person, plural, canNext, playTime, timeTxt } from "../helpers/format.js";
import { staysQuiet } from "../screens/home.js";
import { waits, statusTap } from "../screens/title-sheet.js";
import { attrs, asText, html, nothing, chunks } from "../shared/lit.js";
import { stashes } from "./fields.js";
import { capa, capaAbre, capaUrl, badge } from "./header.js";
import { stored, ic } from "./icons.js";

// Com mais gente que o lugar (max), as duas primeiras e «+N» (os nomes no title)
export const nameOf = i => (person(i) || {}).nome || i;
const avs = (ids, max = 4) => {
  if (!ids || !ids.length || !S.e.ajustes.quem) return '';
  const v = ids.length > max ? ids.slice(0, 2) : ids, r = ids.slice(v.length);
  return html`<span class="people-mini">${v.map(i => html`<span class="av" style="${colorStyle(personColor(i))}" title="${nameOf(i)}">${initial(i)}</span>`)}${r.length ? html`<span class="av more-screen" title="${r.map(nameOf).join(', ')}">+${r.length}</span>` : ''}</span>`;
};

export const inProgress = t => t.tipo === 'serie' && t.situacao === 'quero' && !!hasStopped(t).temp;
// Lendo é um livro em Quero ler com a página posta
export const readingBook = t => t.tipo === 'livro' && t.situacao === 'quero' && !!t.pagina;
export const playingGame = t => t.tipo === 'jogo' && t.situacao === 'quero' && !!t.jogando;  // Jogando (como o Lendo)
export const followingGame = t => t.tipo === 'jogo' && t.situacao === 'quero' && !!t.acompanhando;  // Zerado, aguardando atualizações/expansões
export const pageTxt = t => `página ${t.pagina}` + (t.paginas ? ` de ${t.paginas}` : '');  // só em Lendo (com a página)
export const bookSource = t => t.gb ? ['do', 'Google Books'] : t.ol ? ['da', 'Open Library'] : ['da', 'BrasilAPI'];
export const catOf = t => (S.e.categorias[t.tipo] || []).find(c => c.id === t.categoria);
// semTipo (os Concluídos, uma aba por tipo): sem repetir Filme, Série, Jogo e Livro em toda linha
function meta(t, noKind) {
  const p = [];
  if (inProgress(t)) {
    p.push(`parou em ${ep(hasStopped(t).temp, hasStopped(t).ep)}`);
    const f = stillMissing(t);
    if (f) p.push(`faltam ${f}`);
  } else if (t.tipo === 'serie') {
    if (!noKind) p.push('Série');
    if (t.temporadas.length) p.push(plural(t.temporadas.length, 'temporada', 'temporadas'));
    if (t.ano) p.push(t.ano);
  } else if (t.tipo === 'livro') {
    if (readingBook(t)) p.push(pageTxt(t)); else if (!noKind) p.push('Livro');
    if ((t.autores || []).length) p.push(t.autores[0]);
    if (t.ano) p.push(t.ano);
  } else if (t.tipo === 'jogo') {
    if (playingGame(t) || followingGame(t)) p.push(playingGame(t) ? 'Jogando' : 'Acompanhando'); else if (!noKind) p.push('Jogo');
    if (playTime(t)) p.push('cerca de ' + timeTxt(playTime(t), true).replace(' ', '\u00a0'));
    if (t.ano) p.push(t.ano);
    if (t.plataforma || (t.plataformas || []).length) p.push(t.plataforma || t.plataformas.slice(0, 2).join(', '));  // A escolhida, se houver
  } else {
    if (!noKind) p.push('Filme');
    if (t.duracao) p.push(durationLen(t.duracao));
    if (t.ano) p.push(t.ano);
  }
  return p.join(' · ');
}
// Quando a casa viu, jogou ou leu, nos Concluídos
export const brDate = iso => new Date(String(iso).slice(0, 10) + 'T12:00:00').toLocaleDateString('pt-BR');
export const watchedAt = t => t.visto_em ? `${statusN(t.tipo, 'visto').toLowerCase()} em ${brDate(t.visto_em)}` : '';
// O nome e quem na linha de cima; embaixo, o tipo, a duração, o ano e a categoria na cor dela. sel: o Selecionar (um toque marca); lado: o
// tipo do que já foi marcado (os outros ficam de fora). As bolinhas de quem seguem no fim da linha do nome; onde a coluna é estreita (o
// celular com o botão do episódio, a coluna do computador), descem para o fim da linha de baixo, e o nome fica com a linha inteira (o .t-g
// do styles.css). Na Lista, a categoria é o pontinho da cor (nenhum no agrupado por categoria). comSit: o que já foi visto diz isso (o
// Buscar)
/* O que está em Quero e já saiu começa num toque: Jogando, Lendo ou, num filme, Visto (sem guardar o que foi concluído, não). A série já tem o do
   próximo episódio */
function statusShortcut(t) {
  if (!staysQuiet(t) || (t.data && t.data > todayISO())) return null;
  return t.tipo === 'jogo' ? ['jogando', 'play', 'Jogando'] : t.tipo === 'livro' ? ['lendo', 'book-open', 'Lendo'] : t.tipo === 'filme' && stashes() ? ['visto', 'visto', 'Visto'] : null;
}
/* O que vai sair do streaming da casa, com o nome dele: «sai» sozinho, aqui, é a estreia */
export const willLeave = t => { const s = t.situacao === 'quero' && (S.e.saem || {})[t.id], n = s ? Math.round((Date.parse(s.dia) - Date.parse(todayISO())) / 864e5) : -1; return n < 0 ? null : { n, onde: s.onde, dia: s.dia }; };
export const leaveTxt = (t, withDay) => { const s = willLeave(t); return !s ? '' : html`<span class="t-out">${ic('hourglass', 'ic-s')}<span>${s.onde}: sai ${s.n < 1 ? 'hoje' : s.n === 1 ? 'amanhã' : `em ${s.n} dias`}${withDay && s.n ? `, ${brDate(s.dia)}` : ''}</span></span>`; };
export function titleRow(t, opts = {}) {
  const sel = opts.sel, marked = sel && sel.has(t.id), outside = sel && opts.lado && t.tipo !== opts.lado, c = catOf(t);
  const tag = opts.catToque && !sel ? tagCatTap(c, t.id) : c ? tagCat(c) : '';
  const s = !sel && opts.mais1 && canNext(t), st = !sel && !s && opts.sits ? statusTap(t) : '', at = !sel && opts.mais1 && !s && !opts.sits && statusShortcut(t);
  const brand = sel ? html`<span class="brand-mark${marked ? ' on' : ''}">${ic('check', 'ic-s')}</span>` : '';
  const action = { 'data-a': sel ? 'sel-marcar' : 'abrir', 'data-id': t.id, disabled: !!outside, 'aria-pressed': sel ? !!marked : null };
  const more = s ? html`<button class="plus-one" data-a="proximo" data-id="${t.id}" data-t="${s[0]}" data-e="${s[1]}" ${attrs(waits(t.id))} aria-label="Vi o ${ep(s[0], s[1])}">${ic('check', 'ic-s')}${ep(s[0], s[1])}</button>`
    : st || !at ? st : html`<button class="plus-one" data-a="sit" data-id="${t.id}" data-v="${at[0]}" aria-label="${at[2]}: ${t.nome}">${ic(at[1], 'ic-s')}${at[2]}</button>`;
  const done = opts.comSit && t.situacao === 'visto' ? statusN(t.tipo, 'visto') : '';
  if (opts.curta) {
    return html`<li class="line-heading short${outside ? ' outside' : ''}"><button class="heading" ${attrs(action)}>${brand}<span class="t-txt"><span class="t-l1">${c && !opts.porCat ? html`<span class="cat-dot" style="${colorStyle(c.cor)}" title="${c.nome}"></span><span class="sr-only">${c.nome}</span>` : ''}<b>${t.nome}</b>${done ? html`<span class="t-watched" title="${done}">${ic('visto', 'ic-s')}<span class="sr-only">${done}</span></span>` : ''}${t.ano ? html`<small class="year">${t.ano}</small>` : ''}${avs(t.quem, 2)}</span></span></button>${more}</li>`;
  }
  const low = opts.sub != null ? opts.sub
    : chunks([leaveTxt(t), done ? html`<span class="t-watched">${ic('visto', 'ic-s')}${done}</span>` : '', [meta(t, opts.semTipo), opts.comData ? watchedAt(t) : ''].filter(Boolean).join(' · ')]);
  return html`<li class="line-heading${outside ? ' outside' : ''}"><button class="heading" ${attrs(action)}>${brand}${capa(t)}<span class="t-txt"><span class="t-g"><b>${t.nome}</b>${avs(t.quem)}
      <span class="t-b"><small class="${opts.dest ? 'dest' : ''}">${low}</small>${opts.sub != null ? '' : tag}</span></span></span></button>${more}</li>`;
}
// Em cima da lista, Capas ou Lista (o aparelho lembra) e o Selecionar, como no InventarIA (marcar vários e Alterar, com o Desfazer). Uma seleção é
// de um tipo só. Os grupos na ordem das categorias (Sem categoria no fim) ou dos gêneros (o primeiro de cada título, em ordem alfabética; Sem gênero
// no fim)
export function groups(ts, ag) {
  const m = new Map();
  for (const t of ts) {
    const c = ag === 'categoria' ? catOf(t) : null, k = ag === 'categoria' ? (c ? c.id : '') : (t.generos[0] || '');
    if (!m.has(k)) m.set(k, { k, c, nome: k ? (c ? c.nome : k) : ag === 'categoria' ? 'Sem categoria' : 'Sem gênero', ts: [] });
    m.get(k).ts.push(t);
  }
  const order = ag === 'categoria' ? Object.values(S.e.categorias).flat().map(c => c.id) : [];
  return [...m.values()].sort((a, b) => (!a.k) - (!b.k) || (ag === 'categoria' ? order.indexOf(a.k) - order.indexOf(b.k) : a.nome.localeCompare(b.nome, 'pt-BR')));
}
/* No computador, o Ver como › Capas é uma parede de capas, a peça do Adicionar (.posters), com o próximo episódio ou a situação num botão em cima
   da capa */
export function posterTit(t, o) {
  const sel = o.sel, marked = sel && sel.has(t.id), outside = sel && o.lado && t.tipo !== o.lado, s = !sel && o.mais1 && canNext(t);
  const bt = s ? html`<button class="poster-bt poster-ep" data-a="proximo" data-id="${t.id}" data-t="${s[0]}" data-e="${s[1]}" ${attrs(waits(t.id))} aria-label="Vi o ${ep(s[0], s[1])} de ${t.nome}">${ic('check', 'ic-s')}${ep(s[0], s[1])}</button>` : !sel && o.sits ? statusTap(t, true) : '';
  return html`<li class="poster${outside ? ' outside' : ''}"><div class="poster-board"><button class="poster-cover" data-a="${sel ? 'sel-marcar' : 'abrir'}" data-id="${t.id}" ?disabled=${outside} aria-pressed=${sel ? !!marked : nothing} aria-label="${t.nome}${!sel && o.comSit && t.situacao === 'visto' ? `, ${statusN(t.tipo, 'visto')}` : ''}">${capaAbre(capaUrl(t))
    ? html`<img src="${capaUrl(t)}" data-ic="${KIND[t.tipo][1]}" alt="" width="120" height="180" loading="lazy" decoding="async">` : html`<span class="poster-none">${ic(KIND[t.tipo][1])}</span>`}
        ${sel ? html`<span class="brand-mark${marked ? ' on' : ''}">${ic('check', 'ic-s')}</span>` : o.comSit && t.situacao === 'visto' ? html`<span class="poster-status">${ic('visto', 'ic-s')}${statusN(t.tipo, 'visto')}</span>` : ''}${badge(t)}</button>${bt ? html`<span class="poster-actions">${bt}</span>` : ''}</div>
      <b class="poster-name">${t.nome}</b>${leaveTxt(t)}<small>${[meta(t, o.semTipo), o.comData ? watchedAt(t) : ''].filter(Boolean).join(' · ')}</small>${avs(t.quem)}${sel ? '' : tagCatTap(catOf(t), t.id)}</li>`;
}
/* O Ordenar por, embaixo do Agrupar por, em Mídias e nos Concluídos (lá, o primeiro é a data em que viu). O toque no escolhido inverte a ordem (a
   seta diz qual). A Duração só com filmes na lista; o que não tem o dado fica no fim, nas duas ordens */
export const SORT_ORDERS = { data: ['', 'clock', 'mais novos primeiro', 'mais antigos primeiro'], nome: ['Nome', 'texto', 'de A a Z', 'de Z a A'],
  ano: ['Ano', 'calendar', 'mais novos primeiro', 'mais antigos primeiro'], duracao: ['Duração', 'hourglass', 'mais curtos primeiro', 'mais longos primeiro'] };
export const PASTE = new Intl.Collator('pt-BR', { numeric: true, sensitivity: 'base' });
export const sortKey = () => S.tela === 'vistos' ? 'odisseia-ordenar-vistos' : 'odisseia-ordenar';
const sortDuration = t => t.tipo === 'jogo' ? playTime(t) : t.duracao;
export const ordOps = ts => Object.keys(SORT_ORDERS).filter(k => k !== 'duracao' || ts.some(sortDuration));
export function orderNow(ts) {
  const [k, inv] = (stored(sortKey()) || 'data').split('-');
  return ordOps(ts).includes(k) ? { k, inv: !!inv } : { k: 'data', inv: false };
}
export function sortBy(ts) {
  const { k, inv } = orderNow(ts), field = k !== 'data' ? k : S.tela === 'vistos' ? 'visto_em' : 'criado', v = t => k === 'duracao' ? sortDuration(t) : t[field];
  const dir = (k === 'data' || k === 'ano' ? -1 : 1) * (inv ? -1 : 1);
  return ts.toSorted((a, b) => !v(a) - !v(b) || dir * PASTE.compare(v(a) || '', v(b) || '') || PASTE.compare(a.nome, b.nome));
}

/* ---------- as janelas: Adicionar e o título aberto */
// O Adicionar abre nas listas prontas do TMDB (Em alta, Mais populares, Mais bem avaliados, Estreias) e mostra as capas em grade; em cada capa,
// Quero ver (o marcador) e Já vi (o visto, que numa série marca até o último episódio que saiu), sem sair da janela. Tocar na capa abre o título (e,
// fora da lista, põe como Quero ver); uma coleção abre os filmes dela.
const ALL_LISTS = [['alta', 'Em alta', 'zap'], ['populares', 'Mais populares', 'users'], ['avaliados', 'Mais bem avaliados', 'star'], ['colecoes', 'Coleções', 'layers'], ['estreias', 'Estreias', 'calendar']];
const GAME_LISTS = { populares: 'Mais jogados', estreias: 'Lançamentos' };
// as Coleções com os filmes (fora de Séries e de Jogos) ou com os jogos (em Tudo e em Jogos)
export const allLists = () => {
  const t = S.add.tipo, l = enabled();
  return ALL_LISTS.filter(([k]) => k !== 'colecoes' || (l.includes('filme') && (t === '' || t === 'filme')) || (l.includes('jogo') && (t === '' || t === 'jogo')))
    .map(([k, n, i]) => [k, t === 'jogo' && GAME_LISTS[k] || n, i]);
};
export function poster(r, i, o) {
  // o que ainda não saiu (um filme da coleção, uma estreia futura) não tem o Já vi
  const col = r.tipo === 'colecao' || r.tipo === 'colecao_jogos', status = r.situacao && [statusN(r.tipo, r.situacao), STATUS[r.situacao][1]], hasLeft = r.saiu !== false && !(r.data && r.data > todayISO());
  const jg = isGame(r), lv = r.tipo === 'livro', wants = lv ? 'Quero ler' : jg ? 'Quero jogar' : 'Quero ver', vi = lv ? 'Já li' : jg ? 'Já joguei' : 'Já vi';
  const src = r.capa ? `api/img/${lv ? `ol_M/${r.capa}.jpg` : jg ? `t_cover_big/${r.capa}.jpg` : 'w185' + r.capa}` : '';
  const img = capaAbre(src) ? html`<img src="${src}" data-ic="${KIND[r.tipo][1]}" alt="" width="120" height="180" loading="lazy" decoding="async">` : html`<span class="poster-none">${ic(KIND[r.tipo][1])}</span>`;
  const meta = [r.ano, col ? 'Coleção' : lv && (r.autores || []).length ? r.autores[0] : KIND[r.tipo][0], hasLeft ? '' : (r.data ? 'sai em ' + new Date(r.data + 'T12:00:00').toLocaleDateString('pt-BR') : 'sem data')].filter(Boolean).join(' · ');
  return html`<li class="poster${r.situacao === 'visto' ? ' completed' : ''}"><div class="poster-board"><button class="poster-cover" data-a="cz-abrir" data-o="${o}" data-i="${i}" aria-label="${r.nome}${status ? `, ${status[0]}` : col ? ', Coleção' : ''}">${img}
        ${status ? html`<span class="poster-status">${ic(status[1], 'ic-s')}${status[0]}</span>` : col ? html`<span class="poster-status">${ic('layers', 'ic-s')}Coleção</span>` : ''}</button>
      ${col ? html`<span class="poster-actions">${r.situacao ? '' : html`<button class="poster-bt" data-a="cz-col-todos" data-v="quero" data-o="${o}" data-i="${i}" aria-label="${wants} todos de ${r.nome}">${ic('bookmark', 'ic-s')}</button>`}
        ${r.situacao === 'visto' || !stashes() ? '' : html`<button class="poster-bt seen" data-a="cz-col-todos" data-v="visto" data-o="${o}" data-i="${i}" aria-label="${vi} todos de ${r.nome}">${ic('check', 'ic-s')}</button>`}</span>`
    : html`<span class="poster-actions">${r.ja && r.situacao !== 'quero' ? '' : html`<button class="poster-bt" data-a="cz-quero" data-o="${o}" data-i="${i}" aria-pressed="${!!r.ja}" aria-label="${r.ja ? `Tirar do ${wants}: ${asText(r.nome)}` : `${wants} ${asText(r.nome)}`}">${ic('bookmark', 'ic-s')}</button>`}
        ${r.situacao === 'visto' || !hasLeft || !stashes() ? '' : html`<button class="poster-bt seen" data-a="cz-visto" data-o="${o}" data-i="${i}" aria-label="${vi} ${r.nome}">${ic('check', 'ic-s')}</button>`}</span>`}</div>
      <b class="poster-name">${r.nome}</b><small>${meta}</small>
      ${(r.tipo === 'filme' || r.tipo === 'jogo') && r.colecao && o !== 'col' ? html`<button class="poster-col" data-a="cz-colecao" data-id="${r.colecao.id}" data-j=${jg ? '1' : nothing}>${ic('layers', 'ic-s')}Coleção</button>` : ''}
      ${o === 'col' && r.ja && S.e.titulos.some(t => t.id === r.ja) ? tagCatTap(catOf(S.e.titulos.find(t => t.id === r.ja)), r.ja) : ''}</li>`;
}
