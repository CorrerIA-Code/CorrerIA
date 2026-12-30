/* Mais: os bancos, o Caixa e os índices. */
import { ic } from "../components/date-field.js";
import { noAccent } from "../components/photos.js";
import { moreHeader, moreLead } from "../components/search.js";
import { assetCatName, assetRate } from "../core/constants.js";
import { monthName } from "../helpers/cash-math.js";
import { S } from "../core/state.js";
import { brl, colorOk, fData, pct } from "../helpers/format.js";
import { partsToday, todayValue } from "../helpers/investments-math.js";
import { bankNames } from "../helpers/known-banks.js";
import { attrs, classes, asText, html, doMerge, chunks, valorVivo } from "../shared/lit.js";
import { FB } from "./bank-form.js";
import { recurringCard } from "./cash-categories.js";
import { assetsOn } from "./house-goods.js";
import { opportunitiesCard } from "./opportunities.js";
import { cashPriceCard } from "./purchase-simulator.js";
import { moreTipsCard } from "./saving-tips.js";

/* --------- Bancos */
export function moreBanks() {
  const d = S.d;
  // a tela já se chama Bancos: o quadro vai sem título, como as telas de uma coisa só do InventarIA
  let h = doMerge(chunks([moreHeader('bank', 'Bancos'), moreLead('Quem tem conta em cada banco e os cartões, com fechamento e vencimento.')]));
  // O resto fica no Editar banco
  for (const b of d.bancos)
    h = doMerge(h, html`<button class="bank-row" data-a="banco" data-id="${b.id}"><span class="home" style="--c:${colorOk(b.cor) || '#B5B9C2'}">${(b.nome || '?').slice(0, 1).toUpperCase()}</span>
      <div class="op-t"><b>${b.nome}</b></div>${ic('chev', 'chev')}</button>`);
  // O Novo banco só sem nenhum banco
  h = doMerge(h, (!d.bancos.length) ? html`<button class="btn new-button is-wide footer-bank" data-a="banco">${ic('plus')}Novo banco</button>` : '');
  // Os bancos sugeridos saíram daqui; ficam no Novo banco, embaixo do Nome (bankSuggestions)
  return html`<section class="card" id="bancos">${h}</section>`;
}
// os bancos comuns que ainda não estão cadastrados: um toque põe o nome (e o código) no Novo banco
export function bankSuggestions() {
  const has = n => S.d.bancos.some(b => noAccent(b.nome || '') === noAccent(n));
  const sug = bankNames().filter(n => !has(n)).slice(0, 10);
  return sug.length ? html`<div class="chips bank-sug" role="group" aria-label="Bancos comuns">${sug.map(n => { const on = noAccent(FB.nome || '') === noAccent(n);
    return html`<button type="button" class="chip${on ? ' on' : ''}" aria-pressed="${on}" data-a="b-sug" data-v="${n}">${ic('bank', 'ic-s')}${n}</button>`; })}</div>` : '';
}

/* --------- Caixa: fixos, categorias e dicas */
export function moreCash() {
  return recurringCard() || html`<section class="card" id="fixos">${moreHeader('repeat', 'Fixos')}${moreLead('Ao lançar, escolha Repetir: Todo mês, Todo ano ou Outro.')}
    <button class="btn new-button is-wide" data-a="fixo-novo">${ic('plus')}Novo fixo</button></section>`;
}

/* --------- Invest: índices de mercado */
export function moreInvest() {
  const I = S.d.indices;
  const when = I.atualizado_em ? new Date(I.atualizado_em) : null;
  const st = I.erro ? ['error', `${asText(I.erro)}. Usando os últimos valores.`]
    : I.fonte === 'manual' ? ['manual', `Valores digitados à mão${when ? ' em ' + fData(when) : ''}.`]
      : I.fonte === 'bcb' && when ? ['', `Atualizado pelo Banco Central em ${fData(when)} às ${when.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}.`]
        : ['manual', `Valores de ${I.mes ? monthName(I.mes) : 'partida'}. Toque em Atualizar agora.`];
  return html`<section class="card" id="indices">${moreHeader('trend', 'Índices de mercado')}
    ${moreLead('Toque num valor para mudar à mão.')}
    ${[['cdi', 'CDI', 'Taxa DI, ao ano'], ['selic', 'Selic', 'Meta do Copom, ao ano'], ['ipca', 'IPCA', 'Inflação dos últimos 12 meses'], ['tr', 'TR', 'Taxa referencial, ao mês (poupança)']].map(([k, n, s]) =>
      html`<button class="idx-row" data-a="indice" data-v="${k}"><div><b>${n}</b><span>${s}</span></div><span class="vl">${pct(+I[k] || 0)}%</span>${ic('chev', 'chev')}</button>`)}
    <div class="status ${st[0]}">${st[1]}</div>
    <button class="btn out footer-status" data-a="indices-atualizar">${ic('refresh')}Atualizar agora</button></section>${opportunitiesCard()}${cashPriceCard()}${moreTipsCard()}`;
}
// perda de valor por ano, por categoria: vale para os bens do InventarIA e para os investimentos do tipo Bens (de terceiros, um carro…); em
// Configurações › Opções, depois de Investimentos
export function assetLossCard() {
  const catsInv = i => i.partes && i.partes.length ? i.partes.map(p => p.categoria) : [i.categoria_bem || 'outros'];
  const used = new Set([...S.d.investimentos.filter(i => i.tipo === 'bens').flatMap(catsInv),
    ...(assetsOn() ? S.bens.categorias.map(c => c.id) : [])]);
  if (!used.size) return '';
  const value = k => S.d.investimentos.filter(i => i.tipo === 'bens').reduce((a, i) => a + (i.partes && i.partes.length
      ? partsToday(i).filter(p => p.categoria === k).reduce((x, p) => x + p.v, 0) : (i.categoria_bem || 'outros') === k ? todayValue(i) : 0), 0)
    + (assetsOn() ? (S.bens.categorias.find(c => c.id === k)?.hoje || 0) : 0);
  const cats = [...used].sort((a, b) => value(b) - value(a));
  // cada categoria perde ou valoriza (um imóvel, por exemplo) uma % por ano; gravado com sinal: negativa é valorizar
  const grows = k => (assetRate(k) || S.bensSign[k] || 1) < 0;
  const dir = (k, v) => { const on = v < 0 === grows(k); return html`<button type="button" class="" data-a="bens-dir" data-k="${k}" data-v="${v}" ${classes({ on })} ${attrs({ 'aria-pressed': on })}>${ic(v < 0 ? 'trend' : 'minus', 'ic-s')}${v < 0 ? 'Valoriza' : 'Perde'}</button>`; };
  return html`<section class="card" id="perda-bens">${moreHeader('car', 'Valor dos bens por ano')}
    ${moreLead('Quanto cada categoria perde ou valoriza por ano.')}
    <div class="assets-rates">${cats.map(k => { const t = assetRate(k), n = assetCatName(k); return html`<div class="assets-tx"><span>${n}<small>${brl(value(k), 0)}</small></span>
      <span class="assets-ctl"><span class="seg tx-right" role="group" aria-label="${n}: perde ou valoriza">${dir(k, 1)}${dir(k, -1)}</span>
      <span class="prefix mini"><input data-bens-taxa="${k}" inputmode="decimal" .value=${valorVivo(String(Math.abs(t)).replace('.', ','))} aria-label="${grows(k) ? 'Valorização' : 'Perda'} por ano de ${n}, em %"><span>%</span></span></span></div>`; })}</div></section>`;
}
