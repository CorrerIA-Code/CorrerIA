/* A conta de luz. */
import { MISSING, missingCard, wasMissing } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { iaOn, keyRow, moreHeader, moreLead, fieldLabel, rowTitle } from "../components/search.js";
import { DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S, normalize } from "../core/state.js";
import { otherNumber, ymToday } from "../helpers/cash-math.js";
import { brl } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { html, doMerge, live, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { daysChoice } from "./entry-form-parts.js";
import { notice } from "./home.js";
import { monthNameH } from "./salary-hours.js";
import { whoGets, subOptions } from "./settings.js";

/* Senhas dos PDFs: as faturas com senha (ex.: os dígitos do CPF) abrem sozinhas na leitura por IA. As senhas ficam
   no servidor, fora das exportações; a tela só vê o nome e o fim (••••45). */
// Cotações da B3 (a brapi): a chave da casa (só o fim volta para a tela), quando atualizou e o Atualizar agora: Conta de luz pelo consumo: os fixos
// saem dos dados de agora (S.d), não do S.energia, que é lido uma vez: um fixo criado depois de abrir as Configurações não aparecia. Os de despesa
// que valem neste mês ou depois (sem o que acabou), pelo nome; o escolhido fica, mesmo acabado.
function electricityRecurrings(chosen) {
  const ym = ymToday();
  return (S.d.recorrencias || []).filter(r => r.id && r.tipo !== 'receita' && (!(r.fim && r.fim < ym) || r.id === chosen))
    .map(r => ({ id: r.id, nome: r.descricao || 'Fixo' })).sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'));
}
export function energyCard() {
  if (S.energia === undefined && !MISSING.has('energia')) loadEnergy();
  const E = S.energia;
  let body;
  if (!E && MISSING.has('energia')) body = missingCard('energia');
  else if (!E) body = html`<p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:48%"></div><div class="skel-bar" style="width:84%"></div></div>`;
  else if (!E.disponivel) body = html`<div class="status manual">Só dentro do Home Assistant.</div>`;
  else {
    const op = (itemList, v, empty) => html`<option value="" .selected=${live(!v)}>${empty}</option>${itemList.map(x => html`<option value="${x.id}" .selected=${live(x.id === v)}>${x.nome}</option>`)}`;
    const u = E.ultimo, k = v => Number(v).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    const T = E.tarifa, R = S.enRasc || {};  // o que está sendo escrito e ainda não foi guardado não some num redesenho
    body = html`<div class="line-sw"><div>${rowTitle('zap', 'Atualizar o fixo pelo consumo')}<span>A conta de luz do mês acompanha o seu consumo até ser paga.</span></div>
        <button class="sw${E.ligado ? ' on' : ''}" data-a="en-ligar" role="switch" aria-checked="${!!E.ligado}" aria-label="Atualizar o fixo pelo consumo"></button></div>
      ${subOptions(html`<div class="form-field">${fieldLabel('repeat', 'Fixo (a conta de luz)', 'energy-fixed')}<select class="inp" id="energy-fixed" data-en="fixo">${op(electricityRecurrings(E.fixo), E.fixo, 'Escolha')}</select></div>
        <div class="form-field">${fieldLabel('zap', 'Medidor de energia', 'energy-sensor')}<select class="inp" id="energy-sensor" data-en="sensor">${op(E.medidores || [], E.sensor, (E.medidores || []).length ? 'Escolha' : 'Nenhum medidor no Home Assistant')}</select></div>
        <div class="energy-2"><div class="form-field">${fieldLabel('wallet', 'Preço do kWh', 'en-preco')}<input class="inp" id="en-preco" data-en="preco" inputmode="decimal" autocomplete="off" placeholder="Ex.: 0,95" .value=${valorVivo(R.preco != null ? R.preco : E.preco ? String(E.preco).replace('.', ',') : '')}></div>
          <div class="form-field">${fieldLabel('percent', 'A mais (%)', 'en-extra')}<input class="inp" id="en-extra" data-en="extra" inputmode="decimal" autocomplete="off" placeholder="Ex.: 20" .value=${valorVivo(R.extra != null ? R.extra : E.extra ? String(E.extra).replace('.', ',') : '')}></div></div>
        ${iaOn() ? html`<div class="form-field">${fieldLabel('home', 'Cidade ou distribuidora', 'en-onde')}<input class="inp" id="en-onde" autocomplete="off" placeholder="Ex.: Campinas, SP" .value=${valorVivo(R.onde != null ? R.onde : E.onde || '')}></div>
          <button class="btn out" data-a="en-buscar" ?disabled=${S.enBuscando}>${ic('ia')}${S.enBuscando ? 'Buscando…' : 'Buscar o preço com IA'}</button>
          ${T ? html`<p class="note-text" id="energy-tariff">${[T.distribuidora, T.bandeira && !E.bandeira ? 'bandeira ' + T.bandeira : '', T.como].filter(Boolean).join(' · ')}${T.fonte ? html` · ${site(T.fonte, 'fonte')}` : ''}. Confira com a sua conta.</p>` : ''}
          ${electricityPriceOptions()}`
        : html`<p class="note-text">Da conta de luz: o total dividido pelos kWh.</p>`}`)}
      ${u && E.ligado ? html`<div class="energy-account" id="energy-account"><div><span>Até hoje (dia ${u.dia})</span><b id="energy-current">${brl(u.atual)}</b><small>${k(u.kwh)} kWh</small></div>
        <div><span>Projeção do mês</span><b id="energy-proj">${brl(u.projetado)}</b><small>${k(u.kwh_projetado)} kWh</small></div></div>${u.pago ? html`<p class="note-text">O fixo deste mês já está pago: o valor dele não muda.</p>` : ''}${electricityFlag(E.bandeira)}` : ''}
      ${E.erro && E.ligado ? html`<div class="status manual" id="energy-error">${E.erro}</div>` : ''}
      ${E.ligado ? html`<button class="btn out footer" data-a="en-atualizar">${ic('refresh')}Atualizar agora</button>` : ''}
      ${electricityBySchedule(E, op)}`;
  }
  return html`<section class="card" id="energia">${moreHeader('zap', 'Conta de luz')}
    ${moreLead('O consumo do mês de um medidor do Home Assistant vira o valor da conta de luz: o que já deu e a projeção.')}
    ${body}</section>`;
}
// A bandeira do mês, direto da ANEEL (sem IA)
const electricityFlag = b => b ? html`<p class="note-text" id="energy-flag">Bandeira de ${monthNameH(b.mes)}: ${b.nome}, ${b.valor ? `${brl(Math.round(b.valor * 1e4) / 100)} a mais a cada 100 kWh` : 'sem custo a mais'}.</p>` : '';
// No Agora: a tarifa da distribuidora mudou, e a hora mais cara pode ter mudado junto
export function energyTariffAlerts() {
  const t = S.energyTariff;
  return t ? [notice(1, { 'data-a': 'tab', 'data-v': 'mais', 'data-ancora': 'energia' }, 'third', 'zap', `A tarifa da ${t.nome} mudou`, 'Confira a hora mais cara na conta de luz')] : [];
}
// A luz por horário (a tarifa branca) compensa? O servidor refaz os últimos meses com os preços da ANEEL (aneel.py); aqui, a chave, a distribuidora,
// a hora mais cara (vem com a distribuidora, e quanto ela dura, da tabela) e a conta
const PRICEY_HOURS = Array.from({ length: 13 }, (_, i) => 900 + i * 30);
const clock = m => { const h = Math.floor(m / 60) % 24, x = m % 60; return `${h}h${x ? String(x).padStart(2, '0') : ''}`; };
function electricityBySchedule(E, op) {
  const H = E.hora || {}, c = H.conta;
  let h = doMerge(html`<div class="line-sw energy-time"><div>${rowTitle('clock', 'Comparar com a luz por horário')}<span>Diz se a casa pagaria menos na tarifa branca, que muda de preço conforme a hora.</span></div>
    <button class="sw${H.ligado ? ' on' : ''}" data-a="en-hora" role="switch" aria-checked="${!!H.ligado}" aria-label="Comparar com a luz por horário"></button></div>`);
  if (!H.ligado) return h;
  const reads = m => `${clock(m)} às ${clock(m + H.dura)}`, listDay = (H.lida || '').split('-').reverse().join('/');
  const hourList = PRICEY_HOURS.map(m => ({ id: String(m), nome: reads(m) }));
  h = doMerge(h, subOptions(html`<div class="form-field">${fieldLabel('zap', 'Distribuidora', 'energy-time-from')}<select class="inp" id="energy-time-from" data-en="hora_de">${op(H.lista || [], H.de, 'Escolha')}</select></div>
    ${H.de ? html`<div class="form-field">${fieldLabel('clock', 'Hora mais cara', 'energy-time-ini')}<select class="inp" id="energy-time-ini" data-en="hora_ini">${op(hourList, H.propria ? String(H.ini) : '', H.da_lista ? `${reads(H.da_lista)}, a da lista` : 'Escolha')}</select>
      <div class="help-text">${H.da_lista ? html`De segunda a sexta. A lista é a da ${site(H.fonte, 'ANEEL')}, lida em ${listDay}: confira na sua conta de luz.` : 'Está na sua conta de luz ou no site da distribuidora.'}</div></div>` : ''}
    ${H.mudou ? html`<div class="status manual" id="energy-hour-check">A tarifa mudou em ${H.mudou.split('-').reverse().join('/')}. Veja na conta de luz se a hora mais cara é a mesma.</div>
      <button class="btn out" data-a="en-hour-checked">${ic('check')}Já conferi</button>` : ''}
    ${E.sensor && E.preco ? '' : html`<div class="help-text">Escolha também o medidor e o preço do kWh, aqui em cima.</div>`}`));
  if (c) {
    const diff = brl(Math.abs(c.hora - c.hoje)), ms = c.meses === 1 ? '1 mês' : `${c.meses} meses`;
    const says = `${c.vale === 'sim' ? 'Compensa' : c.vale === 'nao' ? 'Não compensa' : 'Dá quase na mesma'}: ${diff} a ${c.hora < c.hoje ? 'menos' : 'mais'} em ${ms}.`;
    h = doMerge(h, html`<div class="energy-account" id="energy-time-account"><div><span>Tarifa de hoje</span><b>${brl(c.hoje)}</b><small>${ms} · ${Math.round(c.kwh).toLocaleString('pt-BR')} kWh</small></div>
        <div><span>Por horário</span><b>${brl(c.hora)}</b><small>${c.cara}% na hora mais cara</small></div></div>
      <div class="status${c.vale === 'sim' ? '' : ' manual'}" id="energy-time-says">${says}</div>${c.vale === 'sim' ? html`<p class="note-text">Para mudar, peça à distribuidora. Quem tem a tarifa social não pode.</p>` : ''}`);
  }
  return doMerge(h, H.erro ? html`<div class="status manual" id="energy-time-error">${H.erro}</div>` : '');
}
// O A cada da busca sozinha (en_cada; o servidor busca na rotina) e, com ele, o Avisar no celular de quem recebe quando o preço do kWh muda
// (en_aviso, en_para)
const EN_EVERY = [[0, 'Nunca'], [7, '7 dias'], [15, '15 dias'], [30, '30 dias']];
function electricityPriceOptions() {
  const a = S.d.ajustes, each = otherNumber(a.en_cada, 'dias');
  let h = doMerge(html`<div class="form-field energy-every">${fieldLabel('refresh', 'Buscar o preço a cada')}${daysChoice('en_cada', 'en-cada', EN_EVERY, each, 'Buscar o preço a cada')}</div>`);
  if (each) {
    h = doMerge(h, keyRow('en_aviso', a.en_aviso === true, 'Avisar no celular', 'Avisa quando o preço do kWh muda.'));
    h = doMerge(h, (a.en_aviso === true) ? subOptions(whoGets('en_para', true, 'energia')) : '');
  }
  return h;
}
function keepEnergy(r) {
  const H = r.hora || {};
  S.energia = r;
  S.energyTariff = H.mudou ? { nome: H.nome, desde: H.mudou } : null;
}
function loadEnergy() {
  if (S.energiaPedido) return;
  S.energiaPedido = api.energia().then(r => { keepEnergy(r); S.luzFixo = r.ligado ? r.fixo || '' : ''; }, e => wasMissing('energia', e, loadEnergy))
    .then(() => { S.energiaPedido = null; if (S.ui.maisTela === 'config') render(); });
}
export let enT = null, enRequest = null;
export function setEnT(v) { return (enT = v); }  // o campo que espera para ser guardado e o pedido a caminho (os testes esperam os dois)
export function energyAction(body, ok) {
  return enRequest = api.changeEnergy(body).then(r => { keepEnergy(r); S.luzFixo = r.ligado ? r.fixo || '' : ''; for (const k of Object.keys(body)) delete (S.enRasc || {})[k === 'buscar_preco' ? 'preco' : k]; if (ok) toast(r.erro || ok); if (!DEMO) return api.state().then(d => { S.d = normalize(d); }); })
    .catch(e => { toast(e.message || 'Não deu certo.'); }).then(() => { S.enBuscando = false; render(); });
}
