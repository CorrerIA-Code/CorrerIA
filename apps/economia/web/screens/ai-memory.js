/* A Memória da IA. */
import { noHA, toast } from "../api/server.js";
import { $ } from "../core/boot.js";
import { MODE } from "../core/state.js";
import { cuts } from "../helpers/format.js";
import { draw, html, chunks } from "../shared/lit.js";
import { tryHere } from "./fuel.js";
import { IC_L } from "./lists.js";
import { memoryCost } from "../shared/memory-cost.js";

// A Memória da IA (Integrações, antes do Falar): uma lista só, da casa, compartilhada por todos os apps (fica na pasta share do Home Assistant);
// escrever uma frase, ver a lista, apagar
export var MEM = null;
export function setMEM(v) { return (MEM = v); }
// A lista que não veio: a frase e o Tentar de novo, no lugar dela; sem a frase, somem
export function memoryMissing(txt){
  var p = $('mem-missing');
  p.textContent = txt || ''; p.hidden = !txt;
  tryHere(p, txt ? 'memoria' : '');
}
export function renderMemory(){
  var ul = $('mem-list');
  if (!ul) return;
  memoryMissing('');
  draw(chunks(((MEM && MEM.lista) || []).map(function(x){
    var t = /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec(x.em || '');
    var src = [t ? t[3] + '/' + t[2] + '/' + t[1] + ' ' + t[4] + ':' + t[5] : '', x.app, x.quem].filter(function(v){ return !!v; }).join(' · ');
    return html`<li><span><b>${x.texto}</b><small>${src}</small></span><button
      type="button" class="ghost mem-del" data-mem="${x.id}" tabindex="-1" aria-label="Apagar">${IC_L.lixo}</button></li>`;
  })), ul);
  $('mem-cost').textContent = memoryCost(MEM && MEM.lista);
  $('mem-search').hidden = ((MEM && MEM.lista) || []).length < 2;  // A busca rápida, com duas frases ou mais
  applyMemSearch();
}
/* O campo fica sempre no alto e filtra enquanto se escreve, sem acento nem maiúscula; o X limpa. Nas Configurações, com algo escrito, os cartões de
   todas as abas, sem as abas. Esconde pela classe search-outside (o hidden de cada cartão é das opções). */
export function foldTxt(t){ return String(t == null ? '' : t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim(); }
// As palavras em qualquer ordem («chave casa» acha «Chave da casa»), como nos outros apps; txt e q já sem acento nem maiúscula
export function hasAll(txt, q){ return q.split(' ').every(function(p){ return txt.indexOf(p) >= 0; }); }
function applyMemSearch(){
  var q = foldTxt($('mem-search-in').value), someOne = false;
  $('mem-search-x').hidden = !$('mem-search-in').value;
  [].forEach.call($('mem-list').children, function(li){ var ok = !q || hasAll(foldTxt(li.textContent), q); li.classList.toggle('search-outside', !ok); if (ok) someOne = true; });
  $('mem-search-nothing').hidden = !q || someOne;
}
$('mem-search-in').addEventListener('input', applyMemSearch);
$('mem-search-x').addEventListener('click', function(){ $('mem-search-in').value = ''; applyMemSearch(); });
export function changeMemory(body, ok){
  if (MODE !== 'addon'){
    if (body.acao === 'apagar') MEM.lista = MEM.lista.filter(function(x){ return x.id !== body.id; });
    else {
      var t = cuts(String(body.texto || '').replace(/\s+/g, ' ').trim(), 4000);
      if (t.length < 3){ toast('Escreva o que é para lembrar.'); return; }
      MEM.lista.push({id:'m' + Date.now(), texto:t, em:new Date().toISOString(), app:'EconomIA', quem:'Ana'});
    }
    $('memTexto').value = ''; renderMemory(); toast(ok); return;
  }
  fetch('api/memoria-ia', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(r){ if (!r.ok){ toast(r.j.erro || 'Não consegui salvar. Tente de novo.'); return; } MEM = r.j; if (body.acao !== 'apagar') $('memTexto').value = ''; renderMemory(); toast(ok); })
    .catch(function(){ toast(noHA()); });
}
