/* As janelas de um investimento: cadastrar, aplicar mais, transferir e os índices. */
import { dateField, ic } from "../components/date-field.js";
import { obsButton, photosFormHTML, rendText } from "../components/photos.js";
import { tagColors, fieldLabel } from "../components/search.js";
import { TOP_SHEET, openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { $, IDX, PAPER_KINDS, KINDS, KIND_IC, assetCats, colorInPalette, assetCatName, assetRate } from "../core/constants.js";
import { INV_GONE, persist, refuse } from "../core/save.js";
import { S } from "../core/state.js";
import { DEFAULT_CATEGORIES, LONG_MONTHS, addYm, accountOf, accounts, isContribution, entriesBetween, materialize, accountName, ymFrom, ymToday } from "../helpers/cash-math.js";
import { NF2, brl, clone, colorOk, daysBetween, fData, today, iso, pData, parseNum, pct, uid } from "../helpers/format.js";
import { MAX_RATE, appliedOn, dateDecides, ownRate, rulesText, taxBands, taxLabel } from "../helpers/investment-tax.js";
import { bankOf, fix, idxOf, partsToday, peopleList, yieldsMonth, savingsMonth, annualRate, rateParts, kindOf, todayValue } from "../helpers/investments-math.js";
import { bankNames } from "../helpers/known-banks.js";
import { attrs, classes, draw, asText, html, doMerge, nothing, chunks, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { investAccount, bankOptions } from "./bank-form.js";
import { ADDED, otherButton, afterTheOther, trashFooter } from "./benefit-form.js";
import { round2, tilesAI, lastAccount } from "./entry-form-parts.js";
import { fundField, fundToSave, fundosAcao, quotaToast } from "./fund-quotas.js";
import { missingQuantity, moveQuantity, quantityField, quantityOf, startQuantities } from "./investment-quantity.js";
import { checkContribution } from "./pay.js";

/* --------- investimento */
export let F = null;
export function setF(v) { return (F = v); }
function newForm(base) {
  const t = kindOf(base?.tipo || 'cdb');
  return Object.assign({
    id: null, nome: '', banco: S.d.bancos[0]?.id || '', tipo: t.id, valor: 0, data_valor: iso(today()),
    indexador: t.p.indexador, taxa: t.p.taxa, liquidez: t.p.liquidez, vencimento: '', titular: 'meu', terceiro: '', obs: '',
    obsAberta: false, idxEditado: false, dataEditada: false, bancosNovos: [], novoBanco: null, erros: {}, original: null, fotos: [], categoria_bem: 'outros',
  }, base || {});
}

export function openInvestment(id, preset) {
  const inv = id && S.d.investimentos.find(i => i.id === id);
  if (inv) {
    F = newForm(Object.assign(clone(inv), { original: inv, obsAberta: !!inv.obs, idxEditado: true, dataEditada: true, bancosNovos: [], erros: {}, vencimento: inv.vencimento || '' }));
    if (inv.partes && inv.partes.length) Object.assign(F, { dividir: true, partes: Object.fromEntries(inv.partes.map(p => [p.categoria, +p.valor || 0])) });
  } else {
    F = newForm(preset);
  }
  openSheet(buildInvForm);
}

// Aplicar num investimento já cadastrado: soma ao valor de hoje e, se quiser, lança no caixa como aporte
// (dando baixa no aporte do mês, quando houver um a aplicar, ou como um aporte à parte).
export let AP = null;
function pendingContributions() {
  const h = iso(today());
  // o aporte deste mês (ou o do mês passado, se ficou para trás) ainda a aplicar; o do mês que vem não
  return entriesBetween(addYm(ymToday(), -1), ymToday()).filter(l => isContribution(l) && !l.pago && (l.competencia || ymFrom(l.data)) <= ymToday())
    .sort((a, b) => Math.abs(daysBetween(pData(a.data), pData(h))) - Math.abs(daysBetween(pData(b.data), pData(h))));
}
export function openInvest(invId) {
  const inv = S.d.investimentos.find(i => i.id === invId);
  if (!inv) return;
  const pend = inv.titular === 'terceiros' ? [] : pendingContributions();
  const account = (accounts().find(c => c.id === lastAccount('despesa').conta && !c.cartao) || accounts().find(c => !c.cartao) || accounts()[0])?.id || '';
  AP = { inv: invId, modo: 'aplicou', valor: 0, total: 0, data: iso(today()), destino: pend[0] ? pend[0].id : inv.titular === 'terceiros' ? 'nenhum' : 'novo', conta: account, erro: '' };
  startQuantities();
  openSheet(buildInvest, null, !!TOP_SHEET); // aberto do investimento: Cancelar, X e Voltar voltam para ele
  requestAnimationFrame(() => { const v = $('#apply-v'); if (v) v.focus(); });
}
export const applyLabel = () => html`${ic('check')}Aplicar${AP.valor ? ' ' + brl(AP.valor, 0) : ''}`;
function buildInvest() {
  const a = AP, inv = S.d.investimentos.find(i => i.id === a.inv);
  if (!inv) return { titulo: 'Aplicar', corpo: '' };
  const pend = inv.titular === 'terceiros' ? [] : pendingContributions();
  const current = todayValue(inv);
  const chip = (v, txt) => html`<button class="chip${a.destino === v ? ' on' : ''}" data-a="ap-destino" data-v="${v}">${ic(v === 'novo' ? 'plus' : 'wallet', 'ic-s')}${txt}</button>`;
  const pl = pend.find(l => l.id === a.destino);
  return {
    titulo: `Aplicar em ${asText(inv.nome)}`,
    // às vezes só se sabe o total novo (o app do banco mostra o saldo): o aporte é a diferença para o valor de hoje
    corpo: html`<div class="form-field"><div class="lbl">Valor</div><div class="seg apply-mode" style="margin:0"><button class="${a.modo !== 'total' ? 'on' : ''}" data-a="ap-modo" data-v="aplicou">${ic('wallet')}Quanto apliquei</button>
        <button class="${a.modo === 'total' ? 'on' : ''}" data-a="ap-modo" data-v="total">${ic('chart')}Quanto tem agora</button></div></div>
      <div class="form-field"><label for="apply-v">${a.modo === 'total' ? 'Quanto tem agora, no total' : 'Quanto você aplicou'}</label><div class="prefix large" ${classes({ error: a.erro })}><span>R$</span><input id="apply-v" data-ap="${a.modo === 'total' ? 'total' : 'valor'}" aria-required="true" inputmode="numeric" .value=${valorVivo(a.modo === 'total' ? (a.total ? NF2.format(a.total) : '') : (a.valor ? NF2.format(a.valor) : ''))} placeholder="0,00"></div>
        ${a.erro ? html`<div class="msg-error">${a.erro}</div>` : ''}
        <div class="help-text" id="apply-help" ${renderInto(applyHelp(current))}></div></div>
      ${quantityField(inv, a.valor)}
      ${dateField('ap-data', 'Data', a.data, { 'data-ap': 'data' }, { tipo: 'passado', max: iso(today()), ajuda: otherTax(inv, a.data) })}
      <div class="form-field"><div class="lbl">No caixa</div><div class="chips" style="margin:0">
        ${pend.map(l => chip(l.id, `Baixa no ${asText(l.descricao.toLowerCase().startsWith('aporte') ? 'aporte' : l.descricao)} de ${LONG_MONTHS[+String(l.competencia || l.data).slice(5, 7) - 1]} (${brl(+l.valor || 0, 0)})`))}
        ${chip('novo', pend.length ? 'Lançar à parte' : 'Lançar como aporte')}${chip('nenhum', 'Não lançar')}</div>
        ${pl ? html`<div class="help-text">Sai de ${accountName(accountOf(pl.conta)) || 'sem conta'}.</div>` : inv.titular === 'terceiros' && a.destino === 'nenhum' ? html`<div class="help-text">Dinheiro de terceiros não mexe no caixa.</div>` : ''}
        </div>${a.destino === 'novo' ? html`<div class="form-field apply-account-field"><div class="lbl">De qual conta</div><div class="chips" style="margin:0">${accounts().map(k => html`<button class="chip${a.conta === k.id ? ' on' : ''}" data-a="ap-conta" data-v="${k.id}" style="--c:${colorOk(k.cor) || '#B5B9C2'}"><span class="boleto"></span>${accountName(k)}</button>`)}</div></div>` : ''}`,
    pe: html`<button class="btn pri" data-a="ap-ok" ${renderInto(applyLabel())}></button>`,
  };
}
// O que entra numa data com outra regra (a LCI de antes de 2027) não paga o mesmo imposto do que já estava
function otherTax(inv, day) {
  const now = taxLabel(taxBands({ tipo: inv.tipo, aplicado_em: day }));
  return ownRate(inv) == null && dateDecides(inv.tipo) && now !== taxLabel(taxBands(inv)) ? `Nesta data, o imposto é outro: ${now.toLowerCase()}. Cadastre como outro investimento, para a conta sair certa.` : '';
}
export function applyHelp(current) {
  if (AP.modo === 'total') {
    if (!(AP.total > 0)) return `Hoje: ${brl(current)}. O aporte é a diferença.`;
    return AP.total > current + 0.005 ? html`Aporte de <b>${brl(AP.total - current)}</b>: de ${brl(current)} para ${brl(AP.total)}.`
      : `É menos que os ${brl(current)} de hoje. Para corrigir o valor, edite o investimento.`;
  }
  return AP.valor > 0 ? html`${brl(current)} → <b>${brl(current + AP.valor)}</b>.` : `Hoje: ${brl(current)}.`;
}
export function confirmInvest() {
  const a = AP, inv0 = S.d.investimentos.find(i => i.id === a.inv);
  if (!inv0) { AP = null; closeSheet(); toast(INV_GONE); return; }
  if (a.modo === 'total' && a.total > 0 && !(a.valor > 0)) { a.erro = `O total precisa ser maior que os ${brl(todayValue(inv0))} de hoje.`; renderSheet(); return; }
  if (!(a.valor > 0)) { a.erro = a.modo === 'total' ? 'Coloque o total.' : 'Coloque o valor.'; renderSheet(); return; }
  if (missingQuantity([[inv0, a.valor]])) { renderSheet(); return; }
  const pl = pendingContributions().find(l => l.id === a.destino), qty = quantityOf(inv0, a.valor);
  const hj = iso(today());
  let gasStation = a.valor;
  persist(d => {
    const inv = d.investimentos.find(i => i.id === a.inv);
    if (!inv) refuse(INV_GONE, true);
    if (pl) checkContribution(d, pl);
    const before = todayValue(inv, today(), d);
    gasStation = round2(a.modo === 'total' ? a.total - before : a.valor);  // o total de agora: o aporte é a diferença para o que o outro deixou
    if (!(gasStation > 0.005)) refuse();
    setValue(inv, a.modo === 'total' ? round2(a.total) : round2(before + a.valor), hj);
    const moved = moveQuantity(inv, gasStation, qty), units = moved ? { aplicado_qtd: moved } : {};
    if (pl) {
      const done = { valor: gasStation, pago: true, investimento: inv.id, aplicado: gasStation, ...units };  // O aplicado, para o Desfazer saber quanto tirar
      if (pl.virtual) d.lancamentos.push(materialize(pl, done));
      else { const x = d.lancamentos.find(y => y.id === pl.id); if (x) Object.assign(x, done); }
      const r = pl.recorrencia && d.recorrencias.find(x => x.id === pl.recorrencia);
      if (r && !r.investimento) r.investimento = inv.id;
    } else if (a.destino === 'novo') {
      if (!d.categorias.some(c => c.id === 'c-investimentos')) d.categorias.push(clone(DEFAULT_CATEGORIES.find(c => c.id === 'c-investimentos')));
      d.lancamentos.push({ id: uid(), tipo: 'despesa', aporte: true, descricao: `Aporte: ${inv.nome}`, valor: gasStation, categoria: 'c-investimentos',
        conta: a.conta || '', cartao: false, data: a.data || hj, pago: (a.data || hj) <= hj, obs: '', investimento: inv.id, aplicado: gasStation, ...units });
    }
  }, () => `Aplicado ${brl(gasStation, 0)} em ${inv0.nome}`).then(ok => { if (ok) { AP = null; closeSheet(); } });
}

// O novo valor de hoje de um investimento. Num bem separado por categoria, o valor de hoje é a soma das partes: elas
// mudam na mesma proporção (senão Aplicar e Transferir não mudariam nada nele, ou o dinheiro sumiria).
export function setValue(inv, newItem, data) {
  newItem = round2(newItem);
  const ps = inv.tipo === 'bens' && Array.isArray(inv.partes) && inv.partes.length ? partsToday(inv) : null;
  if (ps) {
    const tot = ps.reduce((a, p) => a + p.v, 0);
    let rest = newItem;
    inv.partes = inv.partes.map((p, k) => {
      const v = k === ps.length - 1 ? rest : tot > 0 ? round2(ps[k].v * newItem / tot) : 0;
      rest = round2(rest - v);
      return Object.assign({}, p, { valor: v });
    });
  }
  if (!inv.criado_em && !inv.aplicado_em) inv.aplicado_em = appliedOn(inv);  // Sem o dia do cadastro, o do valor é o que diz de quando é a aplicação
  Object.assign(inv, { valor: newItem, data_valor: data || iso(today()), atualizado_em: new Date().toISOString() });
}
// Transferir de um investimento para outro: sai do valor de hoje de um e soma no do outro. O caixa não muda.
export let TR = null;
export function openTransfer(invId) {
  const inv = S.d.investimentos.find(i => i.id === invId);
  if (!inv) return;
  TR = { de: invId, para: '', valor: 0, apagar: false, erro: '' };
  startQuantities();
  openSheet(buildTransfer, () => { TR = null; }, !!TOP_SHEET);
  requestAnimationFrame(() => { const v = $('#transfer-v'); if (v) v.focus(); });
}
export function transferHelp() {
  const src = S.d.investimentos.find(i => i.id === TR.de), to = S.d.investimentos.find(i => i.id === TR.para);
  if (!src) return '';
  const a = todayValue(src);
  if (!(TR.valor > 0)) return `Hoje: ${brl(a)}.`;
  return html`${src.nome} fica com <b>${brl(Math.max(0, a - TR.valor))}</b>${to ? html` e ${to.nome} passa de ${brl(todayValue(to))} para <b>${brl(todayValue(to) + TR.valor)}</b>` : ''}.`;
}
export const transferLabel = () => html`${ic('swap')}Transferir${TR.valor ? ' ' + brl(TR.valor, 0) : ''}`;
function buildTransfer() {
  const t = TR, src = S.d.investimentos.find(i => i.id === t.de);
  if (!src) return { titulo: 'Transferir', corpo: '' };
  const current = round2(todayValue(src)), everything = t.valor > 0 && Math.abs(t.valor - current) < 0.005;
  // os do mesmo dono primeiro
  const otherItems = S.d.investimentos.filter(i => i.id !== src.id)
    .sort((a, b) => ((a.titular === 'terceiros') !== (src.titular === 'terceiros')) - ((b.titular === 'terceiros') !== (src.titular === 'terceiros')) || a.nome.localeCompare(b.nome, 'pt-BR'));
  const to = otherItems.find(i => i.id === t.para);
  const owner = i => i.titular === 'terceiros' ? (i.terceiro || 'terceiros') : '';
  return {
    titulo: `Transferir de ${asText(src.nome)}`,
    corpo: html`<div class="form-field"><label for="transfer-v">Quanto</label><div class="prefix large" ${classes({ error: t.erro === 'valor' })}><span>R$</span><input id="transfer-v" data-tr="valor" aria-required="true" inputmode="numeric" .value=${valorVivo(t.valor ? NF2.format(t.valor) : '')} placeholder="0,00"></div>
        ${t.erro === 'valor' ? html`<div class="msg-error">${t.valor > current ? `Passa do valor de hoje (${brl(current)}).` : 'Coloque o valor.'}</div>` : ''}
        <div class="chips under"><button class="chip${everything ? ' on' : ''}" data-a="tr-tudo">${ic('layers', 'ic-s')}Tudo (${brl(current, 0)})</button></div>
        <div class="help-text" id="transfer-help" ${renderInto(transferHelp())}></div></div>
      <div class="form-field"><div class="lbl">Para qual investimento</div>
        <div class="chips transfer-to" ${classes({ error: t.erro === 'para' })} style="margin:0">${otherItems.map(i => { const b = bankOf(i.banco);
          return html`<button class="chip${t.para === i.id ? ' on' : ''}" data-a="tr-para" data-v="${i.id}" style="--c:${colorOk(b?.cor) || '#B5B9C2'}"><span class="boleto"></span><span>${i.nome}${owner(i) ? html` <small>· ${owner(i)}</small>` : ''}</span></button>`; })}</div>
        ${t.erro === 'para' ? html`<div class="msg-error">Escolha para onde vai o dinheiro.</div>` : ''}
        ${to && (to.titular === 'terceiros') !== (src.titular === 'terceiros') ? html`<div class="help-text">${src.titular === 'terceiros' ? 'Sai de um dinheiro de terceiros e entra num seu.' : 'Sai de um dinheiro seu e entra num de terceiros.'} </div>` : ''}</div>
      ${everything ? '' : quantityField(src, -t.valor, true)}${quantityField(to, t.valor, true)}
      ${everything ? html`<div class="form-field"><div class="lbl">${src.nome} fica zerado</div><div class="chips c2" style="margin:0">
        <button class="chip${!t.apagar ? ' on' : ''}" data-a="tr-apagar" data-v="">${ic('wallet', 'ic-s')}Manter na carteira</button>
        <button class="chip${t.apagar ? ' on' : ''}" data-a="tr-apagar" data-v="1">${ic('archive', 'ic-s')}Tirar da carteira</button></div>
        ${t.apagar ? html`<div class="help-text">Uma cópia fica em Mais › Configurações › Dados › Versões anteriores.</div>` : ''}</div>` : ''}
      <p class="note-text sticky">Não mexe no caixa.</p>`,
    pe: html`<button class="btn pri" data-a="tr-ok" ${renderInto(transferLabel())}></button>`,
  };
}
export function confirmTransfer() {
  const t = TR, src0 = S.d.investimentos.find(i => i.id === t.de), to0 = S.d.investimentos.find(i => i.id === t.para);
  if (!src0) { closeSheet(); toast(INV_GONE); return; }
  const current = round2(todayValue(src0));
  if (!(t.valor > 0) || t.valor > current + 0.005) { t.erro = 'valor'; renderSheet(); return; }
  if (!to0) { t.erro = 'para'; renderSheet(); return; }
  const everything = Math.abs(t.valor - current) < 0.005, delete_ = everything && t.apagar;
  if (missingQuantity([...(everything ? [] : [[src0, -t.valor]]), [to0, t.valor]])) { renderSheet(); return; }
  const left = everything ? undefined : quantityOf(src0, -t.valor), entered = quantityOf(to0, t.valor);
  const hj = iso(today());
  persist(d => {
    const src = d.investimentos.find(i => i.id === t.de), to = d.investimentos.find(i => i.id === t.para);
    if (!src) refuse(INV_GONE, true);
    const has = round2(todayValue(src, today(), d));
    if (!to || t.valor > has + 0.005) refuse();  // o outro já passou o dinheiro, ou apagou o destino
    const remains = Math.max(0, round2(has - t.valor));
    setValue(to, round2(todayValue(to, today(), d) + t.valor), hj);
    moveQuantity(to, t.valor, entered);
    if (delete_ && remains < 0.005) d.investimentos = d.investimentos.filter(i => i.id !== src.id);
    else { setValue(src, remains, hj); moveQuantity(src, -t.valor, remains < 0.005 ? 0 : left); }
  }, `Transferido ${brl(t.valor, 0)} de ${src0.nome} para ${to0.nome}`).then(ok => { if (ok) { TR = null; F = null; closeSheet(); } });
}

// Bens: uma categoria para o total, ou (se quiser) o valor separado pelas categorias do InventarIA, cada uma com a sua perda por ano
export const varYear = v => v > 0.5 ? `perdem ≈ ${brl(v, 0)}/ano` : v < -0.5 ? `valorizam ≈ ${brl(-v, 0)}/ano` : 'mantêm o valor';
const lossLabel = t => t > 0 ? `Perde ${pct(t)}% por ano` : t < 0 ? `Valoriza ${pct(-t)}% por ano` : 'Mantém o valor';
export const partsTotal = total => html`Total: <b>${brl(total)}</b>. As taxas ficam em Configurações › Opções.`;
function assetFields(f) {
  if (f.dividir) {
    const total = Object.values(f.partes || {}).reduce((a, v) => a + (+v || 0), 0);
    return html`<div class="form-field"><div class="lbl">Valor por categoria</div><div class="assets-parts">${assetCats().map(([k, n]) =>
      html`<label class="assets-tx"><span>${n}<small>${lossLabel(assetRate(k))}</small></span><span class="prefix mini is-wide"><span>R$</span><input data-fparte="${k}" inputmode="numeric" .value=${valorVivo(f.partes && f.partes[k] ? NF2.format(f.partes[k]) : '')} placeholder="0,00" aria-label="Valor em ${n}"></span></label>`)}</div>
      <div class="help-text" id="parts-sum" ${renderInto(partsTotal(total))}></div>
      <button type="button" class="link" data-a="f-dividir" data-v="">${ic('tag', 'ic-s')}Usar uma categoria só</button></div>`;
  }
  const cs = assetCats(), extra = f.categoria_bem && !cs.some(c => c[0] === f.categoria_bem) ? [[f.categoria_bem, assetCatName(f.categoria_bem)]] : [];
  return html`<div class="form-field"><div class="lbl">Categoria</div><div class="chips" style="margin:0">${[...cs, ...extra].map(([k, n]) =>
      html`<button class="chip${(f.categoria_bem || 'outros') === k ? ' on' : ''}" data-a="f-set" data-k="categoria_bem" data-v="${k}">${ic('car', 'ic-s')}${n}</button>`)}</div>
      <div class="help-text">${lossLabel(assetRate(f.categoria_bem || 'outros'))}. As taxas ficam em Configurações › Opções.</div>
      <button type="button" class="link" data-a="f-dividir" data-v="1">${ic('tag', 'ic-s')}Separar o valor por categoria</button></div>`;
}

// Um papel da bolsa (ação, fundo imobiliário, ETF, BDR): com o código e a quantidade, o valor é a quantidade vezes a cotação do dia, que o servidor
// busca na brapi (a chave fica em Configurações › Integrações › Cotações da B3)
const cleanTicker = v => { let t = String(v || '').toUpperCase().replace(/[^A-Z0-9]/g, ''); if (/^[A-Z]{4}[0-9]{1,2}F$/.test(t)) t = t.slice(0, -1); return /^(?=.*[A-Z])[A-Z0-9]{4,8}$/.test(t) ? t : ''; };
const qtyPaper = v => { const n = typeof v === 'string' ? parseNum(v) : +v; return n > 0 && n < 1e9 ? Math.round(n * 1e6) / 1e6 : 0; };
export function paperHint(f) {
  const c = f.original && f.original.cotacao, t = cleanTicker(f.ticker);
  const hint = t && qtyPaper(f.qtd) ? (c && c.preco && cleanTicker(f.original.ticker) === t
    ? `${asText(t)} a ${brl(c.preco)}: o valor acompanha a cotação.` : 'O valor acompanha a cotação, com a chave posta em Configurações › Integrações › Cotações da B3.')
    : 'Com o código e a quantidade, o valor se atualiza sozinho pela cotação.';
  // O 11 no fim é dos fundos imobiliários, mas também de alguns ETFs e units: só a pessoa sabe
  return f.tipo === 'acoes' && /11$/.test(t) ? html`${hint}<br>É um fundo imobiliário? O imposto é outro. <button type="button" class="link" data-a="f-tipo" data-v="fii">${ic(KIND_IC.fii, 'ic-s')}Mudar o tipo</button>` : hint;
}
function paperFields(f, error) {
  return html`<div class="form-field paper" id="f-paper"><div class="paper-2">
      <div>${fieldLabel('trend', 'Código na bolsa', 'f-ticker')}<input id="f-ticker" class="inp" data-f="ticker" .value=${valorVivo(f.ticker || '')} placeholder="Ex.: PETR4" autocomplete="off" autocapitalize="characters" maxlength="8"></div>
      <div>${fieldLabel('layers', 'Quantidade', 'f-quantity')}<input id="f-quantity" class="inp" data-f="qtd" inputmode="decimal" .value=${valorVivo(f.qtd ? String(f.qtd).replace('.', ',') : '')} placeholder="0" autocomplete="off"></div></div>
    ${error || ''}<div class="help-text" id="adjust-paper" ${renderInto(paperHint(f))}></div></div>`;
}
// O imposto: a data da aplicação, só no tipo em que ela muda a alíquota, e outra alíquota, para quem não segue a da tabela
const appliedDay = f => f.aplicado_em || [appliedOn(f), f.original && appliedOn(f.original)].filter(Boolean).sort()[0];
const taxed = f => ({ tipo: f.tipo, aplicado_em: appliedDay(f), aliquota: f.aliquota });
const taxChosen = f => html`· ${taxLabel(taxBands(taxed(f)))}`;
function taxFields(f, error) {
  const byTable = taxBands({ ...taxed(f), aliquota: null });
  return html`${dateDecides(f.tipo) ? dateField('f-aplicado', 'Aplicado em', appliedDay(f), { 'data-f': 'aplicado_em' }, { tipo: 'passado', max: iso(today()), ajuda: rulesText(f.tipo) }) : ''}
    <div class="form-field fold-c" data-fold="inv-imposto" data-fechado><div class="lbl">Imposto de renda<span class="fl-val" id="adjust-tax" ${renderInto(taxChosen(f))}></span></div>
      <div class="prefix" ${classes({ error: !!error })}><input id="f-tax-rate" data-f="aliquota" inputmode="decimal" aria-label="Alíquota do imposto de renda" .value=${valorVivo(typeof f.aliquota === 'number' ? String(f.aliquota).replace('.', ',') : '')} placeholder="${byTable && byTable.length === 1 ? pct(byTable[0][1]) : ''}" autocomplete="off"><span>%</span></div>
      ${error ? html`<div class="msg-error">${error}</div>` : ''}<div class="help-text">${byTable ? `Sem um número aqui, vale a alíquota da tabela: ${taxLabel(byTable).toLowerCase()}.` : 'A alíquota depende do seu plano. Sem um número aqui, o imposto não entra na conta.'}</div></div>`;
}
export function buildInvForm() {
  const f = F;
  const ix = idxOf(f.indexador);
  const banks = [...S.d.bancos, ...f.bancosNovos];
  const ps = peopleList();
  const err = k => classes({ error: f.erros[k] });
  const msg = k => f.erros[k] ? html`<div class="msg-error">${f.erros[k]}</div>` : '';
  const title = f.id ? 'Editar investimento' : f.duplicando ? 'Duplicar investimento' : 'Novo investimento';
  const apply = f.id ? html`<div class="invest-apply"><div class="invest-actions"><button class="btn out" data-a="inv-aplicar" data-v="${f.id}">${ic('plus', 'ic-s')}Aplicar mais</button>
    ${S.d.investimentos.length > 1 ? html`<button class="btn out" data-a="inv-transferir" data-v="${f.id}">${ic('swap', 'ic-s')}Transferir</button>` : ''}</div>
</div>` : '';
  // dinheiro em espécie e bens: sem banco, sem rendimento, sem vencimento (bens perdem a taxa da categoria)
  const species = f.tipo === 'dinheiro' || f.tipo === 'bens', hidden = species ? { hidden: true } : null;
  // O nome primeiro, como nas outras janelas (também antes do Trazer, do Aplicar mais e do Transferir)
  let c = doMerge(html`<div class="form-field"><label for="f-nome">Nome</label><textarea id="f-nome" rows="1" class="inp grow" data-f="nome" placeholder="${f.tipo === 'bens' ? 'Ex.: Carro da Carla' : species ? 'Ex.: Dinheiro em casa' : 'Ex.: CDB 2028'}" autocomplete="off" .value=${valorVivo(f.nome)}></textarea></div>
    ${apply}${!f.id && !f.duplicando && !f.daIA ? tilesAI('invest') : ''}
    `);
  let inside = doMerge(html`<div class="lbl">De quem</div>
    <div class="seg owner-seg">
      <button class="${f.titular !== 'terceiros' ? 'on' : ''}" data-a="f-set" data-k="titular" data-v="meu">${ic('user', 'ic-s')}Meu</button>
      <button class="${f.titular === 'terceiros' ? 'on third' : ''}" data-a="f-set" data-k="titular" data-v="terceiros">${ic('users', 'ic-s')}De terceiros</button></div>`);
  if (f.titular === 'terceiros') {
    inside = doMerge(inside, html`<input class="inp" ${err('terceiro')} data-f="terceiro" aria-required="true" .value=${valorVivo(f.terceiro)} placeholder="De quem? Ex.: Carla, Pedro, condomínio" autocomplete="off">${msg('terceiro')}`);
    inside = doMerge(inside, ps.length ? html`<div class="chips under">${ps.map(p => html`<button class="chip${f.terceiro === p ? ' on' : ''}" data-a="f-set" data-k="terceiro" data-v="${p}">${ic('user', 'ic-s')}${p}</button>`)}</div>` : '');
  }
  c = doMerge(c, html`<div class="form-field">${inside}</div>
    `);
  let dentro2 = doMerge(html`<div class="lbl">Banco${(() => { const current = f.banco ? investAccount(f, banks) : null, o = bankOptions(banks).find(o => f.banco === o.banco && (!o.conta || o.conta === current)); return o ? html`<span class="fl-val">· ${o.nome}</span>` : ''; })()}</div><div class="chips" style="margin:0">
      ${(() => { const current = f.banco ? investAccount(f, banks) : null; return chunks(bankOptions(banks).map(o => html`<button class="chip${f.banco === o.banco && (!o.conta || o.conta === current) ? ' on' : ''}" data-a="f-banco" data-v="${o.banco}" data-conta="${o.conta}" style="--c:${colorOk(o.cor) || '#B5B9C2'}"><span class="boleto"></span>${o.nome}</button>`)); })()}
      <button class="chip add" data-a="f-nb">${ic('plus', 'ic-s')}Banco</button></div>`);
  if (f.novoBanco) {
    dentro2 = doMerge(dentro2, html`<div class="new-bank">
      <input class="inp" ${err('nb')} data-f="nb-nome" aria-required="true" .value=${valorVivo(f.novoBanco.nome)} placeholder="Nome do banco ou corretora" data-sug="dl-banks" autocomplete="off">${msg('nb')}
      <datalist id="dl-banks">${bankNames().map(n => html`<option value="${n}">`)}</datalist>
      ${tagColors(colorInPalette(f.novoBanco.cor), 'f-nbcor', 'Cor do banco')}
      <button class="btn out" data-a="f-nbok">${ic('check')}Usar este banco</button></div>`);
  }
  c = doMerge(c, html`<div class="form-field fold-c" data-fold="inv-banco" ${attrs(hidden)}>${dentro2}</div>
    <div class="form-field fold-c" data-fold="inv-tipo"><div class="lbl">Tipo${(KINDS.find(t => t.id === f.tipo) || {}).nome ? html`<span class="fl-val">· ${KINDS.find(t => t.id === f.tipo).nome}</span>` : ''}</div><div class="chips" style="margin:0">${KINDS.map(t =>
      html`<button class="chip${f.tipo === t.id ? ' on' : ''}" data-a="f-tipo" data-v="${t.id}">${ic(KIND_IC[t.id] || 'wallet', 'ic-s')}${t.nome}</button>`)}</div></div>
    <div class="form-field"><label for="f-value">Valor atual</label>
        <div class="prefix" ${err('valor')}><span>R$</span><input id="f-value" data-f="valor" aria-required="true" inputmode="numeric" .value=${valorVivo(f.valor ? NF2.format(f.valor) : '')} placeholder="0,00" ?readonly=${f.tipo === 'bens' && f.dividir} aria-readonly=${f.tipo === 'bens' && f.dividir ? 'true' : nothing} title=${f.tipo === 'bens' && f.dividir ? 'A soma das categorias' : nothing}></div>
        ${msg('valor')}<div class="help-text" id="adjust-value"></div></div>
    ${dateField('f-data', 'Valor em', f.data_valor, { 'data-f': 'data_valor' }, { tipo: 'passado', max: iso(today()) })}
    ${PAPER_KINDS.includes(f.tipo) ? paperFields(f, msg('ticker')) : ''}
    ${f.tipo === 'fundo' ? fundField(f, msg('fundo')) : ''}
    ${f.tipo === 'bens' ? assetFields(f) : ''}
    <div class="form-field fold-c" data-fold="inv-rend" ${attrs(hidden)}><div class="lbl">Rendimento${ix.nome ? html`<span class="fl-val">· ${rendText(ix, f.taxa)}</span>` : ''}</div><div class="chips">${IDX.filter(x => !x.oculto || x.id === f.indexador).map(x =>
      html`<button class="chip${f.indexador === x.id ? ' on' : ''}" data-a="f-idx" data-v="${x.id}">${ic('percent', 'ic-s')}${x.nome}</button>`)}</div>
      ${ix.taxa ? html`<div class="prefix" ${err('taxa')}>${ix.pre ? html`<span>${ix.pre}</span>` : ''}<input data-f="taxa" aria-required="true" inputmode="decimal" .value=${valorVivo(f.taxa === '' || f.taxa == null ? '' : String(f.taxa).replace('.', ','))} placeholder="${ix.ph}"><span>${ix.suf}</span></div>` : ''}
      ${msg('taxa')}<div class="help-text" id="adjust-rate"></div></div>
    <div class="form-field" ${attrs(hidden)}><div class="lbl">Liquidez</div><div class="seg" style="margin:0">
      <button class="${f.liquidez === 'diaria' ? 'on' : ''}" data-a="f-set" data-k="liquidez" data-v="diaria">${ic('calendar-days')}Diária</button>
      <button class="${f.liquidez !== 'diaria' ? 'on' : ''}" data-a="f-set" data-k="liquidez" data-v="vencimento">${ic('calendar')}No vencimento</button></div></div>
    ${hidden ? '' : dateField('f-venc', 'Vencimento', f.vencimento || '', { 'data-f': 'vencimento' }, { tipo: 'longe', opcional: true, dobra: 'inv-venc' })}
    ${hidden ? '' : taxFields(f, f.erros.aliquota)}
    ${photosFormHTML()}
    <div class="form-field">${obsButton(f, 'f-obs')}
      ${f.obsAberta ? html`<textarea class="inp remark-txt" data-f="obs" rows="3" placeholder="Algo para lembrar sobre este investimento" .value=${valorVivo(f.obs)}></textarea>` : ''}</div>`);
  const foot = f.id
    ? html`${trashFooter('f-excluir')}<button class="btn" data-a="f-duplicar">${ic('copy', 'ic-s')}Duplicar</button><button class="btn pri" data-a="f-salvar">${ic('check')}Salvar</button>`
    : html`${f.duplicando ? '' : otherButton('f-salvar')}<button class="btn pri" data-a="f-salvar">${ic('plus')}Adicionar</button>`;
  return { titulo: title, corpo: c, pe: foot, depois: helpsForm };
}

export function helpsForm() {
  if (!F) return;
  if ($('#adjust-paper')) draw(paperHint(F), $('#adjust-paper'));
  if ($('#adjust-tax')) draw(taxChosen(F), $('#adjust-tax'));
  const I = S.d.indices;
  const inv = { indexador: F.indexador, taxa: F.taxa };
  const r = annualRate(inv);
  const ix = idxOf(F.indexador);
  const aj = $('#adjust-rate');
  if (aj) {
    let t = '';
    const ok = !ix.taxa || (F.taxa !== '' && !isNaN(F.taxa));
    if (F.indexador === 'parado') t = 'O valor fica parado, sem render.';
    else if (F.indexador === 'estimado') t = ok ? html`Estimativa sua, ≈ <b>${pct(r * 100)}% a.a.</b> Entra na projeção, mas o valor de hoje não é corrigido sozinho.` : 'Quanto você espera que renda por ano.';
    else if (ok) {
      const base = { cdi_pct: `CDI de ${pct(I.cdi)}%`, cdi_mais: `CDI de ${pct(I.cdi)}%`, ipca_mais: `IPCA de ${pct(I.ipca)}%`, selic_mais: `Selic de ${pct(I.selic)}%`, poupanca: savingsMonth(I) ? `${pct(savingsMonth(I))}% no mês, do Banco Central` : `Selic de ${pct(I.selic)}% e TR de ${pct(I.tr)}% a.m.`, pre: 'taxa fixa' }[F.indexador];
      t = html`≈ <b>${pct(r * 100)}% ao ano</b> hoje, com ${base}`;
    }
    t = doMerge(t, (ok && r > 0 && F.valor > 0) ? html` · rende ≈ <b>${brl(yieldsMonth(F.valor, r))}</b> por mês` : '');
    draw(t, aj);
  }
  const av = $('#adjust-value');
  if (av) {
    let t = '';
    const o = F.original;
    if (o && fix(F) && S.d.ajustes.corrigir !== false && F.data_valor && F.data_valor < iso(today())) {
      const est = todayValue({ valor: F.valor, data_valor: F.data_valor, indexador: F.indexador, taxa: F.taxa });
      if (est - F.valor >= 0.01) t = html`Hoje: ≈ <b>${brl(est)}</b>, corrigido desde ${fData(pData(F.data_valor))}. <button class="link" data-a="f-usar-est">${ic('check', 'ic-s')}Usar este valor</button>`;
    } else if (F.tipo === 'bens' && F.dividir) t = 'A soma das categorias abaixo.';
    // com Corrigir valores pelo rendimento desligado, o valor de hoje não muda sozinho
    else if (!o && F.tipo === 'bens') t = S.d.ajustes.corrigir !== false ? 'O valor de hoje; a taxa da categoria conta daqui para a frente.' : 'O valor de hoje.';
    else if (!o && fix(F)) t = S.d.ajustes.corrigir !== false ? 'O saldo de hoje; o rendimento conta daqui para a frente.' : 'O saldo de hoje.';
    draw(t, av);
  }
}

export function saveInvestment(isOther) {
  const f = F;
  f.erros = {};
  if (f.tipo === 'bens' && f.dividir) f.valor = round2(Object.values(f.partes || {}).reduce((a, v) => a + (+v || 0), 0));
  const ix = idxOf(f.indexador);
  const ticker = PAPER_KINDS.includes(f.tipo) ? cleanTicker(f.ticker) : '', qtyCount = ticker ? qtyPaper(f.qtd) : 0;
  if (PAPER_KINDS.includes(f.tipo) && String(f.ticker || '').trim() && !ticker) f.erros.ticker = 'O código é como PETR4 ou MXRF11.';
  else if (ticker && !qtyCount) f.erros.ticker = 'Coloque a quantidade.';
  const fund = fundToSave(f);
  if (fund.error) f.erros.fundo = fund.error;
  if (!(f.valor > 0) && !(ticker && qtyCount) && !fund.search && !fund.error && !fund.fields.valor) f.erros.valor = 'Coloque o valor.';
  if (ix.taxa && (f.taxa === '' || f.taxa == null || isNaN(f.taxa))) f.erros.taxa = 'Coloque a taxa.';
  const rate = ['dinheiro', 'bens'].includes(f.tipo) || typeof f.aliquota !== 'number' ? null : f.aliquota;
  if (rate != null && ownRate(f) == null) f.erros.aliquota = `De 0 a ${MAX_RATE}%.`;
  // O dia da aplicação se guarda onde ele decide o imposto, ou quando nada mais diz de quando ela é
  const applied = dateDecides(f.tipo) || (f.original && !f.original.criado_em) ? appliedDay(f) : f.aplicado_em;
  if (f.titular === 'terceiros' && !String(f.terceiro || '').trim()) f.erros.terceiro = 'Diga de quem é.';
  if (Object.keys(f.erros).length) { renderSheet(); toast('Falta preencher ' + Object.keys(f.erros).length + (Object.keys(f.erros).length === 1 ? ' campo' : ' campos')); return; }
  const banks = [...S.d.bancos, ...f.bancosNovos];
  const bankName = banks.find(b => b.id === f.banco)?.nome || '';
  const inv = {
    id: f.id || uid(),
    nome: (f.nome || '').trim() || `${kindOf(f.tipo).nome}${bankName && f.tipo !== 'dinheiro' && f.tipo !== 'bens' ? ' ' + bankName : ''}`,
    banco: f.tipo === 'dinheiro' || f.tipo === 'bens' ? '' : f.banco || '', conta: f.tipo === 'dinheiro' || f.tipo === 'bens' || !f.banco ? '' : investAccount(f, banks), tipo: f.tipo, valor: Math.round(f.valor * 100) / 100, data_valor: f.data_valor || iso(today()),
    indexador: f.indexador, taxa: ix.taxa ? +f.taxa : 0, liquidez: f.liquidez, vencimento: f.vencimento || null,
    // bens: a taxa vem da tabela de perda por categoria (Configurações › Opções)
    ...(f.tipo === 'bens' ? { indexador: 'deprecia', taxa: assetRate(f.categoria_bem || 'outros'), categoria_bem: f.categoria_bem || 'outros', liquidez: 'diaria', vencimento: null } : {}),
    ...(f.tipo === 'bens' && f.dividir ? (() => {
      const parts = Object.keys(f.partes || {}).filter(k => +f.partes[k] > 0).map(k => ({ categoria: k, valor: round2(+f.partes[k]), taxa: assetRate(k) }));
      return parts.length ? { partes: parts, valor: round2(parts.reduce((a, p) => a + p.valor, 0)), taxa: rateParts(parts), categoria_bem: parts.length === 1 ? parts[0].categoria : 'varias' } : {};
    })() : { partes: undefined }),
    titular: f.titular === 'terceiros' ? 'terceiros' : 'meu', terceiro: f.titular === 'terceiros' ? String(f.terceiro).trim() : '',
    ...(ticker && qtyCount ? { ticker, qtd: qtyCount, ...(f.original?.cotacao && cleanTicker(f.original.ticker) === ticker ? { cotacao: f.original.cotacao } : {}) } : {}),
    ...(applied ? { aplicado_em: applied } : {}), ...(rate != null ? { aliquota: rate } : {}),
    ...fund.fields,
    obs: (f.obs || '').trim(), fotos: (f.fotos || []).slice(), criado_em: f.original?.criado_em || new Date().toISOString(), atualizado_em: new Date().toISOString(),
  };
  const newBanks = f.bancosNovos.filter(b => b.id === inv.banco || S.d.investimentos.some(i => i.banco === b.id));
  const editing = !!f.id;
  persist(d => {
    d.bancos.push(...newBanks.map(({ id, nome: name, cor: color }) => ({ id, nome: name, cor: color, obs: '' })));
    const k = d.investimentos.findIndex(i => i.id === inv.id);
    if (k >= 0) d.investimentos[k] = inv; else d.investimentos.push(inv);
  }, editing ? 'Investimento salvo' : (isOther ? ADDED : 'Investimento cadastrado')).then(ok => {
    if (!ok) return;
    if (fund.search) fundosAcao({ atualizar: true }, quotaToast);
    if (isOther) {
      F = newForm({ banco: inv.banco, tipo: inv.tipo, titular: inv.titular, terceiro: inv.terceiro, indexador: inv.indexador, taxa: inv.taxa, liquidez: inv.liquidez });
      afterTheOther('#f-nome');
    } else closeSheet();
  });
}

/* --------- índice */
export function openIndex(k) {
  const names = { cdi: ['CDI', '% a.a.'], selic: ['Selic', '% a.a.'], ipca: ['IPCA em 12 meses', '%'], tr: ['TR', '% a.m.'] };
  const [n, suf] = names[k];
  openSheet(() => ({
    titulo: n,
    corpo: html`<div class="form-field"><label for="i-v">Valor</label><div class="prefix"><input id="i-v" inputmode="decimal" .value=${valorVivo(String(S.d.indices[k]).replace('.', ','))}><span>${suf}</span></div>
      <div class="help-text">Mudar à mão desliga a atualização pelo Banco Central.</div></div>`,
    pe: html`<button class="btn pri" data-a="i-salvar" data-v="${k}">${ic('check')}Salvar</button>`,
  }));
}
