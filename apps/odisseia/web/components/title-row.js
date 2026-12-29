/* A linha e a capa de um título nas listas. */
import { S, SIT, TIPO, ehJogo, sitN } from "../core/state.js";
import { estiloCor, tagCat, tagCatToque } from "../core/theme.js";
import { corPessoa, duracao, ep, faltam, hojeISO, inicial, ligados, parou, pessoa, plural, podeProximo, tempoJogo, tempoTxt } from "../helpers/format.js";
import { quieto } from "../screens/home.js";
import { espera, sitToque } from "../screens/title-sheet.js";
import { attrs, emTexto, html, nothing, pedacos } from "../shared/lit.js";
import { guarda } from "./fields.js";
import { capa, capaAbre, capaUrl, selo } from "./header.js";
import { guardada, ic } from "./icons.js";

// Com mais gente que o lugar (max), as duas primeiras e «+N» (os nomes no title)
export const nomeDe = i => (pessoa(i) || {}).nome || i;
const avs = (ids, max = 4) => {
  if (!ids || !ids.length || !S.e.ajustes.quem) return '';
  const v = ids.length > max ? ids.slice(0, 2) : ids, r = ids.slice(v.length);
  return html`<span class="pessoas-mini">${v.map(i => html`<span class="av" style="${estiloCor(corPessoa(i))}" title="${nomeDe(i)}">${inicial(i)}</span>`)}${r.length ? html`<span class="av mais" title="${r.map(nomeDe).join(', ')}">+${r.length}</span>` : ''}</span>`;
};

export const emAndamento = t => t.tipo === 'serie' && t.situacao === 'quero' && !!parou(t).temp;
// Lendo é um livro em Quero ler com a página posta
export const lendoLivro = t => t.tipo === 'livro' && t.situacao === 'quero' && !!t.pagina;
export const jogandoJogo = t => t.tipo === 'jogo' && t.situacao === 'quero' && !!t.jogando;  // Jogando (como o Lendo)
export const acompanhandoJogo = t => t.tipo === 'jogo' && t.situacao === 'quero' && !!t.acompanhando;  // Zerado, aguardando atualizações/expansões
export const paginaTxt = t => `página ${t.pagina}` + (t.paginas ? ` de ${t.paginas}` : '');  // só em Lendo (com a página)
export const fonteLivro = t => t.gb ? ['do', 'Google Books'] : t.ol ? ['da', 'Open Library'] : ['da', 'BrasilAPI'];
export const catDe = t => (S.e.categorias[t.tipo] || []).find(c => c.id === t.categoria);
// semTipo (os Concluídos, uma aba por tipo): sem repetir Filme, Série, Jogo e Livro em toda linha
function meta(t, semTipo) {
  const p = [];
  if (emAndamento(t)) {
    p.push(`parou em ${ep(parou(t).temp, parou(t).ep)}`);
    const f = faltam(t);
    if (f) p.push(`faltam ${f}`);
  } else if (t.tipo === 'serie') {
    if (!semTipo) p.push('Série');
    if (t.temporadas.length) p.push(plural(t.temporadas.length, 'temporada', 'temporadas'));
    if (t.ano) p.push(t.ano);
  } else if (t.tipo === 'livro') {
    if (lendoLivro(t)) p.push(paginaTxt(t)); else if (!semTipo) p.push('Livro');
    if ((t.autores || []).length) p.push(t.autores[0]);
    if (t.ano) p.push(t.ano);
  } else if (t.tipo === 'jogo') {
    if (jogandoJogo(t) || acompanhandoJogo(t)) p.push(jogandoJogo(t) ? 'Jogando' : 'Acompanhando'); else if (!semTipo) p.push('Jogo');
    if (tempoJogo(t)) p.push('cerca de ' + tempoTxt(tempoJogo(t), true).replace(' ', '\u00a0'));
    if (t.ano) p.push(t.ano);
    if (t.plataforma || (t.plataformas || []).length) p.push(t.plataforma || t.plataformas.slice(0, 2).join(', '));  // A escolhida, se houver
  } else {
    if (!semTipo) p.push('Filme');
    if (t.duracao) p.push(duracao(t.duracao));
    if (t.ano) p.push(t.ano);
  }
  return p.join(' · ');
}
// Quando a casa viu, jogou ou leu, nos Concluídos
export const dataBR = iso => new Date(String(iso).slice(0, 10) + 'T12:00:00').toLocaleDateString('pt-BR');
export const vistoEm = t => t.visto_em ? `${sitN(t.tipo, 'visto').toLowerCase()} em ${dataBR(t.visto_em)}` : '';
// O nome e quem na linha de cima; embaixo, o tipo, a duração, o ano e a categoria na cor dela. sel: o Selecionar (um toque marca); lado: o
// tipo do que já foi marcado (os outros ficam de fora). As bolinhas de quem seguem no fim da linha do nome; onde a coluna é estreita (o
// celular com o botão do episódio, a coluna do computador), descem para o fim da linha de baixo, e o nome fica com a linha inteira (o .t-g
// do styles.css). Na Lista, a categoria é o pontinho da cor (nenhum no agrupado por categoria). comSit: o que já foi visto diz isso (o
// Buscar)
/* O que está em Quero e já saiu começa num toque: Jogando, Lendo ou, num filme, Visto (sem guardar o que foi concluído, não). A série já tem o do
   próximo episódio */
function atalhoSit(t) {
  if (!quieto(t) || (t.data && t.data > hojeISO())) return null;
  return t.tipo === 'jogo' ? ['jogando', 'play', 'Jogando'] : t.tipo === 'livro' ? ['lendo', 'book-open', 'Lendo'] : t.tipo === 'filme' && guarda() ? ['visto', 'visto', 'Visto'] : null;
}
/* O que vai sair do streaming da casa, com o nome dele: «sai» sozinho, aqui, é a estreia */
export const vaiSair = t => { const s = t.situacao === 'quero' && (S.e.saem || {})[t.id], n = s ? Math.round((Date.parse(s.dia) - Date.parse(hojeISO())) / 864e5) : -1; return n < 0 ? null : { n, onde: s.onde, dia: s.dia }; };
export const saiTxt = (t, comDia) => { const s = vaiSair(t); return !s ? '' : html`<span class="t-sai">${ic('hourglass', 'ic-s')}<span>${s.onde}: sai ${s.n < 1 ? 'hoje' : s.n === 1 ? 'amanhã' : `em ${s.n} dias`}${comDia && s.n ? `, ${dataBR(s.dia)}` : ''}</span></span>`; };
export function linhaTit(t, opts = {}) {
  const sel = opts.sel, marcado = sel && sel.has(t.id), fora = sel && opts.lado && t.tipo !== opts.lado, c = catDe(t);
  const tag = opts.catToque && !sel ? tagCatToque(c, t.id) : c ? tagCat(c) : '';
  const s = !sel && opts.mais1 && podeProximo(t), st = !sel && !s && opts.sits ? sitToque(t) : '', at = !sel && opts.mais1 && !s && !opts.sits && atalhoSit(t);
  const marca = sel ? html`<span class="marca${marcado ? ' on' : ''}">${ic('check', 'ic-s')}</span>` : '';
  const acao = { 'data-a': sel ? 'sel-marcar' : 'abrir', 'data-id': t.id, disabled: !!fora, 'aria-pressed': sel ? !!marcado : null };
  const mais = s ? html`<button class="mais1" data-a="proximo" data-id="${t.id}" data-t="${s[0]}" data-e="${s[1]}" ${attrs(espera(t.id))} aria-label="Vi o ${ep(s[0], s[1])}">${ic('check', 'ic-s')}${ep(s[0], s[1])}</button>`
    : st || !at ? st : html`<button class="mais1" data-a="sit" data-id="${t.id}" data-v="${at[0]}" aria-label="${at[2]}: ${t.nome}">${ic(at[1], 'ic-s')}${at[2]}</button>`;
  const feito = opts.comSit && t.situacao === 'visto' ? sitN(t.tipo, 'visto') : '';
  if (opts.curta) {
    return html`<li class="linha-tit curta${fora ? ' fora' : ''}"><button class="tit" ${attrs(acao)}>${marca}<span class="t-txt"><span class="t-l1">${c && !opts.porCat ? html`<span class="cat-dot" style="${estiloCor(c.cor)}" title="${c.nome}"></span><span class="sr-only">${c.nome}</span>` : ''}<b>${t.nome}</b>${feito ? html`<span class="t-visto" title="${feito}">${ic('visto', 'ic-s')}<span class="sr-only">${feito}</span></span>` : ''}${t.ano ? html`<small class="ano">${t.ano}</small>` : ''}${avs(t.quem, 2)}</span></span></button>${mais}</li>`;
  }
  const baixo = opts.sub != null ? opts.sub
    : pedacos([saiTxt(t), feito ? html`<span class="t-visto">${ic('visto', 'ic-s')}${feito}</span>` : '', [meta(t, opts.semTipo), opts.comData ? vistoEm(t) : ''].filter(Boolean).join(' · ')]);
  return html`<li class="linha-tit${fora ? ' fora' : ''}"><button class="tit" ${attrs(acao)}>${marca}${capa(t)}<span class="t-txt"><span class="t-g"><b>${t.nome}</b>${avs(t.quem)}
      <span class="t-b"><small class="${opts.dest ? 'dest' : ''}">${baixo}</small>${opts.sub != null ? '' : tag}</span></span></span></button>${mais}</li>`;
}
// Em cima da lista, Capas ou Lista (o aparelho lembra) e o Selecionar, como no InventarIA (marcar vários e Alterar, com o Desfazer). Uma seleção é
// de um tipo só. Os grupos na ordem das categorias (Sem categoria no fim) ou dos gêneros (o primeiro de cada título, em ordem alfabética; Sem gênero
// no fim)
export function grupos(ts, ag) {
  const m = new Map();
  for (const t of ts) {
    const c = ag === 'categoria' ? catDe(t) : null, k = ag === 'categoria' ? (c ? c.id : '') : (t.generos[0] || '');
    if (!m.has(k)) m.set(k, { k, c, nome: k ? (c ? c.nome : k) : ag === 'categoria' ? 'Sem categoria' : 'Sem gênero', ts: [] });
    m.get(k).ts.push(t);
  }
  const ordem = ag === 'categoria' ? Object.values(S.e.categorias).flat().map(c => c.id) : [];
  return [...m.values()].sort((a, b) => (!a.k) - (!b.k) || (ag === 'categoria' ? ordem.indexOf(a.k) - ordem.indexOf(b.k) : a.nome.localeCompare(b.nome, 'pt-BR')));
}
/* No computador, o Ver como › Capas é uma parede de capas, a peça do Adicionar (.cartazes), com o próximo episódio ou a situação num botão em cima
   da capa */
export function cartazTit(t, o) {
  const sel = o.sel, marcado = sel && sel.has(t.id), fora = sel && o.lado && t.tipo !== o.lado, s = !sel && o.mais1 && podeProximo(t);
  const bt = s ? html`<button class="cz-bt cz-ep" data-a="proximo" data-id="${t.id}" data-t="${s[0]}" data-e="${s[1]}" ${attrs(espera(t.id))} aria-label="Vi o ${ep(s[0], s[1])} de ${t.nome}">${ic('check', 'ic-s')}${ep(s[0], s[1])}</button>` : !sel && o.sits ? sitToque(t, true) : '';
  return html`<li class="cz${fora ? ' fora' : ''}"><div class="cz-quadro"><button class="cz-capa" data-a="${sel ? 'sel-marcar' : 'abrir'}" data-id="${t.id}" ?disabled=${fora} aria-pressed=${sel ? !!marcado : nothing} aria-label="${t.nome}${!sel && o.comSit && t.situacao === 'visto' ? `, ${sitN(t.tipo, 'visto')}` : ''}">${capaAbre(capaUrl(t))
    ? html`<img src="${capaUrl(t)}" data-ic="${TIPO[t.tipo][1]}" alt="" width="120" height="180" loading="lazy" decoding="async">` : html`<span class="cz-sem">${ic(TIPO[t.tipo][1])}</span>`}
        ${sel ? html`<span class="marca${marcado ? ' on' : ''}">${ic('check', 'ic-s')}</span>` : o.comSit && t.situacao === 'visto' ? html`<span class="cz-sit">${ic('visto', 'ic-s')}${sitN(t.tipo, 'visto')}</span>` : ''}${selo(t)}</button>${bt ? html`<span class="cz-acoes">${bt}</span>` : ''}</div>
      <b class="cz-nome">${t.nome}</b>${saiTxt(t)}<small>${[meta(t, o.semTipo), o.comData ? vistoEm(t) : ''].filter(Boolean).join(' · ')}</small>${avs(t.quem)}${sel ? '' : tagCatToque(catDe(t), t.id)}</li>`;
}
/* O Ordenar por, embaixo do Agrupar por, em Mídias e nos Concluídos (lá, o primeiro é a data em que viu). O toque no escolhido inverte a ordem (a
   seta diz qual). A Duração só com filmes na lista; o que não tem o dado fica no fim, nas duas ordens */
export const ORDENS = { data: ['', 'clock', 'mais novos primeiro', 'mais antigos primeiro'], nome: ['Nome', 'texto', 'de A a Z', 'de Z a A'],
  ano: ['Ano', 'calendar', 'mais novos primeiro', 'mais antigos primeiro'], duracao: ['Duração', 'hourglass', 'mais curtos primeiro', 'mais longos primeiro'] };
export const COLAR = new Intl.Collator('pt-BR', { numeric: true, sensitivity: 'base' });
export const ordChave = () => S.tela === 'vistos' ? 'odisseia-ordenar-vistos' : 'odisseia-ordenar';
const ordDura = t => t.tipo === 'jogo' ? tempoJogo(t) : t.duracao;
export const ordOps = ts => Object.keys(ORDENS).filter(k => k !== 'duracao' || ts.some(ordDura));
export function ordemAgora(ts) {
  const [k, inv] = (guardada(ordChave()) || 'data').split('-');
  return ordOps(ts).includes(k) ? { k, inv: !!inv } : { k: 'data', inv: false };
}
export function ordenarPor(ts) {
  const { k, inv } = ordemAgora(ts), campo = k !== 'data' ? k : S.tela === 'vistos' ? 'visto_em' : 'criado', v = t => k === 'duracao' ? ordDura(t) : t[campo];
  const dir = (k === 'data' || k === 'ano' ? -1 : 1) * (inv ? -1 : 1);
  return ts.toSorted((a, b) => !v(a) - !v(b) || dir * COLAR.compare(v(a) || '', v(b) || '') || COLAR.compare(a.nome, b.nome));
}

/* ---------- as janelas: Adicionar e o título aberto */
// O Adicionar abre nas listas prontas do TMDB (Em alta, Mais populares, Mais bem avaliados, Estreias) e mostra as capas em grade; em cada capa,
// Quero ver (o marcador) e Já vi (o visto, que numa série marca até o último episódio que saiu), sem sair da janela. Tocar na capa abre o título (e,
// fora da lista, põe como Quero ver); uma coleção abre os filmes dela.
const LISTAS = [['alta', 'Em alta', 'zap'], ['populares', 'Mais populares', 'users'], ['avaliados', 'Mais bem avaliados', 'star'], ['colecoes', 'Coleções', 'layers'], ['estreias', 'Estreias', 'calendar']];
const LISTAS_JOGO = { populares: 'Mais jogados', estreias: 'Lançamentos' };
// as Coleções com os filmes (fora de Séries e de Jogos) ou com os jogos (em Tudo e em Jogos)
export const listas = () => {
  const t = S.add.tipo, l = ligados();
  return LISTAS.filter(([k]) => k !== 'colecoes' || (l.includes('filme') && (t === '' || t === 'filme')) || (l.includes('jogo') && (t === '' || t === 'jogo')))
    .map(([k, n, i]) => [k, t === 'jogo' && LISTAS_JOGO[k] || n, i]);
};
export function cartaz(r, i, o) {
  // o que ainda não saiu (um filme da coleção, uma estreia futura) não tem o Já vi
  const col = r.tipo === 'colecao' || r.tipo === 'colecao_jogos', sit = r.situacao && [sitN(r.tipo, r.situacao), SIT[r.situacao][1]], saiu = r.saiu !== false && !(r.data && r.data > hojeISO());
  const jg = ehJogo(r), lv = r.tipo === 'livro', quer = lv ? 'Quero ler' : jg ? 'Quero jogar' : 'Quero ver', vi = lv ? 'Já li' : jg ? 'Já joguei' : 'Já vi';
  const src = r.capa ? `api/img/${lv ? `ol_M/${r.capa}.jpg` : jg ? `t_cover_big/${r.capa}.jpg` : 'w185' + r.capa}` : '';
  const img = capaAbre(src) ? html`<img src="${src}" data-ic="${TIPO[r.tipo][1]}" alt="" width="120" height="180" loading="lazy" decoding="async">` : html`<span class="cz-sem">${ic(TIPO[r.tipo][1])}</span>`;
  const meta = [r.ano, col ? 'Coleção' : lv && (r.autores || []).length ? r.autores[0] : TIPO[r.tipo][0], saiu ? '' : (r.data ? 'sai em ' + new Date(r.data + 'T12:00:00').toLocaleDateString('pt-BR') : 'sem data')].filter(Boolean).join(' · ');
  return html`<li class="cz${r.situacao === 'visto' ? ' feito' : ''}"><div class="cz-quadro"><button class="cz-capa" data-a="cz-abrir" data-o="${o}" data-i="${i}" aria-label="${r.nome}${sit ? `, ${sit[0]}` : col ? ', Coleção' : ''}">${img}
        ${sit ? html`<span class="cz-sit">${ic(sit[1], 'ic-s')}${sit[0]}</span>` : col ? html`<span class="cz-sit">${ic('layers', 'ic-s')}Coleção</span>` : ''}</button>
      ${col ? html`<span class="cz-acoes">${r.situacao ? '' : html`<button class="cz-bt" data-a="cz-col-todos" data-v="quero" data-o="${o}" data-i="${i}" aria-label="${quer} todos de ${r.nome}">${ic('bookmark', 'ic-s')}</button>`}
        ${r.situacao === 'visto' || !guarda() ? '' : html`<button class="cz-bt vi" data-a="cz-col-todos" data-v="visto" data-o="${o}" data-i="${i}" aria-label="${vi} todos de ${r.nome}">${ic('check', 'ic-s')}</button>`}</span>`
    : html`<span class="cz-acoes">${r.ja && r.situacao !== 'quero' ? '' : html`<button class="cz-bt" data-a="cz-quero" data-o="${o}" data-i="${i}" aria-pressed="${!!r.ja}" aria-label="${r.ja ? `Tirar do ${quer}: ${emTexto(r.nome)}` : `${quer} ${emTexto(r.nome)}`}">${ic('bookmark', 'ic-s')}</button>`}
        ${r.situacao === 'visto' || !saiu || !guarda() ? '' : html`<button class="cz-bt vi" data-a="cz-visto" data-o="${o}" data-i="${i}" aria-label="${vi} ${r.nome}">${ic('check', 'ic-s')}</button>`}</span>`}</div>
      <b class="cz-nome">${r.nome}</b><small>${meta}</small>
      ${(r.tipo === 'filme' || r.tipo === 'jogo') && r.colecao && o !== 'col' ? html`<button class="cz-col" data-a="cz-colecao" data-id="${r.colecao.id}" data-j=${jg ? '1' : nothing}>${ic('layers', 'ic-s')}Coleção</button>` : ''}
      ${o === 'col' && r.ja && S.e.titulos.some(t => t.id === r.ja) ? tagCatToque(catDe(S.e.titulos.find(t => t.id === r.ja)), r.ja) : ''}</li>`;
}
