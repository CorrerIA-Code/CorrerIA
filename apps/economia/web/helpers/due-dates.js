/* Os prazos em dias, semanas e meses: o A cada, o estoque e os limites de cada um. */
// O estoque: mes, para quem compra só para o mês. O do Outro fica como o número e a unidade («45dia»,
// «3mes»)
export var STOCK_ID = [{id:'mes', n:1, un:'mes'}, {id:'pouco', n:2, un:'mes'}, {id:'normal', n:6, un:'mes'}, {id:'bastante', n:12, un:'mes'}];
export var DUE_DATE_MAX = {dia:365, semana:104, mes:120, km:100, pagina:200, loja:200, pct:90};
export function daysEach(v){ v = Math.round(Number(v)); return v >= 1 && v <= DUE_DATE_MAX.dia ? v : 0; }  // O EVERY_LIMIT do servidor (dias; 0: Nunca)
export function otherStock(v){ var m = /^([1-9]\d{0,2})(dia|semana|mes)$/.exec(String(v || '')); return m && Number(m[1]) <= DUE_DATE_MAX[m[2]] ? {n:Number(m[1]), un:m[2]} : null; }
export function restockDays(r){ return r.cada * (r.unidade === 'mes' ? 30 : r.unidade === 'semana' ? 7 : 1); }
