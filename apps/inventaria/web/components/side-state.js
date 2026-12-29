/* O que a barra do lado lembra e como se redesenha. */
import { LS } from "../helpers/format.js";
import { pintaConta } from "../screens/home.js";
import { vestirLado } from "../shared/side-menu.js";
import { renderSide } from "./nav.js";

export const LADO = { ato: "data-act", lido: LS.get("ladoCurto", false) === true, guarda: (v) => LS.set("ladoCurto", v), pinta() { vestirLado(); renderSide(); pintaConta(); } };
