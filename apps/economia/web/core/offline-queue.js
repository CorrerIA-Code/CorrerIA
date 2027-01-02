/* A fila de «sem conexão»: o que a pessoa fez fica neste aparelho até o EconomIA responder, e vai na ordem. Uma fila só para o preço pago e para os avisos
   ao InventarIA. O k é o carimbo de cada pedido: o que chegou e ficou sem resposta vai de novo com o mesmo, e o servidor não o atende duas vezes. */
import { arr } from "./boot.js";
import { MODE, readLocal, writeLocal } from "./state.js";

var WAIT = 5000, SLOW = 30000;
export function stamp(){ return Date.now().toString(36) + Math.random().toString(36).slice(2, 10); }
/* Manda um pedido; rejeita com TypeError quando ele não chegou, ou chegou e não se sabe: vale tentar de novo */
export function asksOnce(route, body){
  var c = window.AbortController ? new AbortController() : null, t = setTimeout(function(){ if (c) c.abort(); }, SLOW);
  return fetch(route, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body), signal:c ? c.signal : undefined})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j || {}}; }); })
    .then(function(x){ if (!x.ok && !x.j.erro) throw new TypeError('sem o app'); return x; }, function(){ throw new TypeError('sem conexão'); })
    .finally(function(){ clearTimeout(t); });
}
/* key: onde ela fica no aparelho; routeOf(item): para onde vai; answered(item, x): o que fazer com a resposta ({ok, j}), aceita ou recusada */
export function offlineQueue(key, routeOf, answered){
  var memory = null, going = false, timer = null;  // sem o armazenamento do navegador, até fechar a página
  function all(){ return memory || arr(readLocal(key)); }
  function store(l){ memory = writeLocal(key, l) ? null : l; }
  function idOf(x){ return x.k || (x.corpo || {}).k; }
  function drop(k){ store(all().filter(function(x){ return idOf(x) !== k; })); }
  function go(){
    var x = all()[0];
    if (!x || going || MODE !== 'addon') return;
    going = true; clearTimeout(timer);
    asksOnce(routeOf(x), Object.assign({}, x.corpo, {k:idOf(x)})).then(function(r){
      var still = all().some(function(y){ return idOf(y) === idOf(x); });
      drop(idOf(x)); answered(x, r, still);
      return true;
    }, function(){ return false; }).then(function(wasDone){ going = false; if (wasDone) go(); else timer = setTimeout(go, WAIT); });
  }
  window.addEventListener('online', go);
  document.addEventListener('visibilitychange', function(){ if (!document.hidden) go(); });
  return {
    put:function(item, wait){ item.k = item.k || stamp(); store(all().concat([item])); if (wait){ clearTimeout(timer); timer = setTimeout(go, WAIT); } else go(); return item.k; },
    drop:drop, go:go, all:all
  };
}
