/* A tela Buscar e os Concluídos. */
import { guarda } from "../components/fields.js";
import { IDADES, ateIdade, cab, card, opsIdade, temIdade, topo } from "../components/header.js";
import { esc, filtrosAbertos, ic } from "../components/icons.js";
import { DOBRAR_GRUPOS, altoLinhas, barraAbas, listaSel } from "../components/list-blocks.js";
import { COLAR, acompanhandoJogo, catDe, linhaTit, ordenarPor } from "../components/title-row.js";
import { IC_TIPO, NOMES, S, ehTV, nomeSit, ref } from "../core/state.js";
import { estiloCor } from "../core/theme.js";
import { corCron, fechadas, ligados, nomeTem, procurarPor, semAcento } from "../helpers/format.js";
import { temOnde } from "./draw-title.js";
import { cardNaoAbriu, quieto } from "./home.js";

/* ---------- Buscar */
// A Situação dos Filtros separa também o que está em andamento e o Acompanhando, como os cartões do Agora
const sitDe = t => t.situacao === 'visto' ? 'visto' : acompanhandoJogo(t) ? 'acompanhando' : quieto(t) ? 'quero' : 'andamento';
const ANDA = { serie: 'Vendo', jogo: 'Jogando', livro: 'Lendo' };
function opsSit() {
  const l = ligados(), quais = l.includes(S.busca.tipo) ? [S.busca.tipo] : l, anda = quais.map(k => ANDA[k]).filter(Boolean);
  return [['quero', nomeSit('quero', quais), 'bookmark'], anda.length && ['andamento', anda.length > 1 ? 'Em andamento' : anda[0], 'play'],
    quais.includes('jogo') && ['acompanhando', 'Acompanhando', 'sparkles'], guarda() && ['visto', nomeSit('visto', quais), 'visto']].filter(Boolean);
}
/* Os Streamings da casa, nas Opções: o que a pessoa marcou ou desmarcou manda; no resto, vale o que o GerencIA diz. Com algum marcado, O que ver
   hoje sorteia só o que está neles, e o Filtros das Mídias ganha o Dá para ver agora */
export const streamOn = n => { const a = S.e.ajustes, v = (a.servicos || {})[n]; return typeof v === 'boolean' ? v : (a.servicos_gerencia || []).includes(n); };
export const temStream = () => ligados().some(ehTV) && (S.e.streamings || []).some(streamOn);
export const nosDaCasa = t => ehTV(t.tipo) ? [...new Set(temOnde(t))].filter(streamOn) : [];
// o livro e o jogo não têm streaming: num filtro só deles, o Dá para ver agora não aparece nem vale
const soTV = () => !ligados().includes(S.busca.tipo) || ehTV(S.busca.tipo), cabeAgora = () => temStream() && soTV();
export const soAgora = () => S.busca.agora === '1' && cabeAgora();
// O Até da Idade: o título sem a idade fica de fora (e o jogo e o livro, que não têm); num filtro só deles, some
const ateAgora = () => temIdade() && soTV() && IDADES.includes(S.busca.ate) ? S.busca.ate : '';
function filtrados() {
  const b = S.busca, alvo = semAcento(b.texto.trim()), cat = catDaBusca(), sit = opsSit().some(([k]) => k === b.situacao) ? b.situacao : '', ag = soAgora(), ate = ateAgora();
  return S.e.titulos.filter(t => (!alvo || nomeTem(t, alvo))
    && (!b.tipo || t.tipo === b.tipo || !ligados().includes(b.tipo)) && (!b.quem || t.quem.includes(b.quem))
    && (!sit || sitDe(t) === sit) && (!ag || nosDaCasa(t).length > 0) && (!ate || ateIdade(t, ate)) && (!cat || (cat === 'sem' ? !catDe(t) : t.categoria === cat)));
}
// a categoria só vale com um tipo escolhido (ou um tipo só ligado)
// 0.17.0: com as Categorias únicas, uma lista só vale para todos os tipos
export const unicas = () => !!S.e.ajustes.cat_unicas;
export function catDaBusca() {
  const l = ligados();
  return unicas() || l.length === 1 || l.includes(S.busca.tipo) ? S.busca.categoria : '';
}
// A busca, o Filtros que fecha e abre (o aparelho lembra) e as caixas de seleção lado a lado, como no InventarIA e no ResolvIA 0.12.0 (PADROES.md):
// o Filtros fechado diz o que está escolhido em cada caixa (fora o «todos» do começo)
export function filtrosResumo(grupos) {
  const v = grupos.map(g => g.ativo).filter(Boolean);
  const t = v.length ? v.join(', ') : (grupos[0] ? grupos[0].todos : '');
  return t ? `<span class="filtros-val"> · ${esc(t)}</span>` : '';
}
// embaixo: o que o grupo abre depois dos botões (o De e o Até do Período). O id de cada botão é o que devolve o foco a ele quando a tela se
// redesenha. O Período fica em quatro e três também no computador (o data-sc-grade do semcorte.js): os sete numa linha só quebravam o nome de dois
export function filtroGrupo(k, ic_, rot, opcoes, atual, embaixo = '') {
  return `<div class="fg"><span class="fg-l">${ic(ic_, 'ic-s')}${esc(rot)}</span><div class="fg-ops" role="group" aria-label="${esc(rot)}"${k === 'g-periodo' ? ' data-sc-grade' : ''}>${opcoes.map(([v, n, extra, cor]) => `<button type="button" id="fs-${esc(k)}-${esc(v)}" class="f-chip${cor ? ' cor' : ''}${v === atual ? ' on' : ''}"${cor ? ` style="${estiloCor(cor)}"` : ''} data-a="filtro-set" data-k="${esc(k)}" data-v="${esc(v)}" aria-pressed="${v === atual}">${cor ? '<span class="dot"></span>' : extra || ''}${esc(n)}</button>`).join('')}</div>${embaixo}</div>`;
}
export const opsTipo = () => [['', 'Todos', ic('layers', 'ic-s')]].concat(ligados().map(k => [k, NOMES[k], ic(IC_TIPO[k], 'ic-s')]));
/* Qual streaming vale este mês: em Mídias, quantos dos filmes e das séries por ver estão em cada streaming: os da casa, também o que não tem nada da
   lista, e os outros que têm algum. Começa fechado; o toque numa linha mostra os títulos */
const porVer = () => S.e.titulos.filter(t => ehTV(t.tipo) && t.situacao === 'quero' && ref(t));
function contaStreams() {
  const m = new Map((S.e.streamings || []).filter(streamOn).map(n => [n, 0]));
  porVer().forEach(t => new Set((t.onde || {}).assinatura || []).forEach(n => m.set(n, (m.get(n) || 0) + 1)));
  return [...m].map(([n, q]) => ({ n, q, casa: streamOn(n) })).sort((x, y) => y.q - x.q || y.casa - x.casa || COLAR.compare(x.n, y.n));
}
const STREAMS_ABERTO = 'streams-aberto';
function cardStreams() {
  if (!temStream() || !porVer().length) return '';
  const total = porVer().length, aberto = fechadas().has(STREAMS_ABERTO);
  const linha = x => `<${x.q ? 'button type="button"' : 'div'} class="linha"${x.q ? ` data-a="stream-ver" data-v="${esc(x.n)}"` : ''}><span class="rot-ic">${ic('tv')}</span><span class="linha-t"><b>${esc(x.n)}</b><small>${x.q ? `${x.q} de ${total} por ver` : 'Nada da sua lista'}${x.casa ? ' · a casa assina' : ''}</small></span>${x.q ? ic('chev', 'ic-s chev') : ''}</${x.q ? 'button' : 'div'}>`;
  return `<section class="card streams${aberto ? '' : ' fechada'}" id="streams">${cab('tv', 'Qual streaming vale este mês', STREAMS_ABERTO).replace(/aria-expanded="[a-z]+"/, `aria-expanded="${aberto}"`)}<div class="streams-l">${contaStreams().map(linha).join('')}</div></section>`;
}
export function folhaStream(f) {
  const ts = porVer().filter(t => ((t.onde || {}).assinatura || []).includes(f.nome)).sort((x, y) => COLAR.compare(x.nome, y.nome));
  return { titulo: f.nome, icone: 'tv', corpo: `<p class="lead">${ts.length ? `${ts.length} de ${porVer().length} por ver.` : 'Nada da sua lista.'}</p><ul class="titulos">${ts.map(t => linhaTit(t)).join('')}</ul>` };
}
export function telaBuscar() {
  const b = S.busca, e = S.e, tipos = ligados(), aberto = filtrosAbertos('odisseia-filtros');
  const tipoUm = unicas() ? tipos[0] : tipos.length === 1 ? tipos[0] : tipos.includes(b.tipo) ? b.tipo : '';
  const cats = tipoUm ? e.categorias[tipoUm] || [] : [];
  const grupos = [];
  const todos = tipos.map((k, i) => i ? NOMES[k].toLowerCase() : NOMES[k]), tipo = tipos.includes(b.tipo) ? b.tipo : '';
  // Todos os botões com o ícone da opção (ou o pontinho da cor), em colunas iguais
  const mini = n => ic(n, 'ic-s');
  if (tipos.length > 1) {
    grupos.push({ html: filtroGrupo('tipo', 'film', 'Tipo', opsTipo(), tipo), ativo: tipo ? NOMES[tipo] : '', todos: todos.slice(0, -1).join(', ') + ' e ' + todos[todos.length - 1] });
  }
  const sits = opsSit();
  if (sits.length > 1) {
    const ops = [['', 'Todas', mini('layers')], ...sits.map(([k, n, i]) => [k, n, mini(i)])], on = sits.find(([k]) => k === b.situacao);
    grupos.push({ html: filtroGrupo('situacao', 'bookmark', 'Situação', ops, on ? on[0] : ''), ativo: on ? on[1] : '', todos: 'Todas as situações' });
  }
  if (tipoUm) {
    const ops = [['', 'Todas', mini('layers')]].concat(cats.map(c => [c.id, c.nome, '', c.cor])).concat([['sem', 'Sem categoria', mini('x')]]);
    if (!cats.length) ops.push(['__criar', 'Criar categorias…', mini('plus')]);
    const catNome = b.categoria === 'sem' ? 'Sem categoria' : ((cats.find(c => c.id === b.categoria) || {}).nome || '');
    grupos.push({ html: filtroGrupo('categoria', 'tag', 'Categoria', ops, b.categoria), ativo: catNome, todos: 'Todas as categorias' });
  }
  if (e.ajustes.quem && e.pessoas.length > 1) {
    const ops = [['', 'Todos', mini('layers')]].concat(e.pessoas.map(p => [p.id, p.nome.split(' ')[0], corCron(p.id) ? '' : mini('user'), corCron(p.id)]));
    const pNome = ((e.pessoas.find(p => p.id === b.quem) || {}).nome || '').split(' ')[0];
    grupos.push({ html: filtroGrupo('quem', 'users', 'Quem', ops, b.quem), ativo: pNome, todos: 'Todas as pessoas' });
  }
  if (cabeAgora()) {
    const ag = soAgora();
    grupos.push({ html: filtroGrupo('agora', 'tv', 'Onde assistir', [['', 'Todos', mini('layers')], ['1', 'Dá para ver agora', mini('play')]], ag ? '1' : ''), ativo: ag ? 'Dá para ver agora' : '', todos: 'Em todo lugar' });
  }
  if (temIdade() && soTV()) {
    const ate = ateAgora();
    grupos.push({ html: filtroGrupo('ate', 'baby', 'Idade', [['', 'Todas', mini('layers')], ...opsIdade()], ate), ativo: ate && (ate === 'L' ? 'Livre' : `Até ${ate} anos`), todos: 'Todas as idades' });
  }
  const ts = ordenarPor(filtrados());
  let h = topo('Mídias');
  if (e.nao_abriu) return h + cardNaoAbriu();
  h += `<section class="sbar"><div class="busca-linha"><label class="busca">${ic('search')}<input id="b-texto" type="search" placeholder="Procurar" aria-label="${procurarPor()}" value="${esc(b.texto)}" enterkeyhint="search" autocomplete="off"><kbd aria-hidden="true">/</kbd>${b.texto ? `<button class="limpar" data-a="b-limpar" aria-label="Limpar">${ic('x', 'ic-s')}</button>` : ''}</label>${DOBRAR_GRUPOS}</div>
      <div class="alto-card"><button class="filtros-h" tabindex="-1" data-a="filtros" aria-expanded="${aberto}">${ic('sliders', 'ic-s')}<span>Filtros${aberto ? '' : filtrosResumo(grupos)}</span>${ic('chev', 'ic-s seta')}</button>
      <div class="sfiltros-chips"${aberto ? '' : ' hidden'}>${grupos.map(g => g.html).join('')}</div>${ts.length ? altoLinhas(ts) : ''}</div></section>`;
  if (!b.texto && !S.sel) h += cardStreams();
  if (ts.length) return h + listaSel(ts, { mais1: true, sits: true, comSit: true, id: 'resultado' });
  // Sem nada para mostrar, o que houve e o próximo passo
  const [frase, bt] = !e.titulos.length ? ['A lista está vazia.', `<button class="btn nova" data-a="adicionar">${ic('plus', 'ic-s')}Adicionar</button>`]
    : grupos.some(g => g.ativo) ? ['Nenhum título com esses filtros.', `<button class="btn out" data-a="b-limpar-filtros">${ic('x', 'ic-s')}Limpar os filtros</button>`]
      : ['Nada com esse nome. Tente outra palavra.', `<button class="btn out" data-a="b-limpar">${ic('x', 'ic-s')}Limpar</button>`];
  return h + card('resultado', 'list', 'Títulos', `<p class="lead">${frase}</p><div class="acoes">${bt}</div>`, 'Títulos');
}

/* ---------- Vistos: o que está salvo como visto (jogado), numa aba para cada tipo, com o filtro da categoria; o mais recente primeiro */
const UNIDADE = { serie: ['série', 'séries'], filme: ['filme', 'filmes'], jogo: ['jogo', 'jogos'], livro: ['livro', 'livros'] };
// A mesma ordem dos tipos em toda tela: Filmes, Séries, Jogos e Livros
export const VISTOS = [['filme', 'Filmes', 'film', 'Filmes vistos', 'Nenhum filme visto'], ['serie', 'Séries', 'tv', 'Séries vistas', 'Nenhuma série vista'], ['jogo', 'Jogos', 'gamepad', 'Jogos jogados', 'Nenhum jogo jogado'], ['livro', 'Livros', 'book-open', 'Livros lidos', 'Nenhum livro lido']];
export function telaVistos() {
  if (S.e.nao_abriu) return topo('Concluídos') + cardNaoAbriu();
  const abas = VISTOS.filter(([k]) => ligados().includes(k));
  const [aba, nomeAba, icone, titulo, vazio] = abas.find(([k]) => k === S.hist) || abas[0];
  const cats = S.e.categorias[aba] || [], todos = S.e.titulos.filter(t => t.situacao === 'visto' && t.tipo === aba);
  const semCat = todos.some(t => !catDe(t)), fc = S.vcat[aba] || '', alvo = semAcento(S.vtexto.trim());
  const f = fc === 'sem' ? (semCat ? 'sem' : '') : cats.some(c => c.id === fc) ? fc : '';
  const ts = ordenarPor(todos.filter(t => (!f || (f === 'sem' ? !catDe(t) : t.categoria === f)) && (!alvo || nomeTem(t, alvo))));
  let h = topo('Concluídos') + (abas.length < 2 ? '' : barraAbas(abas.map(([k, n, i]) => `<button role="tab" aria-selected="${aba === k}" class="${aba === k ? 'on' : ''}" data-a="hist" data-v="${k}">${ic(i, 'ic-s')}${n}</button>`).join('')));
  if (!todos.length) return h + card('nada-visto', icone, vazio, `<p class="lead">O que a casa ${aba === 'jogo' ? 'jogou' : aba === 'livro' ? 'leu' : 'viu'} aparece aqui.</p>
      <div class="acoes"><button class="btn nova" data-a="adicionar">${ic('plus', 'ic-s')}Adicionar</button></div>`, 'nada-visto');
  // 0.12.0 (PADROES.md, "O alto das listas"): a categoria dentro do Filtros, que fecha (o aparelho lembra; fechado, a escolhida ao lado), e o
  // Agrupar por logo embaixo. A categoria numa caixa, como no Buscar e nos Filtros dos outros apps (sem as pílulas com a bolinha). O Procurar no
  // alto, como em toda lista
  const vf = !filtrosAbertos('odisseia-vistos-filtros'), mini = n => ic(n, 'ic-s');
  const opsCat = [['', 'Todas', mini('layers')]].concat(cats.map(c => [c.id, c.nome, '', c.cor])).concat(cats.length && semCat ? [['sem', 'Sem categoria', mini('x')]] : []).concat(cats.length ? [] : [['__criar', 'Criar categorias…', mini('plus')]]);
  const ativoCat = f === 'sem' ? 'Sem categoria' : ((cats.find(c => c.id === f) || {}).nome || '');
  const grCat = [{ html: filtroGrupo('vcat', 'tag', 'Categoria', opsCat, f), ativo: ativoCat, todos: 'Todas as categorias' }];
  h += `<section class="sbar"><div class="busca-linha"><label class="busca">${ic('search')}<input id="v-texto" type="search" placeholder="Procurar" aria-label="${procurarPor(aba)}" value="${esc(S.vtexto)}" enterkeyhint="search" autocomplete="off"><kbd aria-hidden="true">/</kbd>${S.vtexto ? `<button class="limpar" data-a="v-limpar" aria-label="Limpar">${ic('x', 'ic-s')}</button>` : ''}</label>${DOBRAR_GRUPOS}</div>
      <div class="alto-card"><button class="filtros-h" id="vistos-filtros" tabindex="-1" data-a="vistos-filtros" aria-expanded="${!vf}">${ic('sliders', 'ic-s')}<span>Filtros${vf ? filtrosResumo(grCat) : ''}</span>${ic('chev', 'ic-s seta')}</button>
      <div class="sfiltros-chips"${vf ? ' hidden' : ''}>${grCat[0].html}</div>${ts.length ? altoLinhas(ts) : ''}</div></section>`;
  if (ts.length) return h + listaSel(ts, { unidade: UNIDADE[aba], nome: nomeAba, icone, id: 'vistos', comData: true, semTipo: true });
  const [frase, a, rot] = f ? ['Nenhum com essa categoria.', 'v-limpar-filtros', 'Limpar os filtros'] : ['Nada com esse nome. Tente outra palavra.', 'v-limpar', 'Limpar'];
  return h + card('vistos', icone, titulo, `<p class="lead">${frase}</p><div class="acoes"><button class="btn out" data-a="${a}">${ic('x', 'ic-s')}${rot}</button></div>`, 'vistos-' + aba);
}
