/* O Sobre e as Novidades da versão. */
import { aplicaDobras } from "../components/folds.js";
import { $, arr } from "../core/boot.js";
import { VERSAO } from "../core/navigation.js";
import { MODO } from "../core/state.js";
import { GITHUB, SOBRE_PORQUE, problemUrl, sobreApps, versoesHtml } from "../shared/about.js";
import * as icons from "../shared/icon-set.js";
import { desenhar, desenhoSvg, html, nothing } from "../shared/lit.js";
import { precoJunto } from "./stores.js";

$('versaoTxt').textContent = VERSAO ? 'v' + VERSAO : 'exemplo';
var IC_SOBRE = {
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
export var SOBRE = {este:'economia', versao:function(){ return VERSAO; }, icones:{'calendar-days':'calendario', 'list-checks':'tarefas', wallet:'carteira', package:'pacote', receipt:'recibo', 'book-open':'livro', clapperboard:'filme', chat:'conversa'},
  ic:function(k){ return html`<span class="h-ic" aria-hidden="true">${svgSobre(k)}</span>`; }, fora:svgSobre('fora', 'sb-ext')};
export function svgSobre(k, cls){ return html`<svg class=${cls || nothing} viewBox="0 0 24 24" aria-hidden="true">${IC_SOBRE[k]}</svg>`; }
function linkFora(href, corpo, cls){ return html`<a class="${cls}" href="${href}" target="_blank" rel="noopener">${corpo}</a>`; }
function cabSobre(id, ic, t){ return html`<div class="sec-head"><h2 id="${id}"><span class="h-ic" aria-hidden="true">${svgSobre(ic)}</span>${t}</h2></div>`; }
var NOVIDADES = null;
function renderAbout(){
  desenhar(html`<div class="dobrar-linha"><button type="button" class="dobrar-tudo" data-cabecas=".panel.dobra > .sec-head .fold-btn" data-escopo="#mp-sobre" data-min="1" hidden></button></div><div
    class="sobre-topo"><span class="sb-raio" aria-hidden="true">${svgSobre('zap')}</span><h2
    class="sb-nome">Correr<span>IA</span> Code</h2><p class="sb-oque">desenvolvimento de softwares</p><p class="sb-lema">Feito na correria, rodado pela IA.</p></div>${
    NOVIDADES && NOVIDADES.length ? html`<section class="panel" id="novidades" aria-labelledby="h-novidades">${cabSobre('h-novidades', 'megafone', 'Novidades da versão')}<div
      >${versoesHtml(NOVIDADES, {todas:true, botao:{id:'novAntes'}, icone:svgSobre('antes')})}</div></section>` : ''}<section
    class="panel" id="por-que" aria-labelledby="h-porque">${cabSobre('h-porque', 'hourglass', 'Por que CorrerIA?')}<p
    class="sb-txt">${SOBRE_PORQUE}</p></section><section
    class="panel" id="os-apps" aria-labelledby="h-apps">${cabSobre('h-apps', 'layers', 'Os módulos')}${
    sobreApps()}</section>${
    linkFora(problemUrl(), html`${svgSobre('fora')}Relatar problema`, 'ghost big sb-report')}${
    linkFora(GITHUB, html`${svgSobre('fora')}Meu GitHub`, 'btn sb-github')}`, $('mp-sobre'));
}
renderAbout();
/* Embaixo do cartão CorrerIA Code, o que o CHANGELOG.md diz da versão que está rodando (GET /api/novidades, o release_notes.py) e, em Versões
   anteriores, as cinco de antes. Pedido uma vez, ao abrir o Sobre; sem versões (o exemplo, sem conexão), o cartão não aparece. */
export function carregaNovidades(){
  if (NOVIDADES || MODO !== 'addon') return;
  NOVIDADES = [];
  fetch('api/novidades', {cache:'no-store'}).then(function(r){ if (!r.ok) throw new Error(); return r.json(); }).then(function(j){
    NOVIDADES = arr(j.versoes).map(function(v){ return {versao:v.versao, itens:arr(v.itens).map(precoJunto)}; });
    if (!NOVIDADES.length) return;
    renderAbout(); aplicaDobras();
  }).catch(function(){ NOVIDADES = null; });  // sem resposta: pede de novo na próxima vez
}
$('mp-sobre').addEventListener('click', function(e){
  var b = e.target.closest('#novAntes'); if (!b) return;
  window.semPular.segurar(b);
  b.setAttribute('aria-expanded', String(!b.parentNode.classList.toggle('fechado')));
  window.semPular.acertar();
});
