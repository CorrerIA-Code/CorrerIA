/* Os Quadros. */
import { alca } from "../api/server.js";
import { $, IC, guardar, ic } from "../components/icons.js";
import { bqAttr, campoBusca } from "../components/search.js";
import { FIXOS_CR } from "../components/window.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab, dobrarTudoB, dobrarTudoBt, fechadas, tituloLinha } from "../core/theme.js";
import { attrs, html, keyedRow, keyedRows, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { comAddAqui } from "./add-menu.js";
import { comBlocos } from "./find-things.js";
import { topoTela } from "./more.js";
import { albumProblem, folderCount } from "./photos-source.js";
import { digitado } from "./settings-messages.js";

export function cardQuadro(e) {
  if (!e.quadro || !e.quadro.disponivel) return '';
  const on = !!e.quadro.usar;
  return html`<section class="card" id="quadro">${cab('gauge', 'Quadros')}
      <div class="linha-sw" id="quadros-chave"><div>${tituloLinha('gauge', 'Usar os Quadros')}<span>Você monta quadros com os sensores, o tempo e o placar e acompanha nos Gráficos${e.painel ? ' e na Tela cheia' : ''}.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="quadros-ligar" role="switch" aria-checked="${on}" aria-label="Usar os Quadros"></button></div></section>`;
}
export function cardProcurar(e) {
  const P = e.procurar;
  if (!P || !P.apps.length) return '';
  return html`<section class="card" id="procurar-casa">${cab('busca', 'Procurar')}
      <div class="linha-sw"><div>${tituloLinha('busca', 'Procurar na casa toda')}<span>Você escreve «geladeira» e vê junto o item, a garantia, a manutenção, a folha e quanto custou.</span></div>
        <button class="sw${P.on ? ' on' : ''}" data-a="procurar-ligar" role="switch" aria-checked="${!!P.on}" aria-label="Procurar na casa toda"></button></div></section>`;
}
export function telaQuadros(e) {
  // Um cartão por bloco, em duas colunas no computador. O Procurar filtra pelo nome e pelo que o quadro mostra, e um bloco fechado com o
  // que casa abre enquanto se procura; o Abrir tudo e o Fechar tudo ficam ao lado dele ou, sem ele, na linha fina do alto
  const nQd = (e.quadro && e.quadro.disponivel && e.quadro.listas.length) || 0;
  return html`${topoTela('Quadros', 'Mais')}
      ${nQd > 1 ? campoBusca('quadros', 'Procurar quadro', dobrarTudoB('.card > .rot', '#quadro-listas')) : dobrarTudoBt('.card > .rot', '#quadro-listas')}
      ${blocoQuadro(e)}`;
}
/* O Quadro da Tela cheia. Listas de sensores do Home Assistant que se alternam num cartão do painel: as duas prontas (da energia) e as da pessoa. A
   tela manda o quadro inteiro (config {quadro}); o que se edita fica em S.qd. */
export const tempoTxt = s => (s < 60 ? `${s} s` : `${Math.floor(s / 60)} min${s % 60 ? ` ${s % 60} s` : ''}`);
/* O bloco da esquerda e o do meio (onde fica o Placar da CronologIA), cada um com o seu tempo e as suas listas; o Placar é uma lista pronta; a
   Energia agora e a Energia por cômodo usam os aparelhos da Energia do Home Assistant (Automático) ou os sensores escolhidos. */
// O da direita, embaixo da folha do MemorIA (a CronologIA desenha): três colunas, cada uma com o bloco de cima, o do meio e o de baixo
// (quadro.BLOCOS); cada um com o seu tempo (Q.tempos). Os da coluna do meio com nomes mais claros (eram «Superior do meio», «Meio do meio»
// e «Inferior do meio»)
export const BLOCOS_Q = [['esq_cima', 'Superior esquerdo'], ['esq_meio', 'Meio esquerdo'], ['esq_baixo', 'Inferior esquerdo'],
  ['meio_cima', 'No alto, no meio'], ['meio_meio', 'Centro'], ['meio_baixo', 'Embaixo, no meio'],
  ['dir_cima', 'Superior direito'], ['dir_meio', 'Meio direito'], ['dir_baixo', 'Inferior direito']];
export const BLOCOS_IDS = BLOCOS_Q.map(b => b[0]);
// O ícone de cada bloco marca o lugar dele na Tela cheia (lugar_esq_cima…)
BLOCOS_IDS.forEach((b, i) => { IC['lugar_' + b] = `<rect width="18" height="18" x="3" y="3" rx="2"/><rect width="5" height="5" x="${[5, 9.5, 14][Math.floor(i / 3)]}" y="${[5, 9.5, 14][i % 3]}" rx="1" fill="currentColor" stroke="none"/>`; });
const BLOCO_ANTIGO = { esquerda: 'esq_baixo', meio: 'meio_baixo', direita: 'dir_baixo' };
export const blocoDe = b => (BLOCOS_IDS.includes(b) ? b : BLOCO_ANTIGO[b] || 'esq_baixo');
// Os quadros prontos (quadro.MODELOS no servidor, Q.modelos aqui), cada um com o seu ícone; entram pelo Novo quadro e se apagam
export const IC_MODELO = { clima: 'casa', luzes: 'luz', aberturas: 'lock', baterias: 'alert', tarefas: 'list-checks', agenda: 'calendar-days', anotacoes: 'book', contas: 'wallet', estoque: 'package', compras: 'cart', estreias: 'clapperboard',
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
  encomendas: 'package', celular: 'inbox',
  fotos: 'image', nasa: 'image' };
export const modeloDe = p => ((S.e && S.e.quadro && S.e.quadro.modelos) || []).find(m => m.tipo === p);
export const IC_FIXO = { aseguir: 'clock', depois: 'calendar-days', tarefasdia: 'list-checks', folha: 'book', agora: 'activity' };
export const SUB_FIXO = { aseguir: 'O próximo compromisso do CronologIA.', depois: 'O resto do dia, do CronologIA.', tarefasdia: 'As rotinas e tarefas de hoje, do CronologIA.', folha: 'A folha de agora do MemorIA.',
  agora: 'O que está acontecendo agora, do CronologIA. Aparece só quando há algo.' };
/* Os quadros que vêm da CronologIA e do MemorIA não passam pelo servidor; a Prévia mostra um exemplo com uma casa inventada, no desenho de linhas */
const EXEMPLO_FIXO = {
  agora: [{ nome: 'Aula de natação da Ana', valor: 'até 15:30', destaque: true }, { nome: 'Começou', valor: 'às 14:30' }],
  aseguir: [{ nome: 'Dentista do Beto', valor: '16:00 · em 1 h', destaque: true }, { nome: 'Onde', valor: 'Clínica do bairro' }],
  depois: [{ nome: 'Buscar a Ana na escola', valor: '18:00' }, { nome: 'Passear com o Rex', valor: '19:00' }, { nome: 'Jantar em família', valor: '20:00' }],
  tarefasdia: [{ nome: 'Regar as plantas', valor: 'Ana · +5' }, { nome: 'Dar ração ao Rex', valor: 'Beto · +3' }, { nome: 'Remédio da Aurora', valor: '21:00' }],
  folha: [{ nome: 'Ideias para o fim de semana', valor: 'Parque com o Rex, cinema com a Ana', destaque: true }, { nome: 'Bloco', valor: 'Casa' }],
};
export const exemploFixo = qd => ({ id: qd.pronta, titulo: qd.nome || 'Novo quadro', linhas: EXEMPLO_FIXO[qd.pronta] || [] });
export const icLista = l => (IC_MODELO[l.pronta] || IC_FIXO[l.pronta] || (l.pronta === 'placar' ? 'trofeu' : l.pronta === 'tempo' ? 'sun' : l.pronta ? 'zap' : 'gauge'));
// O Placar só com a CronologIA ligada no CorrerIA (o Agora lê o placar por ela) ou nos blocos da Tela cheia (o painel dela desenha)
const comPlacar = e => e.apps.some(a => a.app === 'cronologia') || comBlocos(e);
// Os fixos da CronologIA (A seguir, Depois, Tarefas do dia, a folha) só valem nos blocos da Tela cheia
const listasQuadro = (e, ls) => ls.filter(l => (l.pronta !== 'placar' || comPlacar(e)) && (!FIXOS_CR.includes(l.pronta) || comBlocos(e)) && !(e.quadro.escondidos || []).includes(l.pronta));
const nSens = k => `${k} ${k === 1 ? 'sensor' : 'sensores'}`;
// o que a lista mostra (a linha de baixo do nome nos Quadros; E na Prévia, quando agora não há nada). O quadro Fotos diz quantas cópias há
// (ou o que falta), e não o que ele é
function subFotos() {
  const F = (S.e.quadro || {}).fotos || {}, uma = F.n === 1;
  if (F.origem) return folderCount(F);
  return F.copiando || (!F.n && !F.erro) ? `Copiando as fotos do álbum${F.total ? `: ${F.n} de ${F.total}` : ''}.`
    : F.erro ? albumProblem(F)
      : uma ? '1 foto do álbum.' : `${F.n} fotos do álbum, em ordem aleatória.`;
}
const subNasa = l => { const n = (S.e.quadro || {}).nasa || {}; return l.id && n.erro && !n.dia ? n.erro : modeloDe('nasa').sub; };
export const subLista = (l, n = nSens) => (l.pronta === 'fotos' && l.id ? subFotos() : l.pronta === 'nasa' && modeloDe('nasa') ? subNasa(l) : modeloDe(l.pronta) ? modeloDe(l.pronta).sub : SUB_FIXO[l.pronta] || (l.pronta === 'placar' ? 'O do CronologIA.' : l.pronta === 'tempo' ? 'A previsão dos próximos dias.'
  : l.pronta ? (l.sensores.length ? `${n(l.sensores.length)} ${l.sensores.length === 1 ? 'escolhido' : 'escolhidos'}.` : 'Automático: a Energia do Home Assistant.')
    : `${n(l.sensores.length)}.`));
// A lista de um app desligado aqui, ou do que está desligado no app (as Recompensas da CronologIA, os Jogos do OdisseIA…), fica no quadro e diz por
// quê no lugar da linha de baixo; ela não aparece nos Gráficos nem na Tela cheia
const porqueLista = l => {
  const m = modeloDe(l.pronta);
  return m && !m.disponivel ? m.porque : l.pronta === 'placar' && S.e && S.e.quadro && S.e.quadro.placar_off ? 'Desligado no CronologIA.' : '';
};
function linhaQuadro(l, n, ordem, blocos, irmaos = 0) {
  const porque = porqueLista(l), sub = porque ? porque : subLista(l, n);
  // O Tempo só tem o que editar com os blocos (em qual fica): sem eles, a linha não abre; O Placar tem o tamanho
  const abre = blocos || (l.pronta !== 'tempo' && !FIXOS_CR.includes(l.pronta));
  const nome = html`${tituloLinha(icLista(l), l.nome)}<span class=${porque ? 'qd-porque' : nothing}>${sub}</span>`;
  return html`<div class="linha-sw qd-lista" data-qd="${l.id}" data-ordem="${ordem}" ${attrs(bqAttr('quadros', l.nome, sub))}>${abre ? html`<button class="qd-abre" data-resultado data-a="qd-editar" data-v="${l.id}" aria-label="Editar ${l.nome}">${nome}</button>` : html`<div class="qd-abre">${nome}</div>`}
        ${blocos && irmaos > 1 ? alca('qd', l.nome) : ''}${/* Sozinho no lugar, não há com quem trocar; sem os blocos, a ordem fica na Ordem dos cartões dos Gráficos */ ''}
        <span class="abre-sep${abre ? '' : ' oculto'}" aria-hidden="true"></span>
        <button class="sw${l.ligada ? ' on' : ''}" data-a="qd-lista" data-v="${l.id}" role="switch" aria-checked="${!!l.ligada}" aria-label="Mostrar ${l.nome}"></button></div>`;
}
/* O mapa da Tela cheia, no alto da tela Quadros: as três colunas com os quadros à vista de cada lugar; o toque leva ao cartão do lugar.
   A Tela cheia não desenha um lugar vazio: quem fica com o espaço é o vizinho da coluna (a folha do MemorIA primeiro; senão o de cima,
   ou o de baixo quando não há nenhum em cima); numa coluna sem nenhum quadro, os três lugares vazios. */
export const juntarE = xs => (xs.length > 1 ? `${xs.slice(0, -1).join(', ')} e ${xs[xs.length - 1]}` : xs[0] || '');
function lugaresQuadro(e) {
  const ls = listasQuadro(e, e.quadro.listas).filter(l => l.ligada && !porqueLista(l));
  return [0, 1, 2].flatMap(col => {
    const tr = [0, 1, 2].map(i => ({ b: BLOCOS_Q[col * 3 + i][0], nome: BLOCOS_Q[col * 3 + i][1], col, de: i, ate: i, tambem: [], ls: ls.filter(l => blocoDe(l.bloco) === BLOCOS_Q[col * 3 + i][0]) }));
    const cheios = tr.filter(x => x.ls.length);
    if (!cheios.length) return tr;
    tr.filter(x => !x.ls.length).forEach(v => {
      const cima = cheios.filter(x => x.de < v.de).pop(), baixo = cheios.find(x => x.de > v.de);
      const dono = [cima, baixo].find(x => x && x.ls.some(l => l.pronta === 'folha')) || cima || baixo;
      dono.tambem.push(v);
    });
    cheios.forEach(x => { x.ate = Math.max(x.de, ...x.tambem.map(v => v.de)); x.de = Math.min(x.de, ...x.tambem.map(v => v.de)); });
    return cheios;
  });
}
function mapaQuadros(e) {
  // na ordem das linhas (a seta para o lado vai ao lugar do lado); cada linha do mapa tem lugar para três linhas de texto:
  // três nomes, ou um só em até duas (um nome comprido aparece inteiro no celular)
  const lugar = x => {
    const nomes = x.ls.map(l => l.nome), cabem = 3 * (x.ate - x.de + 1), a = nomes.length > cabem ? nomes.slice(0, cabem - 1) : nomes;
    const onde = juntarE([x.nome, ...x.tambem.map(v => v.nome)]);
    return html`<button type="button" class="qd-lugar${nomes.length ? '' : ' vazio'}${a.length * 2 <= cabem ? ' duas' : ''}" data-a="qd-mapa" data-v="${x.b}" style="grid-area:${x.de + 1} / ${x.col + 1} / ${x.ate + 2} / auto" aria-label="${onde}: ${juntarE(nomes) || 'nenhum quadro'}">${a.map(n => html`<span>${n}</span>`)}${a.length < nomes.length ? html`<span class="qd-lugar-mais">mais ${nomes.length - a.length}</span>` : ''}</button>`;
  };
  return html`<section class="card" id="qd-mapa" data-bq-grupo="quadros">${cab('maximize', 'Mapa da Tela cheia', '', 'qd-mapa')}
        <div class="qd-mapa" role="group" aria-label="Mapa da Tela cheia">${lugaresQuadro(e).sort((x, y) => x.de - y.de || x.col - y.col).map(lugar)}</div></section>`;
}
// As setas no mapa vão ao vizinho na direção delas: os lugares têm alturas diferentes, e a conta do keyboard-keys.js, pelo meio de cada botão,
// pularia de coluna. Precisa vir antes do tecladoComputador, no mesmo window. Sem vizinho ali, a página rola.
window.addEventListener('keydown', ev => {
  const a = ev.target, d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[ev.key];
  if (!d || !a.matches || !a.matches('.qd-lugar')) return;
  ev.stopImmediatePropagation();
  document.documentElement.setAttribute('data-foco', 'teclado');
  const L = lugaresQuadro(S.e), x = L.find(y => y.b === a.dataset.v);
  const v = d[0] ? L.find(y => y.col === x.col + d[0] && y.de <= x.de && y.ate >= x.de) : L.find(y => y.col === x.col && (d[1] > 0 ? y.de === x.ate + 1 : y.ate === x.de - 1));
  if (v) { ev.preventDefault(); $(`.qd-lugar[data-v="${v.b}"]`).focus(); }
}, true);
// do mapa ao cartão do lugar: aberto, no alto da tela e com o foco no título
export function irAoBloco(b) {
  const F = fechadas();
  if (F.delete('qd-bloco-' + b)) { guardar('correria-fechadas', JSON.stringify([...F])); render(); }
  const c = document.getElementById('qd-' + b);
  if (!c) return;
  c.scrollIntoView({ block: 'start' });
  c.querySelector('.rot').focus({ preventScroll: true });
}
function blocoQuadro(e) {
  const Q = e.quadro;
  if (!Q || !Q.disponivel) return '';
  const blocos = comBlocos(e);
  const n = nSens;
  const bloco = ([b, nome]) => {
    const ls = listasQuadro(e, Q.listas).filter(l => blocoDe(l.bloco) === b), seg = (Q.trocas || {})[b] || 60;
    // Cada bloco como os grupos da família, o ícone num quadrado, o nome, quantos aparecem e de quanto em quanto troca; fecha pelo título,
    // e o aparelho lembra. O bloco é um cartão (o cab, a chave de sempre no aparelho), com quantos aparecem e o tempo embaixo do título
    const k = 'qd-bloco-' + b, vis = ls.filter(l => l.ligada && !porqueLista(l)).length;
    // O Outro, aberto quando o tempo não é um dos botões
    const outro = !!(S.qdOutro || {})[b] || !Q.tempos.includes(seg);
    const troca = vis > 1 || ls.some(l => l.pronta === 'fotos' && l.ligada && !porqueLista(l));  // As Fotos trocam sozinhas, também sem outro quadro no lugar
    // O tempo só com dois quadros ou mais à vista (com um só, nada troca); sem nenhum, só a frase
    return html`<section class="card qd-bloco" id="qd-${b}" data-bq-grupo="quadros">${cab('lugar_' + b, nome, '', k)}
        ${ls.length ? html`<p class="lead qd-vis">${vis} de ${ls.length} à vista${troca ? ` · ${tempoTxt(seg)}` : ''}</p>` : ''}
        ${html`<div class="qd-bloco-corpo">${troca ? html`<div class="campo">${tituloLinha('clock', 'Trocar a cada')}
          <div class="chips-tempo tres" role="radiogroup" aria-label="${nome}: trocar a cada">${Q.tempos.map(t => html`<button role="radio" aria-checked="${!outro && seg === t}" class="chip${!outro && seg === t ? ' on' : ''}" data-a="qd-tempo" data-b="${b}" data-v="${t}">${ic('clock', 'ic-s')}${tempoTxt(t)}</button>`)}
            <button role="radio" aria-checked="${outro}" class="chip${outro ? ' on' : ''}" data-a="qd-tempo-outro" data-b="${b}">${ic('pencil', 'ic-s')}Outro</button></div>
          ${outro ? html`<div class="ch-ed-nova qd-outro"><input id="qd-outro-${b}" class="inp" type="text" inputmode="numeric" data-digitos maxlength="4" autocomplete="off" aria-label="Segundos" placeholder="Segundos" .value=${valorVivo(digitado(`qd-outro-${b}`, Q.tempos.includes(seg) ? '' : seg))}>
            <button class="btn pri" data-a="qd-tempo-salvar" data-b="${b}">${ic('check', 'ic-s')}Salvar</button></div><span class="dica">Em segundos, de 5 a 3600.</span>` : ''}</div>` : ''}
        ${keyedRows(ls.map(l => keyedRow(l.id, linhaQuadro(l, n, Q.listas.indexOf(l), true, ls.length)))) || html`<p class="vazio">Nenhum quadro aqui.</p>`}</div>`}</section>`;
  };
  // sem os blocos (a Tela cheia ou o Quadro no painel desligados), um cartão só: os quadros dos Gráficos
  return html`<div id="quadro-listas" class="${blocos ? 'qd-blocos' : 'qd-um'}" data-resultados>
        ${blocos ? pedacos([mapaQuadros(e), BLOCOS_Q.map(bloco)]) : html`<section class="card" id="quadro">${cab('chart', 'Nos Gráficos', '', 'qd-graficos')}<div class="qd-sem-blocos">${keyedRows(listasQuadro(e, Q.listas).map(l => keyedRow(l.id, linhaQuadro(l, n, Q.listas.indexOf(l), false))))}</div></section>`}
          ${/* Com o Adicionar do alto à vista, só sem nenhum quadro */ ''}${Q.listas.length < Q.max_listas && (!Q.listas.length || !comAddAqui(e)) ? html`<div class="dados-acoes nova-fim"><button class="btn nova" data-a="qd-nova">${ic('plus', 'ic-s')}Novo quadro</button></div>` : ''}</div>`;
}
