/* A janela de um lançamento. */
import { openCamera, closeCamera } from "../components/camera.js";
import { dateField, ic } from "../components/date-field.js";
import { codeField, readCode, byCode } from "../components/payment-code.js";
import { obsButton } from "../components/photos.js";
import { iaOn } from "../components/search.js";
import { confirm, closeSheet, renderSheet, restartChanges } from "../components/sheet.js";
import { $ } from "../core/constants.js";
import { INV_GONE, persist, refuse } from "../core/save.js";
import { S, clearRefund } from "../core/state.js";
import { DEFAULT_CATEGORIES, FDS, LONG_MONTHS, findEntry, addYm, advanceRecurring, writeOffLinked, everyTxt, catOf, paidKey, accountOf, accounts, cashDate, recurringDate, longDayText, ymDiff, fdsTxt, matchPurchase, capitalize, materialize, recurringMonths, accountName, monthName, purchaseParts, whenRecurring, realignRecurring, recMat, recById, recurringReceipts, repetition, sumMonths, sumParts, sumValue, partText, ymFrom, ymToday } from "../helpers/cash-math.js";
import { NF2, brl, clone, colorOk, fData, today, iso, pData, uid } from "../helpers/format.js";
import { CAM } from "../shared/camera.js";
import { classes, asText, html, doMerge, live, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { noCard } from "./bank-form.js";
import { noticeBecameEntry } from "./bank-notices.js";
import { otherButton, afterTheOther, trashFooter } from "./benefit-form.js";
import { assetButton, isSubscription } from "./benefits-reader.js";
import { splitOnMark, splitOf } from "./cash-flow.js";
import { LF, askAdjustInvestment, entersNow, askTakeFromInvestment, helpUndoContribution, appliedOf, btOther, eachForm, weekendField, contributionInvestField, splitErrors, refundErrors, choose, storeIR, storeExpenseSplit, storeRefund, contributionInvs, irOf, formIncomeTax, readDoc, freeLink, lockedElectricity, formMonths, recurringNames, entryOptions, otherForm, canBeFree, formSplit, formRefund, repeatsRecurring, round2, setLF, addContribution, tilesAI, kindIR } from "./entry-form-parts.js";
import { createEnabled, clearDiscounts, discountsSection } from "./income-deductions.js";
import { missingQuantity, quantityOf } from "./investment-quantity.js";
import { checkContribution } from "./pay.js";
import { refundOn, refundOf } from "./refunds.js";
import { helpTime, isHourLocked, hoursCfg } from "./salary-hours.js";
import { joinAnd } from "./saving-tips.js";

/* A câmera do código: a do Digitalizar, sem o disparo e sem a IA. O navegador lê a imagem no próprio aparelho */
export async function readWithCamera() {
  const formats = ['itf', 'qr_code'];
  let reader;
  try {
    const has = window.BarcodeDetector.getSupportedFormats ? await window.BarcodeDetector.getSupportedFormats() : formats;
    reader = new window.BarcodeDetector({ formats: formats.filter(x => has.includes(x)) });
  } catch { toast('Este navegador não lê códigos. Cole o código no campo.'); return; }
  await openCamera(null, true);
  const myOwn = CAM;
  while (CAM && CAM === myOwn && CAM.status === 'ao-vivo') {
    const v = $('#camera video');
    let readSet = [];
    try { if (v && v.videoWidth) readSet = await reader.detect(v); } catch { /* o quadro seguinte tenta de novo */ }
    if (CAM !== myOwn) return;
    const bom = readSet.map(x => readCode(x.rawValue)).find(x => !x.erro);
    if (bom) {
      try { if (navigator.vibrate) navigator.vibrate(15); } catch { /* ok */ }
      closeCamera();
      if (LF) { byCode(bom.codigo); renderSheet(); }
      return;
    }
    await new Promise(r => setTimeout(r, 200));
  }
}
export function buildEntryForm() {
  const f = LF, rec = f.tipo === 'receita', hj = iso(today());
  const cats = [...S.d.categorias, ...f.catsNovas].filter(c => c.tipo === f.tipo);
  const account = accountOf(f.conta);
  const linkRef = !rec && f.vinculo ? recById().get(f.vinculo) : null;
  const onCard = !linkRef && f.cartao && account?.cartao;
  // a compra paga que não mudou de dia, de conta nem de cartão continua na fatura em que foi paga
  const dc = onCard && f.pago && f.faturaPaga && f.faturaPaga[0] === paidKey(f) ? f.faturaPaga[1] : cashDate({ data: f.data, conta: f.conta, cartao: onCard, grupo: f.grupo, parcela: f.parcela });
  if (!f.pagoMexido) f.pago = !f.id && !rec && f.aporte ? false : dc <= hj;
  const r = f.recorrencia ? S.d.recorrencias.find(x => x.id === f.recorrencia) : null;
  const err = k => classes({ error: f.erros[k] });
  const msg = k => f.erros[k] ? html`<div class="msg-error">${f.erros[k]}</div>` : '';
  const apo = !rec && !!f.aporte;
  const title = f.ajuste ? 'Ajuste de saldo' : f.confirmando ? 'Confirmar recebimento' : f.id ? (rec ? 'Recebimento' : apo ? 'Aporte' : 'Despesa') : (rec ? 'Novo recebimento' : apo ? 'Novo aporte' : 'Nova despesa');
  // Em toda janela, o nome (aqui, a Descrição) antes do Trazer e do resto
  const sugest = [...new Set(S.d.lancamentos.filter(l => l.tipo === f.tipo && !l.ajuste).map(l => l.descricao))].slice(-60);
  let c = doMerge(html`<div class="form-field"><label for="lf-desc">Descrição</label><textarea id="lf-desc" class="inp grow" rows="1" data-lf="descricao" placeholder="${rec ? 'Ex.: Salário, Pix do João' : apo ? 'Ex.: Aporte nos investimentos, Tesouro do mês' : 'Ex.: Mercado, Aluguel, iFood'}" data-sug="dl-desc" autocomplete="off" .value=${valorVivo(f.descricao)}></textarea>
    <datalist id="dl-desc">${sugest.map(n => html`<option value="${n}">`)}</datalist></div>`);
  // Também no Novo aporte (a leitura do caixa já entende «apliquei 500 no CDB»: a saída como aporte e o investimento)
  c = doMerge(c, (!f.id && !f.ajuste) ? tilesAI('caixa') : '');
  if (!f.id) {
    // Toda escolha num campo com título
    c = doMerge(c, html`<div class="form-field"><div class="lbl">Tipo</div><div class="seg kind-seg" style="margin:0"><button class="${!rec && !apo ? 'on out-on' : ''}" data-a="lf-tipo" data-v="despesa">${ic('minus', 'ic-s')}Despesa</button>
      <button class="${rec ? 'on incoming-on' : ''}" data-a="lf-tipo" data-v="receita">${ic('plus', 'ic-s')}Recebimento</button>
      <button class="${apo ? 'on contribution-on' : ''}" data-a="lf-tipo" data-v="aporte">${ic('wallet', 'ic-s')}Aporte</button></div></div>`);
    c = doMerge(c, apo ? html`<div class="notice-fixed">${ic('wallet', 'ic-s')}<span>${repeatsRecurring(f) ? 'Entra no aporte por mês da projeção.' : 'Para entrar na projeção, escolha Todo mês.'}</span></div>` : '');
  }
  const namesR = r && recurringNames(recurringMonths(r));
  if (r && r.aporte) c = doMerge(c, html`<div class="notice-fixed">${ic('wallet', 'ic-s')}<span>Aporte nos seus investimentos, ${whenRecurring(r)}${fdsTxt(r)}. Valor de cada ${recurringMonths(r) > 1 ? 'vez' : 'mês'}: ${brl(r.valor)}. Entra no aporte por mês da projeção, na aba Invest.</span></div>`);
  else if (r && r.vinculo && !rec) c = doMerge(c, html`<div class="notice-fixed">${ic('repeat', 'ic-s')}<span>Gasto fixo, descontado de ${recById().get(r.vinculo)?.descricao || 'um recebimento'} ${everyTxt(recurringMonths(r))}. Valor de cada ${recurringMonths(r) > 1 ? 'vez' : 'mês'}: ${brl(r.valor)}.</span></div>`);
  else c = doMerge(c, r ? html`<div class="notice-fixed">${ic('repeat', 'ic-s')}<span>${rec ? 'Recebimento' : 'Gasto'} fixo, ${whenRecurring(r)}${fdsTxt(r)}. ${!rec && r.id === S.luzFixo ? 'O valor vem do consumo de energia.' : rec && hoursCfg().ligado && r.id === hoursCfg().fixo ? 'O valor vem das horas que você lança.' : `Valor de cada ${recurringMonths(r) > 1 ? 'vez' : 'mês'}: ${brl(r.valor)}.`} ${f.virtual ? `Falta confirmar ${namesR[3]}.` : ''}</span></div>` : '');
  c = doMerge(c, f.parcela ? html`<div class="notice-fixed">${ic('calendar', 'ic-s')}<span>Parcela ${f.parcela}</span></div>` : '');
  const otherOnes = purchaseParts(S.d, f).filter(l => l.id !== f.id);
  c = doMerge(c, (f.compra && otherOnes.length) ? html`<div class="notice-fixed">${ic('receipt', 'ic-s')}<span>P${partText(f).slice(1)}, com ${joinAnd(otherOnes.map(l => `${catOf(l.categoria)?.nome || 'Sem categoria'} (${brl(+l.valor || 0)})`))}. O dia, a conta e o pagamento mudam nas ${otherOnes.length + 1} partes.</span></div>` : '');
  const withParts = false;
  const grossTxt = rec && (f.descontos.length || f.descAberto) ? 'bruto' : '';
  const amountLabel = f.repete === 'parcelado' ? 'Valor total' : withParts ? 'Bruto (soma dos créditos)'
    : ['Valor', grossTxt, r ? namesR[0] : ''].filter(Boolean).join(' ');
  c = doMerge(c, withParts
    ? html`<div class="form-field"><div class="lbl">${amountLabel}</div><div class="prefix large read"><span>R$</span><b id="lf-gross" .textContent=${live(NF2.format(sumParts(f.partes)))}></b></div>${msg('valor')}</div>`
    : lockedElectricity(f)
      ? html`<div class="form-field lf-power"><label for="lf-value">${amountLabel}</label><div class="prefix large is-locked"><span>R$</span><input id="lf-value" readonly aria-readonly="true" inputmode="none" .value=${valorVivo(f.valor ? NF2.format(f.valor) : '')} placeholder="0,00">${ic('lock', 'ic-s')}</div>
        <div class="help-text with-ic">${ic('zap', 'ic-s')}<span>${(f.competencia || '') > ymToday() ? 'Estimativa pelo consumo deste mês. O valor entra sozinho quando o mês começar.' : 'Vem do consumo de energia e muda sozinho.'} Para pôr o valor da conta, marque como pago.</span></div></div>`
    : isHourLocked(f)
      ? html`<div class="form-field lf-power lf-time"><label for="lf-value">${amountLabel}</label><div class="prefix large is-locked"><span>R$</span><input id="lf-value" readonly aria-readonly="true" inputmode="none" .value=${valorVivo(f.valor ? NF2.format(f.valor) : '')} placeholder="0,00">${ic('lock', 'ic-s')}</div>
        <div class="help-text with-ic">${ic('clock', 'ic-s')}<span>${helpTime(f)}</span></div></div>`
      : html`<div class="form-field"><label for="lf-value">${amountLabel}</label><div class="prefix large" ${err('valor')}><span>R$</span><input id="lf-value" data-lf="valor" aria-required="true" inputmode="numeric" .value=${valorVivo(f.valor ? NF2.format(f.valor) : '')} placeholder="0,00"></div>${msg('valor')}</div>`);
  if (!f.ajuste && !apo) {
    let inside = html`<div class="lbl">Categoria</div><div class="chips" style="margin:0">${cats.map(k =>
      html`<button class="chip${f.categoria === k.id ? ' on' : ''}" data-a="lf-set" data-k="categoria" data-v="${k.id}" style="--c:${colorOk(k.cor) || '#B5B9C2'}"><span class="boleto"></span>${k.nome}</button>`)}</div>`;
    // Sem o + Categoria; a categoria nova é criada em Mais › Categorias
    c = doMerge(c, html`<div class="form-field">${inside}</div>`);
  }
  // Os Descontos na fonte só valem no Salário, então vêm logo depois da Categoria
  c = doMerge(c, discountsSection(f));
  c = doMerge(c, dateField('lf-data', f.gratisOn && canBeFree(f) ? 'O teste acaba em' : onCard ? (rec ? 'Data do estorno' : 'Data da compra') : 'Data', f.data, { 'data-lf': 'data' }, { tipo: 'livre' }), msg('data'), r && !f.ajuste ? weekendField(f, r) : '', html`
    <div class="form-field"><div class="lbl">Situação</div>${linkRef ? html`<p class="linked-st">${ic('repeat', 'ic-s')}Baixa com ${linkRef.descricao}</p>` : html`<div class="seg mini" style="margin:0">
      <button class="${f.pago ? 'on' : ''}" data-a="lf-pago" data-v="1">${ic('check', 'ic-s')}${rec ? (onCard ? 'Descontado' : 'Recebido') : apo ? 'Aplicado' : 'Pago'}</button>
      <button class="${!f.pago ? 'on' : ''}" data-a="lf-pago" data-v="">${ic('clock', 'ic-s')}${rec ? (onCard ? 'A descontar' : 'A receber') : apo ? 'A aplicar' : 'A pagar'}</button></div>`}${helpUndoContribution(f)}</div>`);
  c = doMerge(c, (apo && f.pago && !f.pagoOrig) ? contributionInvestField(f) : '');
  const recurringRecs = rec || apo || f.ajuste ? [] : recurringReceipts();
  if (recurringRecs.length || linkRef) {
    c = doMerge(c, html`<div class="form-field"><label for="lf-linked">Descontado de</label><select id="lf-linked" class="inp" data-lfv="1">
      <option value="">Nenhum recebimento</option>${recurringRecs.map(x => html`<option value="${x.id}" .selected=${live(f.vinculo === x.id)}>${x.descricao} (dia ${x.dia})</option>`)}</select>
      ${linkRef ? html`<div class="help-text">Fica pago junto com ${linkRef.descricao}.</div>` : ''}</div>`);
  }
  if (!linkRef) {
  c = doMerge(c, html`<div class="form-field"><div class="lbl">${rec ? 'Onde entrou' : apo ? 'De onde sai' : 'Como pagou'}</div><div class="chips" style="margin:0">
    <button class="chip${!f.conta ? ' on' : ''}" data-a="lf-conta" data-v="">${ic('x', 'ic-s')}Sem conta</button>
    ${accounts().map(k => html`<button class="chip${f.conta === k.id ? ' on' : ''}" data-a="lf-conta" data-v="${k.id}" style="--c:${colorOk(k.cor) || '#B5B9C2'}"><span class="boleto"></span>${accountName(k)}</button>`)}</div></div>`);
  // O débito ou o cartão num campo à parte, com o título. No recebimento, o mesmo campo diz se entrou na conta ou se é o estorno de uma
  // compra no cartão
  if (!apo && account?.cartao && !(rec && (f.ajuste || r))) {
    let dentro2 = doMerge(html`<div class="lbl">${rec ? 'Na conta ou na fatura' : 'Com qual cartão'}</div><div class="seg mini" style="margin:0"><button class="${!f.cartao ? 'on' : ''}" data-a="lf-cartao" data-v="">${ic('wallet', 'ic-s')}${rec ? 'Entrou na conta' : noCard(account)}</button>
      <button class="${f.cartao ? 'on' : ''}" data-a="lf-cartao" data-v="1">${ic('card', 'ic-s')}${rec ? 'Estorno na fatura' : 'Cartão de crédito'}</button></div>`);
    dentro2 = doMerge(dentro2, onCard ? html`<div class="help-text">${rec ? 'Desconta da' : 'Entra na'} fatura que vence em <b>${fData(pData(dc))}</b> (fecha dia ${account.fechamento}, vence dia ${account.vencimento}).</div>` : '');
    c = doMerge(c, html`<div class="form-field lf-card-field">${dentro2}</div>`);
  }
  }
  if (!f.id) {
    const other = f.repete === 'meses', nEach = eachForm(f);
    let dentro3 = doMerge(html`<div class="lbl">Repetir</div><div class="seg mini" style="margin:0">
      <button class="${f.repete === 'nao' ? 'on' : ''}" data-a="lf-set" data-k="repete" data-v="nao">${ic('calendar')}Uma vez</button>
      <button class="${f.repete === 'mensal' ? 'on' : ''}" data-a="lf-set" data-k="repete" data-v="mensal">${ic('repeat')}Todo mês</button>
      <button class="${f.repete === 'anual' ? 'on' : ''}" data-a="lf-set" data-k="repete" data-v="anual">${ic('repeat')}Todo ano</button>
      <button class="${f.repete === 'parcelado' ? 'on' : ''}" data-a="lf-set" data-k="repete" data-v="parcelado">${ic('card')}Parcelado</button>
      ${btOther(other, { 'data-a': 'lf-set', 'data-k': 'repete', 'data-v': 'meses' }, nEach && capitalize(everyTxt(nEach)))}</div>`);
    dentro3 = doMerge(dentro3, (f.repete === 'mensal') ? html`<div class="help-text">Todo dia ${+f.data.slice(8, 10)}, a partir de ${LONG_MONTHS[+f.data.slice(5, 7) - 1]}.</div>` : '');
    dentro3 = doMerge(dentro3, (f.repete === 'anual') ? html`<div class="help-text">Todo ano em ${+f.data.slice(8, 10)} de ${LONG_MONTHS[+f.data.slice(5, 7) - 1]}.</div>` : '');
    dentro3 = doMerge(dentro3, other ? otherForm(f, 'lf', 'lf-set', ['meses', 'anos'], { erro: f.erros.cada, ajuda: nEach && pData(f.data) ? `Depois desta, em ${longDayText(sumMonths(f.data, nEach))}.` : '' }) : '');
    if (f.repete === 'parcelado') {
      const n = +f.vezes || 0;
      dentro3 = doMerge(dentro3, html`<div class="duo duo-times"><div class="prefix" ${err('vezes')}><input data-lf="vezes" inputmode="numeric" .value=${valorVivo(f.vezes || '')} placeholder="10"><span>vezes</span></div>
        <div class="help-text" style="margin:0;align-self:center">${n >= 2 && f.valor ? html`${n}x de <b>${brl(installmentOf(f.valor, n))}</b>` : ''}</div></div>${msg('vezes')}
        ${rec || apo ? '' : html`<button class="btn out is-wide lf-cash-price" data-a="lf-avista">${ic('percent')}À vista ou parcelado?</button>`}`);
    }
    c = doMerge(c, html`<div class="form-field">${dentro3}</div>`);
    c = doMerge(c, repeatsRecurring(f) ? weekendField(f, null) : '');
  }
  c = doMerge(c, (!rec && !apo && !f.ajuste && !linkRef && !onCard && (!f.id || !f.pago)) ? codeField(f) : '');
  c = doMerge(c, html`<div class="form-field">${obsButton(f, 'lf-obs')}
    ${f.obsAberta ? html`<textarea class="inp remark-txt" data-lf="obs" rows="3" placeholder="Algo para lembrar" .value=${valorVivo(f.obs)}></textarea>` : ''}</div>`);
  c = doMerge(c, (!rec && !apo && !f.ajuste) ? entryOptions(f) : '');
  // um gasto fixo, como uma assinatura, também dá benefícios. O Identificar só no fixo da categoria Assinaturas; o Ver os benefícios, também noutro
  // fixo que já tem algum
  if (r && !rec && !r.aporte && iaOn()) {
    const assets = assetButton('fixo:' + r.id, isSubscription(f.categoria));
    c = doMerge(c, assets ? html`<div class="form-field">${assets}</div>` : '');
  }
  const lix = f.id ? trashFooter('lf-excluir') : '';
  let foot;
  // O novo e o duplicado com o Adicionar; O Adicionar e abrir outro só no novo (no duplicado, não)
  if (!f.id) foot = html`${f.duplicando ? '' : otherButton('lf-salvar', 'Adicionar e abrir outro')}<button class="btn pri" data-a="lf-salvar">${ic('plus')}Adicionar</button>`;
  else if (f.recorrencia) foot = html`${lix}<button class="btn" data-a="lf-salvar" data-v="este">${ic('calendar-days')}${(namesR || recurringNames(1))[1]}</button><button class="btn pri" data-a="lf-salvar" data-v="todos">${ic('calendar')}${(namesR || recurringNames(1))[2]}</button>`;
  else foot = html`${lix}<button class="btn" data-a="lf-duplicar">${ic('copy', 'ic-s')}Duplicar</button><button class="btn pri" data-a="lf-salvar">${ic('check')}Salvar</button>`;
  return { titulo: title, corpo: c, pe: foot };
}

// A parcela em centavos inteiros (64,35 × 100 dá 6434,999…, e 3x saía 21,44, 21,44 e 21,47); a sobra fica na última
export const installmentOf = (v, n) => Math.floor(Math.round((+v || 0) * 100) / n) / 100;
export function saveEntry(reach, isOther) {
  const f = LF, locked = lockedElectricity(f) || isHourLocked(f);
  f.erros = {};
  if (!(f.valor > 0) && !locked) f.erros.valor = 'Coloque o valor.';  // travado, o valor vem do consumo (zero no começo do mês)
  if (!f.id && f.repete === 'parcelado' && !(+f.vezes >= 2 && +f.vezes <= 600)) f.erros.vezes = 'De 2 a 600 vezes.';
  if (!f.id && f.repete === 'meses' && !eachForm(f)) f.erros.cada = true;
  if (!pData(f.data)) f.erros.valor = f.erros.valor || 'Data inválida.';
  const isApplying = f.tipo !== 'receita' && !!f.aporte && !!f.pago && !f.pagoOrig;
  f.erroInv = isApplying && contributionInvs().length && !contributionInvs().some(i => i.id === f.investimento) ? 'Escolha em qual investimento o aporte foi aplicado.' : '';
  if (f.erroInv) f.erros.investimento = f.erroInv;
  const withCode = f.tipo !== 'receita' && !f.aporte && !f.ajuste && !f.vinculo && !(f.cartao && accountOf(f.conta)?.cartao) && !!f.codigo;
  if (withCode && !f.pago && readCode(f.codigo).erro) f.erros.codigo = true;
  if (f.irOn && f.tipo !== 'receita' && !f.aporte && kindIR(f.categoria, f.catsNovas) && (f.irDoc || '').trim() && !readDoc(f.irDoc)) f.erros.irDoc = 'Esse número não confere. O CPF tem 11 números; o CNPJ, 14 letras e números.';
  splitErrors(f);
  refundErrors(f);
  const teste = !!f.gratisOn && canBeFree(f);
  if (teste && (f.gratisLink || '').trim() && !freeLink(f.gratisLink)) f.erros.gratisLink = 'Use o endereço da página, começando com https://';
  if (teste && !f.id && f.data < iso(today())) f.erros.data = 'Escolha um dia de hoje em diante.';
  const invAp = isApplying ? S.d.investimentos.find(i => i.id === f.investimento) : null;
  if (invAp && missingQuantity([[invAp, entersNow(f)]])) f.erros.quantidade = true;
  if (Object.keys(f.erros).length) { renderSheet(); return; }
  const rx = formSplit(f), touchesRx = splitOnMark() && !!(rx || f.id && splitOf(findEntry(f.id) || {}));
  const rb = formRefund(f), touchesRb = refundOn() && !!(rb || f.id && refundOf(findEntry(f.id) || {}));
  const rec = f.tipo === 'receita', goTo = formIncomeTax(f), touchesIncomeTax = !!(goTo || f.id && irOf(findEntry(f.id) || {}));
  const cats = [...S.d.categorias, ...f.catsNovas];
  const apo = !rec && !!f.aporte, onCard = !apo && !!f.cartao && !!accountOf(f.conta)?.cartao;
  const base = {
    tipo: f.tipo, descricao: f.descricao.trim() || (apo ? 'Aporte nos investimentos' : rec && onCard ? 'Estorno' : cats.find(c => c.id === f.categoria)?.nome || (rec ? 'Recebimento' : 'Despesa')),
    valor: round2(f.valor), categoria: f.ajuste ? '' : apo ? 'c-investimentos' : f.categoria, conta: f.conta || '',
    cartao: onCard, data: f.data, pago: !!f.pago, obs: (f.obs || '').trim(),
  };
  if (apo) base.aporte = true;
  if (withCode && !readCode(f.codigo).erro) base.codigo = f.codigo;
  const qty = invAp ? quantityOf(invAp, entersNow(f)) : undefined;
  if (apo && invAp) base.investimento = invAp.id;
  if (rec && f.repete !== 'parcelado') {
    const ld = clearDiscounts(f);
    if (ld.partes.length) { base.partes = ld.partes; base.valor = sumParts(ld.partes); }
    if (ld.descontos.length) base.descontos = ld.descontos;
  }
  if (!rec && !apo && f.vinculo && recById().get(f.vinculo)) {
    const rr = recById().get(f.vinculo);
    Object.assign(base, { vinculo: f.vinculo, conta: rr.conta || base.conta, cartao: false, pago: !!recMat().get(f.vinculo + '|' + ymFrom(f.data))?.pago });
  }
  const noDiscount = o => { if (!base.partes) delete o.partes; if (!base.descontos) delete o.descontos; if (!base.vinculo) delete o.vinculo; if (!base.codigo) delete o.codigo; return o; };
  let recFinal = null, ridRec = rec ? f.recorrencia : null;
  const newCats = f.catsNovas.filter(c => c.id === f.categoria);
  const newItem = !f.id, valueBefore = +S.d.lancamentos.find(x => x.id === f.id)?.valor || 0;
  persist(d => {
    let hop = 0;
    d.categorias.push(...newCats);
    if (apo && !d.categorias.some(c => c.id === 'c-investimentos')) d.categorias.push(clone(DEFAULT_CATEGORIES.find(c => c.id === 'c-investimentos')));
    const inv = invAp && d.investimentos.find(i => i.id === invAp.id);
    if (invAp) {
      if (!newItem) checkContribution(d, f);
      if (!inv) refuse(INV_GONE);
    }
    // o que entra no investimento agora: a parcela paga (a primeira) ou o valor todo
    const apply = x => { if (inv && x && x.pago) addContribution(d, x, 0, inv, qty); };
    if (newItem) {
      if (repeatsRecurring(f)) {
        const r = { id: 'r-' + uid(), tipo: base.tipo, descricao: base.descricao, valor: base.valor, categoria: base.categoria, conta: base.conta,
          cartao: base.cartao, obs: base.obs, dia: +f.data.slice(8, 10), inicio: ymFrom(f.data), fim: null };
        Object.assign(r, repetition(formMonths(f)));
        if (FDS.includes(f.fds)) r.fds = f.fds;
        if (base.partes) r.partes = clone(base.partes);
        if (base.descontos) r.descontos = clone(base.descontos);
        if (base.vinculo) r.vinculo = base.vinculo;
        if (apo) r.aporte = true;
        if (invAp || apo && f.anoInv) r.investimento = invAp ? invAp.id : f.anoInv;  // O Guardar todo mês das Contas do ano já diz onde
        if (goTo) r.ir = { quem: goTo.quem, doc: goTo.doc };
        if (rx) r.racha = Object.assign({}, rx, { desde: ymFrom(f.data) });
        if (rb) r.reembolso = clearRefund(Object.assign({}, rb, { desde: ymFrom(f.data) }), true);
        if (teste) r.gratis = { link: freeLink(f.gratisLink) };
        d.recorrencias.push(r);
        const mat = Object.assign({}, base, { recorrencia: r.id, competencia: ymFrom(f.data) });
        if (base.pago || base.codigo || goTo && goTo.volta) { d.lancamentos.push(recFinal = materialize(mat)); if (goTo) storeIR(d, recFinal, goTo, r); } else recFinal = mat;
        apply(recFinal);
        if (rec) ridRec = r.id;
      } else if (f.repete === 'parcelado') {
        const n = +f.vezes, each = installmentOf(base.valor, n), g = 'g-' + uid();
        for (let k = 0; k < n; k++) {
          d.lancamentos.push(Object.assign({}, base, { id: uid(), valor: k === n - 1 ? round2(base.valor - each * (n - 1)) : each,
            data: sumMonths(f.data, k), parcela: `${k + 1}/${n}`, grupo: g, pago: k === 0 ? base.pago : false }));
          if (k) delete d.lancamentos.at(-1).codigo;  // cada parcela tem o seu boleto
        }
        if (goTo) storeIR(d, d.lancamentos.at(-n), goTo);
        if (rx) for (let k = 0, v = Math.floor(round2(rx.valor || 0) * 100 / n) / 100; k < n; k++) {  // o valor é o da compra toda: um pedaço em cada parcela
          d.lancamentos.at(k - n).racha = Object.assign({}, rx, rx.valor ? { valor: k === n - 1 ? round2(rx.valor - v * (n - 1)) : v } : {});
        }
        if (rb) storeRefund(d, d.lancamentos.at(-n), rb);
        apply(d.lancamentos.at(-n));
      } else {
        d.lancamentos.push(Object.assign({ id: uid() }, base, goTo ? { ir: goTo } : {}, rx ? { racha: rx } : {}, rb ? { reembolso: rb } : {}));
        apply(d.lancamentos.at(-1));
        // recebimento de uma vez só (recibo lido): o plano de saúde e os outros descontos conferidos no líquido viram
        // despesas no mesmo dia e na mesma conta, para o caixa bater com o recibo
        if (rec) for (const n of (f.ligadosNovos || []).filter(x => x.sel && x.valor > 0)) {
          d.lancamentos.push({ id: uid(), tipo: 'despesa', descricao: n.descricao, valor: round2(n.valor), categoria: n.categoria || '', conta: base.conta || '', cartao: false,
            data: base.data, pago: !!base.pago, obs: '' });
        }
      }
      if (rec && ridRec && recFinal) { createEnabled(d, f, ridRec, recFinal); writeOffLinked(d, recFinal); }
      return;
    }
    if (f.recorrencia && reach === 'todos') {
      const r = d.recorrencias.find(x => x.id === f.recorrencia), before = r ? clone(r) : null, ymc = f.competencia || ymFrom(f.data);
      // um fixo do dia 31 aparece no dia 30 num mês de 30 dias (e o do sábado, na segunda), e o do dia 10 fica no 14 quando o banco disse que foi
      // pago nesse dia: se a pessoa não mudou a data, o dia do fixo continua o mesmo
      const isEqual = r && recurringDate(r, ymc) === f.data;
      const dateChanged = r && f.data !== (f.virtual ? recurringDate(r, ymc) : d.lancamentos.find(y => y.id === f.id)?.data);
      const day = isEqual || !dateChanged ? r?.dia : +f.data.slice(8, 10);
      if (dateChanged && recurringMonths(r) > 1) hop = ymDiff(ymc, ymFrom(f.data));
      if (r) noDiscount(Object.assign(r, { descricao: base.descricao, valor: locked ? r.valor : base.valor, categoria: base.categoria, conta: base.conta, cartao: base.cartao, obs: base.obs, dia: day },
        base.partes ? { partes: clone(base.partes) } : {}, base.descontos ? { descontos: clone(base.descontos) } : {}, base.vinculo ? { vinculo: base.vinculo } : {}));
      if (r && touchesIncomeTax) { if (goTo) r.ir = { quem: goTo.quem, doc: goTo.doc }; else delete r.ir; }
      if (r && touchesRx) { if (rx) { const { ok, ...x } = rx, src = r.racha?.desde; r.racha = Object.assign(x, { desde: src && src < ymc ? src : ymc }); } else delete r.racha; }
      if (r && touchesRb) { const src = r.reembolso?.desde; if (rb) r.reembolso = clearRefund(Object.assign({}, rb, { desde: src && src < ymc ? src : ymc }), true); else delete r.reembolso; }
      if (r) {
        if (FDS.includes(f.fds)) r.fds = f.fds; else delete r.fds;
        // Mudou o dia ou o fim de semana: este mês (se a data era a do fixo) e os já lançados e não pagos seguem
        if (hop) advanceRecurring(d, before, r, ymc, hop);
        else if (before.dia !== r.dia || (before.fds || '') !== (r.fds || '')) {
          if (isEqual) base.data = recurringDate(r, ymc);
          realignRecurring(d, before, r, ymc);
        }
      }
    }
    const mat = Object.assign({}, base, { recorrencia: f.recorrencia, competencia: hop ? addYm(f.competencia, hop) : f.competencia });
    const fixedIR = d.recorrencias.find(y => y.id === f.recorrencia);
    if (fixedIR && teste) fixedIR.gratis = { link: freeLink(f.gratisLink) }; else if (fixedIR) delete fixedIR.gratis;  // é do fixo, também no Salvar só este mês
    if (f.virtual) {
      if (reach === 'este' || base.pago || base.codigo || goTo && goTo.volta) { d.lancamentos.push(recFinal = materialize(mat)); if (touchesIncomeTax) storeIR(d, recFinal, goTo, fixedIR); if (touchesRx) storeExpenseSplit(d, recFinal, rx, fixedIR); if (touchesRb) storeRefund(d, recFinal, rb, fixedIR); } else recFinal = mat;
    } else {
      const x = d.lancamentos.find(y => y.id === f.id), had = x && apo ? appliedOf(x) : 0;
      if (x) noDiscount(Object.assign(x, base));
      if (x && touchesIncomeTax) storeIR(d, x, goTo, fixedIR);
      if (x && touchesRx) storeExpenseSplit(d, x, rx, fixedIR);
      if (x && touchesRb) storeRefund(d, x, rb, fixedIR);
      if (had && !x.pago) addContribution(d, x, had, d.investimentos.find(i => i.id === x.investimento));  // voltou para a aplicar
      if (x) matchPurchase(d, x);
      recFinal = x;
    }
    apply(recFinal);
    if (rec && ridRec && recFinal) { createEnabled(d, f, ridRec, recFinal); writeOffLinked(d, recFinal); }
  }, newItem ? (repeatsRecurring(f) ? (apo ? `Aporte cadastrado: ${everyTxt(formMonths(f))}, também na projeção` : teste ? `Teste grátis cadastrado: acaba em ${longDayText(f.data)}` : `Fixo cadastrado: aparece ${everyTxt(formMonths(f))}`) : f.repete === 'parcelado' ? `${f.vezes} parcelas lançadas` : 'Lançado') : 'Salvo').then(ok => {
    if (!ok) return;
    const moreNotices = !!f.bankNotice && noticeBecameEntry(f.bankNotice, f.descricao.trim(), onCard);
    if (isOther) {
      setLF(Object.assign({}, LF, { id: null, bankNotice: '', valor: 0, descricao: '', obs: '', obsAberta: false, codigo: '', codAberto: undefined, gratisOn: false, gratisLink: '', irOn: false, irQuem: '', irDoc: '', irVolta: 0, irOutra: false, rxOn: false, rxCom: '', rxPagou: '', rxQuanto: '', rxValor: 0, rxOk: '', rxComOutra: false, rxPagouOutra: false, rbOn: false, rbA: '', rbNome: '', rbNomeOutra: false, rbQuanto: '', rbEspera: 0, rbPrazo: '', rbPedido: '', rbFim: null, dataMexida: false, repete: 'nao', erros: {}, pagoMexido: false, catsNovas: [], partes: [], descontos: [], descAberto: false, recibo: null, ligadosNovos: [], recorrencia: null, virtual: false }));
      afterTheOther('#lf-desc');
      if (f.bankNotice) restartChanges();
    } else {
      closeSheet(false, moreNotices);
      if (!newItem) askAdjustInvestment(f.id, valueBefore);
    }
  });
}

export function deleteEntry() {
  const f = LF;
  const removeReal = (d, id) => { d.lancamentos = d.lancamentos.filter(x => x.id !== id); };
  // apaga estes; o aporte que já somou num investimento pergunta antes se o valor sai de lá
  const remove = (which, mut, ok) => { const go = takeOut => persist(d => { mut(d); takeOut(d); }, ok, true); if (!askTakeFromInvestment(S.d.lancamentos.filter(which), go)) go(() => {}); };
  if (f.recorrencia) {
    // apagar um fixo: só esta vez, parar daqui para frente (fica o que já foi) ou apagar o fixo inteiro com o que ele lançou
    const ym = f.competencia, rid = f.recorrencia;
    const step = recurringMonths(S.d.recorrencias.find(x => x.id === rid) || {}), yearly = step === 12;
    const postedItems = S.d.lancamentos.filter(x => x.recorrencia === rid && !x.pulado).length;
    const month = step > 1 ? monthName(ym) : LONG_MONTHS[+ym.slice(5) - 1];
    choose({
      titulo: 'Apagar fixo', texto: html`<b>${f.descricao}</b> é ${f.tipo === 'receita' ? 'um recebimento' : 'um gasto'} fixo, ${everyTxt(step)}. O que você quer apagar?`,
      opcoes: [
        { rotulo: yearly ? `Só o de ${ym.slice(0, 4)}` : `Só o de ${month}`, acao: () => remove(x => x.id === f.id, d => {
          if (f.virtual) d.lancamentos.push(materialize(Object.assign({}, f, { recorrencia: rid, competencia: ym }), { pulado: true }));
          else { const x = d.lancamentos.find(y => y.id === f.id); if (x) { x.pulado = true; delete x.aplicado; delete x.aplicado_qtd; } }
        }, yearly ? 'Apagado deste ano' : 'Apagado deste mês') },
        { rotulo: `Parar a partir de ${month}`, acao: () => persist(d => {
          const r = d.recorrencias.find(x => x.id === rid);
          if (r) { if (ym <= r.inicio) d.recorrencias = d.recorrencias.filter(x => x.id !== r.id); else r.fim = addYm(ym, -1); }
          d.lancamentos = d.lancamentos.filter(x => !(x.recorrencia === rid && x.competencia >= ym && !x.pago));
        }, 'Fixo encerrado: o que já foi lançado continua', true) },
        { rotulo: postedItems ? `Apagar o fixo e o que ele já lançou (${postedItems})` : 'Apagar o fixo', perigo: true, acao: () => remove(x => x.recorrencia === rid && !x.pulado, d => {
          d.recorrencias = d.recorrencias.filter(x => x.id !== rid);
          d.lancamentos = d.lancamentos.filter(x => x.recorrencia !== rid);
          // despesas descontadas deste recebimento ficam por conta própria
          for (const x of [...d.recorrencias, ...d.lancamentos]) if (x.vinculo === rid) delete x.vinculo;
        }, 'Fixo apagado') },
      ],
    });
  } else if (f.grupo || purchaseParts(S.d, f).length > 1) {
    const parts = purchaseParts(S.d, f).length > 1, everyOne = parts ? S.d.lancamentos.filter(x => x.compra === f.compra) : [];
    const whole = parts ? [{ rotulo: `A compra inteira, ${brl(sumValue(everyOne))}`, perigo: true, acao: () => persist(d => { d.lancamentos = d.lancamentos.filter(x => x.compra !== f.compra); }, 'Compra apagada', true) }] : [];
    if (!f.grupo) choose({
      titulo: 'Apagar lançamento', texto: html`<b>${f.descricao}</b>, ${partText(f)}.`,
      opcoes: [{ rotulo: `Só ${asText(catOf(f.categoria)?.nome || 'esta parte')}, ${brl(f.valor)}`, acao: () => persist(d => removeReal(d, f.id), 'Lançamento apagado', true) }, ...whole],
    });
    else choose({
      titulo: 'Apagar parcela', texto: html`<b>${f.descricao}</b>, parcela ${f.parcela || ''}.`,
      opcoes: [
        { rotulo: 'Só esta parcela', acao: () => remove(x => x.id === f.id, d => removeReal(d, f.id), 'Parcela apagada') },
        { rotulo: 'Esta e as próximas', perigo: true, acao: () => remove(x => x.grupo === f.grupo && x.data >= f.data, d => { d.lancamentos = d.lancamentos.filter(x => !(x.grupo === f.grupo && x.data >= f.data)); }, 'Parcelas apagadas') },
        ...whole,
      ],
    });
  } else if (!askTakeFromInvestment(S.d.lancamentos.filter(x => x.id === f.id), takeOut => persist(d => { removeReal(d, f.id); takeOut(d); }, 'Lançamento apagado', true))) {
    confirm({ titulo: 'Apagar lançamento?', texto: html`<b>${f.descricao}</b>, ${brl(f.valor)}. Uma cópia fica em Versões anteriores.`, botao: 'Apagar', perigo: true,
      acao: () => persist(d => removeReal(d, f.id), 'Lançamento apagado', true) });
  }
}
