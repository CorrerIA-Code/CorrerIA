/* Os descontos do recebimento. */
import { failedMsg } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { chooseFile, jpgImage, readFile, noAccent } from "../components/photos.js";
import { renderSheet, sheetOpen } from "../components/sheet.js";
import { $ } from "../core/constants.js";
import { api } from "../core/save.js";
import { S, SALARY } from "../core/state.js";
import { AT_SOURCE, activeIn, catOf, catColor, discountsOf, netOf, materialize, recurringMonths, recMat, ruleDesc, repetition, sumParts, totalDiscounts, discountValue, ymFrom } from "../helpers/cash-math.js";
import { NF2, brl, merge, uid } from "../helpers/format.js";
import { draw, html, doMerge, live, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { buildEntryForm } from "./entry-form.js";
import { LF, repeatsRecurring, round2 } from "./entry-form-parts.js";

/* --------- formulário: créditos e descontos do recebimento */
const QUICK_DISCOUNTS = [
  ['INSS', 'pct', 'c-impostos'], ['Imposto de renda', 'pct', 'c-impostos'], ['Taxa administrativa', 'pct', 'c-impostos'], ['Outro imposto', 'pct', 'c-impostos'],
];
// despesas ligadas a este recebimento (no formulário): as já cadastradas e as que a IA achou no recibo
function linkedFromForm(f) {
  const out = [];
  if (f.recorrencia) {
    const ym = f.competencia || ymFrom(f.data);
    for (const r of S.d.recorrencias) {
      if (r.tipo === 'receita' || r.vinculo !== f.recorrencia || !activeIn(r, ym)) continue;
      const m = recMat().get(r.id + '|' + ym);
      if (m && m.pulado) continue;
      out.push({ descricao: r.descricao, valor: +(m ? m.valor : r.valor) || 0, existe: true });
    }
  }
  (f.ligadosNovos || []).forEach((n, i) => { if (!out.some(o => noAccent(o.descricao) === noAccent(n.descricao))) out.push(Object.assign({ i }, n)); else if (n.sel) { const o = out.find(o2 => noAccent(o2.descricao) === noAccent(n.descricao)); o.valor = n.valor; o.atualiza = true; } });
  return out;
}
/** Quanto sai junto com este recebimento: os impostos dele e as despesas ligadas (o plano de saúde). */
export const deductionsOf = l => round2(totalDiscounts(l) + (l.recorrencia ? linkedFromForm(l).reduce((s, o) => s + o.valor, 0) : 0));
const NFP4 = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 4 });
const lfHow = f => ({ id: 'lf', tipo: 'receita', valor: f.valor, descontos: f.descontos });
function deductionsSummaryHTML(f) {
  const l = lfHow(f), lig = linkedFromForm(f).filter(o => o.existe || o.sel).reduce((s2, o) => s2 + o.valor, 0);
  const desc = round2(totalDiscounts(l) + lig), liq = round2((+f.valor || 0) - desc);
  let h = doMerge(html`<div><span>Bruto</span><b>${brl(+f.valor || 0)}</b></div><div><span>Descontos</span><b class="outgoing">− ${brl(desc)}</b></div>
    <div class="liq"><span>Líquido</span><b>${brl(liq)}</b><small>cai na conta</small></div>`);
  if (f.recibo && f.recibo.liquido) {
    const ok = Math.abs(liq - f.recibo.liquido) < 0.05;
    h = doMerge(h, html`<p class="desc-confirm ${ok ? 'ok' : 'error'}">${ic(ok ? 'check' : 'alert', 'ic-s')}${ok ? `Confere com o líquido do recibo: ${brl(f.recibo.liquido)}.` : `O recibo diz líquido de ${brl(f.recibo.liquido)}; aqui deu ${brl(liq)}. Confira os valores.`}</p>`);
  }
  return h;
}
// Um campo que fecha pelo título, logo depois da Descrição; vazio, começa fechado (data-fechado), com «· Nenhum» ao lado; com descontos, fechado diz
// quais e quanto (o #lf-desc-val, que o refreshLiveDiscounts acompanha)
function discountValTxt(f) {
  const lig = linkedFromForm(f).filter(o => o.existe || o.sel);
  const names = [...f.descontos.map(x => (x.descricao || '').trim() || 'Desconto'), ...lig.map(o => o.descricao)];
  if (!names.length) return 'Nenhum';
  const desc = round2(totalDiscounts(lfHow(f)) + lig.reduce((s2, o) => s2 + o.valor, 0));
  return `${names.join(', ')} · − ${brl(desc)}`;
}
export function discountsSection(f) {
  if (f.tipo !== 'receita' || f.repete === 'parcelado' || f.ajuste) return '';
  // Os de antes, em outra, continuam à vista
  if (f.categoria !== SALARY && !f.descontos.length) return '';
  const lig = linkedFromForm(f), empty = !f.descontos.length && !lig.length;
  const l = lfHow(f);
  let h = doMerge(html`<div class="desc-header"><div class="sub-lbl">${ic('receipt', 'ic-s')}Impostos</div>
    <button class="btn small out" data-a="lf-ler-recibo" ?disabled=${f.lendoRecibo}>${f.lendoRecibo ? html`<span class="turnover mini"></span>Lendo…` : html`${ic('ia', 'ic-s')}Ler recibo com IA`}</button></div>`);
  h = doMerge(h, f.descontos.map((x, i) => html`<div class="desc-ed2">
    <input class="inp" data-lfd="descricao" data-i="${i}" .value=${valorVivo(x.descricao)} placeholder="Ex.: INSS" aria-label="Nome do imposto" autocomplete="off">
    ${x.modo === 'fixo' // um desconto em reais (de dados antigos): fica em reais
      ? html`<div class="prefix"><span>R$</span><input data-lfd="valor" data-i="${i}" inputmode="numeric" .value=${valorVivo(x.valor ? NF2.format(x.valor) : '')} placeholder="0,00" aria-label="Valor do desconto"></div>`
      : html`<div class="prefix"><input data-lfd="valor" data-i="${i}" inputmode="decimal" .value=${valorVivo(x.valor ? NFP4.format(x.valor) : '')} placeholder="0" aria-label="Porcentagem do bruto"><span>%</span></div>`}
    <button class="icbtn" data-a="lf-desc-rm" data-v="${i}" tabindex="-1" aria-label="Tirar imposto">${ic('x')}</button>
    <b class="desc-v" id="lfd-v-${i}" .textContent=${live(`− ${brl(discountValue(l, x))}`)}></b></div>`));
  h = doMerge(h, html`<div class="chips desc-quick">${QUICK_DISCOUNTS.map(([n], k) => [n, k]).filter(([n]) => n === 'Outro imposto' || !f.descontos.some(x => noAccent(x.descricao) === noAccent(n))).map(([n, k]) =>
    html`<button class="chip add" data-a="lf-desc-add" data-v="${k}">${ic('plus', 'ic-s')}${n}</button>`)}</div>`);
  h = doMerge(h, html`<div class="help-text">Porcentagem do bruto, lançada em Impostos e taxas.</div>`);
  h = doMerge(h, html`<div class="sub-lbl">${ic('repeat', 'ic-s')}Outros descontos ligados</div>`);
  if (lig.length) {
    h = doMerge(h, lig.map(o => html`<div class="link-l">${o.existe ? ic('repeat', 'ic-s') : html`<label class="link-mk"><input type="checkbox" data-lfn="${o.i}" .checked=${live(!!o.sel)} aria-label="Criar ${o.descricao}"><span class="mk" aria-hidden="true">${ic('check')}</span></label>`}
      <span>${o.descricao}${o.existe ? (o.atualiza ? ' · valor do recibo neste mês' : '') : f.recorrencia || repeatsRecurring(f) ? ' · nova despesa fixa ligada' : ' · despesa no mesmo dia'}</span><b>− ${brl(o.valor)}</b></div>`));
  }
  h = doMerge(h, html`<div class="help-text">${f.recorrencia || repeatsRecurring(f)
    ? 'Outros descontos (plano de saúde…): na despesa, em "Descontado de", escolha este recebimento.'
    : 'Para ligar outros descontos, o recebimento precisa ser fixo (Repetir: Todo mês).'}</div>`);
  h = doMerge(h, (!empty) ? html`<div class="desc-result" id="lf-desc-result" ${renderInto(deductionsSummaryHTML(f))}></div>` : '');
  return html`<div class="form-field fold-c desc-sec" data-fold="lf-descontos" ?data-fechado=${empty}>
    <div class="lbl">${ic('percent', 'ic-s field-ic')}Descontos na fonte<span class="fl-val" id="lf-desc-val" .textContent=${live(`· ${discountValTxt(f)}`)}></span></div>
    <div class="desc-box">${h}</div></div>`;
}

export function refreshLiveDiscounts() {
  const f = LF, l = lfHow(f);
  if (f.partes.length) { f.valor = sumParts(f.partes); const b = $('#lf-gross'); if (b) b.textContent = NF2.format(f.valor); }
  f.descontos.forEach((x, i) => { const e = $('#lfd-v-' + i); if (e) e.textContent = '− ' + brl(discountValue(l, x)); });
  const r = $('#lf-desc-result'); if (r) draw(deductionsSummaryHTML(f), r);
  const v = $('#lf-desc-val'); if (v) v.textContent = '· ' + discountValTxt(f);
}
export function addDiscount(k) {
  const [n, mode, cat] = QUICK_DISCOUNTS[k] || QUICK_DISCOUNTS[QUICK_DISCOUNTS.length - 1];
  LF.descontos.push({ id: 'd-' + uid(), descricao: n === 'Outro imposto' ? '' : n, modo: mode, valor: 0, base: '', categoria: cat });
  LF.descAberto = true;
  renderSheet();
}
export function switchDiscountMode(i, mode) {
  const x = LF.descontos[i];
  if (!x || x.modo === mode) return;
  const l = lfHow(LF), v = discountValue(l, x);
  if (mode === 'pct') { const b = +LF.valor || 0; x.valor = b > 0 ? Math.round(v / b * 1e6) / 1e4 : 0; x.base = ''; }
  else x.valor = v;
  x.modo = mode;
  renderSheet();
}
// imposto em % do bruto: um percentual redondo (1 casa) quando reproduz o valor; senão o percentual exato (até 4 casas)
function pctOfGross(v, raw) {
  if (!(raw > 0) || !(v > 0)) return 0;
  const p1 = Math.round(v / raw * 1000) / 10;
  if (p1 > 0 && Math.abs(round2(raw * p1 / 100) - v) <= 0.011) return p1;
  return Math.round(v / raw * 1e6) / 1e4;
}
function applyReceipt(h) {
  const raw = round2(h.total_creditos || h.creditos.reduce((s, c) => s + (+c.valor || 0), 0));
  const discounts = h.debitos.filter(dv => dv.tipo === 'imposto')
    .map(dv => ({ id: 'd-' + uid(), descricao: dv.descricao, modo: 'pct', valor: pctOfGross(dv.valor, raw), base: '', categoria: 'c-impostos' }));
  const newLinked = h.debitos.filter(dv => dv.tipo !== 'imposto')
    .map(dv => ({ descricao: dv.descricao, valor: round2(dv.valor), categoria: dv.tipo === 'saude' ? 'c-saude' : 'c-outros-gastos', sel: true }));
  Object.assign(LF, { partes: [], valor: raw, descontos: discounts, ligadosNovos: newLinked, descAberto: true, recibo: { liquido: h.liquido || 0 } });
  if (!LF.id && h.data) LF.data = h.data;
  if (!LF.descricao) LF.descricao = 'Salário';
  if (!LF.categoria) LF.categoria = 'c-salario';
}
let receiptTurn = 0;  // qual leitura: a que chega com a janela já fechada, ou noutro lançamento, não mexe em nada
export async function readReceipt() {
  const form = LF, file = await chooseFile('application/pdf,image/*');
  if (!file || LF !== form || !sheetOpen(buildEntryForm)) return;
  const pdf = file.type === 'application/pdf' || /\.pdf$/i.test(file.name);
  if (!pdf && !/^image\//.test(file.type)) { toast('Envie o recibo em PDF ou imagem.'); return; }
  const turn = LF.lendoRecibo = ++receiptTurn, isHere = () => !!LF && LF.lendoRecibo === turn && sheetOpen(buildEntryForm);
  renderSheet();
  try {
    const b64 = pdf ? await readFile(file) : await jpgImage(file);
    const r = await api.aiRead({ modo: 'holerite', anexo: { b64 } });
    if (!isHere()) return;
    const h = r.holerite || {};
    if (!(h.total_creditos > 0) && !(h.creditos || []).length) { toast('A IA não achou o valor bruto nesse arquivo.'); return; }
    applyReceipt(h);
    toast('Recibo lido. Confira antes de salvar.');
  } catch (e) { if (isHere()) toast(failedMsg('Não consegui ler o recibo.', e)); }
  finally { if (isHere()) { LF.lendoRecibo = false; renderSheet(); } }
}
export function createEnabled(d, f, rid, rec) {
  const ym = rec.competencia || ymFrom(rec.data);
  for (const n of (f.ligadosNovos || []).filter(x => x.sel && x.valor > 0)) {
    const r = d.recorrencias.find(x => x.tipo !== 'receita' && x.vinculo === rid && !x.fim && noAccent(x.descricao) === noAccent(n.descricao));
    if (r) {
      if (Math.abs((+r.valor || 0) - n.valor) < 0.005) continue;
      const m = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
      // o recibo traz o plano: se ele tinha sido apagado só deste mês, volta (senão o caixa não bate com o líquido)
      if (m) { m.valor = n.valor; if (m.pulado) { delete m.pulado; m.pago = !!rec.pago; } }
      else d.lancamentos.push(materialize(Object.assign({}, r, { valor: n.valor, data: rec.data, recorrencia: r.id, competencia: ym, pago: !!rec.pago, conta: rec.conta || r.conta, cartao: false })));
    } else {
      // Repete como o recebimento de que é descontada (o de todo ano, o de 3 em 3 meses)
      d.recorrencias.push(Object.assign({ id: 'r-' + uid(), tipo: 'despesa', descricao: n.descricao, valor: n.valor, categoria: n.categoria, conta: rec.conta || '', cartao: false,
        obs: '', dia: +String(rec.data).slice(8, 10) || 1, inicio: ym, fim: null, vinculo: rid }, repetition(recurringMonths(d.recorrencias.find(x => x.id === rid) || {}))));
    }
  }
}
export function clearDiscounts(f) {
  const parts = [], ids = new Set();
  const discounts = f.descontos.filter(x => +x.valor > 0).map(x => ({ id: x.id, descricao: (x.descricao || '').trim() || 'Desconto', modo: x.modo === 'pct' ? 'pct' : 'fixo',
    valor: x.modo === 'pct' ? Math.round(+x.valor * 1e4) / 1e4 : round2(x.valor), base: x.modo === 'pct' && ids.has(x.base) ? x.base : '', categoria: x.categoria || '' }));
  return { partes: parts, descontos: discounts };
}
function descRow(d) {
  const cat = catOf(d.categoria);
  return html`<div class="entry sub" data-a="lanc" data-id="${d.id}" role="button" tabindex="0">
    <span class="home" style="--c:${catColor(d)}">${(d.descricao || '?').slice(0, 1).toUpperCase()}</span>
    <span class="entry-m"><span class="entry-t"><b>${d.descricao}</b><span>${merge([cat?.nome || 'Sem categoria', ruleDesc(d), d.pago ? AT_SOURCE : 'na fonte'])}</span></span>
    <span class="entry-d"><b class="outgoing">− ${brl(d.valor)}</b></span></span></div>`;
}
function linkedRow(x) {
  const cat = catOf(x.categoria);
  return html`<div class="entry sub" data-a="lanc" data-id="${x.id}" role="button" tabindex="0">
    <span class="home" style="--c:${catColor(x)}">${(x.descricao || '?').slice(0, 1).toUpperCase()}</span>
    <span class="entry-m"><span class="entry-t"><b>${x.descricao}</b><span>${merge([cat?.nome || 'Sem categoria', x.recorrencia ? 'fixo' : '', x.pago ? 'já pago, descontado' : 'baixa junto'])}</span></span>
    <span class="entry-d"><b class="outgoing">− ${brl(+x.valor || 0)}</b></span></span></div>`;
}
export function discountsBlock(l, enabled = []) {
  const ds = discountsOf(l);
  const n = ds.length + enabled.length;
  if (!n) return '';
  const isOpen = S.ui.descAberto === l.id;
  const total = ds.reduce((s2, d) => s2 + d.valor, 0) + enabled.reduce((s2, x) => s2 + (+x.valor || 0), 0);
  return html`<button class="desc-tog${isOpen ? ' on' : ''}" data-a="desc-abrir" data-v="${l.id}" aria-expanded="${isOpen}">${ic('chev', 'ic-s')}<span>${n === 1 ? '1 desconto' : n + ' descontos'} · líquido ${brl(netOf(l) - enabled.reduce((s2, x) => s2 + (+x.valor || 0), 0))}</span><b>− ${brl(total)}</b></button>${
    isOpen ? html`<div class="desc-items">${ds.map(descRow)}${enabled.map(linkedRow)}</div>` : ''}`;
}
