/* Procurar na casa toda, as encomendas e guardar. */
import { api, askFor } from "../api/server.js";
import { ic } from "../components/icons.js";
import { mosaic } from "../components/mosaic.js";
import { WAS_MISSING, cardAgain, againNewsBadge, toSee, came } from "../components/news-badge.js";
import { applySearches, searchTxt, nothingFound } from "../components/search.js";
import { openScreen } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, foldAllBt, closeCards, label, rowTitle } from "../core/theme.js";
import { keyboard } from "../shared/keep-focus.js";
import { draw, html, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { withSearch } from "./add-menu.js";
import { ENC_GROUPS } from "./gov-emails.js";
import { icApp } from "./home.js";
import { screenTop } from "./more.js";
import { canTrack, followButton, isTrackingOn, trackingCredit, trackingHistory, trackingLines, trackingNotice } from "./parcel-tracking.js";
import { noAccent } from "./rounds.js";
import { shortWhen } from "./settings-house.js";

const procReady = () => noAccent(searchTxt('casa')).trim().length > 1;
export function procBody(e) {
  const P = S.proc;
  if (!procReady() || !P) return html`<p class="empty-text">Escreva o nome de uma coisa, de uma conta ou de um compromisso. Todos os módulos ligados respondem.</p>`;
  const row = x => { const inside = html`<span class="line-t"><b>${x.nome}</b>${x.diz ? html`<small>${x.diz}</small>` : ''}</span>`;
    return html`<li>${x.href ? html`<a class="line" data-a="abrir-app" href="${x.href}">${inside}${ic('chev', 'ic-s chev')}</a>` : html`<div class="line">${inside}</div>`}</li>`; };
  const apps = e.procurar.apps, missing = apps.filter(a => !P.de[a.app] || P.de[a.app].vez !== P.vez), mutedList = apps.filter(a => P.de[a.app] && P.de[a.app].vez === P.vez && P.de[a.app].erro);
  const cards = chunks(apps.map(a => {
    const r = P.de[a.app];
    if (!r || !r.itens.length) return '';
    const outside = r.total - r.itens.length;
    return html`<section class="card" data-proc="${a.app}">${hdr(icApp(a.nome), a.nome, html`<span class="find-n">${r.total}</span>`, 'proc-' + a.app, true)}<ul class="find-list">${r.itens.map(row)}</ul>
        ${outside > 0 ? html`<p class="tip-text">Mais ${outside} no ${a.nome}. Escreva mais uma palavra.</p>` : ''}${r.longe ? html`<p class="tip-text">Procurando nos outros anos…</p>` : r.faltou ? html`<p class="tip-text">O ${a.nome} demorou, e não vi todos os anos.</p>` : ''}</section>`;
  }));
  const isFar = apps.some(a => P.de[a.app] && P.de[a.app].vez === P.vez && P.de[a.app].longe);  // a resposta de todos os anos ainda vem
  const nothingVal = !missing.length && !cards && !mutedList.length && !isFar;
  return html`${cards ? html`<div class="now-grid">${cards}</div>` : ''}${missing.length || (isFar && !cards) ? html`<p class="empty-text">Procurando…</p>` : ''}${nothingVal ? html`<div class="card">${nothingFound('casa')}</div>` : ''}
      ${mutedList.length && !missing.length ? html`<section class="card"><p class="lead">${mutedList.map(a => a.nome).join(', ').replace(/, ([^,]+)$/, ' e $1')} não ${mutedList.length === 1 ? 'respondeu' : 'responderam'}.</p><div class="data-actions"><button class="btn out" data-a="proc-de-novo">${ic('refresh', 'ic-s')}Tentar de novo</button></div></section>` : ''}`;
}
// com o teclado do computador, já dá para escrever; no celular, o teclado só abre no toque
export function openSearch() {
  if (!withSearch(S.e)) return;
  if (S.tela !== 'procurar') { S.proc = null; openScreen('procurar'); }
  const i = document.getElementById('search-casa');
  if (i && keyboard()) i.focus({ preventScroll: true });
}
const renderFind = () => { const c = document.getElementById('find-body'); if (c && S.e) { draw(procBody(S.e), c); closeCards(c); applySearches(); mosaic(); } };
let procTimer = 0;
export function searchHome(already) {
  clearTimeout(procTimer);
  if (!procReady()) { S.proc = null; renderFind(); return; }
  const goes = () => {
    const text = searchTxt('casa').trim(), P = S.proc = { texto: text, vez: ((S.proc || {}).vez || 0) + 1, de: (S.proc || {}).de || {} }, occasion = P.vez;
    // o que já estava na tela fica até a resposta nova daquele app
    // primeiro, um ano para cada lado; parou de escrever, todos os anos
    const ask = (a, far) => api.post('procurar', { app: a.app, texto: text, ...(far ? { longe: true } : {}) }).catch(() => (far ? { ...S.proc.de[a.app], longe: false, faltou: true } : { itens: [], total: 0, erro: true })).then(r => {
      if (!S.proc || S.proc.vez !== occasion) return;
      S.proc.de[a.app] = { ...(far && r.erro ? { ...S.proc.de[a.app], longe: false, faltou: true } : far ? r : toSee(r)), vez: occasion };
      renderFind();
      if (r.longe && !far) setTimeout(() => S.proc && S.proc.vez === occasion && ask(a, true), 1200);
    });
    S.e.procurar.apps.forEach(a => ask(a));
    renderFind();
  };
  if (already) goes(); else procTimer = setTimeout(goes, 300);
}

export function parcelsScreen() {
  const E = S.enc, top = screenTop('Encomendas', 'Mais');
  if (!E) return chunks([top, WAS_MISSING.encomendas ? cardAgain('encomendas') : html`<p class="empty-text">Abrindo…</p>`]);
  const buttons = x => (x.grupo !== 'chegou' ? html`<button class="btn out small" data-a="enc-chegou" data-v="${x.id}">${ic('check', 'ic-s')}Chegou</button><button class="bt-icon small" data-a="enc-tirar" data-v="${x.id}" aria-label="Tirar ${x.nome} da lista" title="Tirar da lista">${ic('x', 'ic-s')}</button>`
    : html`${E.inventario && !x.guardado ? html`<button class="btn out small" data-a="enc-guardar" data-v="${x.id}">${ic('package', 'ic-s')}Guardar</button>` : ''}<button class="bt-icon small" data-a="enc-voltar" data-v="${x.id}" aria-label="${x.nome}: não chegou" title="Não chegou">${ic('rotate-ccw', 'ic-s')}</button>`);
  const row = x => html`<li data-enc="${x.id}"><span><b>${x.nome}</b><small class="${x.grupo === 'atrasada' ? 'error' : ''}">${x.frase}</small>${x.rastreio ? trackingLines(x) : html`<small>${x.de}${x.guardado ? ' · No InventarIA' : ''}</small>`}</span>${buttons(x)}${x.rastreio ? trackingHistory(x) : ''}</li>`;
  const cards = ENC_GROUPS.map(([g, iconName, name]) => { const L = E.itens.filter(x => x.grupo === g); return L.length ? html`<section class="card" id="enc-${g}">${hdr(iconName, name)}<ul class="zips">${L.map(row)}</ul></section>` : ''; });
  const openOnes = E.itens.some(x => x.grupo !== 'chegou'), stores = ((S.e.emails || {}).entregas || []).length;
  const how = canTrack(S.e) ? ' Toque em Acompanhar encomenda e cole o código.' : isTrackingOn(S.e) || stores ? '' : ' Escolha as lojas em Mais › Configurações › Integrações › Conta do Google.';
  return html`${top}${WAS_MISSING.encomendas ? cardAgain('encomendas') : ''}${trackingNotice(S.e)}${openOnes ? '' : html`<section class="card"><p class="empty-text">Nenhuma encomenda a caminho.${how}</p></section>`}
      ${cards.some(Boolean) ? chunks([foldAllBt('.card > .rot'), cards]) : ''}${followButton(S.e)}${E.itens.some(x => x.rastreio) ? trackingCredit() : ''}`;
}
export async function encChange(body, spoken, undo) {
  try {
    const r = await api.post('encomendas/mudar', body);
    S.enc = r; render();
    toast(spoken, undo ? { rotulo: 'Desfazer', fazer: () => encChange({ id: body.id, acao: undo }, 'Desfeito') } : undefined);
    return true;
  } catch (err) { toast(err.message); return false; }
}
export function openKeep(id) {
  const x = ((S.enc || {}).itens || []).find(i => i.id === id);
  if (!x) return;
  S.encG = { id, comodo: '', comodos: null }; S.form['enc-nome'] = x.nome === 'Encomenda' ? '' : x.nome; S.janela = 'enc-guardar';
  encRooms();
}
export const encRooms = () => { delete WAS_MISSING.enc_comodos; render(); return askFor('encomendas/comodos').then(r => { if (S.encG) S.encG.comodos = r.comodos; came('enc_comodos'); render(); }).catch(err => { WAS_MISSING.enc_comodos = err; render(); }); };
export function storeBody() {
  const G = S.encG;
  return html`<div class="form-field">${label('f-parcel-name', 'tag', 'Nome')}<input id="f-parcel-name" class="inp" type="text" data-f="enc-nome" .value=${valorVivo(S.form['enc-nome'] || '')} maxlength="200" autocomplete="off"></div>
      <div class="form-field" id="enc-comodos">${rowTitle('door-open', 'Cômodo')}${WAS_MISSING.enc_comodos ? againNewsBadge('enc_comodos') : !G.comodos ? html`<p class="empty-text">Abrindo…</p>` : !G.comodos.length ? html`<p class="empty-text">Nenhum cômodo no InventarIA.</p>`
      : html`<div class="chips-time" role="radiogroup" aria-label="Cômodo">${G.comodos.map(c => html`<button role="radio" aria-checked="${G.comodo === c.id}" class="chip${G.comodo === c.id ? ' on' : ''}" data-a="enc-comodo" data-v="${c.id}">${ic(c.id === 'Consumíveis' ? 'refresh' : 'casa', 'ic-s')}${c.nome}</button>`)}</div>`}</div>
      <div class="window-footer"><div class="data-actions two-cols"><button class="btn out" data-a="janela-fechar">${ic('x', 'ic-s')}Agora não</button><button class="btn pri" data-a="enc-guardar-ok" ?disabled=${G.indo}>${ic('check', 'ic-s')}${G.indo ? 'Guardando…' : 'Guardar'}</button></div></div>`;
}
// «hoje às 21:30», «amanhã às 06:00», «03/01 às 06:00»
export function whenG(iso) {
  const d = new Date(iso), tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  return (d.toDateString() === tomorrow.toDateString() ? `amanhã ${String(iso).slice(11, 16)}` : shortWhen(iso)).replace(' ', ' às ');
}
// Os blocos (e o tempo de troca de cada um) só valem com a Tela cheia ligada e o Quadro no painel
export const withBlocks = e => !!(e && e.painel && e.cheia && e.quadro && e.quadro.ligado && e.quadro.usar);
/* Nas Opções, só a chave; os quadros ficam em Mais › Quadros */
export const boardsOn = e => !!(e && e.quadro && e.quadro.disponivel && e.quadro.usar);
