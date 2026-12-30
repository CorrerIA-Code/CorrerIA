/* O cartão do Uso da IA: os números, as barras dos 7 dias, o custo, as notas e os últimos pedidos. */
import { attrs, html, live } from "./lit.js";
/* global USAGE_APP -- de cada app */
/* O mesmo desenho em todos os apps: os números, as barras (um toque mostra o dia embaixo), o custo (só com custo), as notas numa dobra e, por
   último, os Últimos pedidos. No computador, o cartão na largura toda: o histórico à esquerda e os pedidos à direita, abertos de início. O USAGE_APP
   de cada app diz os nomes das classes, os ícones e o que muda: { grade, quadro, rotulo, valor(v), nota, dobra, lista, ic(nome), toque(dia) → os
   atributos da barra, mil(tokens), num(n), dia(d, hoje), openai } */
export const WEEKDAY_ABBR = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
export const weekday = d => WEEKDAY_ABBR[new Date(d + 'T12:00:00').getDay()];
// o Claude, o Gemini, o ChatGPT e o OpenRouter do CorrerIA (central_ai.py): o mesmo nome em todos os apps
export const IA_CENTRAL = { 'correria.claude': 'Claude pelo CorrerIA', 'correria.gemini': 'Gemini pelo CorrerIA', 'correria.chatgpt': 'ChatGPT pelo CorrerIA', 'correria.openrouter': 'OpenRouter pelo CorrerIA' };
export const shortUsd = n => (n > 0 && n < 0.01 ? 'menos de US$\u00a00,01' : `US$\u00a0${(Math.round(n * 100) / 100).toFixed(2).replace('.', ',')}`);
export const usdRequest = v => `US$\u00a0${(v >= 0.01 ? v.toFixed(2) : v.toFixed(4)).replace('.', ',')}`;  // o de um pedido, com os milésimos
// função, e não const: há tela que a usa já ao carregar
export function site(href, text) { return html`<a href="${href}" target="_blank" rel="noopener noreferrer">${text}</a>`; }

export const usageNum = n => (USAGE_APP.num ? USAGE_APP.num(n || 0) : String(n || 0));
export const usageRequests = n => `${usageNum(n)} ${n === 1 ? 'pedido' : 'pedidos'}`;
export const rejectedUsage = n => `${usageNum(n)} ${n > 1 ? 'recusados' : 'recusado'} pelo limite`;
export const usageRest = x => `${x.erros ? `, ${usageNum(x.erros)} com erro` : ''}${x.cota ? `, ${rejectedUsage(x.cota)}` : ''}`;
export const longDayUsage = (d, today) => (USAGE_APP.dia ? USAGE_APP.dia(d, today) : d === today ? 'Hoje' : `${weekday(d)[0].toUpperCase() + weekday(d).slice(1)}, ${d.slice(8, 10)}/${d.slice(5, 7)}`);
export function boardUsage(name, value, underneath = '', className = '') {
  const A = USAGE_APP;
  return html`<div class="${A.quadro}${className}"><span class="${A.rotulo}">${name}</span>${A.valor ? A.valor(value) : html`<span class="v">${value}</span>`}${underneath && html`<span class="s${underneath.alerta ? ' warning' : ''}">${underneath.alerta || underneath}</span>`}</div>`;
}
export function boardsUsage(u) {
  const one = (name, t) => boardUsage(name, usageNum(t.chamadas), t.cota ? { alerta: rejectedUsage(t.cota) } : t.erros ? { alerta: `${usageNum(t.erros)} com erro` } : `≈ ${USAGE_APP.mil(t.tokens)} tokens`);
  return [one('Hoje', u.hoje), one('7 dias', u.semana), one('Este mês', u.mes)];
}
// o dia escolhido nas barras: o de hoje, se não há outro (sem nenhum dia, nenhum)
export const todayUsage = u => (u.dias[u.dias.length - 1] || {}).dia;
export const chosenUsage = (u, day) => (u.dias.some(x => x.dia === day) ? day : todayUsage(u));
export function usageBars(u, day) {
  const today = todayUsage(u), max = Math.max(1, ...u.dias.map(x => x.chamadas || 0));
  return u.dias.map(x => {
    const name = `${longDayUsage(x.dia, today)}: ${usageRequests(x.chamadas)}${usageRest(x)}`;
    return html`<button type="button" class="usage-bar" ${attrs(USAGE_APP.toque(x.dia))} aria-pressed="${x.dia === day}" aria-label="${name}" title="${name}"><i style="height:${x.chamadas ? Math.max(4, Math.round(x.chamadas / max * 100)) : 0}%"></i></button>`;
  });
}
export const usageLegend = u => html`<div class="usage-day-count" aria-hidden="true">${u.dias.map(x => html`<span>${x.dia === todayUsage(u) ? 'hoje' : weekday(x.dia)}</span>`)}</div>`;
export const usageDay = (u, day) => { const x = u.dias.find(d => d.dia === day); return html`${longDayUsage(day, todayUsage(u))}: <b>${usageRequests(x.chamadas)}</b>${usageRest(x)}.`; };
// um pedido da lista: detalhes, os pedaços da linha de baixo; motivo, o erro que a IA deu
export const lastUsage = ({ nome: name, ia, erro: error, detalhes: details, motivo: reason }) => html`<li><b>${name}</b>${ia ? html`<span>${ia}</span>` : ''}${error ? html`<span class="r-error">${error}</span>` : ''}
  <span class="t">${details.filter(Boolean).join(' · ')}</span>${reason ? html`<span class="usage-reason">${reason}</span>` : ''}</li>`;
export const usageSeconds = s => `${String(s).replace('.', ',')} s`;
export function usageBody(u, { dia: day, aberto: isOpen, custo: cost = '', notas: notesList = '', ultimos: latest, capHoje: capToday }) {
  const A = USAGE_APP, open = isOpen ?? matchMedia('(min-width: 1000px)').matches;
  // só do outro dia escolhido: os números de hoje já estão no quadrinho
  const cap = !day || (day === todayUsage(u) && !capToday) ? '' : html`<p class="usage-cap" aria-live="polite">${usageDay(u, day)}</p>`;
  return html`<div class="usage-cols"><div class="usage-hist"><div class="${A.grade}">${boardsUsage(u)}</div>
    <div class="usage-chart" role="group" aria-label="Pedidos à IA nos últimos 7 dias">${usageBars(u, day)}</div>
    ${usageLegend(u)}
    ${cap}
    ${cost}
    ${foldWhere(notesList)}</div>
    <div class="usage-cons"><details class="usage-last" ?open=${live(!!open)}><summary>${A.ic('seta')}${A.ic('relogio')}Últimos pedidos${latest.length ? ` (${latest.length})` : ''}</summary><ul>${latest.length ? latest.map(lastUsage) : html`<li>Nenhum pedido.</li>`}</ul></details></div></div>`;
}

/* O custo: v, o de hoje, o dos 7 dias e o do mês; linhas, o mês por tipo ({ nome, usd, tokens, chamadas, buscas }), cada uma com o nome do app;
   meio, o que vai entre os quadros e a lista (o Agrupar por) */
export const usageTitle = title => html`<div class="usage-sec">${USAGE_APP.ic('carteira')}${title}</div>`;
export function usageCost(v, rows, { titulo: title = usageTitle('Custo pelo CorrerIA'), meio: middle = '' } = {}) {
  const one = (name, n) => (n > 0 && n < 0.01 ? boardUsage(name, 'US$\u00a00', 'menos de 1 centavo', ' money-tile') : boardUsage(name, shortUsd(n), '', ' money-tile'));
  const times = (n, single, several) => (n > 0 ? ` · ${n} ${n === 1 ? single : several}` : '');
  return html`${title}
    <div class="${USAGE_APP.grade}">${one('Hoje', v[0])}${one('7 dias', v[1])}${one('Este mês', v[2])}</div>
    ${middle}
    ${rows.length ? html`<ul class="${USAGE_APP.lista || 'usage-cost'}" aria-label="Custo neste mês">${rows.map(x => html`<li><b>${x.nome}</b><span class="v">${shortUsd(x.usd)}</span><span class="t">${USAGE_APP.mil(x.tokens)} tokens${times(x.chamadas, 'pedido', 'pedidos')}${times(x.buscas, 'busca', 'buscas')}</span></li>`)}</ul>` : ''}`;
}

// onde ver o consumo e o saldo de cada IA em uso, uma nota por provedor, com o site
export const AI_PROVIDERS = [
  [/openrouter/, () => html`OpenRouter: veja o consumo em ${site('https://openrouter.ai/activity', 'openrouter.ai/activity')} e o crédito em ${site('https://openrouter.ai/credits', 'openrouter.ai/credits')}.`],
  [/google|gemini/, () => html`Gemini: veja o consumo e o limite no ${site('https://aistudio.google.com/', 'Google AI Studio')}, em Dashboard › Usage. O saldo fica em Billing.`],
  [/openai|chatgpt|gpt/, () => (USAGE_APP.openai ? USAGE_APP.openai() : html`OpenAI: veja o consumo e o custo em ${site('https://platform.openai.com/usage', 'platform.openai.com/usage')}.`)],
  [/anthropic|claude/, () => html`Claude: veja o consumo e o custo no ${site('https://platform.claude.com/usage', 'Claude Console')}. O saldo fica em ${site('https://platform.claude.com/settings/billing', 'Billing')}.`],
];
/* emUso: a IA de cada uso; usadas: as dos últimos pedidos; entidades ({ id, nome }): as do Home Assistant. As do CorrerIA usam a chave de lá: o
   consumo fica no Uso da IA dele. todas pelo CorrerIA, só a nota dele (as chamadas de antes não contam). A nota de cada provedor só para a IA que o
   app chama pelo Home Assistant; na padrão de lá, o provedor das IAs de lá, se for um só; sem provedor conhecido, nenhuma */
export function aiNotes({ emUso: inUse, usadas: used = [], entidades: entities, daCentral: fromCentral = id => !!IA_CENTRAL[id], pelaPadrao: byDefault = true }) {
  const everyOne = inUse.every(fromCentral) ? inUse : [...inUse, ...used], ids = everyOne.filter(id => !fromCentral(id)), notesList = [];
  if (everyOne.some(fromCentral)) notesList.push('Claude, Gemini e ChatGPT pelo CorrerIA: o consumo e o custo ficam no Uso da IA do CorrerIA; o limite de cada módulo, em Chaves para os módulos.');
  if (!ids.length) return notesList;
  const finds = t => AI_PROVIDERS.filter(([re]) => re.test(t.toLowerCase())), spoken = e => `${e.id} ${e.nome}`;
  let findings = finds(ids.map(id => { const e = entities.find(x => x.id === id); return e ? spoken(e) : id || ''; }).join(' '));
  if (!findings.length && byDefault) {
    const la = new Set(entities.flatMap(e => finds(spoken(e))));
    if (la.size === 1) findings = [...la];
  }
  return [...notesList, ...findings.map(([, note]) => note())];
}
export const usageNoteList = notesList => notesList.map(t => html`<p class="${USAGE_APP.nota}">${t}</p>`);
// fechada de início
export const foldWhere = ({ notas: notesList = [], aberta: opened } = {}) => (notesList.length ? html`<details class="${USAGE_APP.dobra || 'usage-where'}" ?open=${live(!!opened)}><summary>${USAGE_APP.ic('seta')}${USAGE_APP.ic('info')}Onde ver o consumo e o saldo</summary>${usageNoteList(notesList)}</details>` : '');
