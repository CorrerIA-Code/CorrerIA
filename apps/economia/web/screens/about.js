/* O Sobre e as Novidades da versão. */
import { aplicaDobras } from "../components/folds.js";
import { $, arr } from "../core/boot.js";
import { VERSAO } from "../core/navigation.js";
import { sobreApps, versoesHtml } from "../core/shared-html.js";
import { MODO } from "../core/state.js";
import { GITHUB, SOBRE_PORQUE, problemUrl } from "../shared/about.js";
import { desenhar, html, svg } from "../shared/lit.js";
import { precoJunto } from "./stores.js";

$('versaoTxt').textContent = VERSAO ? 'v' + VERSAO : 'exemplo';
var IC_SOBRE = {
  zap:svg`<path d="M15.914 4a1.5 1.5 0 0 0-2.474-1.561l-9 9A1.5 1.5 0 0 0 5.5 14h4.002a.5.5 0 0 1 .471.666L8.086 20a1.5 1.5 0 0 0 2.475 1.56l9-9A1.5 1.5 0 0 0 18.5 10h-3.997a.5.5 0 0 1-.472-.667z"/>`,
  hourglass:svg`<path d="M5 22h14"/><path d="M5 2h14"/><path d="M17 22v-4.172a2 2 0 0 0-.586-1.414L12 12l-4.414 4.414A2 2 0 0 0 7 17.828V22"/><path d="M7 2v4.172a2 2 0 0 0 .586 1.414L12 12l4.414-4.414A2 2 0 0 0 17 6.172V2"/>`,
  layers:svg`<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z"/><path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12"/><path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17"/>`,
  calendario:svg`<path d="M8 2v3"/><path d="M16 2v3"/><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M8 13h.01"/><path d="M12 13h.01"/><path d="M16 13h.01"/><path d="M8 17h.01"/><path d="M12 17h.01"/><path d="M16 17h.01"/>`,
  tarefas:svg`<path d="M13 5h8"/><path d="M13 12h8"/><path d="M13 19h8"/><path d="m3 17 2 2 4-4"/><path d="m3 7 2 2 4-4"/>`,
  carteira:svg`<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>`,
  pacote:svg`<path d="M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"/><path d="M12 22V12"/><path d="M3.29 7 12 12l8.71-5"/><path d="m7.5 4.27 9 5.15"/>`,
  recibo:svg`<path d="M12 17V7"/><path d="M16 8h-6a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H8"/><path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z"/>`,
  filme:svg`<path d="M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3Z"/><path d="m6.2 5.3 3.1 3.9"/><path d="m12.4 3.4 3.1 4"/><path d="M3 11h18v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>`,
  livro:svg`<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>`,
  conversa:svg`<path d="M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719"/>`,
  fora:svg`<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>`,
  megafone:svg`<path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>`,
  antes:svg`<rect width="20" height="5" x="2" y="3" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h2"/><path d="M20 8v11a2 2 0 0 1-2 2h-2"/><path d="m9 15 3-3 3 3"/><path d="M12 12v9"/>`
};
export var SOBRE = {este:'economia', versao:function(){ return VERSAO; }, icones:{'calendar-days':'calendario', 'list-checks':'tarefas', wallet:'carteira', package:'pacote', receipt:'recibo', 'book-open':'livro', clapperboard:'filme', chat:'conversa'},
  ic:function(k){ return '<span class="h-ic" aria-hidden="true">' + renderIconText(k) + '</span>'; }, fora:renderIconText('fora', ' class="sb-ext"')};
// o mesmo desenho em texto, para as partes comuns (o SOBRE, o versoesHtml)
function renderIconText(k, cls){ return '<svg' + (cls || '') + ' viewBox="0 0 24 24" aria-hidden="true">' + IC_SOBRE[k].strings[0] + '</svg>'; }
export function svgSobre(k){ return html`<svg viewBox="0 0 24 24" aria-hidden="true">${IC_SOBRE[k]}</svg>`; }
function linkFora(href, corpo, cls){ return html`<a class="${cls}" href="${href}" target="_blank" rel="noopener">${corpo}</a>`; }
function cabSobre(id, ic, t){ return html`<div class="sec-head"><h2 id="${id}"><span class="h-ic" aria-hidden="true">${svgSobre(ic)}</span>${t}</h2></div>`; }
var NOVIDADES = null;
function renderAbout(){
  desenhar(html`<div class="dobrar-linha"><button type="button" class="dobrar-tudo" data-cabecas=".panel.dobra > .sec-head .fold-btn" data-escopo="#mp-sobre" data-min="1" hidden></button></div><div
    class="sobre-topo"><span class="sb-raio" aria-hidden="true">${svgSobre('zap')}</span><h2
    class="sb-nome">Correr<span>IA</span> Code</h2><p class="sb-oque">desenvolvimento de softwares</p><p class="sb-lema">Feito na correria, rodado pela IA.</p></div>${
    NOVIDADES && NOVIDADES.length ? html`<section class="panel" id="novidades" aria-labelledby="h-novidades">${cabSobre('h-novidades', 'megafone', 'Novidades da versão')}<div
      >${versoesHtml(NOVIDADES, {todas:true, botao:'id="novAntes"', icone:renderIconText('antes')})}</div></section>` : ''}<section
    class="panel" id="por-que" aria-labelledby="h-porque">${cabSobre('h-porque', 'hourglass', 'Por que CorrerIA?')}<p
    class="sb-txt">${SOBRE_PORQUE}</p></section><section
    class="panel" id="os-apps" aria-labelledby="h-apps">${cabSobre('h-apps', 'layers', 'Os apps')}${
    sobreApps()}</section>${
    linkFora(problemUrl(), html`${svgSobre('fora')}Relatar problema`, 'ghost big sb-report')}${
    linkFora(GITHUB, html`${svgSobre('fora')}Meu GitHub`, 'btn sb-github')}`, $('mp-sobre'));
}
renderAbout();
/* Embaixo do cartão CorrerIA Code, o que o CHANGELOG.md diz da versão que está rodando (GET /api/novidades, o novidades.py) e, em Versões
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
