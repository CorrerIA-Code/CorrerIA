/* Recolher a barra do lado. */
import { attrs, html } from "./lit.js";
/* global SIDE, ic -- de cada app */
/* o botão ao lado do nome recolhe a barra para só os ícones das telas, e a tela ganha a largura; o aparelho lembra. O lado-curto do body só vale com
   a barra à vista (o CSS). O LADO de cada app: { lido, se começa recolhida; guarda(curto); ato, o atributo do botão; pinta } */
export let SHORT = SIDE.lido;
export const putOnSide = () => document.body.classList.toggle('lado-curto', SHORT);
export const sideHint = name => (SHORT ? { title: name } : null);
export const foldsSide = () => { const n = SHORT ? 'Abrir o menu' : 'Recolher o menu'; return html`<button type="button" class="side-dobra" ${attrs({ [SIDE.ato || 'data-a']: 'lado-dobrar' })} tabindex="-1" aria-label="${n}" title="${n}">${ic(SHORT ? 'panel-left-open' : 'panel-left-close')}</button>`; };
export function foldSide() {
  SHORT = !SHORT;
  SIDE.guarda(SHORT);
  SIDE.pinta();
  window.dispatchEvent(new Event('resize'));  // o mosaico, as abas e os gráficos na largura nova
}
