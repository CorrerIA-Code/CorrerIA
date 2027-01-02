/* A avaliação do produto e a dica do amado. */
import { errorMsg, toast } from "../api/server.js";
import { shortWhen } from "../components/ai-usage.js";
import { ICO_NOTICE } from "../components/nav.js";
import { DLG, openDialog, dialogBody } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { MODE } from "../core/state.js";
import { norm } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, asText, html, intercalar, doMerge, nothing } from "../shared/lit.js";
import { ICO_LOVED } from "./benefits.js";
import { tasteButton, brandTaste } from "./brands.js";
import { iaOn } from "./settings-options.js";

/* A janela Avaliação. A IA (com a busca na web, no servidor) procura as avaliações do produto exato; a janela acompanha sozinha (o girando da
   família), mostra a média e quantas avaliações em cada fonte, 3 prós, 3 contras, os problemas que se repetem e uma linha contra o item de agora,
   tudo com o link de onde veio. Guardada 30 dias (Avaliar de novo pergunta outra vez); o Amar e o Odiar marcam no InventarIA, como no Escolher a
   marca. */
var AV_DIALOG = null;
export var ICO_STAR = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.STAR)}</svg>`;
var AV_COMP = {melhor:'Melhor que o de agora', igual:'Igual ao de agora', pior:'Pior que o de agora'};
export function rateButton(name, current){
  if (!iaOn() || !name) return '';
  return html`<button type="button" class="notice-btn only-ai" data-avaliar="${name}" data-avaliar-atual=${current && norm(current) !== norm(name) ? current : nothing}
    aria-label="${'Avaliar: ' + name}" title="Avaliar">${ICO_STAR}</button>`;
}
export function openRating(name, current){
  if (MODE !== 'addon'){ toast('Só no Home Assistant'); return; }
  if (!iaOn()) return;
  AV_DIALOG = {produto:name, atual:current && norm(current) !== norm(name) ? current : '', dado:{estado:'buscando'}, t:null};
  openDialog('Avaliação', 'h-lista', htmlReview(AV_DIALOG), ratingClick, true);
  draw(ICO_STAR, $('window-ic'));
  DLG.avaliacao = AV_DIALOG;
  DLG.aoFechar = function(){ if (AV_DIALOG) clearTimeout(AV_DIALOG.t); AV_DIALOG = null; };
  readTastesPg();
  asksRating(false);
}
function asksRating(again){
  var a = AV_DIALOG;
  if (!a) return;
  a.dado = {estado:'buscando'}; renderRating();
  fetch('api/avaliar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({produto:a.produto, atual:a.atual, de_novo:!!again})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || ''); return j; }); })
    .then(function(j){ if (AV_DIALOG !== a) return; a.dado = j; renderRating(); followsRating(); })
    .catch(function(e){ if (AV_DIALOG !== a) return; a.dado = {estado:'erro', msg:errorMsg(e)}; renderRating(); });
}
function followsRating(){
  var a = AV_DIALOG;
  if (!a) return;
  clearTimeout(a.t);
  if (a.dado.estado === 'buscando') a.t = setTimeout(readReview, 2500);
}
function readReview(){
  var a = AV_DIALOG;
  if (!a) return;
  fetch('api/avaliar?produto=' + encodeURIComponent(a.produto) + (a.atual ? '&atual=' + encodeURIComponent(a.atual) : ''), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    if (AV_DIALOG !== a || !j || !j.estado) return;
    a.dado = whileWaiting(j); renderRating(); followsRating();
  }).catch(function(){ followsRating(); });
}
// Quem esperava uma busca e ouve que não há nenhuma: o módulo reiniciou no meio
function whileWaiting(j){ return j.estado === 'novo' ? {estado:'erro', msg:'A busca parou no meio, porque o EconomIA reiniciou. Toque em Avaliar de novo.'} : j; }
export function renderRating(){
  var a = AV_DIALOG;
  if (!a || !DLG || DLG.avaliacao !== a) return;
  var f = document.activeElement, src = f && f.closest && f.closest('#window-body') ? (f.dataset.av ? '[data-av="' + f.dataset.av + '"]' : '') : '';
  dialogBody(htmlReview(a));
  var b = src && document.querySelector('#window-body ' + src);
  if (b) b.focus({preventScroll:true});
}
export function noteBR(n){ return String(Math.round(n * 10) / 10).replace('.', ','); }
export function qtyBR(n){ return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); }
function siteAv(u){ var m = /^https?:\/\/(?:www\.)?([^/:?#]+)/i.exec(u || ''); return m ? m[1] : 'fonte'; }
function reviewLink(x){ return html` <a class="notice-source" href="${x.link}" target="_blank" rel="noopener">${siteAv(x.link)}</a>`; }
function reviewBlock(cls, tit, xs){
  return arr(xs).length ? html`<div class="notice-block ${cls}"><b>${tit}</b><ul>${xs.map(function(x){ return html`<li>${x.texto}${reviewLink(x)}</li>`; })}</ul></div>` : '';
}
function tasteRating(name){
  var g = TASTES_PG && TASTES_PG.ligados ? TASTES_PG : null, isEqual = function(o){ return (o.tipo || 'produto') === 'produto' && norm(o.nome) === norm(name); };
  return g ? {nome:name, chave:'av', amado:arr(g.amados).filter(isEqual)[0], odiado:arr(g.odiados).filter(isEqual)[0]} : null;
}
function htmlReview(a){
  var j = a.dado || {}, advances = j.estado === 'buscando' || j.estado === 'novo', v = j.veredito, h = doMerge(html`<p class="notice-prod"><b>${a.produto}</b>${
    a.atual ? html`<small>Comparado com «${a.atual}», o item de agora</small>` : ''}</p>`);
  if (advances) h = doMerge(h, html`<p class="hint brand-moving" role="status"><svg class="brand-rotate" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.ROTATE_CW)}</svg><span>Procurando as avaliações de ${a.produto} na internet. Leva cerca de 1 minuto.</span></p>`);
  else if (j.estado === 'erro') h = doMerge(h, html`<p class="hint err" role="alert">${j.msg || 'A avaliação falhou. Tente de novo.'}</p>`);
  else {
    h = doMerge(h, j.erro ? html`<p class="hint err" role="status">${j.erro}</p>` : '');  // a última tentativa falhou: fica a guardada
    h = doMerge(h, j.nada ? html`<p class="hint">Não achei avaliações desse produto.</p>` : '');
    h = doMerge(h, (j.media != null) ? html`<p class="notice-average num">${ICO_STAR}<b>${noteBR(j.media)}</b><span>de 5${j.total ? ' · ' + qtyBR(j.total) + (j.total === 1 ? ' avaliação' : ' avaliações') : ''}</span></p>` : '');
    h = doMerge(h, arr(j.fontes).length ? html`<ul class="notice-sources num">${j.fontes.map(function(f){
      return html`<li><a href="${f.link}" target="_blank" rel="noopener"><b>${f.site}</b><span>${[f.nota != null ? noteBR(f.nota) + ' de 5' : '', f.avaliacoes ? qtyBR(f.avaliacoes) + (f.avaliacoes === 1 ? ' avaliação' : ' avaliações') : ''].filter(Boolean).join(' · ')}</span></a></li>`;
    })}</ul>` : '');
    h = doMerge(h, v ? html`<p class="notice-verdict ${v.comparado || ''}"><b>${AV_COMP[v.comparado] || 'Veredito'}:</b> ${v.texto}${reviewLink(v)}</p>` : '');
    h = doMerge(h, reviewBlock('pros', 'Prós', j.pros), reviewBlock('contras', 'Contras', j.contras), reviewBlock('warnings', 'Atenção: se repete', j.alertas));
    h = doMerge(h, j.em ? html`<p class="hint">Avaliado ${shortWhen(j.em)}.</p>` : '');
  }
  var l = tasteRating(a.produto);
  return html`<div class="brand-body">${h}<div class="row-form window-actions notice-actions"><button type="button" class="ghost big" data-av="de-novo" ?disabled=${advances}>Avaliar de novo</button>${
    l ? html`<span class="brand-tastes">${tasteButton(l, 'amei')}${tasteButton(l, 'odiei')}</span>` : ''}</div></div>`;
}
function ratingClick(e){
  var b = e.target.closest('button');
  if (!b || !AV_DIALOG) return;
  if (b.dataset.av === 'de-novo'){ asksRating(true); return; }
  if (b.dataset.gosto){ brandTaste(tasteRating(AV_DIALOG.produto), b.dataset.gosto, b); }
}
/* No Novo item, embaixo do campo, o amado que bate com o que se escreve (tocar usa o nome) e o aviso do odiado, em laranja. Os gostos vêm do
   /api/gostos (lidos de novo depois de 1 minuto, e na hora depois do Amar e do Odiar); nunca impedem de pôr. */
export var TASTES_PG = null, TASTES_AT = 0, tasteT = null;
export function setTASTESAT(v) { return (TASTES_AT = v); }
export function setTASTESPG(v) { return (TASTES_PG = v); }
export function readTastesPg(){
  if (MODE !== 'addon' || Date.now() - TASTES_AT < 60000) return;
  TASTES_AT = Date.now();
  fetch('api/gostos', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(g){ TASTES_PG = g; tasteHint(); renderRating(); }).catch(function(){ TASTES_AT = 0; });
}
function tasteWords(t){ return norm(t).split(' ').filter(function(w){ return w.length > 1 && !/^\d/.test(w); }).map(function(w){ return w.length > 3 ? w.replace(/s$/, '') : w; }); }
function tasteMatches(typed, name){  // o que se escreve está no nome (a última palavra pode estar pela metade), ou o nome inteiro está no que se escreve
  var d = tasteWords(typed), n = tasteWords(name);
  var inside = function(a, b, middle){ return a.length && a.every(function(w, i){ return b.some(function(x){ return x === w || (middle && i === a.length - 1 && w.length >= 3 && x.indexOf(w) === 0); }); }); };
  return inside(d, n, true) || inside(n, d, false);
}
export function tasteHint(){
  var p = $('add-taste'), t = $('new-item').value.trim(), g = TASTES_PG;
  var am = g && g.ligados && t.length >= 3 ? arr(g.amados).filter(function(a){ return norm(a.nome) !== norm(t) && tasteMatches(t, a.nome); }).slice(0, 2) : [];
  var od = g && g.ligados && t.length >= 3 ? arr(g.odiados).filter(function(o){ return tasteMatches(t, o.nome); })[0] : null;
  var h = '';
  h = doMerge(h, am.length ? html`<span class="gd-loved">${ICO_LOVED}<span>Vocês amam: ${intercalar(am.map(function(a){ return html`<button type="button" class="link" data-usar-gosto="${a.nome}">${a.nome}</button>`; }), ', ')}</span></span>` : '');
  h = doMerge(h, od ? html`<span class="gd-hated" role="status">${ICO_NOTICE}<span>Vocês marcaram ${od.tipo === 'marca' ? 'a marca ' + asText(od.nome) + ' como odiada' : asText(od.nome) + ' como odiado'}${od.porque ? ': ' + asText(od.porque) : ''}.</span></span>` : '');
  draw(h, p); p.hidden = !h;
}
$('new-item').addEventListener('input', function(){ clearTimeout(tasteT); tasteT = setTimeout(tasteHint, 250); });
$('addForm').addEventListener('submit', function(){ setTimeout(tasteHint, 0); });
$('add-taste').addEventListener('click', function(e){
  var b = e.target.closest('[data-usar-gosto]');
  if (!b) return;
  $('new-item').value = b.dataset.usarGosto; tasteHint();
  $('new-item').focus({preventScroll:true});
});
