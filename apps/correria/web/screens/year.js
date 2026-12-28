/* O ano da casa. */
import { api } from "../api/server.js";
import { esc, ic } from "../components/icons.js";
import { FALTOU, cardDeNovo, paraVer, veio } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { tituloLinha } from "../core/theme.js";
import { marcaNome } from "../shared/about.js";
import { icApp } from "./home.js";
import { ICONE_APP, diaBR, topoTela } from "./more.js";
import { relFechado } from "./report.js";
import { anoReais } from "./settings.js";

export const anoAgora = () => S.ano.qual || new Date().getFullYear();
function anoQuery() {
  const hex = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim();
  return new URLSearchParams({ ano: anoAgora(), dinheiro: anoReais() ? '1' : '0', ...(/^#[0-9a-f]{6}$/i.test(hex) ? { cor: hex } : {}) }).toString();
}
export function carregarAno(forcar) {
  const A = S.ano, qs = anoQuery();
  if (!forcar && A.qs === qs && (A.lendo || (A.dados && Date.now() - A.em < 600000))) return;
  A.qs = qs; A.lendo = true; veio('ano');
  const fim = () => { A.lendo = false; if (S.tela === 'ano') render(); };
  api.ano(qs).then(r => { if (A.qs === qs) { A.dados = paraVer(r); A.em = Date.now(); if (r.antes) A.primeiro = Math.min(A.primeiro || r.ano, r.ano - 1); fim(); } })
    .catch(err => { if (A.qs === qs) { FALTOU.ano = err; fim(); } });
}
const milhar = n => Number(n).toLocaleString('pt-BR');
function cardAno(c) {
  const linha = (icone, t, cls = '') => `<li${cls ? ` class="${cls}"` : ''}>${ic(icone, 'ic-s')}<span>${t}</span></li>`, mx = Math.max(...c.meses);
  const ls = [...(c.campeao ? [linha('calendar', `O mês campeão foi ${esc(c.campeao[0])}, com ${milhar(c.campeao[1])}.`)] : []), ...c.mais.map(t => linha('check', esc(t))),
    ...c.dinheiro.map(t => linha('wallet', esc(t))), ...(c.pessoas.length ? [linha('users', c.pessoas.map(([n, v]) => `${esc(n)} ${milhar(v)}`).join(' · '))] : []),
    ...(c.desde && !c.desde.endsWith('-01-01') ? [linha('clock', `Contado desde ${diaBR(c.desde)}.`, 'fraca')] : [])];
  return `<section class="card ano-c" data-app="${esc(c.app)}"><div class="rot"><span class="rot-ic">${ic(icApp(c.app))}</span><h2>${marcaNome(c.nome)}</h2></div>
      <p class="ano-n"><b>${milhar(c.n)}</b> ${esc(c.unidade)}</p>
      ${c.meses.filter(Boolean).length > 1 ? `<div class="ano-m" aria-hidden="true">${c.meses.map((n, i) => `<span><i style="height:${n ? Math.max(6, Math.round((n / mx) * 100)) : 0}%"></i><small>${'JFMAMJJASOND'[i]}</small></span>`).join('')}</div>` : ''}
      ${ls.length ? `<ul class="ano-l">${ls.join('')}</ul>` : ''}</section>`;
}
export function telaAno() {
  const A = S.ano, d = A.dados, qual = anoAgora(), hoje = new Date().getFullYear(), fechado = relFechado();
  const anos = Array.from({ length: hoje - Math.min(A.primeiro || hoje, qual) + 1 }, (_, i) => hoje - i), tem = d && d.apps.length;
  const val = [qual, anoReais() && 'com os valores em dinheiro'].filter(Boolean).join(', '), pdf = ic('baixar', 'ic-s') + 'Baixar PDF';
  const chip = n => `<button role="radio" aria-checked="${n === qual}" class="chip${n === qual ? ' on' : ''}" data-a="ano-qual" data-v="${n}">${ic('calendar', 'ic-s')}${n}</button>`;
  const filtros = `<div class="rel-tools"><div class="alto-card"><div class="agrupar${fechado ? ' fechado' : ''}"><button type="button" class="agrupar-l" id="rel-filtros" tabindex="-1" data-a="rel-filtros" aria-expanded="${!fechado}">${ic('sliders-horizontal', 'ic-s')}<span>Filtros</span>${fechado ? `<span class="agrupar-val">· ${esc(val)}</span>` : ''}${ic('chev', 'ic-s seta')}</button>
      ${fechado ? '' : `<div class="rel-fil">${anos.length > 1 ? `<div class="campo">${tituloLinha('calendar', 'Ano')}<div class="chips-tempo" id="ano-quais" role="radiogroup" aria-label="Ano">${anos.map(chip).join('')}</div></div>` : ''}
        <button type="button" class="btn out rel-sw" data-a="ano-reais" role="switch" aria-checked="${anoReais()}"><span class="rel-sw-l">${ic('wallet', 'ic-s')}<span>Mostrar valores em dinheiro</span></span><span class="sw${anoReais() ? ' on' : ''}" aria-hidden="true"></span></button></div>`}</div></div>
      ${tem ? `<a class="btn pri" href="api/ano.pdf?${esc(anoQuery())}" download="correria-ano-${qual}.pdf">${pdf}</a>` : `<button type="button" class="btn pri" disabled>${pdf}</button>`}</div>`;
  let corpo;
  if (FALTOU.ano) corpo = cardDeNovo('ano');
  else if (!d) corpo = '<section class="card"><p class="sr-only">Lendo o ano da casa…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:42%"></div><div class="skel-bar" style="width:92%"></div><div class="skel-bar" style="width:68%"></div></div></section>';
  else {
    const nada = d.vazios.length ? `<p class="lead">Nada registrado em ${d.ano}: ${esc(d.vazios.join(', '))}.</p>` : '', falta = d.faltam.map(t => `<p class="lead">${esc(t)}</p>`).join('');
    corpo = `<header class="card rel-cab">${ICONE_APP}<div class="rel-cab-t"><p class="rel-app"><span class="sb-wm">Correr<span>IA</span></span> · os apps na Conversa, no WhatsApp e em outras IAs</p>
        <h2 class="rel-tit">O ano da casa</h2><p class="rel-meta">${d.ano}</p></div></header>
        ${tem ? `<div class="ag-grade" id="ano-apps">${d.apps.map(cardAno).join('')}</div>` : ''}${nada || falta ? `<section class="card" id="ano-falta">${nada}${falta}</section>` : ''}
        <footer class="rel-marca"><span class="rel-raio" aria-hidden="true">${ic('zap')}</span><span><b class="sb-wm">Correr<span>IA</span> Code</b><small>desenvolvimento de softwares</small></span></footer>`;
    if (A.lendo) corpo = corpo.replace(/<(header|section|footer) class="/g, '<$1 aria-busy="true" class="lendo ');
  }
  return `${topoTela('O ano da casa', 'Mais')}${filtros}${corpo}`;
}
