/* Ler um encarte. */
import { recarrega } from "../api/search.js";
import { erroMsg, lida } from "../api/server.js";
import { SUG_FONTES, encSel, encT, pintaEnc, setEncSel, setEncT, sugFechar } from "../components/suggestions.js";
import { T_IC } from "../components/title-icons.js";
import { JN, abreJanela, fechaJanela } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { CAT, D, G, MODO } from "../core/state.js";
import { catAtiva } from "../helpers/offers.js";
import { desenhar, html, nothing, travar } from "../shared/lit.js";
import { MAX_FOTOS, reduz } from "./list-photo.js";
import { distLoja } from "./route.js";

// as sugestões do campo da loja: as lojas do tipo da aba (na aba Online, os mercados)
SUG_FONTES.encLojas = function(){
  var cat = CAT && CAT.id !== 'online' ? CAT : D.categorias.filter(function(c){ return c.id === 'mercados'; })[0];
  return cat ? arr(cat.redes).map(function(r){ return r.nome; }) : [];
};
// A Outra do Quanto pagou?: todas as lojas dos tipos ligados, as mais perto primeiro
SUG_FONTES.pagoLojas = function(){
  return Object.keys(G).filter(catAtiva).sort(function(a, b){ return distLoja(a) - distLoja(b); }).map(function(id){ return G[id].nome; });
};
$('encArq').addEventListener('change', function(){
  var inp = this, arqs = [].slice.call(inp.files || []).slice(0, MAX_FOTOS - encSel.length);
  if (!arqs.length){ inp.value = ''; return; }
  Promise.all(arqs.map(reduz)).then(function(urls){
    setEncSel(encSel.concat(urls)); inp.value = ''; pintaEnc();
    $('encMsg').className = 'hint'; $('encMsg').textContent = (encSel.length > 1 ? encSel.length + ' fotos.' : '1 foto.') + ' Diga de qual loja é e toque em Ler com IA.';
    if (!$('encLoja').value) $('encLoja').focus();
  }, function(){ inp.value = ''; $('encMsg').className = 'hint err'; $('encMsg').textContent = 'Não consegui abrir essa foto. Use JPG ou PNG.'; });
});
$('encPrev').addEventListener('click', function(e){ var b = e.target.closest('.foto-rm'); if (!b) return; encSel.splice(Number(b.dataset.i), 1); pintaEnc(); });
var ENC_BOX = $('encBox');
export function abreEnc(){
  var content = html`<div class="jn-form"><p class="hint">Escolha as fotos ou os prints do encarte para a IA ler os preços.</p><div
    class="row-form"><label class="ghost big" for="encArq" id="encBtn"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>Escolher fotos</label></div>${ENC_BOX}</div>`;
  abreJanela('Encarte ou print de preços', '', content, null, true);
  desenhar(html`<svg viewBox="0 0 24 24" aria-hidden="true">${T_IC.image}</svg>`, $('jnIc'));  // o do Mandar encarte
  JN.aoFechar = function(){ clearTimeout(encT); sugFechar(); $('encSec').appendChild(ENC_BOX); };
}
$('encFechar').addEventListener('click', function(){ clearTimeout(encT); setEncSel([]); $('encLoja').value = ''; sugFechar(); pintaEnc(); if (JN && ENC_BOX.closest('#jnCorpo')) fechaJanela(); });
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-enc]'); if (!b) return;
  if (b.dataset.enc) $('encLoja').value = b.dataset.enc;
  $('encArq').click();
});
function esperaEnc(id, n){
  setEncT(setTimeout(function(){
    fetch('api/ler-lista?id=' + encodeURIComponent(id), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      if (j.status === 'lendo' && n < 120) return esperaEnc(id, n + 1);
      $('encLer').disabled = false;
      var msg = $('encMsg');
      if (j.status !== 'pronto'){ msg.className = 'hint err'; msg.textContent = j.erro || 'A leitura demorou demais. Tente de novo.'; return; }
      var lista = arr(j.precos);
      msg.className = 'hint ok';
      msg.textContent = (j.ofertas ? 'Li ' + j.ofertas + (j.ofertas > 1 ? ' ofertas' : ' oferta') + ' do ' + j.loja + '.' : 'Não achei ofertas legíveis do ' + j.loja + '.')
        + (lista.length ? ' ' + (lista.length > 1 ? lista.length + ' itens da sua lista ganharam preço: ' : '1 item da sua lista ganhou preço: ') + lista.join(', ') + '.' : '');
      setEncSel([]); desenhar(nothing, $('encPrev'));
      recarrega();
    }).catch(function(){ if (n < 120) esperaEnc(id, n + 1); else $('encLer').disabled = false; });
  }, 1500));
}
$('encLer').addEventListener('click', function(){
  var loja = $('encLoja').value.trim(), msg = $('encMsg'), b = this;
  if (!encSel.length){ msg.className = 'hint err'; msg.textContent = 'Escolha as fotos do encarte.'; return; }
  if (loja.length < 2){ msg.className = 'hint err'; msg.textContent = 'Diga de qual loja é o encarte.'; $('encLoja').focus(); return; }
  if (MODO !== 'addon'){ msg.className = 'hint'; msg.textContent = 'No Home Assistant, a IA lê o encarte do ' + loja + ' e os preços entram nas ofertas e na sua lista.'; return; }
  msg.className = 'hint'; msg.textContent = 'A IA está lendo ' + (encSel.length > 1 ? 'as fotos' : 'a foto') + ' do encarte… pode levar até um minuto.'; travar(b);
  var cat = CAT && CAT.id !== 'online' ? CAT.id : 'mercados';
  fetch('api/ler-encarte', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({imagens:encSel, loja:loja, categoria:cat})})
    .then(function(r){ return lida(r, 'Não consegui enviar. As fotos podem estar grandes demais.'); })
    .then(function(j){ esperaEnc(j.id, 0); })
    .catch(function(err){ b.disabled = false; msg.className = 'hint err'; msg.textContent = erroMsg(err); });
});
