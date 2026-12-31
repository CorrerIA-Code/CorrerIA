/* As rondas: a tela e o editor. */
import { handle } from "../api/server.js";
import { rdClosedApps } from "../components/fields.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, ENABLE_APPS, cardAgain } from "../components/news-badge.js";
import { bqAttr, searchField } from "../components/search.js";
import { sigEd } from "../components/window.js";
import { openScreen } from "../core/navigation.js";
import { S } from "../core/state.js";
import { hdr, foldAllB, foldAllBt, label, rowTitle } from "../core/theme.js";
import { attrs, html, keyedRow, keyedRows, live, nothing, chunks, valorVivo } from "../shared/lit.js";
import { withAddHere } from "./add-menu.js";
import { icApp } from "./home.js";
import { screenTop } from "./more.js";
import { deleteFooter, confirms } from "./settings-data.js";
import { HOURS, ROUND_DAYS, loadRounds, typed, whoGets } from "./settings-messages.js";

export function openEditor(id) {
  const r = id && S.editor ? S.editor.rondas.find(x => x.id === id) : null;
  S.ed = r ? { id: r.id, nome: r.nome, resumo: r.resumo || '', onde: r.onde, minha: r.minha, mudada: r.mudada, etapas: r.etapas.map(e => ({ ...e })), add: false }
    : { id: '', nome: '', resumo: '', onde: false, minha: true, mudada: false, etapas: [], add: true };
  S.ed.orig = sigEd(S.ed);  // O que era, para perguntar antes de fechar sem salvar
  S.confirma = '';
  openScreen('ronda-editor');
}
const stageName = e => `${e.app} · ${e.grupo && e.grupo !== e.app ? e.grupo + ': ' : ''}${e.titulo}`;
/* O Quando perguntar de cada etapa de uma ronda por cômodo, com a mesma regra do rondas.quando_regra. Quem decide é o servidor; aqui é
   só para mostrar, embaixo do campo, o que foi entendido. */
export const noAccent = t => String(t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').split(/\s+/).filter(Boolean).join(' ');
// As palavras em qualquer ordem («chave casa» acha «Chave da casa»), como nos outros apps; txt e q já sem acento nem maiúscula
export const hasAll = (txt, q) => q.split(' ').every(p => txt.includes(p));
const NEGATE_RE = /(^|[^a-z0-9])(nao|nunca|menos|exceto|sem|fora|pular|pule|tirar|tire)(?![a-z0-9])/;
function whenRule(text, rooms) {
  let t = ` ${noAccent(text)} `;
  const findings = [];
  [...new Set((rooms || []).filter(c => noAccent(c)))].sort((a, b) => noAccent(b).length - noAccent(a).length || (a < b ? -1 : 1)).forEach(c => {
    const target = new RegExp('(^|[^a-z0-9])' + noAccent(c).replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?![a-z0-9])', 'g');
    if (target.test(t)) { findings.push(c); t = t.replace(target, '$1 '); }
  });
  if (!findings.length) return null;
  const order = (rooms || []).filter(c => findings.includes(c));
  return NEGATE_RE.test(noAccent(text)) ? { fora: order } : { so: order };
}
export function whenSays(text, rooms) {
  if (!String(text || '').trim()) return '';
  const r = whenRule(text, rooms);
  return !r ? 'Nenhum cômodo reconhecido.' : r.fora ? `Não pergunta em: ${r.fora.join(', ')}.` : `Só pergunta em: ${r.so.join(', ')}.`;
}
/* Cada etapa da ronda é uma linha que abre os campos no toque: o roteiro inteiro fica à vista e curto para arrastar. A que o Salvar
   recusa abre sozinha (stepError: o campo que falta); a pergunta em branco de uma etapa pronta é a da pronta. */
const questionOf = e => String(e.pergunta || '').trim() || (((S.editor || {}).catalogo || []).find(c => c.de === e.de) || {}).pergunta || '';
export function stepError(e, ed) {
  const p = questionOf(e);
  if (p.length < 5 || !p.endsWith('?') || p.split('?').length !== 2) return 'p';
  return ed.onde && String(e.quando || '').trim() && !whenRule(e.quando, S.editor.comodos) ? 'q' : '';
}
export function editorScreen(inDialog) {
  const ed = S.ed, E = S.editor;
  if (!ed || !E) return inDialog ? html`<p class="empty-text">Carregando…</p>` : html`${screenTop('Editar ronda', 'Rondas')}<section class="card"><p class="empty-text">Carregando…</p></section>`;
  // As etapas de um app desligado ficam guardadas na ronda, sem aparecer; o app ligado de novo, elas voltam
  const av = E.avancado, vis = ed.etapas.map((e, i) => i).filter(i => ed.etapas[i].ligada !== false), n = vis.length;
  const stages = keyedRows(vis.map(i => [ed.etapas[i], i]).map(([e, i]) => keyedRow(e, html`<li class="rounds-stage" data-ordem="${i}" ${attrs(bqAttr('etapas', stageName(e), e.pergunta || '', e.quando || ''))}>
        <div class="rounds-header"><button type="button" class="ch-ed-h ch-ed-fold" id="rd-e-${i}" data-a="rd-etapa" data-i="${i}" aria-expanded="${!!e.aberta}">${ic(icApp(e.app), 'ic-s')}<span><b>${stageName(e)}</b>${e.aberta ? '' : html`<small>${questionOf(e) || 'Falta a pergunta.'}</small>${ed.onde && e.quando ? html`<small>${whenSays(e.quando, E.comodos)}</small>` : ''}`}</span><span class="fold-arrow" aria-hidden="true">${ic('chev', 'ic-s')}</span></button>
          ${n > 1 ? handle('rd', stageName(e)) : ''}
          <button class="bt-icon" data-a="rd-tira" data-i="${i}" tabindex="-1" aria-label="Tirar da ronda">${ic('trash', 'ic-s')}</button></div>
        ${!e.aberta ? '' : html`<div class="form-field">${label('rd-p-' + i, 'chat', 'Pergunta')}<textarea id="rd-p-${i}" class="inp one-line" rows="1" maxlength="${E.max.pergunta}" data-rd-p="${i}" .value=${valorVivo(e.pergunta)}></textarea></div>
        ${ed.onde ? html`<div class="form-field">${label('rd-q-' + i, 'casa', 'Quando perguntar')}<textarea id="rd-q-${i}" class="inp one-line" rows="1" maxlength="${E.max.quando || 160}" data-rd-q="${i}" placeholder="Sempre" .value=${valorVivo(e.quando || '')}></textarea>
          <small class="tip-text rounds-q-says" data-rd-diz="${i}" .textContent=${live(whenSays(e.quando, E.comodos))}></small></div>` : ''}
        ${av ? html`<div class="form-field">${label('rd-l-' + i, 'book', 'O que a IA lê')}<textarea id="rd-l-${i}" class="inp" rows="2" maxlength="${E.max.pedido}" data-rd-l="${i}" placeholder="${e.ferramenta ? 'O que a IA deve contar' : 'Em branco: o mesmo da etapa pronta'}" .value=${valorVivo(e.pedido || '')}></textarea></div>` : ''}`}</li>`)));
  // Só as etapas que valem agora (o app ligado e a opção ligada nele)
  const byApp = {};  // um laço, não o Object.groupBy: num WebView antigo ele não existe, e a tela ficaria em branco
  for (const c of E.catalogo) if (c.ligada) (byApp[c.nome_app] ||= []).push(c);
  // Cada app é um grupo que fecha pelo nome (o aparelho lembra); a busca filtra as etapas de todos, também dos fechados
  const appsF = rdClosedApps();
  const catalog = Object.keys(byApp).length ? chunks(Object.keys(byApp).map(app => html`<div class="rounds-app${appsF.has(app) ? ' is-closed' : ''}" data-bq-group="catalogo">
        <button type="button" class="rounds-app-h" data-a="rd-app-dobra" tabindex="-1" data-v="${app}" aria-expanded="${!appsF.has(app)}"><span class="rounds-app-ic">${ic(icApp(app), 'ic-s')}</span><b>${app}</b><small>${byApp[app].length}</small><span class="fold-arrow" aria-hidden="true">${ic('chev', 'ic-s')}</span></button>
        <div class="rounds-app-list sub-op"><div class="sub-box rounds-list">${byApp[app].map(c => (on => html`<button class="btn out rounds-ready${on ? ' in-round' : ''}" data-resultado data-a="rd-add" data-v="${c.de}" aria-pressed="${on}" ${attrs(bqAttr('catalogo', app, c.grupo, c.titulo, c.pergunta))}>${ic(on ? 'check' : 'plus', 'ic-s')}<span>${c.grupo}: ${c.titulo}<small>${c.pergunta}</small></span></button>`)(ed.etapas.some(x => x.de === c.de)))}</div></div></div>`)) : html`<p class="empty-text">Nenhum módulo ligado.</p>`;
  // Um grupo como os dos apps
  const FREE = ' livre', freeF = appsF.has(FREE);
  const free = av ? html`<div class="rounds-app rounds-free${freeF ? ' is-closed' : ''}">
        <button type="button" class="rounds-app-h" data-a="rd-app-dobra" tabindex="-1" data-v="${FREE}" aria-expanded="${!freeF}"><span class="rounds-app-ic">${ic('sparkles', 'ic-s')}</span><b>Etapa livre</b><span class="fold-arrow" aria-hidden="true">${ic('chev', 'ic-s')}</span></button>
        <div class="rounds-app-list sub-op"><div class="sub-box">${E.leituras.length ? html`<div class="form-field">${label('rounds-free', 'book', 'O que a IA lê')}<select id="rounds-free" class="inp" aria-label="O que a IA lê">${E.leituras.map(f => html`<option value="${f.id}">${f.nome_app} · ${f.titulo}</option>`)}</select></div>
          <div class="data-actions"><button class="btn new-button" data-a="rd-add-livre">${ic('plus', 'ic-s')}Adicionar etapa livre</button></div>` : html`<p class="empty-text">Nenhum módulo ligado.</p>`}</div></div></div>` : '';
  const end = S.confirma === 'rd-fim'
    ? confirms('rd-apagar', ed.mudada ? 'Voltar esta ronda ao que era?' : 'Apagar esta ronda?', ed.mudada ? 'rotate-ccw' : 'trash', ed.mudada ? 'Voltar ao original' : 'Apagar')
    // O Apagar é só a lixeira, à esquerda do Salvar (o deleteFooter); O Voltar ao original, que não apaga, fica antes do pé, com o nome
    : html`${ed.erro ? html`<div class="status error rounds-error" role="alert"><span>${ed.erro}</span></div>` : ''}<div class="data-actions${ed.id && ed.minha && !ed.mudada ? ' footer-delete' : ed.id ? '' : ' two-cols other-footer'}">${ed.id && ed.minha && !ed.mudada ? deleteFooter('rd-fim', 'Apagar ronda') : ''}${ed.id ? '' : html`<button class="btn out other" data-a="rd-outro">${ic('plus', 'ic-s')}Adicionar e abrir outro</button>`}<button class="btn pri" data-a="rd-salvar">${ed.id ? html`${ic('check', 'ic-s')}Salvar` : html`${ic('plus', 'ic-s')}Adicionar`}</button></div>`;
  return html`${inDialog ? '' : screenTop(ed.id ? 'Editar ronda' : 'Nova ronda', 'Rondas')}
      <section class="card" id="rd-ronda">
        <div class="form-field">${label('rd-nome', 'pencil', 'Nome')}<textarea id="rd-nome" class="inp one-line" rows="1" maxlength="200" aria-required="true" aria-invalid=${ed.falta ? 'true' : nothing} placeholder="Ronda da garagem" .value=${valorVivo(ed.nome)}></textarea></div>
        <div class="form-field">${label('rd-objetivo', 'info', 'Objetivo')}<textarea id="rd-objetivo" class="inp one-line" rows="1" maxlength="4000" placeholder="Para que serve esta ronda" .value=${valorVivo(ed.resumo || '')}></textarea></div></section>
      <section class="card" id="rd-etapas">${hdr('layers', `Etapas${n ? ` (${n})` : ''}`)}
        ${n > 1 ? searchField('etapas', 'Procurar etapa', foldAllB('.rounds-header > [aria-expanded]', '#rd-etapas')) : ''}
        <ul class="rounds-stages" data-results>${stages || html`<li class="empty-text">Nenhuma etapa.</li>`}</ul>
        ${ed.add ? '' : html`<div class="data-actions"><button class="btn new-button" data-a="rd-abrir-add">${ic('plus', 'ic-s')}Adicionar etapa</button></div>`}</section>
      ${ed.add ? html`<section class="card" id="rd-catalogo">${hdr('plus', 'Adicionar etapa')}${Object.keys(byApp).length ? searchField('catalogo', 'Procurar etapa pronta', foldAllB('.rounds-app-h', '#rd-catalogo')) : ''}<div data-results>${catalog}${free}</div></section>` : ''}
      ${/* Fechado, o título diz as ligadas */ ''}<section class="card" id="rd-opcoes">${hdr('toggle', html`Opções<span class="fl-val"> · ${ed.onde ? 'Por cômodo' : 'Nenhuma'}</span>`, '', 'rd-opcoes')}
        <div class="line-sw"><div>${rowTitle('door-open', 'Por cômodo')}<span>A ronda passa cômodo por cômodo: você escolhe qual ao começar.</span></div>
          <button class="sw${ed.onde ? ' on' : ''}" data-a="rd-onde" role="switch" aria-checked="${!!ed.onde}" aria-label="Por cômodo"></button></div></section>
      ${ed.id && ed.mudada ? html`<div class="data-actions rounds-end"><button class="btn out" data-a="dados-pedir" data-v="rd-fim" ?disabled=${S.confirma === 'rd-fim'}>${ic('rotate-ccw', 'ic-s')}Voltar ao original</button></div>` : ''}
      <div class="window-footer" id="rounds-actions">${end}</div>`;  // Os botões soltos no fim, como nos outros apps; Presos no fim da janela
}
export function roundsScreen(e) {
  const R = e.rondas || {}, L = S.rondas;
  // Cada cartão tem a chave do aviso e o prazo dela; o cartão Aviso fica com o que vale para todas (o horário, quem recebe e o Testar)
  const dueDates = R.prazos || {};
  const notice = r => {
    const d = dueDates[r.id] || 0, on = d > 0, other = on && (S.rondaOutro === r.id || !ROUND_DAYS.includes(d));
    const chip = (v, txt, isEnabled, iconName) => html`<button role="radio" aria-checked="${isEnabled}" class="chip${isEnabled ? ' on' : ''}" data-a="ronda-dias" data-r="${r.id}" data-v="${v}">${ic(iconName, 'ic-s')}${txt}</button>`;
    const name = r.sem_onde ? 'Lembrar desta ronda' : 'Lembrar de cada cômodo';
    return html`<div class="line-sw round-av"><div>${rowTitle('bell', name)}<span>Avisa quando passa do prazo.</span></div>
          <button class="sw${on ? ' on' : ''}" data-a="ronda-aviso" data-r="${r.id}" role="switch" aria-checked="${on}" aria-label="${name}"></button></div>
        ${on ? html`<div class="sub-op"><div class="sub-box"><div class="form-field">${rowTitle('calendar', 'Há mais de')}
          <div class="chips-time" role="radiogroup" aria-label="Há mais de">${ROUND_DAYS.map(n => chip(n, n + ' dias', !other && d === n, 'calendar'))}${chip('outro', 'Outro', !!other, 'pencil')}</div>
          ${other ? html`<div class="ch-ed-new round-other"><input id="round-other-${r.id}" class="inp" type="text" inputmode="numeric" data-digitos maxlength="3" autocomplete="off" aria-label="Dias" placeholder="Dias" .value=${valorVivo(typed(`round-other-${r.id}`, ROUND_DAYS.includes(d) ? '' : d))}>
            <button class="btn pri" data-a="ronda-outro" data-r="${r.id}">${ic('check', 'ic-s')}Salvar</button></div>` : ''}</div></div></div>` : ''}`;
  };
  const cardList = !L ? html`<section class="card"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:48%"></div><div class="skel-bar" style="width:88%"></div></div></section>`
    : !L.length && WAS_MISSING.rondas ? cardAgain('rondas', 'Não consegui abrir as rondas. ')
    : !L.length ? html`<section class="card"><p class="empty-text">Nenhuma ronda disponível. ${ENABLE_APPS}</p></section>`
    : keyedRows(L.map(r => keyedRow(r.id, html`<section class="card round-card" id="ronda-${r.id}" ${attrs(bqAttr('rondas', r.nome, r.resumo || '', r.etapas.map(x => `${x.grupo} ${x.titulo || ''}`).join(' ')))}>${hdr('ronda', r.nome)}
          ${r.resumo ? html`<p class="lead">${r.resumo}</p>` : ''}
          <p class="round-groups">${[...new Set(r.etapas.map(x => x.grupo))].join(' › ')} · ${r.etapas.length} ${r.etapas.length === 1 ? 'pergunta' : 'perguntas'}</p>
          <div class="data-actions"><button class="btn out" data-resultado data-a="rd-editar" data-v="${r.id}">${ic('pencil', 'ic-s')}Editar</button></div>
          ${r.livre ? '' : notice(r)}</section>`)));
  // Criar uma ronda (o modo avançado foi para Configurações › Opções): a Nova ronda no fim da lista, com contorno: com o Adicionar do alto
  // à vista, só com a lista vazia (carregando, nada)
  const theirOwn = (!L || L.length) && withAddHere(e) ? '' : html`<div class="data-actions new-end" id="ronda-suas"><button class="btn new-button" data-a="rd-editar" data-v="">${ic('plus', 'ic-s')}Nova ronda</button></div>`;
  // O campo no alto filtra os cartões pelo nome, o objetivo e as etapas
  return html`${screenTop('Rondas', 'Mais')}
      ${L && L.length > 1 ? searchField('rondas', 'Procurar ronda', foldAllB('.card > .rot')) : foldAllBt('.card > .rot')}
      ${L && L.length ? html`<div class="round-cols" data-results>${cardList}</div>` : cardList}
      ${theirOwn}`;
}
// Em Configurações › Opções, o cartão Rondas: o Modo avançado, o aviso (o que vale para todas: o horário, quem recebe e o Testar; a chave e o prazo
// de cada uma ficam no cartão dela, em Mais › Rondas) e as Últimas rondas, recolhidas
/* O Resumo do dia e o da semana no celular (a IA lê os apps no horário); desligados de início */
export function summaryCard(e) {
  if (!e.apps.length) return '';
  if (S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; loadRounds(); }
  const R = e.resumo || {}, on = !!(R.dia || R.semana);
  return html`<section class="card" id="resumo">${hdr('sun', 'Resumo')}
      <div class="line-sw"><div>${rowTitle('sun', 'Resumo do dia')}<span>Todo dia, no celular: a agenda, as tarefas, as contas, o tempo e o que foge do costume.</span></div>
        <button class="sw${R.dia ? ' on' : ''}" data-a="resumo-dia" role="switch" aria-checked="${!!R.dia}" aria-label="Resumo do dia"></button></div>
      <div class="line-sw"><div>${rowTitle('calendar', 'Resumo da semana')}<span>Aos domingos: os gastos, o que ficou parado e a semana que vem.</span></div>
        <button class="sw${R.semana ? ' on' : ''}" data-a="resumo-semana" role="switch" aria-checked="${!!R.semana}" aria-label="Resumo da semana"></button></div>
      ${on ? html`<div class="sub-op"><div class="sub-box" id="summary-notice">
        <div class="form-field">${label('summary-time', 'clock', 'Horário')}<select id="summary-time" class="inp" data-resumo-hora aria-label="Horário do resumo">${HOURS.map(h => html`<option value="${h}" .selected=${live(h === R.hora)}>${h}</option>`)}</select></div>
        ${whoGets(R, 'resumo-pessoa', 'resumo-testar')}</div></div>` : ''}
    </section>`;
}
