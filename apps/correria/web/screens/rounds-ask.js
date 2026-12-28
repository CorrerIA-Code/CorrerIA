/* Fazer uma ronda. */
import { chMandar } from "../api/chat.js";
import { api } from "../api/server.js";
import { esc, ic } from "../components/icons.js";
import { FALTOU, LIGAR_APPS, cardDeNovo, veio } from "../components/news-badge.js";
import { bqAttr, campoBusca } from "../components/search.js";
import { abrirTela } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { cab, dobrarTudoB } from "../core/theme.js";
import { toast } from "../shared/toast.js";
import { armarRecolher } from "./full-screen.js";
import { topoTela } from "./more.js";

/* A escolha da ronda é uma tela (Roteiros, 1.158.0 também no celular, com o Voltar para a Conversa); escolhida a ronda (ou o cômodo), a Conversa,
   com a ronda começando. */
export function paraConversa() {
  if (S.tela !== 'ronda-escolha') return;
  // da Conversa: a entrada da escolha sai (o Voltar seguinte não volta para ela); do Mais › Rondas: vira a da Conversa
  const st = history.state || {};
  if (S.rondaDaConversa && st.tela === 'ronda-escolha') history.back();
  else history.replaceState(S.cheia ? { cheia: 1 } : null, '');
  S.tela = '';
}
export function telaEscolhaRonda() {
  return `${topoTela('Roteiros', S.rondaDoLado && lateral() ? '' : 'Conversa')}${S.ch.rondas ? blocoRondas(true) : ''}`;
}
export async function abrirRondas(de) {
  const c = S.ch;
  S.rondaDaConversa = de === 'lado' ? false : true;  // Da barra lateral, escolhida a ronda, a entrada vira a da Conversa
  S.rondaDoLado = de === 'lado';
  abrirTela('ronda-escolha');
  Object.assign(c, { rondas: { aberto: true, lista: null, livre: '' }, rapidas: false, editando: null, menu: false });
  veio('escolha');
  render();
  await lerEscolhaRondas();
}
// A lista das rondas (e os apps ligados que não responderam agora); o Tentar de novo lê outra vez
export async function lerEscolhaRondas() {
  const c = S.ch;
  try { const r = await api.rondas(); veio('escolha'); if (c.rondas) { c.rondas.lista = r.rondas || []; c.rondas.mudos = r.sem_resposta || []; guardarRondas(r); } }
  catch (err) { if (c.rondas) { c.rondas.lista = []; FALTOU.escolha = err; } }  // A tela ficava vazia, só com o título
  render();
}
export async function rondaPasso(corpo) {
  const c = S.ch;
  if (c.enviando) return;
  c.rondas = null; c.enviando = true;
  if (corpo.acao !== 'sair') c.msgs = (c.msgs || []).concat([{ papel: 'eu', texto: corpo.rotulo || 'Ronda', ronda: true }]);
  const troca = c.troca;
  render();
  try {
    const r = await chMandar('ronda', { acao: corpo.acao, ronda: corpo.ronda, onde: corpo.onde });
    if (c.troca === troca) {
      c.msgs = r.mensagens || [];
      c.conversa = r.conversa || null;
    }
    c.ronda = (r.ronda && r.ronda.ativa) || null;
    guardarRondas(r.ronda);
    c.lista = undefined;
    // Concluída, a conversa fica com a conclusão; o próximo cômodo, pelo botão das Rondas (a escolha é uma tela)
  } catch (err) {
    if (corpo.acao !== 'sair' && c.troca === troca) c.msgs = c.msgs.slice(0, -1);
    toast(err.message);
  }
  c.enviando = false;
  render();
  armarRecolher();
}
export function guardarRondas(r) {
  if (!r) return;
  const c = S.ch;
  c.rondaFeitos = r.feitos || c.rondaFeitos || [];
  if (r.ultimas) c.rondaUltimas = r.ultimas;
  if (r.ultimas_de) c.rondaUltimasDe = r.ultimas_de;
  if (r.pulos) c.rondaPulos = r.pulos;
  if (r.prazos && S.e && S.e.rondas) S.e.rondas.prazos = r.prazos;
  if (r.atrasados) { c.rondaAtrasados = r.atrasados; if (S.e && S.e.rondas) Object.assign(S.e.rondas, { atrasados: r.atrasados, atrasados_de: r.atrasados_de || [] }); }
}
export const rondasOn = e => !!(e && e.rondas && e.rondas.ligado);
export const iaOn = e => !!e && e.ia_on !== false;  // Sem a IA, some a Conversa (o app abre no Agora)
const haDias = d => d == null ? 'nunca' : d === 0 ? 'hoje' : d === 1 ? 'ontem' : `há ${d} dias`;
function blocoRondas(tela) {
  const R = S.ch.rondas, E = (S.e && S.e.rondas) || {};
  if (!R.lista) return `<section class="card"><p class="vazio">Carregando…</p></section>`;
  if (FALTOU.escolha) return cardDeNovo('escolha', 'Não consegui abrir as rondas. ');
  if (!R.lista.length) return `<section class="card"><p class="vazio">Nenhuma ronda disponível. ${LIGAR_APPS}</p></section>`;
  // Cada ronda com as últimas vezes, o prazo e os atrasados dela. Verde é o que está em dia: feito hoje ou, com o aviso ligado, dentro do prazo
  // (feito há 2 dias num prazo de 30)
  const lado = (r, n) => {
    const ult = (S.ch.rondaUltimasDe || {})[r.id] || {}, prazo = (E.prazos || {})[r.id] || 0, d = ult[n];
    // A ronda pulada conta o prazo do dia do pulo; o «feita há…» continua o da última vez feita
    const pul = ((S.ch.rondaPulos || {})[r.id] || {})[n], pulou = pul != null && (d == null || pul < d), de = pulou ? pul : d;
    const emDia = de === 0 || (prazo > 0 && de != null && de <= prazo);
    const atras = (E.atrasados_de || []).some(a => a.ronda === r.id && a.onde === n);
    return { cls: `${emDia ? ' feito' : ''}${atras ? ' atrasado' : ''}`, icone: emDia ? ic('check', 'ic-s') : atras ? ic('alert', 'ic-s') : '',
      // «feita hoje», «feita há 3 dias»
      quando: Object.keys(ult).length || pulou ? `<small>${pulou ? 'pulada ' + haDias(pul) : d == null ? 'nunca feita' : 'feita ' + haDias(d)}</small>` : '',
      hoje: d === 0, vence: prazo > 0 && de === prazo && d !== 0 };
  };
  // O prazo volta a contar de hoje, sem fazer a ronda; numa ronda por cômodo, os cômodos que vencem hoje
  const pular = r => {
    const vencem = r.livre ? [] : r.sem_onde ? (lado(r, '').vence ? [''] : []) : r.onde.filter(n => lado(r, n).vence);
    if (!vencem.length) return '';
    const rot = r.sem_onde ? 'Pular esta vez' : vencem.length === 1 ? `Pular ${esc(vencem[0])} desta vez` : `Pular os ${vencem.length} cômodos desta vez`;
    return `<div class="dados-acoes ronda-pular"><button class="btn out" data-a="ronda-pular" data-v="${esc(r.id)}" data-onde="${esc(JSON.stringify(vencem))}">${ic('calendar', 'ic-s')}${rot}</button></div>`;
  };
  // Um app ligado que não respondeu agora fica dito, com o Tentar de novo
  const mudos = R.mudos || [];
  const aviso = mudos.length ? `<div class="card ronda-mudos"><p>${ic('alert', 'ic-s')}<span>${esc(mudos.join(', ').replace(/, ([^,]*)$/, ' e $1'))} ${mudos.length > 1 ? 'não responderam' : 'não respondeu'} agora: as perguntas ${mudos.length > 1 ? 'deles' : 'dele'} ficam de fora.</span></p>
        <button class="btn out" data-a="rondas-de-novo">${ic('refresh', 'ic-s')}Tentar de novo</button></div>` : '';
  // O campo no alto procura pelo nome da ronda e do cômodo
  const nOps = R.lista.reduce((n, r) => n + (r.sem_onde || r.livre ? 1 : r.onde.length), 0);
  // Ao lado da busca; sem ela, no fim de uma linha
  const dobrar = dobrarTudoB('.ch-ronda-op > .rot', '.ch-ronda-esc.tela');
  // Na tela, o aviso e a busca ficam antes da lista (a seta para baixo vai da busca aos roteiros)
  const alto = `${aviso}${tela && nOps > 3 ? campoBusca('escolha', 'Procurar ronda ou cômodo', dobrar) : tela ? `<div class="dobrar-linha">${dobrar}</div>` : ''}`;
  return `${tela ? alto : ''}<div class="ch-ronda-esc${tela ? ' tela" data-resultados' : '"'}>${tela ? '' : alto}${R.lista.map(r => `<section class="card ch-ronda-op${r.sem_onde || r.livre ? '' : ' com-onde'}" id="esc-${esc(r.id)}" data-bq-grupo="escolha">
        ${(n => cab('ronda', esc(r.nome), n ? `<span class="n-atras" role="img" aria-label="${r.sem_onde ? 'Atrasada' : `${n} ${n === 1 ? 'cômodo atrasado' : 'cômodos atrasados'}`}" title="${r.sem_onde ? 'Atrasada' : `${n} ${n === 1 ? 'cômodo atrasado' : 'cômodos atrasados'}`}">${n}</span>` : '', esc(r.nome)))((E.atrasados_de || []).filter(a => a.ronda === r.id).length)}${r.resumo ? `<p class="lead ch-ronda-obj">${esc(r.resumo)}</p>` : ''}<p class="ch-ronda-res">${esc([...new Set(r.etapas.map(x => x.grupo))].join(' › '))} · ${r.etapas.length} ${r.etapas.length === 1 ? 'pergunta' : 'perguntas'}</p>
        ${r.sem_onde ? (L => `<div class="ch-ronda-onde um"><button class="btn out${L.cls}" data-resultado data-a="ronda-ir" data-v="${esc(r.id)}" data-sem="1"${bqAttr('escolha', r.nome, r.resumo || '')}>${L.icone || ic('chev', 'ic-s')}<span>${L.hoje ? 'Fazer de novo' : 'Começar'}${L.quando}</span></button></div>`)(lado(r, ''))
        : r.livre ? `<div class="ch-ed-nova"${bqAttr('escolha', r.nome)}><input id="ch-ronda-onde" class="inp" maxlength="60" placeholder="Qual cômodo?" aria-label="Cômodo" enterkeyhint="done" value="${esc(R.livre || '')}">
            <button class="btn pri" data-resultado data-a="ronda-ir" data-v="${esc(r.id)}">${ic('check', 'ic-s')}Começar</button></div>`
        : `<div class="ch-ronda-onde">${r.onde.map(n => (L => `<button class="btn out${L.cls}" data-resultado data-a="ronda-ir" data-v="${esc(r.id)}" data-onde="${esc(n)}"${bqAttr('escolha', r.nome, n)}>${L.icone}<span>${esc(n)}${L.quando}</span></button>`)(lado(r, n))).join('')}</div>`}${pular(r)}
      </section>`).join('')}</div>`;
}
// O anel dos Remédios de hoje, com «n/total» no meio
export function anel(feitos, total, tom = '') {
  const c = 2 * Math.PI * 15, v = total ? Math.min(1, feitos / total) : 1, rot = `${feitos}/${total}`;
  return `<span class="anel${tom ? ' ' + tom : v >= 1 ? ' ok' : ''}${rot.length > 5 ? ' longo' : ''}" role="img" aria-label="${feitos} de ${total}"><svg viewBox="0 0 36 36" aria-hidden="true"><circle class="a-bg" cx="18" cy="18" r="15"/>${v > 0 ? `<circle class="a-fg" cx="18" cy="18" r="15" stroke-dasharray="${(v * c).toFixed(2)} ${c.toFixed(2)}"/>` : ''}</svg><b>${rot}</b></span>`;
}
export function faixaRonda() {
  const r = S.ch.ronda;
  if (!r) return '';
  const ult = r.n >= r.total;
  return `<div class="ch-ronda" role="group" aria-label="${esc(r.nome)}">
        <p class="ch-ronda-t">${anel(r.n, r.total)}<b>${esc(r.onde || r.nome.replace(/^Ronda d[aeo] /, ''))}</b><span>${esc(r.grupo)}: ${esc(r.etapa)}</span>
          <button class="bt-icone" data-a="ronda-sair" aria-label="Sair da ronda" title="Sair da ronda">${ic('x', 'ic-s')}</button></p>
        <div class="ch-ronda-bts"><button class="btn out" data-a="ronda-voltar"${r.n <= 1 || S.ch.enviando ? ' disabled' : ''}>${ic('back', 'ic-s')}Voltar</button>
          <button class="btn pri" data-a="ronda-proxima"${S.ch.enviando ? ' disabled' : ''}>${ic(ult ? 'check' : 'chev', 'ic-s')}${ult ? 'Concluir' : 'Próxima'}</button></div></div>`;
}
