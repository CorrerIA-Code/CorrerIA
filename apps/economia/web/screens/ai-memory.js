/* A Memória da IA. */
import { semHA, toast } from "../api/server.js";
import { $ } from "../core/boot.js";
import { MODO } from "../core/state.js";
import { corta } from "../helpers/format.js";
import { desenhar, html, pedacos } from "../shared/lit.js";
import { IC_L } from "./lists.js";

// A Memória da IA (Integrações, antes do Falar): uma lista só, da casa, compartilhada por todos os apps (fica na pasta share do Home Assistant);
// escrever uma frase, ver a lista, apagar
export var MEM = null;
export function setMEM(v) { return (MEM = v); }
export function pintaMemoria(){
  var ul = $('memLista');
  if (!ul) return;
  desenhar(pedacos(((MEM && MEM.lista) || []).map(function(x){
    var t = /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec(x.em || '');
    var de = [t ? t[3] + '/' + t[2] + '/' + t[1] + ' ' + t[4] + ':' + t[5] : '', x.app, x.quem].filter(function(v){ return !!v; }).join(' · ');
    return html`<li><span><b>${x.texto}</b><small>${de}</small></span><button
      type="button" class="ghost mem-del" data-mem="${x.id}" tabindex="-1" aria-label="Apagar">${IC_L.lixo}</button></li>`;
  })), ul);
  $('memBusca').hidden = ((MEM && MEM.lista) || []).length < 2;  // A busca rápida, com duas frases ou mais
  aplicaBuscaMem();
}
/* O campo fica sempre no alto e filtra enquanto se escreve, sem acento nem maiúscula; o X limpa. Nas Configurações, com algo escrito, os cartões de
   todas as abas, sem as abas. Esconde pela classe busca-fora (o hidden de cada cartão é das opções). */
export function dobraTxt(t){ return String(t == null ? '' : t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim(); }
// As palavras em qualquer ordem («chave casa» acha «Chave da casa»), como nos outros apps; txt e q já sem acento nem maiúscula
export function temTudo(txt, q){ return q.split(' ').every(function(p){ return txt.indexOf(p) >= 0; }); }
function aplicaBuscaMem(){
  var q = dobraTxt($('memBuscaIn').value), algum = false;
  $('memBuscaX').hidden = !$('memBuscaIn').value;
  [].forEach.call($('memLista').children, function(li){ var ok = !q || temTudo(dobraTxt(li.textContent), q); li.classList.toggle('busca-fora', !ok); if (ok) algum = true; });
  $('memBuscaNada').hidden = !q || algum;
}
$('memBuscaIn').addEventListener('input', aplicaBuscaMem);
$('memBuscaX').addEventListener('click', function(){ $('memBuscaIn').value = ''; aplicaBuscaMem(); });
export function mudaMemoria(corpo, ok){
  if (MODO !== 'addon'){
    if (corpo.acao === 'apagar') MEM.lista = MEM.lista.filter(function(x){ return x.id !== corpo.id; });
    else {
      var t = corta(String(corpo.texto || '').replace(/\s+/g, ' ').trim(), 240);
      if (t.length < 3){ toast('Escreva o que é para lembrar.'); return; }
      MEM.lista.push({id:'m' + Date.now(), texto:t, em:new Date().toISOString(), app:'EconomIA', quem:'Ana'});
    }
    $('memTexto').value = ''; pintaMemoria(); toast(ok); return;
  }
  fetch('api/memoria-ia', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(corpo)})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(r){ if (!r.ok){ toast(r.j.erro || 'Não consegui salvar. Tente de novo.'); return; } MEM = r.j; if (corpo.acao !== 'apagar') $('memTexto').value = ''; pintaMemoria(); toast(ok); })
    .catch(function(){ toast(semHA()); });
}
