/* Ler o código de barras com a câmera, com uma foto ou digitado. */
import { semHA, toast } from "../api/server.js";
import { $, arr, brl } from "../core/boot.js";
import { MODO, estado } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { addPronto } from "../screens/add-item.js";
import { CHAT_MAX_ARQ, escolheArqChat, poeArqs } from "../screens/chat.js";
import { cupFotos, pintaCupFotos } from "../screens/coupons.js";
import { entraNaLista, pintaHist } from "../screens/history.js";
import { MAX_FOTOS, fechaPaineis, reduz } from "../screens/list-photo.js";
import { porBloqueado } from "../screens/lists.js";
import { pintaOfertasTela } from "../screens/offers.js";
import { CHAT } from "../screens/speak.js";
import { decodificaEAN, eanValido } from "../shared/ean-reader.js";
import { daCasa } from "../shared/house.js";
import { recusar } from "../shared/refuse-field.js";

// ===== Código de barras: foto (ou os números) → produto, pelas lojas com busca no site e pelo Open Food Facts =====
export var COD = {aberto:false, ean:null};
function codMsg(t, cls){ var m = $('codMsg'); m.className = 'hint' + (cls ? ' ' + cls : ''); m.textContent = t; }
export function abreCod(sim){
  if (sim) fechaPaineis('cod');
  COD.aberto = sim; $('codBox').hidden = !sim; $('codBtn').setAttribute('aria-expanded', String(sim));
}
$('codBtn').addEventListener('click', function(){ abreCod(!COD.aberto); });
$('codArq').addEventListener('change', function(){
  var f = this.files && this.files[0]; this.value = '';
  if (CAM) fechaCam();
  if (!f) return;
  leFotoCodigo(f);
});
function leFotoCodigo(f){
  $('codRes').hidden = true; codMsg('Lendo o código na foto…');
  lerCodigoFoto(f).then(function(ean){
    if (!ean){ codMsg('Não consegui ler o código nessa foto. Tente de mais perto, com o código reto e com luz, ou digite os números.', 'err'); return; }
    $('codNum').value = ean; procuraCodigo(ean);
  });
}
// Tirar foto: a câmera do próprio app, em tela cheia, que lê o código sozinha quando ele entra no quadro (o leitor do navegador, quando existe) ou
// na foto do botão. Sem https (ou sem câmera), explica e oferece escolher a foto.
var CAM = null;  // {stream, timer, ocupado}
export function camPode(){ return !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia); }
// o app do Home Assistant no Android: perde as fotos escolhidas com multiple e ignora o capture
export function haAndroid(){ return /Home Assistant\//.test(navigator.userAgent) && /Android/.test(navigator.userAgent); }
/* 1.153.0 (o gs1.js, igual no InventarIA): o leitor do navegador, também com o código novo das embalagens, o QR Code e o
   quadradinho (DataMatrix) da GS1, que levam o número do produto. Um navegador que recusa algum formato fica só com os de barras.
   Dos códigos na mesma imagem vale o de produto: o QR Code de propaganda ao lado não conta. */
function leitorDeCodigos(){
  if (!('BarcodeDetector' in window)) return null;
  return [window.gs1.FORMATOS, ['ean_13', 'ean_8', 'upc_a']].reduce(function(d, f){ try { return d || new window.BarcodeDetector({formats:f}); } catch { return null; } }, null);
}
function eanDe(rs){ var c = window.gs1.melhor((rs || []).map(function(x){ return x.rawValue; })); return c ? c.ean : null; }
$('codFoto').addEventListener('click', function(){
  if (!camPode()){
    codMsg('');
    $('codGal').hidden = false; $('codArq').click(); return;
  }
  $('codGal').hidden = true; codMsg('');
  abreCam('codigo');
});
/* O app do Home Assistant no Android ignora o capture e abre a galeria. O Tirar foto da Conversa usa esta mesma câmera do app (modo chat: sem ler o
   código; a foto do botão vai para a conversa). */
export function abreCam(modo){
  var chat = modo === 'chat' || modo === 'cupom';  // A dos cupons fica aberta para a próxima foto, como a da Conversa
  navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}, width:{ideal:1920}, height:{ideal:1080}}, audio:false}).then(function(st){
    CAM = {stream:st, timer:null, ocupado:false, modo:modo};
    var v = $('codVideo'); v.srcObject = st;
    try { var pr = v.play(); if (pr && pr.catch) pr.catch(function(){}); } catch { /* toca sozinho */ }
    $('codCamUI').setAttribute('aria-label', chat ? 'Tirar foto' : 'Foto do código de barras');
    $('codCamUI').classList.toggle('livre', chat);
    $('codCamDica').textContent = chat ? 'Enquadre e toque no botão.' : 'Aponte para o código ' + (leitorDeCodigos() ? 'da embalagem' : 'de barras') + ', de perto e reto.';
    $('codCamGal').hidden = chat; $('codCamPronto').hidden = true; CAM.n = 0; CAM.antes = modo === 'cupom' ? cupFotos.length : CHAT.arqs.length;
    $('codCamUI').hidden = false; document.body.classList.add('com-cam');
    try { history.pushState(Object.assign({}, history.state || {}, {cam:true}), ''); } catch { /* ok */ }
    var det = chat ? null : leitorDeCodigos();
    if (det) CAM.timer = setInterval(function(){
      if (!CAM || CAM.ocupado || v.readyState < 2) return;
      CAM.ocupado = true;
      det.detect(v).then(function(rs){ if (!CAM) return; CAM.ocupado = false; var e = eanDe(rs); if (e){ fechaCam(); $('codNum').value = e; procuraCodigo(e); } })
        .catch(function(){ if (CAM) CAM.ocupado = false; });
    }, 300);
  }).catch(function(err){
    // As mesmas duas frases da câmera
    var porque = err && (err.name === 'NotAllowedError' || err.name === 'SecurityError')
      ? 'Sem permissão para usar a câmera. ' + daCasa().camera + ', ou escolha uma foto.'
      : 'Não consegui abrir a câmera. Você pode escolher uma foto.';
    if (chat){ toast(porque); return modo === 'cupom' ? $('cupArq').click() : escolheArqChat('fotos'); }
    codMsg(porque, 'err');
    $('codGal').hidden = false;
  });
}
// fecha a câmera; pelo Voltar do celular a entrada no histórico já saiu, pelo X sai aqui
function fechaCam(peloVoltar){
  var c = CAM; if (!c) return;
  CAM = null;
  clearInterval(c.timer);
  try { c.stream.getTracks().forEach(function(t){ t.stop(); }); } catch { /* ok */ }
  $('codVideo').srcObject = null; $('codCamUI').hidden = true; document.body.classList.remove('com-cam');
  if (!peloVoltar){ try { if (history.state && history.state.cam) history.back(); } catch { /* ok */ } }
}
$('codCamX').addEventListener('click', function(){ fechaCam(); });
$('codCamPronto').addEventListener('click', function(){ fechaCam(); });
$('codCamFoto').addEventListener('click', function(){
  var v = $('codVideo'), W = v.videoWidth, H = v.videoHeight;
  if (!W || !H) return;
  var chat = CAM && (CAM.modo === 'chat' || CAM.modo === 'cupom'), cupom = CAM && CAM.modo === 'cupom';
  var cv = document.createElement('canvas'); cv.width = W; cv.height = H; cv.getContext('2d').drawImage(v, 0, 0, W, H);
  // Na Conversa a câmera fica aberta para a próxima foto; o Pronto fecha (ou a sexta)
  if (chat){
    CAM.n++;
    var nome = 'Foto ' + (CAM.antes + CAM.n) + '.jpg';
    $('codCamDica').textContent = CAM.n + (CAM.n === 1 ? ' foto' : ' fotos') + '. Tire outra ou toque em Pronto.';
    $('codCamPronto').hidden = false;
    if (CAM.antes + CAM.n >= (cupom ? MAX_FOTOS : CHAT_MAX_ARQ)) fechaCam();  // a sexta: a foto ainda está sendo lida, e a conta não espera
  } else fechaCam();
  cv.toBlob(function(bl){
    if (!bl) return;
    if (cupom){ reduz(bl).then(function(u){ if (cupFotos.length < MAX_FOTOS){ cupFotos.push(u); pintaCupFotos(); } }, function(){}); return; }
    if (chat){ var f; try { f = new File([bl], nome, {type:'image/jpeg'}); } catch { f = bl; } poeArqs([f]); return; }
    leFotoCodigo(bl);
  }, 'image/jpeg', 0.92);
});
window.addEventListener('popstate', function(){ if (CAM && !(history.state && history.state.cam)) fechaCam(true); });
document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && CAM) fechaCam(); });
$('codProcura').addEventListener('click', function(){ procuraCodigo($('codNum').value); });
$('codNum').addEventListener('keydown', function(e){ if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229){ e.preventDefault(); procuraCodigo(this.value); } });
function procuraCodigo(txt){
  var c = window.gs1.ler(txt), ean = c ? c.ean : String(txt || '').replace(/\D/g, '');
  if (c) $('codNum').value = ean;  // O endereço ou o texto do código novo, escrito por um leitor de mão, vira o número
  if (!eanValido(ean)){ codMsg('Esse número não é um código de barras válido. Confira os dígitos (8 ou 13 números).', 'err'); $('codRes').hidden = true; return; }
  var ja = estado.lista.filter(function(i){ return i.ean === ean; })[0];
  if (ja){ codMsg('Já está na lista: "' + ja.produto + '".', 'ok'); $('codRes').hidden = true; return; }
  COD.ean = ean;
  if (MODO !== 'addon'){ codMsg('Código ' + ean + '. No Home Assistant, o EconomIA procura o nome do produto; aqui, escreva o nome.'); $('codNome').value = ''; $('codRes').hidden = false; return; }
  codMsg('Procurando o produto ' + ean + '…'); $('codRes').hidden = true;
  fetch('api/produto-por-codigo?ean=' + ean, {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    if (COD.ean !== ean) return;
    var antes = arr(j.na_lista).length ? ' Esse código já foi achado para "' + j.na_lista[0] + '".' : '';
    if (j.ok){
      codMsg('Achei ' + (j.fonte === 'Open Food Facts' ? 'no Open Food Facts' : 'no ' + j.fonte + (j.preco ? ', por ' + brl.format(j.preco) : '')) + '. Confira o nome e ponha na lista.' + antes, 'ok');
      $('codNome').value = j.nome || '';
    } else {
      codMsg((j.msg || 'Não achei esse código.') + antes, j.ean ? '' : 'err');
      $('codNome').value = '';
      if (!j.ean){ return; }
    }
    $('codRes').hidden = false;
    if (!j.ok) $('codNome').focus();
  }).catch(function(){ codMsg(semHA(true), 'err'); });
}
$('codPor').addEventListener('click', function(){
  var nome = $('codNome').value.trim(), ean = COD.ean;
  if (nome.length < 3){ codMsg('Escreva o nome do produto.', 'err'); recusar($('codNome')); return; }
  var igual = estado.lista.filter(function(i){ return norm(i.produto) === norm(nome); })[0];
  if (igual) igual.ean = ean;
  else if (entraNaLista(nome, $('novoSetor').value) === null){ codMsg(porBloqueado(), 'err'); return; }
  else estado.lista[estado.lista.length - 1].ean = ean;
  // o código só é usado pela busca direta nas lojas (Mais › Configurações › Opções)
  var entrou = igual ? 'O código ficou guardado em "' + igual.produto + '".' : '"' + nome + '" entrou na lista com o código de barras' + (estado.opcoes.lojas_diretas ? ': com ele, o mesmo produto é achado nas lojas com busca no site.' : '.');
  addPronto(false, entrou, function(){  // A janela fecha; o aviso diz tudo
    $('addMsg').className = 'hint ok'; $('addMsg').textContent = entrou;
    $('codNum').value = ''; $('codRes').hidden = true; codMsg(''); abreCod(false); pintaHist();
  }); pintaOfertasTela();
});
// o código numa foto: o leitor do próprio navegador quando existe (também com o QR Code e o DataMatrix da GS1) e, sem ele, o daqui
function lerCodigoFoto(arq){
  return new Promise(function(ok){
    var url = URL.createObjectURL(arq), img = new Image();
    img.onload = function(){
      var fim = function(r){ URL.revokeObjectURL(url); ok(r); };
      var det = leitorDeCodigos();
      if (!det) return fim(decodificaEAN(img));
      det.detect(img).then(function(rs){ fim(eanDe(rs) || decodificaEAN(img)); }).catch(function(){ fim(decodificaEAN(img)); });
    };
    img.onerror = function(){ URL.revokeObjectURL(url); ok(null); };
    img.src = url;
  });
}
