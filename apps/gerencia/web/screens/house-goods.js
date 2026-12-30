/* Os bens da casa, do InventarIA, e os outros apps. */
import { jsonOk, askFor, whenToReturn } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { noAccent } from "../components/photos.js";
import { iaOn, keyRow, moreHeader, moreLead, moreSection } from "../components/search.js";
import { TOP_SHEET, renderSheet } from "../components/sheet.js";
import { DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S, normalize } from "../core/state.js";
import { addYm, accounts, ymToday } from "../helpers/cash-math.js";
import { brl, fData, today, iso, pData, pct, plural } from "../helpers/format.js";
import { asText, html } from "../shared/lit.js";
import { loadEmails, pendingOn } from "./bill-emails.js";
import { one1 } from "./charts.js";
import { round2 } from "./entry-form-parts.js";
import { assetsIn } from "./investments-charts.js";
import { urlDomain, bankPages } from "./opportunities.js";

/* ------------------------------------------------------------------ outros apps */
/* --------- bens da casa, do InventarIA: somam no patrimônio e perdem valor por categoria */
export const assetsOn = () => S.d.ajustes.bens !== false && !!(S.bens && S.bens.ok && S.bens.n);
// Com o InventarIA instalado e sem resposta, nem uma leitura de antes, o patrimônio diz que os bens ficaram de fora (a frase do frase_aviso do
// house_goods.py, a das ferramentas)
const NO_ASSETS = 'Sem os bens da casa: o InventarIA não respondeu.';
export const noAssetsNotice = () => S.d.ajustes.bens !== false && S.bens && S.bens.fora ? html`<div class="status manual">${NO_ASSETS}</div>` : '';
// até ele responder, a tela à vista pergunta de novo a cada minuto; escondida ou com uma janela aberta, espera
let ASSETS_T = null;
const missingAssets = () => !!(S.bens && (S.bens.fora || S.bens.aviso));
function assetsAgain() {
  clearTimeout(ASSETS_T);
  if (missingAssets()) ASSETS_T = setTimeout(() => document.hidden || TOP_SHEET ? assetsAgain() : loadAssets(), 60000);
}
export function loadAssets(force) {
  if (S.d.ajustes.bens === false) { S.bens = null; return; }
  const before = S.bens;
  if (force) { S.bens = null; render(); if (TOP_SHEET) renderSheet(); }
  (force ? api.assetsRefresh() : api.bens()).then(r => {
    if (JSON.stringify(r) === JSON.stringify(S.bens) || (missingAssets() && TOP_SHEET && TOP_SHEET.montar !== buildAssets)) return;
    S.bens = r;
    if (!TOP_SHEET || TOP_SHEET.montar === buildAssets) { if (TOP_SHEET) renderSheet(); render(); }
  })
    .catch(e => {
      const reason = e.semRede ? e.curto : e.message;
      S.bens = before && before.ok ? { ...before, aviso: reason } : { ...(before && before.fora && { fora: true }), ok: false, motivo: reason };  // Os bens não saem do Patrimônio
      if (e.semRede) whenToReturn('bens', () => loadAssets());
      if (TOP_SHEET && TOP_SHEET.montar === buildAssets) renderSheet(); else if (!TOP_SHEET && moreSection() === 'config') render();
    }).finally(assetsAgain);
}
// Sem resposta, valem os bens da última leitura, com o dia dela
const assetsNotice = b => b.aviso ? html`<div class="status manual">${b.aviso} Valores de ${fData(pData(b.lido_em))}.</div>` : '';
export function theAssetsCard(a) {
  const b = S.bens, on = a.bens !== false;
  let rest = '';
  // sem itens com valor no InventarIA, o Valor dos bens por ano (Configurações › Opções) não tem as categorias dele
  if (on) rest = !b ? html`<div class="status manual">Procurando o InventarIA…</div>`
    : !b.ok ? html`<div class="status manual">${b.motivo || 'O InventarIA não respondeu.'}</div>
    <button class="btn out" data-a="bens-atualizar">${ic('refresh')}Tentar de novo</button>`
    : html`${assetsOn() ? html`<p class="nota antes">Quanto cada categoria perde ou valoriza por ano fica em <button class="link-in" data-a="tab" data-v="mais" data-ancora="perda-bens">Opções</button>.</p>` : ''}
    ${assetsNotice(b)}<button class="btn out" data-a="bens-atualizar">${ic('refresh')}Atualizar do InventarIA</button>`;
  return html`<section class="card" id="bens">${moreHeader('car', 'Bens no InventarIA')}
    ${moreLead('Os valores dos itens do InventarIA, somados no patrimônio.')}
    ${keyRow('bens', on, 'Somar os bens', on && b && b.ok ? `${brl(b.hoje, 0)} em ${plural(b.n, 'item', 'itens')} do InventarIA no patrimônio.` : 'Os itens do InventarIA entram no patrimônio, ao lado dos investimentos.')}${rest}</section>`;
}
export function buildAssets() {
  const b = S.bens;
  if (!b || !b.ok) return { titulo: 'Bens da casa', corpo: html`<div class="status manual">${(b && b.motivo) || 'Procurando o InventarIA…'}</div>` };
  const row = (n, sub, v) => html`<div class="bens-l"><span><b>${n}</b><small>${sub}</small></span><b>${brl(v, 0)}</b></div>`;
  return {
    titulo: 'Bens da casa',
    corpo: html`${assetsNotice(b)}<div class="stat-duo rente"><div><span>Hoje</span><b>${brl(b.hoje, 0)}</b><small>registrado ${brl(b.registrado, 0)}</small></div>
        <div><span>${b.perde_ano < 0 ? 'Valorizam por ano' : 'Perdem por ano'}</span><b>${brl(Math.abs(b.perde_ano), 0)}</b></div></div>
      <div class="bens-evo">${[1, 5, 10].map(a => html`<div><span>Em ${a === 1 ? '1 ano' : a + ' anos'}</span><b>${brl(assetsIn(a * 12), 0)}</b></div>`)}</div>
      <h3 class="ia-sec">Por categoria</h3>${b.categorias.map(c => row(c.nome, `${plural(c.n, 'item', 'itens')} · ${c.taxa > 0 ? `−${pct(c.taxa)}% ao ano` : c.taxa < 0 ? `+${pct(-c.taxa)}% ao ano` : 'mantém o valor'}`, c.hoje))}
      <h3 class="ia-sec">Por cômodo</h3>${b.comodos.map(c => row(c.nome, plural(c.n, 'item', 'itens'), c.hoje))}
      <p class="nota">O valor de hoje dos bens do InventarIA. Mude em Configurações › Opções quanto cada categoria perde ou ganha por ano.</p>`,
    // O X, o toque fora e o Voltar fecham
    pe: html`<button class="btn pri" data-a="bens-atualizar">${ic('refresh', 'ic-s')}Atualizar</button>`,
  };
}
// prévia: bens inventados (nenhum dado real)
// a prévia: taxas inventadas do Tesouro Direto e, para cada banco com página de ofertas, três ofertas do Banco Sol (inventado)
export function oportDemo() {
  const t = (name, indexer, rate, dueDate) => ({ id: 'td:' + noAccent(name).replace(/[^a-z0-9]+/g, '-'), nome: name, origem: 'tesouro', fonte: 'Tesouro Direto', produto: 'tesouro',
    indexador: indexer, taxa: rate, vencimento: dueDate, liquidez: 'diaria', minimo: 0 });
  const titleList = [t('Tesouro Selic 2031', 'selic_mais', 0.09, '2031-03-01'), t('Tesouro Reserva 2036', 'selic_mais', 0, '2036-01-01'),
    t('Tesouro Prefixado 2029', 'pre', 13.42, '2029-01-01'), t('Tesouro Prefixado 2032', 'pre', 13.71, '2032-01-01'),
    t('Tesouro IPCA+ 2032', 'ipca_mais', 7.04, '2032-08-15'), t('Tesouro IPCA+ 2040', 'ipca_mais', 6.88, '2040-08-15'), t('Tesouro IPCA+ com Juros Semestrais 2045', 'ipca_mais', 6.81, '2045-05-15')];
  const offers = [];
  const pages = bankPages().paginas.map(({ banco: bank, url }, k) => {
    const domain = urlDomain(url);
    offers.push({ id: 'of:demo' + k + 'a', nome: 'CDB Banco Sol', origem: 'pagina', fonte: domain, url, produto: 'cdb', emissor: 'Banco Sol', indexador: 'cdi_pct', taxa: 118, vencimento: '2028-11-06', liquidez: 'vencimento', minimo: 1000 },
      { id: 'of:demo' + k + 'b', nome: 'LCA Banco Sol', origem: 'pagina', fonte: domain, url, produto: 'lca', emissor: 'Banco Sol', indexador: 'cdi_pct', taxa: 94, vencimento: '2027-11-08', liquidez: 'vencimento', minimo: 1000 },
      { id: 'of:demo' + k + 'c', nome: 'Caixinha (Banco Sol)', origem: 'pagina', fonte: domain, url, produto: 'conta', emissor: 'Banco Sol', condicao: 'clientes Sol Mais', indexador: 'cdi_pct', taxa: 112, vencimento: '', liquidez: 'diaria', minimo: 0 });
    return { banco: bank, url, dominio: domain, status: 'ok', ofertas: 3, em: new Date().toISOString() };
  });
  return { titulos: titleList, ofertas: iaOn() ? offers : [], paginas: iaOn() ? pages : [], tesouro: { dia: iso(today()), em: new Date().toISOString(), erro: null, fonte: 'investir' }, conferindo: false, atualizado: new Date().toISOString() };
}
// Na prévia, o uso do limite dos cartões dos últimos meses (inventado)
export function cardsUsageDemo() {
  const months = {}, cs = accounts().filter(c => c.cartao && +c.limite > 0);
  [31.5, 38.2, 44.9, 52.4, 61.8].forEach((p, i) => { const m = addYm(ymToday(), i - 5); months[m] = {}; cs.forEach((c, k) => { months[m][c.id] = one1(p * (1 - k * 0.3)); }); });
  return { meses: months };
}
export function assetsDemo() {
  const cats = [['eletronicos', 'Eletrônicos', 20, 14200, 6], ['moveis', 'Móveis', 10, 18600, 9], ['cozinha', 'Cozinha e bar', 10, 5400, 12], ['decoracao', 'Decoração e arte', 5, 3900, 7]];
  const tx = S.d.ajustes.bens_taxas || {};
  const categories = cats.map(([id, name, t, v, n]) => { const rate = tx[id] != null ? +tx[id] : t; return { id, nome: name, taxa: rate, registrado: v, hoje: round2(v * Math.pow(1 - rate / 100, 1.4)), n }; });
  const todayT = categories.reduce((a, c) => a + c.hoje, 0);
  return { ok: true, hoje: round2(todayT), registrado: cats.reduce((a, c) => a + c[3], 0), perde_ano: round2(categories.reduce((a, c) => a + c.hoje * c.taxa / 100, 0)), n: cats.reduce((a, c) => a + c[4], 0),
    categorias: categories, comodos: [{ id: 'sala', nome: 'Sala', hoje: round2(todayT * 0.45), n: 14 }, { id: 'cozinha', nome: 'Cozinha', hoje: round2(todayT * 0.25), n: 12 }, { id: 'quarto', nome: 'Quarto', hoje: round2(todayT * 0.3), n: 8 }], versao: '1.16.0' };
}

function whenUsed(u, verbWord = 'usou') {
  if (!u || !u.em) return '';
  const dt = new Date(u.em), hj = iso(today()) === iso(dt);
  return `${asText(u.app)} ${verbWord} ${hj ? 'hoje' : 'em ' + fData(dt)} às ${dt.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}.`;
}
// O CorrerIA junta os apps da casa no WhatsApp, no Claude e no Gemini: eles leem e gravam pelas ferramentas (sem a IA
// daqui); as fotos e os PDFs mandados pelo WhatsApp vêm para a leitura por IA daqui (com a IA ligada)
export function correriaCard(a) {
  const lig = a.correria === true;
  // o último uso: uma ferramenta (Claude usou…) ou uma pergunta com foto ou PDF (CorrerIA perguntou…)
  const last = [S.correriaUso, S.correriaUltimo].filter(u => u && u.em).sort((x, y) => (y.em > x.em ? 1 : -1))[0];
  const when = last ? whenUsed(last, last === S.correriaUso ? 'usou' : 'perguntou') : '';
  return html`<section class="card" id="correria">${moreHeader('zap', 'CorrerIA')}
    ${keyRow('correria', lig, 'Usar com o CorrerIA', 'Veja e mude as finanças pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.')}
    ${lig ? html`<div class="status${when ? '' : ' manual'}">${when || 'Nenhum pedido. Faça um pedido na Conversa do CorrerIA.'}</div>` : ''}
    ${lig && !iaOn() ? html`<div class="status manual">Fotos e PDFs pelo WhatsApp precisam da IA ligada.</div>` : ''}</section>`;
}
export function otherAppsCard(a) {
  const lig = a.integracao !== false, when = whenUsed(S.integracaoUltimo);
  return html`<section class="card" id="outros-apps">${moreHeader('calendar', 'Integrações com outros módulos')}
    ${moreLead('O CronologIA mostra as contas a pagar e as faturas na agenda e dá baixa com o Paguei. O InventarIA mostra o valor de hoje dos bens e lança aqui o que você vendeu. O OdisseIA vê só os nomes das assinaturas, para marcar os streamings da casa.')}
    ${keyRow('integracao', lig, 'Compartilhar com os outros módulos', 'O CronologIA, o InventarIA e o OdisseIA usam os dados daqui.')}
    ${lig ? html`<div class="status${when ? '' : ' manual'}">${when || 'Nenhum módulo conectou.'}</div>` : ''}</section>`;
}
// Mudanças feitas por outro app (Paguei no CronologIA) aparecem sem precisar recarregar.
if (!DEMO) setInterval(() => {
  if (document.hidden || TOP_SHEET || !S.d) return;
  askFor('api/rev', { cache: 'no-store' }).then(jsonOk).then(r => {
    S.integracaoUltimo = r.integracao_ultimo || null;
    S.correriaUltimo = r.correria_ultimo || null;
    S.correriaUso = r.correria_uso || null;
    S.luzFixo = r.energia_auto || '';
    if (JSON.stringify(r.energy_tariff || null) !== JSON.stringify(S.energyTariff || null)) { S.energyTariff = r.energy_tariff || null; render(); }  // a tarifa da distribuidora mudou
    if (pendingOn() && r.emails !== S.emailsCarimbo) { S.emailsCarimbo = r.emails; loadEmails(); }  // chegou fatura por e-mail ou foto pelo WhatsApp
    if ((r.rev !== S.d.rev || JSON.stringify(r.dados || {}) !== JSON.stringify(S.d.dados)) && !TOP_SHEET) return api.state().then(d => { S.d = normalize(d); render(); });
  }).catch(() => {});
}, 20000);
