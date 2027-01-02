/* As contas da tela (pricesOf, costOf, eachOf, rightOnes) para as casas que o test_same_bill.py manda: as mesmas funções que desenham a Minha lista. */
import { openPage } from "./_page.mjs";

const inside = openPage(["DEPARTMENTS", "MKT", "NORMS", "SIMILAR_ONES", "STORE_GENERICS", "DISCOUNT_NAME"]);
const open = inside("(h) => { setD(h.of); indexes(); setState(normalizes(h.cfg)); storeAnswers({parecidos: h.similar}); }");
const bill = inside(`() => state.lista.map(function(it){
  var n = qtyOf(it), p = pricesOf(it.produto, n), row = function(y){ return [G[y.id].nome, costOf(y, n), eachOf(y, n), !!y.parecido]; };
  return {produto: it.produto, n: n, precos: p.map(row), certos: rightOnes(p).map(row), rua: rightOnes(p).filter(function(y){ return !y.online; }).map(row)};
})`);

let text = "";
for await (const part of process.stdin) text += part;
process.stdout.write(JSON.stringify(JSON.parse(text).map((h) => { open(h); return bill(); })));
