/* Confirmar um pagamento, pagar a fatura, ajustar o saldo e a janela de uma categoria. */
import { limitWarns } from "./cash-categories.js";
import { ic } from "../components/date-field.js";
import { tagColors } from "../components/search.js";
import { openSheet, confirm, closeSheet, renderSheet } from "../components/sheet.js";
import { BANK_COLORS, colorInPalette } from "../core/constants.js";
import { INV_GONE, persist, refuse } from "../core/save.js";
import { S, SALARY } from "../core/state.js";
import { findEntry, writeOffLinked, compYm, accountOf, isContribution, isRec, statementOf, statementsOf, matchPurchase, mergePurchase, entriesBetween, materialize, recurringMonths, accountName, cashBalance } from "../helpers/cash-math.js";
import { moneyNum, NF2, brl, clone, fData, today, iso, pData, plural, uid } from "../helpers/format.js";
import { classes, html, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { looksEntered } from "./ai-reader.js";
import { otherButton, trashFooter } from "./benefit-form.js";
import { statementItems, entryRow } from "./cash.js";
import { IND_NAMES, indicatorByName } from "./charts.js";
import { markChatAction } from "./chat.js";
import { deductionsOf } from "./income-deductions.js";
import { missingQuantity, quantityOf, startQuantities } from "./investment-quantity.js";
import { btOther, otherNum, appliedOf, contributionInvestField, contributionInvs, round2, addContribution } from "./entry-form-parts.js";

/* --------- confirmar pagamento, fatura e ajuste */
export let PG = null;
// chat: aberto pelo Editar de uma conta que a IA propôs pagar (por cima da conversa, e volta para ela)
export function openPay(id, chat, value) {
  const l = findEntry(id);
  if (!l) return;
  const r = l.recorrencia ? S.d.recorrencias.find(x => x.id === l.recorrencia) : null;
  PG = { l, valor: value > 0 ? value : +l.valor || 0, inv: l.investimento || r?.investimento || '', chat: chat || null };
  if (PG.inv && !S.d.investimentos.some(i => i.id === PG.inv)) PG.inv = '';
  startQuantities();
  // O salário com desconto é lançado pelo bruto: quem punha aqui o que caiu na conta descontava duas vezes
  const less = isRec(l) ? deductionsOf(l) : 0;
  openSheet(() => ({
    titulo: isRec(l) ? 'Confirmar recebimento' : isContribution(l) ? 'Confirmar aporte' : 'Confirmar pagamento',
    corpo: html`<p class="da-intro"><b style="color:var(--text)">${l.descricao}</b> · ${fData(pData(l.dc || l.data))}${r ? ` · fixo, padrão ${brl(r.valor)}` : ''}</p>
      <div class="form-field"><label for="pay-v">Quanto ${isRec(l) ? less ? 'entrou, antes dos descontos' : 'entrou' : isContribution(l) ? 'você aplicou' : 'saiu'}</label><div class="prefix large"><span>R$</span><input id="pay-v" data-pg="valor" inputmode="numeric" .value=${valorVivo(NF2.format(PG.valor))}></div>
      ${less ? html`<div class="help-text" id="pay-less">Os descontos, ${brl(less)}, saem deste valor.</div>` : ''}
      ${r ? html`<div class="help-text">${recurringMonths(r) > 1 ? 'As próximas vezes' : 'Os próximos meses'} continuam com ${brl(r.valor)}.</div>` : ''}</div>
      ${isContribution(l) ? contributionInvestField({ get investimento() { return PG.inv; }, set investimento(x) { PG.inv = x; }, valor: PG.valor, erroInv: PG.erroInv }, 'pg-inv') : ''}`,
    pe: html`<button class="btn pri" data-a="pg-ok">${ic('check')}${isRec(l) ? 'Recebi' : isContribution(l) ? 'Apliquei' : 'Paguei'}</button>`,
  }), null, !!chat);
}
export function confirmPay() {
  const { l, valor: value } = PG;
  if (!(value > 0)) { toast('Coloque o valor.'); return; }
  const apo = isContribution(l), inv0 = apo && PG.inv ? S.d.investimentos.find(i => i.id === PG.inv) : null;
  if (apo && !inv0 && contributionInvs().length) { PG.erroInv = 'Escolha em qual investimento o aporte foi aplicado.'; renderSheet(); return; }
  if (inv0 && missingQuantity([[inv0, value]])) { renderSheet(); return; }
  const chat = PG.chat, qty = inv0 ? quantityOf(inv0, value) : undefined;
  persist(d => mutPay(d, l, value, inv0, qty), isRec(l) ? 'Recebimento confirmado' : inv0 ? `Aplicado em ${inv0.nome}` : apo ? 'Aporte confirmado' : 'Pagamento confirmado')
    .then(ok => { if (!ok) return; if (chat) { closeSheet(false, true); markChatAction(chat.id, chat.chave); } else closeSheet(); });
}
// O mesmo aporte (o lançamento, ou o fixo do mês) confirmado nos dois aparelhos somava duas vezes no investimento
export function checkContribution(d, l) {
  const x = d.lancamentos.find(y => l.recorrencia ? y.recorrencia === l.recorrencia && y.competencia === l.competencia : y.id === l.id);
  if (x && x.pago && !x.pulado) refuse('Esse aporte já foi confirmado em outro aparelho.', true);
}
// paga (ou recebe) um lançamento, ou o fixo do mês ainda não lançado; com investimento, o aporte soma nele
export function mutPay(d, l, value, inv0, qty) {
  let x;
  if (inv0) { checkContribution(d, l); if (!d.investimentos.some(i => i.id === inv0.id)) refuse(INV_GONE); }
  if (l.virtual) d.lancamentos.push(x = materialize(l, { valor: round2(value), pago: true }));
  else { x = d.lancamentos.find(y => y.id === l.id); if (x) Object.assign(x, { pago: true, valor: round2(value) }); }
  writeOffLinked(d, x);
  if (x) matchPurchase(d, x);
  if (inv0 && x) addContribution(d, x, appliedOf(l), d.investimentos.find(i => i.id === inv0.id), qty);
}
// a fatura pela chave (conta|vencimento): no mês do caixa do vencimento (com O mês fecha no dia 10, a de 05/12 é de novembro)
export function statementByKey(k) {
  const dc = String(k).split('|')[1] || '';
  if (!pData(dc)) return null;
  const ym = compYm(dc.slice(0, 10));
  return statementsOf(entriesBetween(ym, ym)).find(x => x.k === k);
}
/* A janela confere a fatura com o banco. O Total no banco já vem com o do app; com outro, ela diz quanto falta ou sobra aqui e mostra as compras, e
   a diferença entra na fatura como um lançamento (dif_fatura; a dif_da_fatura do shared_data.py) */
export let PF = null;
// chat: a fatura que a IA propôs pagar (por cima da conversa, e volta para ela), com o valor que a pessoa disse
export function payStatement(k, chat, value) {
  const f0 = statementByKey(k);
  if (!f0) return;
  const dc = pData(k.split('|')[1]);
  if (!(f0.total > 0)) {  // só o que o cartão devolve: nada a conferir
    confirm({
      titulo: 'Pagar fatura', botao: 'Paguei a fatura',
      texto: html`Fatura <b>${accountName(accountOf(f0.conta))}</b> que vence em ${fData(dc)}: <b>${brl(f0.total)}</b> em ${statementItems(f0)}. Todas ficam pagas.`,
      acao: () => persist(d => mutPayStatement(d, k, null), 'Fatura paga', true),
    });
    return;
  }
  PF = { k, valor: round2(value > 0 ? value : f0.total), compras: false, chat: chat || null };
  openSheet(() => {
    const f = statementByKey(k) || f0;
    return {
      titulo: 'Pagar fatura',
      corpo: html`<p class="da-intro"><b style="color:var(--text)">${accountName(accountOf(f.conta))}</b> · vence em ${fData(dc)}<br>${brl(f.total)} em ${statementItems(f)}</p>
        <div class="form-field"><label for="pf-v">Total no banco</label><div class="prefix large"><span>R$</span><input id="pf-v" data-pf="valor" inputmode="numeric" .value=${valorVivo(NF2.format(PF.valor))}></div>
          <div id="pf-difference" ${renderInto(statementDiffHTML(f))}></div></div>`,
      pe: html`<button class="btn pri" data-a="pf-ok">${ic('check')}Paguei a fatura</button>`,
    };
  }, () => { PF = null; }, !!chat);
}
const statementDiff = f => PF.valor > 0 ? round2(PF.valor - f.total) : 0;
export function statementDiffHTML(f) {
  const diff = statementDiff(f), v = Math.abs(diff);
  if (!diff) return '';
  const items = f.itens.toSorted((x, y) => x.data < y.data ? -1 : 1), can = diff < 0 ? statementLeftovers(items, v) : new Set();
  const itemList = [...items.filter(l => can.has(l)), ...items.filter(l => !can.has(l))];
  return html`<div class="help-text">${diff > 0 ? (v < 2 ? 'Falta' : 'Faltam') : (v < 2 ? 'Sobra' : 'Sobram')} <b>${brl(v)}</b> aqui. Ao pagar, essa diferença entra na fatura.</div>
    <button type="button" class="btn is-wide pf-see" data-a="pf-compras" aria-expanded="${PF.compras}">${ic('card')}${PF.compras ? 'Esconder as compras' : 'Ver as compras'}</button>
    ${PF.compras ? html`<div class="pf-shopping">${itemList.map(l => entryRow(l, true, { tag: can.has(l) ? 'Pode ser esta' : '' }))}</div>` : ''}`;
}
// o que pode estar sobrando na fatura: a compra repetida (a segunda) e a que tem o valor que sobra
function statementLeftovers(items, v) {
  const ls = mergePurchase(items.filter(l => !isRec(l)));
  return new Set(ls.filter((l, i) => looksEntered(ls.slice(0, i), l) || Math.abs((+l.valor || 0) - v) < 0.01).flatMap(l => l._partes || [l]));
}
// paga a fatura inteira; com o total do banco (banco), a diferença entra nela. Pela chave: o mut pode rodar de novo sobre o que
// outro aparelho gravou (S.d já é o de lá), e o total é o dessa hora
export function mutPayStatement(d, k, bank) {
  const f = statementByKey(k);
  if (!f || f.itens.every(l => l.pago)) refuse('Essa fatura não está mais em aberto.', true);
  for (const l of f.itens) {
    if (l.pago) continue;
    if (l.virtual) d.lancamentos.push(materialize(l, { pago: true }));
    else { const x = d.lancamentos.find(y => y.id === l.id); if (x) x.pago = true; }
  }
  const diff = bank > 0 ? round2(bank - f.total) : 0;
  if (!diff) return;
  const kind = diff > 0 ? 'despesa' : 'receita', cat = diff > 0 ? 'c-outros-gastos' : 'c-outros-receb';
  d.lancamentos.push({ id: uid(), tipo: kind, descricao: 'Diferença da fatura', valor: Math.abs(diff), categoria: d.categorias.some(c => c.id === cat) ? cat : '',
    conta: f.conta, cartao: true, data: dayInStatement(accountOf(f.conta), f.dc), pago: true, fatura: f.dc, dif_fatura: true, obs: '' });
}
// o último dia, até hoje, que cai na fatura que vence em dc (o dia_na_fatura do calc.py)
function dayInStatement(c, dc) {
  const v = pData(dc), hj = today();
  for (const src of [v < hj ? v : hj, v])
    for (let n = 0; n < 75; n++) { const d = new Date(src.getFullYear(), src.getMonth(), src.getDate() - n); if (statementOf(c, d) === dc) return iso(d); }
  return dc;
}
export function confirmStatement() {
  const { k, valor: value, chat } = PF;
  if (!(value > 0)) { toast('Coloque o total que está no banco.'); return; }
  persist(d => mutPayStatement(d, k, value), 'Fatura paga', true)
    .then(ok => { if (!ok) return; if (chat) { closeSheet(false, true); markChatAction(chat.id, chat.chave); } else closeSheet(); });
}
export let AJ = null;
// o saldo pode estar negativo: o campo mostra o sinal, e Positivo/Negativo troca (no teclado numérico do celular não há "−")
export const ajText = () => (AJ.neg && AJ.abs ? '-' : '') + (AJ.abs || AJ.neg ? NF2.format(AJ.abs) : '');
export function openSetting() {
  const v = round2(cashBalance());
  AJ = { abs: Math.abs(v), neg: v < 0, get valor() { return this.neg ? -this.abs : this.abs; } };
  openSheet(() => ({
    titulo: 'Ajustar saldo',
    corpo: html`<div class="form-field"><label for="adjust-v">Quanto você tem em conta hoje, somando tudo</label><div class="prefix large"><span>R$</span><input id="adjust-v" data-aj="valor" inputmode="numeric" .value=${valorVivo(ajText())}></div>
      <div class="seg adjust-sign">${[['+', 'Positivo'], ['-', 'Negativo']].map(([k, n]) => html`<button class="${(k === '-') === AJ.neg ? 'on' : ''}" data-a="aj-sinal" data-v="${k}">${ic(k === '-' ? 'minus' : 'plus', 'ic-s')}${n}</button>`)}</div>
      <div class="help-text">A diferença entra como "Ajuste de saldo", fora das entradas, saídas e categorias.</div></div>`,
    pe: html`<button class="btn pri" data-a="aj-ok">${ic('sliders')}Ajustar</button>`,
  }));
}
/** O lançamento que põe ou tira `diff` do saldo de hoje, fora das entradas e saídas. */
export function fixBalance(d, diff) {
  const value = round2(Math.abs(diff));
  if (value >= 0.01) d.lancamentos.push({ id: uid(), tipo: diff > 0 ? 'receita' : 'despesa', descricao: 'Ajuste de saldo', valor: value, categoria: '', conta: '', cartao: false,
    data: iso(today()), pago: true, ajuste: true, obs: '' });
}
export function confirmSetting() {
  const target = AJ.valor, missing = () => round2(target - cashBalance());
  if (Math.abs(missing()) < 0.01) { closeSheet(); toast('O saldo já está certo.'); return; }
  persist(d => {
    fixBalance(d, missing());  // com o que outro aparelho gravou agora (S.d já é o dele)
  }, 'Saldo ajustado').then(ok => { if (ok) closeSheet(); });
}

/* --------- categoria */
export let FC = null;
export function setFC(v) { return (FC = v); }
// uma categoria nova: a próxima cor que nenhuma usa
export function newCategory(kind) {
  const used = S.d.categorias.map(x => x.cor);
  return { id: null, nome: '', tipo: kind || 'despesa', cor: BANK_COLORS.find(x => !used.includes(x)) || BANK_COLORS[0] };
}
// Em que gasto a categoria conta nos indicadores do CorrerIA (mercado, farmácia e combustível, mês a mês); o Automático vai pelo nome dela e, se o
// nome não diz, pela descrição de cada gasto
function indicatorField() {
  const v = FC.indicador || '', k0 = indicatorByName(FC.nome), auto = k0 && IND_NAMES.find(([k]) => k === k0);
  return html`<div class="form-field"><div class="lbl">No CorrerIA</div><div class="chips cat-ind">${IND_NAMES.map(([k, n]) =>
    html`<button class="chip${v === k ? ' on' : ''}" data-a="cat-ind" data-v="${k}" aria-pressed="${v === k}">${ic(k === '' ? 'auto' : k === 'nenhum' ? 'x' : 'chart-column', 'ic-s')}${k === '' && auto ? `${n} (${auto[1]})` : n}</button>`)}</div>
    <div class="help-text with-ic">${ic('info', 'ic-s')}<span>Em que gasto ela conta nos números que o CorrerIA compara mês a mês.</span></div></div>`;
}
const WARNS_READY = [50, 75, 90, 100];
// Com quanto do limite o Agora avisa: 90% de início, e o Outro aceita outro número
function limitWarnsField() {
  const v = FC.avisa ?? String(limitWarns(FC)), other = FC.avisaOutro || !WARNS_READY.includes(+v);
  return html`<div class="form-field"><div class="lbl">Avisar com</div><div class="seg mini" data-choice-grid role="radiogroup" aria-label="Avisar com">${WARNS_READY.map(n =>
    html`<button type="button" class="${!other && +v === n ? 'on' : ''}" role="radio" aria-checked="${!other && +v === n}" data-a="cat-avisa" data-v="${n}">${ic('gauge', 'ic-s')}${n}%</button>`)}${
    btOther(other, { role: 'radio', 'aria-checked': other, 'data-a': 'cat-avisa', 'data-v': '' })}</div>${
    other ? otherNum(v, { 'data-fc': 'avisa', 'aria-label': 'Avisar com quantos % do limite' }, { antes: '', depois: '% do limite', erro: FC.erroAvisa }) : ''}</div>`;
}
export function openCategory(id, kind) {
  const c = id && S.d.categorias.find(x => x.id === id);
  FC = c ? clone(c) : newCategory(kind);
  FC.erro = '';
  openSheet(() => {
    const n = FC.id ? S.d.lancamentos.filter(l => l.categoria === FC.id).length + S.d.recorrencias.filter(r => r.categoria === FC.id).length : 0;
    const pinned = FC.id === SALARY;
    return {
      titulo: FC.id ? 'Editar categoria' : 'Nova categoria',
      corpo: html`${pinned ? html`<div class="form-field"><label for="cat-nome">Nome</label><div class="prefix is-locked"><input id="cat-nome" readonly aria-readonly="true" value="Salário">${ic('lock', 'ic-s')}</div>
          <div class="help-text with-ic">${ic('info', 'ic-s')}<span>Esta categoria é dos Descontos na fonte: só a cor muda.</span></div></div>`
        : html`<div class="form-field"><label for="cat-nome">Nome</label><textarea id="cat-nome" rows="1" class="inp grow" ${classes({ error: FC.erro })} data-fc="nome" aria-required="true" placeholder="${FC.tipo === 'despesa' ? 'Ex.: Farmácia, Viagens' : 'Ex.: Aluguel recebido'}" autocomplete="off" .value=${valorVivo(FC.nome)}></textarea>${FC.erro ? html`<div class="msg-error">${FC.erro}</div>` : ''}</div>`}
        ${FC.id ? '' : html`<div class="form-field"><div class="lbl">Tipo</div><div class="seg" style="margin:0"><button class="${FC.tipo === 'despesa' ? 'on' : ''}" data-a="cat-tipo" data-v="despesa">${ic('minus')}Gasto</button><button class="${FC.tipo === 'receita' ? 'on' : ''}" data-a="cat-tipo" data-v="receita">${ic('plus')}Recebimento</button></div></div>`}
        ${FC.tipo === 'despesa' ? html`<div class="form-field"><label for="cat-limit">Limite por mês</label><div class="prefix"><span>R$</span><input id="cat-limit" inputmode="decimal" autocomplete="off" data-fc="limite" .value=${valorVivo(typeof FC.limite === 'number' ? NF2.format(FC.limite).replace(/,00$/, '') : FC.limite || '')} placeholder="Sem limite"></div>
          </div>${moneyNum(FC.limite) > 0 ? limitWarnsField() : ''}` : ''}
        <div class="form-field fold-c" data-fold="cat-cor"><div class="lbl">Cor<span class="fl-val color-val" style="--c:${FC.cor}" aria-hidden="true"></span></div>${tagColors(colorInPalette(FC.cor), 'cat-cor', 'Cor da categoria')}</div>
        ${S.d.ajustes.correria === true && FC.tipo === 'despesa' ? indicatorField() : ''}
        ${n ? html`<p style="color:var(--muted);margin:0">${plural(n, 'lançamento usa', 'lançamentos usam')} esta categoria.</p>` : ''}`,
      pe: html`${FC.id && !pinned ? trashFooter('cat-excluir') : ''}${FC.id ? '' : otherButton('cat-salvar')}<button class="btn pri" data-a="cat-salvar">${FC.id ? html`${ic('check')}Salvar` : html`${ic('plus')}Adicionar`}</button>`,
    };
  });
}
