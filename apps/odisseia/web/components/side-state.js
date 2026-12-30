/* O que a barra do lado lembra. */
import { stored, stash } from "./icons.js";

// pinta: o nav.js põe (como ela se redesenha)
export const SIDE = { lido: stored('odisseia-lado-curto') === '1', guarda: v => stash('odisseia-lado-curto', v ? '1' : '0') };
