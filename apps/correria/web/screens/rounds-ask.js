/* Fazer uma ronda. */
import { chSend } from "../api/chat.js";
import { api } from "../api/server.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, ENABLE_APPS, cardAgain, came } from "../components/news-badge.js";
import { bqAttr, searchField } from "../components/search.js";
import { openScreen } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { hdr, foldAllB } from "../core/theme.js";
import { attrs, asText, html, chunks, svg, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { showConversation } from "./chat-pages.js";
import { armCollapse } from "./full-screen.js";
import { screenTop } from "./more.js";

/* A escolha da ronda é uma tela (Roteiros, 1.158.0 também no celular, com o Voltar para a Conversa); escolhida a ronda (ou o cômodo), a Conversa,
   com a ronda começando. */
export function toConversation() {
  if (S.tela !== 'ronda-escolha') return;
  // da Conversa: a entrada da escolha sai (o Voltar seguinte não volta para ela); do Mais › Rondas: vira a da Conversa
  const st = history.state || {};
  if (S.rondaDaConversa && st.tela === 'ronda-escolha') history.back();
  else history.replaceState(S.cheia ? { cheia: 1 } : null, '');
  S.tela = '';
}
export function roundChoiceScreen() {
  return chunks([screenTop('Roteiros', S.rondaDoLado && lateral() ? '' : 'Conversa'), S.ch.rondas ? roundsBlock() : '']);
}
export async function openRounds(src) {
  const c = S.ch;
  S.rondaDaConversa = src === 'lado' ? false : true;  // Da barra lateral, escolhida a ronda, a entrada vira a da Conversa
  S.rondaDoLado = src === 'lado';
  openScreen('ronda-escolha');
  Object.assign(c, { rondas: { aberto: true, lista: null, livre: '' }, rapidas: false, editando: null, menu: false });
  came('escolha');
  render();
  await readRoundsChoice();
}
// A lista das rondas (e os apps ligados que não responderam agora); o Tentar de novo lê outra vez
export async function readRoundsChoice() {
  const c = S.ch;
  try { const r = await api.rondas(); came('escolha'); if (c.rondas) { c.rondas.lista = r.rondas || []; c.rondas.mudos = r.sem_resposta || []; storeRounds(r); } }
  catch (err) { if (c.rondas) { c.rondas.lista = []; WAS_MISSING.escolha = err; } }  // A tela ficava vazia, só com o título
  render();
}
export async function roundStep(body) {
  const c = S.ch;
  if (c.enviando) return;
  c.rondas = null; c.enviando = true;
  if (body.acao !== 'sair') c.msgs = (c.msgs || []).concat([{ papel: 'eu', texto: body.rotulo || 'Ronda', ronda: true }]);
  const swap = c.troca;
  render();
  try {
    const r = await chSend('ronda', { acao: body.acao, ronda: body.ronda, onde: body.onde });
    if (c.troca === swap) {
      showConversation(r);
    }
    c.ronda = (r.ronda && r.ronda.ativa) || null;
    storeRounds(r.ronda);
    c.lista = undefined;
    // Concluída, a conversa fica com a conclusão; o próximo cômodo, pelo botão das Rondas (a escolha é uma tela)
  } catch (err) {
    if (body.acao !== 'sair' && c.troca === swap) c.msgs = c.msgs.slice(0, -1);
    toast(err.message);
  }
  c.enviando = false;
  render();
  armCollapse();
}
export function storeRounds(r) {
  if (!r) return;
  const c = S.ch;
  c.rondaFeitos = r.feitos || c.rondaFeitos || [];
  if (r.ultimas) c.rondaUltimas = r.ultimas;
  if (r.ultimas_de) c.rondaUltimasDe = r.ultimas_de;
  if (r.pulos) c.rondaPulos = r.pulos;
  if (r.prazos && S.e && S.e.rondas) S.e.rondas.prazos = r.prazos;
  if (r.atrasados) { c.rondaAtrasados = r.atrasados; if (S.e && S.e.rondas) Object.assign(S.e.rondas, { atrasados: r.atrasados, atrasados_de: r.atrasados_de || [] }); }
}
export const roundsOn = e => !!(e && e.rondas && e.rondas.ligado);
export const iaOn = e => !!e && e.ia_on !== false;  // Sem a IA, some a Conversa (o app abre no Agora)
// Onde se conversa, só com o que está ligado: talkPlaces(e, 'na Conversa', 'no') → «na Conversa, no WhatsApp e no Telegram»
export const talkPlaces = (e, first, at, last = 'e') => {
  const xs = [first, ...((e.config || {}).whatsapp ? [`${at} WhatsApp`] : []), ...((e.telegram || {}).on ? [`${at} Telegram`] : [])];
  return xs.length > 1 ? `${xs.slice(0, -1).join(', ')} ${last} ${xs[xs.length - 1]}` : xs[0];
};
const daysAgo = d => d == null ? 'nunca' : d === 0 ? 'hoje' : d === 1 ? 'ontem' : `há ${d} dias`;
function roundsBlock() {
  const R = S.ch.rondas, E = (S.e && S.e.rondas) || {};
  if (!R.lista) return html`<section class="card"><p class="empty-text">Carregando…</p></section>`;
  if (WAS_MISSING.escolha) return cardAgain('escolha', 'Não consegui abrir as rondas. ');
  if (!R.lista.length) return html`<section class="card"><p class="empty-text">Nenhuma ronda disponível. ${ENABLE_APPS}</p></section>`;
  // Cada ronda com as últimas vezes, o prazo e os atrasados dela. Verde é o que está em dia: feito hoje ou, com o aviso ligado, dentro do prazo
  // (feito há 2 dias num prazo de 30)
  const side = (r, n) => {
    const last = (S.ch.rondaUltimasDe || {})[r.id] || {}, dueDate = (E.prazos || {})[r.id] || 0, d = last[n];
    // A ronda pulada conta o prazo do dia do pulo; o «feita há…» continua o da última vez feita
    const pul = ((S.ch.rondaPulos || {})[r.id] || {})[n], hasSkipped = pul != null && (d == null || pul < d), src = hasSkipped ? pul : d;
    const upToDate = src === 0 || (dueDate > 0 && src != null && src <= dueDate);
    const behind = (E.atrasados_de || []).some(a => a.ronda === r.id && a.onde === n);
    return { cls: `${upToDate ? ' completed' : ''}${behind ? ' atrasado' : ''}`, icone: upToDate ? ic('check', 'ic-s') : behind ? ic('alert', 'ic-s') : '',
      // «feita hoje», «feita há 3 dias»
      quando: Object.keys(last).length || hasSkipped ? html`<small>${hasSkipped ? 'pulada ' + daysAgo(pul) : d == null ? 'nunca feita' : 'feita ' + daysAgo(d)}</small>` : '',
      hoje: d === 0, vence: dueDate > 0 && src === dueDate && d !== 0 };
  };
  // O prazo volta a contar de hoje, sem fazer a ronda; numa ronda por cômodo, os cômodos que vencem hoje
  const skip = r => {
    const areDue = r.livre ? [] : r.sem_onde ? (side(r, '').vence ? [''] : []) : r.onde.filter(n => side(r, n).vence);
    if (!areDue.length) return '';
    const labelText = r.sem_onde ? 'Pular esta vez' : areDue.length === 1 ? `Pular ${asText(areDue[0])} desta vez` : `Pular os ${areDue.length} cômodos desta vez`;
    return html`<div class="data-actions round-skip"><button class="btn out" data-a="ronda-pular" data-v="${r.id}" data-onde="${JSON.stringify(areDue)}">${ic('calendar', 'ic-s')}${labelText}</button></div>`;
  };
  // Um app ligado que não respondeu agora fica dito, com o Tentar de novo
  const mutedList = R.mudos || [];
  const notice = mutedList.length ? html`<div class="card round-muted"><p>${ic('alert', 'ic-s')}<span>${mutedList.join(', ').replace(/, ([^,]*)$/, ' e $1')} ${mutedList.length > 1 ? 'não responderam' : 'não respondeu'} agora: as perguntas ${mutedList.length > 1 ? 'deles' : 'dele'} ficam de fora.</span></p>
        <button class="btn out" data-a="rondas-de-novo">${ic('refresh', 'ic-s')}Tentar de novo</button></div>` : '';
  // O campo no alto procura pelo nome da ronda e do cômodo
  const nOps = R.lista.reduce((n, r) => n + (r.sem_onde || r.livre ? 1 : r.onde.length), 0);
  // Ao lado da busca; sem ela, no fim de uma linha
  const fold = foldAllB('.ch-round-op > .rot', '.ch-round-choice.screen');
  // Na tela, o aviso e a busca ficam antes da lista (a seta para baixo vai da busca aos roteiros)
  const topEdge = chunks([notice, nOps > 3 ? searchField('escolha', 'Procurar ronda ou cômodo', fold) : html`<div class="fold-all-line">${fold}</div>`]);
  return html`${topEdge}<div class="ch-round-choice screen" data-results>${R.lista.map(r => html`<section class="card ch-round-op${r.sem_onde || r.livre ? '' : ' with-where'}" id="esc-${r.id}" data-bq-group="escolha">
        ${(n => hdr('ronda', r.nome, n ? html`<span class="n-behind" role="img" aria-label="${r.sem_onde ? 'Atrasada' : `${n} ${n === 1 ? 'cômodo atrasado' : 'cômodos atrasados'}`}" title="${r.sem_onde ? 'Atrasada' : `${n} ${n === 1 ? 'cômodo atrasado' : 'cômodos atrasados'}`}">${n}</span>` : '', r.nome))((E.atrasados_de || []).filter(a => a.ronda === r.id).length)}${r.resumo ? html`<p class="lead ch-round-goal">${r.resumo}</p>` : ''}<p class="ch-round-result">${[...new Set(r.etapas.map(x => x.grupo))].join(' › ')} · ${r.etapas.length} ${r.etapas.length === 1 ? 'pergunta' : 'perguntas'}</p>
        ${r.sem_onde ? (L => html`<div class="ch-round-where one"><button class="btn out${L.cls}" data-resultado data-a="ronda-ir" data-v="${r.id}" data-sem="1" ${attrs(bqAttr('escolha', r.nome, r.resumo || ''))}>${L.icone || ic('chev', 'ic-s')}<span>${L.hoje ? 'Fazer de novo' : 'Começar'}${L.quando}</span></button></div>`)(side(r, ''))
        : r.livre ? html`<div class="ch-ed-new" ${attrs(bqAttr('escolha', r.nome))}><input id="ch-ronda-onde" class="inp" maxlength="200" placeholder="Qual cômodo?" aria-label="Cômodo" enterkeyhint="done" .value=${valorVivo(R.livre || '')}>
            <button class="btn pri" data-resultado data-a="ronda-ir" data-v="${r.id}">${ic('check', 'ic-s')}Começar</button></div>`
        : html`<div class="ch-round-where">${r.onde.map(n => (L => html`<button class="btn out${L.cls}" data-resultado data-a="ronda-ir" data-v="${r.id}" data-onde="${n}" ${attrs(bqAttr('escolha', r.nome, n))}>${L.icone || ic('chev', 'ic-s')}<span>${n}${L.quando}</span></button>`)(side(r, n)))}</div>`}${skip(r)}
      </section>`)}</div>`;
}
// O anel dos Remédios de hoje, com «n/total» no meio
export function ring(done, total, hue = '') {
  const c = 2 * Math.PI * 15, v = total ? Math.min(1, done / total) : 1, labelText = `${done}/${total}`;
  return html`<span class="progress-ring${hue ? ' ' + hue : v >= 1 ? ' ok' : ''}${labelText.length > 5 ? ' long' : ''}" role="img" aria-label="${done} de ${total}"><svg viewBox="0 0 36 36" aria-hidden="true"><circle class="a-bg" cx="18" cy="18" r="15"/>${v > 0 ? svg`<circle class="a-fg" cx="18" cy="18" r="15" stroke-dasharray="${(v * c).toFixed(2)} ${c.toFixed(2)}"/>` : ''}</svg><b>${labelText}</b></span>`;
}
export function roundRange() {
  const r = S.ch.ronda;
  if (!r) return '';
  const last = r.n >= r.total;
  return html`<div class="ch-round" role="group" aria-label="${r.nome}">
        <p class="ch-round-t">${ring(r.n, r.total)}<b>${r.onde || r.nome.replace(/^Ronda d[aeo] /, '')}</b><span>${r.grupo}: ${r.etapa}</span>
          <button class="bt-icon" data-a="ronda-sair" aria-label="Sair da ronda" title="Sair da ronda">${ic('x', 'ic-s')}</button></p>
        <div class="ch-round-bts"><button class="btn out" data-a="ronda-voltar" ?disabled=${r.n <= 1 || S.ch.enviando}>${ic('back', 'ic-s')}Voltar</button>
          <button class="btn pri" data-a="ronda-proxima" ?disabled=${S.ch.enviando}>${ic(last ? 'check' : 'chev', 'ic-s')}${last ? 'Concluir' : 'Próxima'}</button></div></div>`;
}
