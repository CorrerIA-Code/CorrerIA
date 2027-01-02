/* Ler o código de barras com a câmera, com uma foto ou digitado. */
import { noHA, toast, getJson } from "../api/server.js";
import { arr, brl, $ } from "../core/boot.js";
import { MODE, state } from "../core/state.js";
import { byName } from "../helpers/find-item.js";
import { joinWithAnd } from "../helpers/format.js";
import { byBlocked, listName } from "../helpers/lists.js";
import { addReady } from "../screens/add-item.js";
import { chooseChatFile, putFiles } from "../screens/chat.js";
import { couponPhotos, renderCouponPhotos } from "../screens/coupons.js";
import { goesOnList, isElsewhere, joinsList, renderHist } from "../screens/history.js";
import { addList } from "../screens/item-window.js";
import { closePanels, shrinks } from "../screens/list-photo.js";
import { renderScreenOffers } from "../screens/offers.js";
import { CHAT } from "../screens/speak.js";
import { decodeEAN, validEan } from "../shared/ean-reader.js";
import { ofHome } from "../shared/house.js";
import { refuse } from "../shared/refuse-field.js";

// ===== Código de barras: foto (ou os números) → produto, pelas lojas com busca no site e pelo Open Food Facts =====
export var CODE_ID = {aberto:false, ean:null};
function codeMsg(t, cls){ var m = $('barcode-msg'); m.className = 'hint' + (cls ? ' ' + cls : ''); m.textContent = t; }
export function openCod(yes){
  if (yes) closePanels('cod');
  CODE_ID.aberto = yes; $('barcode-box').hidden = !yes; $('barcode-btn').setAttribute('aria-expanded', String(yes));
}
$('barcode-btn').addEventListener('click', function(){ openCod(!CODE_ID.aberto); });
$('barcode-file').addEventListener('change', function(){
  var f = this.files && this.files[0]; this.value = '';
  var onCard = CAM && CAM.onCard;
  if (CAM) closeCam();
  if (!f) return;
  if (onCard){ readCardPhoto(f).then(onCard); return; }
  readCodePhoto(f);
});
function readCodePhoto(f){
  $('barcode-result').hidden = true; codeMsg('Lendo o código na foto…');
  readPhotoCode(f).then(function(ean){
    if (!ean){ codeMsg('Não consegui ler o código nessa foto. Tente de mais perto, com o código reto e com luz, ou digite os números.', 'err'); return; }
    $('barcode-num').value = ean; findCode(ean);
  });
}
// Tirar foto: a câmera do próprio app, em tela cheia, que lê o código sozinha quando ele entra no quadro (o leitor do navegador, quando existe) ou
// na foto do botão. Sem https (ou sem câmera), explica e oferece escolher a foto.
var CAM = null;  // {stream, timer, ocupado}
var CAM_OPENING = false;  // pedida e ainda sem resposta: outro toque ligaria uma segunda, que ninguém desliga
export function camCan(){ return !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia); }
// o app do Home Assistant no Android: perde as fotos escolhidas com multiple e ignora o capture
export function haAndroid(){ return /Home Assistant\//.test(navigator.userAgent) && /Android/.test(navigator.userAgent); }
/* o leitor do navegador, também com o código novo das embalagens, o QR Code e o quadradinho (DataMatrix) da GS1, que levam o número do
   produto. Um navegador que recusa algum formato fica só com os de barras. Dos códigos na mesma imagem vale o de produto: o QR Code de
   propaganda ao lado não conta. */
function codeReader(){
  if (!('BarcodeDetector' in window)) return null;
  return [window.gs1.FORMATOS, ['ean_13', 'ean_8', 'upc_a']].reduce(function(d, f){ try { return d || new window.BarcodeDetector({formats:f}); } catch { return null; } }, null);
}
function eanOf(rs){ var c = window.gs1.melhor((rs || []).map(function(x){ return x.rawValue; })); return c ? c.ean : null; }
$('barcode-by-photo').addEventListener('click', function(){
  if (!camCan()){
    codeMsg('');
    $('barcode-gal').hidden = false; $('barcode-file').click(); return;
  }
  $('barcode-gal').hidden = true; codeMsg('');
  openCam('codigo');
});
/* O app do Home Assistant no Android ignora o capture e abre a galeria. O Tirar foto da Conversa usa esta mesma câmera do app (modo chat: sem ler o
   código; a foto do botão vai para a conversa). */
/* A da carteirinha (modo cartao) lê também o código que não é de produto, e entrega o que leu a quem a abriu: {numero, qr?}, ou null. */
var CARD_FORMATS = ['code_128', 'ean_13', 'ean_8', 'upc_a', 'itf', 'code_39', 'codabar', 'qr_code'];
function cardReader(){ if (!('BarcodeDetector' in window)) return null; try { return new window.BarcodeDetector({formats:CARD_FORMATS}); } catch { return null; } }
function cardOf(rs){ var r = (rs || []).filter(function(x){ return x.rawValue; })[0]; return r ? r.format === 'qr_code' ? {numero:r.rawValue, qr:true} : {numero:r.rawValue} : null; }
export function readCardPhoto(file){
  var det = cardReader(), plain = function(){ return readPhotoCode(file).then(function(n){ return n ? {numero:n} : null; }); };
  return det && window.createImageBitmap ? createImageBitmap(file).then(function(img){ return det.detect(img); }).then(function(rs){ return cardOf(rs) || plain(); }).catch(plain) : plain();
}
export function openCam(mode, onCard){
  if (CAM || CAM_OPENING) return;
  CAM_OPENING = true;
  var chat = mode === 'chat' || mode === 'cupom';  // A dos cupons fica aberta para a próxima foto, como a da Conversa
  navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}, width:{ideal:1920}, height:{ideal:1080}}, audio:false}).then(function(st){
    CAM_OPENING = false;
    CAM = {stream:st, timer:null, ocupado:false, modo:mode, onCard:onCard};
    var v = $('barcode-video'); v.srcObject = st;
    try { var pr = v.play(); if (pr && pr.catch) pr.catch(function(){}); } catch { /* toca sozinho */ }
    $('barcode-cam-ui').setAttribute('aria-label', chat ? 'Tirar foto' : 'Foto do código de barras');
    $('barcode-cam-ui').classList.toggle('is-free', chat);
    $('barcode-cam-tip').textContent = chat ? 'Enquadre e toque no botão.' : 'Aponte para o código ' + (onCard ? 'do cartão' : codeReader() ? 'da embalagem' : 'de barras') + ', de perto e reto.';
    $('barcode-cam-gal').hidden = chat; $('barcode-cam-ready').hidden = true; CAM.n = 0; CAM.antes = mode === 'cupom' ? couponPhotos.length : CHAT.arqs.length;
    $('barcode-cam-ui').hidden = false; document.body.classList.add('with-cam');
    try { history.pushState(Object.assign({}, history.state || {}, {cam:true}), ''); } catch { /* ok */ }
    var det = chat ? null : onCard ? cardReader() : codeReader();
    if (det) CAM.timer = setInterval(function(){
      if (!CAM || CAM.ocupado || v.readyState < 2) return;
      CAM.ocupado = true;
      det.detect(v).then(function(rs){ if (!CAM) return; CAM.ocupado = false; var card = onCard && cardOf(rs); if (card){ closeCam(); onCard(card); return; } var e = onCard ? null : eanOf(rs); if (e){ closeCam(); $('barcode-num').value = e; findCode(e); } })
        .catch(function(){ if (CAM) CAM.ocupado = false; });
    }, 300);
  }).catch(function(err){
    CAM_OPENING = false;
    // As mesmas duas frases da câmera
    var why = err && (err.name === 'NotAllowedError' || err.name === 'SecurityError')
      ? 'Sem permissão para usar a câmera. ' + ofHome().camera + ', ou escolha uma foto.'
      : 'Não consegui abrir a câmera. Você pode escolher uma foto.';
    if (onCard){ toast(why); return; }
    if (chat){ toast(why); return mode === 'cupom' ? $('coupon-file').click() : chooseChatFile('fotos'); }
    codeMsg(why, 'err');
    $('barcode-gal').hidden = false;
  });
}
// fecha a câmera; pelo Voltar do celular a entrada no histórico já saiu, pelo X sai aqui
function closeCam(viaGoBack){
  var c = CAM; if (!c) return;
  CAM = null;
  clearInterval(c.timer);
  try { c.stream.getTracks().forEach(function(t){ t.stop(); }); } catch { /* ok */ }
  $('barcode-video').srcObject = null; $('barcode-cam-ui').hidden = true; document.body.classList.remove('with-cam');
  if (!viaGoBack){ try { if (history.state && history.state.cam) history.back(); } catch { /* ok */ } }
}
$('barcode-cam-x').addEventListener('click', function(){ closeCam(); });
$('barcode-cam-ready').addEventListener('click', function(){ closeCam(); });
$('barcode-cam-photo').addEventListener('click', function(){
  var v = $('barcode-video'), W = v.videoWidth, H = v.videoHeight;
  if (!W || !H) return;
  var chat = CAM && (CAM.modo === 'chat' || CAM.modo === 'cupom'), coupon = CAM && CAM.modo === 'cupom', onCard = CAM && CAM.onCard;
  var cv = document.createElement('canvas'); cv.width = W; cv.height = H; cv.getContext('2d').drawImage(v, 0, 0, W, H);
  // Na Conversa a câmera fica aberta para a próxima foto; o Pronto fecha
  if (chat){
    CAM.n++;
    var name = 'Foto ' + (CAM.antes + CAM.n) + '.jpg';
    $('barcode-cam-tip').textContent = CAM.n + (CAM.n === 1 ? ' foto' : ' fotos') + '. Tire outra ou toque em Pronto.';
    $('barcode-cam-ready').hidden = false;
  } else closeCam();
  cv.toBlob(function(bl){
    if (!bl) return;
    if (coupon){ shrinks(bl).then(function(u){ couponPhotos.push(u); renderCouponPhotos(); }, function(){}); return; }
    if (chat){ var f; try { f = new File([bl], name, {type:'image/jpeg'}); } catch { f = bl; } putFiles([f]); return; }
    if (onCard){ readCardPhoto(bl).then(onCard); return; }
    readCodePhoto(bl);
  }, 'image/jpeg', 0.92);
});
window.addEventListener('popstate', function(){ if (CAM && !(history.state && history.state.cam)) closeCam(true); });
document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && CAM) closeCam(); });
$('barcode-find').addEventListener('click', function(){ findCode($('barcode-num').value); });
$('barcode-num').addEventListener('keydown', function(e){ if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229){ e.preventDefault(); findCode(this.value); } });
function findCode(txt){
  var c = window.gs1.ler(txt), ean = c ? c.ean : String(txt || '').replace(/\D/g, '');
  if (c) $('barcode-num').value = ean;  // O endereço ou o texto do código novo, escrito por um leitor de mão, vira o número
  if (!validEan(ean)){ codeMsg('Esse número não é um código de barras válido. Confira os dígitos (8 ou 13 números).', 'err'); $('barcode-result').hidden = true; return; }
  var already = state.lista.filter(function(i){ return i.ean === ean; })[0];
  if (already && !isElsewhere(already)){ codeMsg('Já está na lista: "' + already.produto + '".', 'ok'); $('barcode-result').hidden = true; return; }
  CODE_ID.ean = ean;
  if (already){  // em outra lista: o Pôr na lista leva para a escolhida
    codeMsg('Está em ' + joinWithAnd(arr(already.listas).length ? already.listas.map(listName) : ['Nenhuma']) + ': ponha também em ' + listName(addList()) + '.', 'ok');
    $('barcode-name').value = already.produto; $('barcode-result').hidden = false; return;
  }
  if (MODE !== 'addon'){ codeMsg('Código ' + ean + '. No Home Assistant, o EconomIA procura o nome do produto; aqui, escreva o nome.'); $('barcode-name').value = ''; $('barcode-result').hidden = false; return; }
  codeMsg('Procurando o produto ' + ean + '…'); $('barcode-result').hidden = true;
  getJson('api/produto-por-codigo?ean=' + ean).then(function(j){
    if (CODE_ID.ean !== ean) return;
    var before = arr(j.na_lista).length ? ' Esse código já foi achado para "' + j.na_lista[0] + '".' : '';
    if (j.ok){
      codeMsg('Achei ' + (j.fonte === 'Open Food Facts' ? 'no Open Food Facts' : 'no ' + j.fonte + (j.preco ? ', por ' + brl.format(j.preco) : '')) + '. Confira o nome e ponha na lista.' + before, 'ok');
      $('barcode-name').value = j.nome || '';
    } else {
      codeMsg((j.msg || 'Não achei esse código.') + before, j.ean ? '' : 'err');
      $('barcode-name').value = '';
      if (!j.ean){ return; }
    }
    $('barcode-result').hidden = false;
    if (!j.ok) $('barcode-name').focus();
  }).catch(function(){ codeMsg(noHA(true), 'err'); });
}
$('barcode-by').addEventListener('click', function(){
  var name = $('barcode-name').value.trim(), ean = CODE_ID.ean;
  if (name.length < 3){ codeMsg('Escreva o nome do produto.', 'err'); refuse($('barcode-name')); return; }
  var isEqual = byName(state.lista, name);
  var joined = joinsList(name);
  if (isEqual) isEqual.ean = ean;
  else if (goesOnList(name, $('new-aisle').value) === null){ codeMsg(byBlocked(), 'err'); return; }
  else state.lista[state.lista.length - 1].ean = ean;
  // o código só é usado pela busca direta nas lojas (Mais › Configurações › Opções)
  var entered = joined ? '"' + isEqual.produto + '" entrou em ' + listName(addList()) + '.' : isEqual ? 'O código ficou guardado em "' + isEqual.produto + '".' : '"' + name + '" entrou na lista com o código de barras' + (state.opcoes.lojas_diretas ? ': com ele, o mesmo produto é achado nas lojas com busca no site.' : '.');
  addReady(false, entered, function(){  // A janela fecha; o aviso diz tudo
    $('addMsg').className = 'hint ok'; $('addMsg').textContent = entered;
    $('barcode-num').value = ''; $('barcode-result').hidden = true; codeMsg(''); openCod(false); renderHist();
  }); renderScreenOffers();
});
// o código numa foto: o leitor do próprio navegador quando existe (também com o QR Code e o DataMatrix da GS1) e, sem ele, o daqui
function readPhotoCode(file){
  return new Promise(function(ok){
    var url = URL.createObjectURL(file), img = new Image();
    img.onload = function(){
      var end = function(r){ URL.revokeObjectURL(url); ok(r); };
      var det = codeReader();
      if (!det) return end(decodeEAN(img));
      det.detect(img).then(function(rs){ end(eanOf(rs) || decodeEAN(img)); }).catch(function(){ end(decodeEAN(img)); });
    };
    img.onerror = function(){ URL.revokeObjectURL(url); ok(null); };
    img.src = url;
  });
}
