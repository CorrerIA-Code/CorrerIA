/* O que a barra do lado lembra e como se redesenha. */
const LADO = { ato: "data-act", lido: LS.get("ladoCurto", false) === true, guarda: (v) => LS.set("ladoCurto", v), pinta() { vestirLado(); renderSide(); pintaConta(); } };
