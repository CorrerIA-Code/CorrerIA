/* O que a barra do lado lembra e como se redesenha. */
import { store } from "../helpers/format.js";
import { vestirLado } from "../shared/side-menu.js";
import { pintarLado } from "./nav.js";

export const LADO = { lido: store.get('ladoCurto', false) === true, guarda: v => store.set('ladoCurto', v), pinta() { vestirLado(); pintarLado(); } };
