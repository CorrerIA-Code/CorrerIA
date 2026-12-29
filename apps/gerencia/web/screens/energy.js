/* A conta de luz. */
import { FALTA, faltaCartao, faltou } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { iaOn, linhaChave, maisCab, maisLead, rotuloCampo, tituloLinha } from "../components/search.js";
import { DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S, normalizar } from "../core/state.js";
import { numeroOutro, ymHoje } from "../helpers/cash-math.js";
import { brl } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { html, juntar, live, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { escolhaDias } from "./entry-form-parts.js";
import { aviso } from "./home.js";
import { nomeMesH } from "./salary-hours.js";
import { quemRecebe, subOpcoes } from "./settings.js";

/* Senhas dos PDFs: as faturas com senha (ex.: os dígitos do CPF) abrem sozinhas na leitura por IA. As senhas ficam
   no servidor, fora das exportações; a tela só vê o nome e o fim (••••45). */
// Cotações da B3 (a brapi): a chave da casa (só o fim volta para a tela), quando atualizou e o Atualizar agora: Conta de luz pelo consumo: os fixos
// saem dos dados de agora (S.d), não do S.energia, que é lido uma vez: um fixo criado depois de abrir as Configurações não aparecia. Os de despesa
// que valem neste mês ou depois (sem o que acabou), pelo nome; o escolhido fica, mesmo acabado.
function fixosDeLuz(escolhido) {
  const ym = ymHoje();
  return (S.d.recorrencias || []).filter(r => r.id && r.tipo !== 'receita' && (!(r.fim && r.fim < ym) || r.id === escolhido))
    .map(r => ({ id: r.id, nome: r.descricao || 'Fixo' })).sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'));
}
export function cardEnergia() {
  if (S.energia === undefined && !FALTA.has('energia')) carregarEnergia();
  const E = S.energia;
  let corpo;
  if (!E && FALTA.has('energia')) corpo = faltaCartao('energia');
  else if (!E) corpo = html`<p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:48%"></div><div class="skel-bar" style="width:84%"></div></div>`;
  else if (!E.disponivel) corpo = html`<div class="status manual">Só dentro do Home Assistant.</div>`;
  else {
    const op = (lista, v, vazio) => html`<option value="" .selected=${live(!v)}>${vazio}</option>${lista.map(x => html`<option value="${x.id}" .selected=${live(x.id === v)}>${x.nome}</option>`)}`;
    const u = E.ultimo, k = v => Number(v).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    const T = E.tarifa, R = S.enRasc || {};  // o que está sendo escrito e ainda não foi guardado não some num redesenho
    corpo = html`<div class="linha-sw"><div>${tituloLinha('zap', 'Atualizar o fixo pelo consumo')}<span>A conta de luz do mês acompanha o seu consumo até ser paga.</span></div>
        <button class="sw${E.ligado ? ' on' : ''}" data-a="en-ligar" role="switch" aria-checked="${!!E.ligado}" aria-label="Atualizar o fixo pelo consumo"></button></div>
      ${subOpcoes(html`<div class="campo">${rotuloCampo('repeat', 'Fixo (a conta de luz)', 'en-fixo')}<select class="inp" id="en-fixo" data-en="fixo">${op(fixosDeLuz(E.fixo), E.fixo, 'Escolha')}</select></div>
        <div class="campo">${rotuloCampo('zap', 'Medidor de energia', 'en-sensor')}<select class="inp" id="en-sensor" data-en="sensor">${op(E.medidores || [], E.sensor, (E.medidores || []).length ? 'Escolha' : 'Nenhum medidor no Home Assistant')}</select></div>
        <div class="en-2"><div class="campo">${rotuloCampo('wallet', 'Preço do kWh', 'en-preco')}<input class="inp" id="en-preco" data-en="preco" inputmode="decimal" autocomplete="off" placeholder="Ex.: 0,95" .value=${valorVivo(R.preco != null ? R.preco : E.preco ? String(E.preco).replace('.', ',') : '')}></div>
          <div class="campo">${rotuloCampo('percent', 'A mais (%)', 'en-extra')}<input class="inp" id="en-extra" data-en="extra" inputmode="decimal" autocomplete="off" placeholder="Ex.: 20" .value=${valorVivo(R.extra != null ? R.extra : E.extra ? String(E.extra).replace('.', ',') : '')}></div></div>
        ${iaOn() ? html`<div class="campo">${rotuloCampo('home', 'Cidade ou distribuidora', 'en-onde')}<input class="inp" id="en-onde" autocomplete="off" placeholder="Ex.: Campinas, SP" .value=${valorVivo(R.onde != null ? R.onde : E.onde || '')}></div>
          <button class="btn out" data-a="en-buscar" ?disabled=${S.enBuscando}>${ic('ia')}${S.enBuscando ? 'Buscando…' : 'Buscar o preço com IA'}</button>
          ${T ? html`<p class="nota" id="en-tarifa">${[T.distribuidora, T.bandeira && !E.bandeira ? 'bandeira ' + T.bandeira : '', T.como].filter(Boolean).join(' · ')}${T.fonte ? html` · ${site(T.fonte, 'fonte')}` : ''}. Confira com a sua conta.</p>` : ''}
          ${opcoesPrecoLuz()}`
        : html`<p class="nota">Da conta de luz: o total dividido pelos kWh.</p>`}`)}
      ${u ? html`<div class="en-conta" id="en-conta"><div><span>Até hoje (dia ${u.dia})</span><b id="en-atual">${brl(u.atual)}</b><small>${k(u.kwh)} kWh</small></div>
        <div><span>Projeção do mês</span><b id="en-proj">${brl(u.projetado)}</b><small>${k(u.kwh_projetado)} kWh</small></div></div>${u.pago ? html`<p class="nota">O fixo deste mês já está pago: o valor dele não muda.</p>` : ''}${E.ligado ? bandeiraLuz(E.bandeira) : ''}` : ''}
      ${E.erro ? html`<div class="status manual" id="en-erro">${E.erro}</div>` : ''}
      ${E.ligado ? html`<button class="btn out pe" data-a="en-atualizar">${ic('refresh')}Atualizar agora</button>` : ''}
      ${luzPorHorario(E, op)}`;
  }
  return html`<section class="card" id="energia">${maisCab('zap', 'Conta de luz')}
    ${maisLead('O consumo do mês de um medidor do Home Assistant vira o valor da conta de luz: o que já deu e a projeção.')}
    ${corpo}</section>`;
}
// A bandeira do mês, direto da ANEEL (sem IA)
const bandeiraLuz = b => b ? html`<p class="nota" id="en-bandeira">Bandeira de ${nomeMesH(b.mes)}: ${b.nome}, ${b.valor ? `${brl(Math.round(b.valor * 1e4) / 100)} a mais a cada 100 kWh` : 'sem custo a mais'}.</p>` : '';
// No Agora: a tarifa da distribuidora mudou, e a hora mais cara pode ter mudado junto
export function energyTariffAlerts() {
  const t = S.energyTariff;
  return t ? [aviso(1, { 'data-a': 'tab', 'data-v': 'mais', 'data-ancora': 'energia' }, 'terc', 'zap', `A tarifa da ${t.nome} mudou`, 'Confira a hora mais cara na conta de luz')] : [];
}
// A luz por horário (a tarifa branca) compensa? O servidor refaz os últimos meses com os preços da ANEEL (aneel.py); aqui, a chave, a distribuidora,
// a hora mais cara (3 horas seguidas; vem com a distribuidora) e a conta
const HORAS_CARAS = Array.from({ length: 13 }, (_, i) => 900 + i * 30);
const relogio = m => { const h = Math.floor(m / 60) % 24, x = m % 60; return `${h}h${x ? String(x).padStart(2, '0') : ''}`; };
function luzPorHorario(E, op) {
  const H = E.hora || {}, c = H.conta;
  let h = juntar(html`<div class="linha-sw en-hora"><div>${tituloLinha('clock', 'Comparar com a luz por horário')}<span>Diz se a casa pagaria menos na tarifa branca, que muda de preço conforme a hora.</span></div>
    <button class="sw${H.ligado ? ' on' : ''}" data-a="en-hora" role="switch" aria-checked="${!!H.ligado}" aria-label="Comparar com a luz por horário"></button></div>`);
  if (!H.ligado) return h;
  const reads = m => `${relogio(m)} às ${relogio(m + 180)}`, listDay = (H.lida || '').split('-').reverse().join('/');
  const horas = HORAS_CARAS.map(m => ({ id: String(m), nome: reads(m) }));
  h = juntar(h, subOpcoes(html`<div class="campo">${rotuloCampo('zap', 'Distribuidora', 'en-hora-de')}<select class="inp" id="en-hora-de" data-en="hora_de">${op(H.lista || [], H.de, 'Escolha')}</select></div>
    ${H.de ? html`<div class="campo">${rotuloCampo('clock', 'Hora mais cara', 'en-hora-ini')}<select class="inp" id="en-hora-ini" data-en="hora_ini">${op(horas, H.propria ? String(H.ini) : '', H.da_lista ? `${reads(H.da_lista)}, a da lista` : 'Escolha')}</select>
      <div class="ajuda">${H.da_lista ? html`De segunda a sexta. A lista é a da ${site(H.fonte, 'ANEEL')}, lida em ${listDay}: confira na sua conta de luz.` : 'Está na sua conta de luz ou no site da distribuidora.'}</div></div>` : ''}
    ${H.mudou ? html`<div class="status manual" id="en-hour-check">A tarifa mudou em ${H.mudou.split('-').reverse().join('/')}. Veja na conta de luz se a hora mais cara é a mesma.</div>
      <button class="btn out" data-a="en-hour-checked">${ic('check')}Já conferi</button>` : ''}
    ${E.sensor && E.preco ? '' : html`<div class="ajuda">Escolha também o medidor e o preço do kWh, aqui em cima.</div>`}`));
  if (c) {
    const dif = brl(Math.abs(c.hora - c.hoje)), ms = c.meses === 1 ? '1 mês' : `${c.meses} meses`;
    const diz = `${c.vale === 'sim' ? 'Compensa' : c.vale === 'nao' ? 'Não compensa' : 'Dá quase na mesma'}: ${dif} a ${c.hora < c.hoje ? 'menos' : 'mais'} em ${ms}.`;
    h = juntar(h, html`<div class="en-conta" id="en-hora-conta"><div><span>Tarifa de hoje</span><b>${brl(c.hoje)}</b><small>${ms} · ${Math.round(c.kwh).toLocaleString('pt-BR')} kWh</small></div>
        <div><span>Por horário</span><b>${brl(c.hora)}</b><small>${c.cara}% na hora mais cara</small></div></div>
      <div class="status${c.vale === 'sim' ? '' : ' manual'}" id="en-hora-diz">${diz}</div>${c.vale === 'sim' ? html`<p class="nota">Para mudar, peça à distribuidora. Quem tem a tarifa social não pode.</p>` : ''}`);
  }
  return juntar(h, H.erro ? html`<div class="status manual" id="en-hora-erro">${H.erro}</div>` : '');
}
// O A cada da busca sozinha (en_cada; o servidor busca na rotina) e, com ele, o Avisar no celular de quem recebe quando o preço do kWh muda
// (en_aviso, en_para)
const EN_CADA = [[0, 'Nunca'], [7, '7 dias'], [15, '15 dias'], [30, '30 dias']];
function opcoesPrecoLuz() {
  const a = S.d.ajustes, cada = numeroOutro(a.en_cada, 'dias');
  let h = juntar(html`<div class="campo en-cada">${rotuloCampo('refresh', 'Buscar o preço a cada')}${escolhaDias('en_cada', 'en-cada', EN_CADA, cada, 'Buscar o preço a cada')}</div>`);
  if (cada) {
    h = juntar(h, linhaChave('en_aviso', a.en_aviso === true, 'Avisar no celular', 'Avisa quando o preço do kWh muda.'));
    h = juntar(h, (a.en_aviso === true) ? subOpcoes(quemRecebe('en_para', true, 'energia')) : '');
  }
  return h;
}
function keepEnergy(r) {
  const H = r.hora || {};
  S.energia = r;
  S.energyTariff = H.mudou ? { nome: H.nome, desde: H.mudou } : null;
}
function carregarEnergia() {
  if (S.energiaPedido) return;
  S.energiaPedido = api.energia().then(r => { keepEnergy(r); S.luzFixo = r.ligado ? r.fixo || '' : ''; }, e => faltou('energia', e, carregarEnergia))
    .then(() => { S.energiaPedido = null; if (S.ui.maisTela === 'config') render(); });
}
export let enT = null, enPedido = null;
export function setEnT(v) { return (enT = v); }  // o campo que espera para ser guardado e o pedido a caminho (os testes esperam os dois)
export function energiaAcao(corpo, ok) {
  return enPedido = api.energiaMudar(corpo).then(r => { keepEnergy(r); S.luzFixo = r.ligado ? r.fixo || '' : ''; for (const k of Object.keys(corpo)) delete (S.enRasc || {})[k === 'buscar_preco' ? 'preco' : k]; if (ok) toast(r.erro || ok); if (!DEMO) return api.state().then(d => { S.d = normalizar(d); }); })
    .catch(e => { toast(e.message || 'Não deu certo.'); }).then(() => { S.enBuscando = false; render(); });
}
