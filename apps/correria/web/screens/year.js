/* O ano da casa. */
import { api } from "../api/server.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, cardAgain, toSee, came } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { rowTitle } from "../core/theme.js";
import { brandName } from "../shared/about.js";
import { asText, html, nothing, chunks } from "../shared/lit.js";
import { icApp } from "./home.js";
import { APP_ICON, brDay, screenTop } from "./more.js";
import { relClosed } from "./report.js";
import { brlYear } from "./settings.js";

export const currentYear = () => S.ano.qual || new Date().getFullYear();
function yearQuery() {
  const hex = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim();
  return new URLSearchParams({ ano: currentYear(), dinheiro: brlYear() ? '1' : '0', ...(/^#[0-9a-f]{6}$/i.test(hex) ? { cor: hex } : {}) }).toString();
}
export function loadYear(force) {
  const A = S.ano, qs = yearQuery();
  if (!force && A.qs === qs && (A.lendo || (A.dados && Date.now() - A.em < 600000))) return;
  A.qs = qs; A.lendo = true; came('ano');
  const end = () => { A.lendo = false; if (S.tela === 'ano') render(); };
  api.ano(qs).then(r => { if (A.qs === qs) { A.dados = toSee(r); A.em = Date.now(); if (r.antes) A.primeiro = Math.min(A.primeiro || r.ano, r.ano - 1); end(); } })
    .catch(err => { if (A.qs === qs) { WAS_MISSING.ano = err; end(); } });
}
const thousands = n => Number(n).toLocaleString('pt-BR');
function yearCard(c) {
  const row = (iconName, t, cls = '') => html`<li class=${cls || nothing}>${ic(iconName, 'ic-s')}<span>${t}</span></li>`, mx = Math.max(...c.meses);
  const ls = [...(c.campeao ? [row('calendar', `O mês campeão foi ${asText(c.campeao[0])}, com ${thousands(c.campeao[1])}.`)] : []), ...c.mais.map(t => row('check', t)),
    ...c.dinheiro.map(t => row('wallet', t)), ...(c.pessoas.length ? [row('users', c.pessoas.map(([n, v]) => `${asText(n)} ${thousands(v)}`).join(' · '))] : []),
    ...(c.desde && !c.desde.endsWith('-01-01') ? [row('clock', `Contado desde ${brDay(c.desde)}.`, 'weak')] : [])];
  return html`<section class="card year-c" data-app="${c.app}"><div class="rot"><span class="rot-ic">${ic(icApp(c.app))}</span><h2>${brandName(c.nome)}</h2></div>
      <p class="year-n"><b>${thousands(c.n)}</b> ${c.unidade}</p>
      ${c.meses.filter(Boolean).length > 1 ? html`<div class="year-m" aria-hidden="true">${c.meses.map((n, i) => html`<span><i style="height:${n ? Math.max(6, Math.round((n / mx) * 100)) : 0}%"></i><small>${'JFMAMJJASOND'[i]}</small></span>`)}</div>` : ''}
      ${ls.length ? html`<ul class="year-l">${ls}</ul>` : ''}</section>`;
}
export function yearScreen() {
  const A = S.ano, d = A.dados, which = currentYear(), today = new Date().getFullYear(), closed = relClosed();
  const years = Array.from({ length: today - Math.min(A.primeiro || today, which) + 1 }, (_, i) => today - i), has = d && d.apps.length;
  const val = [which, brlYear() && 'com os valores em dinheiro'].filter(Boolean).join(', '), pdf = html`${ic('baixar', 'ic-s')}Baixar PDF`;
  const chip = n => html`<button role="radio" aria-checked="${n === which}" class="chip${n === which ? ' on' : ''}" data-a="ano-qual" data-v="${n}">${ic('calendar', 'ic-s')}${n}</button>`;
  const filters = html`<div class="report-tools"><div class="upper-card"><div class="grouping${closed ? ' is-closed' : ''}"><button type="button" class="grouping-l" id="rel-filtros" tabindex="-1" data-a="rel-filtros" aria-expanded="${!closed}">${ic('sliders-horizontal', 'ic-s')}<span>Filtros</span>${closed ? html`<span class="grouping-val">· ${val}</span>` : ''}${ic('chev', 'ic-s arrow')}</button>
      ${closed ? '' : html`<div class="report-filter">${years.length > 1 ? html`<div class="form-field">${rowTitle('calendar', 'Ano')}<div class="chips-time" id="year-which" role="radiogroup" aria-label="Ano">${years.map(chip)}</div></div>` : ''}
        <button type="button" class="btn out report-sw" data-a="ano-reais" role="switch" aria-checked="${brlYear()}"><span class="report-sw-l">${ic('wallet', 'ic-s')}<span>Mostrar valores em dinheiro</span></span><span class="sw${brlYear() ? ' on' : ''}" aria-hidden="true"></span></button></div>`}</div></div>
      ${has ? html`<a class="btn pri" href="api/ano.pdf?${yearQuery()}" download="correria-ano-${which}.pdf">${pdf}</a>` : html`<button type="button" class="btn pri" disabled>${pdf}</button>`}</div>`;
  let body;
  if (WAS_MISSING.ano) body = cardAgain('ano');
  else if (!d) body = html`<section class="card"><p class="sr-only">Lendo o ano da casa…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:42%"></div><div class="skel-bar" style="width:92%"></div><div class="skel-bar" style="width:68%"></div></div></section>`;
  else {
    const nothingVal = d.vazios.length ? html`<p class="lead">Nada registrado em ${d.ano}: ${d.vazios.join(', ')}.</p>` : '', missing = chunks(d.faltam.map(t => html`<p class="lead">${t}</p>`));
    body = html`<header class="card report-header">${APP_ICON}<div class="report-header-t"><p class="report-app"><span class="sb-wm">Correr<span>IA</span></span> · os módulos na Conversa, no WhatsApp e em outras IAs</p>
        <h2 class="report-heading">O ano da casa</h2><p class="report-meta">${d.ano}</p></div></header>
        ${has ? html`<div class="now-grid" id="year-apps">${d.apps.map(yearCard)}</div>` : ''}${nothingVal || missing ? html`<section class="card" id="ano-falta">${nothingVal}${missing}</section>` : ''}
        <footer class="report-brand"><span class="report-bolt" aria-hidden="true">${ic('zap')}</span><span><b class="sb-wm">Correr<span>IA</span> Code</b><small>desenvolvimento de softwares</small></span></footer>`;
  }
  return chunks([screenTop('O ano da casa', 'Mais'), filters, body]);
}
