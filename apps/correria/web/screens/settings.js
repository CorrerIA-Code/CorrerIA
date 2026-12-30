/* As Configurações: as abas e os cartões. */
import { api, pedir } from "../api/server.js";
import { cardChave, cardFalar, cardIA } from "../components/ai-card.js";
import { cardUso } from "../components/ai-usage.js";
import { abasDe, guardada, ic } from "../components/icons.js";
import { FALTOU, deNovo, veio } from "../components/news-badge.js";
import { cardCentral } from "../components/quota.js";
import { buscaTxt, campoBusca } from "../components/search.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab, corAtual, dobrarTudoB, rotulo, tituloLinha } from "../core/theme.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa, noSite } from "../shared/house.js";
import { attrs, emTexto, html, pedacos, valorVivo } from "../shared/lit.js";
import { PALETA } from "../shared/palette.js";
import { cardAlexa } from "./alexa.js";
import { cardProcurar, cardQuadro, juntarE } from "./boards.js";
import { cardMcps } from "./external-mcps.js";
import { cardGoogle, cardOutlook } from "./google-outlook.js";
import { cardSensores, topoTela } from "./more.js";
import { cardProgramar } from "./program.js";
import { cardResumo, semAcento } from "./rounds.js";
import { cardApps, cardPessoas, cardWebhook, cardWhatsApp, noCel } from "./settings-apps.js";
import { cardDados } from "./settings-data.js";
import { cardCaixas, cardCasa, cardCelular, cardVoz } from "./settings-house.js";
import { cardMcp, cardMensagens } from "./settings-mcp.js";
import { cardAprovar, cardAvisos, cardConversas, cardMemoria, cardRondas, dataCurta, quemRecebe } from "./settings-messages.js";
import { cardNotebook, cardTelaCheia, cardYouTube } from "./settings-screen.js";
import { airCard, keyCard, tavilyCard } from "./settings-services.js";
import { pageReaderCard } from "./page-reader.js";
import { trackingCard } from "./parcel-tracking.js";
import { topicsCard } from "./followed-topics.js";
import { watchCard } from "./watched-pages.js";
import { radioCard } from "./radio.js";
import { spotifySettingsCard } from "./spotify-settings.js";
import { telegramCard } from "./telegram.js";

// O pedido de uma IA para conectar, no alto das Opções e da Conversa; numa conversa com mensagens, embaixo da última, onde a tela abre
export function pendentes(e) {
  const n = ((e.mcp || {}).pedidos || []).length;
  if (!n || (S.tela === 'opcoes' && S.aba === 'mcp')) return '';
  return html`<button class="aviso-topo" data-a="ir-mcp">${ic('plug', 'ic-s')}<span>${n === 1 ? emTexto(e.mcp.pedidos[0].nome) + ' quer se conectar' : n + ' pedidos para conectar'}</span>${ic('chev', 'ic-s')}</button>`;
}
/* O arquivo dos dados estragou. O app voltou sozinho à última versão boa (o aviso fica até alguém tocar em Entendi) ou, sem nenhuma, não
   grava nada por cima até restaurar, importar ou começar do zero. O cartão fica no alto de onde o app começa; numa conversa com
   mensagens, embaixo da última, que é onde a tela abre. */
export const naoAbriu = () => `Não consegui abrir os dados guardados. Nada foi apagado. ${administra() ? 'Restaure um backup ou importe um arquivo.' : 'Quem administra pode restaurar uma versão.'}`;
export function avisoDados(e) {
  const d = e.dados || {};
  if (!d.nao_abriu && !d.voltou) return '';
  const dono = administra(), ver = (v, icone, nome) => html`<button class="btn out" data-a="janela" data-v="${v}">${ic(icone, 'ic-s')}${nome}</button>`;
  return html`<section class="card" id="dados-aviso">${cab('alert', 'Os dados não abriram')}
      <p class="lead">${d.nao_abriu ? naoAbriu() : `O arquivo ${emTexto(d.de || 'dos dados')} estragou. Voltei à versão de ${emTexto(dataCurta(d.voltou).replace(' ', ', '))}. O que mudou depois dela se perdeu.`}</p>
      ${d.nao_abriu ? (dono ? html`<div class="dados-acoes">${ver('backups', 'archive-restore', 'Ver backups')}</div>` : '')
      : html`<div class="dados-acoes${dono ? ' dois' : ''}"><button class="btn out" data-a="dados-entendi">${ic('check', 'ic-s')}Entendi</button>${dono ? ver('versoes', 'archive-restore', 'Ver versões') : ''}</div>`}</section>`;
}
// O que está embaixo da última mensagem, para saber se chegou algo ali: '' sem nada
export function bottomNotices(e) {
  if (!pendentes(e) && !avisoDados(e)) return '';
  const requests = (e.mcp || {}).pedidos || [], d = e.dados || {};
  return JSON.stringify([pendentes(e) && (requests.length === 1 ? requests[0].nome : requests.length), d.nao_abriu, d.voltou, d.de]);
}
export function opcoes(e) {
  const aba = abasDe().some(([k]) => k === S.aba) ? S.aba : 'apps';
  const corpoDe = aba => aba === 'whatsapp' ? pedacos([cardWhatsApp(e), e.config.whatsapp ? pedacos([cardWebhook(e), cardPessoas(e), cardMensagens(e)]) : '']) : aba === 'mcp' ? pedacos([cardMcp(e), cardMcps(e)])
    : aba === 'dados' ? cardDados(e) : aba === 'aparencia' ? pedacos([cardTema(), cardCor(e)]) : aba === 'opcoes' ? pedacos([cardQuadro(e), cardProcurar(e), e.ia_on !== false ? pedacos([cardResumo(e), cardRondas(e), cardConversas()]) : '', cardAvisos(e), cardTelaCheia(e), cardAcesso(), cardAtalho(e), cardAprovar(e)])
      : pedacos([cardApps(e), cardIA(e), e.ia_on !== false ? pedacos([cardMemoria(), cardFalar(e), cardUso(e)]) : '', cardChave(e, 'gemini'), cardChave(e, 'claude'), cardChave(e, 'chatgpt'), cardChave(e, 'openrouter'), cardCentral(e), telegramCard(e), tavilyCard(e), pageReaderCard(e), watchCard(e), e.ia_on !== false ? topicsCard(e) : '', airCard(e), keyCard(e, 'safe_browsing'), cardCasa(e), cardCaixas(e), radioCard(e), cardVoz(e), cardAlexa(e), cardProgramar(e), cardCelular(e), e.cheia && e.youtube && e.youtube.ligado ? cardYouTube(e) : '', spotifySettingsCard(e), cardNotebook(e), cardGoogle(e), cardOutlook(e), trackingCard(e), cardSensores(e)]);  // Sem a IA, some o que é dela; O YouTube
  // Com algo escrito na busca, os cartões de todas as abas, um embaixo do outro, e o filtro pelo texto de cada um
  const busca = !!semAcento(buscaTxt('config'));
  // Por um instante (S.cfgTodas), os cartões de todas as abas, e o Abrir tudo e o Fechar tudo tocam em todos
  const corpo = busca || S.cfgTodas ? pedacos(abasDe().map(([k]) => corpoDe(k))) : corpoDe(aba);
  // O estado do WhatsApp só na aba dele (o MCP funciona sem o WhatsApp)
  return html`${topoTela('Configurações', 'Mais')}
      ${pendentes(e)}
      ${campoBusca('config', 'Procurar', dobrarTudoB('.card > .rot', '#app', { allTabs: true }))}
      ${busca ? '' : html`<div class="abas-wrap"><nav class="abas" role="tablist" aria-label="Configurações">${abasDe().map(([k, n, i]) => html`<button role="tab" aria-selected="${k === aba}" class="${k === aba ? 'on' : ''}" data-a="aba" data-v="${k}">${ic(i, 'ic-s')}<span>${n}</span></button>`)}</nav>
        <span class="abas-fim esq" aria-hidden="true">${ic('back', 'ic-s')}</span><span class="abas-fim dir" aria-hidden="true">${ic('chev', 'ic-s')}</span></div>`}
      <div class="cfg-grade">${corpo}</div>`;
}
// Mais, um menu como nos outros apps: Configurações e, por último, Sobre (cada um na sua tela)
/* Um cartão por app com o que a casa fez no ano (api/ano). Os valores em dinheiro só vêm com a chave ligada, neste aparelho. O ano de antes só
   aparece para escolher se algum app já contava nele (o `antes` do servidor). */
export const ANO_REAIS = 'correria.anoReais';
export const anoReais = () => guardada(ANO_REAIS) === '1';
const TEMAS = [['auto', 'Sistema', 'phone'], ['claro', 'Claro', 'sun'], ['escuro', 'Escuro', 'moon']];
function cardTema() {
  return html`<section class="card" id="tema">${cab('contrast', 'Tema')}<p class="lead">Cada aparelho guarda a sua escolha. Sistema segue o do ${noSite() ? 'aparelho' : 'Home Assistant'}.</p>
      <div class="temas" role="radiogroup" aria-label="Tema">${TEMAS.map(([k, n, i]) => html`<button role="radio" aria-checked="${S.tema === k}" class="${S.tema === k ? 'on' : ''}" data-a="tema" data-v="${k}">${ic(i)}<span>${n}</span></button>`)}</div></section>`;
}
const TAG = 'M8 0h20a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8L0 13V7z', FURO = 'M9.7 10a2.7 2.7 0 1 0-5.4 0a2.7 2.7 0 1 0 5.4 0z';
function cardCor(e) {
  const ap = e.aparencia || {}, dia = ap.cor_dia !== false, atual = corAtual(e);
  return html`<section class="card" id="cor">${cab('palette', 'Cor do módulo')}<p class="lead">Vale para todos os aparelhos.</p>
      <div class="linha-sw"><div>${tituloLinha('calendar', 'Cor do dia')}<span>Muda a cor do módulo todo dia, a mesma em todos os módulos.</span></div>
        <button class="sw${dia ? ' on' : ''}" data-a="cor-dia" role="switch" aria-checked="${dia}" aria-label="Cor do dia"></button></div>
      <div class="cores" role="radiogroup" aria-label="Cor do módulo">${PALETA.map(c => html`<button class="tsw${c.id === atual ? ' on' : ''}" role="radio" aria-checked="${c.id === atual}" style="--a:${c.fill}" data-a="cor" data-v="${c.id}">
        <svg viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="${TAG}"/><path class="sw-gap" d="${TAG}"/><path class="sw-fill" d="${TAG + FURO}"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg><span>${c.nome}</span></button>`)}</div></section>`;
}

// Os logins do Home Assistant que abrem o CorrerIA. Só quem administra vê e muda, e entra sempre. O servidor confere cada pedido (o access_control.py)
function cardAcesso() {
  const A = S.acesso;
  if (!administra() || (A && !A.administra)) return '';
  if (!A && !FALTOU.acesso) carregarAcesso();
  const bt = (a, v, on, i, n, extra = null) => html`<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${v}" aria-pressed="${on}" ${attrs(extra)}>${ic(i, 'ic-s')}${n}</button>`;
  const corpo = !A ? (FALTOU.acesso ? deNovo('acesso') : html`<p class="dica">Procurando os logins da casa…</p>`)
    : html`<div class="chips-tempo" role="group" aria-label="Quem abre este módulo">${bt('acesso-todos', '1', A.todos, 'users', 'Todos da casa')}${bt('acesso-todos', '', !A.todos, 'user', 'Só alguns')}</div>${A.todos ? '' : html`
      <div class="sub-op"><div class="sub-box"><div class="campo">${tituloLinha('users', 'Quem pode abrir')}
        <div class="chips-tempo" role="group" aria-label="Quem pode abrir">${A.logins.map(u => bt('acesso-quem', u.id, u.pode, u.admin ? 'lock' : 'user', u.nome, u.admin ? { disabled: true } : null))}</div>
        <span class="dica">Quem administra sempre abre. Os outros veem só um aviso, sem nenhum dado.</span></div></div></div>`}`;
  return html`<section class="card" id="quem-abre">${cab('lock', 'Quem abre este módulo')}${corpo}</section>`;
}
export function carregarAcesso() {
  if (S.acessoPedido) return;
  S.acessoPedido = pedir('acesso').then(r => { S.acesso = r; veio('acesso'); }, err => { FALTOU.acesso = err; }).then(() => { S.acessoPedido = null; render(); });
}
export const gravarAcesso = c => api.post('acesso', c);

// Atalho no celular (igual em todos os apps da família): o caminho do app no Home Assistant, para um ícone na tela inicial
// que abre o app direto (Atalho fixado do app do Home Assistant no Android). Fora do Home Assistant, não aparece.
function cardAtalho(e) {
  if (!e.atalho) return '';
  return html`<section class="card" id="atalho">${cab('phone', 'Atalho no celular')}<p class="lead">Um ícone na tela inicial do celular que abre o CorrerIA direto.</p>
      <ol class="passos"><li>No app do Home Assistant: <b>Configurações › Aplicativo complementar › Gerenciar atalhos</b>.</li><li>Em <b>Atalho fixado</b>, escolha o tipo <b>Painel</b> e cole o <b>Caminho</b> abaixo.</li></ol>
      <div class="campo">${rotulo('f-atalho', 'phone', 'Caminho')}<div class="copiar pilha"><input id="f-atalho" class="inp" readonly .value=${valorVivo(e.atalho)}><button class="btn peq out" data-a="copiar" data-v="f-atalho" aria-label="Copiar o caminho">${ic('copy', 'ic-s')}Copiar</button></div></div></section>`;
}
/* O aviso no sino de um app que parou e o de um modelo novo no celular; cada um só com o que ele olha: um app ligado, a chave de uma IA */
/* O que conta, por tipo; o que está ligado ou aberto agora, para tirar do aviso o que fica ligado de propósito; e quem está sem localização, que é o
   que faz o aviso calar ou se enganar */
const SAIU = [['luzes', 'Luzes', 'luz'], ['ar', 'Ar e ventilador', 'wind'], ['aberturas', 'Portas e janelas', 'door-open'], ['tv', 'TV e som', 'tv'], ['chuva', 'Chuva com janela aberta', 'cloud-rain']];
export function carregarSaiu() {
  return pedir('saiu').then(r => { S.saiu = r; veio('saiu'); render(); }).catch(err => { FALTOU.saiu = err; render(); });
}
export function saiuOpcoes(Q) {
  if (!S.saiuPedido) { S.saiuPedido = true; carregarSaiu(); }
  const R = S.saiu, conta = new Set(Q.conta), fora = new Set(Q.fora), sem = (R || {}).sem || [];
  const chip = (a, v, on, icone, nome) => html`<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${v}" aria-pressed="${on}">${ic(icone, 'ic-s')}${nome}</button>`;
  const falta = txt => html`<p class="dica ronda-sem-aviso">${ic('alert', 'ic-s')}${txt}</p>`;
  const icone = t => (SAIU.find(([k]) => k === t) || [0, 0, 'plug'])[2];
  return html`${!R ? '' : R.ninguem ? falta('Falta a localização' + (daCasa().ha ? ': ligue no app do Home Assistant de cada celular.' : `. ${noCel('Localização')}`))
    : (R.mudas || []).length ? falta(`Sem notícia de ${emTexto(juntarE(R.mudas))} agora. Enquanto isso, o aviso não sai.`)
      : sem.length ? falta(`${emTexto(juntarE(sem))} ${sem.length === 1 ? 'não tem' : 'não têm'} localização: sem mais ninguém em casa, o CorrerIA acha que ela está vazia.`) : ''}
      <div class="campo">${tituloLinha('list-checks', 'O que conta')}
        <div class="chips-tempo" role="group" aria-label="O que conta">${SAIU.map(([k, n, i]) => chip('saiu-conta', k, conta.has(k), i, n))}</div></div>
      ${!conta.size ? '' : html`<div class="campo" id="saiu-agora">${tituloLinha('plug', 'Ligado ou aberto agora')}
        ${FALTOU.saiu ? deNovo('saiu') : !R ? html`<span class="dica">Olhando a casa…</span>` : !R.agora.length ? html`<span class="dica">Nada.</span>`
  : html`<div class="chips-tempo um" role="group" aria-label="Ligado ou aberto agora">${R.agora.map(x => chip('saiu-fora', x.id, !fora.has(x.id), icone(x.tipo), x.nome))}</div><span class="dica">Desmarque o que pode ficar assim.</span>`}</div>`}
      ${quemRecebe({ para: Q.para }, 'saiu-pessoa', 'saiu-testar', 'Escolha quem recebe.')}`;
}
