/* Limpar os preços de um item (o X ao lado do preço), com o Desfazer. */
import { SIMILAR, SEARCHED_ONES } from "../components/nav.js";
import { errorMsg, read, toast } from "../api/server.js";
import { arr } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { D, MODE, state } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { SAVED_YES } from "./benefits.js";
import { toastDoes } from "./list.js";

function asksClear(body){
  if (MODE !== 'addon') return Promise.resolve({});
  return fetch('api/limpar-preco', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)})
    .then(function(r){ return read(r, 'Não consegui limpar. Tente de novo.'); });
}
/* Tira desta tela os preços do item e devolve como pôr de volta */
export function takesPrices(product){
  var k = norm(product), mine = function(x){ return norm(x) === k; }, back = [], report = (D && D.relatorio) || {};
  var fromMap = function(m){ Object.keys(m || {}).filter(mine).forEach(function(x){ var v = m[x]; delete m[x]; back.push(function(){ if (!(x in m)) m[x] = v; }); }); };
  var found = arr(D && D.lista).filter(function(it){ return mine(it.produto); });
  if (found.length){
    D.lista = D.lista.filter(function(it){ return !mine(it.produto); });
    back.push(function(){ if (!D.lista.some(function(it){ return mine(it.produto); })) D.lista = D.lista.concat(found); });
  }
  if (arr(report.sem_preco).some(mine)){
    report.sem_preco = report.sem_preco.filter(function(x){ return !mine(x); });
    back.push(function(){ report.sem_preco = report.sem_preco.concat([product]); });
  }
  [report.sugestoes, SIMILAR, SEARCHED_ONES, SAVED_YES].forEach(fromMap);
  state.lista.filter(function(it){ return mine(it.produto) && it.escolha; }).forEach(function(it){ var e = it.escolha; delete it.escolha; back.push(function(){ it.escolha = it.escolha || e; }); });
  return function(){ back.forEach(function(f){ f(); }); };
}
export function clearsPrices(product){
  return asksClear({produto:product}).then(function(j){
    var hadChoice = state.lista.some(function(it){ return norm(it.produto) === norm(product) && it.escolha; }), putsBack = takesPrices(product);
    if (hadChoice) save(false);
    everything();
    toastDoes('Preços limpos: ' + product, 'Desfazer', function(){
      return asksClear({desfazer:j.id}).then(function(){ putsBack(); if (hadChoice) save(false); everything(); toast('Os preços voltaram: ' + product); })
        .catch(function(e){ toast(errorMsg(e)); });
    });
  }).catch(function(e){ toast(errorMsg(e)); });
}
