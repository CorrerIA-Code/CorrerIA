/* O cartão do Uso da IA: os números, as barras dos 7 dias, o custo, as notas e os últimos pedidos. */
import { attrs, html, live } from "./lit.js";
/* global USO_APP -- de cada app */
/* O mesmo desenho em todos os apps: os números, as barras (um toque mostra o dia embaixo), o custo (só com custo), as notas numa dobra e, por
   último, os Últimos pedidos. No computador, o cartão na largura toda: o histórico à esquerda e os pedidos à direita, abertos de início. O USO_APP
   de cada app diz os nomes das classes, os ícones e o que muda: { grade, quadro, rotulo, valor(v), nota, dobra, lista, ic(nome), toque(dia) → os
   atributos da barra, mil(tokens), num(n), dia(d, hoje), openai } */
export const DIA_SEM = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
export const diaSem = d => DIA_SEM[new Date(d + 'T12:00:00').getDay()];
// o Claude, o Gemini, o ChatGPT e o OpenRouter do CorrerIA (central_ia.py): o mesmo nome em todos os apps
export const IA_CENTRAL = { 'correria.claude': 'Claude pelo CorrerIA', 'correria.gemini': 'Gemini pelo CorrerIA', 'correria.chatgpt': 'ChatGPT pelo CorrerIA', 'correria.openrouter': 'OpenRouter pelo CorrerIA' };
export const usdCurto = n => (n > 0 && n < 0.01 ? 'menos de US$\u00a00,01' : `US$\u00a0${(Math.round(n * 100) / 100).toFixed(2).replace('.', ',')}`);
export const usdPedido = v => `US$\u00a0${(v >= 0.01 ? v.toFixed(2) : v.toFixed(4)).replace('.', ',')}`;  // o de um pedido, com os milésimos
// função, e não const: há tela que a usa já ao carregar
export function site(href, texto) { return html`<a href="${href}" target="_blank" rel="noopener noreferrer">${texto}</a>`; }

export const usoNum = n => (USO_APP.num ? USO_APP.num(n || 0) : String(n || 0));
export const usoPedidos = n => `${usoNum(n)} ${n === 1 ? 'pedido' : 'pedidos'}`;
export const usoRecusados = n => `${usoNum(n)} ${n > 1 ? 'recusados' : 'recusado'} pelo limite`;
export const usoResto = x => `${x.erros ? `, ${usoNum(x.erros)} com erro` : ''}${x.cota ? `, ${usoRecusados(x.cota)}` : ''}`;
export const usoDiaLongo = (d, hoje) => (USO_APP.dia ? USO_APP.dia(d, hoje) : d === hoje ? 'Hoje' : `${diaSem(d)[0].toUpperCase() + diaSem(d).slice(1)}, ${d.slice(8, 10)}/${d.slice(5, 7)}`);
export function quadroUso(nome, valor, embaixo = '', classe = '') {
  const A = USO_APP;
  return html`<div class="${A.quadro}${classe}"><span class="${A.rotulo}">${nome}</span>${A.valor ? A.valor(valor) : html`<span class="v">${valor}</span>`}${embaixo && html`<span class="s${embaixo.alerta ? ' alerta' : ''}">${embaixo.alerta || embaixo}</span>`}</div>`;
}
export function quadrosUso(u) {
  const um = (nome, t) => quadroUso(nome, usoNum(t.chamadas), t.cota ? { alerta: usoRecusados(t.cota) } : t.erros ? { alerta: `${usoNum(t.erros)} com erro` } : `≈ ${USO_APP.mil(t.tokens)} tokens`);
  return [um('Hoje', u.hoje), um('7 dias', u.semana), um('Este mês', u.mes)];
}
// o dia escolhido nas barras: o de hoje, se não há outro (sem nenhum dia, nenhum)
export const usoHoje = u => (u.dias[u.dias.length - 1] || {}).dia;
export const usoEscolhido = (u, dia) => (u.dias.some(x => x.dia === dia) ? dia : usoHoje(u));
export function barrasUso(u, dia) {
  const hoje = usoHoje(u), max = Math.max(1, ...u.dias.map(x => x.chamadas || 0));
  return u.dias.map(x => {
    const nome = `${usoDiaLongo(x.dia, hoje)}: ${usoPedidos(x.chamadas)}${usoResto(x)}`;
    return html`<button type="button" class="uso-bar" ${attrs(USO_APP.toque(x.dia))} aria-pressed="${x.dia === dia}" aria-label="${nome}" title="${nome}"><i style="height:${x.chamadas ? Math.max(4, Math.round(x.chamadas / max * 100)) : 0}%"></i></button>`;
  });
}
export const legendaUso = u => html`<div class="uso-dias" aria-hidden="true">${u.dias.map(x => html`<span>${x.dia === usoHoje(u) ? 'hoje' : diaSem(x.dia)}</span>`)}</div>`;
export const diaUso = (u, dia) => { const x = u.dias.find(d => d.dia === dia); return html`${usoDiaLongo(dia, usoHoje(u))}: <b>${usoPedidos(x.chamadas)}</b>${usoResto(x)}.`; };
// um pedido da lista: detalhes, os pedaços da linha de baixo; motivo, o erro que a IA deu
export const ultimoUso = ({ nome, ia, erro, detalhes, motivo }) => html`<li><b>${nome}</b>${ia ? html`<span>${ia}</span>` : ''}${erro ? html`<span class="r-erro">${erro}</span>` : ''}
  <span class="t">${detalhes.filter(Boolean).join(' · ')}</span>${motivo ? html`<span class="uso-motivo">${motivo}</span>` : ''}</li>`;
export const usoSegundos = s => `${String(s).replace('.', ',')} s`;
export function corpoUso(u, { dia, aberto, custo = '', notas = '', ultimos, capHoje }) {
  const A = USO_APP, abrir = aberto ?? matchMedia('(min-width: 1000px)').matches;
  // só do outro dia escolhido: os números de hoje já estão no quadrinho
  const cap = !dia || (dia === usoHoje(u) && !capHoje) ? '' : html`<p class="uso-cap" aria-live="polite">${diaUso(u, dia)}</p>`;
  return html`<div class="uso-cols"><div class="uso-hist"><div class="${A.grade}">${quadrosUso(u)}</div>
    <div class="uso-chart" role="group" aria-label="Pedidos à IA nos últimos 7 dias">${barrasUso(u, dia)}</div>
    ${legendaUso(u)}
    ${cap}
    ${custo}
    ${dobraOnde(notas)}</div>
    <div class="uso-cons"><details class="uso-ult" ?open=${live(!!abrir)}><summary>${A.ic('seta')}${A.ic('relogio')}Últimos pedidos${ultimos.length ? ` (${ultimos.length})` : ''}</summary><ul>${ultimos.length ? ultimos.map(ultimoUso) : html`<li>Nenhum pedido.</li>`}</ul></details></div></div>`;
}

/* O custo: v, o de hoje, o dos 7 dias e o do mês; linhas, o mês por tipo ({ nome, usd, tokens, chamadas, buscas }), cada uma com o nome do app;
   meio, o que vai entre os quadros e a lista (o Agrupar por) */
export const usoTitulo = titulo => html`<div class="uso-sec">${USO_APP.ic('carteira')}${titulo}</div>`;
export function custoUso(v, linhas, { titulo = usoTitulo('Custo pelo CorrerIA'), meio = '' } = {}) {
  const um = (nome, n) => (n > 0 && n < 0.01 ? quadroUso(nome, 'US$\u00a00', 'menos de 1 centavo', ' din') : quadroUso(nome, usdCurto(n), '', ' din'));
  const vezes = (n, uma, varias) => (n > 0 ? ` · ${n} ${n === 1 ? uma : varias}` : '');
  return html`${titulo}
    <div class="${USO_APP.grade}">${um('Hoje', v[0])}${um('7 dias', v[1])}${um('Este mês', v[2])}</div>
    ${meio}
    ${linhas.length ? html`<ul class="${USO_APP.lista || 'uso-custo'}" aria-label="Custo neste mês">${linhas.map(x => html`<li><b>${x.nome}</b><span class="v">${usdCurto(x.usd)}</span><span class="t">${USO_APP.mil(x.tokens)} tokens${vezes(x.chamadas, 'pedido', 'pedidos')}${vezes(x.buscas, 'busca', 'buscas')}</span></li>`)}</ul>` : ''}`;
}

// onde ver o consumo e o saldo de cada IA em uso, uma nota por provedor, com o site
export const PROVEDORES_IA = [
  [/openrouter/, () => html`OpenRouter: veja o consumo em ${site('https://openrouter.ai/activity', 'openrouter.ai/activity')} e o crédito em ${site('https://openrouter.ai/credits', 'openrouter.ai/credits')}.`],
  [/google|gemini/, () => html`Gemini: veja o consumo e o limite no ${site('https://aistudio.google.com/', 'Google AI Studio')}, em Dashboard › Usage. O saldo fica em Billing.`],
  [/openai|chatgpt|gpt/, () => (USO_APP.openai ? USO_APP.openai() : html`OpenAI: veja o consumo e o custo em ${site('https://platform.openai.com/usage', 'platform.openai.com/usage')}.`)],
  [/anthropic|claude/, () => html`Claude: veja o consumo e o custo no ${site('https://platform.claude.com/usage', 'Claude Console')}. O saldo fica em ${site('https://platform.claude.com/settings/billing', 'Billing')}.`],
];
/* emUso: a IA de cada uso; usadas: as dos últimos pedidos; entidades ({ id, nome }): as do Home Assistant. As do CorrerIA usam a chave de lá: o
   consumo fica no Uso da IA dele. todas pelo CorrerIA, só a nota dele (as chamadas de antes não contam). A nota de cada provedor só para a IA que o
   app chama pelo Home Assistant; na padrão de lá, o provedor das IAs de lá, se for um só; sem provedor conhecido, nenhuma */
export function notasIA({ emUso, usadas = [], entidades, daCentral = id => !!IA_CENTRAL[id], pelaPadrao = true }) {
  const todas = emUso.every(daCentral) ? emUso : [...emUso, ...usadas], ids = todas.filter(id => !daCentral(id)), notas = [];
  if (todas.some(daCentral)) notas.push('Claude, Gemini e ChatGPT pelo CorrerIA: o consumo e o custo ficam no Uso da IA do CorrerIA; o limite de cada módulo, em Chaves para os módulos.');
  if (!ids.length) return notas;
  const acha = t => PROVEDORES_IA.filter(([re]) => re.test(t.toLowerCase())), dito = e => `${e.id} ${e.nome}`;
  let achados = acha(ids.map(id => { const e = entidades.find(x => x.id === id); return e ? dito(e) : id || ''; }).join(' '));
  if (!achados.length && pelaPadrao) {
    const la = new Set(entidades.flatMap(e => acha(dito(e))));
    if (la.size === 1) achados = [...la];
  }
  return [...notas, ...achados.map(([, nota]) => nota())];
}
export const notasUso = notas => notas.map(t => html`<p class="${USO_APP.nota}">${t}</p>`);
// fechada de início
export const dobraOnde = ({ notas = [], aberta } = {}) => (notas.length ? html`<details class="${USO_APP.dobra || 'uso-onde'}" ?open=${live(!!aberta)}><summary>${USO_APP.ic('seta')}${USO_APP.ic('info')}Onde ver o consumo e o saldo</summary>${notasUso(notas)}</details>` : '');
