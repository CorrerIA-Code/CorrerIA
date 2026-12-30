/* Os Quadros. */
import { handle } from "../api/server.js";
import { $, IC, stash, ic } from "../components/icons.js";
import { bqAttr, searchField } from "../components/search.js";
import { CR_RECURRINGS } from "../components/window.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, foldAllB, foldAllBt, closedList, rowTitle } from "../core/theme.js";
import { attrs, html, keyedRow, keyedRows, nothing, chunks, valorVivo } from "../shared/lit.js";
import { withAddHere } from "./add-menu.js";
import { withBlocks } from "./find-things.js";
import { screenTop } from "./more.js";
import { albumProblem, folderCount } from "./photos-source.js";
import { typed } from "./settings-messages.js";

export function boardCard(e) {
  if (!e.quadro || !e.quadro.disponivel) return '';
  const on = !!e.quadro.usar;
  return html`<section class="card" id="quadro">${hdr('gauge', 'Quadros')}
      <div class="line-sw" id="boards-key"><div>${rowTitle('gauge', 'Usar os Quadros')}<span>Você monta quadros com os sensores, o tempo e o placar e acompanha nos Gráficos${e.painel && e.cheia && e.quadro.ligado ? ' e na Tela cheia' : ''}.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="quadros-ligar" role="switch" aria-checked="${on}" aria-label="Usar os Quadros"></button></div></section>`;
}
export function searchCardBoards(e) {
  const P = e.procurar;
  if (!P || !P.apps.length) return '';
  return html`<section class="card" id="procurar-casa">${hdr('busca', 'Procurar')}
      <div class="line-sw"><div>${rowTitle('busca', 'Procurar na casa toda')}<span>Você escreve «geladeira» e vê junto o item, a garantia, a manutenção, a folha e quanto custou.</span></div>
        <button class="sw${P.on ? ' on' : ''}" data-a="procurar-ligar" role="switch" aria-checked="${!!P.on}" aria-label="Procurar na casa toda"></button></div></section>`;
}
export function boardsScreen(e) {
  // Um cartão por bloco, em duas colunas no computador. O Procurar filtra pelo nome e pelo que o quadro mostra, e um bloco fechado com o
  // que casa abre enquanto se procura; o Abrir tudo e o Fechar tudo ficam ao lado dele ou, sem ele, na linha fina do alto
  const nBoards = (e.quadro && e.quadro.disponivel && e.quadro.listas.length) || 0;
  return html`${screenTop('Quadros', 'Mais')}
      ${nBoards > 1 ? searchField('quadros', 'Procurar quadro', foldAllB('.card > .rot', '#board-lists')) : foldAllBt('.card > .rot', '#board-lists')}
      ${boardBlock(e)}`;
}
/* O Quadro da Tela cheia. Listas de sensores do Home Assistant que se alternam num cartão do painel: as duas prontas (da energia) e as da pessoa. A
   tela manda o quadro inteiro (config {quadro}); o que se edita fica em S.qd. */
export const timeTxt = s => (s < 60 ? `${s} s` : `${Math.floor(s / 60)} min${s % 60 ? ` ${s % 60} s` : ''}`);
/* O bloco da esquerda e o do meio (onde fica o Placar da CronologIA), cada um com o seu tempo e as suas listas; o Placar é uma lista pronta; a
   Energia agora e a Energia por cômodo usam os aparelhos da Energia do Home Assistant (Automático) ou os sensores escolhidos. */
// O da direita, embaixo da folha do MemorIA (a CronologIA desenha): três colunas, cada uma com o bloco de cima, o do meio e o de baixo
// (quadro.BLOCOS); cada um com o seu tempo (Q.tempos). Os da coluna do meio com nomes mais claros (eram «Superior do meio», «Meio do meio»
// e «Inferior do meio»)
export const BLOCKS_Q = [['esq_cima', 'Superior esquerdo'], ['esq_meio', 'Meio esquerdo'], ['esq_baixo', 'Inferior esquerdo'],
  ['meio_cima', 'No alto, no meio'], ['meio_meio', 'Centro'], ['meio_baixo', 'Embaixo, no meio'],
  ['dir_cima', 'Superior direito'], ['dir_meio', 'Meio direito'], ['dir_baixo', 'Inferior direito']];
export const BLOCK_IDS = BLOCKS_Q.map(b => b[0]);
// O ícone de cada bloco marca o lugar dele na Tela cheia (lugar_esq_cima…)
BLOCK_IDS.forEach((b, i) => { IC['lugar_' + b] = `<rect width="18" height="18" x="3" y="3" rx="2"/><rect width="5" height="5" x="${[5, 9.5, 14][Math.floor(i / 3)]}" y="${[5, 9.5, 14][i % 3]}" rx="1" fill="currentColor" stroke="none"/>`; });
const OLD_BLOCK = { esquerda: 'esq_baixo', meio: 'meio_baixo', direita: 'dir_baixo' };
export const blockOf = b => (BLOCK_IDS.includes(b) ? b : OLD_BLOCK[b] || 'esq_baixo');
// Os quadros prontos (quadro.MODELOS no servidor, Q.modelos aqui), cada um com o seu ícone; entram pelo Novo quadro e se apagam
export const IC_MODEL = { clima: 'casa', luzes: 'luz', aberturas: 'lock', baterias: 'alert', tarefas: 'list-checks', agenda: 'calendar-days', anotacoes: 'book', contas: 'wallet', estoque: 'package', compras: 'cart', estreias: 'clapperboard',
  // Os quadros novos
  tocando: 'tv', ar: 'wind', seguranca: 'shield', sem_resposta: 'unlink', casa_em_dia: 'refresh', remedios: 'pill', atrasadas: 'hourglass', episodios: 'clapperboard', combustivel: 'fuel', saldo: 'chart',
  // Os quadros novos
  presenca: 'casa', movimento: 'gauge', ligados: 'zap', energia_hoje: 'chart', aspirador: 'refresh', despertadores: 'clock', aniversarios: 'calendar-days',
  manutencoes: 'alert', faturas: 'wallet', investimentos: 'chart', lista_compras: 'cart', continuar: 'clapperboard', garantias: 'package',
  metas: 'trofeu',
  alertas: 'alert', ar_casa: 'wind', agua_hoje: 'droplet', energia_mes: 'zap', internet: 'gauge', celulares: 'battery', plantas: 'droplet',
  campainha: 'bell', sol: 'sun', cambio: 'wallet', milhas: 'trofeu', a_venda: 'wallet', quero_ver: 'clapperboard', amanha: 'calendar-days',
  gastos_mes: 'chart', assinaturas: 'tv', promocoes: 'cart', por_pessoa: 'list-checks', lembretes: 'book',
  rondas: 'ronda', gas_hoje: 'fuel', solar: 'sun', beneficios: 'gift', fora_padrao: 'alert', cupons: 'receipt', comece: 'sparkles',
  semana: 'calendar-days', quero_jogar: 'gamepad', quero_ler: 'book-open',
  horas: 'clock', contas_hoje: 'receipt',
  // Os dos números dos apps
  saude: 'activity', piorou: 'trending-up', acaba: 'hourglass', orcamento: 'wallet', pendencias: 'list-checks', paradas_mem: 'book',
  puladas: 'refresh', novidades_jogos: 'gamepad',
  subiram: 'trending-up', precos: 'tag', compras_semana: 'cart', feriados: 'calendar-days',
  cotas: 'gauge', voo: 'plane', atencao: 'alert', amados: 'heart',
  por_fazer: 'list-checks',
  encomendas: 'package', celular: 'inbox', cardapio: 'utensils',
  assuntos: 'newspaper', jogos_gratis: 'gamepad', proximo_jogo: 'trofeu',
  fotos: 'image', nasa: 'image' };
export const modelOf = p => ((S.e && S.e.quadro && S.e.quadro.modelos) || []).find(m => m.tipo === p);
export const IC_RECURRING = { aseguir: 'clock', depois: 'calendar-days', tarefasdia: 'list-checks', folha: 'book', agora: 'activity' };
export const SUB_RECURRING = { aseguir: 'O próximo compromisso do CronologIA.', depois: 'O resto do dia, do CronologIA.', tarefasdia: 'As rotinas e tarefas de hoje, do CronologIA.', folha: 'A folha de agora do MemorIA.',
  agora: 'O que está acontecendo agora, do CronologIA. Aparece só quando há algo.' };
/* Os quadros que vêm da CronologIA e do MemorIA não passam pelo servidor; a Prévia mostra um exemplo com uma casa inventada, no desenho de linhas */
const SAMPLE_RECURRING = {
  agora: [{ nome: 'Aula de natação da Ana', valor: 'até 15:30', destaque: true }, { nome: 'Começou', valor: 'às 14:30' }],
  aseguir: [{ nome: 'Dentista do Beto', valor: '16:00 · em 1 h', destaque: true }, { nome: 'Onde', valor: 'Clínica do bairro' }],
  depois: [{ nome: 'Buscar a Ana na escola', valor: '18:00' }, { nome: 'Passear com o Rex', valor: '19:00' }, { nome: 'Jantar em família', valor: '20:00' }],
  tarefasdia: [{ nome: 'Regar as plantas', valor: 'Ana · +5' }, { nome: 'Dar ração ao Rex', valor: 'Beto · +3' }, { nome: 'Remédio da Aurora', valor: '21:00' }],
  folha: [{ nome: 'Ideias para o fim de semana', valor: 'Parque com o Rex, cinema com a Ana', destaque: true }, { nome: 'Bloco', valor: 'Casa' }],
};
export const recurringSample = qd => ({ id: qd.pronta, titulo: qd.nome || 'Novo quadro', linhas: SAMPLE_RECURRING[qd.pronta] || [] });
export const icList = l => (IC_MODEL[l.pronta] || IC_RECURRING[l.pronta] || (l.pronta === 'placar' ? 'trofeu' : l.pronta === 'tempo' ? 'sun' : l.pronta ? 'zap' : 'gauge'));
// O Placar só com a CronologIA ligada no CorrerIA (o Agora lê o placar por ela) ou nos blocos da Tela cheia (o painel dela desenha)
const withScoreboard = e => e.apps.some(a => a.app === 'cronologia') || withBlocks(e);
// Os fixos da CronologIA (A seguir, Depois, Tarefas do dia, a folha) só valem nos blocos da Tela cheia
const boardLists = (e, ls) => ls.filter(l => (l.pronta !== 'placar' || withScoreboard(e)) && (![...CR_RECURRINGS, 'fotos', 'nasa'].includes(l.pronta) || withBlocks(e)) && !(e.quadro.escondidos || []).includes(l.pronta));
const nSensors = k => `${k} ${k === 1 ? 'sensor' : 'sensores'}`;
// o que a lista mostra (a linha de baixo do nome nos Quadros; E na Prévia, quando agora não há nada). O quadro Fotos diz quantas cópias há
// (ou o que falta), e não o que ele é
function uploadPhotos() {
  const F = (S.e.quadro || {}).fotos || {}, single = F.n === 1;
  if (F.origem) return folderCount(F);
  if (F.parado && !F.n) return modelOf('fotos').sub;  // Desligado, nada está sendo copiado
  return F.copiando || (!F.n && !F.erro) ? `Copiando as fotos do álbum${F.total ? `: ${F.n} de ${F.total}` : ''}.`
    : F.erro ? albumProblem(F)
      : single ? '1 foto do álbum.' : `${F.n} fotos do álbum, em ordem aleatória.`;
}
const subNasa = l => { const n = (S.e.quadro || {}).nasa || {}; return l.id && n.erro && !n.dia ? n.erro : modelOf('nasa').sub; };
export const subList = (l, n = nSensors) => (l.pronta === 'fotos' && l.id ? uploadPhotos() : l.pronta === 'nasa' && modelOf('nasa') ? subNasa(l) : modelOf(l.pronta) ? modelOf(l.pronta).sub : SUB_RECURRING[l.pronta] || (l.pronta === 'placar' ? 'O do CronologIA.' : l.pronta === 'tempo' ? 'A previsão dos próximos dias.'
  : l.pronta ? (l.sensores.length ? `${n(l.sensores.length)} ${l.sensores.length === 1 ? 'escolhido' : 'escolhidos'}.` : 'Automático: a Energia do Home Assistant.')
    : `${n(l.sensores.length)}.`));
// A lista de um app desligado aqui, ou do que está desligado no app (as Recompensas da CronologIA, os Jogos do OdisseIA…), fica no quadro e diz por
// quê no lugar da linha de baixo; ela não aparece nos Gráficos nem na Tela cheia
const whyList = l => {
  const m = modelOf(l.pronta);
  return m && !m.disponivel ? m.porque : l.pronta === 'placar' && S.e && S.e.quadro && S.e.quadro.placar_off ? 'Desligado no CronologIA.' : '';
};
function boardRow(l, n, order, blocks, siblings = 0) {
  const why = whyList(l), sub = why ? why : subList(l, n);
  // O Tempo só tem o que editar com os blocos (em qual fica): sem eles, a linha não abre; O Placar tem o tamanho
  const opens = blocks || (l.pronta !== 'tempo' && !CR_RECURRINGS.includes(l.pronta));
  const name = html`${rowTitle(icList(l), l.nome)}<span class=${why ? 'board-porque' : nothing}>${sub}</span>`;
  return html`<div class="line-sw board-list" data-qd="${l.id}" data-ordem="${order}" ${attrs(bqAttr('quadros', l.nome, sub))}>${opens ? html`<button class="board-opener" data-resultado data-a="qd-editar" data-v="${l.id}" aria-label="Editar ${l.nome}">${name}</button>` : html`<div class="board-opener">${name}</div>`}
        ${blocks && siblings > 1 ? handle('qd', l.nome) : ''}${/* Sozinho no lugar, não há com quem trocar; sem os blocos, a ordem fica na Ordem dos cartões dos Gráficos */ ''}
        <span class="opener-sep${opens ? '' : ' hidden'}" aria-hidden="true"></span>
        <button class="sw${l.ligada ? ' on' : ''}" data-a="qd-lista" data-v="${l.id}" role="switch" aria-checked="${!!l.ligada}" aria-label="Mostrar ${l.nome}"></button></div>`;
}
/* O mapa da Tela cheia, no alto da tela Quadros: as três colunas com os quadros à vista de cada lugar; o toque leva ao cartão do lugar.
   A Tela cheia não desenha um lugar vazio: quem fica com o espaço é o vizinho da coluna (a folha do MemorIA primeiro; senão o de cima,
   ou o de baixo quando não há nenhum em cima); numa coluna sem nenhum quadro, os três lugares vazios. */
export const joinAnd = xs => (xs.length > 1 ? `${xs.slice(0, -1).join(', ')} e ${xs[xs.length - 1]}` : xs[0] || '');
function boardPlaces(e) {
  const ls = boardLists(e, e.quadro.listas).filter(l => l.ligada && !whyList(l));
  return [0, 1, 2].flatMap(col => {
    const tr = [0, 1, 2].map(i => ({ b: BLOCKS_Q[col * 3 + i][0], nome: BLOCKS_Q[col * 3 + i][1], col, de: i, ate: i, tambem: [], ls: ls.filter(l => blockOf(l.bloco) === BLOCKS_Q[col * 3 + i][0]) }));
    const fullItems = tr.filter(x => x.ls.length);
    if (!fullItems.length) return tr;
    tr.filter(x => !x.ls.length).forEach(v => {
      const upward = fullItems.filter(x => x.de < v.de).pop(), low = fullItems.find(x => x.de > v.de);
      const owner = [upward, low].find(x => x && x.ls.some(l => l.pronta === 'folha')) || upward || low;
      owner.tambem.push(v);
    });
    fullItems.forEach(x => { x.ate = Math.max(x.de, ...x.tambem.map(v => v.de)); x.de = Math.min(x.de, ...x.tambem.map(v => v.de)); });
    return fullItems;
  });
}
function boardMap(e) {
  // na ordem das linhas (a seta para o lado vai ao lugar do lado); cada linha do mapa tem lugar para três linhas de texto:
  // três nomes, ou um só em até duas (um nome comprido aparece inteiro no celular)
  const place = x => {
    const names = x.ls.map(l => l.nome), theyFit = 3 * (x.ate - x.de + 1), a = names.length > theyFit ? names.slice(0, theyFit - 1) : names;
    const where = joinAnd([x.nome, ...x.tambem.map(v => v.nome)]);
    return html`<button type="button" class="board-place${names.length ? '' : ' empty-text'}${a.length * 2 <= theyFit ? ' two-across' : ''}" data-a="qd-mapa" data-v="${x.b}" style="grid-area:${x.de + 1} / ${x.col + 1} / ${x.ate + 2} / auto" aria-label="${where}: ${joinAnd(names) || 'nenhum quadro'}">${a.map(n => html`<span>${n}</span>`)}${a.length < names.length ? html`<span class="board-place-more">mais ${names.length - a.length}</span>` : ''}</button>`;
  };
  return html`<section class="card" id="qd-mapa" data-bq-group="quadros">${hdr('maximize', 'Mapa da Tela cheia', '', 'qd-mapa')}
        <div class="board-map" role="group" aria-label="Mapa da Tela cheia">${boardPlaces(e).sort((x, y) => x.de - y.de || x.col - y.col).map(place)}</div></section>`;
}
// As setas no mapa vão ao vizinho na direção delas: os lugares têm alturas diferentes, e a conta do keyboard-keys.js, pelo meio de cada botão,
// pularia de coluna. Precisa vir antes do tecladoComputador, no mesmo window. Sem vizinho ali, a página rola.
window.addEventListener('keydown', ev => {
  const a = ev.target, d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[ev.key];
  if (!d || !a.matches || !a.matches('.board-place')) return;
  ev.stopImmediatePropagation();
  document.documentElement.setAttribute('data-focus', 'teclado');
  const L = boardPlaces(S.e), x = L.find(y => y.b === a.dataset.v);
  const v = d[0] ? L.find(y => y.col === x.col + d[0] && y.de <= x.de && y.ate >= x.de) : L.find(y => y.col === x.col && (d[1] > 0 ? y.de === x.ate + 1 : y.ate === x.de - 1));
  if (v) { ev.preventDefault(); $(`.board-place[data-v="${v.b}"]`).focus(); }
}, true);
// do mapa ao cartão do lugar: aberto, no alto da tela e com o foco no título
export function goToBlock(b) {
  const F = closedList();
  if (F.delete('qd-bloco-' + b)) { stash('correria-fechadas', JSON.stringify([...F])); render(); }
  const c = document.getElementById('qd-' + b);
  if (!c) return;
  c.scrollIntoView({ block: 'start' });
  c.querySelector('.rot').focus({ preventScroll: true });
}
function boardBlock(e) {
  const Q = e.quadro;
  if (!Q || !Q.disponivel) return '';
  const blocks = withBlocks(e);
  const n = nSensors;
  const block = ([b, name]) => {
    const ls = boardLists(e, Q.listas).filter(l => blockOf(l.bloco) === b), sec = (Q.trocas || {})[b] || 60;
    // Cada bloco como os grupos da família, o ícone num quadrado, o nome, quantos aparecem e de quanto em quanto troca; fecha pelo título,
    // e o aparelho lembra. O bloco é um cartão (o cab, a chave de sempre no aparelho), com quantos aparecem e o tempo embaixo do título
    const k = 'qd-bloco-' + b, vis = ls.filter(l => l.ligada && !whyList(l)).length;
    // O Outro, aberto quando o tempo não é um dos botões
    const other = !!(S.qdOutro || {})[b] || !Q.tempos.includes(sec);
    const swap = vis > 1 || ls.some(l => l.pronta === 'fotos' && l.ligada && !whyList(l));  // As Fotos trocam sozinhas, também sem outro quadro no lugar
    // O tempo só com dois quadros ou mais à vista (com um só, nada troca); sem nenhum, só a frase
    return html`<section class="card board-block" id="qd-${b}" data-bq-group="quadros">${hdr('lugar_' + b, name, '', k)}
        ${ls.length ? html`<p class="lead board-vis">${vis} de ${ls.length} à vista${swap ? ` · ${timeTxt(sec)}` : ''}</p>` : ''}
        ${html`<div class="board-block-body">${swap ? html`<div class="form-field">${rowTitle('clock', 'Trocar a cada')}
          <div class="chips-time three-cols" role="radiogroup" aria-label="${name}: trocar a cada">${Q.tempos.map(t => html`<button role="radio" aria-checked="${!other && sec === t}" class="chip${!other && sec === t ? ' on' : ''}" data-a="qd-tempo" data-b="${b}" data-v="${t}">${ic('clock', 'ic-s')}${timeTxt(t)}</button>`)}
            <button role="radio" aria-checked="${other}" class="chip${other ? ' on' : ''}" data-a="qd-tempo-outro" data-b="${b}">${ic('pencil', 'ic-s')}Outro</button></div>
          ${other ? html`<div class="ch-ed-new board-other"><input id="board-other-${b}" class="inp" type="text" inputmode="numeric" data-digitos maxlength="4" autocomplete="off" aria-label="Segundos" placeholder="Segundos" .value=${valorVivo(typed(`board-other-${b}`, Q.tempos.includes(sec) ? '' : sec))}>
            <button class="btn pri" data-a="qd-tempo-salvar" data-b="${b}">${ic('check', 'ic-s')}Salvar</button></div><span class="tip-text">Em segundos, de 5 a 3600.</span>` : ''}</div>` : ''}
        ${keyedRows(ls.map(l => keyedRow(l.id, boardRow(l, n, Q.listas.indexOf(l), true, ls.length)))) || html`<p class="empty-text">Nenhum quadro aqui.</p>`}</div>`}</section>`;
  };
  // sem os blocos (a Tela cheia ou o Quadro no painel desligados), um cartão só: os quadros dos Gráficos
  return html`<div id="board-lists" class="${blocks ? 'board-blocks' : 'board-um'}" data-results>
        ${blocks ? chunks([boardMap(e), BLOCKS_Q.map(block)]) : html`<section class="card" id="quadro">${hdr('chart', 'Nos Gráficos', '', 'qd-graficos')}<div class="board-no-blocks">${keyedRows(boardLists(e, Q.listas).map(l => keyedRow(l.id, boardRow(l, n, Q.listas.indexOf(l), false))))}</div></section>`}
          ${/* Com o Adicionar do alto à vista, só sem nenhum quadro */ ''}${Q.listas.length < Q.max_listas && (!Q.listas.length || !withAddHere(e)) ? html`<div class="data-actions new-end"><button class="btn new-button" data-a="qd-nova">${ic('plus', 'ic-s')}Novo quadro</button></div>` : ''}</div>`;
}
