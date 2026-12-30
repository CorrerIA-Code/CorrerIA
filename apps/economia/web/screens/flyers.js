/* Ler um encarte. */
import { reloads } from "../api/search.js";
import { errorMsg, read } from "../api/server.js";
import { SUG_SOURCES, encSel, encT, renderEnc, setEncSel, setEncT, sugClosing } from "../components/suggestions.js";
import { T_IC } from "../components/title-icons.js";
import { DLG, openDialog, closeDialog } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { CAT, D, G, MODE } from "../core/state.js";
import { activeCategory } from "../helpers/offers.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, nothing, travar } from "../shared/lit.js";
import { MAX_PHOTO_COUNT, shrinks } from "./list-photo.js";
import { storeDist } from "./route.js";

// as sugestões do campo da loja: as lojas do tipo da aba (na aba Online, os mercados)
SUG_SOURCES.encLojas = function(){
  var cat = CAT && CAT.id !== 'online' ? CAT : D.categorias.filter(function(c){ return c.id === 'mercados'; })[0];
  return cat ? arr(cat.redes).map(function(r){ return r.nome; }) : [];
};
// A Outra do Quanto pagou?: todas as lojas dos tipos ligados, as mais perto primeiro
SUG_SOURCES.pagoLojas = function(){
  return Object.keys(G).filter(activeCategory).sort(function(a, b){ return storeDist(a) - storeDist(b); }).map(function(id){ return G[id].nome; });
};
$('encArq').addEventListener('change', function(){
  var inp = this, fileList = [].slice.call(inp.files || []).slice(0, MAX_PHOTO_COUNT - encSel.length);
  if (!fileList.length){ inp.value = ''; return; }
  Promise.all(fileList.map(shrinks)).then(function(urls){
    setEncSel(encSel.concat(urls)); inp.value = ''; renderEnc();
    $('encMsg').className = 'hint'; $('encMsg').textContent = (encSel.length > 1 ? encSel.length + ' fotos.' : '1 foto.') + ' Diga de qual loja é e toque em Ler com IA.';
    if (!$('encLoja').value) $('encLoja').focus();
  }, function(){ inp.value = ''; $('encMsg').className = 'hint err'; $('encMsg').textContent = 'Não consegui abrir essa foto. Use JPG ou PNG.'; });
});
$('encPrev').addEventListener('click', function(e){ var b = e.target.closest('.foto-rm'); if (!b) return; encSel.splice(Number(b.dataset.i), 1); renderEnc(); });
var ENC_BOX = $('encBox');
export function openEnc(){
  var content = html`<div class="jn-form"><p class="hint">Escolha as fotos ou os prints do encarte para a IA ler os preços.</p><div
    class="row-form"><label class="ghost big" for="encArq" id="encBtn"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.IMAGE)}</svg>Escolher fotos</label></div>${ENC_BOX}</div>`;
  openDialog('Encarte ou print de preços', '', content, null, true);
  draw(html`<svg viewBox="0 0 24 24" aria-hidden="true">${T_IC.image}</svg>`, $('jnIc'));  // o do Mandar encarte
  DLG.aoFechar = function(){ clearTimeout(encT); sugClosing(); $('encSec').appendChild(ENC_BOX); };
}
$('encFechar').addEventListener('click', function(){ clearTimeout(encT); setEncSel([]); $('encLoja').value = ''; sugClosing(); renderEnc(); if (DLG && ENC_BOX.closest('#jnCorpo')) closeDialog(); });
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-enc]'); if (!b) return;
  if (b.dataset.enc) $('encLoja').value = b.dataset.enc;
  $('encArq').click();
});
function waitEnc(id, n){
  setEncT(setTimeout(function(){
    fetch('api/ler-lista?id=' + encodeURIComponent(id), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      if (j.status === 'lendo' && n < 120) return waitEnc(id, n + 1);
      $('encLer').disabled = false;
      var msg = $('encMsg');
      if (j.status !== 'pronto'){ msg.className = 'hint err'; msg.textContent = j.erro || 'A leitura demorou demais. Tente de novo.'; return; }
      var itemList = arr(j.precos);
      msg.className = 'hint ok';
      msg.textContent = (j.ofertas ? 'Li ' + j.ofertas + (j.ofertas > 1 ? ' ofertas' : ' oferta') + ' do ' + j.loja + '.' : 'Não achei ofertas legíveis do ' + j.loja + '.')
        + (itemList.length ? ' ' + (itemList.length > 1 ? itemList.length + ' itens da sua lista ganharam preço: ' : '1 item da sua lista ganhou preço: ') + itemList.join(', ') + '.' : '');
      setEncSel([]); draw(nothing, $('encPrev'));
      reloads();
    }).catch(function(){ if (n < 120) waitEnc(id, n + 1); else $('encLer').disabled = false; });
  }, 1500));
}
$('encLer').addEventListener('click', function(){
  var store = $('encLoja').value.trim(), msg = $('encMsg'), b = this;
  if (!encSel.length){ msg.className = 'hint err'; msg.textContent = 'Escolha as fotos do encarte.'; return; }
  if (store.length < 2){ msg.className = 'hint err'; msg.textContent = 'Diga de qual loja é o encarte.'; $('encLoja').focus(); return; }
  if (MODE !== 'addon'){ msg.className = 'hint'; msg.textContent = 'No Home Assistant, a IA lê o encarte do ' + store + ' e os preços entram nas ofertas e na sua lista.'; return; }
  msg.className = 'hint'; msg.textContent = 'A IA está lendo ' + (encSel.length > 1 ? 'as fotos' : 'a foto') + ' do encarte… pode levar até um minuto.'; travar(b);
  var cat = CAT && CAT.id !== 'online' ? CAT.id : 'mercados';
  fetch('api/ler-encarte', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({imagens:encSel, loja:store, categoria:cat})})
    .then(function(r){ return read(r, 'Não consegui enviar. As fotos podem estar grandes demais.'); })
    .then(function(j){ waitEnc(j.id, 0); })
    .catch(function(err){ b.disabled = false; msg.className = 'hint err'; msg.textContent = errorMsg(err); });
});
