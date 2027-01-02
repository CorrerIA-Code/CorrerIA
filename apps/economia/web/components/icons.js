/* Os ícones. */
import { arr } from "../core/boot.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, html, nothing } from "../shared/lit.js";

export function peopleOf(v){ return arr(v).filter(function(x, i, a){ return /^person\.[a-z0-9_]+$/.test(x) && a.indexOf(x) === i; }); }
// Um ícone da página: o desenho (o texto do icon-set ou o que o desenhoSvg já fez dele) e, se houver, a classe
export function drawIcon(drawing, cls){
  return html`<svg class=${cls || nothing} viewBox="0 0 24 24" aria-hidden="true">${typeof drawing === 'string' ? desenhoSvg(drawing) : drawing}</svg>`;
}
// O desenho do ícone (o miolo do <svg>) de cada escolha em botões
export var IC_PICK = {cal:desenhoSvg(icons.CALENDAR), nunca:desenhoSvg(icons.X),
  comb:desenhoSvg(icons.FUEL), gas:desenhoSvg(icons.FLAME), carro:desenhoSvg(icons.CAR),
  lista:desenhoSvg(icons.LIST), relogio:desenhoSvg(icons.CLOCK),
  gosto:desenhoSvg(icons.HEART),
  mercados:desenhoSvg(icons.SHOPPING_CART),
  farmacias:desenhoSvg(icons.PILL),
  petshops:desenhoSvg(icons.PAW_PRINT),
  online:desenhoSvg(icons.GLOBE)};
// Em Interesses, Restrições e Nunca mostrar, cada opção com o desenho do que ela é (eram o mesmo coração e o mesmo sinal em todas: o ícone não
// ajudava a achar). Os traços são os do Lucide, como os outros
export var IC_TAG = {skincare:desenhoSvg(icons.DROPLET),
  cafe:desenhoSvg(icons.COFFEE),
  bucal:desenhoSvg(icons.TOOTH),
  suplementos:desenhoSvg(icons.DUMBBELL),
  limpeza:desenhoSvg(icons.SPRAY_CAN),
  carnes:desenhoSvg(icons.BEEF),
  lactose:desenhoSvg(icons.MILK),
  gluten:desenhoSvg(icons.WHEAT),
  vegetariano:desenhoSvg(icons.LEAF),
  acucar:desenhoSvg(icons.CANDY),
  bebe:desenhoSvg(icons.BABY),
  pet:IC_PICK.petshops, medicamento:IC_PICK.farmacias,
  alcool:desenhoSvg(icons.WINE),
  maquiagem:desenhoSvg(icons.LIPSTICK),
  geriatrico:desenhoSvg(icons.DIAPER)};
// o desenho que a página já traz noutro lugar (o do título, o da linha do Mais)
export function cloneIcon(el){ return el ? Array.from(el.children, function(x){ return x.cloneNode(true); }) : ''; }
export function icPick(d){  // O emoji de uma lista entra no lugar do ícone (o icList)
  return !d ? '' : typeof d !== 'string' ? drawIcon(d, 'pick-ic') : html`<span class="pick-emoji" aria-hidden="true">${d}</span>`; }
