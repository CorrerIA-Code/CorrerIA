/* Ler um encarte. */
import { reloads } from "../api/search.js";
import { errorMsg, noHA, read } from "../api/server.js";
import { SUG_SOURCES, encSel, encT, renderEnc, setEncSel, setEncT, sugClosing } from "../components/suggestions.js";
import { T_IC } from "../components/title-icons.js";
import { DLG, openDialog, closeDialog } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { CAT, D, G, MODE } from "../core/state.js";
import { activeCategory } from "../helpers/offers.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, travar } from "../shared/lit.js";
import { noteLeftOut, shrinksAll } from "./list-photo.js";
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
$('flyer-file').addEventListener('change', function(){
  var inp = this, fileList = [].slice.call(inp.files || []);
  if (!fileList.length){ inp.value = ''; return; }
  shrinksAll(fileList).then(function(r){
    setEncSel(encSel.concat(r.fotos)); inp.value = ''; renderEnc();
    $('flyer-msg').className = 'hint'; $('flyer-msg').textContent = (encSel.length > 1 ? encSel.length + ' fotos.' : '1 foto.') + ' Diga de qual loja é e toque em Ler com IA.'; noteLeftOut('flyer-msg', r.fora);
    if (!$('flyer-store').value) $('flyer-store').focus();
  }, function(e){ inp.value = ''; $('flyer-msg').className = 'hint err'; $('flyer-msg').textContent = e.message; });
});
$('flyer-prev').addEventListener('click', function(e){ var b = e.target.closest('.photo-rm'); if (!b) return; encSel.splice(Number(b.dataset.i), 1); renderEnc(); });
var ENC_BOX = $('flyer-box');
export function openEnc(){
  var content = html`<div class="window-form"><p class="hint">Escolha as fotos ou os prints do encarte para a IA ler os preços.</p><div
    class="row-form"><label class="ghost big" for="flyer-file" id="flyer-btn"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.IMAGE)}</svg>Escolher fotos</label></div>${ENC_BOX}</div>`;
  openDialog('Encarte ou print de preços', '', content, null, true);
  draw(html`<svg viewBox="0 0 24 24" aria-hidden="true">${T_IC.image}</svg>`, $('window-ic'));  // o do Mandar encarte
  DLG.aoFechar = function(){ sugClosing(); $('flyer-sec').appendChild(ENC_BOX); };  // a leitura começada segue, e a caixa diz o resultado
}
// A leitura de agora: o Fechar da caixa larga a de antes, e o que ela trouxer não mexe nas fotos novas
var READING = 0;
$('flyer-close').addEventListener('click', function(){ clearTimeout(encT); READING++; $('flyer-read').disabled = false; setEncSel([]); $('flyer-store').value = ''; sugClosing(); renderEnc(); if (DLG && ENC_BOX.closest('#window-body')) closeDialog(); });
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-enc]'); if (!b) return;
  if (b.dataset.enc) $('flyer-store').value = b.dataset.enc;
  $('flyer-file').click();
});
function waitEnc(id, n, done, sent, turn){
  setEncT(setTimeout(function(){
    fetch('api/ler-lista?id=' + encodeURIComponent(id), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      if (turn !== READING) return;
      var now = Number(arr(j.partes)[0]) || 0, unread = function(read){ setEncSel(encSel.filter(function(u){ return read.indexOf(u) < 0; })); renderEnc(); $('flyer-box').hidden = false; };
      if (j.status === 'lendo' && (n < 120 || now > (done || 0))) return waitEnc(id, now > (done || 0) ? 0 : n + 1, now, sent, turn);
      $('flyer-read').disabled = false;
      var msg = $('flyer-msg');
      if (j.status !== 'pronto'){ msg.className = 'hint err'; msg.textContent = j.erro || 'A leitura demorou demais. Tente de novo.'; return; }
      var itemList = arr(j.precos);
      msg.className = 'hint ok';
      msg.textContent = (j.ofertas ? 'Li ' + j.ofertas + (j.ofertas > 1 ? ' ofertas' : ' oferta') + ' do ' + j.loja + '.' : 'Não achei ofertas legíveis do ' + j.loja + '.')
        + (itemList.length ? ' ' + (itemList.length > 1 ? itemList.length + ' itens da sua lista ganharam preço: ' : '1 item da sua lista ganhou preço: ') + itemList.join(', ') + '.' : '');
      if (j.lidas){  // parou no meio: as fotos que faltaram ficam, para o próximo toque
        msg.className = 'hint err'; msg.textContent += ' A IA leu ' + j.lidas[0] + ' de ' + j.lidas[1] + ' fotos. Toque em Ler com IA de novo para as outras. ' + (j.falhou || '');
        unread(sent.slice(0, j.lidas[0])); reloads(); return;
      }
      unread(sent);  // as fotos escolhidas durante a leitura ficam, para o próximo toque
      reloads();
    }).catch(function(){ if (turn !== READING) return; if (n < 120) waitEnc(id, n + 1, done, sent, turn); else { $('flyer-read').disabled = false; $('flyer-msg').className = 'hint err'; $('flyer-msg').textContent = noHA(); } });
  }, 1500));
}
$('flyer-read').addEventListener('click', function(){
  var store = $('flyer-store').value.trim(), msg = $('flyer-msg'), b = this;
  if (!encSel.length){ msg.className = 'hint err'; msg.textContent = 'Escolha as fotos do encarte.'; return; }
  if (store.length < 2){ msg.className = 'hint err'; msg.textContent = 'Diga de qual loja é o encarte.'; $('flyer-store').focus(); return; }
  if (MODE !== 'addon'){ msg.className = 'hint'; msg.textContent = 'No Home Assistant, a IA lê o encarte do ' + store + ' e os preços entram nas ofertas e na sua lista.'; return; }
  msg.className = 'hint'; msg.textContent = 'A IA está lendo ' + (encSel.length > 1 ? 'as fotos' : 'a foto') + ' do encarte… pode levar até um minuto.'; travar(b);
  var cat = CAT && CAT.id !== 'online' ? CAT.id : 'mercados', sent = encSel.slice(), turn = ++READING;
  fetch('api/ler-encarte', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({imagens:sent, loja:store, categoria:cat})})
    .then(function(r){ return read(r, 'Não consegui enviar. As fotos podem estar grandes demais.'); })
    .then(function(j){ if (turn === READING) waitEnc(j.id, 0, 0, sent, turn); })
    .catch(function(err){ if (turn !== READING) return; b.disabled = false; msg.className = 'hint err'; msg.textContent = errorMsg(err); });
});
