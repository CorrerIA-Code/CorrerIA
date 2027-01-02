/* Quantas unidades de um item. */
// quantas unidades do item: o − e o + do cartão (1 de começo, até 99); multiplica o total, a economia e o roteiro
export function qtyOf(it){ var n = Math.round(Number(it && it.qtd)); return n >= 2 && n <= 99 ? n : 1; }
export function timesOf(it, es){ return es && (es.q || es.sim) ? 1 : qtyOf(it); }
