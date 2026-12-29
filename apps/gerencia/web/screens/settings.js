/* As Configurações: as abas e os cartões. */
import { FALTA, faltaCartao, faltou } from "../api/server.js";
import { cardFalar, cardIA, cardMemoria } from "../components/ai-card.js";
import { cardUsoIA } from "../components/ai-usage.js";
import { ic } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { corAppAtual, etiquetasCor, iaOn, linhaChave, maisCab, maisLead, rotuloCampo, tituloLinha } from "../components/search.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { corDiaOn, temaAqui } from "../core/theme.js";
import { MESES_LONGOS, compHoje, compOn, contas, diaMes, faixaComp, fechaCfg, fimComp, maiuscula, nomeConta, numeroOutro, recebimentosFixos } from "../helpers/cash-math.js";
import { brl } from "../helpers/format.js";
import { hexDaCor } from "../helpers/investments-math.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { html, juntar, live, nothing, pedacos, trechos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { cardCompras, cardEmail, cardOpenFinance, emailOn } from "./bill-emails.js";
import { dividirOn, mediaVariaveis } from "./cash-flow.js";
import { cardEnergia } from "./energy.js";
import { btOutro, escolhaDias } from "./entry-form-parts.js";
import { cardBens, cardCorreria, cardOutrosApps } from "./house-goods.js";
import { cardPerdaBens } from "./more-sections.js";
import { linhaChaveIdx, opcoesBen, opcoesOport } from "./opportunities.js";
import { finOn } from "./purchase-simulator.js";
import { cardFundos } from "./fund-quotas.js";
import { cardCotacoes, cardSenhas } from "./quotes-and-passwords.js";
import { reembOn } from "./refunds.js";
import { cardSalarioHora } from "./salary-hours.js";
import { juntarE } from "./saving-tips.js";

// o sensor da fatura de cada cartão (sensor.gerencia_fatura_banco_azul_ana): igual ao _id_cartao do shared_data.py
function sensoresFatura() {
  const usados = new Set();
  return contas().filter(c => c.cartao).map(c => {
    const base = semAcento(nomeConta(c)).replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '') || 'cartao';
    const s = usados.has(base) ? `${base}_${String(c.id).toLowerCase().replace(/[^a-z0-9]/g, '').slice(-4)}` : base;
    usados.add(s);
    return ['sensor.gerencia_fatura_' + s, `a fatura do ${nomeConta(c)}: quando fecha e vence e o limite usado`];
  });
}
/* --------- Integrações: outros apps, IA, uso da IA e sensores */
export function maisIntegracoes() {
  const a = S.d.ajustes, sens = a.sensores === true;
  // só os sensores que o servidor cria: o da IA com Usar IA ligado; o dos bens com o InventarIA respondendo. Como no ResolvIA: a chave Criar
  // sensores e, num quadro embaixo dela, cada sensor numa linha com o que mostra
  const lista = [
    ['sensor.gerencia_patrimonio', 'o patrimônio (com os bens nos atributos)'],
    ['sensor.gerencia_meu', 'o seu dinheiro'],
    ['sensor.gerencia_terceiros', 'o dinheiro de terceiros'],
    ['sensor.gerencia_rendimento_mensal', 'quanto rende por mês'],
    ['sensor.gerencia_saldo_caixa', 'o saldo em caixa'],
    ['sensor.gerencia_entradas_mes', 'o que entrou no mês'],
    ['sensor.gerencia_saidas_mes', 'o que saiu no mês'],
    ['sensor.gerencia_saldo_previsto_mes', 'quanto sobra ou falta no fim do mês e quando o caixa fica negativo'],
    ['sensor.gerencia_renda_comprometida', 'a parte da renda que vai em fixos, parcelas e assinaturas'],
    ['sensor.gerencia_proxima_conta', 'a próxima conta a pagar, com as dos 30 dias'],
    ['binary_sensor.gerencia_conta_vencida', 'ligado com uma conta vencida'],
    ...sensoresFatura(),
    ...(a.bens !== false && S.bens && S.bens.ok ? [['sensor.gerencia_bens', 'os bens da casa, com o valor de hoje']] : []),
    ...(iaOn() ? [['sensor.gerencia_ia_hoje', 'pedidos à IA hoje, com erros, limite e tokens estimados']] : []),
  ];
  // a ordem da família: os outros apps › CorrerIA › IA › Falar › Uso da IA › (as faturas por e-mail) › Sensores
  return html`${cardOutrosApps(a)}${cardBens(a)}${cardCorreria(a)}${cardIA()}${iaOn() ? pedacos([cardMemoria(), cardFalar(), cardUsoIA(), cardEmail(), cardSenhas()]) : ''}${cardCompras()}${cardOpenFinance()}${daCasa().aparelhos ? cardEnergia() : ''}${cardSalarioHora()}${cardCotacoes()}${cardFundos()}
    ${!daCasa().ha ? '' : html`<section class="card" id="sensores">${maisCab('activity', 'Sensores no Home Assistant')}
      ${linhaChave('sensores', sens, 'Criar sensores', 'O que o GerencIA acompanha aparece no Home Assistant, para usar em painéis e automações.')}
      ${sens ? html`<div class="sub-op"><div class="sub-box sensor-list">${lista.map(([e, o]) => html`<div class="sensor-row"><code>${trechos(e, /_/g, () => html`_<wbr>`)}</code><span>${o}</span></div>`)}</div></div>` : ''}
    </section>`}`;
}

/* --------- Aparência */
export function maisAparencia() {
  const cor = corAppAtual(), tema = temaAqui();
  return html`<section class="card" id="tema">${maisCab('contrast', 'Tema')}
      ${maisLead('Cada aparelho guarda a sua escolha.')}
      <div class="seg temas" role="radiogroup" aria-label="Tema">${[['auto', 'Sistema', 'smartphone'], ['claro', 'Claro', 'sun'], ['escuro', 'Escuro', 'moon']].map(([k, n, i]) =>
        html`<button role="radio" aria-checked="${tema === k}" class="${tema === k ? 'on' : ''}" data-a="tema" data-v="${k}">${ic(i)}<span>${n}</span></button>`)}</div></section>
    <section class="card" id="cor">${maisCab('palette', 'Cor do módulo')}
      ${maisLead('Vale para todos os aparelhos.')}
      ${linhaChave('cor_dia', corDiaOn(), 'Cor do dia', 'Muda a cor do módulo todo dia.')}
      ${etiquetasCor(cor, 'cor', 'Cor do módulo')}</section>`;
}

/* O Avisar no celular da conta que vence (no Fluxo de caixa) e o do investimento que vence. O que avisar e o texto são do due_notices.py. O horário
   em botões, com o Outro abrindo a caixa dos horários, de meia em meia hora */
const HORAS_AVISO = ['08:00', '09:00', '12:00', '18:00'];
export const CONTA_DIAS = [[0, 'No dia', 'sun'], [1, '1 dia'], [2, '2 dias'], [3, '3 dias'], [5, '5 dias']], CONTA_DIAS_ATE = 30;
export const antesTxt = n => n ? `${n} dia${n === 1 ? '' : 's'} antes` : 'No dia';
function escolhaHora(k, vale) {
  const outro = !HORAS_AVISO.includes(vale), horas = Array.from({ length: 48 }, (_, i) => `${String(i >> 1).padStart(2, '0')}:${i % 2 ? '30' : '00'}`);
  if (!horas.includes(vale)) horas.push(vale), horas.sort();
  return html`<div class="campo esc-hora">${rotuloCampo('clock', 'Horário')}<div class="seg mini" data-sc-grade role="radiogroup" aria-label="Horário">${HORAS_AVISO.map(h =>
    html`<button class="${h === vale ? 'on' : ''}" role="radio" aria-checked="${h === vale}" data-a="aviso-hora" data-k="${k}" data-v="${h}">${ic('clock', 'ic-s')}${h}</button>`)}${
    btOutro(outro, { role: 'radio', 'aria-checked': outro, 'data-a': 'aviso-hora', 'data-k': k, 'data-v': outro ? vale : '20:00' })}</div>${
    outro ? html`<div class="outro-n"><select class="inp" data-aviso-hora="${k}" aria-label="Outro horário">${horas.map(x => html`<option value="${x}" .selected=${live(x === vale)}>${x}</option>`)}</select></div>` : ''}</div>`;
}
function avisoContas() {
  const a = S.d.ajustes, on = a.conta_aviso === true;
  return pedacos([linhaChave('conta_aviso', on, 'Avisar no celular', 'As contas que vencem e as atrasadas, numa mensagem por dia.'), on ? subOpcoes(html`${escolhaHora('conta_aviso_hora', a.conta_aviso_hora || '09:00')}
      <div class="campo esc-dias">${rotuloCampo('calendar', 'Quantos dias antes')}${escolhaDias('conta_aviso_dias', 'conta-dias', CONTA_DIAS, a.conta_aviso_dias ?? 1, 'Quantos dias antes', '', '', ' antes')}</div>
      ${quemRecebe('conta_aviso_para', true, 'contas')}`) : '']);
}
const avisoInvest = () => pedacos([linhaChave('inv_aviso', S.d.ajustes.inv_aviso === true, 'Avisar no celular', 'Os investimentos que vencem: 7 dias antes e no dia, às 9h.'), S.d.ajustes.inv_aviso === true ? subOpcoes(quemRecebe('inv_aviso_para', true, 'investimentos')) : '']);
/* --------- Opções: o jeito de o app funcionar, para a casa toda */
export function maisOpcoes() {
  const a = S.d.ajustes;
  return html`<section class="card" id="op-inicio">${maisCab('clock', 'Agora')}
      ${linhaChave('dicas', a.dicas !== false, 'Dicas de economia', iaOn() ? 'No Agora, os planos anuais mais baratos e as categorias acima da média.'
        : 'No Agora, as categorias acima da média. Os planos anuais precisam da IA.')}</section>
    ${opcoesDicas()}
    ${opcoesEmail()}
    <section class="card" id="op-caixa">${maisCab('fluxo', 'Fluxo de caixa')}
      ${linhaChave('prever_dia', a.prever_dia !== false, 'Prever o dia a dia', `Os próximos meses somam a média do dia a dia, ${brl(mediaVariaveis(), 0)} por mês, além dos fixos, das parcelas e das faturas.`)}
      ${linhaChave('dividir', dividirOn(), 'Dividir gastos', 'Diga na despesa com quem se divide. O Caixa mostra quem deve a quem.')}
      ${linhaChave('reembolsos', reembOn(), 'Reembolsos', 'Diga na despesa que vai pedir de volta. Mais › Reembolsos mostra o que falta pedir e o que falta cair.')}
      ${opcoesFecha()}${avisoContas()}</section>
    <section class="card" id="op-invest">${maisCab('wallet', 'Investimentos')}
      ${linhaChave('corrigir', a.corrigir !== false, 'Corrigir valores pelo rendimento', 'Mostra quanto cada investimento vale hoje, pelo rendimento. A renda variável fica com o último valor que você pôs.')}
      ${linhaChaveIdx(S.d.indices)}${avisoInvest()}
      ${linhaChave('financia', finOn(), 'Financiamentos', 'Em Mais › Financiamentos, quanto falta da casa, do carro ou do empréstimo, e se vale antecipar. O patrimônio desconta o que falta.')}</section>
    ${cardPerdaBens()}
    ${opcoesOport()}
    ${opcoesBen()}
    ${opcoesAcesso()}
    ${opcoesAtalho()}`;
}
/* O mês fecha (no Fluxo de caixa): no último dia, num dia fixo ou no dia em que o salário entra. Embaixo, de que dia a que dia vai o mês de agora e
   o que isso muda. */
const FECHA_OPS = [['ultimo', 'No último dia', 'calendar'], ['dia', 'Num dia fixo', 'calendar-days'], ['salario', 'No salário', 'wallet']];
function opcoesFecha() {
  const a = S.d.ajustes, modo = ['dia', 'salario'].includes(a.mes_fecha) ? a.mes_fecha : 'ultimo';
  const seg = html`<div class="seg comp-seg" role="radiogroup" aria-label="O mês fecha">${FECHA_OPS.map(([k, n, i]) =>
    html`<button class="${k === modo ? 'on' : ''}" role="radio" aria-checked="${k === modo}" data-a="comp-modo" data-v="${k}">${ic(i, 'ic-s')}${n}</button>`)}</div>`;
  let h = html`<div class="linha-sw sem-sw"><div>${tituloLinha('calendar-days', 'O mês fecha')}<span>O Caixa, o Fluxo e o Fim do mês contam o mês até esse dia.</span></div></div>${seg}`;
  if (modo === 'ultimo') return html`<div class="comp-campo">${h}</div>`;
  let sub = '';
  if (modo === 'dia') {
    const d = fechaCfg().dia;
    sub = html`<div class="campo">${rotuloCampo('calendar', 'Dia', 'comp-dia')}<select class="inp" id="comp-dia" data-comp="dia" aria-label="Dia em que o mês fecha">${
      Array.from({ length: 28 }, (_, k) => k + 1).map(n => html`<option value="${n}" .selected=${live(n === d)}>Dia ${n}</option>`)}</select></div>`;
  } else {
    const recs = recebimentosFixos(), v = a.mes_fixo || '';
    sub = recs.length ? html`<div class="campo">${rotuloCampo('repeat', 'Recebimento', 'comp-rec')}<select class="inp" id="comp-rec" data-comp="fixo" aria-label="Recebimento do salário">
        <option value="" .selected=${live(!recs.some(r => r.id === v))}>Escolha</option>${recs.map(r => html`<option value="${r.id}" .selected=${live(r.id === v)}>${r.descricao || 'Recebimento'} · todo dia ${+r.dia || 1}</option>`)}</select></div>`
      : html`<p class="nota">Cadastre o salário como um recebimento fixo, em Mais › Fixos, para escolher aqui.</p>`;
  }
  if (compOn()) {
    const ym = compHoje(), fim = fimComp(ym), nm = MESES_LONGOS[+ym.slice(5) - 1];
    sub = juntar(sub, html`<p class="comp-ex">${ic('info', 'ic-s')}<span>Agora: <b>${maiuscula(nm)}, de ${faixaComp(ym)}</b>. ${fechaCfg().modo === 'salario'
      ? `O salário que entra em ${diaMes(fim)} paga o que vence até lá: entra em ${nm}.` : `O que vence até ${diaMes(fim)} entra em ${nm}.`}</span></p>`);
  }
  return html`<div class="comp-campo">${h}${subOpcoes(sub)}</div>`;
}
/* Os logins do Home Assistant que abrem o GerencIA. Só quem administra vê e muda; quem administra entra sempre. O servidor confere cada pedido (o
   access_control.py). */
function opcoesAcesso() {
  if (!administra()) return '';
  const A = S.acesso;
  if (A === undefined && !FALTA.has('acesso')) carregarAcesso();
  if (A && !A.administra) return '';
  let h = juntar(maisCab('lock', 'Quem abre este módulo'));
  if (!A) return html`<section class="card" id="op-acesso">${h}${faltaCartao('acesso') || html`<p class="nota">Procurando os logins da casa…</p>`}</section>`;
  h = juntar(h, html`<div class="seg" role="radiogroup" aria-label="Quem abre este módulo">${[[true, 'users', 'Todos da casa'], [false, 'user', 'Só alguns']].map(([k, i, n]) =>
    html`<button class="${A.todos === k ? 'on' : ''}" role="radio" aria-checked="${A.todos === k}" data-a="acesso-todos" data-v="${k ? 1 : ''}">${ic(i, 'ic-s')}${n}</button>`)}</div>`);
  h = juntar(h, (!A.todos) ? subOpcoes(html`<div class="campo"><label>${ic('users', 'ic-s')}Quem pode abrir</label><div class="chips c2">${A.logins.map(u =>
    html`<button class="chip quem-p${u.pode ? ' on' : ''}" data-a="acesso-quem" data-v="${u.id}" aria-pressed="${u.pode}" ?disabled=${u.admin}>${ic(u.admin ? 'lock' : 'user', 'ic-s')}<span>${u.nome}</span></button>`)}</div>
    <p class="nota">Quem administra sempre abre. Os outros veem só um aviso, sem nenhum dado.</p></div>`) : '');
  return html`<section class="card" id="op-acesso">${h}</section>`;
}
function carregarAcesso() {
  if (S.acessoPedido) return;
  S.acessoPedido = api.acesso().then(r => { S.acesso = r; }, e => faltou('acesso', e, carregarAcesso)).then(() => { S.acessoPedido = null; if (S.ui.maisTela === 'config') render(); });
}
export const gravarAcesso = c => api.acesso(c);
// Atalho no celular (igual em todos os apps da família): o caminho do app no Home Assistant, para um ícone na tela inicial
// que abre o app direto (Atalho fixado do app do Home Assistant no Android). Fora do Home Assistant, não aparece.
function opcoesAtalho() {
  if (!S.atalho) return '';
  return html`<section class="card" id="op-atalho">${maisCab('smartphone', 'Atalho no celular')}
    ${maisLead('Um ícone na tela inicial do celular que abre o GerencIA direto.')}
    <ol class="passos"><li>No app do Home Assistant: <b>Configurações › Aplicativo complementar › Gerenciar atalhos</b>.</li><li>Em <b>Atalho fixado</b>, escolha o tipo <b>Painel</b> e cole o <b>Caminho</b> abaixo.</li></ol>
    <div class="campo"><label class="lbl" for="op-atalho-c">Caminho</label><div class="copiar"><input id="op-atalho-c" class="inp" readonly .value=${valorVivo(S.atalho)}><button class="btn out" data-a="copiar" data-v="op-atalho-c">${ic('copy', 'ic-s')}Copiar</button></div></div></section>`;
}
// Copiar um texto que não está num campo: sem a área de transferência (http), vai por um campo escondido
export async function copiarTexto(t, msg) {
  try {
    if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(t);
    else {
      const c = Object.assign(document.createElement('textarea'), { value: t, className: 'sr-only', readOnly: true });
      document.body.append(c); c.select();
      const foi = document.execCommand('copy'); c.remove();
      if (!foi) throw new Error('não copiou');
    }
    toast(msg);
  } catch { toast('Não consegui copiar. Abra a conta e copie o código no campo.'); }
}

/* Dicas de economia: conferir sozinho (todo dia, no horário) e avisar no celular, como o aviso de prazos do ResolvIA:
   o aviso vai para as pessoas escolhidas, nos celulares ligados a elas no Home Assistant (Configurações › Pessoas).
   Os planos anuais são conferidos pela IA: sem ela (ou com as dicas desligadas), a seção some. */
function opcoesDicas() {
  const a = S.d.ajustes;
  if (a.dicas === false || !iaOn()) return '';
  const auto = a.dicas_auto !== false, aviso = a.dicas_aviso === true, freq = DICAS_FREQ[a.dicas_freq] ? a.dicas_freq : numeroOutro(a.dicas_freq, 'dias') || 'mes';
  let h = juntar(html`${maisCab('percent', 'Dicas de economia')}
    ${maisLead('A IA confere as assinaturas e mostra no Agora onde dá para economizar.')}
    ${linhaChave('dicas_auto', auto, 'Conferir sozinho', 'O GerencIA confere cada assinatura nova assim que você a põe.')}`);
  // de quanto em quanto tempo, como as escolhas do ResolvIA (a assinatura nova é conferida logo)
  h = juntar(h, auto ? subOpcoes(escolhaDias('dicas_freq', 'dicas-freq', Object.entries(DICAS_FREQ).map(([k, [t]]) => [k, t]), freq, 'De quanto em quanto tempo', 'A cada', ' op-freq')) : '');
  h = juntar(h, linhaChave('dicas_aviso', aviso, 'Avisar no celular', 'Avisa quando aparece uma dica nova.'));
  h = juntar(h, aviso ? subOpcoes(quemRecebe()) : '');
  return html`<section class="card" id="op-dicas">${h}</section>`;
}
// Faturas por e-mail: o aviso no celular quando uma fatura fica pronta para conferir (como o das dicas)
function opcoesEmail() {
  if (!emailOn()) return '';
  const aviso = S.d.ajustes.email_aviso === true;
  return html`<section class="card" id="op-email">${maisCab('mail', 'Faturas por e-mail')}
    ${maisLead('A IA lê a fatura que chega por e-mail e deixa para você conferir no Agora.')}
    ${linhaChave('email_aviso', aviso, 'Avisar no celular', 'Avisa quando uma fatura do e-mail fica pronta para conferir.')}
    ${aviso ? subOpcoes(quemRecebe('email_para', true, 'email')) : ''}</section>`;
}
// o que só vale com a chave de cima ligada fica num quadro recuado, logo abaixo dela
export const subOpcoes = corpo => html`<div class="sub-op"><div class="sub-box">${corpo}</div></div>`;
// Numa janela, a chave que não é de um campo fica no campo Opções, o último antes do pé, no quadro recuado; fechado, ele diz as que estão ligadas
export const campoOpcoes = linhas => html`<div class="campo" data-opcoes><div class="lbl">Opções</div>${subOpcoes(linhas)}</div>`;
const DICAS_FREQ = { semana: ['Toda semana', 7], quinzena: ['A cada 15 dias', 15], mes: ['Todo mês', 30] };
// A frequência das dicas é uma das três ou, no Outro, os dias (os de uma das três voltam a ser ela)
export const freqDicas = v => DICAS_FREQ[v] ? v : Object.keys(DICAS_FREQ).find(k => DICAS_FREQ[k][1] === +v) || +v;
// por que quem está usando o app não recebe o aviso; no site, o login já é a pessoa: falta só ligar os avisos em A sua conta
export const semAviso = eu => !eu && daCasa().ha ? 'Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).' : eu && eu.celular ? '' : daCasa().semCelular;
export function quemRecebe(chave = 'dicas_para', testar = true, tipo = '') {
  const P = S.avisoPessoas;
  if (P === undefined && !FALTA.has('pessoas')) carregarPessoasAviso();
  const para = new Set(S.d.ajustes[chave] || []);
  const eu = P && P.pessoas ? P.pessoas.find(p => p.eu) : null;
  const porque = !P || !P.pessoas ? (P && P.erro) || '' : semAviso(eu);
  let h = juntar(html`<label>${ic('users', 'ic-s')}Quem recebe</label>`);
  if (P === undefined) h = juntar(h, faltaCartao('pessoas') || html`<p class="nota">Procurando as pessoas da casa…</p>`);
  else if (!P || !P.pessoas) h = juntar(h, html`<p class="nota">${(P && P.erro) || 'Não consegui ver as pessoas da casa.'}</p>`);
  else if (!P.pessoas.length) h = juntar(h, html`<p class="nota">${daCasa().ha ? 'Nenhuma pessoa da casa no Home Assistant.' : 'Nenhuma pessoa cadastrada no site.'}</p>`);
  else {
    // Os botões das pessoas de todo o app (o .chip, com a cor de cada uma), o «sem celular» embaixo do nome
    h = juntar(h, html`<div class="chips c2">${P.pessoas.map(p => { const c = hexDaCor(p.cor), on = para.has(p.id); return html`<button class="chip quem-p${on ? ' on' : ''}${c ? ' pcor' : ''}" data-a="aviso-pessoa" data-k="${chave}" data-v="${p.id}" aria-pressed="${on}" style=${c ? `--c:${c}` : nothing}>${c ? html`<span class="bol"></span>` : ic('user', 'ic-s')}<span>${p.nome}${p.celular ? '' : html`<small>sem celular</small>`}</span></button>`; })}</div>`);
    const sem = P.pessoas.filter(p => para.has(p.id) && !p.celular).map(p => p.nome);
    h = juntar(h, sem.length ? html`<p class="nota">Sem celular para ${juntarE(sem)}: ${daCasa().comoLigar}</p>` : '');
  }
  // O porquê do Testar desligado numa nota embaixo, com os textos do CorrerIA (no celular o title não aparece)
  return html`<div class="campo">${h}</div>${testar ? html`<button class="btn out op-testar" data-a="aviso-testar" data-v=${tipo || nothing} ?disabled=${!(eu && eu.celular)}>${ic('send')}Testar no meu celular</button>${porque ? html`<p class="nota op-porque">${porque}</p>` : ''}` : ''}`;
}
export function carregarPessoasAviso() {
  if (S.avisoPedido) return S.avisoPedido;
  S.avisoPedido = api.avisoPessoas().then(r => (S.avisoPessoas = r), e => { faltou('pessoas', e, carregarPessoasAviso); return { pessoas: null }; })
    .then(r => { S.avisoPedido = null; if (S.ui.maisTela === 'config') render(); return r; });
  return S.avisoPedido;
}
