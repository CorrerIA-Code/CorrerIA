/* As Configurações: as abas e os cartões. */
import { collapsed } from "./bank-form.js";
import { MISSING, missingCard, wasMissing } from "../api/server.js";
import { speakCard, iaCard, memoryCard } from "../components/ai-card.js";
import { aiUsageCard } from "../components/ai-usage.js";
import { ic } from "../components/date-field.js";
import { noAccent } from "../components/photos.js";
import { currentAppColor, tagColors, iaOn, keyRow, moreHeader, moreLead, fieldLabel, rowTitle } from "../components/search.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { dayColorOn, themeHere } from "../core/theme.js";
import { LONG_MONTHS, compToday, compOn, accounts, monthDay, rangeComp, closesCfg, endComp, capitalize, accountName, otherNumber, recurringReceipts } from "../helpers/cash-math.js";
import { brl } from "../helpers/format.js";
import { hexOfColor } from "../helpers/investments-math.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { html, doMerge, live, nothing, chunks, excerpts, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { shoppingCard, emailCard, openFinanceCard, emailOn } from "./bill-emails.js";
import { splitOnMark, variablesAverage } from "./cash-flow.js";
import { energyCard } from "./energy.js";
import { btOther, daysChoice } from "./entry-form-parts.js";
import { more, numberChoice } from "../components/number-choice.js";
import { theAssetsCard, correriaCard, otherAppsCard } from "./house-goods.js";
import { assetLossCard } from "./more-sections.js";
import { keyRowIdx, benefitOptions, opportunityOptions } from "./opportunities.js";
import { finOn } from "./purchase-simulator.js";
import { cardFundos } from "./fund-quotas.js";
import { quotesCard, passwordsCard } from "./quotes-and-passwords.js";
import { refundOn } from "./refunds.js";
import { hourlySalaryCard } from "./salary-hours.js";
import { joinAnd } from "./saving-tips.js";

// o sensor da fatura de cada cartão (sensor.gerencia_fatura_banco_azul_ana): igual ao _cardId do shared_data.py
function statementSensors() {
  const usedItems = new Set();
  return accounts().filter(c => c.cartao).map(c => {
    const base = noAccent(accountName(c)).replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '') || 'cartao';
    const s = usedItems.has(base) ? `${base}_${String(c.id).toLowerCase().replace(/[^a-z0-9]/g, '').slice(-4)}` : base;
    usedItems.add(s);
    return ['sensor.gerencia_fatura_' + s, `a fatura do ${accountName(c)}: quando fecha e vence e o limite usado`];
  });
}
/* --------- Integrações: outros apps, IA, uso da IA e sensores */
export function moreIntegrations() {
  const a = S.d.ajustes, sens = a.sensores === true, withAssets = a.bens !== false && !!(S.bens && S.bens.ok);
  // só os sensores que o servidor cria: o da IA com Usar IA ligado; o dos bens com o InventarIA respondendo. Como no ResolvIA: a chave Criar
  // sensores e, num quadro embaixo dela, cada sensor numa linha com o que mostra
  const itemList = [
    ['sensor.gerencia_patrimonio', withAssets ? 'o patrimônio, com os bens' : 'o patrimônio'],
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
    ...statementSensors(),
    ...(withAssets ? [['sensor.gerencia_bens', 'os bens da casa, com o valor de hoje']] : []),
    ...(iaOn() ? [['sensor.gerencia_ia_hoje', 'pedidos à IA hoje, com erros, limite e tokens estimados']] : []),
  ];
  // a ordem da família: os outros apps › CorrerIA › IA › Falar › Uso da IA › (as faturas por e-mail) › Sensores
  return html`${otherAppsCard(a)}${theAssetsCard(a)}${correriaCard(a)}${iaCard()}${iaOn() ? chunks([memoryCard(), speakCard(), aiUsageCard(), emailCard(), passwordsCard()]) : ''}${shoppingCard()}${openFinanceCard()}${ofHome().aparelhos ? energyCard() : ''}${hourlySalaryCard()}${quotesCard()}${cardFundos()}
    ${!ofHome().ha ? '' : html`<section class="card" id="sensores">${moreHeader('activity', 'Sensores no Home Assistant')}
      ${keyRow('sensores', sens, 'Criar sensores', 'O que o GerencIA acompanha aparece no Home Assistant, para usar em painéis e automações.')}
      ${sens ? html`<div class="sub-op"><div class="sub-box sensor-list">${itemList.map(([e, o]) => html`<div class="sensor-row"><code>${excerpts(e, /_/g, () => html`_<wbr>`)}</code><span>${o}</span></div>`)}</div></div>` : ''}
    </section>`}`;
}

/* --------- Aparência */
export function moreAppearance() {
  const color = currentAppColor(), themeName = themeHere();
  return html`<section class="card" id="tema">${moreHeader('contrast', 'Tema')}
      ${moreLead('Cada aparelho guarda a sua escolha.')}
      <div class="seg theme-list" role="radiogroup" aria-label="Tema">${[['auto', 'Sistema', 'smartphone'], ['claro', 'Claro', 'sun'], ['escuro', 'Escuro', 'moon']].map(([k, n, i]) =>
        html`<button role="radio" aria-checked="${themeName === k}" class="${themeName === k ? 'on' : ''}" data-a="tema" data-v="${k}">${ic(i)}<span>${n}</span></button>`)}</div></section>
    <section class="card" id="cor">${moreHeader('palette', 'Cor do módulo')}
      ${moreLead('Vale para todos os aparelhos.')}
      ${keyRow('cor_dia', dayColorOn(), 'Cor do dia', 'Muda a cor do módulo todo dia.')}
      ${tagColors(color, 'cor', 'Cor do módulo')}</section>`;
}

/* O Avisar no celular da conta que vence (no Fluxo de caixa) e o do investimento que vence. O que avisar e o texto são do due_notices.py. O horário
   em botões, com o Outro abrindo a caixa dos horários, de meia em meia hora */
const NOTICE_HOURS = ['08:00', '09:00', '12:00', '18:00'];
export const COUNT_DAYS = [[0, 'No dia', 'sun'], [1, '1 dia'], [2, '2 dias'], [3, '3 dias'], [5, '5 dias']], COUNT_DAYS_UNTIL = 30;
export const beforeTxt = n => n ? `${n} dia${n === 1 ? '' : 's'} antes` : 'No dia';
function timeChoice(k, isValid) {
  const other = !NOTICE_HOURS.includes(isValid), hourList = Array.from({ length: 48 }, (_, i) => `${String(i >> 1).padStart(2, '0')}:${i % 2 ? '30' : '00'}`);
  if (!hourList.includes(isValid)) hourList.push(isValid), hourList.sort();
  return html`<div class="form-field choose-time">${fieldLabel('clock', 'Horário')}<div class="seg mini" data-choice-grid role="radiogroup" aria-label="Horário">${NOTICE_HOURS.map(h =>
    html`<button class="${h === isValid ? 'on' : ''}" role="radio" aria-checked="${h === isValid}" data-a="aviso-hora" data-k="${k}" data-v="${h}">${ic('clock', 'ic-s')}${h}</button>`)}${
    btOther(other, { role: 'radio', 'aria-checked': other, 'data-a': 'aviso-hora', 'data-k': k, 'data-v': other ? isValid : '20:00' })}</div>${
    other ? html`<div class="other-n"><select class="inp" data-aviso-hora="${k}" aria-label="Outro horário">${hourList.map(x => html`<option value="${x}" .selected=${live(x === isValid)}>${x}</option>`)}</select></div>` : ''}</div>`;
}
function accountsNotice() {
  const a = S.d.ajustes, on = a.conta_aviso === true;
  return chunks([keyRow('conta_aviso', on, 'Avisar no celular', 'As contas que vencem e as atrasadas, numa mensagem por dia.'), on ? subOptions(html`${timeChoice('conta_aviso_hora', a.conta_aviso_hora || '09:00')}
      <div class="form-field choose-days">${fieldLabel('calendar', 'Quantos dias antes')}${daysChoice('conta_aviso_dias', 'conta-dias', COUNT_DAYS, a.conta_aviso_dias ?? 1, 'Quantos dias antes', '', '', ' antes')}</div>
      ${whoGets('conta_aviso_para', true, 'contas')}`) : '']);
}
const investNotice = () => chunks([keyRow('inv_aviso', S.d.ajustes.inv_aviso === true, 'Avisar no celular', 'Os investimentos que vencem: uns dias antes e no dia.'),
  S.d.ajustes.inv_aviso === true ? subOptions(html`${timeChoice('inv_aviso_hora', S.d.ajustes.inv_aviso_hora || '09:00')}${numberChoice('inv_aviso_dias')}${whoGets('inv_aviso_para', true, 'investimentos')}`) : '']);
/* --------- Opções: o jeito de o app funcionar, para a casa toda */
export function optionsTab() {
  const a = S.d.ajustes;
  return html`<section class="card" id="op-inicio">${moreHeader('clock', 'Agora')}
      ${keyRow('dicas', a.dicas !== false, 'Dicas de economia', `No Agora, ${iaOn() ? 'os planos anuais mais baratos e ' : ''}as categorias acima da média.`)}
      ${more('now', () => ['agora_dias', 'teste_dias', ...(refundOn() ? ['reembolso_dias'] : [])].map(numberChoice))}</section>
    ${tipsOptions()}
    ${emailOptions()}
    <section class="card" id="op-caixa">${moreHeader('fluxo', 'Fluxo de caixa')}
      ${keyRow('prever_dia', a.prever_dia !== false, 'Prever o dia a dia', `Os próximos meses somam a média do dia a dia, ${brl(variablesAverage(), 0)} por mês, além dos fixos, das parcelas e das faturas.`)}
      ${keyRow('dividir', splitOnMark(), 'Dividir gastos', 'Diga na despesa com quem se divide. O Caixa mostra quem deve a quem.')}
      ${keyRow('reembolsos', refundOn(), 'Reembolsos', 'Diga na despesa que vai pedir de volta. Mais › Reembolsos mostra o que falta pedir e o que falta cair.')}
      ${closeOptions()}${accountsNotice()}</section>
    <section class="card" id="op-invest">${moreHeader('wallet', 'Investimentos')}
      ${keyRow('corrigir', a.corrigir !== false, 'Corrigir valores pelo rendimento', 'Mostra quanto cada investimento vale hoje, pelo rendimento. A renda variável fica com o último valor que você pôs.')}
      ${keyRowIdx(S.d.indices)}${investNotice()}
      ${keyRow('financia', finOn(), 'Financiamentos', 'Em Mais › Financiamentos, quanto falta da casa, do carro ou do empréstimo, e se vale antecipar. O patrimônio desconta o que falta.')}</section>
    ${assetLossCard()}
    <section class="card" id="op-graficos">${moreHeader('chart-column', 'Gráficos')}
      ${moreLead('Quando a frase de cada gráfico fica vermelha, e quanto é uma boa sobra. O PDF e o CorrerIA seguem os mesmos números.')}
      ${collapsed('chart-lines', 'O que pede atenção', 4, () => chunks(['renda_max', 'cartao_max', 'subiu_reais', 'subiu_pct'].map(numberChoice)), 'alert', false)}
      ${collapsed('chart-goal', 'A meta do Quanto sobrou', 2, () => chunks(['sobra_de', 'sobra_ate'].map(numberChoice)), 'wallet', false)}</section>
    ${opportunityOptions()}
    ${benefitOptions()}
    ${accessOptions()}
    ${shortcutOptions()}`;
}
/* O mês fecha (no Fluxo de caixa): no último dia, num dia fixo ou no dia em que o salário entra. Embaixo, de que dia a que dia vai o mês de agora e
   o que isso muda. */
const CLOSE_OPS = [['ultimo', 'No último dia', 'calendar'], ['dia', 'Num dia fixo', 'calendar-days'], ['salario', 'No salário', 'wallet']];
function closeOptions() {
  const a = S.d.ajustes, mode = ['dia', 'salario'].includes(a.mes_fecha) ? a.mes_fecha : 'ultimo';
  const sec = html`<div class="seg composition-seg" role="radiogroup" aria-label="O mês fecha">${CLOSE_OPS.map(([k, n, i]) =>
    html`<button class="${k === mode ? 'on' : ''}" role="radio" aria-checked="${k === mode}" data-a="comp-modo" data-v="${k}">${ic(i, 'ic-s')}${n}</button>`)}</div>`;
  let h = html`<div class="line-sw no-sw"><div>${rowTitle('calendar-days', 'O mês fecha')}<span>O Caixa, o Fluxo e o Fim do mês contam o mês até esse dia.</span></div></div>${sec}`;
  if (mode === 'ultimo') return html`<div class="composition-field">${h}</div>`;
  let sub = '';
  if (mode === 'dia') {
    const d = closesCfg().dia;
    sub = html`<div class="form-field">${fieldLabel('calendar', 'Dia', 'composition-day')}<select class="inp" id="composition-day" data-comp="dia" aria-label="Dia em que o mês fecha">${
      Array.from({ length: 28 }, (_, k) => k + 1).map(n => html`<option value="${n}" .selected=${live(n === d)}>Dia ${n}</option>`)}</select></div>`;
  } else {
    const recs = recurringReceipts(), v = a.mes_fixo || '';
    sub = recs.length ? html`<div class="form-field">${fieldLabel('repeat', 'Recebimento', 'composition-rec')}<select class="inp" id="composition-rec" data-comp="fixo" aria-label="Recebimento do salário">
        <option value="" .selected=${live(!recs.some(r => r.id === v))}>Escolha</option>${recs.map(r => html`<option value="${r.id}" .selected=${live(r.id === v)}>${r.descricao || 'Recebimento'} · todo dia ${+r.dia || 1}</option>`)}</select></div>`
      : html`<p class="note-text">Cadastre o salário como um recebimento fixo, em Mais › Fixos, para escolher aqui.</p>`;
  }
  if (compOn()) {
    const ym = compToday(), end = endComp(ym), nm = LONG_MONTHS[+ym.slice(5) - 1];
    sub = doMerge(sub, html`<p class="composition-ex">${ic('info', 'ic-s')}<span>Agora: <b>${capitalize(nm)}, de ${rangeComp(ym)}</b>. ${closesCfg().modo === 'salario'
      ? `O salário que entra em ${monthDay(end)} paga o que vence até lá: entra em ${nm}.` : `O que vence até ${monthDay(end)} entra em ${nm}.`}</span></p>`);
  }
  return html`<div class="composition-field">${h}${subOptions(sub)}</div>`;
}
/* Os logins do Home Assistant que abrem o GerencIA. Só quem administra vê e muda; quem administra entra sempre. O servidor confere cada pedido (o
   access_control.py). */
function accessOptions() {
  if (!manages()) return '';
  const A = S.acesso;
  if (A === undefined && !MISSING.has('acesso')) loadAccess();
  if (A && !A.administra) return '';
  let h = doMerge(moreHeader('lock', 'Quem abre este módulo'));
  if (!A) return html`<section class="card" id="op-acesso">${h}${missingCard('acesso') || html`<p class="note-text">Procurando os logins da casa…</p>`}</section>`;
  h = doMerge(h, html`<div class="seg" role="radiogroup" aria-label="Quem abre este módulo">${[[true, 'users', 'Todos da casa'], [false, 'user', 'Só alguns']].map(([k, i, n]) =>
    html`<button class="${A.todos === k ? 'on' : ''}" role="radio" aria-checked="${A.todos === k}" data-a="acesso-todos" data-v="${k ? 1 : ''}">${ic(i, 'ic-s')}${n}</button>`)}</div>`);
  h = doMerge(h, (!A.todos) ? subOptions(html`<div class="form-field"><label>${ic('users', 'ic-s')}Quem pode abrir</label><div class="chips c2">${A.logins.map(u =>
    html`<button class="chip who-p${u.pode ? ' on' : ''}" data-a="acesso-quem" data-v="${u.id}" aria-pressed="${u.pode}" ?disabled=${u.admin}>${ic(u.admin ? 'lock' : 'user', 'ic-s')}<span>${u.nome}</span></button>`)}</div>
    <p class="note-text">Quem administra sempre abre. Os outros veem só um aviso, sem nenhum dado.</p></div>`) : '');
  return html`<section class="card" id="op-acesso">${h}</section>`;
}
function loadAccess() {
  if (S.acessoPedido) return;
  S.acessoPedido = api.acesso().then(r => { S.acesso = r; }, e => wasMissing('acesso', e, loadAccess)).then(() => { S.acessoPedido = null; if (S.ui.maisTela === 'config') render(); });
}
export const writeAccess = c => api.acesso(c);
// Atalho no celular (igual em todos os apps da família): o caminho do app no Home Assistant, para um ícone na tela inicial
// que abre o app direto (Atalho fixado do app do Home Assistant no Android). Fora do Home Assistant, não aparece.
function shortcutOptions() {
  if (!S.atalho) return '';
  return html`<section class="card" id="op-atalho">${moreHeader('smartphone', 'Atalho no celular')}
    ${moreLead('Um ícone na tela inicial do celular que abre o GerencIA direto.')}
    <ol class="instructions"><li>No app do Home Assistant: <b>Configurações › Aplicativo complementar › Gerenciar atalhos</b>.</li><li>Em <b>Atalho fixado</b>, escolha o tipo <b>Painel</b> e cole o <b>Caminho</b> abaixo.</li></ol>
    <div class="form-field"><label class="lbl" for="op-shortcut-c">Caminho</label><div class="copy-button"><input id="op-shortcut-c" class="inp" readonly .value=${valorVivo(S.atalho)}><button class="btn out" data-a="copiar" data-v="op-shortcut-c">${ic('copy', 'ic-s')}Copiar</button></div></div></section>`;
}
// Copiar um texto que não está num campo: sem a área de transferência (http), vai por um campo escondido
export async function copyText(t, msg) {
  try {
    if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(t);
    else {
      const c = Object.assign(document.createElement('textarea'), { value: t, className: 'sr-only', readOnly: true });
      document.body.append(c); c.select();
      const wasDone = document.execCommand('copy'); c.remove();
      if (!wasDone) throw new Error('não copiou');
    }
    toast(msg);
  } catch { toast('Não consegui copiar. Abra a conta e copie o código no campo.'); }
}

/* Dicas de economia: conferir sozinho (todo dia, no horário) e avisar no celular, como o aviso de prazos do ResolvIA:
   o aviso vai para as pessoas escolhidas, nos celulares ligados a elas no Home Assistant (Configurações › Pessoas).
   Os planos anuais são conferidos pela IA: sem ela (ou com as dicas desligadas), a seção some. */
function tipsOptions() {
  const a = S.d.ajustes;
  if (a.dicas === false || !iaOn()) return '';
  const auto = a.dicas_auto !== false, notice = a.dicas_aviso === true, freq = TIPS_FREQ[a.dicas_freq] ? a.dicas_freq : otherNumber(a.dicas_freq, 'dias') || 'mes';
  let h = doMerge(html`${moreHeader('percent', 'Dicas de economia')}
    ${moreLead('A IA confere as assinaturas e mostra no Agora onde dá para economizar.')}
    ${keyRow('dicas_auto', auto, 'Conferir sozinho', 'O GerencIA confere cada assinatura nova assim que você a põe.')}`);
  // de quanto em quanto tempo, como as escolhas do ResolvIA (a assinatura nova é conferida logo)
  h = doMerge(h, auto ? subOptions(daysChoice('dicas_freq', 'dicas-freq', Object.entries(TIPS_FREQ).map(([k, [t]]) => [k, t]), freq, 'De quanto em quanto tempo', 'A cada', ' op-freq')) : '');
  h = doMerge(h, keyRow('dicas_aviso', notice, 'Avisar no celular', 'Avisa quando aparece uma dica nova.'));
  h = doMerge(h, notice ? subOptions(whoGets()) : '');
  return html`<section class="card" id="op-dicas">${h}</section>`;
}
// Faturas por e-mail: o aviso no celular quando uma fatura fica pronta para conferir (como o das dicas)
function emailOptions() {
  if (!emailOn()) return '';
  const notice = S.d.ajustes.email_aviso === true;
  return html`<section class="card" id="op-email">${moreHeader('mail', 'Faturas por e-mail')}
    ${moreLead('A IA lê a fatura que chega por e-mail e deixa para você conferir no Agora.')}
    ${keyRow('email_aviso', notice, 'Avisar no celular', 'Avisa quando uma fatura do e-mail fica pronta para conferir.')}
    ${notice ? subOptions(whoGets('email_para', true, 'email')) : ''}
    ${numberChoice('email_guardar')}</section>`;
}
// o que só vale com a chave de cima ligada fica num quadro recuado, logo abaixo dela
export const subOptions = body => html`<div class="sub-op"><div class="sub-box">${body}</div></div>`;
// Numa janela, a chave que não é de um campo fica no campo Opções, o último antes do pé, no quadro recuado; fechado, ele diz as que estão ligadas
export const optionsField = rows => html`<div class="form-field" data-options><div class="lbl">Opções</div>${subOptions(rows)}</div>`;
const TIPS_FREQ = { semana: ['Toda semana', 7], quinzena: ['A cada 15 dias', 15], mes: ['Todo mês', 30] };
// A frequência das dicas é uma das três ou, no Outro, os dias (os de uma das três voltam a ser ela)
export const tipsFreq = v => TIPS_FREQ[v] ? v : Object.keys(TIPS_FREQ).find(k => TIPS_FREQ[k][1] === +v) || +v;
// por que quem está usando o app não recebe o aviso; no site, o login já é a pessoa: falta só ligar os avisos em A sua conta
export const noNotice = me => !me && ofHome().ha ? 'Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).' : me && me.celular ? '' : ofHome().semCelular;
export function whoGets(key = 'dicas_para', testar = true, kind = '') {
  const P = S.avisoPessoas;
  if (P === undefined && !MISSING.has('pessoas')) loadNoticePeople();
  const to = new Set(S.d.ajustes[key] || []);
  const me = P && P.pessoas ? P.pessoas.find(p => p.eu) : null;
  const why = !P || !P.pessoas ? (P && P.erro) || '' : noNotice(me);
  let h = doMerge(html`<label>${ic('users', 'ic-s')}Quem recebe</label>`);
  if (P === undefined) h = doMerge(h, missingCard('pessoas') || html`<p class="note-text">Procurando as pessoas da casa…</p>`);
  else if (!P || !P.pessoas) h = doMerge(h, html`<p class="note-text">${(P && P.erro) || 'Não consegui ver as pessoas da casa.'}</p>`);
  else if (!P.pessoas.length) h = doMerge(h, html`<p class="note-text">${ofHome().ha ? 'Nenhuma pessoa da casa no Home Assistant.' : 'Nenhuma pessoa cadastrada no site.'}</p>`);
  else {
    // Os botões das pessoas de todo o app (o .chip, com a cor de cada uma), o «sem celular» embaixo do nome
    h = doMerge(h, html`<div class="chips c2">${P.pessoas.map(p => { const c = hexOfColor(p.cor), on = to.has(p.id); return html`<button class="chip who-p${on ? ' on' : ''}${c ? ' pcor' : ''}" data-a="aviso-pessoa" data-k="${key}" data-v="${p.id}" aria-pressed="${on}" style=${c ? `--c:${c}` : nothing}>${c ? html`<span class="boleto"></span>` : ic('user', 'ic-s')}<span>${p.nome}${p.celular ? '' : html`<small>sem celular</small>`}</span></button>`; })}</div>`);
    const without = P.pessoas.filter(p => to.has(p.id) && !p.celular).map(p => p.nome);
    h = doMerge(h, without.length ? html`<p class="note-text">Sem celular para ${joinAnd(without)}: ${ofHome().comoLigar}</p>` : '');
  }
  // O porquê do Testar desligado numa nota embaixo, com os textos do CorrerIA (no celular o title não aparece)
  return html`<div class="form-field">${h}</div>${testar ? html`<button class="btn out op-test" data-a="aviso-testar" data-v=${kind || nothing} ?disabled=${!(me && me.celular)}>${ic('send')}Testar no meu celular</button>${why ? html`<p class="note-text op-why">${why}</p>` : ''}` : ''}`;
}
export function loadNoticePeople() {
  if (S.avisoPedido) return S.avisoPedido;
  S.avisoPedido = api.avisoPessoas().then(r => (S.avisoPessoas = r), e => { wasMissing('pessoas', e, loadNoticePeople); return { pessoas: null }; })
    .then(r => { S.avisoPedido = null; if (S.ui.maisTela === 'config') render(); return r; });
  return S.avisoPedido;
}
