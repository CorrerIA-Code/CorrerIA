/* Os cupons. */
import { erroMsg, lida, semHA, toast } from "../api/server.js";
import { abreCam, camPode } from "../components/barcode.js";
import { aoAbrir, bIc } from "../components/title-icons.js";
import { $, arr, esc } from "../core/boot.js";
import { acompanha, salvar } from "../core/save.js";
import { CAT, G, MODO, estado, fonteLink } from "../core/state.js";
import { corta, dataBR, diasAte, hojeSP, norm, soma, validade } from "../helpers/format.js";
import { pintaHero } from "./home.js";
import { ICO_MAIS, MAX_FOTOS, reduz } from "./list-photo.js";
import { setSELL_DESFAZ, toastDesfazer } from "./list.js";
import { IC_L, juntaE } from "./lists.js";
import { NADA_ACHADO, OF_BUSCA, VENCIDOS_ABERTO, achaCupom, pintaOfertasTela, setVENCIDOS_ABERTO } from "./offers.js";
import { iaOn } from "./settings-options.js";

export function meusCupons(cat){
  return estado.cupons_meus.filter(function(k){ return G[k.rede] && (!cat || G[k.rede].cat === cat) && (!k.valido_ate || diasAte(k.valido_ate) >= 0); })
    .map(function(k){ return {rede:k.rede, codigo:k.codigo || null, beneficio:k.beneficio, condicao:k.condicao || (k.produto ? 'Em ' + k.produto : 'Da sua conta no app'), valido_ate:k.valido_ate || null, status:'confirmado', meu:true}; });
}
export function pintaCupons(){
  var todos = meusCupons(CAT.id).concat(arr(CAT.cupons).filter(function(c){ return acompanha(c.rede); })).filter(achaCupom);
  // os vencidos no fim, em Vencidos (N), recolhidos até um toque
  var vencido = function(c){ return !!c.valido_ate && diasAte(c.valido_ate) < 0; };
  var lista = todos.filter(function(c){ return !vencido(c) && c.status !== 'login'; }), venc = todos.filter(vencido);
  // Os cupons que só estão no app da loja num cartão só, com o nome delas e o botão que leva à leitura do print
  var noApp = iaOn() ? todos.filter(function(c){ return c.status === 'login'; }).map(function(c){ return G[c.rede].nome; }).filter(function(n, i, a){ return a.indexOf(n) === i; }) : [];
  var cartaoApp = noApp.length ? '<article class="ticket login"><div class="t-main"><p class="t-rede">No app da loja</p><p class="t-ben">' + esc(juntaE(noApp)) + '</p></div>'
    + '<div class="stub" data-resultado><button type="button" class="ghost big ic-btn" data-ir="cupons">' + bIc('image') + 'Mandar print</button></div></article>' : '';
  var tiquete = function(c, i){
    var v = validade(c);
    var stub = c.codigo
      ? '<code class="code" id="code-' + i + '">' + esc(c.codigo) + '</code><button type="button" class="copy" data-code="' + esc(c.codigo) + '" data-target="code-' + i + '"><svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a1 1 0 0 1 1-1h10"/></svg>Copiar</button>'
      : '<span class="lock">' + (c.meu ? 'Já está no app da loja' : 'Sem código próprio') + '</span>';
    return '<article class="ticket ' + esc(c.status) + '">'
      + '<div class="t-main"><p class="t-rede">' + esc(G[c.rede].nome) + (c.meu ? ' <span class="chip selo">Seu cupom</span>' : '') + '</p><p class="t-ben num">' + esc(c.beneficio) + '</p><p class="t-cond num">' + esc(c.condicao) + (fonteLink(c.fonte) ? ' · ' + fonteLink(c.fonte) : '') + '</p></div>'
      + '<div class="stub" data-resultado>' + stub + '<span class="chip ' + v.k + '">' + esc(v.t) + '</span></div></article>';
  };
  $('ticketsInat').innerHTML = venc.length ? '<details class="inativas" data-inat="cupons"' + (VENCIDOS_ABERTO ? ' open' : '') + '><summary>Vencidos (' + venc.length + ')</summary><div class="tickets">'
    + venc.map(function(c, i){ return tiquete(c, lista.length + i); }).join('') + '</div></details>' : '';
  $('tickets').innerHTML = lista.length || cartaoApp ? lista.map(tiquete).join('') + cartaoApp : OF_BUSCA ? '<p class="busca-nada">' + NADA_ACHADO + '</p>' : '<p class="empty">' + (venc.length ? 'Nenhum cupom válido agora.' : 'Nenhum cupom das lojas que você acompanha.') + '</p>';
}
aoAbrir($('ticketsInat'), function(d, abriu){ if (d.dataset.inat === 'cupons') setVENCIDOS_ABERTO(abriu); });
document.addEventListener('click', function(e){
  var b = e.target.closest('.copy'); if (!b) return;
  var ic = b.querySelector('svg'), diz = function(t){ b.textContent = t; if (ic) b.prepend(ic); };  // O ícone fica (sumia depois do primeiro toque)
  function volta(){ setTimeout(function(){ diz('Copiar'); }, 1600); }
  function seleciona(){
    var r = document.createRange(); r.selectNodeContents($(b.dataset.target));
    var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
    diz('Selecionado'); volta();
  }
  try { navigator.clipboard.writeText(b.dataset.code).then(function(){ diz('Copiado'); volta(); }, seleciona); } catch { seleciona(); }
});

export function pintaContas(){ pintaCupLista(); }

// ===== Cupons do app pelo print =====
export var cupFotos = [], cupT = null;
function aguardaLeitura(id, n, pronto, falha){
  cupT = setTimeout(function(){
    fetch('api/ler-lista?id=' + encodeURIComponent(id), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      if (j.status === 'lendo' && n < 120) return aguardaLeitura(id, n + 1, pronto, falha);
      if (j.status === 'pronto') pronto(j); else falha(j.erro || 'A leitura demorou demais. Tente de novo.');
    }).catch(function(){ if (n < 120) aguardaLeitura(id, n + 1, pronto, falha); else falha(semHA()); });
  }, 1500);
}
function cupFecha(){
  clearTimeout(cupT); cupFotos = [];
  $('cupBox').hidden = true; $('cupPrev').replaceChildren(); $('cupItens').replaceChildren(); $('cupAddRow').hidden = true; $('cupMsg').textContent = ''; $('cupLer').disabled = false;
}
export function pintaCupFotos(){
  var n = cupFotos.length;
  $('cupBox').hidden = false; $('cupItens').replaceChildren(); $('cupAddRow').hidden = true; $('cupLer').disabled = !n;
  $('cupPrev').innerHTML = cupFotos.map(function(u, i){ return '<div class="foto-th"><img src="' + u + '" alt="Print ' + (i + 1) + '" width="96" height="96" decoding="async"><button type="button" class="foto-rm" data-i="' + i + '" aria-label="Tirar o print ' + (i + 1) + '">×</button></div>'; }).join('')
    + (n < MAX_FOTOS ? '<label class="foto-add" for="cupArq">' + ICO_MAIS + 'Mais prints</label>' : '');
  $('cupMsg').className = 'hint';
  $('cupMsg').textContent = n ? (n > 1 ? n + ' prints.' : '1 print.') + ' Junte todos e toque em Digitalizar com IA.' : 'Escolha os prints da carteira de cupons.';
}
$('cupArq').addEventListener('change', function(){
  var inp = this, todos = [].slice.call(inp.files || []), arqs = todos.slice(0, MAX_FOTOS - cupFotos.length);
  if (todos.length > arqs.length) toast('Até ' + MAX_FOTOS + ' prints por leitura');
  if (!arqs.length){ inp.value = ''; return; }
  Promise.all(arqs.map(reduz)).then(function(urls){ cupFotos = cupFotos.concat(urls); inp.value = ''; pintaCupFotos(); },
    function(){ inp.value = ''; $('cupMsg').className = 'hint err'; $('cupMsg').textContent = 'Não consegui abrir essa foto. Use JPG ou PNG.'; });
});
$('cupPrev').addEventListener('click', function(e){
  var b = e.target.closest('.foto-rm'); if (!b) return;
  cupFotos.splice(Number(b.dataset.i), 1); pintaCupFotos();
});
$('cupFechar').addEventListener('click', cupFecha);
$('cupFoto').addEventListener('click', function(){
  if (cupFotos.length >= MAX_FOTOS){ toast('Até ' + MAX_FOTOS + ' prints por leitura'); return; }
  if (!camPode()){ $('cupArq').click(); return; }
  abreCam('cupom');
});
function redeDoNome(nome){
  var k = norm(nome || ''), ids = Object.keys(G);
  return ids.filter(function(id){ return norm(G[id].nome) === k; })[0] || ids.filter(function(id){ return k && (norm(G[id].nome).indexOf(k) >= 0 || k.indexOf(norm(G[id].nome)) >= 0); })[0] || '';
}
function mostraCupLidos(cups){
  var msg = $('cupMsg');
  cups = arr(cups).filter(function(c){ return c && c.beneficio; });
  if (!cups.length){ msg.className = 'hint err'; msg.textContent = 'Não achei cupons nesses prints. Tente um print da tela de cupons do app.'; return; }
  msg.className = 'hint ok'; msg.textContent = (cups.length > 1 ? 'Achei ' + cups.length + ' cupons.' : 'Achei 1 cupom.') + ' Confira a loja de cada um e guarde.';
  var lojas = Object.keys(G).filter(function(id){ return estado.categorias.indexOf(G[id].cat) >= 0; }).sort(function(a, b){ return G[a].nome.localeCompare(G[b].nome); });
  $('cupItens').innerHTML = cups.map(function(c, i){
    var rede = (c.rede && G[c.rede]) ? c.rede : redeDoNome(c.loja);
    return '<li data-k="' + i + '"><input type="checkbox"' + (rede ? ' checked' : '') + ' aria-label="Guardar cupom">'
      + '<textarea class="field grow" rows="1" aria-label="Benefício">' + esc(c.beneficio) + '</textarea>'
      + '<select class="field" aria-label="Loja"><option value="">Qual loja?' + (c.loja ? ' (' + esc(c.loja) + ')' : '') + '</option>' + lojas.map(function(id){ return '<option value="' + esc(id) + '"' + (id === rede ? ' selected' : '') + '>' + esc(G[id].nome) + '</option>'; }).join('') + '</select>'
      + (c.codigo ? '<span class="chip">' + esc(c.codigo) + '</span>' : '') + (c.valido_ate ? '<span class="chip warn">Até ' + dataBR(c.valido_ate) + '</span>' : '') + '</li>';
  }).join('');
  $('cupItens').dataset.lidos = JSON.stringify(cups);
  $('cupAddRow').hidden = false;
}
$('cupItens').addEventListener('change', function(e){
  var sel = e.target.closest('select'); if (!sel) return;
  sel.parentNode.querySelector('input[type=checkbox]').checked = !!sel.value;
});
$('cupLer').addEventListener('click', function(){
  var b = this, msg = $('cupMsg');
  if (!cupFotos.length) return;
  b.disabled = true; msg.className = 'hint'; msg.textContent = 'A IA está lendo ' + (cupFotos.length > 1 ? 'os prints…' : 'o print…');
  if (MODO !== 'addon'){
    cupT = setTimeout(function(){
      b.disabled = false;
      mostraCupLidos([{loja:'Drogaria Lua', beneficio:'15% em vitamina C', condicao:'Ativado no app da loja', valido_ate:soma(hojeSP(), 9)}, {loja:'Atacado Estrela', codigo:'ESTRELA10', beneficio:'R$ 10 acima de R$ 150', valido_ate:soma(hojeSP(), 5)}]);
      msg.textContent += ' No Home Assistant, a IA lê seus prints de verdade.';
    }, 900);
    return;
  }
  fetch('api/ler-lista', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({imagens:cupFotos, tipo:'cupons'})})
    .then(function(r){ return lida(r, 'Não consegui enviar. Os prints podem estar grandes demais.'); })
    .then(function(j){ aguardaLeitura(j.id, 0, function(res){ b.disabled = false; mostraCupLidos(res.cupons); }, function(err){ b.disabled = false; msg.className = 'hint err'; msg.textContent = err; }); })
    .catch(function(e){ b.disabled = false; msg.className = 'hint err'; msg.textContent = erroMsg(e); });
});
$('cupAdd').addEventListener('click', function(){
  var lidos = JSON.parse($('cupItens').dataset.lidos || '[]'), novos = 0;
  [].forEach.call($('cupItens').querySelectorAll('li'), function(li){
    var c = lidos[Number(li.dataset.k)], rede = li.querySelector('select').value, ben = corta(li.querySelector('textarea').value.trim(), 60);
    if (!c || !li.querySelector('input[type=checkbox]').checked || !rede || ben.length < 2) return;
    if (estado.cupons_meus.some(function(k){ return k.rede === rede && norm(k.beneficio) === norm(ben) && (k.codigo || null) === (c.codigo || null); })) return;
    estado.cupons_meus.push({id:'meu-' + Date.now().toString(36) + '-' + novos, rede:rede, beneficio:ben, codigo:c.codigo || null, condicao:c.condicao || '', valido_ate:c.valido_ate || null, produto:c.produto || '', criado:hojeSP()});
    novos++;
  });
  if (!novos){ $('cupMsg').className = 'hint err'; $('cupMsg').textContent = 'Marque pelo menos um cupom e escolha a loja.'; return; }
  cupFecha();
  salvar(novos > 1 ? novos + ' cupons guardados' : 'Cupom guardado');
  pintaCupLista(); pintaOfertasTela(); pintaHero();
});
var CUPVENC_ABERTO = false;  // os Vencidos, abertos só até sair do app
function pintaCupLista(){
  var l = estado.cupons_meus.map(function(k, i){ return {k:k, i:i}; }).sort(function(a, b){ return (a.k.valido_ate || '9999') < (b.k.valido_ate || '9999') ? -1 : 1; });
  var vencido = function(x){ return !!x.k.valido_ate && diasAte(x.k.valido_ate) < 0; };
  var linha = function(x){
    var k = x.k, v = validade({valido_ate:k.valido_ate, status:'confirmado'});
    return '<li class="row cup-row"><span class="r-name">' + esc(k.beneficio) + '<small>' + esc(G[k.rede] ? G[k.rede].nome : k.rede) + (k.codigo ? ' · código ' + esc(k.codigo) : ' · já está no app') + '</small></span>'
      + '<span class="cup-fim"><span class="chip ' + v.k + '">' + esc(v.t) + '</span>'
      + '<button type="button" class="ghost mem-del" data-cup="' + x.i + '" aria-label="Apagar o cupom ' + esc(k.beneficio) + '" title="Apagar">' + IC_L.lixo + '</button></span></li>';
  };
  // Os vencidos no fim, em Vencidos (N), recolhidos, como nas Ofertas
  var venc = l.filter(vencido);
  $('cupLista').innerHTML = l.filter(function(x){ return !vencido(x); }).map(linha).join('');
  $('cupVenc').innerHTML = venc.length ? '<details class="inativas" data-inat="cupons"' + (CUPVENC_ABERTO ? ' open' : '') + '><summary>Vencidos (' + venc.length + ')</summary><ul class="rows">' + venc.map(linha).join('') + '</ul></details>' : '';
  // Sem a IA (que lê os prints), os cupons guardados continuam aqui; sem nenhum, o cartão some
  $('cupSec').hidden = !iaOn() && !l.length;
}
aoAbrir($('cupVenc'), function(d, abriu){ if (d.dataset.inat === 'cupons') CUPVENC_ABERTO = abriu; });
$('cupMeus').addEventListener('click', function(e){
  var b = e.target.closest('[data-cup]'); if (!b) return;
  setSELL_DESFAZ(JSON.stringify({cupons_meus:estado.cupons_meus}));
  estado.cupons_meus.splice(Number(b.dataset.cup), 1);
  salvar(false); toastDesfazer('Cupom apagado'); pintaCupLista(); pintaOfertasTela(); pintaHero();
});
