/* A Conversa. */
import { buscaPreco } from "../api/search.js";
import { erroMsg, lida, semHA, toast } from "../api/server.js";
import { abreCam, camPode, haAndroid } from "../components/barcode.js";
import { pintaLado } from "../components/nav.js";
import { GRAV, vozPronta } from "../components/voice.js";
import { $, arr, brl, esc } from "../core/boot.js";
import { abrirMais, histTela, irPara } from "../core/navigation.js";
import { salvar } from "../core/save.js";
import { CONFIG_ABAS, G, MAIS_TELAS, MODO, TITULOS, estado, gravarLocal, lerLocal, ui } from "../core/state.js";
import { corta, dataAno, norm } from "../helpers/format.js";
import { GravadorSimulado } from "../shared/voice-demo.js";
import { Gravador, VOZ_TAXA, erroMicrofone } from "../shared/voice-recorder.js";
import { entraNaLista, pintaHist, vaiProHistorico } from "./history.js";
import { reduz } from "./list-photo.js";
import { compraHoje, pintaLista } from "./list.js";
import { podePor, porBloqueado } from "./lists.js";
import { pintaOfertasTela } from "./offers.js";
import { pintaReposicao } from "./restock.js";
import { iaOn } from "./settings-options.js";
import { CHAT, CHAT_MAX, CHAT_TURNOS, CHAT_VOZ_MAX_S, KEY_CHAT } from "./speak.js";

// Perguntas prontas: as da tela até a pessoa editar (Editar perguntas, guardadas no aparelho); o ✨ abre a qualquer momento
export var KEY_PERG = 'ofertas-bairro:perguntas', CHAT_MAX_ARQ = 6;  // Até 6, fotos e PDFs juntos
var SVG_BRILHO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9.9 15.5a2 2 0 0 0-1.4-1.4L2.4 12.5a.5.5 0 0 1 0-1l6.1-1.6a2 2 0 0 0 1.4-1.4l1.6-6.1a.5.5 0 0 1 1 0l1.6 6.1a2 2 0 0 0 1.4 1.4l6.1 1.6a.5.5 0 0 1 0 1l-6.1 1.6a2 2 0 0 0-1.4 1.4l-1.6 6.1a.5.5 0 0 1-1 0z"/><path d="M20 3v4M22 5h-4"/></svg>';
var SVG_LAPIS = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20h9"/><path d="M16.4 3.6a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>';
var SVG_CLIPE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m21.4 11.1-9.2 9.2a6 6 0 0 1-8.5-8.5l8.6-8.6a4 4 0 1 1 5.7 5.7l-8.6 8.6a2 2 0 0 1-2.8-2.8l8-8"/></svg>';
var SVG_PDF = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4M10 9H8M16 13H8M16 17H8"/></svg>';
// as primeiras de cada tela; as outras vêm de PERG_APP (6 à vista e mais 20 modelos em Editar perguntas)
var SUG_CHAT = {
  roteiro:['Vale a pena ir em duas lojas?', 'Onde compro tudo de uma vez?'],
  ofertas:['Quais ofertas valem a pena para mim?', 'Tem cupom bom agora?', 'Um jantar com o que está em oferta'],
  mais:['O que está mais barato hoje?', 'Monte uma lista para a semana']
};
// Só perguntas que valem em qualquer casa, sem itens nem lojas inventados
var PERG_APP = ['Onde a compra fica mais barata?', 'O que está acabando?', 'Monte uma lista para receber visitas', 'Quanto vai dar a compra da lista?',
  'Quais ofertas valem a pena para mim?', 'Tem cupom bom agora?', 'Vale a pena ir em duas lojas?', 'Onde compro tudo de uma vez?',
  'Como faço para guardar um cupom?',  // «Como faço para…?», pelo manual
  'O que está mais barato hoje?', 'Monte uma lista para a semana', 'Um jantar com o que está em oferta', 'O que eu compro toda semana?',
  'O que está na hora de repor?', 'Qual item da lista está mais caro que o normal?', 'Qual mercado tem mais itens da lista?',
  'Tem oferta de algum item da lista?', 'Monte um cardápio barato para a semana', 'Quanto economizo comprando no mais barato?',
  'O que dá para trocar por uma marca mais barata?', 'Quais itens eu comprei este mês?', 'Monte uma lista de limpeza da casa',
  'Qual embalagem compensa mais nos itens da lista?', 'Tem oferta nos itens que eu sempre compro?', 'Quanto custa cada item da lista em cada loja?',
  'Quanto eu gasto por mês em compras?', 'O que eu esqueço de comprar?', 'Quais lojas eu acompanho?'];
function modelosPerguntas(){ var at = perguntasPadrao(); return PERG_APP.filter(function(t){ return at.indexOf(t) < 0; }).slice(0, 20); }
var ACAO_CHAT = {
  por_na_lista:{ic:'<path d="M12 5v14M5 12h14"/>', faz:'Pôr na lista: ', feito:'Na lista: '},
  tirar_da_lista:{ic:'<path d="M5 12h14"/>', faz:'Tirar da lista: ', feito:'Saiu da lista: '},
  comprei:{ic:'<path d="M5 8h14l-1.2 12H6.2z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/><path d="M9.3 14.2l2 2 3.6-3.7"/>', faz:'Comprei hoje: ', feito:'Compra registrada: '},
  buscar:{ic:'<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>', faz:'Buscar o preço: ', feito:'Buscando: '},
  abrir:{ic:'<path d="M5 12h14M13 6l6 6-6 6"/>', faz:'Abrir ', feito:'Abrir '}
};
var SVG_FEITO = '<path d="M5 12.5l4.5 4.5L19 7.5"/>';
var SVG_X = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
var SVG_MAIS = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>';
var SVG_DESFAZ = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg>';
export var SVG_FEITO_BTN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
function acaoOk(a){ return !!(a && ACAO_CHAT[a.tipo] && (a.tipo === 'abrir' ? TITULOS[a.tela] : typeof a.produto === 'string' && a.produto.trim().length > 1)); }
(function(){
  var c = lerLocal(KEY_CHAT);
  CHAT.msgs = arr(c && c.msgs).filter(function(m){ return m && (m.de === 'eu' || m.de === 'ia') && typeof m.texto === 'string'; })
    .map(function(m){ var an = m.de === 'eu' ? arr(m.anexos).filter(function(x){ return typeof x === 'string' && x; }).slice(0, CHAT_MAX_ARQ) : [];
      return {de:m.de, texto:corta(m.texto, 6000), acoes:m.de === 'ia' ? arr(m.acoes).filter(acaoOk).slice(0, 6) : undefined, caminhos:m.de === 'ia' && arr(m.caminhos).length ? arr(m.caminhos).slice(0, 2) : undefined, web:m.web === true || undefined, anexos:an.length ? an : undefined}; }).slice(-CHAT_MAX);
})();
function guardaChat(){ gravarLocal(KEY_CHAT, {msgs:CHAT.msgs.filter(function(m){ return m.de !== 'erro'; }).slice(-CHAT_MAX)}); }
function textoAcao(a, feito){ return ACAO_CHAT[a.tipo][feito ? 'feito' : 'faz'] + (a.tipo === 'abrir' ? TITULOS[a.tela] : a.produto); }
function fmtChat(t){ return esc(String(t || '').replace(/^#+\s*/gm, '')).replace(/\*\*([^*\n]+)\*\*/g, '<b>$1</b>').replace(/\n/g, '<br>'); }
// As telas que a resposta diz, cada uma com o Abrir (o abrecaminho.js, igual em todos os apps, abre a tela, a aba e o cartão e mostra o lugar)
export function mapaTelas(){
  return {telas:Object.keys(MAIS_TELAS).map(function(k){ return [k, MAIS_TELAS[k]]; }), config:'config',
    abas:CONFIG_ABAS.map(function(k){ return [k, $('aba-' + k).textContent.trim()]; }),
    abre:function(tela, aba){ return new Promise(function(ok){ var ir = function(){ abrirMais(tela, aba); ok(); }; if (CHAT.aberto) fechaChat(ir); else ir(); }); },
    raiz:function(){ return document; }, fora:'#lado, #views, #chat, #maisAbas, #maisMenu, #toast', cor:'var(--accent)'};
}
window.abreCaminho.mapa = mapaTelas;  // o teste abre cada caminho do manual
var telaOk = function(c){ return Array.isArray(c) && c.every(function(x){ return typeof x === 'string'; }) && !!window.abreCaminho.sabe(c, mapaTelas()); };
function telasChat(m){
  return arr(m.caminhos).filter(telaOk).map(function(c){
    return '<div class="cm-tela"><span class="h-ic" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/></svg></span>'
      + '<span class="cm-tela-t"><b>' + esc(c[c.length - 1]) + '</b><small>' + esc(c.slice(0, -1).join(' › ')) + '</small></span>'
      + '<button type="button" class="ghost big" data-chat-tela="' + esc(c.map(encodeURIComponent).join('/')) + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>Abrir</button></div>';
  }).join('');
}
export var caminhoDe = function(t){ try { return t.split('/').map(decodeURIComponent).filter(Boolean).slice(0, 8); } catch { return []; } };  // um endereço quebrado
function pintaChat(){
  var h = !CHAT.msgs.length && !CHAT.esperando ? '<p class="chat-vazio">Pergunte sobre a lista, as ofertas ou o que quiser. A IA sugere; você confirma.</p>' : '';
  CHAT.msgs.forEach(function(m, i){
    if (m.de === 'eu'){ h += '<div class="cm eu">' + arr(m.anexos).map(function(n){ return '<p class="cm-arq">' + SVG_CLIPE + esc(n) + '</p>'; }).join('') + (m.texto ? '<p>' + esc(m.texto) + '</p>' : '') + '</div>'; return; }
    if (m.de === 'erro'){ h += '<div class="cm erro" role="alert">' + esc(m.texto) + ' <button type="button" class="link" data-chat-repete="1">Tentar de novo</button></div>'; return; }
    var acoes = arr(m.acoes);
    h += '<div class="cm ia">' + (m.texto ? '<p>' + fmtChat(m.texto) + '</p>' : '') + (acoes.length ? '<div class="cm-acoes">' + acoes.map(function(a, j){
      var feito = !!a.feito && a.tipo !== 'abrir';
      return '<button type="button" class="cm-acao" data-chat-m="' + i + '" data-chat-a="' + j + '"' + (feito ? ' disabled' : '') + '><svg viewBox="0 0 24 24" aria-hidden="true">'
        + (feito ? SVG_FEITO : ACAO_CHAT[a.tipo].ic) + '</svg><span>' + esc(textoAcao(a, feito)) + '</span></button>';
    }).join('') + '</div>' : '') + telasChat(m) + '</div>';
  });
  if (CHAT.esperando) h += '<div class="cm ia pensando" role="status" aria-label="A IA está respondendo"><i></i><i></i><i></i></div>';
  var box = $('chatMsgs'); box.innerHTML = h; box.scrollTop = box.scrollHeight;
  pintaSug(); pintaArqs();
  $('chatNova').hidden = !CHAT.msgs.length; $('chatNova').disabled = CHAT.esperando;  // Só com mensagens, como nos outros apps
  pintaEnvio();
}
function perguntasPadrao(){
  var l = (SUG_CHAT[ui.view] || []).concat(PERG_APP);
  return l.filter(function(t, i){ return l.indexOf(t) === i; }).slice(0, 6);
}
function perguntas(){
  var v = lerLocal(KEY_PERG);
  return Array.isArray(v) ? v.filter(function(x){ return typeof x === 'string' && x.trim(); }) : perguntasPadrao();
}
function guardaPerguntas(l){ if (l === null){ try { localStorage.removeItem(KEY_PERG); } catch { /* modo privado */ } } else gravarLocal(KEY_PERG, l); }
// Em Editar perguntas, Perguntas prontas e Mais perguntas fecham num toque no título, com a seta no canto (o aparelho lembra); de início, as duas
// abertas. Um toque numa pergunta muda o texto dela.
var KEY_PERG_FECH = 'ofertas-bairro:perguntas-fechadas';
var SVG_SETA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>';
function edFechadas(){ var v = lerLocal(KEY_PERG_FECH); return Array.isArray(v) ? v : []; }
function edDobra(k){ var f = edFechadas(), i = f.indexOf(k); if (i < 0) f.push(k); else f.splice(i, 1); gravarLocal(KEY_PERG_FECH, f); }
function edCab(k, svg, titulo, fechada, cls){
  return '<button type="button" class="chat-ed-h chat-ed-dobra' + (cls || '') + '" data-chat-ed="dobra" data-k="' + k + '" aria-expanded="' + String(!fechada) + '">' + svg + '<span>' + titulo + '</span><span class="chat-ed-seta">' + SVG_SETA + '</span></button>';
}
// as perguntas: na conversa vazia, à vista; com a conversa andando, pelo ✨; Editar perguntas vira uma lista para mudar
function pintaSug(){
  ovChat();
  var box = $('chatSug'), andando = CHAT.msgs.length > 0, mostra = !CHAT.esperando && (!andando || CHAT.rapidas || !!CHAT.ed);
  box.hidden = !mostra; box.classList.toggle('aberta', mostra && andando);
  var q = $('chatQ'), aberto = andando && (CHAT.rapidas || !!CHAT.ed);
  q.hidden = !andando || !!CHAT.arqs.length; q.classList.toggle('on', aberto); q.setAttribute('aria-expanded', String(aberto));
  if (!mostra){ box.replaceChildren(); return; }
  var ed = CHAT.ed;
  if (ed){
    var F = edFechadas(), fp = F.indexOf('prontas') >= 0, fm = F.indexOf('mais') >= 0;
    box.innerHTML = '<div class="chat-ed">' + edCab('prontas', SVG_LAPIS, 'Perguntas prontas (' + ed.lista.length + ')', fp)
      + (fp ? '' : ed.lista.map(function(t, i){ return '<div class="chat-ed-lin"><textarea class="chat-ed-txt" data-ed-q="' + i + '" rows="' + Math.min(4, Math.max(1, Math.ceil(t.length / 32))) + '" maxlength="120" enterkeyhint="done" data-size="off" aria-label="Mudar “' + esc(t) + '”">' + esc(t) + '</textarea><button type="button" data-chat-ed="tirar" data-i="' + i + '" aria-label="Tirar “' + esc(t) + '”" title="Tirar">' + SVG_X + '</button></div>'; }).join('')
      + '<div class="chat-ed-nova"><input id="chatEdTxt" maxlength="120" placeholder="Nova pergunta" aria-label="Nova pergunta" enterkeyhint="done" value="' + esc(ed.rascunho || '') + '">'
      + '<button type="button" class="btn nova big" data-chat-ed="add">' + SVG_MAIS + 'Adicionar</button></div>')
      + (function(mais){ return mais.length ? edCab('mais', SVG_BRILHO, 'Mais perguntas (' + mais.length + ')', fm, ' chat-ed-mais')
          + (fm ? '' : mais.map(function(t){ return '<button type="button" class="chat-ed-lin chat-ed-modelo" data-chat-ed="por" data-t="' + esc(t) + '" aria-label="Pôr “' + esc(t) + '”"><span>' + esc(t) + '</span><span class="chat-ed-mais-ic">' + SVG_MAIS + '</span></button>'; }).join('')) : ''; })(
          modelosPerguntas().filter(function(t){ return ed.lista.indexOf(t) < 0; }))
      + '<div class="chat-ed-bts"><button type="button" class="ghost big" data-chat-ed="padrao">' + SVG_DESFAZ + 'Padrão</button><button type="button" class="btn" data-chat-ed="pronto">' + SVG_FEITO_BTN + 'Pronto</button></div></div>';
    return;
  }
  var l = perguntas();
  box.innerHTML = (l.length ? '<div class="chat-sug-l">' + l.map(function(t){ return '<button type="button" data-chat-sug="' + esc(t) + '">' + SVG_BRILHO + '<span>' + esc(t) + '</span></button>'; }).join('') + '</div>' : '')
    + '<button type="button" class="chat-ed-abrir" data-chat-ed="abrir">' + SVG_LAPIS + 'Editar perguntas</button>';
}
function pintaArqs(){
  ovChat();
  var box = $('chatArqs');
  $('chatMenu').hidden = !CHAT.menu;
  var c = $('chatClip'); c.classList.toggle('on', CHAT.menu); c.setAttribute('aria-expanded', String(CHAT.menu)); c.disabled = CHAT.esperando;
  box.hidden = !CHAT.arqs.length;
  box.innerHTML = CHAT.arqs.map(function(a, i){
    return '<div class="chat-arq">' + (a.pdf ? '<span class="chat-pdf">' + SVG_PDF + '</span>' : '<img src="' + a.b64 + '" alt="" width="36" height="36" decoding="async">') + '<span class="chat-arq-n">' + esc(a.nome) + '</span>'
      + '<button type="button" data-chat-arq-rm="' + i + '" aria-label="Tirar ' + esc(a.nome) + '" tabindex="-1">' + SVG_X + '</button></div>';
  }).join('')
    // O Adicionar mais abre o mesmo de antes
    + (CHAT.arqs.length < CHAT_MAX_ARQ && CHAT.voz === 'off' ? '<button type="button" class="chat-mais" data-chat-mais>' + SVG_MAIS + '<span>Adicionar mais</span></button>' : '');
}
// o botão redondo da direita: com a caixa vazia, o microfone (gravando, o Pronto); com texto ou arquivo, o Enviar: com arquivo e a caixa vazia, o
// Falar ao lado do Enviar; o que se fala vai para a caixa e segue com os arquivos
export function pintaEnvio(){
  var vazio = !$('chatTxt').value.trim() && !CHAT.arqs.length, mic = vozPronta() && (vazio || CHAT.voz !== 'off'),
      junto = vozPronta() && CHAT.voz === 'off' && !!CHAT.arqs.length && !$('chatTxt').value.trim();
  $('chatMic').hidden = !(mic || junto); $('chatEnv').hidden = mic && !junto;
  $('chatMic').classList.toggle('chat-falar2', junto);
  if (CHAT.voz === 'off') $('chatMic').setAttribute('aria-label', junto ? 'Falar: junto com os arquivos' : 'Falar');
  $('chatEnv').disabled = CHAT.esperando || vazio;
}
function ajustaTxt(){ var t = $('chatTxt'); t.style.height = '44px'; t.style.height = Math.min(132, Math.max(44, t.scrollHeight + 2)) + 'px'; }
function marcaBalao(on){ [].forEach.call(document.querySelectorAll('[data-acao="chat"]'), function(b){ b.setAttribute('aria-expanded', String(on)); }); }
export function noComputador(){ return window.matchMedia('(min-width: 1000px)').matches; }
// No celular, a Conversa ocupa uma entrada no histórico (como nos outros apps): o Voltar do celular fecha só ela.
// Fechada de outro jeito (X, tocar fora, uma ação), a entrada é desfeita; depois (de) roda quando o histórico voltou.
var CHAT_VOLTA = null;
function histChat(){ try { return !!(history.state && history.state.chat); } catch { return false; } }
// O menu do clipe e as perguntas prontas ganham uma entrada no histórico quando abrem, no toque; pôr a entrada depois do Voltar não serve: o Chrome
// pula a entrada posta sem um toque, e o Voltar seguinte sairia do app
var OV_VOLTA = false, OV_DEPOIS = null;
function histOv(){ try { return !!(history.state && history.state.ov); } catch { return false; } }
function ovQuer(){ return !!(CHAT.aberto && !noComputador() && (CHAT.menu || (CHAT.msgs.length && (CHAT.rapidas || CHAT.ed)))); }
function ovChat(){
  if (!CHAT.aberto || noComputador() || CHAT_VOLTA) return;
  var quer = ovQuer(), tem = histOv();
  if (quer && !tem && histChat() && !histGrav()){ try { history.pushState(Object.assign({}, history.state || {}, {ov:true}), ''); } catch { /* sem histórico */ } }
  else if (!quer && tem && !OV_VOLTA && !histGrav()){ OV_VOLTA = true; try { history.back(); } catch { OV_VOLTA = false; } }
}
export function abreChat(){
  if (!iaOn()) return;
  if (!noComputador() && !histChat()){ try { history.pushState({tela:histTela() || undefined, chat:true}, ''); } catch { /* sem histórico */ } }
  CHAT.menu = false; CHAT.rapidas = false; CHAT.ed = null;   // A Conversa abre sempre no chat
  CHAT.aberto = true; $('chat').hidden = false; $('chatFundo').hidden = false;
  document.documentElement.classList.add('chat-aberto');
  marcaBalao(true);
  pintaChat(); ajustaTxt();
  if (noComputador()) $('chatTxt').focus();
}
export function fechaChat(depois){
  var gravando = histGrav(), ov = histOv();
  CHAT.aberto = false;
  paraVozChat(true);
  $('chat').hidden = true; $('chatFundo').hidden = true;
  document.documentElement.classList.remove('chat-aberto');
  marcaBalao(false);
  var fim = typeof depois === 'function' ? depois : null;
  if (histChat()){
    CHAT_VOLTA = fim || function(){};
    try { history.go(-1 - (gravando ? 1 : 0) - (ov ? 1 : 0)); } catch { var f = CHAT_VOLTA; CHAT_VOLTA = null; f(); }
  } else {
    if (gravando) gravForaHist();
    if (fim) fim();
  }
}
window.addEventListener('popstate', function(){
  if (CHAT_VOLTA){ var f = CHAT_VOLTA; CHAT_VOLTA = null; f(); return; }  // a entrada desfeita ao fechar
  // Saiu a entrada do menu do clipe (ou das perguntas prontas), posta no toque que abriu (ovChat): fecha só ele
  if (OV_VOLTA){ OV_VOLTA = false; if (OV_DEPOIS){ var g = OV_DEPOIS; OV_DEPOIS = null; g(); } return; }
  if (CHAT.aberto && histChat() && !histOv() && ovQuer()){ CHAT.menu = false; CHAT.rapidas = false; CHAT.ed = null; pintaSug(); pintaArqs(); return; }
  if (CHAT.aberto && !histChat()) fechaChat();  // o Voltar do celular
});
$('chatFechar').addEventListener('click', function(){ fechaChat(); });
$('chatFundo').addEventListener('click', function(){ fechaChat(); });
document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && CHAT.aberto) fechaChat(); });
// O teclas.js (igual em todos os apps) abre pelo Conversar e, com uma janela aberta (a Conversa é uma), deixa a tecla passar; aqui, com a Conversa
// por cima (nenhuma janela nem caixa de seleção sobre ela), o F3 fecha pelo mesmo caminho do X dela
/* A tecla «/» leva ao Procurar da tela, como no ResolvIA; sem ele, ao das Ofertas. Não vale com uma janela aberta nem enquanto se escreve. */
document.addEventListener('keydown', function(e){
  if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented || CHAT.aberto || !$('janela').hidden || !$('sairJn').hidden || (window.__selectSheet && window.__selectSheet.isOpen())) return;
  if (e.target.closest && e.target.closest('input, textarea, select, [contenteditable]')) return;
  e.preventDefault();
  var campo = function(){ return [...document.querySelectorAll('.wrap input[type=search]')].find(function(i){ return i.offsetWidth; }); };
  if (!campo()) irPara('ofertas');
  var c = campo(); if (c){ c.focus(); c.select(); }
});
document.addEventListener('keydown', function(e){
  if (e.key !== 'F3' || e.shiftKey || e.ctrlKey || e.altKey || e.metaKey || e.repeat || e.defaultPrevented || !CHAT.aberto) return;
  if (!$('janela').hidden || !$('sairJn').hidden || (window.__selectSheet && window.__selectSheet.isOpen())) return;
  e.preventDefault();
  fechaChat();
});
$('chatNova').addEventListener('click', function(){ if (CHAT.esperando) return; CHAT.msgs = []; CHAT.rapidas = false; CHAT.menu = false; guardaChat(); pintaChat(); });
// "Vale a pena?" numa oferta: a conversa abre e a IA avalia o produto com a busca na web (avaliações, reclamações, preço de costume)
export function avaliaOferta(o){
  if (!iaOn()) return;
  var t = 'Vale a pena? ' + o.produto + ', ' + brl.format(o.preco_oferta) + (o.preco_normal ? ' (era ' + brl.format(o.preco_normal) + ')' : '')
    + ' no ' + G[o.rede].nome + (typeof o.frete === 'number' ? (o.frete ? ', frete ' + brl.format(o.frete) : ', frete grátis') : '')
    + (o.site_novo ? ', um site que existe desde ' + dataAno(o.site_novo) : '') + '.';
  if (!CHAT.aberto) abreChat();
  enviaChat(t.replace(/\u00a0/g, ' '), true);
}
function exemploChat(){
  var ult = CHAT.msgs[CHAT.msgs.length - 1];
  if (ult && ult.web && /^Compare/.test(ult.texto)) return {resposta:'No Home Assistant, a sua IA compara as opções: se a marca é boa e confiável, o rendimento de verdade (como o osso do frango) e o preço do que se aproveita, e diz qual levar.', acoes:[]};
  if (ult && ult.web) return {resposta:'Depende. No Home Assistant, a sua IA procura na web a nota e as avaliações de quem comprou, as reclamações e o preço de costume deste produto, e diz se vale a pena.', acoes:[]};
  if (ult && /^como faço/i.test(ult.texto)) return {resposta:'No Home Assistant, a sua IA responde pelo manual do app, com o caminho da tela. Por exemplo, os cupons ficam em Mais › Lojas.', acoes:[], caminhos:[['Mais', 'Lojas']]};
  if (CHAT.envArqs.length) return {resposta:'No Home Assistant, a sua IA olha ' + (CHAT.envArqs.length > 1 ? 'os ' + CHAT.envArqs.length + ' arquivos' : 'o arquivo') + ' (uma nota, um encarte, uma lista) e responde.', acoes:[]};
  var novo = ['Detergente 500 ml', 'Papel toalha', 'Sabonete'].filter(function(n){ return itemDaLista(n) < 0; })[0];
  return {resposta:'No Home Assistant, a sua IA responde aqui, com a sua lista, os preços e as ofertas. Quando ela sugerir uma mudança, só acontece com o seu toque:',
    acoes:(novo ? [{tipo:'por_na_lista', produto:novo}] : []).concat([{tipo:'abrir', tela:'ofertas'}])};
}
export function enviaChat(texto, web){
  texto = corta(String(texto || '').trim(), 2000);
  var arqs = web ? [] : CHAT.arqs;
  if ((!texto && !arqs.length) || CHAT.esperando) return;
  CHAT.msgs = CHAT.msgs.filter(function(m){ return m.de !== 'erro'; });
  var m = web ? {de:'eu', texto:texto, web:true} : {de:'eu', texto:texto};
  if (arqs.length) m.anexos = arqs.map(function(a){ return a.nome; });
  CHAT.msgs.push(m);
  CHAT.envArqs = arqs; CHAT.arqs = []; CHAT.menu = false; CHAT.rapidas = false; CHAT.ed = null;
  $('chatTxt').value = ''; ajustaTxt();
  pedeChat();
}
function ultimaMinha(){ for (var i = CHAT.msgs.length - 1; i >= 0; i--) if (CHAT.msgs[i].de === 'eu') return CHAT.msgs[i]; return {}; }
function pedeChat(){
  CHAT.msgs = CHAT.msgs.filter(function(m){ return m.de !== 'erro'; });
  if (!CHAT.msgs.length || CHAT.esperando) return;
  CHAT.esperando = true; guardaChat(); pintaChat();
  // o que a IA sugeriu e o que a pessoa fez vão junto, para a IA saber do que se fala
  var hist = CHAT.msgs.slice(-CHAT_TURNOS).map(function(m){
    var ac = arr(m.acoes), h = {de:m.de, texto:m.texto + (ac.length ? '\n(Sugeri: ' + ac.map(function(a){ return textoAcao(a, false) + (a.feito ? ', feito' : ''); }).join('; ') + ')' : '')};
    if (m.anexos) h.anexos = m.anexos;
    return h;
  });
  // os arquivos vão só com a mensagem em que foram escolhidos (e de novo no Tentar de novo)
  var corpo = {mensagens:hist, tela:ui.view, web:!!ultimaMinha().web};
  if (CHAT.envArqs.length) corpo.anexos = CHAT.envArqs.map(function(a){ return {nome:a.nome, b64:a.b64}; });
  var resp = MODO !== 'addon' ? new Promise(function(ok){ setTimeout(function(){ ok(exemploChat()); }, 700); })
    : fetch('api/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(corpo)})
      .then(function(r){ return lida(r, 'A IA não respondeu. Tente de novo.'); },
        function(){ throw new Error(semHA()); });
  resp.then(function(j){
    CHAT.esperando = false; CHAT.envArqs = [];
    CHAT.msgs.push({de:'ia', texto:String(j.resposta || ''), acoes:arr(j.acoes).filter(acaoOk).slice(0, 6), caminhos:arr(j.caminhos).length ? arr(j.caminhos) : undefined});
    CHAT.msgs = CHAT.msgs.slice(-CHAT_MAX); guardaChat(); pintaChat();
  }).catch(function(err){
    CHAT.esperando = false;
    CHAT.msgs.push({de:'erro', texto:erroMsg(err)}); pintaChat();
  });
}
$('chatForm').addEventListener('submit', function(e){ e.preventDefault(); enviaChat($('chatTxt').value); });
$('chatTxt').addEventListener('input', function(){ ajustaTxt(); pintaEnvio(); });
// o clipe: Tirar foto (a câmera do celular), Escolher fotos (a galeria) e Escolher arquivo (uma foto ou um PDF)
$('chatClip').addEventListener('click', function(){ CHAT.menu = !CHAT.menu; if (CHAT.menu){ CHAT.rapidas = false; CHAT.ed = null; } pintaSug(); pintaArqs(); });
$('chatMenu').addEventListener('click', function(e){
  var b = e.target.closest('[data-chat-op]'); if (!b) return;
  var op = b.dataset.chatOp;
  CHAT.menu = false; CHAT.fonte = op; pintaArqs();
  // Tirar foto é a câmera do app (o app do Home Assistant no Android ignora o capture e abria a galeria) 1.78.2: a câmera abre depois que a entrada
  // do menu do clipe saiu do histórico; antes, a entrada da câmera (cam) entrava antes desse Voltar terminar, ele caía na de antes e o popstate
  // fechava a câmera na hora
  if (op === 'camera' && camPode()){ if (OV_VOLTA) OV_DEPOIS = function(){ abreCam('chat'); }; else abreCam('chat'); return; }
  escolheArqChat(op);
});
export function escolheArqChat(op){
  var inp = document.createElement('input');
  inp.type = 'file'; inp.accept = op === 'arquivo' ? 'image/*,application/pdf' : 'image/*'; inp.style.display = 'none';
  if (op === 'camera') inp.setAttribute('capture', 'environment');
  if (op !== 'camera') inp.multiple = !haAndroid();  // o app do Android perde as escolhidas com multiple: uma de cada vez lá
  inp.addEventListener('change', function(){ var l = [].slice.call(inp.files || []); inp.remove(); if (l.length) poeArqs(l); });
  document.body.appendChild(inp); inp.click();
}
export function poeArqs(l){
  var f = l.shift(); if (!f){ pintaArqs(); pintaEnvio(); pintaSug(); return; }
  var pdf = f.type === 'application/pdf' || /\.pdf$/i.test(f.name || '');
  if (!pdf && f.type && !/^image\//.test(f.type)){ toast('Escolha uma foto ou um PDF.'); return poeArqs(l); }
  if (pdf && f.size > 15 * 1024 * 1024){ toast('O arquivo passa de 15 MB. Escolha um menor.'); return poeArqs(l); }
  if (CHAT.arqs.length >= CHAT_MAX_ARQ){ toast('Até ' + CHAT_MAX_ARQ + ' arquivos por mensagem.'); pintaArqs(); pintaEnvio(); return; }
  var feito = function(b64){
    CHAT.arqs.push({nome:f.name || (pdf ? 'arquivo.pdf' : 'Foto ' + (CHAT.arqs.length + 1) + '.jpg'), pdf:pdf, b64:b64});
    poeArqs(l);
  };
  if (pdf){ var r = new FileReader(); r.onload = function(){ feito(String(r.result).replace(/^data:[^;,]*/, 'data:application/pdf')); }; r.onerror = function(){ toast('Não consegui abrir esse arquivo. Escolha outro.'); poeArqs(l); }; r.readAsDataURL(f); }
  else reduz(f).then(feito, function(){ toast('Não consegui abrir essa foto. Use JPG ou PNG.'); poeArqs(l); });
}
// O Ctrl+V com uma foto ou um PDF na área de transferência anexa como o clipe, até os 6; o texto colado continua indo para a caixa
document.addEventListener('paste', function(e){
  if (!CHAT.aberto || CHAT.esperando || CHAT.voz !== 'off') return;
  var l = [].slice.call((e.clipboardData && e.clipboardData.files) || []).filter(function(f){ return /^image\//.test(f.type) || f.type === 'application/pdf'; });
  if (!l.length) return;
  e.preventDefault();
  if (!CHAT.fonte) CHAT.fonte = 'arquivo';
  poeArqs(l);
});
$('chatArqs').addEventListener('click', function(e){
  if (e.target.closest('[data-chat-mais]')){ var op = CHAT.fonte || 'fotos'; if (op === 'camera' && camPode()) abreCam('chat'); else escolheArqChat(op); return; }
  var b = e.target.closest('[data-chat-arq-rm]'); if (!b) return; CHAT.arqs.splice(Number(b.dataset.chatArqRm), 1); pintaArqs(); pintaEnvio(); pintaSug(); });
$('chatQ').addEventListener('click', function(){ CHAT.rapidas = !(CHAT.rapidas || CHAT.ed); CHAT.ed = null; CHAT.menu = false; pintaSug(); pintaArqs(); });
function perguntaNova(){
  var ed = CHAT.ed, t = ed && String(ed.rascunho || '').trim(); if (!t) return;
  ed.lista.push(corta(t, 120)); ed.rascunho = ''; pintaSug();
  var i = $('chatEdTxt'); if (i) i.focus();
}
$('chatSug').addEventListener('input', function(e){
  if (e.target.id === 'chatEdTxt' && CHAT.ed) CHAT.ed.rascunho = e.target.value;
  if (e.target.dataset.edQ != null && CHAT.ed) CHAT.ed.lista[Number(e.target.dataset.edQ)] = e.target.value;  // mudar uma pergunta
});
$('chatSug').addEventListener('keydown', function(e){
  if (e.target.id === 'chatEdTxt' && e.key === 'Enter' && !e.isComposing){ e.preventDefault(); perguntaNova(); }
  if (e.target.dataset.edQ != null && e.key === 'Enter' && !e.isComposing){ e.preventDefault(); e.target.blur(); }
});
// No celular (o teclado da tela), o Enter da Conversa vai para a próxima linha e quem envia é o botão
export var noCelular = function(){ return window.matchMedia && matchMedia('(hover: none) and (pointer: coarse)').matches; };
$('chatTxt').setAttribute('enterkeyhint', noCelular() ? 'enter' : 'send');
$('chatTxt').addEventListener('keydown', function(e){ if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && !noCelular()){ e.preventDefault(); enviaChat(this.value); } });
$('chatSug').addEventListener('click', function(e){
  var b = e.target.closest('[data-chat-sug]'); if (b){ CHAT.rapidas = false; enviaChat(b.dataset.chatSug); return; }
  var ed = e.target.closest('[data-chat-ed]'); if (!ed) return;
  var o = ed.dataset.chatEd;
  if (o === 'abrir') CHAT.ed = {lista:perguntas().slice(), rascunho:''};
  else if (o === 'tirar') CHAT.ed.lista.splice(Number(ed.dataset.i), 1);
  else if (o === 'por'){ if (CHAT.ed.lista.indexOf(ed.dataset.t) < 0) CHAT.ed.lista.push(ed.dataset.t); }
  else if (o === 'add') return perguntaNova();
  else if (o === 'dobra') edDobra(ed.dataset.k);
  else if (o === 'padrao'){ guardaPerguntas(null); CHAT.ed = {lista:perguntasPadrao().slice(), rascunho:''}; }
  else if (o === 'pronto'){
    // uma pergunta mudada vale como ficou; uma apagada até ficar vazia sai
    var t = String(CHAT.ed.rascunho || '').trim(), l = CHAT.ed.lista.map(function(q){ return String(q || '').trim(); }).filter(Boolean).concat(t ? [corta(t, 120)] : []);
    guardaPerguntas(l.join('\n') === perguntasPadrao().join('\n') ? null : l);  // as da tela: seguem a tela
    CHAT.ed = null;
  }
  pintaSug();
});
export function itemDaLista(nome){ var k = norm(nome); for (var i = 0; i < estado.lista.length; i++) if (norm(estado.lista[i].produto) === k) return i; return -1; }
function fazAcaoChat(a){
  if (a.tipo === 'abrir'){
    var ir = function(){ irPara(a.tela); window.scrollTo(0, 0); };
    if (noComputador()) ir(); else fechaChat(ir);  // no celular, a Conversa fecha antes (o histórico dela sai primeiro)
    return true;
  }
  var i = itemDaLista(a.produto);
  if (a.tipo === 'por_na_lista'){
    if (i >= 0){ toast('"' + estado.lista[i].produto + '" já está na lista'); return true; }
    if (!podePor()){ toast(porBloqueado()); return false; }
    var voltou = entraNaLista(a.produto);
    salvar('"' + a.produto + '" ' + (voltou ? 'voltou para a lista' : 'entrou na lista')); pintaLista(); pintaOfertasTela(); pintaHist();
    return true;
  }
  if (i < 0){ toast('"' + a.produto + '" não está mais na lista'); return false; }
  if (a.tipo === 'tirar_da_lista'){
    vaiProHistorico(estado.lista.splice(i, 1)); salvar('"' + a.produto + '" saiu da lista e ficou no histórico'); pintaLista(); pintaOfertasTela(); pintaHist();
    return true;
  }
  if (a.tipo === 'comprei'){
    var it = estado.lista[i];
    compraHoje([it]);  // Como o Comprei hoje da lista; só a data ficava anotada
    salvar('Compra registrada: ' + it.produto); pintaLista(); pintaLado(); pintaReposicao();
    return true;
  }
  if (a.tipo === 'buscar'){
    if (MODO === 'addon' && !estado.cep) fechaChat();
    buscaPreco(estado.lista[i].produto);
    return MODO === 'addon' && !!estado.cep;
  }
  return false;
}
$('chatMsgs').addEventListener('click', function(e){
  if (e.target.closest('[data-chat-repete]')){ pedeChat(); return; }
  var tl = e.target.closest('[data-chat-tela]'); if (tl){ window.abreCaminho.ir(caminhoDe(tl.dataset.chatTela), mapaTelas()); return; }
  var b = e.target.closest('[data-chat-a]'); if (!b) return;
  var m = CHAT.msgs[Number(b.dataset.chatM)], a = m && arr(m.acoes)[Number(b.dataset.chatA)];
  if (!a || (a.feito && a.tipo !== 'abrir')) return;
  if (fazAcaoChat(a)){ a.feito = true; guardaChat(); if (CHAT.aberto) pintaChat(); }
});
// microfone da conversa: o que você falar vira texto na caixa, para conferir antes de enviar
function vozChatMsg(t, err){ var o = $('chatOuvindo'); o.hidden = !t; o.textContent = t || ''; o.className = 'chat-ouvindo' + (err ? ' err' : ''); }
function pintaMicChat(){
  pintaEnvio();
  var b = $('chatMic'), on = CHAT.voz === 'on';
  b.classList.toggle('on', on); b.disabled = CHAT.voz === 'starting' || CHAT.voz === 'enviando';
  b.setAttribute('aria-label', on ? 'Pronto: transcrever o que falei' : CHAT.arqs.length ? 'Falar: junto com os arquivos' : 'Falar');
  $('chatMicN').textContent = on ? 'Pronto' : 'Falar';
  // Ouvindo, o clipe dá lugar ao Cancelar (o microfone para e nada vai para a caixa)
  $('chatMicX').hidden = !on; $('chatClip').hidden = on;
}
function comecaVozChat(){
  if (CHAT.grav || GRAV) return;
  CHAT.voz = 'starting'; pintaMicChat(); vozChatMsg('Abrindo o microfone…');
  var simular = MODO !== 'addon' && !(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  var g = simular ? new GravadorSimulado() : new Gravador();
  CHAT.grav = g; gravNoHist();
  g.start().catch(function(err){
    g.cancel(); if (CHAT.grav === g) CHAT.grav = null;
    if (MODO !== 'addon'){ var s = new GravadorSimulado(); CHAT.grav = s; return s.start(); }
    throw err;
  }).then(function(){
    if (!CHAT.grav || !CHAT.aberto){ paraVozChat(); return; }
    CHAT.voz = 'on'; pintaMicChat(); vozChatMsg('Ouvindo… toque no microfone quando terminar.');
    clearInterval(CHAT.gravT);
    CHAT.gravT = setInterval(function(){ if (!CHAT.grav) return clearInterval(CHAT.gravT); if (CHAT.grav.segundos() >= CHAT_VOZ_MAX_S) terminaVozChat(); }, 250);
  }, function(err){ CHAT.grav = null; CHAT.voz = 'off'; pintaMicChat(); vozChatMsg(erroMicrofone(err), true); });
}
export function paraVozChat(semHist){
  clearInterval(CHAT.gravT); if (CHAT.grav) CHAT.grav.cancel(); CHAT.grav = null;
  if (!semHist) gravForaHist();
  if (CHAT.voz !== 'enviando'){ CHAT.voz = 'off'; pintaMicChat(); vozChatMsg(''); }
}
function terminaVozChat(){
  var g = CHAT.grav; if (!g) return;
  clearInterval(CHAT.gravT); CHAT.grav = null; gravForaHist();
  var pcm = g.stop();
  if (pcm.length < VOZ_TAXA * 0.4){ CHAT.voz = 'off'; pintaMicChat(); vozChatMsg('Não ouvi nada. Toque no microfone e fale.', true); return; }
  CHAT.voz = 'enviando'; pintaMicChat(); vozChatMsg('Transcrevendo…');
  var tr = MODO !== 'addon' ? new Promise(function(ok){ setTimeout(function(){ ok({texto:'Onde a compra fica mais barata?'}); }, 700); })
    : fetch('api/voz', {method:'POST', headers:{'Content-Type':'application/octet-stream'}, body:pcm.buffer})
      .then(function(r){ return lida(r, 'Não consegui transcrever. Tente de novo.'); });
  tr.then(function(r){
    CHAT.voz = 'off'; pintaMicChat(); vozChatMsg('');
    var t = $('chatTxt'), dito = String(r.texto || '').trim();
    if (!dito){ vozChatMsg('Não entendi. Tente de novo.', true); return; }
    t.value = (t.value.trim() ? t.value.trim() + ' ' : '') + dito; ajustaTxt(); pintaEnvio(); t.focus();
  }).catch(function(err){ CHAT.voz = 'off'; pintaMicChat(); vozChatMsg(erroMsg(err), true); });
}
$('chatMic').addEventListener('click', function(){ if (CHAT.voz === 'on') terminaVozChat(); else if (CHAT.voz === 'off') comecaVozChat(); });
$('chatMicX').addEventListener('click', function(){ if (CHAT.voz === 'on'){ paraVozChat(); $('chatTxt').focus(); } });
// A gravação ocupa uma entrada no histórico; o Voltar do celular só para a gravação (o que foi gravado sai)
export var GRAV_VOLTA = false;
export function setGRAV_VOLTA(v) { return (GRAV_VOLTA = v); }
export function histGrav(){ try { return !!(history.state && history.state.gravando); } catch { return false; } }
export function gravNoHist(){ if (!histGrav()){ try { history.pushState(Object.assign({}, history.state || {}, {gravando:true}), ''); } catch { /* sem histórico */ } } }
export function gravForaHist(){ if (histGrav()){ GRAV_VOLTA = true; try { history.back(); } catch { GRAV_VOLTA = false; } } }
