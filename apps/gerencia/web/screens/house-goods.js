/* Os bens da casa, do InventarIA, e os outros apps. */
import { jsonOk, pedir, quandoVoltar } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { iaOn, linhaChave, maisCab, maisLead, maisTela } from "../components/search.js";
import { FOLHA, pintarFolha } from "../components/sheet.js";
import { DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S, normalizar } from "../core/state.js";
import { addYm, contas, ymHoje } from "../helpers/cash-math.js";
import { brl, fData, hoje, iso, pData, pct, plural } from "../helpers/format.js";
import { emTexto, html } from "../shared/lit.js";
import { carregarEmails, pendentesOn } from "./bill-emails.js";
import { um1 } from "./charts.js";
import { round2 } from "./entry-form-parts.js";
import { bensEm } from "./investments-charts.js";
import { dominioUrl, paginasDosBancos } from "./opportunities.js";

/* ------------------------------------------------------------------ outros apps */
/* --------- bens da casa, do InventarIA: somam no patrimônio e perdem valor por categoria */
export const bensOn = () => S.d.ajustes.bens !== false && !!(S.bens && S.bens.ok && S.bens.n);
// Com o InventarIA instalado e sem resposta, nem uma leitura de antes, o patrimônio diz que os bens ficaram de fora (a frase do frase_aviso do
// house_goods.py, a das ferramentas)
const SEM_BENS = 'Sem os bens da casa: o InventarIA não respondeu.';
export const avisoSemBens = () => S.d.ajustes.bens !== false && S.bens && S.bens.fora ? html`<div class="status manual">${SEM_BENS}</div>` : '';
// até ele responder, a tela à vista pergunta de novo a cada minuto; escondida ou com uma janela aberta, espera
let BENS_T = null;
const faltamBens = () => !!(S.bens && (S.bens.fora || S.bens.aviso));
function bensDeNovo() {
  clearTimeout(BENS_T);
  if (faltamBens()) BENS_T = setTimeout(() => document.hidden || FOLHA ? bensDeNovo() : carregarBens(), 60000);
}
export function carregarBens(forcar) {
  if (S.d.ajustes.bens === false) { S.bens = null; return; }
  const antes = S.bens;
  if (forcar) { S.bens = null; render(); if (FOLHA) pintarFolha(); }
  (forcar ? api.bensAtualizar() : api.bens()).then(r => {
    if (JSON.stringify(r) === JSON.stringify(S.bens) || (faltamBens() && FOLHA && FOLHA.montar !== montarBens)) return;
    S.bens = r;
    if (!FOLHA || FOLHA.montar === montarBens) { if (FOLHA) pintarFolha(); render(); }
  })
    .catch(e => {
      const motivo = e.semRede ? e.curto : e.message;
      S.bens = antes && antes.ok ? { ...antes, aviso: motivo } : { ...(antes && antes.fora && { fora: true }), ok: false, motivo };  // Os bens não saem do Patrimônio
      if (e.semRede) quandoVoltar('bens', () => carregarBens());
      if (FOLHA && FOLHA.montar === montarBens) pintarFolha(); else if (!FOLHA && maisTela() === 'config') render();
    }).finally(bensDeNovo);
}
// Sem resposta, valem os bens da última leitura, com o dia dela
const avisoBens = b => b.aviso ? html`<div class="status manual">${b.aviso} Valores de ${fData(pData(b.lido_em))}.</div>` : '';
export function cardBens(a) {
  const b = S.bens, on = a.bens !== false;
  let rest = '';
  // sem itens com valor no InventarIA, o Valor dos bens por ano (Configurações › Opções) não tem as categorias dele
  if (on) rest = !b ? html`<div class="status manual">Procurando o InventarIA…</div>`
    : !b.ok ? html`<div class="status manual">${b.motivo || 'O InventarIA não respondeu.'}</div>
    <button class="btn out" data-a="bens-atualizar">${ic('refresh')}Tentar de novo</button>`
    : html`${bensOn() ? html`<p class="nota antes">Quanto cada categoria perde ou valoriza por ano fica em <button class="link-in" data-a="tab" data-v="mais" data-ancora="perda-bens">Opções</button>.</p>` : ''}
    ${avisoBens(b)}<button class="btn out" data-a="bens-atualizar">${ic('refresh')}Atualizar do InventarIA</button>`;
  return html`<section class="card" id="bens">${maisCab('sofa', 'Bens no InventarIA')}
    ${maisLead('Os valores dos itens do InventarIA, somados no patrimônio.')}
    ${linhaChave('bens', on, 'Somar os bens', on && b && b.ok ? `${brl(b.hoje, 0)} em ${plural(b.n, 'item', 'itens')} do InventarIA no patrimônio.` : 'Os itens do InventarIA entram no patrimônio, ao lado dos investimentos.')}${rest}</section>`;
}
export function montarBens() {
  const b = S.bens;
  if (!b || !b.ok) return { titulo: 'Bens da casa', corpo: html`<div class="status manual">${(b && b.motivo) || 'Procurando o InventarIA…'}</div>` };
  const linha = (n, sub, v) => html`<div class="bens-l"><span><b>${n}</b><small>${sub}</small></span><b>${brl(v, 0)}</b></div>`;
  return {
    titulo: 'Bens da casa',
    corpo: html`${avisoBens(b)}<div class="stat-duo rente"><div><span>Hoje</span><b>${brl(b.hoje, 0)}</b><small>registrado ${brl(b.registrado, 0)}</small></div>
        <div><span>${b.perde_ano < 0 ? 'Valorizam por ano' : 'Perdem por ano'}</span><b>${brl(Math.abs(b.perde_ano), 0)}</b></div></div>
      <div class="bens-evo">${[1, 5, 10].map(a => html`<div><span>Em ${a === 1 ? '1 ano' : a + ' anos'}</span><b>${brl(bensEm(a * 12), 0)}</b></div>`)}</div>
      <h3 class="ia-sec">Por categoria</h3>${b.categorias.map(c => linha(c.nome, `${plural(c.n, 'item', 'itens')} · ${c.taxa > 0 ? `−${pct(c.taxa)}% ao ano` : c.taxa < 0 ? `+${pct(-c.taxa)}% ao ano` : 'mantém o valor'}`, c.hoje))}
      <h3 class="ia-sec">Por cômodo</h3>${b.comodos.map(c => linha(c.nome, plural(c.n, 'item', 'itens'), c.hoje))}
      <p class="nota">O valor de hoje dos bens do InventarIA. Mude em Configurações › Opções quanto cada categoria perde ou ganha por ano.</p>`,
    // O X, o toque fora e o Voltar fecham
    pe: html`<button class="btn pri" data-a="bens-atualizar">${ic('refresh', 'ic-s')}Atualizar</button>`,
  };
}
// prévia: bens inventados (nenhum dado real)
// a prévia: taxas inventadas do Tesouro Direto e, para cada banco com página de ofertas, três ofertas do Banco Sol (inventado)
export function oportDemo() {
  const t = (nome, indexador, taxa, vencimento) => ({ id: 'td:' + semAcento(nome).replace(/[^a-z0-9]+/g, '-'), nome, origem: 'tesouro', fonte: 'Tesouro Direto', produto: 'tesouro',
    indexador, taxa, vencimento, liquidez: 'diaria', minimo: 0 });
  const titulos = [t('Tesouro Selic 2031', 'selic_mais', 0.09, '2031-03-01'), t('Tesouro Reserva 2036', 'selic_mais', 0, '2036-01-01'),
    t('Tesouro Prefixado 2029', 'pre', 13.42, '2029-01-01'), t('Tesouro Prefixado 2032', 'pre', 13.71, '2032-01-01'),
    t('Tesouro IPCA+ 2032', 'ipca_mais', 7.04, '2032-08-15'), t('Tesouro IPCA+ 2040', 'ipca_mais', 6.88, '2040-08-15'), t('Tesouro IPCA+ com Juros Semestrais 2045', 'ipca_mais', 6.81, '2045-05-15')];
  const ofertas = [];
  const paginas = paginasDosBancos().paginas.map(({ banco, url }, k) => {
    const dominio = dominioUrl(url);
    ofertas.push({ id: 'of:demo' + k + 'a', nome: 'CDB Banco Sol', origem: 'pagina', fonte: dominio, url, produto: 'cdb', emissor: 'Banco Sol', indexador: 'cdi_pct', taxa: 118, vencimento: '2028-11-06', liquidez: 'vencimento', minimo: 1000 },
      { id: 'of:demo' + k + 'b', nome: 'LCA Banco Sol', origem: 'pagina', fonte: dominio, url, produto: 'lca', emissor: 'Banco Sol', indexador: 'cdi_pct', taxa: 94, vencimento: '2027-11-08', liquidez: 'vencimento', minimo: 1000 },
      { id: 'of:demo' + k + 'c', nome: 'Caixinha (Banco Sol)', origem: 'pagina', fonte: dominio, url, produto: 'conta', emissor: 'Banco Sol', condicao: 'clientes Sol Mais', indexador: 'cdi_pct', taxa: 112, vencimento: '', liquidez: 'diaria', minimo: 0 });
    return { banco, url, dominio, status: 'ok', ofertas: 3, em: new Date().toISOString() };
  });
  return { titulos, ofertas: iaOn() ? ofertas : [], paginas: iaOn() ? paginas : [], tesouro: { dia: iso(hoje()), em: new Date().toISOString(), erro: null, fonte: 'investir' }, conferindo: false, atualizado: new Date().toISOString() };
}
// Na prévia, o uso do limite dos cartões dos últimos meses (inventado)
export function usoCartoesDemo() {
  const meses = {}, cs = contas().filter(c => c.cartao && +c.limite > 0);
  [31.5, 38.2, 44.9, 52.4, 61.8].forEach((p, i) => { const m = addYm(ymHoje(), i - 5); meses[m] = {}; cs.forEach((c, k) => { meses[m][c.id] = um1(p * (1 - k * 0.3)); }); });
  return { meses };
}
export function bensDemo() {
  const cats = [['eletronicos', 'Eletrônicos', 20, 14200, 6], ['moveis', 'Móveis', 10, 18600, 9], ['cozinha', 'Cozinha e bar', 10, 5400, 12], ['decoracao', 'Decoração e arte', 5, 3900, 7]];
  const tx = S.d.ajustes.bens_taxas || {};
  const categorias = cats.map(([id, nome, t, v, n]) => { const taxa = tx[id] != null ? +tx[id] : t; return { id, nome, taxa, registrado: v, hoje: round2(v * Math.pow(1 - taxa / 100, 1.4)), n }; });
  const hojeT = categorias.reduce((a, c) => a + c.hoje, 0);
  return { ok: true, hoje: round2(hojeT), registrado: cats.reduce((a, c) => a + c[3], 0), perde_ano: round2(categorias.reduce((a, c) => a + c.hoje * c.taxa / 100, 0)), n: cats.reduce((a, c) => a + c[4], 0),
    categorias, comodos: [{ id: 'sala', nome: 'Sala', hoje: round2(hojeT * 0.45), n: 14 }, { id: 'cozinha', nome: 'Cozinha', hoje: round2(hojeT * 0.25), n: 12 }, { id: 'quarto', nome: 'Quarto', hoje: round2(hojeT * 0.3), n: 8 }], versao: '1.16.0' };
}

function quandoUsou(u, verbo = 'usou') {
  if (!u || !u.em) return '';
  const dt = new Date(u.em), hj = iso(hoje()) === iso(dt);
  return `${emTexto(u.app)} ${verbo} ${hj ? 'hoje' : 'em ' + fData(dt)} às ${dt.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}.`;
}
// O CorrerIA junta os apps da casa no WhatsApp, no Claude e no Gemini: eles leem e gravam pelas ferramentas (sem a IA
// daqui); as fotos e os PDFs mandados pelo WhatsApp vêm para a leitura por IA daqui (com a IA ligada)
export function cardCorreria(a) {
  const lig = a.correria === true;
  // o último uso: uma ferramenta (Claude usou…) ou uma pergunta com foto ou PDF (CorrerIA perguntou…)
  const ult = [S.correriaUso, S.correriaUltimo].filter(u => u && u.em).sort((x, y) => (y.em > x.em ? 1 : -1))[0];
  const quando = ult ? quandoUsou(ult, ult === S.correriaUso ? 'usou' : 'perguntou') : '';
  return html`<section class="card" id="correria">${maisCab('chat', 'CorrerIA')}
    ${linhaChave('correria', lig, 'Usar com o CorrerIA', 'Veja e mude as finanças pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.')}
    ${lig ? html`<div class="status${quando ? '' : ' manual'}">${quando || 'Nenhum pedido. Faça um pedido na Conversa do CorrerIA.'}</div>` : ''}
    ${lig && !iaOn() ? html`<div class="status manual">Fotos e PDFs pelo WhatsApp precisam da IA ligada.</div>` : ''}</section>`;
}
export function cardOutrosApps(a) {
  const lig = a.integracao !== false, quando = quandoUsou(S.integracaoUltimo);
  return html`<section class="card" id="outros-apps">${maisCab('calendar', 'Integrações com outros módulos')}
    ${maisLead('O CronologIA mostra as contas a pagar e as faturas na agenda e dá baixa com o Paguei. O InventarIA mostra o valor de hoje dos bens e lança aqui o que você vendeu. O OdisseIA vê só os nomes das assinaturas, para marcar os streamings da casa.')}
    ${linhaChave('integracao', lig, 'Compartilhar com os outros módulos', 'O CronologIA, o InventarIA e o OdisseIA usam os dados daqui.')}
    ${lig ? html`<div class="status${quando ? '' : ' manual'}">${quando || 'Nenhum módulo conectou.'}</div>` : ''}</section>`;
}
// Mudanças feitas por outro app (Paguei no CronologIA) aparecem sem precisar recarregar.
if (!DEMO) setInterval(() => {
  if (document.hidden || FOLHA || !S.d) return;
  pedir('api/rev', { cache: 'no-store' }).then(jsonOk).then(r => {
    S.integracaoUltimo = r.integracao_ultimo || null;
    S.correriaUltimo = r.correria_ultimo || null;
    S.correriaUso = r.correria_uso || null;
    S.luzFixo = r.energia_auto || '';
    if (JSON.stringify(r.energy_tariff || null) !== JSON.stringify(S.energyTariff || null)) { S.energyTariff = r.energy_tariff || null; render(); }  // a tarifa da distribuidora mudou
    if (pendentesOn() && r.emails !== S.emailsCarimbo) { S.emailsCarimbo = r.emails; carregarEmails(); }  // chegou fatura por e-mail ou foto pelo WhatsApp
    if ((r.rev !== S.d.rev || JSON.stringify(r.dados || {}) !== JSON.stringify(S.d.dados)) && !FOLHA) return api.state().then(d => { S.d = normalizar(d); render(); });
  }).catch(() => {});
}, 20000);
