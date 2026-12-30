/* O que a barra do lado lembra e como se redesenha. */
import { stored, stash } from "./icons.js";
import { paintSide } from "./nav.js";

// a barra some numa tela estreita, e com ela o lado-curto: quem veste é o paintSide
export const SIDE = { lido: stored('correria.ladoCurto') === '1', guarda: v => stash('correria.ladoCurto', v ? '1' : '0'), pinta: () => paintSide() };
