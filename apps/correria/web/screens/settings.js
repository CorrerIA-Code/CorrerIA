/* As Configurações: as abas e os cartões. */
import { api, askFor } from "../api/server.js";
import { keyCard, speakCard, iaCard } from "../components/ai-card.js";
import { usageCard } from "../components/ai-usage.js";
import { tabsOf, stored, ic } from "../components/icons.js";
import { WAS_MISSING, againNewsBadge, came } from "../components/news-badge.js";
import { hubCard } from "../components/quota.js";
import { searchTxt, searchField } from "../components/search.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, currentColor, foldAllB, label, rowTitle } from "../core/theme.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome, noSite } from "../shared/house.js";
import { attrs, asText, html, chunks, valorVivo } from "../shared/lit.js";
import { PALETTE } from "../shared/palette.js";
import { alexaCard } from "./alexa.js";
import { searchCardBoards, boardCard, joinAnd } from "./boards.js";
import { mcpsCard } from "./external-mcps.js";
import { googleCard, outlookCard } from "./google-outlook.js";
import { sensorsCard, screenTop } from "./more.js";
import { codingCard } from "./program.js";
import { summaryCard, noAccent } from "./rounds.js";
import { appsCard, peopleCard, webhookCard, whatsAppCard, onPhone } from "./settings-apps.js";
import { dataCard } from "./settings-data.js";
import { speakersCard, homeCard, phoneCard, voiceCard } from "./settings-house.js";
import { mcpCard, messagesCard } from "./settings-mcp.js";
import { approveCard, noticesCard, conversationsCard, memoryCard, roundsCard, shortDate, whoGets } from "./settings-messages.js";
import { notebookCard, fullScreenCard, youTubeCard } from "./settings-screen.js";
import { airCard, serviceKeyCard, tavilyCard } from "./settings-services.js";
import { pageReaderCard } from "./page-reader.js";
import { trackingCard } from "./parcel-tracking.js";
import { topicsCard } from "./followed-topics.js";
import { watchCard } from "./watched-pages.js";
import { radioCard } from "./radio.js";
import { spotifySettingsCard } from "./spotify-settings.js";
import { telegramCard } from "./telegram.js";

// O pedido de uma IA para conectar, no alto das Opções e da Conversa; numa conversa com mensagens, embaixo da última, onde a tela abre
export function pendingItems(e) {
  const n = ((e.mcp || {}).pedidos || []).length;
  if (!n || (S.tela === 'opcoes' && S.aba === 'mcp')) return '';
  return html`<button class="notice-top" data-a="ir-mcp">${ic('plug', 'ic-s')}<span>${n === 1 ? asText(e.mcp.pedidos[0].nome) + ' quer se conectar' : n + ' pedidos para conectar'}</span>${ic('chev', 'ic-s')}</button>`;
}
/* O arquivo dos dados estragou. O app voltou sozinho à última versão boa (o aviso fica até alguém tocar em Entendi) ou, sem nenhuma, não
   grava nada por cima até restaurar, importar ou começar do zero. O cartão fica no alto de onde o app começa; numa conversa com
   mensagens, embaixo da última, que é onde a tela abre. */
export const didNotOpen = () => `Não consegui abrir os dados guardados. Nada foi apagado. ${manages() ? 'Restaure um backup ou importe um arquivo.' : 'Quem administra pode restaurar uma versão.'}`;
export function dataNotice(e) {
  const d = e.dados || {};
  if (!d.nao_abriu && !d.voltou) return '';
  const owner = manages(), view = (v, iconName, name) => html`<button class="btn out" data-a="janela" data-v="${v}">${ic(iconName, 'ic-s')}${name}</button>`;
  return html`<section class="card" id="dados-aviso">${hdr('alert', 'Os dados não abriram')}
      <p class="lead">${d.nao_abriu ? didNotOpen() : `O arquivo ${asText(d.de || 'dos dados')} estragou. Voltei à versão de ${asText(shortDate(d.voltou).replace(' ', ', '))}. O que mudou depois dela se perdeu.`}</p>
      ${d.nao_abriu ? (owner ? html`<div class="data-actions">${view('backups', 'archive-restore', 'Ver backups')}</div>` : '')
      : html`<div class="data-actions${owner ? ' two-cols' : ''}"><button class="btn out" data-a="dados-entendi">${ic('check', 'ic-s')}Entendi</button>${owner ? view('versoes', 'archive-restore', 'Ver versões') : ''}</div>`}</section>`;
}
// O que está embaixo da última mensagem, para saber se chegou algo ali: '' sem nada
export function bottomNotices(e) {
  if (!pendingItems(e) && !dataNotice(e)) return '';
  const requests = (e.mcp || {}).pedidos || [], d = e.dados || {};
  return JSON.stringify([pendingItems(e) && (requests.length === 1 ? requests[0].nome : requests.length), d.nao_abriu, d.voltou, d.de]);
}
export function options(e) {
  const tab = tabsOf().some(([k]) => k === S.aba) ? S.aba : 'apps';
  const bodyOf = tab => tab === 'whatsapp' ? chunks([whatsAppCard(e), e.config.whatsapp ? chunks([webhookCard(e), peopleCard(e), messagesCard(e)]) : '']) : tab === 'mcp' ? chunks([mcpCard(e), mcpsCard(e)])
    : tab === 'dados' ? dataCard(e) : tab === 'aparencia' ? chunks([themeCard(), colorCard(e)]) : tab === 'opcoes' ? chunks([boardCard(e), searchCardBoards(e), e.ia_on !== false ? chunks([summaryCard(e), roundsCard(e), conversationsCard()]) : '', noticesCard(e), fullScreenCard(e), accessCard(), shortcutCard(e), approveCard(e)])
      : chunks([appsCard(e), iaCard(e), e.ia_on !== false ? chunks([memoryCard(), speakCard(e), usageCard(e)]) : '', keyCard(e, 'gemini'), keyCard(e, 'claude'), keyCard(e, 'chatgpt'), keyCard(e, 'openrouter'), hubCard(e), e.ia_on !== false ? chunks([telegramCard(e), tavilyCard(e)]) : '', pageReaderCard(e), watchCard(e), e.ia_on !== false ? topicsCard(e) : '', airCard(e), serviceKeyCard(e, 'safe_browsing'), homeCard(e), speakersCard(e), radioCard(e), voiceCard(e), alexaCard(e), codingCard(e), phoneCard(e), e.cheia && e.youtube && e.youtube.ligado ? youTubeCard(e) : '', spotifySettingsCard(e), notebookCard(e), googleCard(e), outlookCard(e), trackingCard(e), sensorsCard(e)]);  // Sem a IA, some o que é dela; O YouTube
  // Com algo escrito na busca, os cartões de todas as abas, um embaixo do outro, e o filtro pelo texto de cada um
  const search = !!noAccent(searchTxt('config'));
  // Por um instante (S.cfgTodas), os cartões de todas as abas, e o Abrir tudo e o Fechar tudo tocam em todos
  const body = search || S.cfgTodas ? chunks(tabsOf().map(([k]) => bodyOf(k))) : bodyOf(tab);
  // O estado do WhatsApp só na aba dele (o MCP funciona sem o WhatsApp)
  return html`${screenTop('Configurações', 'Mais')}
      ${pendingItems(e)}
      ${searchField('config', 'Procurar', foldAllB('.card > .rot', '#app', { allTabs: true }))}
      ${search ? '' : html`<div class="tab-row-wrap"><nav class="tab-row" role="tablist" aria-label="Configurações">${tabsOf().map(([k, n, i]) => html`<button role="tab" aria-selected="${k === tab}" class="${k === tab ? 'on' : ''}" data-a="aba" data-v="${k}">${ic(i, 'ic-s')}<span>${n}</span></button>`)}</nav>
        <span class="tab-row-end at-left" aria-hidden="true">${ic('back', 'ic-s')}</span><span class="tab-row-end at-right" aria-hidden="true">${ic('chev', 'ic-s')}</span></div>`}
      <div class="cfg-grid">${body}</div>`;
}
// Mais, um menu como nos outros apps: Configurações e, por último, Sobre (cada um na sua tela)
/* Um cartão por app com o que a casa fez no ano (api/ano). Os valores em dinheiro só vêm com a chave ligada, neste aparelho. O ano de antes só
   aparece para escolher se algum app já contava nele (o `antes` do servidor). */
export const BRL_YEAR = 'correria.anoReais';
export const brlYear = () => stored(BRL_YEAR) === '1';
const THEMES = [['auto', 'Sistema', 'phone'], ['claro', 'Claro', 'sun'], ['escuro', 'Escuro', 'moon']];
function themeCard() {
  return html`<section class="card" id="tema">${hdr('contrast', 'Tema')}<p class="lead">Cada aparelho guarda a sua escolha. Sistema segue o do ${noSite() ? 'aparelho' : 'Home Assistant'}.</p>
      <div class="theme-list" role="radiogroup" aria-label="Tema">${THEMES.map(([k, n, i]) => html`<button role="radio" aria-checked="${S.tema === k}" class="${S.tema === k ? 'on' : ''}" data-a="tema" data-v="${k}">${ic(i)}<span>${n}</span></button>`)}</div></section>`;
}
const TAG = 'M8 0h20a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8L0 13V7z', HOLE = 'M9.7 10a2.7 2.7 0 1 0-5.4 0a2.7 2.7 0 1 0 5.4 0z';
function colorCard(e) {
  const ap = e.aparencia || {}, day = ap.cor_dia !== false, current = currentColor(e);
  return html`<section class="card" id="cor">${hdr('palette', 'Cor do módulo')}<p class="lead">Vale para todos os aparelhos.</p>
      <div class="line-sw"><div>${rowTitle('calendar', 'Cor do dia')}<span>Muda a cor do módulo todo dia, a mesma em todos os módulos.</span></div>
        <button class="sw${day ? ' on' : ''}" data-a="cor-dia" role="switch" aria-checked="${day}" aria-label="Cor do dia"></button></div>
      <div class="colors" role="radiogroup" aria-label="Cor do módulo">${PALETTE.map(c => html`<button class="tsw${c.id === current ? ' on' : ''}" role="radio" aria-checked="${c.id === current}" style="--a:${c.fill}" data-a="cor" data-v="${c.id}">
        <svg viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="${TAG}"/><path class="sw-gap" d="${TAG}"/><path class="sw-fill" d="${TAG + HOLE}"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg><span>${c.nome}</span></button>`)}</div></section>`;
}

// Os logins do Home Assistant que abrem o CorrerIA. Só quem administra vê e muda, e entra sempre. O servidor confere cada pedido (o access_control.py)
function accessCard() {
  const A = S.acesso;
  if (!manages() || (A && !A.administra)) return '';
  if (!A && !WAS_MISSING.acesso) loadAccess();
  const bt = (a, v, on, i, n, extra = null) => html`<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${v}" aria-pressed="${on}" ${attrs(extra)}>${ic(i, 'ic-s')}${n}</button>`;
  const body = !A ? (WAS_MISSING.acesso ? againNewsBadge('acesso') : html`<p class="tip-text">Procurando os logins da casa…</p>`)
    : html`<div class="chips-time" role="group" aria-label="Quem abre este módulo">${bt('acesso-todos', '1', A.todos, 'users', 'Todos da casa')}${bt('acesso-todos', '', !A.todos, 'user', 'Só alguns')}</div>${A.todos ? '' : html`
      <div class="sub-op"><div class="sub-box"><div class="form-field">${rowTitle('users', 'Quem pode abrir')}
        <div class="chips-time" role="group" aria-label="Quem pode abrir">${A.logins.map(u => bt('acesso-quem', u.id, u.pode, u.admin ? 'lock' : 'user', u.nome, u.admin ? { disabled: true } : null))}</div>
        <span class="tip-text">Quem administra sempre abre. Os outros veem só um aviso, sem nenhum dado.</span></div></div></div>`}`;
  return html`<section class="card" id="quem-abre">${hdr('lock', 'Quem abre este módulo')}${body}</section>`;
}
export function loadAccess() {
  if (S.acessoPedido) return;
  S.acessoPedido = askFor('acesso').then(r => { S.acesso = r; came('acesso'); }, err => { WAS_MISSING.acesso = err; }).then(() => { S.acessoPedido = null; render(); });
}
export const writeAccess = c => api.post('acesso', c);

// Atalho no celular (igual em todos os apps da família): o caminho do app no Home Assistant, para um ícone na tela inicial
// que abre o app direto (Atalho fixado do app do Home Assistant no Android). Fora do Home Assistant, não aparece.
function shortcutCard(e) {
  if (!e.atalho) return '';
  return html`<section class="card" id="atalho">${hdr('phone', 'Atalho no celular')}<p class="lead">Um ícone na tela inicial do celular que abre o CorrerIA direto.</p>
      <ol class="instructions"><li>No app do Home Assistant: <b>Configurações › Aplicativo complementar › Gerenciar atalhos</b>.</li><li>Em <b>Atalho fixado</b>, escolha o tipo <b>Painel</b> e cole o <b>Caminho</b> abaixo.</li></ol>
      <div class="form-field">${label('f-shortcut', 'phone', 'Caminho')}<div class="copy-button stack"><input id="f-shortcut" class="inp" readonly .value=${valorVivo(e.atalho)}><button class="btn out" data-a="copiar" data-v="f-shortcut" aria-label="Copiar o caminho">${ic('copy', 'ic-s')}Copiar</button></div></div></section>`;
}
/* O aviso no sino de um app que parou e o de um modelo novo no celular; cada um só com o que ele olha: um app ligado, a chave de uma IA */
/* O que conta, por tipo; o que está ligado ou aberto agora, para tirar do aviso o que fica ligado de propósito; e quem está sem localização, que é o
   que faz o aviso calar ou se enganar */
const LEFT = [['luzes', 'Luzes', 'luz'], ['ar', 'Ar e ventilador', 'wind'], ['aberturas', 'Portas e janelas', 'door-open'], ['tv', 'TV e som', 'tv'], ['chuva', 'Chuva com janela aberta', 'cloud-rain']];
export function loadLeft() {
  return askFor('saiu').then(r => { S.saiu = r; came('saiu'); render(); }).catch(err => { WAS_MISSING.saiu = err; render(); });
}
export function leftOptions(Q) {
  if (!S.saiuPedido) { S.saiuPedido = true; loadLeft(); }
  const R = S.saiu, account = new Set(Q.conta), outside = new Set(Q.fora), without = (R || {}).sem || [];
  const chip = (a, v, on, iconName, name) => html`<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${v}" aria-pressed="${on}">${ic(iconName, 'ic-s')}${name}</button>`;
  const missing = txt => html`<p class="tip-text round-no-notice">${ic('alert', 'ic-s')}${txt}</p>`;
  const iconName = t => (LEFT.find(([k]) => k === t) || [0, 0, 'plug'])[2];
  return html`${!R ? '' : R.ninguem ? missing('Falta a localização' + (ofHome().ha ? ': ligue no app do Home Assistant de cada celular.' : `. ${onPhone('Localização')}`))
    : (R.mudas || []).length ? missing(`Sem notícia de ${asText(joinAnd(R.mudas))} agora. Enquanto isso, o aviso não sai.`)
      : without.length ? missing(`${asText(joinAnd(without))} ${without.length === 1 ? 'não tem' : 'não têm'} localização: sem mais ninguém em casa, o CorrerIA acha que ela está vazia.`) : ''}
      <div class="form-field">${rowTitle('list-checks', 'O que conta')}
        <div class="chips-time" role="group" aria-label="O que conta">${LEFT.map(([k, n, i]) => chip('saiu-conta', k, account.has(k), i, n))}</div></div>
      ${!account.size ? '' : html`<div class="form-field" id="left-now">${rowTitle('plug', 'Ligado ou aberto agora')}
        ${WAS_MISSING.saiu ? againNewsBadge('saiu') : !R ? html`<span class="tip-text">Olhando a casa…</span>` : !R.agora.length ? html`<span class="tip-text">Nada.</span>`
  : html`<div class="chips-time one" role="group" aria-label="Ligado ou aberto agora">${R.agora.map(x => chip('saiu-fora', x.id, !outside.has(x.id), iconName(x.tipo), x.nome))}</div><span class="tip-text">Desmarque o que pode ficar assim.</span>`}</div>`}
      ${whoGets({ para: Q.para }, 'saiu-pessoa', 'saiu-testar', 'Escolha quem recebe.')}`;
}
