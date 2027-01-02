/* Ler a lista de uma foto ou de um texto. */
import { errorMsg, noHA, read } from "../api/server.js";
import { CODE_ID, openCod } from "../components/barcode.js";
import { setVoiceRec, voiceRec } from "../components/voice.js";
import { $, arr } from "../core/boot.js";
import { MODE, state } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { splitMessage } from "../helpers/split-message.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, live, nothing, chunks, travar, valorVivo } from "../shared/lit.js";
import { HIST_OPEN, isElsewhere, renderHist, setHISTOPEN } from "./history.js";
import { likeOnList, sameAsk } from "./same-question.js";
import { homeOf } from "./settings-extras.js";
import { HOME_VOICE, stopSpeech, renderRecording } from "./speak.js";

// ===== Ler itens de fotos ou de uma mensagem colada =====
// Escolher fotos abre o seletor do celular e a IA já começa a ler; Colar mensagem abre o campo de texto
// Escolher fotos junta quantas fotos quiser; a IA só lê ao tocar em Digitalizar com IA
export var photosSel = [], readingT = null;
function noAi(){ return document.documentElement.classList.contains('no-ai'); }
export function setReadingT(v) { return (readingT = v); }
export var ICO_MORE = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.PLUS)}</svg>`;
/* O Colar mensagem, o Histórico e o Código de barras abrem e fecham no mesmo toque, com o quadrinho marcado enquanto aberto (aria-expanded); abrir
   um fecha os outros (e a caixa das fotos). O Voltar do celular fecha só a caixa aberta (o popstate da janela). O Escolher fotos e o Falar saem da
   janela (a câmera, os arquivos, a janela Falar) e ficam como eram. E a caixa não tem mais o Fechar: o Novo item abre sempre com tudo fechado
   (closePanels em openItemDialog), menos na volta do Falar, com o que foi dito para conferir. */
export function panelOpen(){ return !$('photo-box').hidden ? ($('fotoTxt').hidden ? 'fotos' : 'texto') : HIST_OPEN ? 'hist' : CODE_ID.aberto ? 'cod' : ''; }
export function closePanels(less){
  if (less !== 'foto' && !$('photo-box').hidden && !HOME_VOICE) opensPhoto(false);
  if (less !== 'hist' && HIST_OPEN){ setHISTOPEN(false); renderHist(); }
  if (less !== 'cod' && CODE_ID.aberto) openCod(false);
}
// A leitura de agora: a caixa que fechou ou recomeçou larga a de antes, também a que ainda estava indo
var TURN = 0;
export function readingTurn(){ return TURN; }
export function opensPhoto(mode){
  clearTimeout(readingT); TURN++;
  $('text-btn').setAttribute('aria-expanded', String(mode === 'texto'));
  if (mode) closePanels('foto');
  if (mode !== 'voz'){ stopSpeech(); setVoiceRec('off'); }
  draw(nothing, $('photo-items')); $('photo-add-row').hidden = true; $('photo-rest').hidden = true; $('photo-msg').textContent = ''; $('photo-read').disabled = false;
  $('speech-box').hidden = mode !== 'voz'; $('speech-transcript').hidden = true;
  if (!mode){ photosSel = []; draw(nothing, $('photo-prev')); $('fotoTxt').value = ''; $('photo-box').hidden = true; return; }
  var text = mode === 'texto';
  if (text || mode === 'voz') photosSel = [];
  $('photo-box').hidden = false; $('fotoTxt').hidden = !text; $('photo-read').hidden = mode === 'voz'; $('photo-read').textContent = text && noAi() ? 'Separar os itens' : 'Digitalizar com IA';
  if (mode === 'voz'){ draw(nothing, $('photo-prev')); $('photo-prev').hidden = true; setVoiceRec('off'); renderRecording(); return; }
  renderPhotos();
  if (text) $('fotoTxt').focus();
}
function renderPhotos(){
  var n = photosSel.length, el = $('photo-prev');
  el.hidden = !n;
  draw(chunks([photosSel.map(function(u, i){ return html`<div class="photo-th"><img src="${u}" alt="Foto ${i + 1}" width="96" height="96" decoding="async"><button type="button" class="photo-rm" data-i="${i}" aria-label="Tirar a foto ${i + 1}">×</button></div>`; }), n ? html`<label class="photo-add" for="photo-file">${ICO_MORE}Mais fotos</label>` : '']), el);
  if (!$('fotoTxt').hidden) return;
  $('photo-read').disabled = !n;
  var msg = $('photo-msg'); msg.className = 'hint';
  msg.textContent = '';
}
$('photo-prev').addEventListener('click', function(e){
  var b = e.target.closest('.photo-rm'); if (!b) return;
  photosSel.splice(Number(b.dataset.i), 1);
  if (!photosSel.length){ opensPhoto(false); return; }  // Sem o Fechar, a caixa sai com a última foto
  draw(nothing, $('photo-items')); $('photo-add-row').hidden = true;
  renderPhotos();
});
$('text-btn').addEventListener('click', function(){ opensPhoto(panelOpen() === 'texto' ? false : 'texto'); });
export function shrinks(f, side, q){  // Lado e q, para a foto de um item
  return new Promise(function(ok, failure){
    var url = URL.createObjectURL(f), img = new Image();
    img.onload = function(){
      var k = Math.min(1, (side || 1600) / Math.max(img.naturalWidth, img.naturalHeight)), c = document.createElement('canvas');
      c.width = Math.max(1, Math.round(img.naturalWidth * k)); c.height = Math.max(1, Math.round(img.naturalHeight * k));
      var g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url); ok(c.toDataURL('image/jpeg', q || 0.82));
    };
    img.onerror = function(){ URL.revokeObjectURL(url); failure(); };
    img.src = url;
  });
}
// várias de uma vez: o map direto passaria o número da foto como o tamanho dela
// Entram as que abriram: {fotos, fora: o aviso das que não}; sem nenhuma, a promessa falha com o aviso
export function shrinksAll(fileList){
  return Promise.allSettled(fileList.map(function(f){ return shrinks(f); })).then(function(rs){
    var photos = rs.filter(function(r){ return r.status === 'fulfilled'; }).map(function(r){ return r.value; });
    if (!photos.length) throw new Error(rs.length > 1 ? 'Não consegui abrir essas fotos. Use JPG ou PNG.' : 'Não consegui abrir essa foto. Use JPG ou PNG.');
    return {fotos:photos, fora:leftOutTxt(rs.length - photos.length)};
  });
}
export function leftOutTxt(n){ return !n ? '' : n > 1 ? n + ' fotos não abriram e ficaram de fora. Use JPG ou PNG.' : '1 foto não abriu e ficou de fora. Use JPG ou PNG.'; }
// O aviso vem depois do texto de sempre da caixa
export function noteLeftOut(id, txt){ if (txt){ $(id).className = 'hint err'; $(id).textContent = ($(id).textContent + ' ' + txt).trim(); } }
$('photo-file').addEventListener('change', function(){
  var inp = this, msg = $('photo-msg');
  if ($('photo-box').hidden || !$('fotoTxt').hidden) photosSel = [];
  var fileList = [].slice.call(inp.files || []);
  if (!fileList.length){ inp.value = ''; return; }
  shrinksAll(fileList).then(function(r){
    photosSel = photosSel.concat(r.fotos); inp.value = ''; $('fotoTxt').value = '';
    opensPhoto('fotos'); noteLeftOut('photo-msg', r.fora);
  }, function(e){ opensPhoto('fotos'); msg.className = 'hint err'; msg.textContent = e.message; inp.value = ''; });
});
// no exemplo não há IA: o texto é separado aqui mesmo e a foto mostra itens de demonstração
export function sampleReading(txt){
  if (!txt) return [{produto:'Desinfetante lavanda', quantidade:'1'}, {produto:'Detergente 500 ml', quantidade:'3'}, {produto:'Pão de forma'}, {produto:'Leite UHT integral · 1 L', quantidade:'6'}];
  return splitMessage(txt);
}
// Sem a IA, o Colar mensagem separa por linha, vírgula e «e»
function showSplit(txt){
  var items = splitMessage(txt);
  showRead(items);
  if (!items.length) $('photo-msg').textContent = 'Não achei itens de compra. Ponha um item por linha.';
}
// Colar várias linhas no campo Item não vira um item só: abre o Colar mensagem, já separado para conferir
$('new-item').addEventListener('paste', function(e){
  var txt = e.clipboardData ? e.clipboardData.getData('text/plain') : '';
  if (txt.split(/\n/).filter(function(l){ return l.trim(); }).length < 2) return;
  e.preventDefault(); opensPhoto('texto'); $('fotoTxt').value = txt.trim(); showSplit(txt);
});
/* A quantidade lida («3», «2 pacotes») vem no − e +, e é ela que vai para a lista. A medida («2 kg», «meio quilo») não é quantidade: vai para o
   nome, onde a busca a lê */
function qtyRead(t){
  t = String(t == null ? '' : t).trim();
  var m = t.match(/^(\d+)(?![\d.,/])\s*(.*)$/);
  if (m && !/^(kg|quilo|kilo|g|gr|grama|mg|ml|l|lt|litro|cm|m|metro)s?\b/i.test(m[2])) return {n:Math.max(1, Math.min(99, Number(m[1]))), medida:''};
  return {n:1, medida:/\d|^mei[oa]\b/i.test(t) ? t : ''};
}
function qtyRow(n, name){
  return html`<span class="quantity" role="group" aria-label="Quantidade de ${name}"><button type="button" class="ghost quantity-b" data-fq="-1" aria-label="Menos" ?disabled=${live(n <= 1)}>−</button><b
    class="num" aria-live="polite" .textContent=${live(String(n))}></b><button type="button" class="ghost quantity-b" data-fq="1" aria-label="Mais" ?disabled=${live(n >= 99)}>+</button></span>`;
}
$('photo-items').addEventListener('click', function(e){
  var b = e.target.closest('[data-fq]'); if (!b) return;
  var g = b.parentNode, n = Math.max(1, Math.min(99, Number(g.querySelector('b').textContent) + Number(b.dataset.fq)));
  g.querySelector('b').textContent = n; g.firstElementChild.disabled = n <= 1; g.lastElementChild.disabled = n >= 99;
});
/* O que já foi lido, com o que a pessoa ajustou na tela: o Ler o resto junta o que falta sem desfazer nada. */
var READ = [];
function onChosenList(name){ var k = norm(name), it = state.lista.filter(function(x){ return norm(x.produto) === k; })[0]; return !!it && !isElsewhere(it); }
function takeEdits(){
  [].forEach.call($('photo-items').children, function(li, k){
    var i = READ[k], n = li.querySelector('.quantity b'); if (!i) return;
    i.produto = li.querySelector('textarea').value.trim() || i.produto; i.marcado = li.querySelector('input[type=checkbox]').checked;
    if (n) i.qtd = Number(n.textContent);
  });
}
export function showRead(items, more){  // more: o resto de uma leitura que parou no meio
  var msg = $('photo-msg');
  if (more) takeEdits(); else READ = [];
  var has = {}; READ.forEach(function(i){ has[norm(i.produto)] = 1; });
  READ = READ.concat(arr(items).map(function(i){
    var n = String(i.produto || '').trim(), q = qtyRead(i.quantidade), already = onChosenList(n);
    if (n && !already && q.medida && norm(n).indexOf(norm(q.medida)) < 0) n += ' ' + q.medida;
    var home = i.em_casa || homeOf(n) || null;
    return {produto:n, qtd:q.n, ja:already, casa:home, marcado:!already && !home, escola:i.escola === true, alergia:i.alergia || null};
  }).filter(function(i){ return i.produto && !has[norm(i.produto)]; }));
  items = READ;
  if (!items.length){ msg.className = 'hint err'; msg.textContent = 'Não achei itens de compra. Tente outra foto ou cole a mensagem.'; draw(nothing, $('photo-items')); $('photo-add-row').hidden = true; return; }
  msg.className = 'hint ok'; msg.textContent = (items.length > 1 ? 'Achei ' + items.length + ' itens.' : 'Achei 1 item.') + ' Confira, ajuste o nome se precisar e adicione.'
    + (items.some(function(i){ return i.escola && !i.ja; }) ? ' O material de uso coletivo é por conta da escola (Lei 12.886/2013).' : '');
  renderRead();
}
// o item da lista que pode ser este, enquanto a pessoa não disse que são dois
function likeOf(i){ return i.ja || i.dois === norm(i.produto) ? '' : likeOnList(i.produto); }
/* Falta responder a pergunta de algum item marcado? */
export function readAsks(){
  takeEdits(); renderRead();
  return READ.some(function(i){ return i.marcado && likeOf(i); });
}
$('photo-items').addEventListener('change', function(e){ if (e.target.closest('textarea')){ takeEdits(); renderRead(); } });
$('photo-items').addEventListener('click', function(e){
  var b = e.target.closest('[data-same]'); if (!b) return;
  takeEdits();
  var i = READ[[].indexOf.call($('photo-items').children, b.closest('li'))], like = i && likeOf(i); if (!like) return;
  if (b.dataset.same === 'two') i.dois = norm(i.produto);
  else { i.produto = like; i.ja = onChosenList(like); i.marcado = !i.ja; }
  renderRead();
});
function renderRead(){
  draw(chunks(READ.map(function(i){
    return html`<li><input type="checkbox" class="circle" ?disabled=${i.ja} .checked=${live(i.marcado)} aria-label="Adicionar ${i.produto}"><textarea
      class="field grow" rows="1" ?disabled=${i.ja} aria-label="Nome do item" .value=${valorVivo(i.produto)}></textarea>${
      i.ja ? html`<span class="chip">Já na lista</span>` : qtyRow(i.qtd, i.produto)}${
      likeOf(i) ? sameAsk(likeOf(i)) : ''}${
      i.casa && !i.ja ? html`<p class="photo-note">${i.casa.txt + (i.casa.quais ? ' (' + i.casa.quais + ')' : '')}.</p>` : ''}${
      i.escola && !i.ja ? html`<p class="photo-note notice-panel">A escola não pode pedir.</p>` : ''}${
      i.alergia && !i.ja ? html`<p class="photo-note${i.alergia.tipo === 'tem' ? ' notice-panel' : ''}">${i.alergia.txt}</p>` : ''}</li>`;
  })), $('photo-items'));
  $('photo-add-row').hidden = !READ.some(function(i){ return !i.ja; });
}
// trocou a Lista da janela: o que já está numa pode não estar na outra
export function readForList(){
  if (!$('photo-items').children.length) return;
  takeEdits();
  READ.forEach(function(i){ var before = i.ja; i.ja = onChosenList(i.produto); if (i.ja !== before) i.marcado = !i.ja && !i.casa; });
  renderRead();
}
// Uma mensagem comprida ou muitas fotos vão em partes: a cada parte lida, a espera recomeça
export function waitReading(id, n, turn, done, more, photos){
  var over = function(failure){  // failure: por que não deu, ou '' com a leitura pronta
    $('photo-read').disabled = false;
    if (voiceRec === 'lendo'){ setVoiceRec('off'); $('speech-box').hidden = !failure; renderRecording(); }
    if (failure){ $('photo-rest').hidden = !more; $('photo-msg').className = 'hint err'; $('photo-msg').textContent = failure; }
  };
  readingT = setTimeout(function(){
    fetch('api/ler-lista?id=' + encodeURIComponent(id), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      if (turn !== TURN) return;
      var parts = arr(j.partes), now = Number(parts[0]) || 0;
      if (j.status === 'lendo' && (n < 120 || now > (done || 0))){
        if (parts[1] > 1) $('photo-msg').textContent = 'A IA está lendo: parte ' + (now + 1) + ' de ' + parts[1] + '…';
        return waitReading(id, now > (done || 0) ? 0 : n + 1, turn, now, more, photos);
      }
      over(j.status === 'pronto' ? '' : j.erro || 'A leitura demorou demais. Tente de novo.');
      if (j.status === 'pronto'){ showRead(j.itens, more); readRest(j, arr(photos)); }
    }).catch(function(){ if (turn !== TURN) return; if (n < 120) waitReading(id, n + 1, turn, done, more, photos); else over(noHA()); });
  }, 1500);
}
// A IA parou no meio: o que veio fica na tela, e o Ler o resto manda só o que faltou. SENT: as fotos do último pedido, de onde o resto conta
var REST = null, SENT = [];
function readRest(j, photos){
  REST = j.resto || null; SENT = photos;
  $('photo-rest').hidden = !REST;
  if (REST){ $('photo-msg').className = 'hint err'; $('photo-msg').textContent += ' A IA parou no meio. ' + (j.falhou || ''); }
}
$('photo-rest').addEventListener('click', function(){
  if (!REST) return;
  var body = {imagens:SENT.slice(REST.fotos), texto:REST.texto}, msg = $('photo-msg');
  $('photo-rest').hidden = true; msg.className = 'hint'; msg.textContent = 'A IA está lendo o resto…'; travar($('photo-read'));
  sendReading(body, true);
});
$('photo-read').addEventListener('click', function(){ readNow(); });
function readNow(){
  var txt = $('fotoTxt').hidden ? '' : $('fotoTxt').value.trim(), msg = $('photo-msg'), b = $('photo-read');
  if (!photosSel.length && !txt){ msg.className = 'hint err'; msg.textContent = 'Cole o texto da mensagem.'; return; }
  if (!photosSel.length && noAi()){ showSplit(txt); return; }
  msg.className = 'hint'; msg.textContent = photosSel.length ? 'A IA está lendo ' + (photosSel.length > 1 ? 'as fotos…' : 'a foto…') : 'A IA está lendo…'; travar(b);
  if (MODE !== 'addon'){
    readingT = setTimeout(function(){ b.disabled = false; showRead(sampleReading(txt)); if ($('photo-items').children.length) msg.textContent += ' No Home Assistant, a sua IA lê a foto de verdade.'; }, 900);
    return;
  }
  $('photo-rest').hidden = true;
  sendReading({imagens:photosSel, texto:txt});
}
function sendReading(body, more){
  var turn = TURN;
  fetch('api/ler-lista', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)})
    .then(function(r){ return read(r, 'Não consegui enviar. As fotos podem estar grandes demais.'); })
    .then(function(j){ if (turn === TURN) waitReading(j.id, 0, turn, 0, more, body.imagens); })
    .catch(function(e){ if (turn !== TURN) return; $('photo-read').disabled = false; $('photo-rest').hidden = !more; $('photo-msg').className = 'hint err'; $('photo-msg').textContent = errorMsg(e); });
}
