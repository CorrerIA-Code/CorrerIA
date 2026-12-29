/* O Falar. */
import { erroMsg, lida, semHA } from "../api/server.js";
import { alternaDobra } from "../components/folds.js";
import { GRAV, gravNivel, gravT, pintaVoz, setGRAV, setGravNivel, setGravT, setVOZ_ST, setVozRec, vozPronta, vozRec } from "../components/voice.js";
import { JN, abreAdd, abreJanela, adicionarAgora, corpoJanela, depoisDaJanela, fechaJanela, setJN_VOLTA } from "../components/window.js";
import { $ } from "../core/boot.js";
import { irPara } from "../core/navigation.js";
import { abreCampoAdd } from "../core/new-from-correria.js";
import { MODO, estado } from "../core/state.js";
import { desenhar, html } from "../shared/lit.js";
import { GravadorSimulado } from "../shared/voice-demo.js";
import { Gravador, VOZ_MAX_S, VOZ_TAXA, erroMicrofone } from "../shared/voice-recorder.js";
import { SVG_FEITO_BTN, abreChat, fechaChat, gravForaHist, gravNoHist, histGrav, setGRAV_VOLTA } from "./chat.js";
import { poeSetorAdd } from "./compare.js";
import { ADD_LISTA, pintaListaAdd, setADD_FALA, setADD_LISTA } from "./item-window.js";
import { abreFoto, esperaLeitura, exemploLeitura, mostraLidos, setLeituraT } from "./list-photo.js";
import { dicaGosto } from "./review.js";
import { iaOn } from "./settings-options.js";

export function carregaVoz(novo){  // novo: o Verificar de novo (o servidor lê os motores outra vez)
  if (!iaOn()){ setVOZ_ST(null); pintaVoz(); return; }
  if (MODO !== 'addon'){
    var ops = [{id:'stt.home_assistant_cloud', nome:'Home Assistant Cloud', preferido:true}, {id:'stt.google_generative_ai_stt', nome:'Google Generative AI STT', preferido:false}];
    var u = ops.filter(function(o){ return o.id === estado.ia.voz; })[0] || ops[0];
    setVOZ_ST({pronta:true, nome:u.nome, opcoes:ops, escolha:estado.ia.voz, selecionada:u.id === estado.ia.voz ? u.id : ''}); pintaVoz(); return;
  }
  fetch('api/voz/status' + (novo === true ? '?novo=1' : ''), {cache:'no-store', priority:'low'}).then(function(r){ return r.json(); }).then(function(j){ setVOZ_ST(j); pintaVoz(); })
    .catch(function(){ setVOZ_ST({pronta:false, fora:true, motivo:semHA()}); pintaVoz(); });
}
export function pintaGrav(){
  var on = vozRec === 'on', box = $('vozBox'), ocupado = vozRec === 'starting' || vozRec === 'enviando' || vozRec === 'lendo';
  box.classList.toggle('on', on);
  box.querySelector('.vz-mic').toggleAttribute('hidden', on); box.querySelector('.vz-ok').toggleAttribute('hidden', !on);  // svg: sem a propriedade hidden
  $('vozMic').setAttribute('aria-label', on ? 'Pronto: enviar o que falei' : 'Começar a falar');
  $('vozMic').disabled = ocupado;
  desenhar(on ? html`<b>Ouvindo…</b> <span class="voz-tempo" id="vozTempo">0:00</span>`
    : vozRec === 'starting' ? 'Abrindo o microfone…' : vozRec === 'enviando' ? 'Transcrevendo o que você disse…'
      : vozRec === 'lendo' ? 'A IA está separando os itens…' : 'Toque no microfone e fale', $('vozEstado'));
  $('vozDica').textContent = on ? 'Toque de novo quando terminar.' : ocupado ? '' : 'Por exemplo: “leite integral, 2 pacotes de café 500 g e detergente”. Até 2 minutos de cada vez.';
}
// Com o cartão «Itens da lista» fechado, o Falar gravava escondido; o Falar, o Ler com IA e o Adicionar abrem antes o cartão onde vão escrever
export function abreSecao(el){
  var p = el && el.closest('.panel.dobra.fechada'); if (!p) return;
  var cab = p.firstElementChild; alternaDobra(cab.classList.contains('set-head') ? cab.querySelector('h2') : cab);
}
/* O Falar abre a janela Falar, como na CronologIA e no GerencIA: o círculo do microfone, o tempo e, embaixo, só o Pronto verde (o X, o toque fora e
   o Voltar fecham; gravando, o primeiro Voltar só para de gravar). O Pronto (ou o toque no círculo) fecha a janela, e o que foi dito vai para o
   Adicionar item do Agora, onde os itens aparecem para conferir. */
export var VOZ_CASA = null, VOZ_PRONTO = false;
function abreFala(){
  if (!vozPronta()) return;
  // Aberto do Novo item, o Falar toma o lugar dele e, ao fechar, ele volta (com o que foi dito para conferir) (com o que já estava escrito nele)
  var doAdd = !!(JN && JN.add), escrito = doAdd ? [$('novoItem').value, $('novoSetor').value, ADD_LISTA] : null;
  abreJanela('Falar', 'icFalar', '', function(e){ if (e.target.closest('#vozPronto')) prontoFala(); });
  // No computador, até 440 px, no meio
  document.querySelector('#janela .janela').classList.add('falar');
  abreFoto('voz');
  var box = $('vozBox');
  VOZ_CASA = {pai:box.parentNode, prox:box.nextSibling}; VOZ_PRONTO = false;
  corpoJanela(html`${box}<div class="row-form jn-acoes voz-pe"><button type="button" class="btn" id="vozPronto">${SVG_FEITO_BTN}Pronto</button></div>`);
  $('fotoBox').hidden = true;  // a caixa do Adicionar item volta só com o que foi dito
  JN.aoFechar = function(){
    var b = $('vozBox'), dois = false, manda = VOZ_PRONTO && !!GRAV;
    if (VOZ_CASA){ VOZ_CASA.pai.insertBefore(b, VOZ_CASA.prox); VOZ_CASA = null; }
    if (GRAV){
      dois = histGrav();
      if (manda) terminaFala(true); else { pararFala(true); pintaGrav(); }
    }
    VOZ_PRONTO = false;
    $('fotoBox').hidden = !manda; if (!manda) b.hidden = true;  // o X, o Voltar ou nada gravado: a caixa some
    if (manda || doAdd) depoisDaJanela(function(){ setADD_FALA(manda); abreAdd(true); setADD_FALA(false); if (escrito && JN){ $('novoItem').value = escrito[0]; poeSetorAdd(escrito[1]); setADD_LISTA(escrito[2]); pintaListaAdd(); dicaGosto(); } if (manda){ abreCampoAdd('trazer'); $('fotoBox').scrollIntoView({block:'nearest'}); } });
    // a entrada da gravação e a da janela saem num Voltar só (dois history.back seguidos se atropelam)
    if (dois){ setGRAV_VOLTA(true); setJN_VOLTA(true); try { history.go(-2); } catch { setGRAV_VOLTA(false); setJN_VOLTA(null); } return true; }
    return false;
  };
  comecaFala();
}
function prontoFala(){ VOZ_PRONTO = true; fechaJanela(); }
function comecaFala(){
  if (GRAV) return;
  setVozRec('starting'); $('fotoMsg').textContent = ''; $('vozOuvido').hidden = true; pintaGrav();
  var simular = MODO !== 'addon' && !(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  var g = simular ? new GravadorSimulado(function(l){ setGravNivel(l); }) : new Gravador(function(l){ setGravNivel(l); });
  setGRAV(g); gravNoHist();
  g.start().catch(function(err){
    g.cancel(); if (GRAV === g) setGRAV(null);
    if (MODO !== 'addon'){ var sim = new GravadorSimulado(function(l){ setGravNivel(l); }); setGRAV(sim); return sim.start(); }
    throw err;
  }).then(function(){
    if (!GRAV || $('vozBox').hidden){ if (GRAV) GRAV.cancel(); setGRAV(null); return; }
    setVozRec('on'); pintaGrav();
    clearInterval(gravT);
    setGravT(setInterval(function(){
      if (!GRAV) return clearInterval(gravT);
      var secs = GRAV.segundos(), t = $('vozTempo');
      $('vozMic').style.setProperty('--lvl', gravNivel.toFixed(2));
      if (t) t.textContent = Math.floor(secs / 60) + ':' + String(Math.floor(secs % 60)).padStart(2, '0');
      if (secs >= VOZ_MAX_S) terminaFala();
    }, 120));
  }, function(err){
    setVozRec('off'); pintaGrav();
    $('fotoMsg').className = 'hint err'; $('fotoMsg').textContent = erroMicrofone(err);
    if (VOZ_CASA) $('vozDica').textContent = erroMicrofone(err);  // Na janela do Falar, o porquê fica à vista
  });
}
export function pararFala(semHist){ clearInterval(gravT); if (GRAV) GRAV.cancel(); setGRAV(null); if (vozRec === 'on' || vozRec === 'starting') setVozRec('off'); if (!semHist) gravForaHist(); }
function terminaFala(semHist){
  var g = GRAV; if (!g) return;
  clearInterval(gravT); setGRAV(null); if (!semHist) gravForaHist();
  var pcm = g.stop(), msg = $('fotoMsg');
  $('vozMic').style.setProperty('--lvl', '0');
  if (pcm.length < VOZ_TAXA * 0.4){ setVozRec('off'); pintaGrav(); msg.className = 'hint err'; msg.textContent = 'Não ouvi nada. Toque no microfone e fale.'; return; }
  setVozRec('enviando'); pintaGrav(); msg.textContent = '';
  var transcreve = MODO !== 'addon'
    ? new Promise(function(ok){ setTimeout(function(){ ok({texto:'Leite integral, 2 pacotes de café 500 g e detergente'}); }, 800); })
    : fetch('api/voz', {method:'POST', headers:{'Content-Type':'application/octet-stream'}, body:pcm.buffer})
      .then(function(r){ return lida(r, 'Não consegui transcrever. Tente de novo.'); });
  transcreve.then(function(r){
    var o = $('vozOuvido'); o.querySelector('span').textContent = '“' + r.texto + '”'; o.hidden = false;
    setVozRec('lendo'); pintaGrav();
    if (MODO !== 'addon'){
      setLeituraT(setTimeout(function(){ setVozRec('off'); $('vozBox').hidden = true; pintaGrav(); mostraLidos(exemploLeitura(r.texto)); if ($('fotoItens').children.length) msg.textContent += ' No Home Assistant, o seu assistente de voz transcreve e a IA separa os itens.'; }, 700));
      return;
    }
    return fetch('api/ler-lista', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({texto:r.texto, origem:'fala'})})
      .then(function(x){ return lida(x, 'Não consegui enviar. Tente de novo.'); })
      .then(function(j){ esperaLeitura(j.id, 0); });
  }).catch(function(err){ setVozRec('off'); pintaGrav(); msg.className = 'hint err'; msg.textContent = erroMsg(err); });
}
$('vozMic').addEventListener('click', function(){ if (vozRec === 'on'){ if (VOZ_CASA) prontoFala(); else terminaFala(); } else if (vozRec === 'off') comecaFala(); });
$('falarBtn').addEventListener('click', function(){ abreFala(); });
// ações do alto (Falar no celular e no computador; Adicionar item no computador). O Ler com IA saiu: ler foto ou mensagem é pelos quadrinhos do Novo
// item
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-acao]'); if (!b) return;
  var a = b.dataset.acao;
  if (a === 'falar') abreFala();
  else if (a === 'adicionar') adicionarAgora();
  else if (a === 'buscar'){ $('buscar').click(); }  // O Buscar ofertas do alto, no computador
  else if (a === 'chat'){ if (CHAT.aberto) fechaChat(); else abreChat(); }
  else if (a === 'agora'){ irPara('lista'); window.scrollTo(0, 0); } // O ícone e o nome do alto
});

// ===== Conversa com a IA: sobre a tela aberta ou qualquer assunto. A IA só sugere; cada ação acontece com um toque =====
export var KEY_CHAT = 'ofertas-bairro:chat', CHAT_MAX = 40, CHAT_TURNOS = 12, CHAT_VOZ_MAX_S = 60;
export var CHAT = {aberto:false, esperando:false, msgs:[], grav:null, gravT:null, voz:'off', arqs:[], fonte:'', envArqs:[], menu:false, rapidas:false, ed:null};
