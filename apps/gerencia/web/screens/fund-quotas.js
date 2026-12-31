/* A cota dos fundos de investimento, pela CVM: o cartão das Integrações e, no investimento do tipo Fundo, a procura do fundo e quantas cotas. */
import { MISSING, missingCard, wasMissing } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { keyRow, moreHeader, fieldLabel } from "../components/search.js";
import { TOP_SHEET, renderSheet } from "../components/sheet.js";
import { $ } from "../core/constants.js";
import { render } from "../core/render.js";
import { api, freshState } from "../core/save.js";
import { site } from "../shared/ai-usage.js";
import { S } from "../core/state.js";
import { KEYS_SOLO } from "../core/theme.js";
import { fData, pData, moneyNum, plural } from "../helpers/format.js";
import { manages } from "../shared/home-assistant.js";
import { draw, html, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { round2 } from "./entry-form-parts.js";
import { F, buildInvForm } from "./investment-form.js";
import { quantityText } from "./investment-quantity.js";

const TYPING_PAUSE = 350;
const NF_QUOTA = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 6 });
const isOn = () => !!(S.fundos && S.fundos.ligado);
const cnpjText = c => String(c).replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, '$1.$2.$3/$4-$5');
const quantity = v => { const n = typeof v === 'string' ? moneyNum(v) : +v; return n > 0 && n < 1e12 ? Math.round(n * 1e8) / 1e8 : 0; };
/* A CVM parou de mandar a cota: onde a pessoa vê o fundo */
const elsewhere = () => html`no app de onde você investe ou na ${site(S.fundos.consulta, 'consulta da CVM')}`;
const stoppedOf = f => ((S.fundos && S.fundos.paradas) || []).find(x => x.chave === [f.cnpj, f.subclasse].filter(Boolean).join('/'));
const sameFund = (a, b) => !!a && a.cnpj === b.cnpj && (a.subclasse || '') === (b.subclasse || '');

export function cardFundos() {
  if (S.fundos === undefined && !MISSING.has('fundos')) carregarFundos();
  const s = S.fundos, admin = manages();
  let body;
  if (!s) body = missingCard('fundos') || html`<div class="status manual">Carregando…</div>`;
  else {
    const missing = (s.sem_cota || []).join(', '), stopped = s.paradas || [];
    body = html`${admin ? keyRow('fundos', s.ligado, 'Acompanhar a cota', html`O valor passa a ser as suas cotas vezes a cota do dia, que a ${site('https://dados.cvm.gov.br/dataset/fi-doc-inf_diario', 'CVM')} publica com alguns dias de atraso.`, 'fun-on') : html`<div class="status manual">${s.ligado ? 'Ligado' : 'Desligado'}</div>`}
      ${s.ligado ? html`<div class="status${s.erro || missing || stopped.length ? ' manual' : ''}" id="fun-status"><span>${s.fundos ? (s.fundos === 1 ? '1 fundo' : s.fundos + ' fundos') + (s.dia ? ' · cota de ' + fData(pData(s.dia)) : '') : 'Nenhum fundo escolhido: abra um investimento do tipo Fundo e procure o seu.'}${missing ? html`<br>Sem cota na CVM: ${missing}. Se o fundo tem subclasses, escolha a sua.` : ''}${stopped.map(x => html`<br>${x.nome}: há ${plural(x.dias, 'dia útil', 'dias úteis')} sem cota nova. A última é de ${fData(pData(x.em))}.`)}${stopped.length ? html`<br>Veja o valor de hoje ${elsewhere()}.` : ''}${s.erro ? html`<br>${s.erro}` : ''}</span></div>
      <button class="btn out footer" data-a="fun-atualizar" ?disabled=${!s.fundos || !!S.fundosBusca}>${ic('refresh')}Atualizar agora</button>` : ''}
      ${admin ? '' : KEYS_SOLO}`;
  }
  return html`<section class="card" id="fundos">${moreHeader('layers', 'Cota dos fundos')}${body}</section>`;
}
export function carregarFundos() {
  if (S.fundosPedido) return;
  S.fundosPedido = api.fundos().then(r => { S.fundos = r; }, e => wasMissing('fundos', e, carregarFundos)).then(() => {
    S.fundosPedido = null;
    if (S.ui.maisTela === 'config') render();
    if (F && F.tipo === 'fundo' && $('#f-value')) renderSheet();
  });
}
export function fundosAcao(change, done) {
  if (S.fundosBusca) return Promise.resolve();
  S.fundosBusca = true; render();
  return api.fundosMudar(change).then(r => { S.fundos = r; toast(r.erro || done(r)); return freshState(() => TOP_SHEET.montar === buildInvForm && !F.id); })
    .catch(e => toast(e.message)).then(() => { S.fundosBusca = false; render(); });
}
export const quotaToast = r => r.dia ? 'Cota de ' + fData(pData(r.dia)) : 'A CVM não tem a cota desse fundo';

/* --------- no investimento */
let QUERY = null; // {form: a janela em que se procura, text, timer, found: null | {itens, mais} | {erro}}
export function fundField(f, error) {
  if (S.fundos === undefined && !MISSING.has('fundos')) carregarFundos();
  if (!isOn()) return '';
  if (QUERY && QUERY.form !== f) QUERY = null;
  const kept = f.original && sameFund(f.original, f) && f.original.cotacao;
  const stopped = kept && kept.preco && stoppedOf(f.original);
  const hint = stopped ? html`Cota de R$ ${NF_QUOTA.format(kept.preco)} em ${fData(pData(kept.em))}. A CVM está há ${plural(stopped.dias, 'dia útil', 'dias úteis')} sem uma nova: veja o valor de hoje ${elsewhere()}.`
    : kept && kept.preco ? `Cota de R$ ${NF_QUOTA.format(kept.preco)} em ${fData(pData(kept.em))}. O valor acompanha a cota.` : 'O valor entra quando a cota da CVM chegar.';
  return html`<div class="form-field" id="f-backdrop">${f.cnpj ? html`${fieldLabel('bank', 'Fundo na CVM')}
      <div class="backdrop-current"><span><b>${f.fundo || 'Fundo'}</b><small>${cnpjText(f.cnpj)}</small></span><button type="button" class="link" data-a="f-fundo-trocar">${ic('swap', 'ic-s')}Trocar</button></div>
      ${fieldLabel('layers', 'Quantas cotas', 'f-quantity')}<input id="f-quantity" class="inp" data-f="qtd" inputmode="decimal" .value=${valorVivo(quantityText(f.qtd))} placeholder="Como no extrato" autocomplete="off">
      ${error || ''}<div class="help-text">${hint}</div>`
    : html`${fieldLabel('bank', 'Fundo na CVM', 'f-fundoq')}<input id="f-fundoq" class="inp" data-fundoq .value=${valorVivo(QUERY ? QUERY.text : '')} placeholder="Nome ou CNPJ, como no extrato" autocomplete="off" spellcheck="false" enterkeyhint="search">
      <div id="f-backdrop-list" ${renderInto(foundList())}></div>
      <div class="help-text">Com o fundo e quantas cotas, o valor se atualiza sozinho.</div>`}</div>`;
}
function foundList() {
  const r = QUERY && QUERY.found;
  if (!QUERY || QUERY.text.trim().length < 3) return '';
  if (!r) return html`<div class="help-text" role="status">Procurando…</div>`;
  if (r.erro) return html`<div class="msg-error">${r.erro}</div>`;
  if (!r.itens.length) return html`<div class="help-text" role="status">Nenhum fundo assim. Tente menos palavras ou o CNPJ.</div>`;
  return html`<div class="sug-box backdrop-ops">${r.itens.map((x, i) => html`<button type="button" class="backdrop-op" data-a="f-fundo" data-v="${i}"><b>${x.nome}</b><small>${cnpjText(x.cnpj)}</small></button>`)}</div>
    ${r.mais ? html`<div class="help-text">Há mais fundos: escreva outra palavra.</div>` : ''}`;
}
const paintList = () => { const el = $('#f-backdrop-list'); if (el) draw(foundList(), el); };
export function fundTyped(text) {
  if (QUERY) clearTimeout(QUERY.timer);
  const q = QUERY = { form: F, text, found: null };
  paintList();
  if (text.trim().length < 3) return;
  q.timer = setTimeout(() => api.fundosMudar({ procurar: text.trim() }).then(r => { q.found = r; }, e => { q.found = { erro: e.message }; }).then(() => { if (QUERY === q) paintList(); }), TYPING_PAUSE);
}
export function pickFund(index) {
  const x = QUERY && QUERY.found && QUERY.found.itens[index];
  if (!x) return;
  Object.assign(F, { cnpj: x.cnpj, subclasse: x.subclasse || '', fundo: x.nome });
  QUERY = null;
  renderSheet();
  const n = $('#f-quantity'); if (n) n.focus();
}
export function changeFund() {
  Object.assign(F, { cnpj: '', subclasse: '', fundo: '' });
  delete F.erros.fundo;
  QUERY = null;
  renderSheet();
  const q = $('#f-fundoq'); if (q) q.focus();
}
/* O que gravar no investimento. Com a cota já conhecida, o valor sai na hora, com o dia dela; desligado, os campos ficam como estavam. */
export function fundToSave(f) {
  if (f.tipo !== 'fundo' || !f.cnpj) return { fields: {} };
  const qtyCount = quantity(f.qtd);
  if (!qtyCount) return isOn() ? { fields: {}, error: 'Coloque quantas cotas.' } : { fields: {} };
  const fields = { cnpj: f.cnpj, subclasse: f.subclasse || '', fundo: f.fundo || '', qtd: qtyCount };
  const kept = sameFund(f.original, f) && f.original.cotacao;
  if (!isOn() || !kept || !kept.preco) return { fields, search: isOn() };
  return { fields: { ...fields, cotacao: kept, valor: round2(qtyCount * kept.preco), data_valor: kept.em } };
}
