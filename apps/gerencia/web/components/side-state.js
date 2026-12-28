/* O que a barra do lado lembra e como se redesenha. */
const LADO = { lido: store.get('ladoCurto', false) === true, guarda: v => store.set('ladoCurto', v), pinta() { vestirLado(); pintarLado(); } };
