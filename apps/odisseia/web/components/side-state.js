/* O que a barra do lado lembra. */
import { guardada, guardar } from "./icons.js";

// pinta: o nav.js põe (como ela se redesenha)
export const LADO = { lido: guardada('odisseia-lado-curto') === '1', guarda: v => guardar('odisseia-lado-curto', v ? '1' : '0') };
