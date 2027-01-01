/* As oportunidades de investimento. */
import { MISSING, missingCard } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { bankByName } from "../components/photos.js";
import { foldLabel, iaOn, keyRow, moreHeader, moreLead, moreSection, fieldLabel, rowTitle } from "../components/search.js";
import { TOP_SHEET } from "../components/sheet.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { daysTxt, capitalize, otherNumber } from "../helpers/cash-math.js";
import { NF0, brl, daysBetween, fData, today, iso, pData, plural, store } from "../helpers/format.js";
import { isSpecial, taxBands, taxRate } from "../helpers/investment-tax.js";
import { annualRate } from "../helpers/investments-math.js";
import { readyPage } from "../helpers/known-banks.js";
import { site } from "../shared/ai-usage.js";
import { classes, asText, html, intercalar, doMerge, live, chunks, valorVivo } from "../shared/lit.js";
import { shortBrl, goalLevel } from "./bank-form.js";
import { daysChoice } from "./entry-form-parts.js";
import { oportOn, precisaDeNavegador } from "./promotions.js";
import { didNotCheck, progConf } from "./saving-tips.js";
import { whoGets, noNotice, subOptions } from "./settings.js";

/* --------- Oportunidades de investimento: as taxas do Tesouro Direto e as ofertas das páginas escolhidas (lidas pela IA
   no servidor), comparadas com o alvo de cada família e com os seus investimentos. A conta é a mesma do calc.py
   (equivalente, passa_alvo e comparar_meus); o aviso no celular fica em Mais › Configurações › Opções. */
const GROUP_IDX = { cdi_pct: 'pos', cdi_mais: 'pos', selic_mais: 'pos', poupanca: 'pos', pre: 'pre', ipca_mais: 'ipca' };
const GROUP_TARGET = { pos: 'op_cdi', pre: 'op_pre', ipca: 'op_ipca' };
const OP_GROUPS = [['pos', 'Pós-fixado'], ['pre', 'Prefixado'], ['ipca', 'IPCA+']];
export const r2 = v => Math.round(v * 100) / 100;
// o rendimento como o de um CDB, na unidade da família (pos: % do CDI; pre: % ao ano; ipca: IPCA + %); com outro imposto (LCI, LCA): a
// taxa que um CDB precisaria ter para render o mesmo depois do IR do prazo até o vencimento (sem vencimento, o do prazo mais longo)
function equivalent(x, I = S.d.indices, h = today()) {
  const group = GROUP_IDX[x.indexador];
  if (!group) return null;
  let raw = annualRate(x, I);
  const v = pData(x.vencimento), days = v ? daysBetween(h, v) : 9999, tax = taxBands(x, iso(h));
  if (tax) raw = raw * (1 - taxRate(tax, days)) / (1 - taxRate(taxBands({}, iso(h)), days));
  const cdi = (+I.cdi || 0) / 100, ipca = (+I.ipca || 0) / 100;
  const value = group === 'pos' ? (cdi > 0 ? raw / cdi * 100 : 0) : group === 'pre' ? raw * 100 : ((1 + raw) / (1 + ipca) - 1) * 100;
  return { grupo: group, valor: r2(value) };
}
const targetOf = (group, aj = S.d.ajustes) => { const v = aj[GROUP_TARGET[group]]; return typeof v === 'number' ? v : null; };
// vale o aviso? 'alvo': chega ao alvo da família; sem alvo, 'meus': rende mais que o melhor dos seus da família; '': não
function passesTarget(x, aj = S.d.ajustes, I = S.d.indices, h = today(), invs = S.d.investimentos) {
  const eq = equivalent(x, I, h);
  if (!eq) return '';
  const target = targetOf(eq.grupo, aj);
  if (target != null) return eq.valor >= target - 1e-9 ? 'alvo' : '';
  const m = compareMine(x, invs, I, h);
  return m && eq.valor > m.melhor.valor + 1e-9 ? 'meus' : '';
}
// perto dos seus investimentos da mesma família (os seus, não os de terceiros): {n, abaixo, melhor: {nome, valor}} ou null
function compareMine(x, invs = S.d.investimentos, I = S.d.indices, h = today()) {
  const eq = equivalent(x, I, h);
  if (!eq) return null;
  const mineList = [];
  for (const i of invs || []) {
    if (i.titular === 'terceiros' || !((+i.valor || 0) > 0)) continue;
    const e = equivalent(i, I, h);
    if (e && e.grupo === eq.grupo) mineList.push([e.valor, i.nome || '']);
  }
  if (!mineList.length) return null;
  const best = mineList.reduce((a, m) => m[0] > a[0] ? m : a);
  return { n: mineList.length, abaixo: mineList.filter(m => m[0] < eq.valor - 1e-9).length, melhor: { nome: best[1], valor: best[0] } };
}
// a taxa anual (decimal) de um valor na unidade da família, e quanto valor rende em 1 ano sem o IR de um CDB de 1 ano
// (anual_do_grupo e rende_um_ano no calc.py)
const yearlyGroup = (group, v, I = S.d.indices) => { const cdi = (+I.cdi || 0) / 100, ipca = (+I.ipca || 0) / 100; return group === 'pos' ? v / 100 * cdi : group === 'pre' ? v / 100 : (1 + ipca) * (1 + v / 100) - 1; };
const yieldOneYear = (group, v, value, I = S.d.indices) => r2((+value || 0) * yearlyGroup(group, v, I) * (1 - taxRate(taxBands({}), 365)));
// como o banco escreve (taxa_txt e valor_txt no rate_opportunities.py)
// casas = 0: inteiro quando dá, senão uma casa (113,9% do CDI)
export const numOp = (v, homes = 2) => homes === 0 ? (Math.abs(v - Math.round(v)) < 0.05 ? String(Math.round(v)) : v.toFixed(1).replace('.', ',')) : v.toFixed(homes).replace('.', ',');
function opRate(x) {
  const t = +x.taxa || 0;
  return { selic_mais: t > 0.004 ? `Selic + ${numOp(t)}%` : 'Selic', pre: `${numOp(t)}% ao ano`, ipca_mais: `IPCA + ${numOp(t)}%`,
    cdi_pct: `${numOp(t, 0)}% do CDI`, cdi_mais: `CDI + ${numOp(t)}%` }[x.indexador] || '';
}
const opValue = (group, v) => ({ pos: `${numOp(v, 0)}% do CDI`, pre: `${numOp(v)}% ao ano`, ipca: `IPCA + ${numOp(v)}%` }[group] || '');
export let oportRequest = null, oportTimer = null, OP_ALL = false;
export function setOPALL(v) { return (OP_ALL = v); }
export function loadOpportunities(force) {
  if (oportRequest && force === undefined) return oportRequest;
  oportRequest = (force === undefined ? api.oportunidades() : api.oportCheck(force)).then(r => {
    S.oport = r;
    clearTimeout(oportTimer);
    if (r.conferindo) oportTimer = setTimeout(() => loadOpportunities(), 2500);
    if (!TOP_SHEET && moreSection() === 'invest') render();
  }).catch(e => didNotCheck('oport', e, force, loadOpportunities))
    .finally(() => { oportRequest = null; });
  return oportRequest;
}
// O que a busca na internet achou, em palavras (ok: quantas de cada banco, na linha)
const ST_SEARCH = { sem_ofertas: 'Nenhuma oferta achada.', nao_confere: 'As taxas achadas não bateram com as páginas.',
  sem_busca: 'A IA escolhida para pesquisar não busca na internet. Escolha outra em Mais › Configurações › Integrações.', erro_ia: 'A IA não respondeu.', sem_ia: 'Sem IA no Home Assistant.' };
const ST_PAGE = { ok: '', sem_ofertas: 'nenhuma oferta', nao_confere: 'as taxas não bateram', sem_acesso: 'a página não abriu',
  erro_ia: 'a IA não respondeu', sem_ia: 'sem IA no Home Assistant', ia_desligada: 'IA desligada', pendente: 'falta ler' };
// as ofertas vêm dos bancos cadastrados: a página pronta do banco, achada pelo nome, ou a Página de ofertas dele (igual ao rate_opportunities.py: paginas_dos_bancos)
export const OFFERS_URL = /^https?:\/\/[^\s/$.?#][^\s]*$/i;
export function bankPages(d = S.d) {
  const pages = [], without = [], sights = new Set();
  for (const b of d.bancos || []) {
    const name = String(b.nome || '').trim();
    if (!name) continue;
    const own = String(b.ofertas || '').trim(), url = OFFERS_URL.test(own) && own.length <= 400 ? own : readyPage(name);
    if (!url) without.push({ id: b.id, nome: name });
    else if (!sights.has(url)) {
      if (pages.length < 10) { sights.add(url); pages.push({ banco: name, url }); }
      else without.push({ id: b.id, nome: name });
    }
  }
  return { paginas: pages, sem: without };
}
export const urlDomain = url => String(url || '').replace(/^https?:\/\/(www\.)?/i, '').split(/[/?#]/)[0];
function opportunityRow(x) {
  const eq = equivalent(x), passes = passesTarget(x), m = compareMine(x);
  // A da busca na internet diz o banco e onde foi vista, com a data
  const sub = [x.origem === 'tesouro' ? 'Tesouro Direto' : x.origem === 'busca' ? `${x.banco} · vista em ${x.fonte}${x.data ? ', ' + fData(pData(x.data)) : ''}` : x.fonte, x.vencimento ? `vence ${fData(pData(x.vencimento))}` : '',
    x.origem !== 'tesouro' && x.liquidez === 'diaria' ? 'liquidez diária' : '', x.condicao || ''].filter(Boolean).join(' · ');
  const extra = isSpecial(x) ? `como CDB de ${eq.grupo === 'pos' ? numOp(eq.valor, 0) + '%' : opValue(eq.grupo, eq.valor)}` : ['selic_mais', 'cdi_mais'].includes(x.indexador) ? opValue('pos', eq.valor) : '';
  const mineList = !m ? '' : m.abaixo === m.n ? (m.n === 1 ? 'Mais que o seu' : `Mais que os seus ${m.n}`) : !m.abaixo ? (m.n === 1 ? 'Menos que o seu' : 'Menos que os seus')
    : `Mais que ${m.abaixo} dos seus ${m.n}`;
  // quanto o valor da simulação rende em 1 ano aqui, perto do seu melhor; e a meta de nível no banco da oferta
  const value = +S.d.ajustes.op_simular || 10000, gain = yieldOneYear(eq.grupo, eq.valor, value), diff = m ? gain - yieldOneYear(eq.grupo, m.melhor.valor, value) : 0;
  // o rendimento em destaque (o foco da linha), na largura toda; embaixo, a diferença para o seu melhor
  const gainH = html`<div class="op-gain"><b>+${brl(gain, 0)}</b><span>em 1 ano com ${shortBrl(value)}</span>${m && Math.abs(diff) >= 1
    ? html`<span class="op-difference${diff > 0 ? ' more-screen' : ''}">${brl(Math.abs(diff), 0)} ${diff > 0 ? 'a mais' : 'a menos'} que o seu melhor</span>` : ''}</div>`;
  const b = x.origem === 'pagina' ? bankByName(x.emissor) : x.origem === 'busca' ? bankByName(x.banco) : null;
  const meta = b && (b.contas || []).map(c => goalLevel(c, b.id)).find(z => z && z.falta > 0);
  return html`<div class="op-row${passes ? ' exceeds' : ''}"><div class="op-t"><b>${x.nome}</b><span>${sub}</span>${mineList && !m ? html`<span class="op-mine">${mineList}</span>` : ''}</div>
    <div class="op-v"><b>${opRate(x)}</b>${extra ? html`<small>${extra}</small>` : ''}${passes ? html`<em class="op-tag">${ic('check', 'ic-s')}${passes === 'meus' ? 'Melhor que os seus' : 'No alvo'}</em>` : ''}</div>
    ${gainH}${meta ? html`<div class="op-level">${ic('trend', 'ic-s')}Faltam ${shortBrl(meta.falta)} para o ${meta.nome} no ${b.nome}</div>` : ''}</div>`;
}
function targetInput(group) {
  const k = GROUP_TARGET[group], v = targetOf(group), val = v == null ? '' : String(v).replace('.', ',');
  const inp = html`<input id="op-target-${k}" data-op-alvo="${k}" inputmode="decimal" .value=${valorVivo(val)} placeholder="—" aria-label="Alvo ${OP_GROUPS.find(g => g[0] === group)[1]}">`;
  // o X tira o alvo, só com um alvo salvo
  const x = val ? html`<button type="button" class="op-target-x" tabindex="-1" data-a="op-alvo-limpar" data-k="${k}" aria-label="Tirar o alvo">${ic('x', 'ic-s')}</button>` : '';
  return html`<span class="op-target"><label class="op-target-t" for="op-target-${k}">Alvo</label><span class="prefix mini">${group === 'ipca' ? html`<span>IPCA +</span>${inp}<span>%</span>` : html`${inp}<span>${group === 'pos' ? '% do CDI' : '% ao ano'}</span>`}${x}</span></span>`;
}
export function opportunitiesCard() {
  if (!oportOn()) return '';  // Desligadas (Configurações › Opções › Oportunidades), somem do Invest e da busca
  const O = S.oport;
  if (O === undefined && !MISSING.has('oport')) loadOpportunities();
  const ops = O ? [...(O.titulos || []), ...(iaOn() ? O.ofertas || [] : [])] : [];
  let h = doMerge(html`${moreHeader('target', 'Oportunidades', '', foldLabel('.op-group .op-group-h', '#oportunidades'))}
    ${moreLead(html`Taxas de hoje do ${site('https://www.tesourodireto.com.br/', 'Tesouro Direto')}${iaOn() ? ' e dos seus bancos' : ''}, perto do seu alvo e dos seus investimentos. Sem alvo, vale o que render mais que os seus.`)}`);
  if (!O && MISSING.has('oport')) return html`<section class="card" id="oportunidades">${h}${missingCard('oport')}</section>`;
  h = doMerge(h, html`
    <label class="op-yes"><span>Simular com</span><span class="prefix mini is-wide"><span>R$</span><input data-op-simular inputmode="decimal" .value=${valorVivo(NF0.format(+S.d.ajustes.op_simular || 10000))} aria-label="Valor da simulação, em reais"></span></label>`);
  let hiddenList = 0;
  // os grupos fecham pelo título, e o Abrir tudo e o Fechar tudo no título do cartão (o aparelho lembra)
  const closed = new Set(store.get('op-grupos', []));
  for (const [g, name] of OP_GROUPS) {
    const itemList = ops.map(x => [x, equivalent(x)]).filter(([, e]) => e && e.grupo === g).sort((a, b) => b[1].valor - a[1].valor || a[0].nome.localeCompare(b[0].nome)).map(([x]) => x);
    const off = closed.has(g), show = off ? [] : OP_ALL ? itemList : itemList.slice(0, 3);
    hiddenList += off ? 0 : itemList.length - show.length;
    h = doMerge(h, html`<div class="op-group${off ? ' is-closed' : ''}" data-grupo="${g}"><div class="op-group-header"><button type="button" class="op-group-h" tabindex="-1" data-a="op-grupo" data-v="${g}" aria-expanded="${!off}">${ic({ pos: 'percent', pre: 'calendar', ipca: 'trend' }[g], 'ic ic-s')}<b>${name}</b><span>${plural(itemList.length, 'oferta', 'ofertas')}</span></button>${targetInput(g)}</div>${show.map(opportunityRow)}</div>`);
  }
  h = doMerge(h, (hiddenList || OP_ALL) ? html`<button class="link op-all" data-a="op-todas">${ic('chev', 'ic-s')}${OP_ALL ? 'Ver menos' : `Ver mais ${hiddenList}`}</button>` : '');
  const T = (O && O.tesouro) || {}, when = T.em ? new Date(T.em) : null;
  const stopped = O && !O.conferindo && T.parado;
  const st = !O ? 'Buscando as taxas do Tesouro Direto…' : stopped ? `Faz ${plural(T.parado, 'dia útil', 'dias úteis')} sem taxa nova do Tesouro Direto. As de agora são de ${fData(pData(T.dia))}: confira no site antes de investir.` : T.erro ? `${T.erro}${T.dia ? ` Taxas de ${fData(pData(T.dia))}.` : ''}`
    : O.conferindo && !when ? 'Buscando as taxas do Tesouro Direto…' : !when ? 'Ainda sem as taxas do Tesouro Direto.'
      : T.dia && T.dia !== iso(today()) ? `Tesouro Direto: taxas de ${fData(pData(T.dia))}.` : `Tesouro Direto: taxas de hoje, às ${when.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}.`;
  // A bolinha verde com as taxas de hoje, cinza buscando ou com as de outro dia, e o alerta no erro
  const tdOk = !T.erro && when && (!T.dia || T.dia === iso(today()));
  h = doMerge(h, html`<p class="tip-when td-st${T.erro || stopped ? ' error' : tdOk ? ' ok' : ''}">${T.erro || stopped ? ic('alert', 'ic ic-s') : html`<span class="pt" aria-hidden="true"></span>`}<span>${st}</span></p>`);
  if (iaOn()) {
    // as ofertas dos bancos cadastrados (Mais › Bancos): quantas cada um tem; o banco sem página abre o formulário dele
    const { paginas: pages, sem: without } = bankPages(), readItems = (O && O.paginas) || [];
    const st = p => { const l = readItems.find(x => x.url === p.url) || { status: 'pendente', ofertas: 0 };
      return l.status === 'ok' ? plural(l.ofertas, 'oferta', 'ofertas') : l.status === 'pendente' && O && O.conferindo ? 'lendo…' : ST_PAGE[l.status] || ''; };
    h = doMerge(h, pages.length ? html`<p class="tip-when op-banks">${ic('bank', 'ic ic-s')}<span>Ofertas dos seus bancos: ${pages.map(p => `${asText(p.banco)} (${asText(st(p))})`).join(', ')}.</span></p>` : '');
    // O banco sem página, ou com uma que não abre ou não mostra as taxas, vai para a busca na internet (pela IA Para pesquisar na internet); o nome
    // abre o banco
    const B = O && O.busca, bankName = n => { const b = (S.d.bancos || []).find(x => String(x.nome || '').trim() === n);
      return b ? html`<button class="link-in" data-a="banco" data-id="${b.id}">${n}</button>` : n; };
    if (B && (B.bancos || []).length) {
      const by = x => B.status === 'ok' ? ` (${x.ofertas ? plural(x.ofertas, 'oferta', 'ofertas') : 'nenhuma oferta'})` : '';
      const general = B.status === 'pendente' ? (O.conferindo ? ' Buscando…' : '') : ST_SEARCH[B.status] ? ' ' + ST_SEARCH[B.status] : '';
      h = doMerge(h, html`<p class="tip-when op-search" ${classes({ error: B.status === 'sem_busca' || B.status === 'erro_ia' })}>${ic('search', 'ic ic-s')}<span>Pela busca na internet: ${intercalar(B.bancos.map(x => chunks([bankName(x.banco), by(x)])), ', ')}.${general}</span></p>`);
    } else h = doMerge(h, without.length ? html`<p class="tip-when op-none">${ic('bank', 'ic ic-s')}<span>Sem página de ofertas: ${intercalar(without.map(b => html`<button class="link-in" data-a="banco" data-id="${b.id}">${b.nome}</button>`), ', ')}.</span></p>` : '');
    h = doMerge(h, (!pages.length && !without.length) ? html`<p class="tip-when op-banks">${ic('bank', 'ic ic-s')}<span>As ofertas vêm dos seus bancos (Mais › Bancos).</span></p>` : '');
  }
  h = doMerge(h, (O && O.navegador) ? precisaDeNavegador('op-nav') : '');
  h = doMerge(h, (O && O.conferindo) ? progConf(O.progresso) : '');
  h = doMerge(h, html`<button class="btn out" data-a="op-conferir" ?disabled=${O && O.conferindo}>${ic('refresh')}${O && O.conferindo ? 'Conferindo…' : 'Conferir agora'}</button>`);
  return html`<section class="card" id="oportunidades">${h}</section>`;
}
// o aviso no celular (como o aviso de prazos do ResolvIA): o horário, Testar ao lado e quem recebe
export function opportunityOptions() {
  const a = S.d.ajustes, on = oportOn(), notice = on && a.op_aviso === true;
  let h = doMerge(html`${moreHeader('target', 'Oportunidades')}
    ${moreLead(html`Avisa quando um investimento chega ao alvo ou, sem alvo, rende mais que os seus${iaOn() ? ', e as assinaturas em promoção' : ''}. Os alvos ficam em <button class="link-in" data-a="tab" data-v="mais" data-ancora="oportunidades">Mais › Índices e oportunidades</button>.`)}
    ${keyRow('oportunidades', on, 'Buscar as oportunidades', `As taxas do Tesouro Direto${iaOn() ? ', as ofertas dos seus bancos e as assinaturas em promoção' : ''}, com o GerencIA aberto em Mais › Índices e oportunidades e no horário do aviso.`)}
    ${on ? keyRow('op_aviso', notice, 'Avisar no celular', notice && (a.op_dias || 1) > 1 ? `As oportunidades que passam, a cada ${a.op_dias} dias, no horário.` : 'As oportunidades que passam, no horário.') : ''}`);
  if (notice) {
    const who = whoGets('op_para', false), P = S.avisoPessoas, me = P && P.pessoas ? P.pessoas.find(p => p.eu) : null;
    const why = !P || !P.pessoas ? '' : noNotice(me);
    // o horário numa caixa de seleção do app (de meia em meia hora), sem o AM/PM do relógio do celular
    const time = a.op_hora || '10:00', hourList = Array.from({ length: 48 }, (_, k) => `${String(k >> 1).padStart(2, '0')}:${k % 2 ? '30' : '00'}`);
    if (!hourList.includes(time)) hourList.push(time), hourList.sort();
    h = doMerge(h, subOptions(html`<div class="op-time-l form-field"><div><label for="op-time">${ic('clock', 'ic-s')}Horário</label><select id="op-time" class="inp" data-op-hora>${hourList.map(x => html`<option value="${x}" .selected=${live(x === time)}>${x}</option>`)}</select></div>
      <div><label for="op-days">${ic('repeat', 'ic-s')}A cada</label><span class="prefix mini is-wide op-days"><input id="op-days" data-op-dias inputmode="numeric" .value=${valorVivo(a.op_dias || 1)} aria-label="Avisar a cada quantos dias"><span>${(a.op_dias || 1) > 1 ? 'dias' : 'dia'}</span></span></div></div>${who}
      <button class="btn out op-test" data-a="op-testar" ?disabled=${!(me && me.celular)}>${ic('send')}Testar no meu celular</button>${why ? html`<p class="note-text op-why">${why}</p>` : ''}`));
  }
  return html`<section class="card" id="op-oport">${h}</section>`;
}
// O Procurar sozinho dos benefícios, como o aviso das oportunidades: o Horário, o A cada, Quem recebe e o Testar
const BEN_DAYS = [[7, '7 dias'], [15, '15 dias'], [30, '30 dias']];
export function benefitOptions() {
  if (!iaOn()) return '';
  const a = S.d.ajustes, on = a.ben_auto === true, days = otherNumber(a.ben_dias, 'dias') || 30;
  let h = doMerge(html`${moreHeader('gift', 'Benefícios')}
    ${moreLead('A IA procura o que cada cartão, conta e fixo dá. O que for novo fica em Mais › Benefícios para conferir.')}
    ${keyRow('ben_auto', on, 'Procurar sozinho', on ? `${capitalize(daysTxt(days))}, a IA procura benefícios novos e avisa quem você escolheu.` : 'De tempos em tempos, a IA procura benefícios novos e avisa no celular.')}`);
  if (on) {
    const time = a.ben_hora || '10:00', hourList = Array.from({ length: 48 }, (_, k) => `${String(k >> 1).padStart(2, '0')}:${k % 2 ? '30' : '00'}`);
    if (!hourList.includes(time)) hourList.push(time), hourList.sort();
    h = doMerge(h, subOptions(html`<div class="form-field"><label for="benefit-time">${ic('clock', 'ic-s')}Horário</label><select id="benefit-time" class="inp" data-ben-hora>${hourList.map(x => html`<option value="${x}" .selected=${live(x === time)}>${x}</option>`)}</select></div>
      <div class="form-field benefit-days">${fieldLabel('repeat', 'A cada')}${daysChoice('ben_dias', 'ben-dias', BEN_DAYS, days, 'Procurar a cada')}</div>
      ${whoGets('ben_para', true, 'beneficios')}`));
  }
  return html`<section class="card" id="op-ben">${h}</section>`;
}
export const keyRowIdx = I => html`<div class="line-sw idx-sw"><div>${rowTitle('refresh', 'Atualizar sozinho')}<span>O CDI, a Selic, o IPCA e a TR ficam sempre em dia.</span></div>
  <button class="sw${I.auto ? ' on' : ''}" data-a="indices-auto" role="switch" aria-checked="${!!I.auto}" aria-label="Atualizar sozinho"></button></div>`;
