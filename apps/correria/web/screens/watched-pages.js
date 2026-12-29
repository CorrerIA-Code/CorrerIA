/* As páginas vigiadas: o cartão das Configurações, a lista do Mais, a janela que põe uma e o que mudou em cada uma. */
import { acao, api, pedir, poeTira } from "../api/server.js";
import { $, ic } from "../components/icons.js";
import { FALTOU, cardDeNovo, junto, veio } from "../components/news-badge.js";
import { abrirTela } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab, dobrarTudoBt, rotulo, tituloLinha } from "../core/theme.js";
import { html, live, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { quandoG } from "./find-things.js";
import { topoTela } from "./more.js";
import { carregarRondas, digitado, quemRecebe } from "./settings-messages.js";

const FIELDS = ['pw-link', 'pw-name', 'pw-look'];
const TITLE = 'Páginas vigiadas';
const typed = id => String(S.num[id] || '').trim();
const choices = e => (e || {}).paginas || {};
export const hasWatchedPages = e => !!choices(e).ligado;

/* ---------- Configurações › Integrações › Vigiar páginas */
export function watchCard(e) {
  const C = choices(e), on = !!C.ligado, name = 'Avisar quando uma página mudar';
  if (on && S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; carregarRondas(); }  // com as pessoas do Quem recebe
  return html`<section class="card" id="watch-pages">${cab('eye', 'Vigiar páginas')}
      <div class="linha-sw"><div>${tituloLinha('eye', name)}<span>Cole o link de um produto, um edital ou uma notícia, e receba no celular o que mudou.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="pw-on" role="switch" aria-checked="${on}" aria-label="${name}"></button></div>
      ${on ? html`<div class="sub-op"><div class="sub-box">${quemRecebe({ para: C.recebe }, 'pw-person', 'pw-test', 'Escolha quem recebe.')}
        <span class="dica">A lista fica em Mais › Páginas vigiadas.${(e.leitor || {}).on ? '' : ' Para os sites que só aparecem num navegador, ligue também o Leitor de página.'}</span></div></div>` : ''}</section>`;
}

/* ---------- Mais › Páginas vigiadas */
export const loadWatchedPages = () => pedir('paginas').then(r => { S.pages = r; veio('paginas'); render(); }).catch(err => { FALTOU.paginas = err; render(); });
const GROUPS = [['espera', 'link', 'Para conferir'], ['mudou', 'bell', 'Mudaram'], ['erro', 'alert', 'Não abriram'], ['igual', 'check', 'Sem mudança']];
const often = p => (p.cada === 24 ? 'uma vez por dia' : `de ${p.cada} em ${p.cada} horas`);
const about = p => [p.grupo === 'mudou' && `Mudou ${quandoG(p.mudancas[0].em)}`, p.olhar && p.grupo !== 'espera' && `Olha: ${p.olhar}`, p.grupo !== 'espera' && often(p),
  p.conferida && `conferida ${quandoG(p.conferida)}`].filter(Boolean).join(' · ');
const sideBySide = (title, text) => (text ? html`<span class="t">${title}: ${junto(text.split('\n').join(' · '))}</span>` : '');

function history(p) {
  const busy = (S.pagesBusy || {})[p.id];
  return html`<details class="uso-ult trk-hist" data-v="${p.id}" ?open=${live(!!(S.trackOpen || {})[p.id])}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}O que mudou${p.mudancas.length ? ` (${p.mudancas.length})` : ''}</summary>
      ${p.mudancas.length ? html`<ul>${p.mudancas.map(m => html`<li><b>${quandoG(m.em)}</b><span class="t">${junto(m.frase)}</span>${sideBySide('Antes', m.antes)}${sideBySide('Agora', m.agora)}</li>`)}</ul>` : html`<p class="vazio">Nenhuma mudança até agora.</p>`}
      <button class="btn out op-testar" data-a="pw-check" data-v="${p.id}" ?disabled=${busy} aria-busy=${busy ? 'true' : nothing}>${ic('refresh', 'ic-s')}${busy ? 'Conferindo…' : 'Conferir agora'}</button></details>`;
}
function row(p) {
  const busy = (S.pagesBusy || {})[p.id], waits = p.grupo === 'espera';
  return html`<li data-page="${p.id}"><span><b>${p.nome}</b><small class="${p.grupo === 'erro' ? 'erro' : ''}">${junto(p.frase)}</small>${waits ? html`<small>${p.link}</small>` : ''}${about(p) ? html`<small>${about(p)}</small>` : ''}</span>
      ${waits ? html`<button class="btn out peq" data-a="pw-approve" data-v="${p.id}" ?disabled=${busy}>${ic('check', 'ic-s')}${busy ? 'Abrindo…' : 'Vigiar'}</button>`
    : html`<a class="btn out peq" href="${p.link}" target="_blank" rel="noopener noreferrer" aria-label="Abrir ${p.nome}">${ic('external-link', 'ic-s')}Abrir</a>`}
      <button class="bt-icone" data-a="pw-delete" data-v="${p.id}" aria-label="Apagar ${p.nome}" title="Apagar">${ic('trash', 'ic-s')}</button>${waits ? '' : history(p)}</li>`;
}
export function watchedPagesScreen() {
  const P = S.pages, top = topoTela(TITLE, 'Mais'), missing = FALTOU.paginas ? cardDeNovo('paginas') : '';
  if (!P) return pedacos([top, missing || html`<p class="vazio">Abrindo…</p>`]);
  const cards = GROUPS.map(([g, icon, name]) => { const L = P.itens.filter(p => p.grupo === g); return L.length ? html`<section class="card" id="pw-${g}">${cab(icon, name)}<ul class="zips">${L.map(row)}</ul></section>` : ''; });
  return html`${top}${missing}${P.itens.length ? pedacos([dobrarTudoBt('.card > .rot'), cards]) : html`<section class="card"><p class="vazio">Nenhuma página vigiada. Toque em Vigiar página e cole o link.</p></section>`}
      <div class="dados-acoes nova-fim"><button class="btn nova" data-a="pw-new">${ic('plus', 'ic-s')}Vigiar página</button></div>`;
}

/* ---------- a janela */
const chosen = () => S.num['pw-every'] || 'dia';
export const isNewPageDirty = () => S.janela === 'pw-new' && FIELDS.some(typed);
export function newPageBody() {
  const busy = !!S.pageAdding, field = (id, icon, name, hint, extra = {}) => html`<div class="campo">${rotulo(id, icon, name)}<input id="${id}" class="inp" type="text" data-escrito maxlength="${extra.max || 60}" inputmode="${extra.mode || 'text'}"
        aria-required=${extra.required ? 'true' : nothing} autocomplete="off" autocapitalize="${extra.mode ? 'none' : 'sentences'}" spellcheck="false" placeholder="${hint}" .value=${valorVivo(digitado(id, ''))}>${extra.tip ? html`<span class="dica">${extra.tip}</span>` : ''}</div>`;
  return html`${field('pw-link', 'link', 'Link', 'https://', { mode: 'url', max: 2000, required: true })}
      ${field('pw-name', 'tag', 'Nome', 'Cafeteira da cozinha')}
      ${field('pw-look', 'eye', 'O que olhar', 'o preço', { max: 80, tip: 'Como «o preço», «o estoque» ou «inscrições abertas»: só avisa quando isso mudar. Vazio, avisa qualquer texto que mude.' })}
      <div class="campo" id="pw-every">${tituloLinha('clock', 'Conferir')}<div class="chips-tempo" role="radiogroup" aria-label="Conferir">
        ${[['dia', 'Uma vez por dia', 'calendar'], ['6h', 'De 6 em 6 horas', 'clock']].map(([v, name, icon]) => html`<button role="radio" aria-checked="${chosen() === v}" class="chip${chosen() === v ? ' on' : ''}" data-a="pw-every" data-v="${v}">${ic(icon, 'ic-s')}${name}</button>`)}</div></div>
      <div class="jn-pe"><div class="dados-acoes dois outro-pe"><button class="btn out outro" data-a="pw-add-more" ?disabled=${busy}>${ic('plus', 'ic-s')}Adicionar e abrir outro</button>
        <button class="btn pri" data-a="pw-add" ?disabled=${busy} aria-busy=${busy ? 'true' : nothing}>${ic('plus', 'ic-s')}${busy ? 'Abrindo a página…' : 'Adicionar'}</button></div></div>`;
}
const clearNewPage = () => FIELDS.forEach(id => { delete S.num[id]; });
export function closeNewPage() { clearNewPage(); delete S.num['pw-every']; S.janela = null; }

async function addPage(another) {
  if (!typed('pw-link')) { toast('Cole o link da página.'); recusar($('#pw-link')); return; }
  S.pageAdding = true; render();
  let failed = '';
  try {
    S.pages = await api.post('paginas/adicionar', { link: typed('pw-link'), nome: typed('pw-name'), olhar: typed('pw-look'), cada: chosen() });
    if (another) clearNewPage(); else closeNewPage();
    toast(another ? 'Adicionado. Pode adicionar o próximo.' : junto(S.pages.dito));
  } catch (err) { failed = err.message; }
  S.pageAdding = false; render();
  if (failed) { toast(failed); recusar($('#pw-link')); }
}
/* Um pedido sobre uma página da lista: a lista nova, ou o aviso do que não deu. */
async function change(route, id) {
  S.pagesBusy = { ...S.pagesBusy, [id]: true }; render();
  let page = null;
  try {
    S.pages = await api.post('paginas/' + route, { id });
    page = S.pages.itens.find(p => p.id === id) || { nome: '' };
  } catch (err) { toast(err.message); }
  delete S.pagesBusy[id]; render();
  return page;
}

/* Os toques daqui: os data-a que começam por pw- */
export async function clickWatchedPages(a, el) {
  const id = el.dataset.v, C = choices(S.e);
  if (a === 'pw-open') { if (hasWatchedPages(S.e)) { abrirTela('paginas'); loadWatchedPages(); } }
  else if (a === 'pw-on') await acao('paginas/mudar', { ligado: !C.ligado }, `Vigiar páginas ${C.ligado ? 'desligado' : 'ligado'}`);
  else if (a === 'pw-person') await poeTira(id, () => choices(S.e).recebe, recebe => acao('paginas/mudar', { recebe }));
  else if (a === 'pw-test') { try { await api.post('paginas/testar', {}); toast('Aviso enviado para o seu celular.'); } catch (err) { toast(err.message); } }
  else if (a === 'pw-new') { closeNewPage(); S.janela = 'pw-new'; render(); }
  else if (a === 'pw-every') { S.num['pw-every'] = id; render(); }
  else if (a === 'pw-add' || a === 'pw-add-more') await addPage(a === 'pw-add-more');
  else if (a === 'pw-check') { const p = await change('conferir', id); if (p) toast(`${p.nome}: ${junto(p.frase)}`); }
  else if (a === 'pw-approve') { const p = await change('vigiar', id); if (p) toast(`Vigiando ${p.nome}`); }
  else if (a === 'pw-delete') { if (await change('apagar', id)) toast('Página apagada', { rotulo: 'Desfazer', fazer: () => change('trazer-de-volta', id) }); }
}
