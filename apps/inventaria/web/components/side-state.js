/* O que a barra do lado lembra e como se redesenha. */
import { LS } from "../helpers/format.js";
import { renderAccount } from "../screens/home.js";
import { putOnSide } from "../shared/side-menu.js";
import { renderSide } from "./nav.js";

export const SIDE = { ato: "data-act", lido: LS.get("ladoCurto", false) === true, guarda: (v) => LS.set("ladoCurto", v), pinta() { putOnSide(); renderSide(); renderAccount(); } };
