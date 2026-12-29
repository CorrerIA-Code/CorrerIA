/* Recolher a barra do lado. */
import { attrs, html } from "./lit.js";
/* global LADO, ic -- de cada app */
/* o botão ao lado do nome recolhe a barra para só os ícones das telas, e a tela ganha a largura; o aparelho lembra. O lado-curto do body só vale com
   a barra à vista (o CSS). O LADO de cada app: { lido, se começa recolhida; guarda(curto); ato, o atributo do botão; pinta } */
export let CURTO = LADO.lido;
export const vestirLado = () => document.body.classList.toggle('lado-curto', CURTO);
export const dicaLado = nome => (CURTO ? { title: nome } : null);
export const dobraLado = () => { const n = CURTO ? 'Abrir o menu' : 'Recolher o menu'; return html`<button type="button" class="side-dobra" ${attrs({ [LADO.ato || 'data-a']: 'lado-dobrar' })} tabindex="-1" aria-label="${n}" title="${n}">${ic(CURTO ? 'panel-left-open' : 'panel-left-close')}</button>`; };
export function dobrarLado() {
  CURTO = !CURTO;
  LADO.guarda(CURTO);
  LADO.pinta();
  window.dispatchEvent(new Event('resize'));  // o mosaico, as abas e os gráficos na largura nova
}
