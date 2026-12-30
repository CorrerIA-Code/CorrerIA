/* Ler a lista de uma foto ou de um texto. */
import { erroMsg, lida, toast } from "../api/server.js";
import { COD, abreCod } from "../components/barcode.js";
import { setVozRec, vozRec } from "../components/voice.js";
import { $, arr } from "../core/boot.js";
import { MODO, estado } from "../core/state.js";
import { norm } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { desenhar, desenhoSvg, html, live, nothing, pedacos, travar, valorVivo } from "../shared/lit.js";
import { HIST_ABERTO, pintaHist, setHIST_ABERTO } from "./history.js";
import { casaDe } from "./settings-extras.js";
import { VOZ_CASA, pararFala, pintaGrav } from "./speak.js";

// ===== Ler itens de fotos ou de uma mensagem colada =====
// Escolher fotos abre o seletor do celular e a IA já começa a ler; Colar mensagem abre o campo de texto
// Escolher fotos junta quantas fotos quiser (até 8); a IA só lê ao tocar em Digitalizar com IA
export var fotosSel = [], leituraT = null, MAX_FOTOS = 8;
export function setLeituraT(v) { return (leituraT = v); }
export var ICO_MAIS = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.PLUS)}</svg>`;
/* O Colar mensagem, o Histórico e o Código de barras abrem e fecham no mesmo toque, com o quadrinho marcado enquanto aberto (aria-expanded); abrir
   um fecha os outros (e a caixa das fotos). O Voltar do celular fecha só a caixa aberta (o popstate da janela). O Escolher fotos e o Falar saem da
   janela (a câmera, os arquivos, a janela Falar) e ficam como eram. E a caixa não tem mais o Fechar: o Novo item abre sempre com tudo fechado
   (fechaPaineis em abreItemJn), menos na volta do Falar, com o que foi dito para conferir. */
export function painelAberto(){ return !$('fotoBox').hidden ? ($('fotoTxt').hidden ? 'fotos' : 'texto') : HIST_ABERTO ? 'hist' : COD.aberto ? 'cod' : ''; }
export function fechaPaineis(menos){
  if (menos !== 'foto' && !$('fotoBox').hidden && !VOZ_CASA) abreFoto(false);
  if (menos !== 'hist' && HIST_ABERTO){ setHIST_ABERTO(false); pintaHist(); }
  if (menos !== 'cod' && COD.aberto) abreCod(false);
}
export function abreFoto(modo){
  clearTimeout(leituraT);
  $('textoBtn').setAttribute('aria-expanded', String(modo === 'texto'));
  if (modo) fechaPaineis('foto');
  if (modo !== 'voz') pararFala();
  desenhar(nothing, $('fotoItens')); $('fotoAddRow').hidden = true; $('fotoMsg').textContent = ''; $('fotoLer').disabled = false;
  $('vozBox').hidden = modo !== 'voz'; $('vozOuvido').hidden = true;
  if (!modo){ fotosSel = []; desenhar(nothing, $('fotoPrev')); $('fotoTxt').value = ''; $('fotoBox').hidden = true; return; }
  var texto = modo === 'texto';
  if (texto || modo === 'voz') fotosSel = [];
  $('fotoBox').hidden = false; $('fotoTxt').hidden = !texto; $('fotoLer').hidden = modo === 'voz';
  if (modo === 'voz'){ desenhar(nothing, $('fotoPrev')); $('fotoPrev').hidden = true; setVozRec('off'); pintaGrav(); return; }
  pintaFotos();
  if (texto) $('fotoTxt').focus();
}
function pintaFotos(){
  var n = fotosSel.length, el = $('fotoPrev');
  el.hidden = !n;
  desenhar(pedacos([fotosSel.map(function(u, i){ return html`<div class="foto-th"><img src="${u}" alt="Foto ${i + 1}" width="96" height="96" decoding="async"><button type="button" class="foto-rm" data-i="${i}" aria-label="Tirar a foto ${i + 1}">×</button></div>`; }), n && n < MAX_FOTOS ? html`<label class="foto-add" for="fotoArq">${ICO_MAIS}Mais fotos</label>` : '']), el);
  if (!$('fotoTxt').hidden) return;
  $('fotoLer').disabled = !n;
  var msg = $('fotoMsg'); msg.className = 'hint';
  msg.textContent = n >= MAX_FOTOS ? ('Limite de ' + MAX_FOTOS + ' fotos atingido.') : '';
}
$('fotoPrev').addEventListener('click', function(e){
  var b = e.target.closest('.foto-rm'); if (!b) return;
  fotosSel.splice(Number(b.dataset.i), 1);
  if (!fotosSel.length){ abreFoto(false); return; }  // Sem o Fechar, a caixa sai com a última foto
  desenhar(nothing, $('fotoItens')); $('fotoAddRow').hidden = true;
  pintaFotos();
});
$('textoBtn').addEventListener('click', function(){ abreFoto(painelAberto() === 'texto' ? false : 'texto'); });
export function reduz(f, lado, q){  // Lado e q, para a foto de um item
  return new Promise(function(ok, falha){
    var url = URL.createObjectURL(f), img = new Image();
    img.onload = function(){
      var k = Math.min(1, (lado || 1600) / Math.max(img.naturalWidth, img.naturalHeight)), c = document.createElement('canvas');
      c.width = Math.max(1, Math.round(img.naturalWidth * k)); c.height = Math.max(1, Math.round(img.naturalHeight * k));
      var g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url); ok(c.toDataURL('image/jpeg', q || 0.82));
    };
    img.onerror = function(){ URL.revokeObjectURL(url); falha(); };
    img.src = url;
  });
}
$('fotoArq').addEventListener('change', function(){
  var inp = this, msg = $('fotoMsg');
  if ($('fotoBox').hidden || !$('fotoTxt').hidden) fotosSel = [];
  var todos = [].slice.call(inp.files || []), arqs = todos.slice(0, MAX_FOTOS - fotosSel.length);
  if (todos.length > arqs.length) toast('Até ' + MAX_FOTOS + ' fotos por leitura');
  if (!arqs.length){ inp.value = ''; return; }
  Promise.all(arqs.map(reduz)).then(function(urls){
    fotosSel = fotosSel.concat(urls); inp.value = ''; $('fotoTxt').value = '';
    abreFoto('fotos');
  }, function(){ abreFoto('fotos'); msg.className = 'hint err'; msg.textContent = 'Não consegui abrir essa foto. Use JPG ou PNG.'; inp.value = ''; });
});
// no exemplo não há IA: o texto é separado aqui mesmo e a foto mostra itens de demonstração
export function exemploLeitura(txt){
  if (!txt) return [{produto:'Desinfetante lavanda', quantidade:'1'}, {produto:'Detergente 500 ml', quantidade:'3'}, {produto:'Pão de forma'}, {produto:'Leite UHT integral · 1 L', quantidade:'6'}];
  var CUMPRIMENTO = /^(amor|vida|oi|ol[aá]|bom dia|boa tarde|boa noite|m[aã]e|pai|querid[ao]|por favor|obrigad[ao])$/i;
  return txt.split(/\n|,|;|\s+e\s+/i).filter(function(t){ t = t.trim(); return t && !/:$/.test(t) && !CUMPRIMENTO.test(t); }).map(function(t){
    var limpo = t.replace(/^[\s\-•*]+/, '').replace(/^e\s+/i, '').replace(/^(compra|comprar|traz|trazer|pega|pegar|precisa de|preciso de)\s+/i, '');
    var m = limpo.match(/^(\d+\s*(?:x|un\.?|unidades?|pacotes?|caixas?)?\s*(?:de\s+)?)?(.*)$/i);
    var nome = (m[2] || '').trim();
    return {produto:nome.charAt(0).toUpperCase() + nome.slice(1), quantidade:m[1] ? m[1].replace(/\s*de\s*$/i, '').trim() : ''};
  }).filter(function(i){ return i.produto.length > 1; }).slice(0, 15);
}
/* A quantidade lida («3», «2 pacotes») vem no − e +, e é ela que vai para a lista. A medida («2 kg», «meio quilo») não é quantidade: vai para o
   nome, onde a busca a lê */
function qtdLida(t){
  t = String(t == null ? '' : t).trim();
  var m = t.match(/^(\d+)(?![\d.,/])\s*(.*)$/);
  if (m && !/^(kg|quilo|kilo|g|gr|grama|mg|ml|l|lt|litro|cm|m|metro)s?\b/i.test(m[2])) return {n:Math.max(1, Math.min(99, Number(m[1]))), medida:''};
  return {n:1, medida:/\d|^mei[oa]\b/i.test(t) ? t : ''};
}
function qtdLinha(n, nome){
  return html`<span class="qtd" role="group" aria-label="Quantidade de ${nome}"><button type="button" class="ghost qtd-b" data-fq="-1" aria-label="Menos" ?disabled=${live(n <= 1)}>−</button><b
    class="num" aria-live="polite" .textContent=${live(String(n))}></b><button type="button" class="ghost qtd-b" data-fq="1" aria-label="Mais" ?disabled=${live(n >= 99)}>+</button></span>`;
}
$('fotoItens').addEventListener('click', function(e){
  var b = e.target.closest('[data-fq]'); if (!b) return;
  var g = b.parentNode, n = Math.max(1, Math.min(99, Number(g.querySelector('b').textContent) + Number(b.dataset.fq)));
  g.querySelector('b').textContent = n; g.firstElementChild.disabled = n <= 1; g.lastElementChild.disabled = n >= 99;
});
export function mostraLidos(itens){
  var msg = $('fotoMsg');
  itens = arr(itens).map(function(i){
    var n = String(i.produto || '').trim(), q = qtdLida(i.quantidade), ja = estado.lista.some(function(x){ return norm(x.produto) === norm(n); });
    if (n && !ja && q.medida && norm(n).indexOf(norm(q.medida)) < 0) n += ' ' + q.medida;
    return {produto:n, qtd:q.n, ja:ja, casa:!ja && (i.em_casa || casaDe(n)) || null, escola:!ja && i.escola === true, alergia:!ja && i.alergia || null};
  })
    .filter(function(i){ return i.produto; });
  if (!itens.length){ msg.className = 'hint err'; msg.textContent = 'Não achei itens de compra. Tente outra foto ou cole a mensagem.'; desenhar(nothing, $('fotoItens')); $('fotoAddRow').hidden = true; return; }
  msg.className = 'hint ok'; msg.textContent = (itens.length > 1 ? 'Achei ' + itens.length + ' itens.' : 'Achei 1 item.') + ' Confira, ajuste o nome se precisar e adicione.'
    + (itens.some(function(i){ return i.escola; }) ? ' O material de uso coletivo é por conta da escola (Lei 12.886/2013).' : '');
  desenhar(pedacos(itens.map(function(i){
    return html`<li><input type="checkbox" class="circle" ?disabled=${i.ja} .checked=${live(!!(i.ja ? false : !i.casa))} aria-label="Adicionar ${i.produto}"><textarea
      class="field grow" rows="1" ?disabled=${i.ja} aria-label="Nome do item" .value=${valorVivo(i.produto)}></textarea>${
      i.ja ? html`<span class="chip">Já na lista</span>` : qtdLinha(i.qtd, i.produto)}${
      i.casa ? html`<p class="foto-nota">${i.casa.txt + (i.casa.quais ? ' (' + i.casa.quais + ')' : '')}.</p>` : ''}${
      i.escola ? html`<p class="foto-nota av">A escola não pode pedir.</p>` : ''}${
      i.alergia ? html`<p class="foto-nota${i.alergia.tipo === 'tem' ? ' av' : ''}">${i.alergia.txt}</p>` : ''}</li>`;
  })), $('fotoItens'));
  $('fotoAddRow').hidden = !itens.some(function(i){ return !i.ja; });
}
export function esperaLeitura(id, n){
  leituraT = setTimeout(function(){
    fetch('api/ler-lista?id=' + encodeURIComponent(id), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      if (j.status === 'lendo' && n < 120) return esperaLeitura(id, n + 1);
      $('fotoLer').disabled = false;
      if (vozRec === 'lendo'){ setVozRec('off'); $('vozBox').hidden = j.status === 'pronto'; pintaGrav(); }
      if (j.status === 'pronto') mostraLidos(j.itens);
      else { $('fotoMsg').className = 'hint err'; $('fotoMsg').textContent = j.erro || 'A leitura demorou demais. Tente de novo.'; }
    }).catch(function(){ if (n < 120) esperaLeitura(id, n + 1); else $('fotoLer').disabled = false; });
  }, 1500);
}
$('fotoLer').addEventListener('click', function(){ lerAgora(); });
function lerAgora(){
  var txt = $('fotoTxt').hidden ? '' : $('fotoTxt').value.trim(), msg = $('fotoMsg'), b = $('fotoLer');
  if (!fotosSel.length && !txt){ msg.className = 'hint err'; msg.textContent = 'Cole o texto da mensagem.'; return; }
  msg.className = 'hint'; msg.textContent = fotosSel.length ? 'A IA está lendo ' + (fotosSel.length > 1 ? 'as fotos…' : 'a foto…') : 'A IA está lendo…'; travar(b);
  if (MODO !== 'addon'){
    leituraT = setTimeout(function(){ b.disabled = false; mostraLidos(exemploLeitura(txt)); if ($('fotoItens').children.length) msg.textContent += ' No Home Assistant, a IA do seu HA lê a foto de verdade.'; }, 900);
    return;
  }
  fetch('api/ler-lista', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({imagens:fotosSel, texto:txt})})
    .then(function(r){ return lida(r, 'Não consegui enviar. As fotos podem estar grandes demais.'); })
    .then(function(j){ esperaLeitura(j.id, 0); })
    .catch(function(e){ b.disabled = false; msg.className = 'hint err'; msg.textContent = erroMsg(e); });
}
