/* A tela Agora. */
import { card, top } from "../components/header.js";
import { withSide, ic } from "../components/icons.js";
import { followingGame, inProgress, playingGame, readingBook, titleRow } from "../components/title-row.js";
import { S, isTV } from "../core/state.js";
import { day, ep, epOf, todayISO, togetherList, enabled, plural, thatGoOut, leaves, leavesIn, noClose, kindsOn } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { manages } from "../shared/home-assistant.js";
import { asText, html, doMerge, nothing, chunks } from "../shared/lit.js";
import { freeNow, sagasNow, sagasOn } from "./categories.js";
import { agoraFree, freeOn } from "./free-games.js";
import { orderButton, cardsOf } from "./charts.js";
import { togetherCard, released } from "./draw-title.js";
import { newsActive, newsToRead } from "./more.js";
import { promoNow, graOn, preOn } from "./prices.js";
import { dateTime } from "./settings-data.js";

// O que não veio (sem conexão, o servidor reiniciando): a frase e o Tentar de novo no mesmo lugar (com o botão embaixo, a frase não repete o «tente
// de novo»)
export const isShort = txt => String(txt).replace(/ (Espere um pouco e tente|Tente) de novo\.$/, '');
export const again = (txt, a, v) => html`<p class="lead">${isShort(txt)}</p><div class="actions"><button class="btn out" data-a="${a}" data-v=${v || nothing}>${ic('refresh', 'ic-s')}Tentar de novo</button></div>`;
/* O que um cartão pede sozinho e não chegou fica em FALTA, com a frase: o lugar dele a mostra, com o Tentar de novo. Não pede de novo a
   cada desenho; sem conexão, vem sozinho na volta (o religar) */
export const MISSING = new Map();  // o nome do pedido → { txt, semRede, pedir }
export const wasMissing = (name, err, askFor) => MISSING.set(name, { txt: err.message, semRede: !!err.semRede, pedir: askFor });
export const missingHtml = name => again(MISSING.get(name).txt, 'falta-de-novo', name);
export function requestAgain(name) { const x = MISSING.get(name); MISSING.delete(name); if (x) x.pedir(); }
// O ícone do app ao lado do nome (o mesmo desenho do ícone do add-on), na cor do app
export const APP_ICON = html`<svg class="app-ic" viewBox="0 0 64 64" aria-hidden="true"><rect x="8" y="8" width="48" height="48" rx="13" transform="rotate(-8 32 32)" fill="var(--accent)"/><path d="M26 21.5v21a2 2 0 0 0 3 1.7l17-10.5a2 2 0 0 0 0-3.4L29 19.8a2 2 0 0 0-3 1.7z" fill="#1a1206"/></svg>`;
const itemList = (ts, opts) => html`<ul class="headings">${ts.map(t => titleRow(t, opts))}</ul>`;
const order = ts => ts.toSorted((a, b) => String(b.atualizado).localeCompare(String(a.atualizado)));

/* ---------- Agora */
/* O que não cabe num cartão abre nele mesmo, com o Ver mais (N); aberto, fica até recarregar */
export const seeMore = (k, n) => n < 1 || S.abertos.has(k) ? '' : html`<div class="actions see-all"><button class="btn out" data-a="ver-mais" data-v="${k}">${ic('chev', 'ic-s below')}Ver mais (${n})</button></div>`;
// os cartões do Agora, cada um com o id da ordem guardada (agora_ordem), o ícone, o nome e o que mostra (nada, sem títulos);
// só os dos tipos que a casa controla
export const staysQuiet = t => t.situacao === 'quero' && !inProgress(t) && !readingBook(t) && !playingGame(t) && !followingGame(t);
export function listNow() {
  const ts = S.e.titulos, l = enabled(), c = [];
  const cardItem = (id, iconName, name, shows) => c.push({ id, icone: iconName, nome: name, html: shows });
  const ofTitles = (id, iconName, name, whichOnes, opts) => cardItem(id, iconName, name, () => { const x = order(ts.filter(whichOnes)); return x.length ? card(id, iconName, html`${name} <span class="cont">${x.length}</span>`, itemList(x, opts), name) : ''; });
  if (l.includes('serie')) ofTitles('vendo', 'play', 'Continuar vendo', inProgress, { mais1: true });
  if (l.includes('livro')) ofTitles('lendo', 'book-open', 'Continuar lendo', readingBook);
  if (l.includes('jogo')) {
    ofTitles('jogando', 'gamepad', 'Continuar jogando', playingGame);  // Os jogos em Jogando
    ofTitles('acompanhando', 'sparkles', 'Acompanhando', followingGame);  // Jogos zerados em acompanhamento de atualizações/expansões
  }
  if (newsActive()) cardItem('novidades', 'sparkles', 'Novidades para ler', () => {  // Uma linha por jogo; a ficha dele marca como lidas
    const x = order(newsToRead());
    return x.length ? card('para-ler', 'sparkles', html`Novidades para ler <span class="cont">${x.length}</span>`, html`<ul class="headings">${x.map(t => titleRow(t, { dest: true, sub: plural(S.novas[t.id], 'nova', 'novas') }))}</ul>`, 'Novidades para ler') : '';
  });
  if (l.includes('serie')) cardItem('episodios', 'calendar', 'Novos episódios', () => {
    const until = new Date(todayISO() + 'T12:00:00'); until.setDate(until.getDate() + 30);
    const untilISO = until.toISOString().slice(0, 10);
    const newOnes = thatGoOut(ts.filter(t => t.tipo === 'serie')).filter(t => leaves(t) <= untilISO);
    return newOnes.length ? card('episodios', 'calendar', html`Novos episódios <span class="cont">${newOnes.length}</span>`, html`<ul class="headings">${newOnes.map(t => titleRow(t, { dest: true, sub: `${ep(epOf(t).temp, epOf(t).ep)} · ${asText(day(leaves(t)))}` }))}</ul>`, 'Novos episódios') : '';
  });
  if (l.includes('filme') || l.includes('jogo')) cardItem('saem', 'ticket', 'Vão sair', () => {  // O que sai hoje também; Os filmes, com os jogos
    const theyLeave = thatGoOut(ts.filter(t => t.tipo !== 'serie'));
    const v = S.abertos.has('saem') ? theyLeave : theyLeave.slice(0, 6);
    return theyLeave.length ? card('saem', 'ticket', html`Vão sair <span class="cont">${theyLeave.length}</span>`, html`<ul class="headings">${v.map(t => titleRow(t, { dest: true, sub: 'sai ' + asText(leavesIn(t.data)) }))}</ul>${seeMore('saem', theyLeave.length - v.length)}`, 'Vão sair') : '';
  });
  if (sagasOn()) cardItem('sagas', 'layers', 'Continuações', sagasNow);
  if (graOn()) cardItem('gratis', 'gift', 'Grátis na Epic', freeNow);
  if (freeOn()) cardItem('free', 'gift', 'Jogos grátis', agoraFree);
  if (preOn()) cardItem('promo', 'zap', 'Em promoção', promoNow);
  // No computador, estes três na largura toda, com os títulos em duas colunas (o .broad do styles.css)
  for (const [id, dom, name, iconName, so, vt] of [['quero', 'quero', 'Quero ver', 'bookmark', t => isTV(t.tipo), ''], ['quero_jogar', 'quero-jogar', 'Quero jogar', 'gamepad', t => t.tipo === 'jogo', 'jogo'], ['quero_ler', 'quero-ler', 'Quero ler', 'book-open', t => t.tipo === 'livro', 'livro']]) {
    if (vt ? !l.includes(vt) : !l.some(isTV)) continue;
    cardItem(id, iconName, name, () => {
      const iWant = order(ts.filter(t => staysQuiet(t) && so(t)));
      const bts = [!vt && iWant.filter(released).length > 1 && html`<button class="btn out" data-a="sorteio">${ic('dices', 'ic-s')}O que ver hoje</button>`,
        iWant.length > 6 && html`<button class="btn out" data-a="ver-quero" data-v="${vt}">${ic('list', 'ic-s')}Ver todos</button>`].filter(Boolean);
      return iWant.length ? card(dom, iconName, html`${name} <span class="cont">${iWant.length}</span>`, chunks([itemList(iWant.slice(0, 6), { mais1: true }), bts.length ? html`<div class="actions see-all${bts.length > 1 ? ' two-cols' : ''}">${bts}</div>` : '']), name, ' broad') : '';
    });
  }
  return c;
}
/* O desenho de abertura do Agora, como o caderno do ResolvIA e a etiqueta do InventarIA: um ingresso de cinema na cor do app. O número grande é o
   que sai hoje, os episódios, os filmes e os jogos (a mesma conta do sensor sai_hoje); sem nada hoje, o próximo, com o dia; sem nada com data, os
   títulos da lista. Embaixo, quantos estão na lista e em andamento (as contas dos Gráficos). Sem nenhum título, só o convite */
function ticket() {
  const ts = S.e.titulos, h = todayISO();
  if (!ts.length) return '';
  const theyLeave = thatGoOut(ts), ofDay = theyLeave.filter(t => leaves(t) === leaves(theyLeave[0])), n = ofDay.length, advances = ts.filter(t => inProgress(t) || readingBook(t) || playingGame(t)).length;
  const parts = [[ts.length, ts.length === 1 ? 'título na lista' : 'títulos na lista'], [advances, 'em andamento']].filter(p => p[0]);
  let labelText, num, unit = '', name = '', spoken;
  if (!n) {
    const [q, tit] = parts.shift();
    [labelText, num, unit, spoken] = ['Na lista', q, tit.split(' ')[0], `${q} ${tit}`];
  } else if (leaves(theyLeave[0]) === h) {
    const partsH = [['serie', 'episódio', 'episódios'], ['filme', 'filme', 'filmes'], ['jogo', 'jogo', 'jogos']]
      .map(([k, one, several]) => [ofDay.filter(t => t.tipo === k).length, one, several]).filter(p => p[0]).map(p => plural(...p));
    const everything = togetherList(partsH);
    [labelText, num, unit] = [n === 1 ? 'Sai hoje' : 'Saem hoje', n, partsH.length > 1 ? everything : everything.replace(/^\d+ /, '')];
    spoken = `${labelText}: ${everything}`;
  } else {
    const d = new Date(leaves(theyLeave[0]) + 'T12:00:00'), otherYear = d.getFullYear() !== Number(h.slice(0, 4));
    const f = o => d.toLocaleDateString('pt-BR', o), week = f({ weekday: 'long' }).replace('-feira', '');
    labelText = 'Próximo a sair';
    [num, unit] = day(leaves(theyLeave[0])) === 'amanhã' ? ['Amanhã', ''] : [f({ day: '2-digit', month: '2-digit' }), otherYear ? `de ${d.getFullYear()}` : week];
    name = ofDay[0].nome + (n > 1 ? ` e mais ${n - 1}` : '');
    spoken = `${labelText}: ${name}, ${unit === week ? `${week}, ${num}` : `${num} ${unit}`.trim().toLowerCase()}`;
  }
  return html`<div class="ticket" role="img" aria-label="${[spoken].concat(parts.map(p => p.join(' '))).join('. ')}."><div class="ticket-body"><div class="ticket-t"><p class="ticket-rot">${labelText}</p>
      <p class="ticket-n">${num}${unit ? html`<small>${unit}</small>` : ''}</p>${name ? html`<p class="ticket-name">${name}</p>` : ''}</div>
      ${parts.length ? html`<p class="ticket-l">${parts.map(([q, x]) => html`<span><b>${q}</b> ${x}</span>`)}</p>` : ''}</div><div class="ticket-stub"><span class="ticket-play">${ic('play')}</span></div></div>`;
}
// O arquivo dos dados não abriu: a casa sabe, em vez de ver uma lista vazia
export const didNotOpen = () => `Não consegui abrir os dados guardados. Nada foi apagado. ${manages() ? 'Restaure um backup ou importe um arquivo.' : 'Quem administra pode restaurar uma versão.'}`;
export const didNotOpenCard = () => card('nao-abriu', 'alert', 'Os dados não abriram', html`<p class="lead">${didNotOpen()}</p>
      ${manages() ? html`<div class="actions"><button class="btn out" data-a="ver-zips" data-v="backups">${ic('archive-restore', 'ic-s')}Ver backups</button></div>` : ''}`);
// e quando o app voltou sozinho à última versão boa, até alguém tocar em Entendi
const returnedCard = () => S.e.voltou ? card('voltou', 'alert', 'Os dados não abriram', html`<p class="lead">O arquivo dos dados estragou. Voltei à versão de ${dateTime(S.e.voltou)}. O que mudou depois dela se perdeu.</p>
      <div class="actions${manages() ? ' two-cols' : ''}"><button class="btn out" data-a="entendi">${ic('check', 'ic-s')}Entendi</button>${manages() ? html`<button class="btn out" data-a="ver-zips" data-v="versoes">${ic('archive-restore', 'ic-s')}Ver versões</button>` : ''}</div>`) : '';
// a casa nova. Uma frase, o passo certo (as contas, que sem elas nada é achado; depois, o primeiro título) e até três opções embaixo
function beginning(missingTV, missingJG) {
  const l = enabled(), wants = [l.some(isTV) && 'ver', l.includes('jogo') && 'jogar', l.includes('livro') && 'ler'].filter(Boolean);
  const home = wants.length > 1 ? `${wants.slice(0, -1).join(', ')} ou ${wants[wants.length - 1]}` : wants[0] || 'ver';
  const sentence = missingTV && missingJG ? `Conecte as contas grátis do TMDB e da Twitch para o OdisseIA achar ${kindsOn({ filme: 'os filmes', serie: 'as séries', jogo: 'os jogos' })}.`
    : missingTV ? `Ponha a chave grátis do TMDB para o OdisseIA achar ${kindsOn({ filme: 'os filmes', serie: 'as séries' })}.`
      : missingJG ? 'Conecte a conta grátis da Twitch para o OdisseIA achar os jogos.' : `Adicione o que a casa quer ${home}.`;
  const accounts = html`<button class="btn pri" data-a="ir-config" data-v="integracoes">${ic('key', 'ic-s')}${missingTV && missingJG ? 'Conectar as contas' : missingTV ? 'Pôr a chave' : 'Conectar a conta'}</button>`;
  const add = className => html`<button class="btn ${className}" data-a="adicionar">${ic('plus', 'ic-s')}Adicionar</button>`;
  return noClose(() => card('comeco', 'flag', 'Vamos começar', html`<p class="lead">${sentence}</p>
      <div class="intro-acts">${missingTV || missingJG ? chunks([accounts, add('out')]) : add('new-button')}${l.includes('livro') ? '' : html`<button class="btn out" data-a="aj-tipo" data-k="livro">${ic('book-open', 'ic-s')}Ligar os livros</button>`}${manages() ? html`<button class="btn out" data-a="ir-config" data-v="dados">${ic('subir', 'ic-s')}Importar backup</button>` : ''}</div>`));
}
export function screenNow() {
  const e = S.e, ts = e.titulos;
  let h = doMerge(top('Agora'));
  if (e.nao_abriu) return doMerge(h, didNotOpenCard());
  // No celular, o ingresso logo embaixo do título; no computador, o primeiro do mosaico, com um cartão ao lado
  const ing = ticket(), side = withSide();
  h = doMerge(h, returnedCard(), togetherCard(), side ? '' : ing);
  const l = enabled(), missingTV = !e.tmdb.chave && l.some(isTV), missingJG = !e.igdb.chave && l.includes('jogo');
  if (!ts.length) return doMerge(h, beginning(missingTV, missingJG));
  if (missingTV || missingJG) {
    const txt = missingTV && missingJG ? html`Para procurar ${kindsOn({ filme: 'filmes', serie: 'séries' })}, crie a chave grátis no ${site('https://www.themoviedb.org/settings/api', 'TMDB')}. Para os jogos, crie um app grátis no ${site('https://dev.twitch.tv/console', 'Twitch Developers')}. Depois, cole tudo em Configurações.`
      : missingTV ? html`Para procurar ${kindsOn({ filme: 'os filmes', serie: 'as séries' })}, crie a sua chave grátis no ${site('https://www.themoviedb.org/settings/api', 'TMDB')} e cole em Configurações.`
        : html`Para procurar os jogos, crie um app grátis no ${site('https://dev.twitch.tv/console', 'Twitch Developers')}. Cole o Client ID e o Client Secret em Configurações.`;
    h = doMerge(h, card('comeco', 'key', 'Comece aqui', html`<p class="lead">${txt}</p><p class="lead">Os livros não pedem conta.</p>
        <div class="actions${l.includes('livro') ? '' : ' two-cols'}">${l.includes('livro') ? '' : html`<button class="btn out" data-a="aj-tipo" data-k="livro">${ic('book-open', 'ic-s')}Ligar os livros</button>`}<button class="btn pri" data-a="ir-config" data-v="integracoes">${ic('key', 'ic-s')}${missingTV && missingJG ? 'Conectar as contas' : missingTV ? 'Pôr a chave' : 'Conectar a conta'}</button></div>`));
  }
  // O Abrir tudo e o Fechar tudo dos cartões, sem busca: no fim da linha fina, à direita, antes deles: no computador, o mosaicG. A Ordem
  // dos cartões, como nos Gráficos e no Agora dos outros apps, no fim da aba
  const cs = cardsOf('agora'), cardList = chunks(cs.filter(r => !r.off).map(r => r.html())), body = chunks([side ? ing : '', cardList]);
  h = doMerge(h, html`<div class="fold-all-line now-fold-all"><button type="button" class="fold-all-button" data-cabecas=".card > .rot" data-escopo="#app" data-min="1" hidden></button></div>`);
  if (cardList) h = doMerge(h, html`<div class="g-mosaic">${body}</div>`);
  else if (cs.some(r => r.off && r.html())) h = doMerge(h, html`${body}<p class="empty-text gr-all-off">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>`);
  else h = doMerge(h, body, card('nada-agora', 'film', 'Nada esperando', html`<p class="lead">Tudo o que está na lista já foi concluído.</p>
        <div class="actions"><button class="btn new-button" data-a="adicionar">${ic('plus', 'ic-s')}Adicionar</button></div>`));
  return doMerge(h, orderButton('agora'));
}
