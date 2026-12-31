/* Configurações: as conversas, os avisos e quem recebe. */
import { action, api, askFor } from "../api/server.js";
import { CH } from "../components/ai-card.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, againNewsBadge, came } from "../components/news-badge.js";
import { bqAttr, searchField } from "../components/search.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, label, rowTitle } from "../core/theme.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { attrs, asText, html, doMerge, live, nothing, chunks, valorVivo } from "../shared/lit.js";
import { PALETTE } from "../shared/palette.js";
import { toast } from "../shared/toast.js";
import { arrivalOptions } from "./arrival.js";
import { joinAnd } from "./boards.js";
import { brDay } from "./more.js";
import { iaOn, storeRounds, talkPlaces } from "./rounds-ask.js";
import { onPhone } from "./settings-apps.js";
import { SILENCES } from "./settings-house.js";
import { forWho } from "./settings-mcp.js";
import { leftOptions } from "./settings.js";
import { memoryCost } from "../shared/memory-cost.js";

/* ---------- Configurações › Opções › Tela cheia: em quanto tempo sem uso a Conversa recolhe sozinha */
/* ---------- Configurações › Opções › Conversas: as conversas paradas há mais de tantos dias saem sozinhas (as da tela e as mensagens do WhatsApp),
   para não ficarem guardadas para sempre */
/* As prontas e, no fim, o Outro (o lápis), que abre o número embaixo, como no prazo das rondas. Nada muda até o Salvar do lado dele (menos dias
   apagam conversas na hora). O guardado que não é uma das prontas abre com o Outro marcado. O servidor aceita a mesma faixa (DELETE_MAX e
   COLLECT_MAX) */
export const DURATIONS = {
  apagar_dias: { a: 'apagar-dias', nome: 'Guardar as conversas por', icone: 'calendar', prontas: [7, 30, 90, 0], inicio: 30, de: 0, max: 3650, un: 'dias', rotulo: 'Dias', uns: ['dia', 'dias'],
    dito: q => (q ? `As conversas sem uso por ${q} saem sozinhas` : 'As conversas ficam guardadas') },
  recolher: { a: 'recolher', nome: 'Recolher a Conversa sozinha', icone: 'hourglass', prontas: [1, 3, 5, 10], inicio: 3, de: 1, max: 120, un: 'min', rotulo: 'Minutos', uns: ['minuto', 'minutos'],
    dito: q => `Recolhe depois de ${q} sem uso` },
  // As planilhas do Google (ler e gravar: fora do config; nomes e icones: os das prontas)
  google_cada: { a: 'google-cada', nome: 'Atualizar as planilhas', icone: 'calendar', prontas: [1, 7, 0], inicio: 1, de: 0, max: 365, rotulo: 'Dias', uns: ['dia', 'dias'],
    nomes: { 1: 'Todo dia', 7: 'Toda semana', 0: 'Só quando eu pedir' }, icones: { 0: 'hand' }, ler: e => (e.google || {}).cada, gravar: (n, spoken) => action('google/quando', { cada: n }, spoken),
    dito: q => (!q ? 'As listas atualizam só quando você pedir' : `As listas atualizam ${{ '1 dia': 'todo dia', '7 dias': 'toda semana' }[q] || `a cada ${q}`}`) },
  // Os e-mails do governo: guardado em minutos, com o Outro em horas (o vezes)
  gov_minutos: { a: 'gov-minutos', nome: 'Conferir a cada', icone: 'clock', prontas: [15, 30, 60, 360, 1440], inicio: 60, de: 15, max: 168, vezes: 60, rotulo: 'Horas', uns: ['hora', 'horas'],
    nomes: { 15: '15 min', 30: '30 min', 60: '1 hora', 360: '6 horas', 1440: '1 dia' }, ler: e => (e.emails || {}).minutos, gravar: (n, spoken) => action('emails/mudar', { minutos: n }, spoken),
    dito: q => `Confere os e-mails a cada ${q}` },
};
/* Os números que a casa escolhe (services/number_options.py): ficam em numeros, e 0 é o Sem limite dos que têm */
export const amount = (v, uns) => `${v}${uns[1] === '%' ? '' : ' '}${uns[v === 1 ? 0 : 1]}`;
const houseNumber = (k, T) => { DURATIONS[k] = { a: 'numero', de: T.unlimited ? 0 : T.low, rotulo: T.nome, ...T, nomes: { ...Object.fromEntries(T.prontas.map(v => [v, v ? amount(v, T.uns) : T.unlimited])), ...T.nomes },
  ler: e => (e.numeros || {})[k], gravar: (n, spoken) => action('config', { numeros: { [k]: n } }, spoken), dito: q => `${T.nome}: ${q || T.unlimited}` }; };
houseNumber('conversa_mensagens', { nome: 'Quantas mensagens a IA lembra', icone: 'conversas', prontas: [8, 16, 30, 60], inicio: 16, low: 4, max: 60, uns: ['mensagem', 'mensagens'], nomes: { 8: '8', 16: '16', 30: '30', 60: '60' } });
houseNumber('conversa_horas', { nome: 'A conversa recomeça depois de', icone: 'clock', prontas: [6, 12, 24, 72], inicio: 12, low: 1, max: 72, uns: ['hora', 'horas'] });
houseNumber('celular_dias', { nome: 'Guardar por', icone: 'calendar', prontas: [7, 30, 90, 0], inicio: 7, low: 1, max: 365, unlimited: 'Sempre', uns: ['dia', 'dias'] });
houseNumber('modulo_espera', { nome: 'Esperar um módulo por', icone: 'hourglass', prontas: [4, 8, 15], inicio: 4, low: 2, max: 30, uns: ['segundo', 'segundos'], nomes: { 4: '4 s', 8: '8 s', 15: '15 s' } });
houseNumber('leitor_espera', { nome: 'Esperar uma página por', icone: 'hourglass', prontas: [40, 60, 90], inicio: 40, low: 20, max: 120, uns: ['segundo', 'segundos'], nomes: { 40: '40 s', 60: '1 min', 90: '1 min 30' } });
houseNumber('chrome_minutos', { nome: 'Fechar sem uso depois de', icone: 'hourglass', prontas: [5, 20, 60, 0], inicio: 20, low: 5, max: 240, unlimited: 'Nunca', uns: ['minuto', 'minutos'], nomes: { 5: '5 min', 20: '20 min', 60: '1 hora' } });
houseNumber('bateria_fraca', { nome: 'Avisar a bateria com', icone: 'battery', prontas: [10, 20, 30], inicio: 20, low: 5, max: 50, uns: ['%', '%'] });
export const timeOf = k => { const T = DURATIONS[k], n = T.ler ? T.ler(S.e || {}) : (S.e || {})[k]; return Number.isInteger(n) && n >= T.de && n <= T.max * (T.vezes || 1) ? n : T.inicio; };
// o que se escreve no número fica no S.num: a tela redesenha sozinha a cada poucos segundos, e o campo nascia vazio de novo
export const typed = (id, kept) => S.num[id] != null ? S.num[id] : kept;
/** O que se escreveu já foi: o campo volta vazio. */
export function clearTyped(...ids) { ids.forEach(id => delete S.num[id]); render(); }
// Sem a Conversa, o tempo vale para o que mais abre ao lado do painel: as Anotações e a Rádio
export const nameOfDuration = k => (k === 'recolher' && !iaOn(S.e) ? 'Recolher sozinho o que abre ao lado' : DURATIONS[k].nome);
export function weatherChoice(k) {
  const T = DURATIONS[k], n = timeOf(k), id = 'time-' + k, other = !!S.outro[k] || !T.prontas.includes(n);
  const chip = (v, txt, on, iconName) => html`<button role="radio" aria-checked="${on}" class="chip${on ? ' on' : ''}" data-a="${T.a}" data-k="${k}" data-v="${v}">${ic(iconName, 'ic-s')}${txt}</button>`;
  return html`<div class="chips-time" role="radiogroup" aria-label="${nameOfDuration(k)}">${T.prontas.map(v => chip(v, (T.nomes || {})[v] || (v ? `${v} ${T.un}` : 'Sempre'), !other && n === v, (T.icones || {})[v] || (v ? T.icone : 'check')))}${chip('outro', 'Outro', other, 'pencil')}</div>
        ${other ? html`<div class="ch-ed-new round-other"><input id="${id}" class="inp" type="text" inputmode="numeric" data-digitos maxlength="${String(T.max).length}" autocomplete="off" aria-label="${T.rotulo}" placeholder="${T.rotulo}" .value=${valorVivo(typed(id, T.prontas.includes(n) ? '' : Math.round(n / (T.vezes || 1))))}>
          <button class="btn pri" id="${id}-ok" data-a="tempo-salvar" data-k="${k}">${ic('check', 'ic-s')}Salvar</button></div><span class="tip-text">De ${T.low || 1} a ${amount(T.max, T.uns)}.</span>` : ''}`;
}
export function conversationsCard() {
  // O que a opção faz vai no lead, em cima do campo; embaixo, nada
  const channels = (S.e.config || {}).whatsapp || (S.e.telegram || {}).on;
  return html`<section class="card" id="conversas-velhas">${hdr('conversas', 'Conversas')}
      <p class="lead">Apaga sozinho as conversas paradas${channels ? `, ${talkPlaces(S.e, 'da tela', 'do')}` : ''}.</p>
      <div class="form-field">${rowTitle('clock', 'Guardar as conversas por')}
        ${weatherChoice('apagar_dias')}</div></section>`;
}
/* ---------- Mais › Rondas: um cartão por ronda, o aviso de cômodo sem ronda (uma chave, como nos outros apps, com o prazo num quadro embaixo: 15,
   30, 45 ou Outro) e as últimas rondas */
export const ROUND_DAYS = [15, 30, 45];
export function loadRounds() {
  return api.rondas().then(r => { S.rondas = r.rondas || []; S.avisoPessoas = r.aviso || null; storeRounds(r); came('rondas'); render(); }).catch(err => { S.rondas = S.rondas || []; WAS_MISSING.rondas = err; if (S.rondas.length) toast(err.message); render(); });
}
// O aviso no celular, como nos outros apps: o Horário (de meia em meia hora, sem AM/PM), o Quem recebe (um botão por pessoa da casa; o app olha para
// a pessoa, nunca para um aparelho) e o Testar no meu celular
export const HOURS = Array.from({ length: 48 }, (_, i) => `${String(i >> 1).padStart(2, '0')}:${i % 2 ? '30' : '00'}`);
export function whoGets(R, thePerson = 'ronda-pessoa', toTest = 'ronda-testar', nobody = '') {
  const P = S.avisoPessoas, to = new Set(R.para || []);
  const me = P && P.pessoas ? P.pessoas.find(p => p.eu) : null;
  const why = !P || !P.pessoas ? (P && P.erro) || '' : !me ? 'Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).' : !me.celular ? ofHome().semCelular : '';
  let h = doMerge(rowTitle('users', 'Quem recebe'));
  if (P === undefined) h = doMerge(h, html`<span class="tip-text">Procurando as pessoas da casa…</span>`);
  else if (!P || !P.pessoas) h = doMerge(h, html`<span class="tip-text">${(P && P.erro) || 'Não consegui ver as pessoas da casa.'}</span>`);
  else if (!P.pessoas.length) h = doMerge(h, html`<span class="tip-text">Nenhuma pessoa da casa no Home Assistant.</span>`);
  else {
    // A pessoa com a cor da CronologIA (p.cor, achada pelo nome no servidor): o pontinho no lugar do ícone e, marcada, o fundo com 18% da cor e a
    // borda na cor (.who-p.pcor); sem cor, como antes
    const personColorOf = p => PALETTE.find(c => c.id === p.cor);
    h = doMerge(h, html`<div class="who">${P.pessoas.map(p => html`<button class="who-p${to.has(p.id) ? ' on' : ''}${personColorOf(p) ? ' pcor' : ''}" data-a="${thePerson}" data-v="${p.id}" aria-pressed="${to.has(p.id)}" style=${personColorOf(p) ? `--c:${personColorOf(p).fill}` : nothing}>${personColorOf(p) ? html`<i class="pdot" aria-hidden="true"></i>` : ic('user', 'ic-s')}<b>${p.nome}</b>${p.celular ? '' : html`<span>sem celular</span>`}</button>`)}</div>`);
    const without = P.pessoas.filter(p => to.has(p.id) && !p.celular).map(p => p.nome);
    h = doMerge(h, (nobody && !P.pessoas.some(p => to.has(p.id))) ? html`<span class="tip-text">${nobody}</span>` : '');
    h = doMerge(h, without.length ? html`<span class="tip-text">Sem celular para ${without.join(', ')}: ${ofHome().comoLigar}</span>` : '');
  }
  return html`<div class="form-field">${h}</div><button class="btn out op-test" data-a="${toTest}" ?disabled=${!(me && me.celular)}>${ic('send', 'ic-s')}Testar no meu celular</button>${why ? html`<p class="tip-text op-why">${why}</p>` : ''}`;  // O porquê na tela (no celular o title não aparece)
}
// O cartão em Configurações › Integrações, depois do IA: o que a casa pediu para a IA lembrar, em toda conversa e em todos os apps
export function loadMemories() {
  return askFor('lembrancas').then(r => { S.lembrancas = r.lembrancas || []; came('memoria'); render(); }).catch(err => { S.lembrancas = S.lembrancas || []; WAS_MISSING.memoria = err; render(); });
}
export function memoryCard() {
  if (!S.lembrancas && !S.lembPedidas) { S.lembPedidas = true; loadMemories(); }
  const L = S.lembrancas;
  // O campo no alto da lista filtra as frases
  return html`<section class="card" id="memoria-ia">${hdr('sparkles', 'Memória da IA')}
        <p class="lead">O que você escreve aqui a IA lembra em toda conversa, em todos os módulos. ${memoryCost(L)}</p>
        <div class="form-field">${label('lembrar-texto', 'pencil', 'O que lembrar')}
          <textarea id="lembrar-texto" class="inp" data-escrito rows="1" maxlength="4000" placeholder="Creme é sempre da categoria Higiene" .value=${valorVivo(typed('lembrar-texto', ''))}></textarea></div>
        <div class="data-actions mem-actions"><button class="btn new-button" data-a="lembrar-nova">${ic('plus', 'ic-s')}Adicionar na memória</button></div>
        ${WAS_MISSING.memoria && !(L || []).length ? againNewsBadge('memoria') : ''}${L && L.length > 1 ? searchField('mem', 'Procurar na memória') : ''}
        ${L && L.length ? html`<ul class="reminders">${L.map(x => html`<li ${attrs(bqAttr('mem', x.texto, x.app || '', x.quem || ''))}><span><b>${x.texto}</b><small>${[shortDate(x.em), x.app, x.quem].filter(Boolean).join(' · ')}</small></span>
          <button class="bt-icon" data-a="lembrar-apagar" data-v="${x.id}" tabindex="-1" aria-label="Apagar">${ic('trash', 'ic-s')}</button></li>`)}</ul>` : ''}</section>`;
}
/* ---------- criar e mudar rondas (Mais › Rondas › Editar ou Nova ronda). No modo simples: o nome, se é por cômodo, quais etapas prontas
   entram, a ordem e a pergunta de cada uma. O modo avançado (uma chave na tela Rondas) deixa escrever o que a IA lê em cada etapa e
   criar etapas livres, com qualquer leitura dos apps ligados. */
export function loadEditor() {
  return askFor('rondas/editor').then(r => { S.editor = r; render(); }).catch(err => { toast(err.message); render(); });
}
/* O Despertador de amanhã: o Horário, quanto antes do compromisso, quem recebe e quem tem um celular que não conta o despertador */
const WAKE_BEFORE = [[30, '30 minutos'], [60, '1 hora'], [90, '1 hora e meia']];
export function loadExp() {
  return askFor('despertador').then(r => { S.desp = r; came('desp'); render(); }).catch(err => { WAS_MISSING.desp = err; render(); });
}
function wakeOptions(D) {
  if (!S.despPedido) { S.despPedido = true; loadExp(); }
  const other = S.despOutro || !WAKE_BEFORE.some(([n]) => n === D.folga), folks = (S.avisoPessoas || {}).pessoas || [];
  const chip = (v, txt, on, iconName) => html`<button role="radio" aria-checked="${on}" class="chip${on ? ' on' : ''}" data-a="desp-antes" data-v="${v}">${ic(iconName, 'ic-s')}${txt}</button>`;
  const without = folks.filter(p => D.para.includes(p.id) && ((S.desp || {}).sem || []).includes(p.id)).map(p => p.nome);
  return html`<div class="form-field">${label('expense-time', 'clock', 'Horário')}<select id="expense-time" class="inp" data-desp-hora aria-label="Horário do aviso">${HOURS.map(h => html`<option value="${h}" .selected=${live(h === D.hora)}>${h}</option>`)}</select></div>
      <div class="form-field">${rowTitle('hourglass', 'Quanto antes do compromisso')}
        <div class="chips-time" role="radiogroup" aria-label="Quanto antes do compromisso">${WAKE_BEFORE.map(([n, txt]) => chip(n, txt, !other && D.folga === n, 'clock'))}${chip('outro', 'Outro', !!other, 'pencil')}</div>
        ${other ? html`<div class="ch-ed-new round-other"><input id="expense-other" class="inp" type="text" inputmode="numeric" data-digitos maxlength="3" autocomplete="off" aria-label="Minutos" placeholder="Minutos" .value=${valorVivo(typed('expense-other', WAKE_BEFORE.some(([n]) => n === D.folga) ? '' : D.folga))}>
          <button class="btn pri" data-a="desp-outro">${ic('check', 'ic-s')}Salvar</button></div>` : ''}</div>
      ${whoGets({ para: D.para }, 'desp-pessoa', 'desp-testar', 'Escolha quem recebe.')}
      ${WAS_MISSING.desp ? againNewsBadge('desp') : without.length ? html`<p class="tip-text">${joinAnd(without)}: o CorrerIA não vê o despertador. ${ofHome().ha ? 'No Android, ligue o sensor do próximo alarme no app do Home Assistant. No iPhone, o aviso é só da bateria fraca.' : onPhone('Despertador')}</p>` : ''}`;
}
/** O Não avisar entre: as horas em que a casa dorme; o urgente passa sempre. */
function quietField({ de: src = '', ate: until = '' }) {
  const i = SILENCES.findIndex(([a, b]) => a === src && b === until), other = !!S.outro.quieto || i < 0;
  const chip = (v, on, icon, name) => html`<button class="chip${on ? ' on' : ''}" data-a="quieto" data-v="${v}" role="radio" aria-checked="${on}">${ic(icon, 'ic-s')}${name}</button>`;
  const time = (id, icon, name, v) => html`<div class="form-field">${label(id, icon, name)}<input id="${id}" class="inp" type="text" inputmode="numeric" data-hora maxlength="5" autocomplete="off" placeholder="${name === 'De' ? '22:00' : '07:00'}" .value=${valorVivo(typed(id, v))}></div>`;
  return html`<div class="form-field" id="quiet-hours">${rowTitle('moon', 'Não avisar entre')}
        <div class="chips-time" role="radiogroup" aria-label="Não avisar entre">${SILENCES.map(([a, b], n) => chip(n, !other && n === i, a ? 'moon' : 'bell', a ? `${a} às ${b}` : 'Avisar sempre'))}${chip('outro', other, 'pencil', 'Outro')}</div>
        ${other ? html`<div class="two-hours">${time('quiet-from', 'moon', 'De', src)}${time('quiet-until', 'sun', 'Até', until)}<button class="btn pri" id="quiet-ok" data-a="quieto-salvar">${ic('check', 'ic-s')}Salvar</button></div>` : ''}
        <span class="tip-text">Os avisos que podem esperar saem quando esse horário acaba${(S.e.apps || []).some(a => a.app === 'cronologia') ? ', aqui e no CronologIA' : ''}. O urgente passa sempre.</span></div>`;
}
export function noticesCard(e) {
  const A = e.avisos || {}, Q = A.saiu || {}, D = A.desp || {}, G = A.chegada || {}, ais = ['claude', 'gemini', 'chatgpt'].filter(p => ((e.central || {})[p] || {}).chave).map(p => CH[p].nome);
  if ((ais.length || A.urgente || Q.on || D.on || G.on) && S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; loadRounds(); }  // com as pessoas do Quem recebe
  const admins = (S.avisoPessoas || {}).urgente;  // Quem administra e tem celular; sem a resposta do Home Assistant, nada
  const key = (a, on, iconName, name, sentence, labelText) => html`<div class="line-sw"><div>${rowTitle(iconName, name)}<span>${sentence}</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="${a}" role="switch" aria-checked="${!!on}" aria-label="${labelText}"></button></div>`;
  return html`<section class="card" id="avisos">${hdr('bell', 'Avisos')}
      ${e.apps.length ? key('aviso-parado', A.parado, 'plug', 'Módulo parado', ofHome().ha ? 'Depois de 30 minutos sem resposta de um módulo, avisa no sino do Home Assistant.' : 'Depois de 30 minutos sem resposta de um módulo, avisa quem administra o site.', 'Aviso de módulo parado') : ''}
      ${!ofHome().aparelhos ? '' : key('aviso-urgente', A.urgente, 'alert', 'Correção urgente', 'Quando sai a correção de uma falha grave da sua versão do Home Assistant, avisa no celular quem administra.', 'Aviso de correção urgente')}
      ${A.urgente && admins && ofHome().aparelhos ? forWho(admins, 'urgente-para') : ''}
      ${A.urgente && A.urgente_sem_ler && ofHome().aparelhos ? html`<p class="tip-text" id="urgent-no-read">Desde ${brDay(A.urgente_sem_ler)} o CorrerIA não consegue ler a lista de falhas do Home Assistant. Até ela voltar, veja se há versão nova em Configurações › Sistema › Atualizações, no Home Assistant.</p>` : ''}
      ${!ofHome().aparelhos ? '' : key('aviso-saiu', Q.on, 'door-open', 'Saiu e esqueceu ligado', 'Cinco minutos depois que o último sai de casa, avisa no celular o que ficou ligado ou aberto.', 'Saiu e esqueceu ligado')}
      ${Q.on && ofHome().aparelhos ? html`<div class="sub-op"><div class="sub-box" id="left-notice">${leftOptions(Q)}</div></div>` : ''}
      ${manages() ? key('aviso-chegada', G.on, 'casa', 'Chegou em casa', 'Avisa no celular quando a pessoa chega e, na hora marcada, se ela ainda não chegou.', 'Chegou em casa')
  : G.on ? html`<div class="line-sw"><div>${rowTitle('casa', 'Chegou em casa')}<span>Quem administra escolhe quem é acompanhado.</span></div></div>` : ''}
      ${G.on ? html`<div class="sub-op"><div class="sub-box" id="arrival-notice">${arrivalOptions()}</div></div>` : ''}
      ${e.apps.some(a => a.app === 'cronologia') ? chunks([key('aviso-desp', D.on, 'alarm-clock', 'Despertador de amanhã', 'Na véspera, avisa no celular se o despertador vai tocar tarde para o primeiro compromisso da manhã, ou se não há despertador.', 'Despertador de amanhã'), D.on ? html`<div class="sub-op"><div class="sub-box" id="expense-notice">${wakeOptions(D)}</div></div>` : '']) : ''}
      ${ais.length ? key('aviso-modelo', A.modelo, 'sparkles', 'Modelo novo de IA', `Quando sai um modelo do ${ais.join(', do ').replace(/, (?!.*, )/, ' ou ')}, ou 30 dias antes de o escolhido sair do ar, avisa no celular quem você escolher.`, 'Aviso de modelo novo de IA') : ''}
      ${ais.length && A.modelo ? html`<div class="sub-op"><div class="sub-box" id="template-notice">${whoGets(A, 'modelo-pessoa', 'modelo-testar')}</div></div>` : ''}
      ${quietField(e.quieto || {})}
      ${ofHome().aparelhos ? html`<div class="form-field" id="weak-battery">${rowTitle('battery', 'Avisar a bateria com')}${weatherChoice('bateria_fraca')}
        <span class="tip-text">A partir de quanto a bateria é fraca: no quadro Baterias fracas, nos avisos${e.apps.some(a => a.app === 'inventario') ? ' e nas Pilhas fracas do InventarIA' : ''}.</span></div>` : ''}
    </section>`;
}
export function roundsCard(e) {
  if (!e.apps.length) return '';
  if (S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; loadRounds(); }
  if (!S.editor && !S.editorPedido) { S.editorPedido = true; loadEditor(); }
  const R = e.rondas || {}, H = R.historico || [], av = !!(S.editor && S.editor.avancado);
  const someOne = Object.values(R.prazos || {}).some(n => n > 0);
  const name = id => ((S.rondas || []).find(r => r.id === id) || {}).nome || id;
  const last = chunks(H.map(x => html`<li><b>${x.onde || name(x.ronda)}</b><span>${shortDate(x.em)}${x.pessoa ? ' · ' + asText(x.pessoa) : ''}</span></li>`));
  // Desligadas, só a chave
  const key = html`<div class="line-sw" id="rounds-key"><div>${rowTitle('ronda', 'Usar as Rondas')}<span>Um roteiro de perguntas pelos módulos, para não esquecer nada da casa, ${talkPlaces(S.e, 'na Conversa', 'no')}.</span></div>
        <button class="sw${R.escolha ? ' on' : ''}" data-a="rondas-ligar" role="switch" aria-checked="${!!R.escolha}" aria-label="Usar as Rondas"></button></div>`;
  if (!R.ligado) return html`<section class="card" id="rondas">${hdr('ronda', 'Rondas')}${key}</section>`;
  return html`<section class="card" id="rondas">${hdr('ronda', 'Rondas')}${key}
      <div class="line-sw rounds-av"><div>${rowTitle('sparkles', 'Modo avançado')}<span>Você escreve o que a IA lê em cada etapa e cria etapas livres.</span></div>
        <button class="sw${av ? ' on' : ''}" data-a="rd-avancado" role="switch" aria-checked="${av}" aria-label="Modo avançado"></button></div>
      <div class="line-sw" id="ronda-celular"><div>${rowTitle('bell', 'Avisar no celular')}<span>Quando uma ronda passa do prazo dela, avisa quem você escolher.</span></div>
        <button class="sw${R.celular ? ' on' : ''}" data-a="ronda-celular" role="switch" aria-checked="${!!R.celular}" aria-label="Avisar no celular"></button></div>
      ${R.celular ? html`<div class="sub-op"><div class="sub-box" id="ronda-aviso">${someOne ? '' : html`<p class="tip-text round-no-notice">${ic('alert', 'ic-s')}Ligue o prazo de cada ronda em Mais › Rondas.</p>`}
        <div class="form-field">${label('ronda-hora', 'clock', 'Horário')}<select id="ronda-hora" class="inp" data-ronda-hora aria-label="Horário do aviso">${HOURS.map(h => html`<option value="${h}" .selected=${live(h === R.hora)}>${h}</option>`)}</select></div>
        ${whoGets(R)}</div></div>` : ''}
      <details class="usage-last round-last" ?open=${live(!!S.rondaUltAberta)}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}Últimas rondas${H.length ? ` (${H.length})` : ''}</summary><ul>${last || html`<li>Nenhuma ronda.</li>`}</ul></details>
    </section>`;
}
/* Configurações › Opções › IAs conectadas, com o conector MCP e a Casa ligados: o Aprovar no celular, desligado de início. Ligado, Quem aprova (sem
   ninguém marcado, quem conectou a IA que pede) e o Testar no meu celular */
export function approveCard(e) {
  if (!(e.mcp && e.mcp.ligado && e.casa && e.casa.ligado) || !manages()) return '';  // De quem administra, como o servidor confere
  if (S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; loadRounds(); }  // traz também as pessoas da casa
  const A = e.aprovar || {};
  return html`<section class="card" id="aprovar">${hdr('plug', 'IAs conectadas')}
      <div class="line-sw" id="approve-key"><div>${rowTitle('lock', 'Aprovar no celular')}<span>Quando uma IA conectada pede para abrir uma porta ou mexer no alarme, o celular pergunta: Sim ou Não.</span></div>
        <button class="sw${A.ligado ? ' on' : ''}" data-a="aprovar-ligar" role="switch" aria-checked="${!!A.ligado}" aria-label="Aprovar no celular"></button></div>
      ${A.ligado ? html`<div class="sub-op"><div class="sub-box" id="approve-who">${whoApproves(e)}</div></div>` : ''}</section>`;
}
function whoApproves(e) {
  const P = S.avisoPessoas, G = P && P.pessoas, to = new Set((e.aprovar || {}).para || []), me = G && G.find(p => p.eu);
  let h = doMerge(rowTitle('users', 'Quem aprova')), why = '';
  if (!G) h = doMerge(h, html`<span class="tip-text">${P === undefined ? 'Procurando as pessoas da casa…' : (P && P.erro) || 'Não consegui ver as pessoas da casa.'}</span>`);
  else {
    const personColorOf = p => PALETTE.find(c => c.id === p.cor), missing = p => (p.sem_login ? 'sem login' : p.celular ? '' : 'sem celular');
    const button = (v, on, iconName, name, underneath, color) => html`<button class="who-p${on ? ' on' : ''}${color ? ' pcor' : ''}" data-a="aprovar-pessoa" data-v="${v}" aria-pressed="${on}" style=${color ? `--c:${color.fill}` : nothing}>${iconName}<b>${name}</b>${underneath ? html`<span>${underneath}</span>` : ''}</button>`;
    h = doMerge(h, html`<div class="who one">${button('', !to.size, ic('plug', 'ic-s'), 'Quem conectou a IA')}</div><div class="who">${G.map(p => button(p.id, to.has(p.id), personColorOf(p) ? html`<i class="pdot" aria-hidden="true"></i>` : ic('user', 'ic-s'), p.nome, missing(p), personColorOf(p)))}</div>`);
    // o que falta para quem vai receber: as pessoas marcadas ou, sem nenhuma, quem conectou cada IA
    const theyReceive = G.filter(p => (to.size ? to.has(p.id) : (e.mcp.conexoes || []).some(c => c.pessoa === p.nome && !c.so_ver && !c.saiu)));
    const names = f => theyReceive.filter(p => missing(p) === f).map(p => p.nome).join(', ');
    h = doMerge(h, names('sem login') ? html`<span class="tip-text">Sem login para ${names('sem login')}: ligue um usuário à pessoa no Home Assistant, em Configurações › Pessoas.</span>` : '');
    h = doMerge(h, names('sem celular') ? html`<span class="tip-text">Sem celular para ${names('sem celular')}: ${ofHome().comoLigar}</span>` : '');
    h = doMerge(h, (to.size && !theyReceive.length) ? html`<span class="tip-text">Quem aprovava saiu do Home Assistant. Escolha outra pessoa.</span>` : '');
    why = !me ? 'Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).' : !me.celular ? ofHome().semCelular : '';
  }
  return html`<div class="form-field">${h}</div><button class="btn out op-test" data-a="aprovar-testar" ?disabled=${!(me && me.celular)}>${ic('send', 'ic-s')}Testar no meu celular</button>${why ? html`<p class="tip-text op-why">${why}</p>` : ''}`;
}
export const shortDate = iso => { const m = /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec(String(iso || '')); return m ? `${m[3]}/${m[2]}/${m[1]} ${m[4]}:${m[5]}` : ''; };
