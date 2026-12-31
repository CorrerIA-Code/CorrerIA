/* A quantidade de um papel da bolsa ou de um fundo com cota. O valor deles é a quantidade vezes a cotação, e cada cotação nova refaz a conta: quem põe
   ou tira dinheiro muda a quantidade junto, ou o dinheiro sumiria do investimento. A janela já vem com a conta pela última cotação, e a pessoa corrige
   pelo extrato. A mesma conta do services/investment_quantity.py. */
import { fieldLabel } from "../components/search.js";
import { PAPER_KINDS } from "../core/constants.js";
import { NF2, moneyNum } from "../helpers/format.js";
import { html, valorVivo } from "../shared/lit.js";

/** O valor deste investimento acompanha uma cotação que já chegou? */
export const followsQuote = inv => !!inv && +inv.cotacao?.preco > 0 && (PAPER_KINDS.includes(inv.tipo) ? !!inv.ticker : inv.tipo === 'fundo' && !!inv.cnpj);
const has = inv => +inv.qtd || 0;
const rounded = (n, inv) => { const p = inv.tipo === 'fundo' ? 1e8 : 1e6; return Math.max(0, Math.round(n * p) / p); };
const after = (inv, diff) => rounded(has(inv) + (+diff || 0) / inv.cotacao.preco, inv);

let typed = {}, wrong = new Set(); // {id do investimento: o que a pessoa escreveu}; os que ficaram sem quantidade
/** Uma janela que põe ou tira dinheiro abriu: nada escrito ainda. */
export function startQuantities() { typed = {}; wrong = new Set(); }
// um papel que a pessoa tem inteiro não fica com um pedaço por causa da conta; as cotas de um fundo, sim
const guess = (inv, diff) => { const n = after(inv, diff); return inv.tipo !== 'fundo' && Number.isInteger(has(inv)) ? Math.round(n) : Math.round(n * 1e4) / 1e4; };
/** Uma quantidade no campo: a guardada, com a vírgula; o que a pessoa escreveu, como está. */
export const quantityText = n => typeof n === 'string' ? n : n ? String(n).replace('.', ',') : '';
const shown = (inv, diff) => typed[inv.id] ?? quantityText(guess(inv, diff));

/** O campo da quantidade, depois de mudar diff reais. named: com o nome do investimento (numa janela com dois). */
export function quantityField(inv, diff, named) {
  if (!followsQuote(inv)) return '';
  const id = `inv-qty-${inv.id}`, fund = inv.tipo === 'fundo';
  return html`<div class="form-field">${fieldLabel('layers', `${fund ? 'Quantas cotas ficam' : 'Quantidade que fica'}${named ? ` em ${inv.nome}` : ''}`, id)}
    <input id="${id}" class="inp" data-qty="${inv.id}" inputmode="decimal" .value=${valorVivo(shown(inv, diff))} autocomplete="off">
    ${wrong.has(inv.id) ? html`<div class="msg-error">Coloque a quantidade.</div>` : ''}
    <div class="help-text">Antes: ${quantityText(has(inv)) || '0'}. A conta é pela última cotação, de R$ ${NF2.format(inv.cotacao.preco)}: confira no extrato.</div></div>`;
}
export function quantityTyped(el) { typed[el.dataset.qty] = el.value; }
/** O valor mudou enquanto a pessoa escreve: a conta acompanha, se ela não escreveu a quantidade. */
export function quantityMoved(inv, diff) {
  const el = followsQuote(inv) && typed[inv.id] === undefined && document.getElementById(`inv-qty-${inv.id}`);
  if (el) el.value = shown(inv, diff);
}
/** A quantidade que está na janela; undefined quando o investimento não acompanha a cotação. */
export const quantityOf = (inv, diff) => followsQuote(inv) ? rounded(moneyNum(shown(inv, diff)) || 0, inv) : undefined;
/** Falta a quantidade em algum? [[investimento, diff]] */
export function missingQuantity(pairs) {
  wrong = new Set(pairs.filter(([inv, diff]) => followsQuote(inv) && !quantityOf(inv, diff)).map(([inv]) => inv.id));
  return wrong.size > 0;
}

/** Muda a quantidade de quem teve o valor mudado em diff reais: para to ou, sem ela, pela última cotação. Devolve quanto ela andou. */
export function moveQuantity(inv, diff, to) {
  if (!followsQuote(inv)) return 0;
  const before = has(inv);
  inv.qtd = rounded(to ?? after(inv, diff), inv);
  return rounded(Math.abs(inv.qtd - before), inv) * Math.sign(inv.qtd - before);
}
/** Para onde a quantidade volta quando o aporte l, de v reais, sai do investimento: o que ele somou ou, sem isso anotado, pela última cotação. */
export const quantityBack = (inv, l) => l.aplicado_qtd == null ? undefined : has(inv) - l.aplicado_qtd;
