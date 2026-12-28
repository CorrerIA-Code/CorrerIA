/* O que a barra do lado lembra e como se redesenha. */
import { guardada, guardar } from "./icons.js";
import { pintarLado } from "./nav.js";

// a barra some numa tela estreita, e com ela o lado-curto: quem veste é o pintarLado
export const LADO = { lido: guardada('correria.ladoCurto') === '1', guarda: v => guardar('correria.ladoCurto', v ? '1' : '0'), pinta: () => pintarLado() };
