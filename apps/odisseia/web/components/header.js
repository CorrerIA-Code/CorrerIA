/* O alto das telas, o aviso (toast) e as peças pequenas. */
import ageRatings from "../../app/tables/age-ratings.json";
import { render } from "../core/render.js";
import { S, KIND, ref } from "../core/state.js";
import { colorStyle } from "../core/theme.js";
import { closedList, person, noFold } from "../helpers/format.js";
import { speechOn, iaOn } from "../screens/chat.js";
import { APP_ICON } from "../screens/home.js";
import { attrs, html, nothing } from "../shared/lit.js";
import { ic } from "./icons.js";

export const TOAST = { icone: 'back' };
// cor: a do ícone (a categoria, num grupo); aberta: o que a seta diz, quando não é o de sempre (o cartão que começa fechado)
export const hdr = (iconName, title, key, extra = '', { cor: color, aberta: opened = !closedList().has(key || title) } = {}) => noFold ? html`<div class="rot"><span class="rot-ic">${ic(iconName)}</span><h2>${title}</h2>${extra}</div>` : html`<div class="rot" role="button" tabindex="-1" data-fold="${key || title}" aria-expanded="${opened}"><span class="rot-ic${color ? ' color' : ''}" style=${color ? colorStyle(color) : nothing}>${ic(iconName)}</span><h2>${title}</h2>${extra}<span class="fold-arrow" aria-hidden="true">${ic('chev', 'ic-s')}</span></div>`;
export const card = (id, iconName, title, body, key, className = '') => html`<section class="card${className}${!noFold && closedList().has(key || title) ? ' folded' : ''}" id="${id}">${hdr(iconName, title, key)}${body}</section>`;
export const lbl = (iconName, title, to) => to ? html`<label for="${to}">${ic(iconName, 'ic-s')}${title}</label>` : html`<span class="lbl">${ic(iconName, 'ic-s')}${title}</span>`;
const SCREEN_ICON = { Agora: 'clock', 'Mídias': 'midias', 'Concluídos': 'visto', Mais: 'mais', Categorias: 'tag', 'Configurações': 'ajustes', Sobre: 'info', 'Gráficos': 'chart', 'Relatório': 'relatorio', 'Pesquisas da IA': 'sparkles', 'Biblioteca de jogos': 'library' };
// O laranja do alto e o + da barra dizem sempre Adicionar, com a ação da tela (o adicionar das ACOES). Como o addButton do CorrerIA: quando
// cria uma coisa só (a categoria, em Mais › Categorias), o aria-label diz «Adicionar: nova categoria» e o title, «Nova categoria»; nas outras telas
// (a janela do Adicionar), os dois Adicionar
export function addLabel() {
  const thing = S.tela === 'categorias' ? 'Nova categoria' : '';
  return thing ? { 'aria-label': `Adicionar: ${thing.toLowerCase()}`, title: thing } : { 'aria-label': 'Adicionar', title: 'Adicionar' };
}
// No alto de toda tela, como nos outros apps: a marca e o olá, a Conversa e o Falar (com a IA ligada e pronta)
function topBar() {
  const me = S.e && person(S.e.eu);
  return html`<div class="mh-row"><p class="eyebrow"><button type="button" class="brand go-start" data-a="ir" data-v="agora" tabindex="-1" aria-label="OdisseIA: ir para o Agora" title="Agora">${APP_ICON}Odisse<span>IA</span></button>${me ? html`<span class="greeting"><span class="sep"> · </span>olá, ${me.nome.split(' ')[0]}</span>` : ''}</p><div class="top-acts">
      ${iaOn() ? html`<button class="chat-top" data-a="conversa" aria-label="Conversar com a IA" title="Conversar">${ic('chat')}<span class="top-lbl">Conversar</span></button>` : ''}
      ${speechOn() ? html`<button class="mic-top" data-a="falar-top" aria-label="Falar: adicionar título falando" title="Falar">${ic('mic')}<span class="top-lbl">Falar</span></button>` : ''}
      ${/* No computador, o Adicionar no alto, à direita, em laranja */ ''}<button class="btn new-button add-top" data-a="adicionar" ${attrs(addLabel())}>${ic('plus', 'ic-s')}Adicionar</button></div></div>`;
}
// O botão do fold-all.js (o mesmo em todos os apps), à direita, embaixo da busca
export const FOLD_ALL = html`<button type="button" class="fold-all-button" data-cabecas=".card > .rot" data-escopo="#app" data-todas hidden></button>`;
// as telas com o Procurar no alto e os cartões que fecham: Categorias, Pesquisas da IA e Biblioteca de jogos
export const FOLD_CARDS = html`<button type="button" class="fold-all-button" data-cabecas=".card > .rot" data-escopo="#app" hidden></button>`;
export const top = (title, back) => html`<header class="header-screen">${topBar()}${back ? html`<button class="go-back" data-a="voltar">${ic('back', 'ic-s')}${back}</button>` : ''}<h1><span class="rot-ic screen-ic" aria-hidden="true">${ic(SCREEN_ICON[title])}</span>${title}</h1></header>`;
// A capa de um título escrito à mão troca sem mudar de nome: a hora da mudança no endereço
export const capaUrl = t => !t.capa ? '' : `api/capa/${t.capa}${ref(t) ? '' : '?v=' + encodeURIComponent(t.atualizado)}`;
const CAPAS_RUINS = new Set();
export const capaAbre = src => !!src && !CAPAS_RUINS.has(src), tentarCapas = () => CAPAS_RUINS.clear();
/* A idade indicada no Brasil, por cima da capa e no alto da ficha. t.idade: '' é o TMDB sem a do Brasil, null é o título de antes, que ganha a dele
   na próxima atualização */
export const ages = () => S.e.idades || ageRatings.data.faixas, ageTxt = i => i === 'L' ? 'Livre' : i + ' anos';
export const badge = t => t.idade ? html`<span class="age" data-age="${t.idade}" role="img" aria-label="Idade indicada: ${ageTxt(t.idade).toLowerCase()}">${t.idade}</span>` : '';
const ageOrder = i => i === 'L' ? 0 : +i;
export const untilAge = (t, until) => !!t.idade && ageOrder(t.idade) <= ageOrder(until);
// as escolhas do Até, só as com algum filme ou série para mostrar
export const hasAge = () => S.e.titulos.some(t => t.idade);
export const opsAge = () => ages().map(i => [i, i === 'L' ? 'Livre' : 'Até ' + i, html`<span class="dot" data-age="${i}"></span>`]);
export const capa = (t, g) => !g && t.idade ? html`<span class="cover-i">${capaSo(t)}${badge(t)}</span>` : capaSo(t, g);
export const capaSo = (t, g) => capaAbre(capaUrl(t)) ? html`<img class="front-cover${g ? ' g' : ''}" src="${capaUrl(t)}" data-ic="${KIND[t.tipo][1]}" alt="" width="${g ? 108 : 46}" height="${g ? 162 : 69}" decoding="async" fetchpriority=${g ? 'high' : nothing} loading=${g ? nothing : 'lazy'}>` : html`<span class="front-cover${g ? ' g' : ''}">${ic(KIND[t.tipo][1])}</span>`;
// A capa que não abre (depois de restaurar uma versão, até ela chegar de novo) vira o ícone do tipo; a lista lida de novo tenta outra vez
document.addEventListener('error', ev => {
  const im = ev.target;
  if (!im || im.tagName !== 'IMG' || !im.dataset.ic) return;
  if (!CAPAS_RUINS.size) requestAnimationFrame(render);
  CAPAS_RUINS.add(im.getAttribute('src'));
}, true);
const TABS_X = {};  // onde a barra de cada tela parou de rolar: a tela desenhada de novo não volta ao começo
const tabsK = a => S.tela + (a.closest('#window') ? '+' : '');
export function markAllTabs(scroll) {
  document.querySelectorAll('.tab-row-wrap > .tab-row').forEach(a => {
    if (scroll) {
      const on = a.querySelector('.on');
      a.scrollLeft = TABS_X[tabsK(a)] || 0;
      if (on) {
        const c = a.getBoundingClientRect(), r = on.getBoundingClientRect(), leeway = 44;  // a largura da seta
        if (r.left < c.left + 4) a.scrollLeft -= c.left - r.left + leeway;
        else if (r.right > c.right - 4) a.scrollLeft += r.right - c.right + leeway;
      }
    }
    a.parentElement.classList.toggle('has-left', a.scrollLeft > 2);
    a.parentElement.classList.toggle('has-right', a.scrollLeft + a.clientWidth < a.scrollWidth - 2);
  });
}
document.addEventListener('scroll', ev => {
  if (!ev.target.classList || !ev.target.classList.contains('tab-row')) return;
  TABS_X[tabsK(ev.target)] = ev.target.scrollLeft;
  markAllTabs();
}, true);
addEventListener('resize', () => markAllTabs());
if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => markAllTabs(true));
