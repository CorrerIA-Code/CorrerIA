/* Configurações: as conversas, os avisos e quem recebe. */
import { acao, api, pedir } from "../api/server.js";
import { CH } from "../components/ai-card.js";
import { ic } from "../components/icons.js";
import { FALTOU, deNovo, veio } from "../components/news-badge.js";
import { bqAttr, campoBusca } from "../components/search.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab, rotulo, tituloLinha } from "../core/theme.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { attrs, emTexto, html, juntar, live, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { PALETA } from "../shared/palette.js";
import { toast } from "../shared/toast.js";
import { chegadaOpcoes } from "./arrival.js";
import { juntarE } from "./boards.js";
import { diaBR } from "./more.js";
import { guardarRondas } from "./rounds-ask.js";
import { noCel } from "./settings-apps.js";
import { paraQuem } from "./settings-mcp.js";
import { saiuOpcoes } from "./settings.js";

/* ---------- Configurações › Opções › Tela cheia: em quanto tempo sem uso a Conversa recolhe sozinha */
/* ---------- Configurações › Opções › Conversas: as conversas paradas há mais de tantos dias saem sozinhas (as da tela e as mensagens do WhatsApp),
   para não ficarem guardadas para sempre */
/* As prontas e, no fim, o Outro (o lápis), que abre o número embaixo, como no prazo das rondas. Nada muda até o Salvar do lado dele (menos dias
   apagam conversas na hora). O guardado que não é uma das prontas abre com o Outro marcado. O servidor aceita a mesma faixa (APAGAR_MAX e
   RECOLHER_MAX) */
export const TEMPOS = {
  apagar_dias: { a: 'apagar-dias', nome: 'Guardar as conversas por', icone: 'calendar', prontas: [7, 30, 90, 0], inicio: 30, de: 0, max: 3650, un: 'dias', rotulo: 'Dias', uns: ['dia', 'dias'],
    dito: q => (q ? `As conversas sem uso por ${q} saem sozinhas` : 'As conversas ficam guardadas') },
  recolher: { a: 'recolher', nome: 'Recolher a Conversa sozinha', icone: 'hourglass', prontas: [1, 3, 5, 10], inicio: 3, de: 1, max: 120, un: 'min', rotulo: 'Minutos', uns: ['minuto', 'minutos'],
    dito: q => `Recolhe depois de ${q} sem uso` },
  // As planilhas do Google (ler e gravar: fora do config; nomes e icones: os das prontas)
  google_cada: { a: 'google-cada', nome: 'Atualizar as planilhas', icone: 'calendar', prontas: [1, 7, 0], inicio: 1, de: 0, max: 365, rotulo: 'Dias', uns: ['dia', 'dias'],
    nomes: { 1: 'Todo dia', 7: 'Toda semana', 0: 'Só quando eu pedir' }, icones: { 0: 'hand' }, ler: e => (e.google || {}).cada, gravar: (n, dito) => acao('google/quando', { cada: n }, dito),
    dito: q => (!q ? 'As listas atualizam só quando você pedir' : `As listas atualizam ${{ '1 dia': 'todo dia', '7 dias': 'toda semana' }[q] || `a cada ${q}`}`) },
  // Os e-mails do governo: guardado em minutos, com o Outro em horas (o vezes)
  gov_minutos: { a: 'gov-minutos', nome: 'Conferir a cada', icone: 'clock', prontas: [15, 30, 60, 360, 1440], inicio: 60, de: 15, max: 168, vezes: 60, rotulo: 'Horas', uns: ['hora', 'horas'],
    nomes: { 15: '15 min', 30: '30 min', 60: '1 hora', 360: '6 horas', 1440: '1 dia' }, ler: e => (e.emails || {}).minutos, gravar: (n, dito) => acao('emails/mudar', { minutos: n }, dito),
    dito: q => `Confere os e-mails a cada ${q}` },
};
export const tempoDe = k => { const T = TEMPOS[k], n = T.ler ? T.ler(S.e || {}) : (S.e || {})[k]; return Number.isInteger(n) && n >= T.de && n <= T.max * (T.vezes || 1) ? n : T.inicio; };
// o que se escreve no número fica no S.num: a tela redesenha sozinha a cada poucos segundos, e o campo nascia vazio de novo
export const digitado = (id, guardado) => S.num[id] != null ? S.num[id] : guardado;
export function escolhaTempo(k) {
  const T = TEMPOS[k], n = tempoDe(k), id = 'tempo-' + k, outro = !!S.outro[k] || !T.prontas.includes(n);
  const chip = (v, txt, on, icone) => html`<button role="radio" aria-checked="${on}" class="chip${on ? ' on' : ''}" data-a="${T.a}" data-k="${k}" data-v="${v}">${ic(icone, 'ic-s')}${txt}</button>`;
  return html`<div class="chips-tempo" role="radiogroup" aria-label="${T.nome}">${T.prontas.map(v => chip(v, (T.nomes || {})[v] || (v ? `${v} ${T.un}` : 'Sempre'), !outro && n === v, (T.icones || {})[v] || (v ? T.icone : 'check')))}${chip('outro', 'Outro', outro, 'pencil')}</div>
        ${outro ? html`<div class="ch-ed-nova ronda-outro"><input id="${id}" class="inp" type="text" inputmode="numeric" data-digitos maxlength="${String(T.max).length}" autocomplete="off" aria-label="${T.rotulo}" placeholder="${T.rotulo}" .value=${valorVivo(digitado(id, T.prontas.includes(n) ? '' : Math.round(n / (T.vezes || 1))))}>
          <button class="btn pri" id="${id}-ok" data-a="tempo-salvar" data-k="${k}">${ic('check', 'ic-s')}Salvar</button></div><span class="dica">De 1 a ${T.max} ${T.uns[1]}.</span>` : ''}`;
}
export function cardConversas() {
  // O que a opção faz vai no lead, em cima do campo; embaixo, nada
  return html`<section class="card" id="conversas-velhas">${cab('conversas', 'Conversas')}
      <p class="lead">Apaga sozinho as conversas paradas, da tela, do WhatsApp e do Telegram.</p>
      <div class="campo">${tituloLinha('clock', 'Guardar as conversas por')}
        ${escolhaTempo('apagar_dias')}</div></section>`;
}
/* ---------- Mais › Rondas: um cartão por ronda, o aviso de cômodo sem ronda (uma chave, como nos outros apps, com o prazo num quadro embaixo: 15,
   30, 45 ou Outro) e as últimas rondas */
export const RONDA_DIAS = [15, 30, 45];
export function carregarRondas() {
  return api.rondas().then(r => { S.rondas = r.rondas || []; S.avisoPessoas = r.aviso || null; guardarRondas(r); veio('rondas'); render(); }).catch(err => { S.rondas = S.rondas || []; FALTOU.rondas = err; if (S.rondas.length) toast(err.message); render(); });
}
// O aviso no celular, como nos outros apps: o Horário (de meia em meia hora, sem AM/PM), o Quem recebe (um botão por pessoa da casa; o app olha para
// a pessoa, nunca para um aparelho) e o Testar no meu celular
export const HORAS = Array.from({ length: 48 }, (_, i) => `${String(i >> 1).padStart(2, '0')}:${i % 2 ? '30' : '00'}`);
export function quemRecebe(R, aPessoa = 'ronda-pessoa', aTestar = 'ronda-testar', ninguem = '') {
  const P = S.avisoPessoas, para = new Set(R.para || []);
  const eu = P && P.pessoas ? P.pessoas.find(p => p.eu) : null;
  const porque = !P || !P.pessoas ? (P && P.erro) || '' : !eu ? 'Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).' : !eu.celular ? daCasa().semCelular : '';
  let h = juntar(tituloLinha('users', 'Quem recebe'));
  if (P === undefined) h = juntar(h, html`<span class="dica">Procurando as pessoas da casa…</span>`);
  else if (!P || !P.pessoas) h = juntar(h, html`<span class="dica">${(P && P.erro) || 'Não consegui ver as pessoas da casa.'}</span>`);
  else if (!P.pessoas.length) h = juntar(h, html`<span class="dica">Nenhuma pessoa da casa no Home Assistant.</span>`);
  else {
    // A pessoa com a cor da CronologIA (p.cor, achada pelo nome no servidor): o pontinho no lugar do ícone e, marcada, o fundo com 18% da cor e a
    // borda na cor (.quem-p.pcor); sem cor, como antes
    const corP = p => PALETA.find(c => c.id === p.cor);
    h = juntar(h, html`<div class="quem">${P.pessoas.map(p => html`<button class="quem-p${para.has(p.id) ? ' on' : ''}${corP(p) ? ' pcor' : ''}" data-a="${aPessoa}" data-v="${p.id}" aria-pressed="${para.has(p.id)}" style=${corP(p) ? `--c:${corP(p).fill}` : nothing}>${corP(p) ? html`<i class="pdot" aria-hidden="true"></i>` : ic('user', 'ic-s')}<b>${p.nome}</b>${p.celular ? '' : html`<span>sem celular</span>`}</button>`)}</div>`);
    const sem = P.pessoas.filter(p => para.has(p.id) && !p.celular).map(p => p.nome);
    h = juntar(h, (ninguem && !P.pessoas.some(p => para.has(p.id))) ? html`<span class="dica">${ninguem}</span>` : '');
    h = juntar(h, sem.length ? html`<span class="dica">Sem celular para ${sem.join(', ')}: ${daCasa().comoLigar}</span>` : '');
  }
  return html`<div class="campo">${h}</div><button class="btn out op-testar" data-a="${aTestar}" ?disabled=${!(eu && eu.celular)}>${ic('send', 'ic-s')}Testar no meu celular</button>${porque ? html`<p class="dica op-porque">${porque}</p>` : ''}`;  // O porquê na tela (no celular o title não aparece)
}
// O cartão em Configurações › Integrações, depois do IA: o que a casa pediu para a IA lembrar, em toda conversa e em todos os apps
export function carregarLembrancas() {
  return pedir('lembrancas').then(r => { S.lembrancas = r.lembrancas || []; veio('memoria'); render(); }).catch(err => { S.lembrancas = S.lembrancas || []; FALTOU.memoria = err; render(); });
}
export function cardMemoria() {
  if (!S.lembrancas && !S.lembPedidas) { S.lembPedidas = true; carregarLembrancas(); }
  const L = S.lembrancas;
  // O campo no alto da lista filtra as frases
  return html`<section class="card" id="memoria-ia">${cab('sparkles', 'Memória da IA')}
        <p class="lead">O que você escreve aqui a IA lembra em toda conversa, em todos os módulos.</p>
        <div class="campo">${rotulo('lembrar-texto', 'pencil', 'O que lembrar')}
          <textarea id="lembrar-texto" class="inp" rows="1" maxlength="240" placeholder="Creme é sempre da categoria Higiene" .value=${valorVivo('')}></textarea></div>
        <div class="dados-acoes mem-acoes"><button class="btn nova" data-a="lembrar-nova">${ic('plus', 'ic-s')}Adicionar na memória</button></div>
        ${FALTOU.memoria && !(L || []).length ? deNovo('memoria') : ''}${L && L.length > 1 ? campoBusca('mem', 'Procurar na memória') : ''}
        ${L && L.length ? html`<ul class="lembrancas">${L.map(x => html`<li ${attrs(bqAttr('mem', x.texto, x.app || '', x.quem || ''))}><span><b>${x.texto}</b><small>${[dataCurta(x.em), x.app, x.quem].filter(Boolean).join(' · ')}</small></span>
          <button class="bt-icone" data-a="lembrar-apagar" data-v="${x.id}" tabindex="-1" aria-label="Apagar">${ic('trash', 'ic-s')}</button></li>`)}</ul>` : ''}</section>`;
}
/* ---------- criar e mudar rondas (Mais › Rondas › Editar ou Nova ronda). No modo simples: o nome, se é por cômodo, quais etapas prontas
   entram, a ordem e a pergunta de cada uma. O modo avançado (uma chave na tela Rondas) deixa escrever o que a IA lê em cada etapa e
   criar etapas livres, com qualquer leitura dos apps ligados. */
export function carregarEditor() {
  return pedir('rondas/editor').then(r => { S.editor = r; render(); }).catch(err => { toast(err.message); render(); });
}
/* O Despertador de amanhã: o Horário, quanto antes do compromisso, quem recebe e quem tem um celular que não conta o despertador */
const DESP_ANTES = [[30, '30 minutos'], [60, '1 hora'], [90, '1 hora e meia']];
export function carregarDesp() {
  return pedir('despertador').then(r => { S.desp = r; veio('desp'); render(); }).catch(err => { FALTOU.desp = err; render(); });
}
function despOpcoes(D) {
  if (!S.despPedido) { S.despPedido = true; carregarDesp(); }
  const outro = S.despOutro || !DESP_ANTES.some(([n]) => n === D.folga), gente = (S.avisoPessoas || {}).pessoas || [];
  const chip = (v, txt, on, icone) => html`<button role="radio" aria-checked="${on}" class="chip${on ? ' on' : ''}" data-a="desp-antes" data-v="${v}">${ic(icone, 'ic-s')}${txt}</button>`;
  const sem = gente.filter(p => D.para.includes(p.id) && ((S.desp || {}).sem || []).includes(p.id)).map(p => p.nome);
  return html`<div class="campo">${rotulo('desp-hora', 'clock', 'Horário')}<select id="desp-hora" class="inp" data-desp-hora aria-label="Horário do aviso">${HORAS.map(h => html`<option value="${h}" .selected=${live(h === D.hora)}>${h}</option>`)}</select></div>
      <div class="campo">${tituloLinha('hourglass', 'Quanto antes do compromisso')}
        <div class="chips-tempo" role="radiogroup" aria-label="Quanto antes do compromisso">${DESP_ANTES.map(([n, txt]) => chip(n, txt, !outro && D.folga === n, 'clock'))}${chip('outro', 'Outro', !!outro, 'pencil')}</div>
        ${outro ? html`<div class="ch-ed-nova ronda-outro"><input id="desp-outro" class="inp" type="text" inputmode="numeric" data-digitos maxlength="3" autocomplete="off" aria-label="Minutos" placeholder="Minutos" .value=${valorVivo(digitado('desp-outro', DESP_ANTES.some(([n]) => n === D.folga) ? '' : D.folga))}>
          <button class="btn pri" data-a="desp-outro">${ic('check', 'ic-s')}Salvar</button></div>` : ''}</div>
      ${quemRecebe({ para: D.para }, 'desp-pessoa', 'desp-testar', 'Escolha quem recebe.')}
      ${FALTOU.desp ? deNovo('desp') : sem.length ? html`<p class="dica">${juntarE(sem)}: o CorrerIA não vê o despertador. ${daCasa().ha ? 'No Android, ligue o sensor do próximo alarme no app do Home Assistant. No iPhone, o aviso é só da bateria fraca.' : noCel('Despertador')}</p>` : ''}`;
}
export function cardAvisos(e) {
  const A = e.avisos || {}, Q = A.saiu || {}, D = A.desp || {}, G = A.chegada || {}, ias = ['claude', 'gemini', 'chatgpt'].filter(p => ((e.central || {})[p] || {}).chave).map(p => CH[p].nome);
  if ((ias.length || A.urgente || Q.on || D.on || G.on) && S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; carregarRondas(); }  // com as pessoas do Quem recebe
  const admins = (S.avisoPessoas || {}).urgente;  // Quem administra e tem celular; sem a resposta do Home Assistant, nada
  const chave = (a, on, icone, nome, frase, rot) => html`<div class="linha-sw"><div>${tituloLinha(icone, nome)}<span>${frase}</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="${a}" role="switch" aria-checked="${!!on}" aria-label="${rot}"></button></div>`;
  return html`<section class="card" id="avisos">${cab('bell', 'Avisos')}
      ${e.apps.length ? chave('aviso-parado', A.parado, 'plug', 'Módulo parado', daCasa().ha ? 'Depois de 30 minutos sem resposta de um módulo, avisa no sino do Home Assistant.' : 'Depois de 30 minutos sem resposta de um módulo, avisa quem administra o site.', 'Aviso de módulo parado') : ''}
      ${!daCasa().aparelhos ? '' : chave('aviso-urgente', A.urgente, 'alert', 'Correção urgente', 'Quando sai a correção de uma falha grave da sua versão do Home Assistant, avisa no celular quem administra.', 'Aviso de correção urgente')}
      ${A.urgente && admins && daCasa().aparelhos ? paraQuem(admins, 'urgente-para') : ''}
      ${A.urgente && A.urgente_sem_ler && daCasa().aparelhos ? html`<p class="dica" id="urgente-sem-ler">Desde ${diaBR(A.urgente_sem_ler)} o CorrerIA não consegue ler a lista de falhas do Home Assistant. Até ela voltar, veja se há versão nova em Configurações › Sistema › Atualizações, no Home Assistant.</p>` : ''}
      ${!daCasa().aparelhos ? '' : chave('aviso-saiu', Q.on, 'door-open', 'Saiu e esqueceu ligado', 'Cinco minutos depois que o último sai de casa, avisa no celular o que ficou ligado ou aberto.', 'Saiu e esqueceu ligado')}
      ${Q.on && daCasa().aparelhos ? html`<div class="sub-op"><div class="sub-box" id="saiu-aviso">${saiuOpcoes(Q)}</div></div>` : ''}
      ${administra() ? chave('aviso-chegada', G.on, 'casa', 'Chegou em casa', 'Avisa no celular quando a pessoa chega e, na hora marcada, se ela ainda não chegou.', 'Chegou em casa')
  : G.on ? html`<div class="linha-sw"><div>${tituloLinha('casa', 'Chegou em casa')}<span>Quem administra escolhe quem é acompanhado.</span></div></div>` : ''}
      ${G.on ? html`<div class="sub-op"><div class="sub-box" id="chegada-aviso">${chegadaOpcoes()}</div></div>` : ''}
      ${e.apps.some(a => a.app === 'cronologia') ? pedacos([chave('aviso-desp', D.on, 'alarm-clock', 'Despertador de amanhã', 'Na véspera, avisa no celular se o despertador vai tocar tarde para o primeiro compromisso da manhã, ou se não há despertador.', 'Despertador de amanhã'), D.on ? html`<div class="sub-op"><div class="sub-box" id="desp-aviso">${despOpcoes(D)}</div></div>` : '']) : ''}
      ${ias.length ? chave('aviso-modelo', A.modelo, 'sparkles', 'Modelo novo de IA', `Quando sai um modelo do ${ias.join(', do ').replace(/, (?!.*, )/, ' ou ')}, ou 30 dias antes de o escolhido sair do ar, avisa no celular quem você escolher.`, 'Aviso de modelo novo de IA') : ''}
      ${ias.length && A.modelo ? html`<div class="sub-op"><div class="sub-box" id="modelo-aviso">${quemRecebe(A, 'modelo-pessoa', 'modelo-testar')}</div></div>` : ''}
    </section>`;
}
export function cardRondas(e) {
  if (!e.apps.length) return '';
  if (S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; carregarRondas(); }
  if (!S.editor && !S.editorPedido) { S.editorPedido = true; carregarEditor(); }
  const R = e.rondas || {}, H = R.historico || [], av = !!(S.editor && S.editor.avancado);
  const algum = Object.values(R.prazos || {}).some(n => n > 0);
  const nome = id => ((S.rondas || []).find(r => r.id === id) || {}).nome || id;
  const ult = pedacos(H.map(x => html`<li><b>${x.onde || nome(x.ronda)}</b><span>${dataCurta(x.em)}${x.pessoa ? ' · ' + emTexto(x.pessoa) : ''}</span></li>`));
  // Desligadas, só a chave
  const chave = html`<div class="linha-sw" id="rondas-chave"><div>${tituloLinha('ronda', 'Usar as Rondas')}<span>Um roteiro de perguntas pelos módulos, para não esquecer nada da casa, na Conversa, no WhatsApp e no Telegram.</span></div>
        <button class="sw${R.escolha ? ' on' : ''}" data-a="rondas-ligar" role="switch" aria-checked="${!!R.escolha}" aria-label="Usar as Rondas"></button></div>`;
  if (!R.ligado) return html`<section class="card" id="rondas">${cab('ronda', 'Rondas')}${chave}</section>`;
  return html`<section class="card" id="rondas">${cab('ronda', 'Rondas')}${chave}
      <div class="linha-sw rd-av"><div>${tituloLinha('sparkles', 'Modo avançado')}<span>Você escreve o que a IA lê em cada etapa e cria etapas livres.</span></div>
        <button class="sw${av ? ' on' : ''}" data-a="rd-avancado" role="switch" aria-checked="${av}" aria-label="Modo avançado"></button></div>
      <div class="linha-sw" id="ronda-celular"><div>${tituloLinha('bell', 'Avisar no celular')}<span>Quando uma ronda passa do prazo dela, avisa quem você escolher.</span></div>
        <button class="sw${R.celular ? ' on' : ''}" data-a="ronda-celular" role="switch" aria-checked="${!!R.celular}" aria-label="Avisar no celular"></button></div>
      ${R.celular ? html`<div class="sub-op"><div class="sub-box" id="ronda-aviso">${algum ? '' : html`<p class="dica ronda-sem-aviso">${ic('alert', 'ic-s')}O prazo de cada ronda liga em Mais › Rondas.</p>`}
        <div class="campo">${rotulo('ronda-hora', 'clock', 'Horário')}<select id="ronda-hora" class="inp" data-ronda-hora aria-label="Horário do aviso">${HORAS.map(h => html`<option value="${h}" .selected=${live(h === R.hora)}>${h}</option>`)}</select></div>
        ${quemRecebe(R)}</div></div>` : ''}
      <details class="uso-ult ronda-ult" ?open=${live(!!S.rondaUltAberta)}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}Últimas rondas${H.length ? ` (${H.length})` : ''}</summary><ul>${ult || html`<li>Nenhuma ronda.</li>`}</ul></details>
    </section>`;
}
/* Configurações › Opções › IAs conectadas, com o conector MCP e a Casa ligados: o Aprovar no celular, desligado de início. Ligado, Quem aprova (sem
   ninguém marcado, quem conectou a IA que pede) e o Testar no meu celular */
export function cardAprovar(e) {
  if (!(e.mcp && e.mcp.ligado && e.casa && e.casa.ligado)) return '';
  if (S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; carregarRondas(); }  // traz também as pessoas da casa
  const A = e.aprovar || {};
  return html`<section class="card" id="aprovar">${cab('plug', 'IAs conectadas')}
      <div class="linha-sw" id="aprovar-chave"><div>${tituloLinha('lock', 'Aprovar no celular')}<span>Quando uma IA conectada pede para abrir uma porta ou mexer no alarme, o celular pergunta: Sim ou Não.</span></div>
        <button class="sw${A.ligado ? ' on' : ''}" data-a="aprovar-ligar" role="switch" aria-checked="${!!A.ligado}" aria-label="Aprovar no celular"></button></div>
      ${A.ligado ? html`<div class="sub-op"><div class="sub-box" id="aprovar-quem">${quemAprova(e)}</div></div>` : ''}</section>`;
}
function quemAprova(e) {
  const P = S.avisoPessoas, G = P && P.pessoas, para = new Set((e.aprovar || {}).para || []), eu = G && G.find(p => p.eu);
  let h = juntar(tituloLinha('users', 'Quem aprova')), porque = '';
  if (!G) h = juntar(h, html`<span class="dica">${P === undefined ? 'Procurando as pessoas da casa…' : (P && P.erro) || 'Não consegui ver as pessoas da casa.'}</span>`);
  else {
    const corP = p => PALETA.find(c => c.id === p.cor), falta = p => (p.sem_login ? 'sem login' : p.celular ? '' : 'sem celular');
    const botao = (v, on, icone, nome, embaixo, cor) => html`<button class="quem-p${on ? ' on' : ''}${cor ? ' pcor' : ''}" data-a="aprovar-pessoa" data-v="${v}" aria-pressed="${on}" style=${cor ? `--c:${cor.fill}` : nothing}>${icone}<b>${nome}</b>${embaixo ? html`<span>${embaixo}</span>` : ''}</button>`;
    h = juntar(h, html`<div class="quem um">${botao('', !para.size, ic('plug', 'ic-s'), 'Quem conectou a IA')}</div><div class="quem">${G.map(p => botao(p.id, para.has(p.id), corP(p) ? html`<i class="pdot" aria-hidden="true"></i>` : ic('user', 'ic-s'), p.nome, falta(p), corP(p)))}</div>`);
    // o que falta para quem vai receber: as pessoas marcadas ou, sem nenhuma, quem conectou cada IA
    const recebem = G.filter(p => (para.size ? para.has(p.id) : (e.mcp.conexoes || []).some(c => c.pessoa === p.nome && !c.so_ver && !c.saiu)));
    const nomes = f => recebem.filter(p => falta(p) === f).map(p => p.nome).join(', ');
    h = juntar(h, nomes('sem login') ? html`<span class="dica">Sem login para ${nomes('sem login')}: ligue um usuário à pessoa no Home Assistant, em Configurações › Pessoas.</span>` : '');
    h = juntar(h, nomes('sem celular') ? html`<span class="dica">Sem celular para ${nomes('sem celular')}: ${daCasa().comoLigar}</span>` : '');
    h = juntar(h, (para.size && !recebem.length) ? html`<span class="dica">Quem aprovava saiu do Home Assistant. Escolha outra pessoa.</span>` : '');
    porque = !eu ? 'Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).' : !eu.celular ? daCasa().semCelular : '';
  }
  return html`<div class="campo">${h}</div><button class="btn out op-testar" data-a="aprovar-testar" ?disabled=${!(eu && eu.celular)}>${ic('send', 'ic-s')}Testar no meu celular</button>${porque ? html`<p class="dica op-porque">${porque}</p>` : ''}`;
}
export const dataCurta = iso => { const m = /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec(String(iso || '')); return m ? `${m[3]}/${m[2]}/${m[1]} ${m[4]}:${m[5]}` : ''; };
