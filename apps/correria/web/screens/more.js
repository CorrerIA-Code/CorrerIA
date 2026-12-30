/* O Mais, o Sobre e as Novidades da versão. */
import { askFor } from "../api/server.js";
import { ic } from "../components/icons.js";
import { newB } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { hdr, foldAllBt, rowTitle } from "../core/theme.js";
import { GITHUB, ABOUT_WHY, problemUrl, aboutApps, versionsHtml } from "../shared/about.js";
import { ofHome } from "../shared/house.js";
import { html, chunks, excerpts } from "../shared/lit.js";
import { addButton, findButton } from "./add-menu.js";
import { fullScreenButton } from "./chat.js";
import { withAlexa } from "./external-mcps.js";
import { boardsOn } from "./find-things.js";
import { withPackages } from "./gov-emails.js";
import { withProg } from "./program.js";
import { hasRadio } from "./radio.js";
import { iaOn, roundsOn } from "./rounds-ask.js";
import { withPhone } from "./settings-house.js";
import { hasTopics } from "./followed-topics.js";
import { hasWatchedPages } from "./watched-pages.js";

export function moreScreen() {
  const row = (a, iconName, title, txt) => html`<button class="line" data-a="${a}"><span class="rot-ic">${ic(iconName)}</span><span class="line-t"><b>${title}</b><small>${txt}</small></span>${ic('chev', 'ic-s chev')}</button>`;
  // Com a IA ligada, o Agora é a primeira linha; sem ela, é onde o app abre (o ‹ volta para ele): com a barra lateral à vista (lateral, que o DESK
  // desenha de novo), os Gráficos ficam só nela. A linha da barra lateral é a escolha da ronda (Roteiros; Antes Minhas rondas); as Rondas do Mais (a
  // configuração) ficam também no computador
  const side = lateral(), withAI = iaOn(S.e), rounds = S.e && S.e.apps.length && roundsOn(S.e);
  return html`${screenTop('Mais', side ? '' : withAI ? 'Conversa' : 'Gráficos')}
      <section class="card line-card more-list">${withAI && !side ? row('tela-agora', 'chart', 'Gráficos', 'Os módulos, o tempo, a energia e os sensores.') : ''}${rounds ? row('tela-rondas', 'ronda', 'Rondas', 'Os roteiros pelos módulos e o aviso de cada um.') : ''}${withPackages(S.e) ? row('tela-encomendas', 'package', 'Encomendas', 'O que chega hoje e o que está a caminho.') : ''}${hasWatchedPages(S.e) ? row('pw-open', 'eye', 'Páginas vigiadas', 'O que mudou nas páginas que você escolheu.') : ''}${hasTopics(S.e) ? row('tp-open', 'newspaper', 'Assuntos acompanhados', 'O que saiu de novo no que você gosta.') : ''}${withAlexa(S.e) ? row('tela-alexa', 'speaker', 'Alexa', 'Mandar recado ou áudio, e os alarmes.') : ''}${hasRadio(S.e) ? row('tela-radio', 'radio', 'Rádio', 'As favoritas da casa, nesta tela ou nas caixas de som.') : ''}${withProg(S.e) ? row('tela-programar', 'code', 'Programar', 'O Claude Code, o Antigravity e o Codex do seu computador.') : ''}${withPhone(S.e) ? row('tela-celular', 'inbox', 'Do celular', 'O que você compartilhou e falta guardar.') : ''}${rounds && !side ? row('tela-relatorio', 'relatorio', 'Relatório', 'Histórico das rondas, atrasos e PDF.') : ''}${S.e && S.e.apps.length ? row('tela-ano', 'calendar', 'O ano da casa', 'O que a casa fez no ano, módulo por módulo.') : ''}${boardsOn(S.e) ? row('tela-quadros', 'gauge', 'Quadros', 'Os sensores, o tempo e o placar dos Gráficos.') : ''}${row('opcoes', 'gear', 'Configurações', `Integrações, ${withAI ? 'WhatsApp, ' : ''}MCP, dados e aparência.`)}
        ${row('sobre', 'info', 'Sobre', 'CorrerIA Code, os módulos e o GitHub.')}</section>
      <p class="more-see"><b>Correr<span class="ai-mark">IA</span></b><small>v${(S.e && S.e.versao) || ''} · ${withAI ? 'Pergunte e peça a qualquer módulo, aqui ou no WhatsApp.' : 'Os módulos num lugar só.'}</small></p>`;  // O nome, a versão e o que o app é
}

// O que o app é, no alto do Relatório e do Ano; o PDF diz o mesmo (what_it_is, no report_correria.py)
export const whatItIs = () => (iaOn(S.e) ? 'os módulos na Conversa, no WhatsApp e em outras IAs' : 'os módulos num lugar só');

/* ---------- Relatório das rondas (tela + Baixar PDF) */
/* Os nomes da família, na ordem dela, em botões, e no fim o Outro, com o De e o Até (S.rel.de e S.rel.ate, AAAA-MM-DD; o S.rel.cal é o mês aberto de
   um dos dois: {lado, mes, meses}) */
export const REL_DATE_RANGES = [['7d', 'Últimos 7 dias'], ['mes', 'Este mês'], ['mes-passado', 'Mês passado'], ['30d', 'Últimos 30 dias'], ['90d', 'Últimos 3 meses'], ['tudo', 'Tudo']];
export const isoDay = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
export const brDay = iso => iso.split('-').reverse().join('/');
export const addMonth = (ym, n) => { const [y, m] = ym.split('-').map(Number); return isoDay(new Date(y, m - 1 + n, 1)).slice(0, 7); };

/* ---------- Configurações › Integrações › Sensores no Home Assistant (depois do Uso da IA, como nos outros apps) */
// Só os que valem agora (o do WhatsApp com o WhatsApp ligado; o do certificado com o WhatsApp ou o conector MCP); sem nenhum, o cartão some. Os da
// casa com algum app ligado (o das rondas com as Rondas; o do resumo com o Resumo do dia)
const SENSOR_SAYS = {
  'sensor.correria_certificado': 'os dias até o certificado vencer',
  'binary_sensor.correria_whatsapp': 'se o WhatsApp está conectado',
  // Os da casa
  'sensor.correria_hoje_nos_apps': 'quantas coisas dos módulos pedem atenção hoje',
  'sensor.correria_saude_da_casa': 'a nota da casa, de 0 a 100',
  'sensor.correria_rondas_atrasadas': 'quantas rondas passaram do prazo',
  'sensor.correria_resumo_do_dia': 'a hora do último Resumo do dia',
};
export function sensorsCard(e) {
  if (!ofHome().ha) return '';
  const on = !!(e.sensores && e.sensores.ligado);
  const ids = (e.sensores && e.sensores.lista) || Object.keys(SENSOR_SAYS);
  if (!ids.length) return '';
  const itemList = ids.filter(id => SENSOR_SAYS[id]).map(id => [id, SENSOR_SAYS[id]]);
  return html`<section class="card" id="sensores">${hdr('activity', 'Sensores no Home Assistant')}
      <div class="line-sw"><div>${rowTitle('activity', 'Criar sensores')}<span>O que o CorrerIA acompanha aparece no Home Assistant, para usar em painéis e automações.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="sensores" role="switch" aria-checked="${on}" aria-label="Criar sensores"></button></div>
      ${on ? html`<div class="sub-op"><div class="sub-box sensor-list">${itemList.map(([id, o]) => html`<div class="sensor-row"><code>${excerpts(id, /_/g, () => html`_<wbr>`)}</code><span>${o}</span></div>`)}</div></div>` : ''}</section>`;
}

export const ABOUT = { este: 'correria', versao: () => (S.e && S.e.versao) || '', ic: k => html`<span class="rot-ic" aria-hidden="true">${ic(k)}</span>`, fora: ic('external-link', 'sb-ext') };
const externalLink = (href, body, cls) => html`<a class="${cls}" href="${href}" target="_blank" rel="noopener">${body}</a>`;
const SCREEN_ICON = { Procurar: 'busca', Alexa: 'speaker', 'Rádio': 'radio', Programar: 'code', Encomendas: 'package', 'Páginas vigiadas': 'eye', 'Assuntos acompanhados': 'newspaper', 'Do celular': 'inbox', Quadros: 'gauge', Rondas: 'ronda', 'Editar ronda': 'pencil', 'Nova ronda': 'plus', 'Configurações': 'gear', Mais: 'mais', Sobre: 'info', Conversas: 'conversas', Conversa: 'chat', 'Gráficos': 'chart', Roteiros: 'ronda', 'Relatório': 'relatorio', 'O ano da casa': 'calendar' };
// O ícone do app ao lado do nome (o raio no quadrado inclinado), na cor do app
export const APP_ICON = html`<svg class="app-ic" viewBox="0 0 64 64" aria-hidden="true"><rect x="8" y="8" width="48" height="48" rx="13" transform="rotate(-8 32 32)" fill="var(--accent)"/><path d="M35 14 19 35h12l-2 15 16-21H33l2-15z" fill="#1a1206" stroke="#1a1206" stroke-width="2" stroke-linejoin="round"/></svg>`;
export const screenTitle = title => chunks([SCREEN_ICON[title] ? html`<span class="rot-ic screen-ic" aria-hidden="true">${ic(SCREEN_ICON[title])}</span>` : '', title]);
/* Toda tela tem o alto do app, como a Conversa e os Gráficos: o ícone e o nome (no computador, na barra lateral) com o «Olá», o ‹ de voltar, o
   título com o ícone e, à direita, o Tela cheia e o Adicionar. */
export const eyebrowApp = () => html`<p class="eyebrow"><button type="button" class="brand go-start" data-a="lado-ir" data-v="" tabindex="-1" aria-label="CorrerIA: ir para o início" title="Início">${APP_ICON}Correr<span>IA</span></button>${S.ch.ola ? html`<span class="greeting"><span class="greeting-sep"> · </span>Olá, ${S.ch.ola}</span>` : ''}</p>`;
export const screenTop = (title, back) => html`<header class="header header-sub" data-search-outside><div class="header-l">${eyebrowApp()}<div class="header-screen">${back ? html`<button class="go-back" data-a="voltar">${ic('back', 'ic-s')}${back}${back === 'Conversa' && !lateral() ? newB() : ''}</button>` : ''}<h1>${screenTitle(title)}</h1></div></div>
        <div class="header-bts">${S.e ? chunks([S.tela === 'procurar' ? '' : findButton(S.e), fullScreenButton(S.e), addButton(S.e)]) : ''}</div></header>`;
/* O que mudou na versão que está rodando e, na linha que dobra, nas cinco de antes. O texto vem do CHANGELOG.md da imagem (o release_notes.py) */
function loadNews() {
  S.novidades = [];
  askFor('novidades').then(r => { S.novidades = r.versoes || []; if (S.tela === 'sobre') render(); }).catch(() => { S.novidades = undefined; });
}
function newsCard() {
  if (S.novidades === undefined) loadNews();
  const V = S.novidades;
  return !V.length ? '' : html`<section class="card" id="novidades">${hdr('megaphone', 'Novidades da versão')}${versionsHtml(V, { aberta: S.novAntes, botao: { id: 'news-before', 'data-a': 'nov-antes' }, icone: ic('archive-restore', 'ic-s'), seta: ic('chev', 'ic-s arrow') })}</section>`;
}
export function aboutMore() {
  return html`${screenTop('Sobre', 'Mais')}
      ${foldAllBt('.card > .rot')}
      <div class="about-top"><span class="sb-bolt" aria-hidden="true">${ic('zap')}</span>
        <h2 class="sb-name">Correr<span>IA</span> Code</h2><p class="sb-what">desenvolvimento de softwares</p><p class="sb-motto">Feito na correria, rodado pela IA.</p></div>
      ${newsCard()}
      <section class="card">${hdr('hourglass', 'Por que CorrerIA?')}
        <p class="sb-txt">${ABOUT_WHY}</p></section>
      <section class="card">${hdr('layers', 'Os módulos')}
        ${aboutApps()}</section>
      ${externalLink(problemUrl(), html`${ic('external-link', 'ic-s')}Relatar problema`, 'btn is-wide sb-report')}
      ${externalLink(GITHUB, html`${ic('external-link', 'ic-s')}Meu GitHub`, 'btn pri is-wide sb-github')}`;
}
