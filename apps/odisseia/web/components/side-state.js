/* O que a barra do lado lembra e como se redesenha. */
import { vestirLado } from "../shared/side-menu.js";
import { guardada, guardar } from "./icons.js";
import { pintarNav } from "./nav.js";

export const LADO = { lido: guardada('odisseia-lado-curto') === '1', guarda: v => guardar('odisseia-lado-curto', v ? '1' : '0'), pinta() { vestirLado(); pintarNav(); } };
