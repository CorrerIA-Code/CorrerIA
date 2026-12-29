/* Mais: os bancos, o Caixa e os índices. */
import { ic } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { maisCab, maisLead } from "../components/search.js";
import { nomeCatBem, taxaBem } from "../core/constants.js";
import { nomeMes } from "../helpers/cash-math.js";
import { S } from "../core/state.js";
import { brl, corOk, fData, pct } from "../helpers/format.js";
import { partesHoje, valorHoje } from "../helpers/investments-math.js";
import { bankNames } from "../helpers/known-banks.js";
import { attrs, classes, emTexto, html, juntar, pedacos, valorVivo } from "../shared/lit.js";
import { FB } from "./bank-form.js";
import { cardFixos } from "./cash-categories.js";
import { bensOn } from "./house-goods.js";
import { cardOportunidades } from "./opportunities.js";
import { cardAVista } from "./purchase-simulator.js";
import { cardDicasMais } from "./saving-tips.js";

/* --------- Bancos */
export function maisBancos() {
  const d = S.d;
  // a tela já se chama Bancos: o quadro vai sem título, como as telas de uma coisa só do InventarIA
  let h = juntar(pedacos([maisCab('bank', 'Bancos'), maisLead('Quem tem conta em cada banco e os cartões, com fechamento e vencimento.')]));
  // O resto fica no Editar banco
  for (const b of d.bancos)
    h = juntar(h, html`<button class="banco-row" data-a="banco" data-id="${b.id}"><span class="ini" style="--c:${corOk(b.cor) || '#B5B9C2'}">${(b.nome || '?').slice(0, 1).toUpperCase()}</span>
      <div class="op-t"><b>${b.nome}</b></div>${ic('chev', 'chev')}</button>`);
  // O Novo banco só sem nenhum banco
  h = juntar(h, (!d.bancos.length) ? html`<button class="btn nova larga pe-banco" data-a="banco">${ic('plus')}Novo banco</button>` : '');
  // Os bancos sugeridos saíram daqui; ficam no Novo banco, embaixo do Nome (sugestoesBanco)
  return html`<section class="card" id="bancos">${h}</section>`;
}
// os bancos comuns que ainda não estão cadastrados: um toque põe o nome (e o código) no Novo banco
export function sugestoesBanco() {
  const tem = n => S.d.bancos.some(b => semAcento(b.nome || '') === semAcento(n));
  const sug = bankNames().filter(n => !tem(n)).slice(0, 10);
  return sug.length ? html`<div class="chips banco-sug" role="group" aria-label="Bancos comuns">${sug.map(n => { const on = semAcento(FB.nome || '') === semAcento(n);
    return html`<button type="button" class="chip${on ? ' on' : ''}" aria-pressed="${on}" data-a="b-sug" data-v="${n}">${ic('bank', 'ic-s')}${n}</button>`; })}</div>` : '';
}

/* --------- Caixa: fixos, categorias e dicas */
export function maisCaixa() {
  return cardFixos() || html`<section class="card" id="fixos">${maisCab('repeat', 'Fixos')}${maisLead('Ao lançar, escolha Repetir: Todo mês, Todo ano ou Outro.')}
    <button class="btn nova larga" data-a="fixo-novo">${ic('plus')}Novo fixo</button></section>`;
}

/* --------- Invest: índices de mercado */
export function maisInvest() {
  const I = S.d.indices;
  const quando = I.atualizado_em ? new Date(I.atualizado_em) : null;
  const st = I.erro ? ['erro', `${emTexto(I.erro)}. Usando os últimos valores.`]
    : I.fonte === 'manual' ? ['manual', `Valores digitados à mão${quando ? ' em ' + fData(quando) : ''}.`]
      : I.fonte === 'bcb' && quando ? ['', `Atualizado pelo Banco Central em ${fData(quando)} às ${quando.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}.`]
        : ['manual', `Valores de ${I.mes ? nomeMes(I.mes) : 'partida'}. Toque em Atualizar agora.`];
  return html`<section class="card" id="indices">${maisCab('trend', 'Índices de mercado')}
    ${maisLead('Toque num valor para mudar à mão.')}
    ${[['cdi', 'CDI', 'Taxa DI, ao ano'], ['selic', 'Selic', 'Meta do Copom, ao ano'], ['ipca', 'IPCA', 'Inflação dos últimos 12 meses'], ['tr', 'TR', 'Taxa referencial, ao mês (poupança)']].map(([k, n, s]) =>
      html`<button class="idx-row" data-a="indice" data-v="${k}"><div><b>${n}</b><span>${s}</span></div><span class="vl">${pct(+I[k] || 0)}%</span>${ic('chev', 'chev')}</button>`)}
    <div class="status ${st[0]}">${st[1]}</div>
    <button class="btn out pe-status" data-a="indices-atualizar">${ic('refresh')}Atualizar agora</button></section>${cardOportunidades()}${cardAVista()}${cardDicasMais()}`;
}
// perda de valor por ano, por categoria: vale para os bens do InventarIA e para os investimentos do tipo Bens (de terceiros, um carro…); em
// Configurações › Opções, depois de Investimentos
export function cardPerdaBens() {
  const catsInv = i => i.partes && i.partes.length ? i.partes.map(p => p.categoria) : [i.categoria_bem || 'outros'];
  const usadas = new Set([...S.d.investimentos.filter(i => i.tipo === 'bens').flatMap(catsInv),
    ...(bensOn() ? S.bens.categorias.map(c => c.id) : [])]);
  if (!usadas.size) return '';
  const valor = k => S.d.investimentos.filter(i => i.tipo === 'bens').reduce((a, i) => a + (i.partes && i.partes.length
      ? partesHoje(i).filter(p => p.categoria === k).reduce((x, p) => x + p.v, 0) : (i.categoria_bem || 'outros') === k ? valorHoje(i) : 0), 0)
    + (bensOn() ? (S.bens.categorias.find(c => c.id === k)?.hoje || 0) : 0);
  const cats = [...usadas].sort((a, b) => valor(b) - valor(a));
  // cada categoria perde ou valoriza (um imóvel, por exemplo) uma % por ano; gravado com sinal: negativa é valorizar
  const grows = k => (taxaBem(k) || S.bensSign[k] || 1) < 0;
  const dir = (k, v) => { const on = v < 0 === grows(k); return html`<button type="button" class="" data-a="bens-dir" data-k="${k}" data-v="${v}" ${classes({ on })} ${attrs({ 'aria-pressed': on })}>${ic(v < 0 ? 'trend' : 'minus', 'ic-s')}${v < 0 ? 'Valoriza' : 'Perde'}</button>`; };
  return html`<section class="card" id="perda-bens">${maisCab('sofa', 'Valor dos bens por ano')}
    ${maisLead('Quanto cada categoria perde ou valoriza por ano.')}
    <div class="bens-taxas">${cats.map(k => { const t = taxaBem(k), n = nomeCatBem(k); return html`<div class="bens-tx"><span>${n}<small>${brl(valor(k), 0)}</small></span>
      <span class="bens-ctl"><span class="seg tx-dir" role="group" aria-label="${n}: perde ou valoriza">${dir(k, 1)}${dir(k, -1)}</span>
      <span class="pref mini"><input data-bens-taxa="${k}" inputmode="decimal" .value=${valorVivo(String(Math.abs(t)).replace('.', ','))} aria-label="${grows(k) ? 'Valorização' : 'Perda'} por ano de ${n}, em %"><span>%</span></span></span></div>`; })}</div></section>`;
}
