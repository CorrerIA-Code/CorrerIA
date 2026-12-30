/* O Sobre e as Novidades da versão. */
import { whenToReturn } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { moreHeader, moreSection } from "../components/search.js";
import { VERSION } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { GITHUB, ABOUT_WHY, problemUrl, aboutApps, versionsHtml } from "../shared/about.js";
import { html } from "../shared/lit.js";

export const ABOUT = { este: 'gerencia', versao: () => VERSION, ic: k => html`<span class="more-ic" aria-hidden="true">${ic(k)}</span>`, fora: ic('external-link', 'sb-ext') };
const externalLink = (href, body, cls) => html`<a class="${cls}" href="${href}" target="_blank" rel="noopener">${body}</a>`;
/* O Novidades da versão, logo abaixo do cartão CorrerIA Code: o que o CHANGELOG.md diz da que está rodando (o release_notes.py) e, numa linha que
   dobra, das cinco de antes. A tela pede quando abre o Sobre e guarda; sem versões, sem o cartão. Sem conexão, pede de novo na volta */
function loadNews() {
  if (S.novidades) return;
  S.novidades = [];
  const ofAbout = () => { if (moreSection() === 'sobre') render(); };
  api.novidades().then(r => { S.novidades = r.versoes || []; if (S.novidades.length) ofAbout(); }, e => {
    if (e.semRede) whenToReturn('novidades', () => { S.novidades = null; ofAbout(); }); else S.novidades = null;
  });
}
function newsCard() {
  loadNews();
  const V = S.novidades || [];
  return !V.length ? '' : html`<section class="card" id="novidades">${moreHeader('megaphone', 'Novidades da versão')}${versionsHtml(V, { aberta: S.novAntes, botao: { id: 'news-before', 'data-a': 'nov-antes' }, icone: ic('archive-restore', 'ic-s') })}</section>`;
}
export function moreAbout() {
  return html`<div class="fold-all-line"><button type="button" class="fold-all-button" data-cabecas=".card > .more-head" data-escopo=".sb-page" data-min="1" hidden></button></div>
    <div class="about-top">
      <span class="sb-bolt" aria-hidden="true">${ic('zap')}</span>
      <h2 class="sb-name">Correr<span>IA</span> Code</h2>
      <p class="sb-what">desenvolvimento de softwares</p>
      <p class="sb-motto">Feito na correria, rodado pela IA.</p>
    </div>
    ${newsCard()}
    <section class="card" id="por-que">${moreHeader('hourglass', 'Por que CorrerIA?')}
      <p class="sb-txt">${ABOUT_WHY}</p></section>
    <section class="card" id="os-apps">${moreHeader('layers', 'Os módulos')}
      ${aboutApps()}</section>
    ${externalLink(problemUrl(), html`${ic('external-link', 'ic-s')}Relatar problema`, 'btn is-wide sb-report')}
    ${externalLink(GITHUB, html`${ic('external-link', 'ic-s')}Meu GitHub`, 'btn pri is-wide sb-github')}`;
}
