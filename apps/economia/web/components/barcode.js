/* Ler o código de barras com a câmera, com uma foto ou digitado. */
import { noHA, toast } from "../api/server.js";
import { $, arr, brl } from "../core/boot.js";
import { MODE, state } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { addReady } from "../screens/add-item.js";
import { CHAT_MAX_FILE, chooseChatFile, putFiles } from "../screens/chat.js";
import { couponPhotos, renderCouponPhotos } from "../screens/coupons.js";
import { goesOnList, renderHist } from "../screens/history.js";
import { MAX_PHOTO_COUNT, closePanels, shrinks } from "../screens/list-photo.js";
import { byBlocked } from "../screens/lists.js";
import { renderScreenOffers } from "../screens/offers.js";
import { CHAT } from "../screens/speak.js";
import { decodeEAN, validEan } from "../shared/ean-reader.js";
import { ofHome } from "../shared/house.js";
import { refuse } from "../shared/refuse-field.js";

// ===== Código de barras: foto (ou os números) → produto, pelas lojas com busca no site e pelo Open Food Facts =====
export var CODE_ID = {aberto:false, ean:null};
function codeMsg(t, cls){ var m = $('codMsg'); m.className = 'hint' + (cls ? ' ' + cls : ''); m.textContent = t; }
export function openCod(yes){
  if (yes) closePanels('cod');
  CODE_ID.aberto = yes; $('codBox').hidden = !yes; $('codBtn').setAttribute('aria-expanded', String(yes));
}
$('codBtn').addEventListener('click', function(){ openCod(!CODE_ID.aberto); });
$('codArq').addEventListener('change', function(){
  var f = this.files && this.files[0]; this.value = '';
  if (CAM) closeCam();
  if (!f) return;
  readCodePhoto(f);
});
function readCodePhoto(f){
  $('codRes').hidden = true; codeMsg('Lendo o código na foto…');
  readPhotoCode(f).then(function(ean){
    if (!ean){ codeMsg('Não consegui ler o código nessa foto. Tente de mais perto, com o código reto e com luz, ou digite os números.', 'err'); return; }
    $('codNum').value = ean; findCode(ean);
  });
}
// Tirar foto: a câmera do próprio app, em tela cheia, que lê o código sozinha quando ele entra no quadro (o leitor do navegador, quando existe) ou
// na foto do botão. Sem https (ou sem câmera), explica e oferece escolher a foto.
var CAM = null;  // {stream, timer, ocupado}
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
$('codFoto').addEventListener('click', function(){
  if (!camCan()){
    codeMsg('');
    $('codGal').hidden = false; $('codArq').click(); return;
  }
  $('codGal').hidden = true; codeMsg('');
  openCam('codigo');
});
/* O app do Home Assistant no Android ignora o capture e abre a galeria. O Tirar foto da Conversa usa esta mesma câmera do app (modo chat: sem ler o
   código; a foto do botão vai para a conversa). */
export function openCam(mode){
  var chat = mode === 'chat' || mode === 'cupom';  // A dos cupons fica aberta para a próxima foto, como a da Conversa
  navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}, width:{ideal:1920}, height:{ideal:1080}}, audio:false}).then(function(st){
    CAM = {stream:st, timer:null, ocupado:false, modo:mode};
    var v = $('codVideo'); v.srcObject = st;
    try { var pr = v.play(); if (pr && pr.catch) pr.catch(function(){}); } catch { /* toca sozinho */ }
    $('codCamUI').setAttribute('aria-label', chat ? 'Tirar foto' : 'Foto do código de barras');
    $('codCamUI').classList.toggle('livre', chat);
    $('codCamDica').textContent = chat ? 'Enquadre e toque no botão.' : 'Aponte para o código ' + (codeReader() ? 'da embalagem' : 'de barras') + ', de perto e reto.';
    $('codCamGal').hidden = chat; $('codCamPronto').hidden = true; CAM.n = 0; CAM.antes = mode === 'cupom' ? couponPhotos.length : CHAT.arqs.length;
    $('codCamUI').hidden = false; document.body.classList.add('com-cam');
    try { history.pushState(Object.assign({}, history.state || {}, {cam:true}), ''); } catch { /* ok */ }
    var det = chat ? null : codeReader();
    if (det) CAM.timer = setInterval(function(){
      if (!CAM || CAM.ocupado || v.readyState < 2) return;
      CAM.ocupado = true;
      det.detect(v).then(function(rs){ if (!CAM) return; CAM.ocupado = false; var e = eanOf(rs); if (e){ closeCam(); $('codNum').value = e; findCode(e); } })
        .catch(function(){ if (CAM) CAM.ocupado = false; });
    }, 300);
  }).catch(function(err){
    // As mesmas duas frases da câmera
    var why = err && (err.name === 'NotAllowedError' || err.name === 'SecurityError')
      ? 'Sem permissão para usar a câmera. ' + ofHome().camera + ', ou escolha uma foto.'
      : 'Não consegui abrir a câmera. Você pode escolher uma foto.';
    if (chat){ toast(why); return mode === 'cupom' ? $('cupArq').click() : chooseChatFile('fotos'); }
    codeMsg(why, 'err');
    $('codGal').hidden = false;
  });
}
// fecha a câmera; pelo Voltar do celular a entrada no histórico já saiu, pelo X sai aqui
function closeCam(viaGoBack){
  var c = CAM; if (!c) return;
  CAM = null;
  clearInterval(c.timer);
  try { c.stream.getTracks().forEach(function(t){ t.stop(); }); } catch { /* ok */ }
  $('codVideo').srcObject = null; $('codCamUI').hidden = true; document.body.classList.remove('com-cam');
  if (!viaGoBack){ try { if (history.state && history.state.cam) history.back(); } catch { /* ok */ } }
}
$('codCamX').addEventListener('click', function(){ closeCam(); });
$('codCamPronto').addEventListener('click', function(){ closeCam(); });
$('codCamFoto').addEventListener('click', function(){
  var v = $('codVideo'), W = v.videoWidth, H = v.videoHeight;
  if (!W || !H) return;
  var chat = CAM && (CAM.modo === 'chat' || CAM.modo === 'cupom'), coupon = CAM && CAM.modo === 'cupom';
  var cv = document.createElement('canvas'); cv.width = W; cv.height = H; cv.getContext('2d').drawImage(v, 0, 0, W, H);
  // Na Conversa a câmera fica aberta para a próxima foto; o Pronto fecha (ou a sexta)
  if (chat){
    CAM.n++;
    var name = 'Foto ' + (CAM.antes + CAM.n) + '.jpg';
    $('codCamDica').textContent = CAM.n + (CAM.n === 1 ? ' foto' : ' fotos') + '. Tire outra ou toque em Pronto.';
    $('codCamPronto').hidden = false;
    if (CAM.antes + CAM.n >= (coupon ? MAX_PHOTO_COUNT : CHAT_MAX_FILE)) closeCam();  // a sexta: a foto ainda está sendo lida, e a conta não espera
  } else closeCam();
  cv.toBlob(function(bl){
    if (!bl) return;
    if (coupon){ shrinks(bl).then(function(u){ if (couponPhotos.length < MAX_PHOTO_COUNT){ couponPhotos.push(u); renderCouponPhotos(); } }, function(){}); return; }
    if (chat){ var f; try { f = new File([bl], name, {type:'image/jpeg'}); } catch { f = bl; } putFiles([f]); return; }
    readCodePhoto(bl);
  }, 'image/jpeg', 0.92);
});
window.addEventListener('popstate', function(){ if (CAM && !(history.state && history.state.cam)) closeCam(true); });
document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && CAM) closeCam(); });
$('codProcura').addEventListener('click', function(){ findCode($('codNum').value); });
$('codNum').addEventListener('keydown', function(e){ if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229){ e.preventDefault(); findCode(this.value); } });
function findCode(txt){
  var c = window.gs1.ler(txt), ean = c ? c.ean : String(txt || '').replace(/\D/g, '');
  if (c) $('codNum').value = ean;  // O endereço ou o texto do código novo, escrito por um leitor de mão, vira o número
  if (!validEan(ean)){ codeMsg('Esse número não é um código de barras válido. Confira os dígitos (8 ou 13 números).', 'err'); $('codRes').hidden = true; return; }
  var already = state.lista.filter(function(i){ return i.ean === ean; })[0];
  if (already){ codeMsg('Já está na lista: "' + already.produto + '".', 'ok'); $('codRes').hidden = true; return; }
  CODE_ID.ean = ean;
  if (MODE !== 'addon'){ codeMsg('Código ' + ean + '. No Home Assistant, o EconomIA procura o nome do produto; aqui, escreva o nome.'); $('codNome').value = ''; $('codRes').hidden = false; return; }
  codeMsg('Procurando o produto ' + ean + '…'); $('codRes').hidden = true;
  fetch('api/produto-por-codigo?ean=' + ean, {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    if (CODE_ID.ean !== ean) return;
    var before = arr(j.na_lista).length ? ' Esse código já foi achado para "' + j.na_lista[0] + '".' : '';
    if (j.ok){
      codeMsg('Achei ' + (j.fonte === 'Open Food Facts' ? 'no Open Food Facts' : 'no ' + j.fonte + (j.preco ? ', por ' + brl.format(j.preco) : '')) + '. Confira o nome e ponha na lista.' + before, 'ok');
      $('codNome').value = j.nome || '';
    } else {
      codeMsg((j.msg || 'Não achei esse código.') + before, j.ean ? '' : 'err');
      $('codNome').value = '';
      if (!j.ean){ return; }
    }
    $('codRes').hidden = false;
    if (!j.ok) $('codNome').focus();
  }).catch(function(){ codeMsg(noHA(true), 'err'); });
}
$('codPor').addEventListener('click', function(){
  var name = $('codNome').value.trim(), ean = CODE_ID.ean;
  if (name.length < 3){ codeMsg('Escreva o nome do produto.', 'err'); refuse($('codNome')); return; }
  var isEqual = state.lista.filter(function(i){ return norm(i.produto) === norm(name); })[0];
  if (isEqual) isEqual.ean = ean;
  else if (goesOnList(name, $('novoSetor').value) === null){ codeMsg(byBlocked(), 'err'); return; }
  else state.lista[state.lista.length - 1].ean = ean;
  // o código só é usado pela busca direta nas lojas (Mais › Configurações › Opções)
  var entered = isEqual ? 'O código ficou guardado em "' + isEqual.produto + '".' : '"' + name + '" entrou na lista com o código de barras' + (state.opcoes.lojas_diretas ? ': com ele, o mesmo produto é achado nas lojas com busca no site.' : '.');
  addReady(false, entered, function(){  // A janela fecha; o aviso diz tudo
    $('addMsg').className = 'hint ok'; $('addMsg').textContent = entered;
    $('codNum').value = ''; $('codRes').hidden = true; codeMsg(''); openCod(false); renderHist();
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
