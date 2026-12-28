/* O alto das telas, o aviso (toast) e as peças pequenas. */
import { S, TIPO, ref } from "../core/state.js";
import { fechadas, pessoa, semDobra } from "../helpers/format.js";
import { falaOn, iaOn } from "../screens/chat.js";
import { ICONE_APP } from "../screens/home.js";
import { esc, ic } from "./icons.js";

export const TOAST = { icone: 'back' };
export const cab = (icone, titulo, chave, extra = '') => semDobra ? `<div class="rot"><span class="rot-ic">${ic(icone)}</span><h2>${titulo}</h2>${extra}</div>` : `<div class="rot" role="button" tabindex="-1" data-dobra="${esc(chave || titulo)}" aria-expanded="${!fechadas().has(chave || titulo)}"><span class="rot-ic">${ic(icone)}</span><h2>${titulo}</h2>${extra}<span class="dobra-ic" aria-hidden="true">${ic('chev', 'ic-s')}</span></div>`;
export const card = (id, icone, titulo, corpo, chave, classe = '') => `<section class="card${classe}${!semDobra && fechadas().has(chave || titulo) ? ' fechada' : ''}" id="${id}">${cab(icone, titulo, chave)}${corpo}</section>`;
export const lbl = (icone, titulo, para) => para ? `<label for="${para}">${ic(icone, 'ic-s')}${titulo}</label>` : `<span class="lbl">${ic(icone, 'ic-s')}${titulo}</span>`;
const ICONE_TELA = { Agora: 'clock', 'Mídias': 'midias', 'Concluídos': 'visto', Mais: 'mais', Categorias: 'tag', 'Configurações': 'ajustes', Sobre: 'info', 'Gráficos': 'chart', 'Relatório': 'relatorio', 'Pesquisas da IA': 'sparkles', 'Biblioteca de jogos': 'library' };
// O laranja do alto e o + da barra dizem sempre Adicionar, com a ação da tela (o adicionar das ACOES). Como o botaoAdicionar do CorrerIA: quando
// cria uma coisa só (a categoria, em Mais › Categorias), o aria-label diz «Adicionar: nova categoria» e o title, «Nova categoria»; nas outras telas
// (a janela do Adicionar), os dois Adicionar
export function addRotulo() {
  const coisa = S.tela === 'categorias' ? 'Nova categoria' : '';
  return coisa ? `aria-label="Adicionar: ${coisa.toLowerCase()}" title="${coisa}"` : 'aria-label="Adicionar" title="Adicionar"';
}
// No alto de toda tela, como nos outros apps: a marca e o olá, a Conversa e o Falar (com a IA ligada e pronta)
function barraTopo() {
  const eu = S.e && pessoa(S.e.eu);
  return `<div class="mh-row"><p class="eyebrow"><button type="button" class="brand ir-inicio" data-a="ir" data-v="agora" tabindex="-1" aria-label="Ir para o Agora" title="Agora">${ICONE_APP}Odisse<span>IA</span></button>${eu ? `<span class="ola"><span class="sep"> · </span>olá, ${esc(eu.nome.split(' ')[0])}</span>` : ''}</p><div class="top-acts">
      ${iaOn() ? `<button class="chat-top" data-a="conversa" aria-label="Conversar com a IA" title="Conversar">${ic('chat')}<span class="top-lbl">Conversar</span></button>` : ''}
      ${falaOn() ? `<button class="mic-top" data-a="falar-top" aria-label="Falar: adicionar título falando" title="Falar">${ic('mic')}<span class="top-lbl">Falar</span></button>` : ''}
      ${/* No computador, o Adicionar no alto, à direita, em laranja */ ''}<button class="btn nova add-top" data-a="adicionar" ${addRotulo()}>${ic('plus', 'ic-s')}Adicionar</button></div></div>`;
}
// O botão do dobrartudo.js (o mesmo em todos os apps), à direita, embaixo da busca
export const DOBRAR_TUDO = '<button type="button" class="dobrar-tudo" data-cabecas=".card > .rot" data-escopo="#app" data-todas hidden></button>';
// as telas com o Procurar no alto e os cartões que fecham: Categorias, Pesquisas da IA e Biblioteca de jogos
export const DOBRAR_CARTOES = '<button type="button" class="dobrar-tudo" data-cabecas=".card > .rot" data-escopo="#app" hidden></button>';
export const topo = (titulo, volta) => `<header class="cab-tela">${barraTopo()}${volta ? `<button class="voltar" data-a="voltar">${ic('back', 'ic-s')}${volta}</button>` : ''}<h1><span class="rot-ic tela-ic" aria-hidden="true">${ic(ICONE_TELA[titulo])}</span>${titulo}</h1></header>`;
// A capa de um título escrito à mão troca sem mudar de nome: a hora da mudança no endereço
export const capaUrl = t => `api/capa/${esc(t.capa)}${ref(t) ? '' : '?v=' + encodeURIComponent(t.atualizado)}`;
/* A idade indicada no Brasil, por cima da capa e no alto da ficha. t.idade: '' é o TMDB sem a do Brasil, null é o título de antes, que ganha a dele
   na próxima atualização */
export const IDADES = ['L', '6', '10', '12', '14', '16', '18'], idadeTxt = i => i === 'L' ? 'Livre' : i + ' anos';
export const selo = t => t.idade ? `<span class="idade" data-idade="${t.idade}" role="img" aria-label="Idade indicada: ${idadeTxt(t.idade).toLowerCase()}">${t.idade}</span>` : '';
export const ateIdade = (t, ate) => IDADES.includes(t.idade) && IDADES.indexOf(t.idade) <= IDADES.indexOf(ate);
// as escolhas do Até, só as com algum filme ou série para mostrar
export const temIdade = () => S.e.titulos.some(t => t.idade);
export const opsIdade = () => IDADES.map(i => [i, i === 'L' ? 'Livre' : 'Até ' + i, `<span class="dot" data-idade="${i}"></span>`]);
export const capa = (t, g) => !g && t.idade ? `<span class="capa-i">${capaSo(t)}${selo(t)}</span>` : capaSo(t, g);
export const capaSo = (t, g) => t.capa ? `<img class="capa${g ? ' g' : ''}" src="${capaUrl(t)}" data-ic="${TIPO[t.tipo][1]}" alt="" width="${g ? 108 : 46}" height="${g ? 162 : 69}" ${g ? 'decoding="async" fetchpriority="high"' : 'loading="lazy" decoding="async"'}>` : `<span class="capa${g ? ' g' : ''}">${ic(TIPO[t.tipo][1])}</span>`;
// A capa que não abre (depois de restaurar uma versão, até ela chegar de novo) vira o ícone do tipo
document.addEventListener('error', ev => {
  const im = ev.target;
  if (!im || im.tagName !== 'IMG' || !im.dataset.ic) return;
  const s = document.createElement('span');
  s.className = im.className || 'cz-sem';
  s.innerHTML = ic(im.dataset.ic);
  im.replaceWith(s);
}, true);
const ABAS_X = {};  // onde a barra de cada tela parou de rolar: a tela desenhada de novo não volta ao começo
const abasK = a => S.tela + (a.closest('#janela') ? '+' : '');
export function marcarAbas(rolar) {
  document.querySelectorAll('.abas-wrap > .abas').forEach(a => {
    if (rolar) {
      const on = a.querySelector('.on');
      a.scrollLeft = ABAS_X[abasK(a)] || 0;
      if (on) {
        const c = a.getBoundingClientRect(), r = on.getBoundingClientRect(), folga = 44;  // a largura da seta
        if (r.left < c.left + 4) a.scrollLeft -= c.left - r.left + folga;
        else if (r.right > c.right - 4) a.scrollLeft += r.right - c.right + folga;
      }
    }
    a.parentElement.classList.toggle('tem-esq', a.scrollLeft > 2);
    a.parentElement.classList.toggle('tem-dir', a.scrollLeft + a.clientWidth < a.scrollWidth - 2);
  });
}
document.addEventListener('scroll', ev => {
  if (!ev.target.classList || !ev.target.classList.contains('abas')) return;
  ABAS_X[abasK(ev.target)] = ev.target.scrollLeft;
  marcarAbas();
}, true);
addEventListener('resize', () => marcarAbas());
if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => marcarAbas(true));
