/* O Sobre e as Novidades da versão. */
import { appliesFolds } from "../components/folds.js";
import { $, arr } from "../core/boot.js";
import { VERSION } from "../core/navigation.js";
import { MODE } from "../core/state.js";
import { GITHUB, ABOUT_WHY, problemUrl, aboutApps, versionsHtml } from "../shared/about.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, nothing } from "../shared/lit.js";
import { priceTogether } from "./stores.js";

$('version-txt').textContent = VERSION ? 'v' + VERSION : 'exemplo';
var IC_ABOUT = {
  zap:desenhoSvg(icons.ZAP),
  hourglass:desenhoSvg(icons.HOURGLASS),
  layers:desenhoSvg(icons.LAYERS),
  calendario:desenhoSvg(icons.CALENDAR_DAYS),
  tarefas:desenhoSvg(icons.LIST_CHECKS),
  carteira:desenhoSvg(icons.WALLET),
  pacote:desenhoSvg(icons.PACKAGE),
  recibo:desenhoSvg(icons.RECEIPT),
  filme:desenhoSvg(icons.CLAPPERBOARD),
  livro:desenhoSvg(icons.BOOK_OPEN),
  conversa:desenhoSvg(icons.MESSAGE_CIRCLE),
  fora:desenhoSvg(icons.EXTERNAL_LINK),
  megafone:desenhoSvg(icons.MEGAPHONE),
  antes:desenhoSvg(icons.ARCHIVE_RESTORE)
};
export var ABOUT = {este:'economia', versao:function(){ return VERSION; }, icones:{'calendar-days':'calendario', 'list-checks':'tarefas', wallet:'carteira', package:'pacote', receipt:'recibo', 'book-open':'livro', clapperboard:'filme', chat:'conversa'},
  ic:function(k){ return html`<span class="h-ic" aria-hidden="true">${svgOver(k)}</span>`; }, fora:svgOver('fora', 'sb-ext')};
export function svgOver(k, cls){ return html`<svg class=${cls || nothing} viewBox="0 0 24 24" aria-hidden="true">${IC_ABOUT[k]}</svg>`; }
function externalLink(href, body, cls){ return html`<a class="${cls}" href="${href}" target="_blank" rel="noopener">${body}</a>`; }
function aboutHdr(id, ic, t){ return html`<div class="sec-head"><h2 id="${id}"><span class="h-ic" aria-hidden="true">${svgOver(ic)}</span>${t}</h2></div>`; }
var NEWS_ITEMS = null;
function renderAbout(){
  draw(html`<div class="fold-all-line"><button type="button" class="fold-all-button" data-cabecas=".panel.fold > .sec-head .fold-btn" data-escopo="#mp-sobre" data-min="1" hidden></button></div><div
    class="about-top"><span class="sb-bolt" aria-hidden="true">${svgOver('zap')}</span><h2
    class="sb-name">Correr<span>IA</span> Code</h2><p class="sb-what">desenvolvimento de softwares</p><p class="sb-motto">Feito na correria, rodado pela IA.</p></div>${
    NEWS_ITEMS && NEWS_ITEMS.length ? html`<section class="panel" id="novidades" aria-labelledby="h-novidades">${aboutHdr('h-novidades', 'megafone', 'Novidades da versão')}<div
      >${versionsHtml(NEWS_ITEMS, {todas:true, botao:{id:'news-before-list'}, icone:svgOver('antes')})}</div></section>` : ''}<section
    class="panel" id="por-que" aria-labelledby="h-porque">${aboutHdr('h-porque', 'hourglass', 'Por que CorrerIA?')}<p
    class="sb-txt">${ABOUT_WHY}</p></section><section
    class="panel" id="os-apps" aria-labelledby="h-apps">${aboutHdr('h-apps', 'layers', 'Os módulos')}${
    aboutApps()}</section>${
    externalLink(problemUrl(), html`${svgOver('fora')}Relatar problema`, 'ghost big sb-report')}${
    externalLink(GITHUB, html`${svgOver('fora')}Meu GitHub`, 'btn sb-github')}`, $('mp-sobre'));
}
renderAbout();
/* Embaixo do cartão CorrerIA Code, o que o CHANGELOG.md diz da versão que está rodando (GET /api/novidades, o release_notes.py) e, em Versões
   anteriores, as cinco de antes. Pedido uma vez, ao abrir o Sobre; sem versões (o exemplo, sem conexão), o cartão não aparece. */
export function loadsNews(){
  if (NEWS_ITEMS || MODE !== 'addon') return;
  NEWS_ITEMS = [];
  fetch('api/novidades', {cache:'no-store'}).then(function(r){ if (!r.ok) throw new Error(); return r.json(); }).then(function(j){
    NEWS_ITEMS = arr(j.versoes).map(function(v){ return {versao:v.versao, itens:arr(v.itens).map(priceTogether)}; });
    if (!NEWS_ITEMS.length) return;
    renderAbout(); appliesFolds();
  }).catch(function(){ NEWS_ITEMS = null; });  // sem resposta: pede de novo na próxima vez
}
$('mp-sobre').addEventListener('click', function(e){
  var b = e.target.closest('#news-before-list'); if (!b) return;
  window.semPular.segurar(b);
  b.setAttribute('aria-expanded', String(!b.parentNode.classList.toggle('is-closed')));
  window.semPular.acertar();
});
