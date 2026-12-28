/* A avaliação do produto e a dica do amado. */
import { erroMsg, toast } from "../api/server.js";
import { quandoCurto } from "../components/ai-usage.js";
import { ICO_AVISO } from "../components/nav.js";
import { JN, abreJanela, corpoJanela } from "../components/window.js";
import { $, arr, esc } from "../core/boot.js";
import { MODO } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { ICO_AMADO } from "./benefits.js";
import { botaoGosto, marcaGosto } from "./brands.js";
import { iaOn } from "./settings-options.js";

/* A janela Avaliação. A IA (com a busca na web, no servidor) procura as avaliações do produto exato; a janela acompanha sozinha (o girando da
   família), mostra a média e quantas avaliações em cada fonte, 3 prós, 3 contras, os problemas que se repetem e uma linha contra o item de agora,
   tudo com o link de onde veio. Guardada 30 dias (Avaliar de novo pergunta outra vez); o Amar e o Odiar marcam no InventarIA, como no Escolher a
   marca. */
var AV_JN = null;
export var ICO_ESTRELA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.8l2.8 5.8 6.4.9-4.6 4.5 1.1 6.3L12 17.3l-5.7 3 1.1-6.3-4.6-4.5 6.4-.9z"/></svg>';
var AV_COMP = {melhor:'Melhor que o de agora', igual:'Igual ao de agora', pior:'Pior que o de agora'};
export function botaoAvaliar(nome, atual){
  if (!iaOn() || !nome) return '';
  return '<button type="button" class="av-btn so-ia" data-avaliar="' + esc(nome) + '"' + (atual && norm(atual) !== norm(nome) ? ' data-avaliar-atual="' + esc(atual) + '"' : '')
    + ' aria-label="' + esc('Avaliar: ' + nome) + '" title="Avaliar">' + ICO_ESTRELA + '</button>';
}
export function abreAvaliacao(nome, atual){
  if (MODO !== 'addon'){ toast('Só no Home Assistant'); return; }
  if (!iaOn()) return;
  AV_JN = {produto:nome, atual:atual && norm(atual) !== norm(nome) ? atual : '', dado:{estado:'buscando'}, t:null};
  abreJanela('Avaliação', 'h-lista', htmlAvaliacao(AV_JN), cliqueAvaliacao, true);
  $('jnIc').innerHTML = ICO_ESTRELA;
  JN.avaliacao = AV_JN;
  JN.aoFechar = function(){ if (AV_JN) clearTimeout(AV_JN.t); AV_JN = null; };
  lerGostosPg();
  pedeAvaliacao(false);
}
function pedeAvaliacao(deNovo){
  var a = AV_JN;
  if (!a) return;
  a.dado = {estado:'buscando'}; pintaAvaliacao();
  fetch('api/avaliar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({produto:a.produto, atual:a.atual, de_novo:!!deNovo})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || ''); return j; }); })
    .then(function(j){ if (AV_JN !== a) return; a.dado = j; pintaAvaliacao(); segueAvaliacao(); })
    .catch(function(e){ if (AV_JN !== a) return; a.dado = {estado:'erro', msg:erroMsg(e)}; pintaAvaliacao(); });
}
function segueAvaliacao(){
  var a = AV_JN;
  if (!a) return;
  clearTimeout(a.t);
  if (a.dado.estado === 'buscando') a.t = setTimeout(lerAvaliacao, 2500);
}
function lerAvaliacao(){
  var a = AV_JN;
  if (!a) return;
  fetch('api/avaliar?produto=' + encodeURIComponent(a.produto) + (a.atual ? '&atual=' + encodeURIComponent(a.atual) : ''), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    if (AV_JN !== a || !j || !j.estado) return;
    a.dado = j; pintaAvaliacao(); segueAvaliacao();
  }).catch(function(){ segueAvaliacao(); });
}
export function pintaAvaliacao(){
  var a = AV_JN;
  if (!a || !JN || JN.avaliacao !== a) return;
  var f = document.activeElement, de = f && f.closest && f.closest('#jnCorpo') ? (f.dataset.av ? '[data-av="' + f.dataset.av + '"]' : '') : '';
  corpoJanela(htmlAvaliacao(a));
  var b = de && document.querySelector('#jnCorpo ' + de);
  if (b) b.focus({preventScroll:true});
}
export function notaBR(n){ return String(Math.round(n * 10) / 10).replace('.', ','); }
export function qtdBR(n){ return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); }
function siteAv(u){ var m = /^https?:\/\/(?:www\.)?([^\/:?#]+)/i.exec(u || ''); return m ? m[1] : 'fonte'; }
function linkAv(x){ return ' <a class="av-fonte" href="' + esc(x.link) + '" target="_blank" rel="noopener">' + esc(siteAv(x.link)) + '</a>'; }
function blocoAv(cls, tit, xs){
  return arr(xs).length ? '<div class="av-bloco ' + cls + '"><b>' + tit + '</b><ul>' + xs.map(function(x){ return '<li>' + esc(x.texto) + linkAv(x) + '</li>'; }).join('') + '</ul></div>' : '';
}
function gostoAv(nome){
  var g = GOSTOS_PG && GOSTOS_PG.ligados ? GOSTOS_PG : null, igual = function(o){ return (o.tipo || 'produto') === 'produto' && norm(o.nome) === norm(nome); };
  return g ? {nome:nome, chave:'av', amado:arr(g.amados).filter(igual)[0], odiado:arr(g.odiados).filter(igual)[0]} : null;
}
function htmlAvaliacao(a){
  var j = a.dado || {}, anda = j.estado === 'buscando' || j.estado === 'novo', v = j.veredito, h = '<div class="marca-corpo"><p class="av-prod"><b>' + esc(a.produto) + '</b>'
    + (a.atual ? '<small>Comparado com «' + esc(a.atual) + '», o item de agora</small>' : '') + '</p>';
  if (anda) h += '<p class="hint marca-anda" role="status"><svg class="marca-gira" viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12a9 9 0 1 1-3-6.7"/><path d="M21 4v5h-5"/></svg><span>'
    + 'Procurando as avaliações de ' + esc(a.produto) + ' na internet. Leva cerca de 1 minuto.</span></p>';
  else if (j.estado === 'erro') h += '<p class="hint err" role="alert">' + esc(j.msg || 'A avaliação falhou. Tente de novo.') + '</p>';
  else {
    if (j.erro) h += '<p class="hint err" role="status">' + esc(j.erro) + '</p>';  // a última tentativa falhou: fica a guardada
    if (j.nada) h += '<p class="hint">Não achei avaliações desse produto.</p>';
    if (j.media != null) h += '<p class="av-media num">' + ICO_ESTRELA + '<b>' + notaBR(j.media) + '</b><span>de 5' + (j.total ? ' · ' + qtdBR(j.total) + (j.total === 1 ? ' avaliação' : ' avaliações') : '') + '</span></p>';
    if (arr(j.fontes).length) h += '<ul class="av-fontes num">' + j.fontes.map(function(f){
      return '<li><a href="' + esc(f.link) + '" target="_blank" rel="noopener"><b>' + esc(f.site) + '</b><span>' + [f.nota != null ? notaBR(f.nota) + ' de 5' : '', f.avaliacoes ? qtdBR(f.avaliacoes) + (f.avaliacoes === 1 ? ' avaliação' : ' avaliações') : ''].filter(Boolean).join(' · ') + '</span></a></li>';
    }).join('') + '</ul>';
    if (v) h += '<p class="av-veredito ' + esc(v.comparado || '') + '"><b>' + (AV_COMP[v.comparado] || 'Veredito') + ':</b> ' + esc(v.texto) + linkAv(v) + '</p>';
    h += blocoAv('pros', 'Prós', j.pros) + blocoAv('contras', 'Contras', j.contras) + blocoAv('alertas', 'Atenção: se repete', j.alertas);
    if (j.em) h += '<p class="hint">Avaliado ' + esc(quandoCurto(j.em)) + '.</p>';
  }
  var l = gostoAv(a.produto);
  return h + '<div class="row-form jn-acoes av-acoes"><button type="button" class="ghost big" data-av="de-novo"' + (anda ? ' disabled' : '') + '>Avaliar de novo</button>'
    + (l ? '<span class="marca-gostos">' + botaoGosto(l, 'amei') + botaoGosto(l, 'odiei') + '</span>' : '') + '</div></div>';
}
function cliqueAvaliacao(e){
  var b = e.target.closest('button');
  if (!b || !AV_JN) return;
  if (b.dataset.av === 'de-novo'){ pedeAvaliacao(true); return; }
  if (b.dataset.gosto){ marcaGosto(gostoAv(AV_JN.produto), b.dataset.gosto, b); }
}
/* No Novo item, embaixo do campo, o amado que bate com o que se escreve (tocar usa o nome) e o aviso do odiado, em laranja. Os gostos vêm do
   /api/gostos (lidos de novo depois de 1 minuto, e na hora depois do Amar e do Odiar); nunca impedem de pôr. */
export var GOSTOS_PG = null, GOSTOS_EM = 0, gostoT = null;
export function setGOSTOS_EM(v) { return (GOSTOS_EM = v); }
export function setGOSTOS_PG(v) { return (GOSTOS_PG = v); }
export function lerGostosPg(){
  if (MODO !== 'addon' || Date.now() - GOSTOS_EM < 60000) return;
  GOSTOS_EM = Date.now();
  fetch('api/gostos', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(g){ GOSTOS_PG = g; dicaGosto(); pintaAvaliacao(); }).catch(function(){ GOSTOS_EM = 0; });
}
function palavrasGosto(t){ return norm(t).split(' ').filter(function(w){ return w.length > 1 && !/^\d/.test(w); }).map(function(w){ return w.length > 3 ? w.replace(/s$/, '') : w; }); }
function gostoBate(digitado, nome){  // o que se escreve está no nome (a última palavra pode estar pela metade), ou o nome inteiro está no que se escreve
  var d = palavrasGosto(digitado), n = palavrasGosto(nome);
  var dentro = function(a, b, meio){ return a.length && a.every(function(w, i){ return b.some(function(x){ return x === w || (meio && i === a.length - 1 && w.length >= 3 && x.indexOf(w) === 0); }); }); };
  return dentro(d, n, true) || dentro(n, d, false);
}
export function dicaGosto(){
  var p = $('addGosto'), t = $('novoItem').value.trim(), g = GOSTOS_PG;
  var am = g && g.ligados && t.length >= 3 ? arr(g.amados).filter(function(a){ return norm(a.nome) !== norm(t) && gostoBate(t, a.nome); }).slice(0, 2) : [];
  var od = g && g.ligados && t.length >= 3 ? arr(g.odiados).filter(function(o){ return gostoBate(t, o.nome); })[0] : null;
  var h = '';
  if (am.length) h += '<span class="gd-amado">' + ICO_AMADO + '<span>Vocês amam: ' + am.map(function(a){ return '<button type="button" class="link" data-usar-gosto="' + esc(a.nome) + '">' + esc(a.nome) + '</button>'; }).join(', ') + '</span></span>';
  if (od) h += '<span class="gd-odiado" role="status">' + ICO_AVISO + '<span>Vocês marcaram ' + (od.tipo === 'marca' ? 'a marca ' + esc(od.nome) + ' como odiada' : esc(od.nome) + ' como odiado') + (od.porque ? ': ' + esc(od.porque) : '') + '.</span></span>';
  p.innerHTML = h; p.hidden = !h;
}
$('novoItem').addEventListener('input', function(){ clearTimeout(gostoT); gostoT = setTimeout(dicaGosto, 250); });
$('addForm').addEventListener('submit', function(){ setTimeout(dicaGosto, 0); });
$('addGosto').addEventListener('click', function(e){
  var b = e.target.closest('[data-usar-gosto]');
  if (!b) return;
  $('novoItem').value = b.dataset.usarGosto; dicaGosto();
  $('novoItem').focus({preventScroll:true});
});
