/* Os ícones. */
import { arr } from "../core/boot.js";
import { html, svg } from "../shared/lit.js";

export function pessoasDe(v){ return arr(v).filter(function(x, i, a){ return /^person\.[a-z0-9_]+$/.test(x) && a.indexOf(x) === i; }); }
// O desenho do ícone (o miolo do <svg>) de cada escolha em botões
export var IC_PICK = {cal:svg`<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>`, nunca:svg`<path d="M18 6 6 18M6 6l12 12"/>`,
  comb:svg`<path d="M4 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16M3 21h12M6 8h6"/><path d="M14 11h2a2 2 0 0 1 2 2v3a1.5 1.5 0 0 0 3 0V8l-3-3"/>`,
  lista:svg`<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>`, relogio:svg`<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>`,
  restr:svg`<circle cx="12" cy="12" r="9"/><path d="m5.7 5.7 12.6 12.6"/>`,
  gosto:svg`<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>`,
  oculto:svg`<path d="M9.9 9.9a3 3 0 1 0 4.2 4.2M10.7 5.1A10.4 10.4 0 0 1 12 5c7 0 10 7 10 7a13.2 13.2 0 0 1-1.7 2.7M6.6 6.6A13.5 13.5 0 0 0 2 12s3 7 10 7a9.7 9.7 0 0 0 5.4-1.6M2 2l20 20"/>`,
  mercados:svg`<circle cx="9" cy="20" r="1.5"/><circle cx="18" cy="20" r="1.5"/><path d="M2 3h3l2.7 12.4a2 2 0 0 0 2 1.6h8.6a2 2 0 0 0 2-1.6L22 7H6"/>`,
  farmacias:svg`<path d="M10.5 20.5 3.5 13.5a5 5 0 0 1 7-7l7 7a5 5 0 0 1-7 7z"/><path d="m8.5 8.5 7 7"/>`,
  petshops:svg`<circle cx="11" cy="4" r="2"/><circle cx="18" cy="8" r="2"/><circle cx="20" cy="16" r="2"/><path d="M9 10a5 5 0 0 1 5 5v3.5a3.5 3.5 0 0 1-6.8 1C6.5 17.5 4.5 16.8 4.5 16.8A3.5 3.5 0 0 1 5.5 10Z"/>`,
  online:svg`<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>`};
// Em Interesses, Restrições e Nunca mostrar, cada opção com o desenho do que ela é (eram o mesmo coração e o mesmo sinal em todas: o ícone não
// ajudava a achar). Os traços são os do Lucide, como os outros
export var IC_TAG = {skincare:svg`<path d="M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5S12.5 5.5 12 3c-.5 2.5-2 4.9-4 6.5S5 13 5 15a7 7 0 0 0 7 7z"/>`,
  cafe:svg`<path d="M10 2v2M14 2v2M6 2v2M16 8a1 1 0 0 1 1 1v8a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V9a1 1 0 0 1 1-1h14a4 4 0 1 1 0 8h-1"/>`,
  bucal:svg`<path d="M7.5 3C5 3 3.5 5 3.5 7.7c0 2 .8 3 1.2 5 .5 2.6.6 8.3 2.6 8.3 1.9 0 1.5-5.5 4.7-5.5s2.8 5.5 4.7 5.5c2 0 2.1-5.7 2.6-8.3.4-2 1.2-3 1.2-5C20.5 5 19 3 16.5 3c-1.8 0-2.7 1-4.5 1s-2.7-1-4.5-1z"/>`,
  suplementos:svg`<path d="M6.5 6v12M3.5 9v6M17.5 6v12M20.5 9v6M6.5 12h11"/>`,
  limpeza:svg`<rect x="15" y="5" width="4" height="4"/><path d="m19 9 2 2v10a1 1 0 0 1-1 1h-6a1 1 0 0 1-1-1V11l2-2M13 14l8-2M13 19l8-2"/><path d="M3 3h.01M7 5h.01M11 7h.01M3 7h.01M7 9h.01M3 11h.01"/>`,
  carnes:svg`<path d="M16.4 13.7A6.5 6.5 0 1 0 6.3 6.6C5.2 9.7 5.5 10.5 3.1 12.7A3 3 0 0 0 5 18c4 0 8.4-1.8 11.4-4.3"/><path d="m18.5 6 2.2 4.5a6.5 6.5 0 0 1-2.3 7.2C15.4 20.2 11 22 7 22a3 3 0 0 1-2.7-1.7l-1.9-3.8"/><circle cx="12.5" cy="8.5" r="2.5"/>`,
  lactose:svg`<path d="M8 2h8M9 2v2.8a4 4 0 0 1-.7 2.2l-.6 1A4 4 0 0 0 7 10.2V20a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2v-9.8a4 4 0 0 0-.7-2.2l-.6-1A4 4 0 0 1 15 4.8V2"/><path d="M7 15a6.5 6.5 0 0 1 5 0 6.5 6.5 0 0 0 5 0"/>`,
  gluten:svg`<path d="M2 22 16 8"/><path d="M3.5 12.5 5 11l1.5 1.5a3.5 3.5 0 0 1 0 5L5 19l-1.5-1.5a3.5 3.5 0 0 1 0-5zM8.5 7.5 10 6l1.5 1.5a3.5 3.5 0 0 1 0 5L10 14l-1.5-1.5a3.5 3.5 0 0 1 0-5zM20 2h2v2a4 4 0 0 1-4 4h-2V6a4 4 0 0 1 4-4zM11.5 17.5 13 19l-1.5 1.5a3.5 3.5 0 0 1-5 0L5 19l1.5-1.5a3.5 3.5 0 0 1 5 0zM16.5 12.5 18 14l-1.5 1.5a3.5 3.5 0 0 1-5 0L10 14l1.5-1.5a3.5 3.5 0 0 1 5 0z"/>`,
  vegetariano:svg`<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8 0 5.5-4.8 10-10 10z"/><path d="M2 21c0-3 1.9-5.4 5.1-6C9.5 14.5 12 13 13 12"/>`,
  acucar:svg`<path d="M16.5 7.5a5 5 0 0 0-7 0l-2 2a5 5 0 0 0 7 7l2-2a5 5 0 0 0 0-7zM10 7v10.9M14 6.1V17"/><path d="M16 7V3a1 1 0 0 1 1.7-.7 2.5 2.5 0 0 0 2.2.7 1 1 0 0 1 1.1 1.1 2.5 2.5 0 0 0 .7 2.2A1 1 0 0 1 21 8h-4M8 17v4a1 1 0 0 1-1.7.7 2.5 2.5 0 0 0-2.2-.7A1 1 0 0 1 3 19.9a2.5 2.5 0 0 0-.7-2.2A1 1 0 0 1 3 16h4"/>`,
  bebe:svg`<path d="M10 16c.5.3 1.2.5 2 .5s1.5-.2 2-.5M15 12h.01M9 12h.01"/><path d="M19.38 6.8A9 9 0 0 1 20.8 10.2a2 2 0 0 1 0 3.6 9 9 0 0 1-17.6 0 2 2 0 0 1 0-3.6A9 9 0 0 1 12 3c2 0 3.5 1.1 3.5 2.5S14.6 8 13.5 8c-.8 0-1.5-.4-1.5-1"/>`,
  pet:IC_PICK.petshops, medicamento:IC_PICK.farmacias,
  alcool:svg`<path d="M8 22h8M7 10h10M12 15v7M12 15a5 5 0 0 0 5-5c0-2-.5-4-2-8H9c-1.5 4-2 6-2 8a5 5 0 0 0 5 5z"/>`,
  maquiagem:svg`<path d="M9 11V6.5L15 3v8M7.5 11h9v4h-9zM6.5 15h11v6h-11z"/>`,
  geriatrico:svg`<path d="M3 5h18v5c-4.5 0-7 3.5-7 9h-4c0-5.5-2.5-9-7-9zM3 8h4M17 8h4"/>`};
// o desenho que a página já traz noutro lugar (o do título, o da linha do Mais)
export function cloneIcon(el){ return el ? Array.from(el.children, function(x){ return x.cloneNode(true); }) : ''; }
export function icPick(d){  // O emoji de uma lista entra no lugar do ícone (o icLista)
  return !d ? '' : typeof d !== 'string' ? html`<svg class="pick-ic" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>` : html`<span class="pick-em" aria-hidden="true">${d}</span>`; }
