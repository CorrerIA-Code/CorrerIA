/* O que a barra do lado lembra e como se redesenha. */
import { store } from "../helpers/format.js";
import { putOnSide } from "../shared/side-menu.js";
import { paintSide } from "./nav.js";

export const SIDE = { lido: store.get('ladoCurto', false) === true, guarda: v => store.set('ladoCurto', v), pinta() { putOnSide(); paintSide(); } };
