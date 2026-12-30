/* O Mais, o Sobre e as Novidades da versão. */
import { speakCard, iaCard, memoryCard } from "../components/ai-card.js";
import { usageCard } from "../components/ai-usage.js";
import { navItems } from "../components/fields.js";
import { FOLD_ALL, card, top } from "../components/header.js";
import { withSide, ic } from "../components/icons.js";
import { tabBar } from "../components/list-blocks.js";
import { sideScreens } from "../components/nav.js";
import { bq, searchField } from "../components/search.js";
import { render } from "../core/render.js";
import { TABS, S, api, isTV } from "../core/state.js";
import { day, enabled, noAccent } from "../helpers/format.js";
import { GITHUB, ABOUT_WHY, problemUrl, aboutApps, versionsHtml } from "../shared/about.js";
import { html, chunks } from "../shared/lit.js";
import { togetherRequest1 } from "./draw-title.js";
import { libraryOn, storeCards } from "./prices.js";
import { dataTab } from "./settings-data.js";
import { correrIACard, cardGB, igdbCard, kindleCard, outflowsCard, sensorsCard, tmdbCard, omdbCard } from "./settings-integrations.js";
import { appearanceTab, optionsTab } from "./settings-options.js";

// Primeiro as telas do app, depois os Gráficos e o Relatório, como nos outros apps
export const MORE = [['pesquisas', 'ir-pesquisas', 'sparkles', 'Pesquisas da IA', 'Novidades dos jogos, pela internet.'],  // Só com as Novidades dos jogos
  ['biblioteca', 'ir-biblioteca', 'library', 'Biblioteca de jogos', 'Os jogos das lojas, as horas e os preços.'],  // Só com uma loja ligada
  ['categorias', 'ir-categorias', 'tag', 'Categorias', 'Para agrupar os títulos, cada uma com a sua cor.'],
  ['graficos', 'ir-graficos', 'chart', 'Gráficos', 'O que está parado, o que espera há muito tempo e quem vê mais.'],
  ['relatorio', 'ir-relatorio', 'relatorio', 'Relatório', 'Os gráficos, os gêneros, as plataformas e os títulos, em PDF.'],
  ['config', 'ir-config', 'ajustes', 'Configurações', 'Integrações, dados, aparência e opções.'], ['sobre', 'sobre', 'info', 'Sobre', 'CorrerIA Code, os módulos e o GitHub.']];
export function moreScreen() {
  const row = ([k, a, iconName, title, txt]) => html`<button class="line" data-a="${a}" data-screen="${k}"><span class="rot-ic">${ic(iconName)}</span><span class="line-t"><b>${title}</b><small>${txt}</small></span>${ic('chev', 'ic-s chev')}</button>`;
  const side = withSide() ? sideScreens() : new Set(navItems().map(([k]) => k));
  return html`${top('Mais')}<section class="card line-card">${MORE.filter(([k]) => !side.has(k) && (k !== 'pesquisas' || newsActive()) && (k !== 'biblioteca' || libraryOn())).map(row)}</section>
      <p class="more-see"><b>Odisse<span class="ai-mark">IA</span></b><small>v${S.e.versao} · ${WHAT_IT_IS}</small></p>`;  // O nome, a versão e o que o app é (a linha dele no Sobre)
}
/* ----------: Mais › Pesquisas da IA › Novidades, a seção Novidades na ficha do jogo e, em Opções, as Novidades dos jogos ("E na tela de config
   poder definir a cada x tempo receber alerta as novidades e quem recebe"). O modelo é o das Novidades do InventarIA: o que a IA achou fica no
   servidor, e a lista e a ficha leem dali, sem chamar a IA */
export const newsActive = () => !!(S.e && S.e.ajustes.ia && S.e.ajustes.novidades && S.e.ajustes.tipos.jogo);
export const NEWS_KIND = { atualizacao: 'Atualização', temporada: 'Temporada', expansao: 'Expansão', evento: 'Evento', servidores: 'Fim dos servidores', anuncio: 'Anúncio', outro: 'Novidade' };
export const BIG_NEWS = ['temporada', 'expansao', 'servidores'];
export const NEWS_ITEM_HOURS = Array.from({ length: 48 }, (_, k) => `${String(k >> 1).padStart(2, '0')}:${k % 2 ? '30' : '00'}`);
const MONTH = ['jan.', 'fev.', 'mar.', 'abr.', 'maio', 'jun.', 'jul.', 'ago.', 'set.', 'out.', 'nov.', 'dez.'];
export const newsDateOf = d => { const [y, m, dd] = String(d).split('-'); return dd ? `${+dd} ${MONTH[+m - 1]} ${y}` : m ? `${MONTH[+m - 1]} ${y}` : y; };
export const newsOf = id => (S.nov && S.nov.jogos.find(j => j.id === id)) || null;
export const newsNew = r => ((r && r.novidades) || []).filter(x => x.nova).length;
export const newsTotal = r => ((r && r.novidades) || []).length;
export const whenNews = iso => (iso ? day(iso.slice(0, 10)) : '');
/* As novidades por ler dos jogos acompanhados ({id: quantas}, que o servidor manda no estado, no /api/rev e nas rotas das novidades) são as linhas
   do cartão Novidades para ler, e quantas linhas ele tem é o número ao lado do Agora (nada mais do Agora daqui pede uma ação). O cartão escondido na
   Ordem dos cartões não conta. byNew: devolve se mudou; as da ficha que acabou de abrir já não contam, com o servidor ainda gravando */
export function byNew(m) {
  const n = Object.fromEntries(Object.entries(m || {}).filter(([id]) => !S.novLidas.has(id))), changed = JSON.stringify(n) !== JSON.stringify(S.novas);
  S.novas = n;
  return changed;
}
export const byNews = r => { S.nov = r; byNew(r.novas); };
export const newsToRead = () => (newsActive() ? S.e.titulos.filter(t => S.novas[t.id]) : []);
export const numberNow = () => (S.e.nao_abriu ? 0 : ((S.e.ajustes.agora_ocultos || []).includes('novidades') ? 0 : newsToRead().length) + togetherRequest1());  // E a escolha que espera a sua resposta
export function configScreen() {
  const tabs = tabBar(chunks(TABS.map(([k, n, i]) => html`<button role="tab" aria-selected="${S.aba === k}" class="${S.aba === k ? 'on' : ''}" data-a="aba" data-v="${k}">${ic(i, 'ic-s')}${n}</button>`)), 'cfg');
  const l = enabled();
  // CorrerIA › IA › Memória da IA › Falar › Uso da IA › as integrações próprias do app (o TMDB e o IGDB) › Sensores
  const integrations = () => chunks([correrIACard(), iaCard(), S.e.ajustes.ia ? chunks([memoryCard(), speakCard(), usageCard()]) : '', l.some(isTV) ? chunks([tmdbCard(), omdbCard(), outflowsCard()]) : '', l.includes('jogo') ? igdbCard() : '', l.includes('livro') ? chunks([cardGB(), kindleCard()]) : '', storeCards(), sensorsCard()]);
  const everyOne = noAccent(bq('config')) || S.cfgTodas;  // Procurando, os cartões de todas as abas (e no Abrir tudo e no Fechar tudo)
  const body = everyOne ? [integrations(), dataTab(), appearanceTab(), optionsTab()] : S.aba === 'dados' ? dataTab() : S.aba === 'aparencia' ? appearanceTab() : S.aba === 'opcoes' ? optionsTab() : integrations();
  return html`${top('Configurações', 'Mais')}${searchField('config', 'Procurar nas configurações', FOLD_ALL)}${everyOne ? '' : tabs}<div class="cfg-grid">${body}</div>`;
}
const WHAT_IT_IS = 'Filmes, séries, jogos e livros, e onde assistir.';  // A mesma linha no Mais e no Sobre
export const ABOUT = { este: 'odisseia', versao: () => S.e.versao, icones: { clapperboard: 'play' }, ic: k => html`<span class="rot-ic" aria-hidden="true">${ic(k)}</span>`, fora: ic('external-link', 'sb-ext') };
/* O Novidades da versão, logo abaixo do cartão CorrerIA Code: o que o CHANGELOG.md diz da que está rodando (o release_notes.py) e, numa linha que
   dobra, das de antes */
function loadVersions() {
  if (S.versoes) return;
  S.versoes = [];
  api.get('novidades/versao').then(r => { S.versoes = r.versoes; render(); }, () => { S.versoes = null; });
}
function versionCard() {
  loadVersions();
  const V = S.versoes || [];
  return !V.length ? '' : card('versao', 'megaphone', 'Novidades da versão', versionsHtml(V, { aberta: S.versoesAbertas, botao: { id: 'versions-l', 'data-a': 'versoes-dobra' }, icone: ic('archive-restore', 'ic-s'), seta: ic('chev', 'ic-s arrow') }));
}
export function aboutScreen() {
  return html`${top('Sobre', 'Mais')}<div class="fold-all-line"><button type="button" class="fold-all-button" data-cabecas=".card > .rot" data-escopo="#app" data-min="1" hidden></button></div>
      <div class="about-top"><span class="sb-bolt" aria-hidden="true">${ic('zap')}</span>
        <h2 class="sb-name">Correr<span>IA</span> Code</h2><p class="sb-what">desenvolvimento de softwares</p><p class="sb-motto">Feito na correria, rodado pela IA.</p></div>
      ${versionCard()}
      ${card('porque', 'hourglass', 'Por que CorrerIA?', html`<p class="sb-txt">${ABOUT_WHY}</p>`)}
      ${card('apps', 'layers', 'Os módulos', aboutApps())}
      <a class="btn sb-report" href="${problemUrl()}" target="_blank" rel="noopener">${ic('external-link', 'ic-s')}Relatar problema</a>
      <a class="btn pri sb-github" href="${GITHUB}" target="_blank" rel="noopener">${ic('external-link', 'ic-s')}Meu GitHub</a>`;
}
