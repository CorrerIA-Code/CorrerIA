/* O que a barra do lado lembra e como se redesenha. */
const LADO = { lido: guardada('odisseia-lado-curto') === '1', guarda: v => guardar('odisseia-lado-curto', v ? '1' : '0'), pinta() { vestirLado(); pintarNav(); } };
