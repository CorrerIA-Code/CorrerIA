/* Configurações › Opções e Aparência. */
import { stashes } from "../components/fields.js";
import { card, lbl } from "../components/header.js";
import { $, ic } from "../components/icons.js";
import { render } from "../core/render.js";
import { S, api, isTV } from "../core/state.js";
import { currentColor } from "../core/theme.js";
import { togetherList, enabled, pickPerson } from "../helpers/format.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { attrs, html, doMerge, live, chunks, valorVivo } from "../shared/lit.js";
import { PALETTE } from "../shared/palette.js";
import { toast } from "../shared/toast.js";
import { freeOptions } from "./free-games.js";
import { MISSING, missingHtml, wasMissing } from "./home.js";
import { NEWS_ITEM_HOURS } from "./more.js";
import { streamOn, hasStream } from "./search.js";

// Opções › Novidades dos jogos: a chave (só com o Usar IA e os Jogos ligados) e, embaixo dela, o Conferir a cada e o Horário, lado a lado, e o
// Avisar no celular, com o Avisar de, o Quem recebe (um botão por pessoa) e o Testar no meu celular
/* O Conferir a cada (das Novidades dos jogos e do Menor preço) em botões, com o Outro no fim. Marcado, o número de dias abre logo embaixo; o
   guardado só muda com um número que vale (ao sair do campo, no Enter ou um instante depois da última tecla) ou com o toque numa das prontas. O que
   está guardado e não é uma delas abre com o Outro marcado */
const EACH = {
  nov_cada: [[0, 'Só quando eu pedir'], [1, 'Todo dia'], [3, 'A cada 3 dias'], [7, 'Toda semana'], [15, 'A cada 15 dias'], [30, 'Todo mês']],
  pre_cada: [[0, 'Só quando eu pedir'], [1, 'Todo dia'], [3, 'A cada 3 dias'], [7, 'Toda semana']],
};
export const EVERY_LIMIT = 365, eachT = {};
const eachName = (k, n) => (EACH[k].find(x => x[0] === n) || [n, `A cada ${n} dias`])[1];
const eachValid = t => (/^\d{1,3}$/.test(t) && +t >= 1 && +t <= EVERY_LIMIT ? +t : 0);
export function everyField(k) {
  const n = S.e.ajustes[k], ab = S.cada[k], other = !!ab || !EACH[k].some(x => x[0] === n), txt = ab ? ab.txt : String(n), error = !!(ab && ab.erro);
  const bt = (v, name, i, on) => html`<button type="button" class="choice${on ? ' on' : ''}" data-a="cada" data-k="${k}" data-v="${v}" aria-pressed="${on}">${ic(i, 'ic-s')}${name}</button>`;
  return html`<div class="form-field">${lbl('refresh', 'Conferir a cada')}<div class="choices every${EACH[k].length > 5 ? ' c4' : ''}" role="group" aria-label="Conferir a cada">${EACH[k].map(([v, name]) => bt(v, name, v ? 'calendar' : 'hand', !other && v === n))}${bt('outro', 'Outro', 'pencil', other)}</div>${!other ? '' : html`
      <div class="page-sel"><span aria-hidden="true">A cada</span><input class="inp" id="every-${k}" data-cada="${k}" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="3" autocomplete="off" enterkeyhint="done" .value=${valorVivo(txt)} placeholder="10" aria-label="A cada quantos dias" aria-describedby="every-${k}-error" ${attrs({ 'aria-invalid': error ? 'true' : null })}><span aria-hidden="true" .textContent=${live(txt === '1' ? 'dia' : 'dias')}></span></div>
      <p class="status error" id="every-${k}-error" role="alert" ?hidden=${live(!error)}>De 1 a ${EVERY_LIMIT} dias.</p>`}</div>`;
}
// escrevendo: só os números entram, e fora da faixa a frase aparece na hora (sem desenhar a tela, que tiraria o campo da mão)
export function eachWrote(c) {
  const k = c.dataset.cada, so = c.value.replace(/\D/g, '');
  if (c.value !== so) c.value = so;
  S.cada[k] = { txt: so, escreveu: true };
  eachError(k, !!so && !eachValid(so));
  c.nextElementSibling.textContent = so === '1' ? 'dia' : 'dias';
  clearTimeout(eachT[k]);
  if (eachValid(so)) eachT[k] = setTimeout(() => eachWrite(k), 800);
}
function eachError(k, error) {
  const c = $('#every-' + k);
  S.cada[k].erro = error;
  if (!c) return;
  if (error) c.setAttribute('aria-invalid', 'true'); else c.removeAttribute('aria-invalid');
  $(`#every-${k}-error`).hidden = !error;
}
// fim: a pessoa saiu do campo; um número que é uma das prontas fecha o Outro e marca a pronta. Sem escrever nada, o Outro
// continua aberto (até ela sair da tela)
export async function eachWrite(k, end) {
  const ab = S.cada[k], n = ab ? eachValid(ab.txt) : 0;
  clearTimeout(eachT[k]);
  if (!ab) return;
  if (!n || !ab.escreveu) { if (!$('#every-' + k)) delete S.cada[k]; else if (ab.escreveu) eachError(k, true); return; }
  try {
    if (n !== S.e.ajustes[k]) { S.e.ajustes = (await api.post('ajustes', { [k]: n })).ajustes; toast(`Conferir ${eachName(k, n).toLowerCase()}.`); }
    if (end && S.cada[k] === ab) delete S.cada[k];
    render();
  } catch (err) { toast(err.message); }
}
// O aviso no dia em que sai algo da lista, com o Horário e o Quem recebe dos outros avisos
function leavingCard() {
  const a = S.e.ajustes, one = [['serie', 'um episódio'], ['filme', 'um filme'], ['jogo', 'um jogo']].filter(([k]) => a.tipos[k]).map(x => x[1]);
  const fromSaga = stashes() && togetherList([a.tipos.filme && 'filmes', a.tipos.jogo && 'jogos'].filter(Boolean)), outside = (a.sagas_fora || []).filter(x => a.tipos[x.tipo]);
  const saga = !fromSaga ? '' : html`<div class="line-sw"><div><b>${ic('layers', 'ic-s')}Continuações</b><span>O Agora mostra a parte nova dos ${fromSaga} que a casa já ${a.tipos.filme ? 'viu' : 'jogou'}.${a.sagas && a.sai_aviso ? ' O celular avisa quando ela ganha data.' : ''}</span></div>
      <button class="sw${a.sagas ? ' on' : ''}" data-a="aj" data-k="sagas" role="switch" aria-checked="${!!a.sagas}" aria-label="Continuações"></button></div>${a.sagas && outside.length ? html`<div class="sub-box"><div class="form-field">${lbl('layers', 'Sem acompanhar')}<div class="choices">${outside.map(x => html`<button class="choice" data-a="saga-voltar" data-t="${x.tipo}" data-id="${x.id}" aria-label="Voltar a acompanhar ${x.nome}">${ic('back', 'ic-s')}${x.nome}</button>`)}</div></div></div>` : ''}`;
  return !one.length ? '' : card('sai', 'ticket', 'O que sai', html`<div class="line-sw"><div><b>${ic('bell', 'ic-s')}Avisar no celular</b><span>Um aviso no dia em que sai ${togetherList(one, 'ou')} da lista.</span></div>
      <button class="sw${a.sai_aviso ? ' on' : ''}" data-a="aj" data-k="sai_aviso" role="switch" aria-checked="${!!a.sai_aviso}" aria-label="Avisar no celular"></button></div>${!a.sai_aviso ? '' : html`
      <div class="sub-box"><div class="form-field">${lbl('clock', 'Horário', 'sai-hora')}<select class="inp select" id="sai-hora" data-ic="clock">${NEWS_ITEM_HOURS.map(x => html`<option value="${x}" .selected=${live(x === a.sai_hora)}>${x}</option>`)}</select></div>${whoGets('sai')}</div>`}${saga}`);
}
/* Os logins do Home Assistant que abrem o OdisseIA. Só quem administra vê e muda, e entra sempre. O servidor confere cada pedido (o access_control.py) */
function accessCard() {
  const A = S.acesso;
  if (!manages() || (A && !A.administra)) return '';
  if (!A && !MISSING.has('acesso')) loadAccess();
  const bt = (a, v, on, i, n, extra = null) => html`<button class="choice${on ? ' on' : ''}" data-a="${a}" data-v="${v}" aria-pressed="${on}" ${attrs(extra)}>${ic(i, 'ic-s')}${n}</button>`;
  return card('quem-abre', 'lock', 'Quem abre este módulo', !A ? (MISSING.has('acesso') ? missingHtml('acesso') : html`<p class="empty-text">Procurando os logins da casa…</p>`)
    : html`<div class="choices" role="group" aria-label="Quem abre este módulo">${bt('acesso-todos', '1', A.todos, 'users', 'Todos da casa')}${bt('acesso-todos', '', !A.todos, 'user', 'Só alguns')}</div>${A.todos ? '' : html`
      <div class="sub-box"><div class="form-field">${lbl('users', 'Quem pode abrir')}<div class="choices" role="group" aria-label="Quem pode abrir">${A.logins.map(u => bt('acesso-quem', u.id, u.pode, u.admin ? 'lock' : 'user', u.nome, u.admin ? { disabled: true } : null))}</div>
        <p class="note-text">Quem administra sempre abre. Os outros veem só um aviso, sem nenhum dado.</p></div></div>`}`);
}
function loadAccess() {
  if (S.acessoPedido) return;
  S.acessoPedido = api.get('acesso').then(r => { S.acesso = r; }, e => wasMissing('acesso', e, loadAccess)).then(() => { S.acessoPedido = null; render(); });
}
export const writeAccess = c => api.post('acesso', c);
/* Os Streamings da casa. Os que o GerencIA diz que a casa assina já vêm marcados, com o nome dele no botão; os conhecidos do Brasil e os dos títulos
   da casa ficam todos à vista */
function streamingsCard() {
  if (!enabled().some(isTV)) return '';
  const a = S.e.ajustes, ger = a.servicos_gerencia || [];
  const bt = n => { const on = streamOn(n); return html`<button class="choice${on ? ' on' : ''}" data-a="streaming" data-v="${n}" aria-pressed="${on}">${ic(on ? 'check' : 'tv', 'ic-s')}${n}${ger.includes(n) ? html` <small>GerencIA</small>` : ''}</button>`; };
  return card('streamings', 'tv', 'Streamings da casa', html`<p class="lead">Marque os que a casa assina: O que ver hoje sorteia só o que está neles.</p>
      <div class="choices c4" role="group" aria-label="Streamings da casa">${(S.e.streamings || []).map(bt)}</div>${!hasStream() ? '' : html`
      <div class="line-sw"><div><b>${ic('bell', 'ic-s')}Avisar no celular</b><span>Um aviso quando um título do Quero ver entra num dos marcados.</span></div>
      <button class="sw${a.ser_aviso ? ' on' : ''}" data-a="aj" data-k="ser_aviso" role="switch" aria-checked="${!!a.ser_aviso}" aria-label="Avisar no celular"></button></div>${!(S.e.saidas || {}).chave ? '' : html`
      <div class="line-sw"><div><b>${ic('hourglass', 'ic-s')}Avisar antes de sair</b><span>Uma vez por semana, o que sai nos próximos 7 dias.</span></div>
      <button class="sw${a.ser_saida ? ' on' : ''}" data-a="aj" data-k="ser_saida" role="switch" aria-checked="${!!a.ser_saida}" aria-label="Avisar antes de sair"></button></div>`}${!(a.ser_aviso || ((S.e.saidas || {}).chave && a.ser_saida)) ? '' : html`
      <div class="sub-box"><div class="form-field">${lbl('clock', 'Horário', 'ser-hora')}<select class="inp select" id="ser-hora" data-ic="clock">${NEWS_ITEM_HOURS.map(x => html`<option value="${x}" .selected=${live(x === a.ser_hora)}>${x}</option>`)}</select></div>${whoGets('ser')}</div>`}`}`);
}
function newsCard() {
  const a = S.e.ajustes;
  if (!a.tipos.jogo) return '';
  const opt = (v, n, current) => html`<option value="${v}" .selected=${live(String(v) === String(current))}>${n}</option>`;
  const sw = (k, name, txt, iconName) => html`<div class="line-sw"><div><b>${ic(iconName, 'ic-s')}${name}</b><span>${txt}</span></div>
      <button class="sw${a[k] ? ' on' : ''}" data-a="aj" data-k="${k}" role="switch" aria-checked="${!!a[k]}" aria-label="${name}"></button></div>`;
  let h = !a.ia ? '' : doMerge(sw('novidades', 'Novidades dos jogos', 'A IA acha as atualizações, temporadas, expansões, eventos e o fim dos servidores dos jogos que vocês acompanham.', 'sparkles'));
  if (a.ia && a.novidades) {
    h = doMerge(h, html`<div class="sub-box">${everyField('nov_cada')}
        ${a.nov_cada ? html`<div class="form-field">${lbl('clock', 'Horário', 'nov-hora')}<select class="inp select" id="nov-hora" data-ic="clock">${NEWS_ITEM_HOURS.map(x => opt(x, x, a.nov_hora))}</select></div>` : ''}
        ${a.nov_cada ? sw('nov_aviso', 'Avisar no celular', 'Um aviso com os jogos que tiveram novidade, depois de cada conferência.', 'send') : ''}
        ${a.nov_cada && a.nov_aviso ? html`<div class="sub-box">${whoGets()}</div>` : ''}</div>`);
  }
  h = doMerge(h, freeOptions(a));
  return card('novidades', 'sparkles', 'Novidades dos jogos', h);
}
// O mesmo Quem recebe no Menor preço (pre) e no Grátis na Epic (gra); o Avisar de é só das Novidades: o que são as grandes, em cima dos botões
function loadPeople() {
  S.novPPedindo = true;
  api.get('novidades/pessoas').then(r => { S.novP = r.pessoas; }).catch(err => wasMissing('pessoas', err, loadPeople)).finally(() => { S.novPPedindo = false; render(); });
}
export function whoGets(q = 'nov') {
  const a = S.e.ajustes, P = S.novP;
  if (!P && !S.novPPedindo && !MISSING.has('pessoas')) loadPeople();
  const to = new Set(a[q + '_para']), me = (P || []).find(p => p.eu);
  const without = (P || []).filter(p => to.has(p.id) && !p.celular).map(p => p.nome);
  const { ha, semCelular: noPhone, comoLigar: howToEnable } = ofHome();
  // no site, o login já é a pessoa: falta só ligar os avisos em A sua conta
  const by = !P ? '' : !me && ha ? 'Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).' : me && me.celular ? '' : noPhone;
  return html`${q !== 'nov' ? '' : html`<div class="form-field">${lbl('send', 'Avisar de')}<p class="note-text field-above">As grandes são temporada nova, expansão e fim dos servidores.</p><div class="choices">${[[true, 'Grandes', 'star'], [false, 'Todas', 'list']].map(([v, n, i]) => html`<button class="choice${a.nov_grandes === v ? ' on' : ''}" data-a="nov-grandes" data-v="${v ? 1 : 0}">${ic(i, 'ic-s')}${n}</button>`)}</div></div>`}
      <div class="form-field">${lbl('users', 'Quem recebe')}${!P ? MISSING.has('pessoas') ? missingHtml('pessoas') : html`<p class="empty-text">Procurando as pessoas da casa…</p>` : !P.length ? html`<p class="empty-text">${ha ? 'Nenhuma pessoa da casa no Home Assistant.' : 'Nenhuma pessoa cadastrada no site.'}</p>`
      : html`<div class="choices" role="group" aria-label="Quem recebe">${P.map(p => pickPerson('nov-pessoa', p, to.has(p.id), { 'data-p': q, 'aria-pressed': to.has(p.id) }, p.celular ? '' : html` <small>sem celular</small>`))}</div>`}
        ${without.length ? html`<p class="note-text">Sem celular para ${without.join(', ')}: ${howToEnable}</p>` : !to.size && P && P.length ? html`<p class="note-text">${q === 'sai' || q === 'ser' ? 'Escolha quem recebe o aviso.' : 'Ninguém escolhido: o OdisseIA confere, mas ninguém recebe o aviso.'}</p>` : (q === 'sai' || q === 'ser') && a.quem && to.size ? html`<p class="note-text">Cada pessoa recebe o que está marcado para ela.</p>` : ''}</div>
      <div class="actions is-wide"><button class="btn out" data-a="nov-testar" data-p="${q}" ?disabled=${by || !P}>${ic('send', 'ic-s')}Testar no meu celular</button></div>${by ? html`<p class="note-text">${by}</p>` : ''}`;
}
const THEMES = [['auto', 'Sistema', 'phone'], ['claro', 'Claro', 'sun'], ['escuro', 'Escuro', 'moon']];
export const TAG = 'M8 0h20a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8L0 13V7z', HOLE = 'M9.7 10a2.7 2.7 0 1 0-5.4 0a2.7 2.7 0 1 0 5.4 0z';
export function appearanceTab() {
  const a = S.e.ajustes, current = currentColor();
  return chunks([card('tema', 'contrast', 'Tema', html`<p class="lead">Cada aparelho guarda a sua escolha.</p>
        <div class="theme-list" role="radiogroup" aria-label="Tema">${THEMES.map(([k, n, i]) => html`<button role="radio" aria-checked="${S.tema === k}" class="${S.tema === k ? 'on' : ''}" data-a="tema" data-v="${k}">${ic(i)}<span>${n}</span></button>`)}</div>`), card('cor', 'palette', 'Cor do módulo', html`<p class="lead">Vale para todos os aparelhos.</p>
        <div class="line-sw"><div><b>${ic('calendar', 'ic-s')}Cor do dia</b><span>Muda a cor do módulo todo dia.</span></div>
          <button class="sw${a.cor_dia ? ' on' : ''}" data-a="aj" data-k="cor_dia" role="switch" aria-checked="${a.cor_dia}" aria-label="Cor do dia"></button></div>
        <div class="colors" role="radiogroup" aria-label="Cor do módulo">${PALETTE.map(c => html`<button class="tsw${c.id === current ? ' on' : ''}" role="radio" aria-checked="${c.id === current}" style="--a:${c.fill}" data-a="cor" data-v="${c.id}">
          <svg viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="${TAG}"/><path class="sw-gap" d="${TAG}"/><path class="sw-fill" d="${TAG + HOLE}"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg><span>${c.nome}</span></button>`)}</div>`)]);
}
// O caminho do OdisseIA no Home Assistant, para o Atalho fixado do aplicativo dele no Android; fora do Home Assistant, não vem
function shortcutCard() {
  return !S.e.atalho ? '' : card('atalho', 'phone', 'Atalho no celular', html`<p class="lead">Um ícone na tela inicial do celular que abre o OdisseIA direto.</p>
      <ol class="instructions"><li>No app do Home Assistant: <b>Configurações › Aplicativo complementar › Gerenciar atalhos</b>.</li><li>Em <b>Atalho fixado</b>, escolha o tipo <b>Painel</b> e cole o <b>Caminho</b> abaixo.</li></ol>
      <div class="form-field">${lbl('phone', 'Caminho', 'f-shortcut')}<div class="copy-field"><input id="f-shortcut" class="inp" readonly .value=${valorVivo(S.e.atalho)}><button class="btn out" data-a="copy-shortcut" aria-label="Copiar o caminho">${ic('copy', 'ic-s')}Copiar</button></div></div>`);
}
export function optionsTab() {
  const a = S.e.ajustes, so = enabled().length === 1;
  const kind = (k, iconName, name, txt) => html`<div class="line-sw"><div><b>${ic(iconName, 'ic-s')}${name}</b><span>${so && a.tipos[k] ? 'Pelo menos um fica ligado.' : txt}</span></div>
      <button class="sw${a.tipos[k] ? ' on' : ''}" data-a="aj-tipo" data-k="${k}" role="switch" aria-checked="${a.tipos[k]}" aria-label="${name}" ?disabled=${so && a.tipos[k]}></button></div>`;
  return chunks([card('controlar', 'layers', 'O que controlar', html`
      ${kind('filme', 'film', 'Filmes', 'Os filmes e as coleções (as sagas).')}${kind('serie', 'tv', 'Séries', 'O episódio em que cada um parou e os que vão sair.')}${kind('jogo', 'gamepad', 'Jogos', 'Os jogos e as coleções, pelo IGDB.')}${kind('livro', 'book-open', 'Livros', 'Os livros, pelo nome ou pelo código de barras.')}`), card('historico', 'visto', 'Concluídos', html`<div class="line-sw"><div><b>${ic('archive', 'ic-s')}Guardar o que foi concluído</b><span>O que a casa viu, jogou ou leu fica no Concluídos, nos gráficos e no relatório.</span></div>
      <button class="sw${stashes() ? ' on' : ''}" data-a="aj" data-k="historico" role="switch" aria-checked="${stashes()}" aria-label="Guardar o que foi concluído"></button></div>`), card('cat-unicas', 'tag', 'Categorias', html`<div class="line-sw"><div><b>${ic('tag', 'ic-s')}Categorias únicas</b><span>Uma lista só de categorias, para todos os tipos.</span></div>
      <button class="sw${a.cat_unicas ? ' on' : ''}" data-a="aj-cat" role="switch" aria-checked="${!!a.cat_unicas}" aria-label="Categorias únicas"></button></div>`), card('quem-ve', 'users', 'Quem vê', html`<div class="line-sw"><div><b>${ic('users', 'ic-s')}Marcar quem vê</b><span>Cada título diz quem da casa está vendo ou já viu.</span></div>
      <button class="sw${a.quem ? ' on' : ''}" data-a="aj" data-k="quem" role="switch" aria-checked="${a.quem}" aria-label="Marcar quem vê"></button></div>`), streamingsCard(), leavingCard(), newsCard(), accessCard(), shortcutCard()]);
}
