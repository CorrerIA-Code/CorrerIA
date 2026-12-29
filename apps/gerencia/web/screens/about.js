/* O Sobre e as Novidades da versão. */
import { quandoVoltar } from "../api/server.js";
import { ic, icTexto } from "../components/date-field.js";
import { maisCab, maisTela } from "../components/search.js";
import { VERSAO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { sobreApps, versoesHtml } from "../core/shared-html.js";
import { S } from "../core/state.js";
import { GITHUB, SOBRE_PORQUE, problemUrl } from "../shared/about.js";
import { html } from "../shared/lit.js";

export const SOBRE = { este: 'gerencia', versao: () => VERSAO, ic: k => `<span class="mais-ic" aria-hidden="true">${icTexto(k)}</span>`, fora: icTexto('external-link', 'sb-ext') };
const linkFora = (href, corpo, cls) => html`<a class="${cls}" href="${href}" target="_blank" rel="noopener">${corpo}</a>`;
/* O Novidades da versão, logo abaixo do cartão CorrerIA Code: o que o CHANGELOG.md diz da que está rodando (o novidades.py) e, numa linha que
   dobra, das cinco de antes. A tela pede quando abre o Sobre e guarda; sem versões, sem o cartão. Sem conexão, pede de novo na volta */
function carregarNovidades() {
  if (S.novidades) return;
  S.novidades = [];
  const doSobre = () => { if (maisTela() === 'sobre') render(); };
  api.novidades().then(r => { S.novidades = r.versoes || []; if (S.novidades.length) doSobre(); }, e => {
    if (e.semRede) quandoVoltar('novidades', () => { S.novidades = null; doSobre(); }); else S.novidades = null;
  });
}
function cardNovidades() {
  carregarNovidades();
  const V = S.novidades || [];
  return !V.length ? '' : html`<section class="card" id="novidades">${maisCab('megaphone', 'Novidades da versão')}${versoesHtml(V, { aberta: S.novAntes, botao: 'id="nov-antes" data-a="nov-antes"', icone: icTexto('archive-restore', 'ic-s') })}</section>`;
}
export function maisSobre() {
  return html`<div class="dobrar-linha"><button type="button" class="dobrar-tudo" data-cabecas=".card > .mais-head" data-escopo=".sb-pagina" data-min="1" hidden></button></div>
    <div class="sobre-topo">
      <span class="sb-raio" aria-hidden="true">${ic('zap')}</span>
      <h2 class="sb-nome">Correr<span>IA</span> Code</h2>
      <p class="sb-oque">desenvolvimento de softwares</p>
      <p class="sb-lema">Feito na correria, rodado pela IA.</p>
    </div>
    ${cardNovidades()}
    <section class="card" id="por-que">${maisCab('hourglass', 'Por que CorrerIA?')}
      <p class="sb-txt">${SOBRE_PORQUE}</p></section>
    <section class="card" id="os-apps">${maisCab('layers', 'Os apps')}
      ${sobreApps()}</section>
    ${linkFora(problemUrl(), html`${ic('external-link', 'ic-s')}Relatar problema`, 'btn larga sb-report')}
    ${linkFora(GITHUB, html`${ic('external-link', 'ic-s')}Meu GitHub`, 'btn pri larga sb-github')}`;
}
