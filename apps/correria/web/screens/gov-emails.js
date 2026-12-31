/* Os e-mails do governo. */
import { api, changed, askFor } from "../api/server.js";
import { capitalize } from "../components/ai-usage.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, came } from "../components/news-badge.js";
import { searchField } from "../components/search.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { hdr, foldAllB, label, rowTitle } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { manages } from "../shared/home-assistant.js";
import { noSkip } from "../shared/keep-scroll.js";
import { html, live, nothing, chunks, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { joinAnd } from "./boards.js";
import { procBody, whenG } from "./find-things.js";
import { LEAVE_G, accountG, loginGoogle, allowG } from "./google-outlook.js";
import { brDay, screenTop } from "./more.js";
import { isTrackingOn } from "./parcel-tracking.js";
import { iaOn } from "./rounds-ask.js";
import { HOURS, loadRounds, weatherChoice, whoGets } from "./settings-messages.js";

/* O quadro dos E-mails do governo: de quem, de quanto em quanto tempo e quem recebe. O que a tela promete é o que existe: a multa e a Carteira de
   Trabalho não mandam e-mail. O login fica aqui só com as planilhas desligadas */
export function govEmails(e) {
  const g = e.google, m = e.emails, so = !g.ligado, other = !!S.outro.gov;
  const top = html`<p class="lead">O pedágio eletrônico avisa por e-mail. A multa e a Carteira de Trabalho avisam pelo aplicativo.</p>`;
  if (!g.conta.conectado) return chunks([top, so ? loginGoogle(e) : html`<div class="status manual">Falta entrar com o Google</div>`]);
  if (!m.permitido) return chunks([top, allowG(e, 'emails')]);
  if (S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; loadRounds(); }  // traz também as pessoas da casa
  const chip = (on, v, iconName, name) => html`<button class="chip${on ? ' on' : ''}" data-a="emails-de" data-v="${v}" aria-pressed="${on}">${ic(iconName, 'ic-s')}${name}</button>`;
  // Os remetentes dos compromissos, no mesmo quadro: a conta, o Conferir a cada e o Quem recebe são os de cima
  const calendar = () => {
    if (m.agenda_falta === 'ia') return '';  // quem acha o compromisso no e-mail é a IA
    const missing = m.agenda_falta ? 'Precisa do CronologIA ligado aqui.' : '', on = m.agenda_on && !missing, has = m.agenda.length > 0, newItem = !!S.outro.agenda || !has;
    return html`<div class="line-sw" id="agenda-key"><div>${rowTitle('calendar-plus', 'Compromissos por e-\u2060mail')}<span>${missing || 'Quando chega passagem, consulta ou ingresso, o celular pergunta se põe na agenda.'}</span></div>
          <button class="sw${on ? ' on' : ''}" data-a="agenda-ligar" role="switch" aria-checked="${on}" aria-label="Compromissos por e-mail" ?disabled=${missing}></button></div>
        ${on ? html`<div class="form-field" id="agenda-from">${rowTitle('plane', 'De quem são os compromissos')}
          ${has ? html`<div class="chips-time one" role="group" aria-label="De quem são os compromissos">${m.agenda.map(r => html`<button class="chip on" data-a="agenda-de" data-v="${r}" aria-pressed="true">${ic('mail', 'ic-s')}${r}</button>`)}
            <button class="chip${newItem ? ' on' : ''}" data-a="agenda-outro" aria-expanded="${newItem}">${ic('pencil', 'ic-s')}Outro</button></div>` : ''}
          ${newItem ? html`<div class="ch-ed-new round-other"><input id="f-agenda-from" class="inp" type="text" inputmode="email" data-f="agenda-de" .value=${valorVivo(S.form['agenda-de'] || '')} maxlength="190" autocomplete="off" autocapitalize="none" spellcheck="false" aria-label="Endereço" placeholder="Endereço">
            <button class="btn pri" id="agenda-from-ok" data-a="agenda-de-salvar">${ic('check', 'ic-s')}Salvar</button></div>` : ''}
          ${newItem ? html`<span class="tip-text">${has ? '' : 'O da companhia aérea, da clínica ou da loja de ingressos. '}Um endereço, ou só o que vem depois do @.</span>` : ''}</div>` : ''}`;
  };
  /* As lojas de onde vêm as encomendas, no mesmo quadro. O Procurar lojas mostra, apagadas, as que já mandaram um e-mail de pedido (S.lojasG: null,
     'lendo' ou a lista) */
  const deliveries = () => {
    const on = m.entregas_on, quiet = m.lojas_mudas || [], L = S.lojasG, isReading = L === 'lendo', another = !!S.outro.entregas;
    const found = Array.isArray(L) ? L.map(x => x.dominio).filter(d => !m.entregas.includes(d)) : [];
    const store = (r, yes) => html`<button class="chip${yes ? ' on' : ''}" data-a="entregas-de" data-v="${r}" aria-pressed="${yes}">${ic('cart', 'ic-s')}${r}</button>`;
    return html`<div class="line-sw" id="deliveries-key"><div>${rowTitle('package', 'Encomendas por e-\u2060mail')}<span>O que chega hoje e o que está a caminho, pelos e-mails das lojas.</span></div>
          <button class="sw${on ? ' on' : ''}" data-a="entregas-ligar" role="switch" aria-checked="${!!on}" aria-label="Encomendas por e-mail"></button></div>
        ${on ? html`<div class="form-field" id="deliveries-from">${rowTitle('cart', 'De quais lojas')}
          <div class="chips-time one" role="group" aria-label="De quais lojas">${m.entregas.map(r => store(r, true))}${found.map(r => store(r, false))}
            <button class="chip${another ? ' on' : ''}" data-a="entregas-outro" aria-expanded="${another}">${ic('pencil', 'ic-s')}Outro</button></div>
          ${another ? html`<div class="ch-ed-new round-other"><input id="f-deliveries-from" class="inp" type="text" inputmode="email" data-f="entregas-de" .value=${valorVivo(S.form['entregas-de'] || '')} maxlength="190" autocomplete="off" autocapitalize="none" spellcheck="false" aria-label="Endereço" placeholder="Endereço">
            <button class="btn pri" id="deliveries-from-ok" data-a="entregas-de-salvar">${ic('check', 'ic-s')}Salvar</button></div>` : ''}
          ${another ? html`<span class="tip-text">Um endereço, ou só o que vem depois do @.</span>` : Array.isArray(L) && !found.length ? html`<span class="tip-text">${S.lojasMais ? 'Nenhuma outra loja nos e-mails mais novos.' : 'Nenhuma outra loja nos e-mails.'}</span>` : ''}
          ${quiet.length ? html`<span class="tip-text" id="stores-muted">Não achei encomenda nos últimos e-mails de ${joinAnd(quiet)}. Acompanhe pelo código em Rastreio de encomendas.</span>` : ''}
          <button class="btn out op-test" id="deliveries-stores" data-a="entregas-lojas" ?disabled=${isReading}>${ic('busca', 'ic-s')}${isReading ? 'Procurando…' : 'Procurar lojas no meu e-\u2060mail'}</button>
          ${Array.isArray(L) && S.lojasMais ? html`<button class="btn out op-test" id="deliveries-more" data-a="entregas-lojas" data-v="mais">${ic('plus', 'ic-s')}Procurar mais</button>` : ''}</div>
          <div class="form-field">${label('deliveries-time', 'clock', 'Avisar o que chega hoje')}<select id="deliveries-time" class="inp" data-entregas-hora aria-label="Avisar o que chega hoje"><option value="" .selected=${live(!m.entregas_hora)}>Não avisar</option>${HOURS.map(h => html`<option value="${h}" .selected=${live(h === m.entregas_hora)}>${h}</option>`)}</select><span class="tip-text">A lista fica em Mais › Encomendas.</span></div>` : ''}`;
  };
  const came = m.novos ? `${m.novos} ${m.novos === 1 ? 'novo' : 'novos'}` : 'nada novo';
  return html`${top}${so ? accountG(e) : ''}
      ${m.erro ? html`<div class="status error"><span>${m.erro.texto}${m.erro.link ? html` ${site(m.erro.link[1], m.erro.link[0])}` : ''}</span></div>` : ''}
      <div class="form-field">${rowTitle('user', 'De quem')}
        <div class="chips-time one" role="group" aria-label="De quem">${chip(m.gov, 'gov.br', 'landmark', 'Todo endereço .gov.br')}${m.outros.map(r => chip(true, r, 'mail', r))}
          <button class="chip${other ? ' on' : ''}" data-a="emails-outro" aria-expanded="${other}">${ic('pencil', 'ic-s')}Outro</button></div>
        ${other ? html`<div class="ch-ed-new round-other"><input id="f-gov-from" class="inp" type="text" inputmode="email" data-f="gov-de" .value=${valorVivo(S.form['gov-de'] || '')} maxlength="190" autocomplete="off" autocapitalize="none" spellcheck="false" aria-label="Endereço" placeholder="Endereço">
          <button class="btn pri" id="gov-from-ok" data-a="emails-de-salvar">${ic('check', 'ic-s')}Salvar</button></div>` : ''}
        <span class="tip-text">${other ? 'Um endereço, ou só o que vem depois do @.' : m.remetentes.length ? 'O CorrerIA lê só os e-mails de quem está marcado.' : 'Escolha de quem são os e-mails.'}</span></div>
      <div class="form-field">${rowTitle('rotate-cw', 'Conferir a cada')}${weatherChoice('gov_minutos')}${m.ultima ? html`<span class="tip-text" id="gov-last">Última vez: ${whenG(m.ultima)}, ${came}.</span>` : ''}</div>
      ${whoGets({ para: m.recebe }, 'emails-pessoa', 'emails-testar', 'Escolha quem recebe.')}
      ${calendar()}
      ${deliveries()}
      <div class="data-actions${so && manages() ? ' two-cols' : ''}">${so && manages() ? LEAVE_G : ''}<button class="btn out" data-a="emails-conferir" ?disabled=${m.lendo || !m.le || !m.recebe.length}>${ic('refresh', 'ic-s')}${m.lendo ? 'Conferindo…' : 'Conferir agora'}</button></div>`;
}
/* os botões de um e-mail, embaixo da mensagem dele na Conversa (ou do resumo dele nos Gráficos, com a IA desligada). O mesmo botão põe e
   tira. Antes, a pergunta no lugar dos botões, com o Não e o Sim: nada vai para outro app só com o primeiro toque */
const GOV_WHERE = { contas: { ic: 'wallet', por: 'Pôr nas contas', em: 'Nas contas', tirar: 'Tirar das contas' }, calendario: { ic: 'calendar-plus', por: 'Pôr no calendário', em: 'No calendário', tirar: 'Tirar do calendário' },
  agenda: { ic: 'calendar-plus', por: 'Pôr na agenda', em: 'Na agenda', tirar: 'Tirar da agenda' } };
const govWhen = x => `${brDay(x.data)}${x.hora ? `, às ${x.hora}` : ', sem a hora'}`;
export const govItems = e => ((e || {}).emails || {}).itens || [];
// «R$ 830,00, vence em 15/01/2027»; no prazo, «até 31/01/2027»
const govMore = x => [x.valor ? x.valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }) : '', x.vencimento ? `${x.valor ? 'vence em' : 'até'} ${brDay(x.vencimento)}` : ''].filter(Boolean).join(', ');
export function govButtons(id) {
  const x = govItems(S.e).find(i => i.id === id), P = S.govPede;
  if (!x) return '';
  if (P && P.id === id) {
    const O = GOV_WHERE[P.onde], t = html`<b>${x.titulo}</b>`, accounts = P.onde === 'contas';
    const question = P.onde === 'agenda' ? (P.por ? html`Pôr ${t} na agenda do CronologIA, em ${govWhen(x)}?` : html`Tirar ${t} da agenda do CronologIA?`)
      : !P.por ? html`Tirar ${t} ${accounts ? 'das contas do GerencIA' : 'do calendário do CronologIA'}?`
      : accounts ? html`Pôr ${t} nas contas do GerencIA: ${govMore(x)}${x.vencimento ? '' : ', com a data de hoje'}?` : html`Pôr ${t} no calendário do CronologIA, em ${brDay(x.vencimento)}?`;
    return html`<div class="ch-others"><span>${ic(O.ic, 'ic-s')}<span>${question}</span></span>
        <button class="btn out" data-a="gov-nao" data-v="${id}" ?disabled=${P.indo}>${ic('x', 'ic-s')}Não</button><button class="btn pri" data-a="gov-sim" data-v="${id}" ?disabled=${P.indo}>${ic('check', 'ic-s')}${!P.indo ? 'Sim' : P.por ? 'Pondo…' : 'Tirando…'}</button></div>`;
  }
  const bts = x.botoes.map(k => { const O = GOV_WHERE[k], on = x.feito.includes(k); return html`<button class="btn out" data-a="gov-pede" data-v="${id}" data-onde="${k}" aria-pressed="${on}" aria-label=${on ? O.tirar : nothing} title=${on ? O.tirar : nothing}>${ic(on ? 'check' : O.ic, 'ic-s')}${on ? O.em : O.por}</button>`; });
  bts.push(html`<button class="btn out" data-a="gov-dispensar" data-v="${id}">${ic('x', 'ic-s')}Dispensar</button>`);
  return html`<div class="${bts.length > 1 ? 'ch-others' : 'ch-undo'}">${bts}</div>`;
}
// a tela, ao ser redesenhada, vai para o fim da conversa: aqui, a mensagem tocada fica no mesmo lugar
export const govInPlace = (id, make) => noSkip(`[data-gov="${CSS.escape(id)}"]`, make);
export async function govSend(route, body) {
  let r = null;
  try { r = await api.post('emails/' + route, body); } catch (err) { toast(err.message); }
  govInPlace(body.id, () => { S.govPede = null; if (r) changed(r); render(); });
  return r;
}
export function govCard(e) {
  const L = iaOn(e) ? [] : govItems(e);
  return L.length ? html`<section class="card" id="gov-emails">${hdr('mail', 'E-mails do governo')}<ul class="zips">${L.map(x => html`<li data-gov="${x.id}"><span><b>${x.titulo}</b><small>${[x.de, brDay(x.dia)].filter(Boolean).join(' · ')}</small>
        <small>${x.data ? [govWhen(x), x.local].filter(Boolean).join('. ') : [x.resumo, govMore(x) && capitalize(govMore(x)) + '.', x.onde].filter(Boolean).join(' ')}</small></span><div class="data-confirm">${govButtons(x.id)}</div></li>`)}</ul></section>` : '';
}
/* Mais › Encomendas, das lojas e do rastreio pelo código: o que chega hoje, o atrasado, o que está a caminho e o que chegou (fechado). Depois do Chegou, a janela que guarda o produto no
   InventarIA (S.enc: a lista; S.encG: a janela) */
export const withPackages = e => { const m = (e || {}).emails || {}; return !!(m.on && m.entregas_on) || isTrackingOn(e); };
export const loadPackages = () => askFor('encomendas').then(r => { S.enc = r; came('encomendas'); render(); }).catch(err => { WAS_MISSING.encomendas = err; render(); });
export const ENC_GROUPS = [['hoje', 'package', 'Chega hoje'], ['atrasada', 'hourglass', 'Atrasadas'], ['caminho', 'refresh', 'A caminho'], ['chegou', 'check', 'Chegaram']];
/* Um campo só, e cada app ligado responde no seu tempo, num cartão com o que achou. O toque abre no lugar certo do app. S.proc: {texto, vez, de:
   {app: a resposta}} */
export function findScreen(e) {
  return html`${screenTop('Procurar', lateral() ? '' : iaOn(e) ? 'Conversa' : 'Gráficos')}
      ${searchField('casa', 'Procurar na casa toda', foldAllB('.card > .rot', '#find-body'))}
      <div id="find-body" class="find-panel" aria-live="polite" ${renderInto(procBody(e))}></div>`;
}
