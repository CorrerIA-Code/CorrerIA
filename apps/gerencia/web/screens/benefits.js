/* Os benefícios. */
import { ic } from "../components/date-field.js";
import { noAccent } from "../components/photos.js";
import { foldLabel, moreHeader, moreLead } from "../components/search.js";
import { S } from "../core/state.js";
import { addYm, stillValid, everyTxt, compYm, accountOf, daysTxt, isContribution, isRec, entriesBetween, recurringMonths, otherNumber, byDuration, ymToday } from "../helpers/cash-math.js";
import { NF0, NF2, OC, daysBetween, fData, today, iso, pData } from "../helpers/format.js";
import { attrs, asText, html, doMerge, chunks } from "../shared/lit.js";
import { RE_STATEMENT_PAY, isStatementPayment } from "./ai-reader.js";
import { investedInAccount, collapsed } from "./bank-form.js";
import { batchBlock, benCardsCard, isFromCard, requestBenefitBatch, byBenefitSource } from "./benefit-cards.js";
import { withWarranty, benRecurrings, warrantyMonths, timeMonths } from "./benefit-form.js";
import { goalsCard } from "./goals.js";
import { r2 } from "./opportunities.js";

/* --------- Benefícios: o que você ganha por pagar um plano (um fixo) ou ter uma conta ou um cartão (Mais › Bancos): salas VIP (quantidade),
   créditos (saldo) ou vantagens. Cada um renova todo mês, todo ano, de tantos em tantos dias ou meses ou não renova; Usei desconta. As contas são as
   do calc.py (passo_beneficio, renova_txt, ciclo_beneficio e origem_beneficio). */
export function benefitStep(b) {  // ['meses', 1], ['dias', 15]…; vazio, no que não renova
  if (b.renova === 'mes' || b.renova === 'ano') return ['meses', b.renova === 'mes' ? 1 : 12];
  const n = ['dias', 'meses'].includes(b.renova) && otherNumber(b.cada, b.renova);
  return n ? [b.renova, n] : [];
}
export const renewalTxt = b => { const [unit, n] = benefitStep(b); return !n ? '' : unit === 'dias' ? daysTxt(n) : everyTxt(n); };
const sumDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
export function addMonthsD(d, n) { const m = d.getMonth() + n, a = d.getFullYear() + Math.floor(m / 12), mm = ((m % 12) + 12) % 12; const last = new Date(a, mm + 1, 0).getDate(); return new Date(a, mm, Math.min(d.getDate(), last)); }
export function benefitCycle(b, h = today()) {
  const anchor = pData(b.desde) || h, [unit, step] = benefitStep(b);
  let start = anchor, end = null;
  if (unit === 'dias') { start = sumDays(anchor, Math.max(0, Math.floor(daysBetween(anchor, h) / step)) * step); end = sumDays(start, step); }
  else if (step) { let k = 0; while (addMonthsD(anchor, (k + 1) * step) <= h) k++; start = addMonthsD(anchor, k * step); end = addMonthsD(anchor, (k + 1) * step); }
  let used = 0;
  for (const u of b.usos || []) { const d = pData(u && u.data); if (d && d >= start && (!end || d < end)) used += +u.qtd || 0; }
  const validity = pData(b.validade), untils = [end ? sumDays(end, -1) : null, validity].filter(Boolean);
  const until = untils.length ? untils.reduce((a, x) => (x < a ? x : a)) : null, account = ['contagem', 'saldo'].includes(b.tipo);
  return { inicio: iso(start), fim: end ? iso(end) : null, usado: r2(used), restante: account ? r2(Math.max(0, (+b.total || 0) - used)) : null,
    ate: until ? iso(until) : null, vencido: !!(validity && validity < h) };
}
// a origem pelo nome escrito, na prévia (a regra do beneficios.origem_pelo_nome do servidor): o fixo mais comprido; senão o
// banco, com a conta da pessoa citada ou a primeira
export function simulateSource(text) {
  const nrm = x => ' ' + noAccent(x).replace(/[^a-z0-9]+/g, ' ').trim() + ' ', t = nrm(text);
  const fx = benRecurrings('').filter(([, n]) => nrm(n).length >= 6 && t.includes(nrm(n))).sort((a, b) => b[1].length - a[1].length)[0];
  if (fx) return fx[0];
  let ach = null;
  for (const b of S.d.bancos) {
    const n = nrm(b.nome).replace(/^ banco /, ' '), ks = (b.contas || []).filter(k => k.id);
    if (n.length >= 5 && ks.length && t.includes(n) && (!ach || n.length > ach[0].length)) ach = [n, ks];
  }
  if (!ach) return '';
  return 'conta:' + (ach[1].find(k => k.pessoa && t.includes(nrm(k.pessoa))) || ach[1][0]).id;
}
export function benefitSource(b, d = S.d) {
  const o = String(b.origem || '');
  if (o.startsWith('fixo:')) {
    const r = d.recorrencias.find(x => x.id === o.slice(5));
    if (!r) return { tipo: 'fixo', nome: 'Fixo apagado', ativa: false };
    return { tipo: 'fixo', nome: r.descricao || 'Fixo', ativa: stillValid(r, ymToday()) };
  }
  if (o.startsWith('conta:')) {
    for (const bc of d.bancos) for (const c of bc.contas || []) if (c.id === o.slice(6)) {
      return { tipo: 'conta', nome: (bc.nome || 'Banco') + (c.pessoa ? ' · ' + c.pessoa : '') + (c.cartao && c.cartao_nivel ? ' · ' + c.cartao_nivel : c.nivel ? ' · ' + c.nivel : ''), ativa: true };
    }
    return { tipo: 'conta', nome: 'Conta apagada', ativa: false };
  }
  return { tipo: '', nome: '', ativa: true };
}
/* Milhas: um benefício do tipo milhas é um programa de milhas ou pontos de uma pessoa: o saldo (do print ou digitado, em saldo_em; os resgates
   depois dele descontam), as que vencem, o nível e o próximo (quanto pede, quanto tem), o cartão que acumula (origem) e, lidos da página oficial, as
   vantagens do nível, a tabela de resgate e como trocar. A mesma conta do calc.py (milhas_de, metas_milhas). */
export function milesOf(b, h = today()) {
  const since = pData(b.saldo_em);
  let redeemed = 0;
  for (const u of b.usos || []) { const d = pData(u && u.data); if (d && (!since || d >= since)) redeemed += +u.qtd || 0; }
  const balance = Math.max(0, Math.round((+b.saldo || 0) - redeemed));
  const batches = (b.vencem || []).map(v => ({ qtd: Math.round(+(v && v.qtd) || 0), data: v && v.data })).filter(v => v.qtd > 0 && pData(v.data) && pData(v.data) >= h)
    .sort((a, c) => String(a.data).localeCompare(String(c.data)));
  const p = b.proximo || {}, asks = Math.round(+p.pede || 0), has = Math.round(+p.tem || 0);
  const nextItem = p.nivel && asks > 0 ? { nivel: String(p.nivel), pede: asks, tem: has, falta: Math.max(0, asks - has), pct: Math.round(Math.min(100, Math.max(0, has) / asks * 100) * 10) / 10,
    ja: has >= asks, unidade: p.unidade === 'trechos' ? 'trechos' : 'milhas' } : null;
  const swaps = (b.resgates || []).filter(r => r && r.nome && +r.milhas > 0).map(r => ({ nome: String(r.nome), milhas: Math.round(+r.milhas), trecho: String(r.trecho || '') }))
    .sort((a, c) => a.milhas - c.milhas);
  return { saldo: balance, vence: batches[0] || null, proximo: nextItem, da: swaps.filter(r => r.milhas <= balance), falta: swaps.find(r => r.milhas > balance) || null };
}
export const isMiles = b => b && b.tipo === 'milhas';
export const milesName = b => (b.nome || 'Milhas') + (b.pessoa ? ' · ' + b.pessoa : '');
// o próximo nível de cada programa também é uma oportunidade (como o próximo nível de uma conta)
export function milesGoals(d = S.d) {
  return (d.beneficios || []).filter(b => isMiles(b) && b.id).map(b => ({ b, p: milesOf(b).proximo })).filter(x => x.p)
    .map(({ b, p }) => ({ id: 'milhas:' + b.id, origem: b.origem || '', tipo: 'milhas', valor: p.pede, ganha: p.nivel, nivel: true, milhas: b.id }));
}
/* Oportunidades (Mais › Benefícios): o que falta para ganhar mais. investido: ter um valor no banco (a anuidade grátis
   com R$ 50 mil investidos; o próximo nível da conta, de Editar banco); gasto: gastar um valor por mês no cartão (a sala
   VIP gastando R$ 3 mil); plano: um plano mais caro do mesmo fixo (o de 2 TB por R$ 120 em vez de R$ 100). A conta é a
   mesma do calc.py (progresso_meta, gasto_cartao, investido_na_conta). */
/* O gasto médio por mês nos cartões escolhidos da conta. Crédito: as compras no cartão, sem o pagamento da própria fatura (um estorno desconta).
   Débito: as despesas da conta fora do cartão, sem os fixos, os aportes, os ajustes, os descontos e o pagamento da fatura. Só os meses com algum
   gasto entram na média; sem nenhum, null. Os meses são os do caixa, do começo ao fim (com O mês fecha, o de agora ainda não fechou e fica de fora).
   (gasto_conta no calc.py) */
const OUTSIDE_DEBIT = l => !!(l.ajuste || isContribution(l) || l.recorrencia || l.vinculo || l.desconto || l.pagamento_fatura === true || RE_STATEMENT_PAY.test(noAccent(l.descricao || '')));
function expenseInAccount(accountId, cardList, h = today(), months = 3) {
  const ym = compYm(iso(h)), by = new Map(), cred = cardList.includes('credito'), deb = cardList.includes('debito');
  for (const l of entriesBetween(addYm(ym, -months), addYm(ym, -1))) {
    if (l.conta !== accountId) continue;
    let s;
    if (l.cartao) { if (!cred || isStatementPayment(l, true)) continue; s = isRec(l) ? -1 : 1; }
    else { if (!deb || isRec(l) || OUTSIDE_DEBIT(l)) continue; s = 1; }
    const m = compYm(l.dc);
    by.set(m, (by.get(m) || 0) + s * (+l.valor || 0));
  }
  return by.size ? r2([...by.values()].reduce((a, b) => a + b, 0) / by.size) : null;
}
// os cartões de uma oportunidade, só os que a conta tem; uma de gasto de antes (sem a lista), o crédito; a lista vazia é o Nenhum: no
// gasto, todo gasto da conta
export const GOAL_CARDS = ['debito', 'credito'];
export const cardsOfAccount = c => GOAL_CARDS.filter(x => x === 'credito' ? !!(c && c.cartao) : !!c && c.debito !== false);
export const cardList = m => Array.isArray(m.cartoes) ? m.cartoes : m.tipo === 'gasto' ? ['credito'] : [];
export function goalCards(m, c) {
  const q = cardList(m);
  return GOAL_CARDS.filter(x => q.includes(x) && cardsOfAccount(c).includes(x));
}
export const onCards = q => { q = q || ['credito']; return !q.length ? 'na conta' : q.includes('debito') ? (q.includes('credito') ? 'no débito e no crédito' : 'no débito') : 'no crédito'; };
// Os cartões de uma oportunidade de investido (só para lembrar a qual cartão ela vale)
export const cardNames = q => !(q || []).length ? '' : q.length > 1 ? 'cartões de débito e crédito' : q[0] === 'debito' ? 'cartão de débito' : 'cartão de crédito';
export const monthlyRec = r => (+r.valor || 0) / recurringMonths(r);
// o próximo nível de cada conta (Próximo nível e Investimento pedido, em Editar banco) também é uma oportunidade de investir
export function accountGoals(d = S.d) {
  return d.bancos.flatMap(b => (b.contas || []).filter(c => c && c.id && c.meta_nivel && +c.meta_valor > 0)
    .map(c => ({ id: 'nivel:' + c.id, origem: 'conta:' + c.id, tipo: 'investido', valor: +c.meta_valor, ganha: String(c.meta_nivel), nivel: true })));
}
// {tem, pede, falta, pct, ja (já dá), sem (sem como saber: origem, cartao ou faturas)}
export const goalMonths = m => recurringMonths({ freq: m.periodo === 'ano' ? 'anual' : m.periodo, cada: m.cada });  // de quantos meses é o valor
export function goalProgress(m, d = S.d, h = today()) {
  const o = String(m.origem || ''), asks = (+m.valor || 0) / (m.tipo === 'gasto' || m.tipo === 'plano' ? goalMonths(m) : 1);
  const out = { tem: null, pede: r2(asks), falta: r2(asks), pct: 0, ja: false, sem: '' };
  if (m.tipo === 'investido' || m.tipo === 'gasto') {
    const c = o.startsWith('conta:') ? accountOf(o.slice(6)) : null;
    if (!c) return Object.assign(out, { sem: 'origem' });
    let has;
    if (m.tipo === 'investido') has = investedInAccount(c, c.banco, d);
    else {
      const q = goalCards(m, c), allItems = !cardList(m).length;
      if (!allItems && !q.length) return Object.assign(out, { sem: 'cartao' });
      has = expenseInAccount(c.id, allItems ? GOAL_CARDS : q, h);
      if (has == null) return Object.assign(out, { sem: 'faturas' });
    }
    return Object.assign(out, { tem: r2(has), falta: r2(Math.max(0, asks - has)), pct: asks > 0 ? Math.round(Math.min(100, Math.max(0, has) / asks * 100) * 10) / 10 : 0, ja: has >= asks });
  }
  if (m.tipo === 'milhas') {
    const b = (d.beneficios || []).find(x => x.id === m.milhas), p = b ? milesOf(b, h).proximo : null;
    if (!p) return Object.assign(out, { sem: 'origem' });
    return Object.assign(out, { tem: p.tem, pede: p.pede, falta: p.falta, pct: p.pct, ja: p.ja });
  }
  if (m.tipo === 'plano') {
    const r = o.startsWith('fixo:') ? d.recorrencias.find(x => x.id === o.slice(5)) : null;
    if (!r) return Object.assign(out, { sem: 'origem' });
    const has = monthlyRec(r);
    return Object.assign(out, { tem: r2(has), falta: r2(Math.max(0, asks - has)), ja: asks <= has });
  }
  return Object.assign(out, { sem: 'origem' });
}
export const BENEFIT_CURRENCY = { BRL: 'R$', USD: 'US$' };
// O saldo em dinheiro de um benefício também some com o olho fechado
export const qtyBen = (b, v) => b.tipo === 'saldo' ? `${BENEFIT_CURRENCY[b.moeda] || 'R$'}\u00a0${S.oculto ? OC : NF2.format(v).replace(/,00$/, '')}` : NF0.format(v);
export const nBenefits = origin => S.d.beneficios.filter(b => b.origem === origin).length;
// O cartão de que o benefício vem (Crédito Black, Débito), na linha dele
function benCards(b) {
  const c = String(b.origem || '').startsWith('conta:') ? accountOf(b.origem.slice(6)) : null, q = c && Array.isArray(b.cartoes) ? goalCards(b, c) : [];
  return q.map(x => x === 'debito' ? 'Débito' : 'Crédito' + (c.cartao_nivel ? ' ' + c.cartao_nivel : '')).join(' e ');
}
// O botão da linha redondo, só com o ícone (o .ia-b.so-ic do InventarIA); o nome no aria-label e no title
export const roundButton = (a, iconName, name, attributes = null, cls = '') =>
  html`<button type="button" class="btn peq out redondo${cls}" data-a="${a}" ${attrs(attributes)} aria-label="${name}" title="${name}">${ic(iconName)}<span class="bt-t">${name}</span></button>`;
export function benefitRow(b) {
  const c = benefitCycle(b), account = c.restante != null;
  const sub = [account ? `${qtyBen(b, +b.total || 0)} ${byDuration(renewalTxt(b))}`.trim() : 'Vantagem', withWarranty(b) ? `até ${timeMonths(warrantyMonths(b))} a mais` : '', benCards(b),
    c.vencido ? `venceu em ${fData(pData(b.validade))}` : c.fim ? `renova em ${fData(pData(c.fim))}` : c.ate ? `vale até ${fData(pData(c.ate))}` : '', b.obs || ''].filter(Boolean).join(' · ');
  const pct = account && +b.total > 0 ? Math.min(100, (c.usado / +b.total) * 100) : 0;
  return html`<div class="ben-row${c.vencido ? ' vencido' : ''}"><button class="ben-t" data-a="ben-editar" data-id="${b.id}"><b>${b.nome}</b><span>${sub}</span>${b.descricao ? html`<small class="ben-desc">${b.descricao}</small>` : ''}
      ${account ? html`<span class="ben-barra" aria-hidden="true"><i style="width:${pct.toFixed(1)}%"></i></span>` : ''}</button>
    ${account ? html`<div class="ben-v"><b>${c.restante > 0 ? 'restam ' + asText(qtyBen(b, c.restante)) : 'acabou'}</b><small>de ${qtyBen(b, +b.total || 0)}</small></div>
      ${roundButton('ben-usar', 'check', b.tipo === 'saldo' ? 'Usei' : 'Usei 1', { 'data-id': b.id, ...(c.restante > 0 && !c.vencido ? null : { disabled: true }) }, ' ben-usar')}` : ''}</div>`;
}
// uma linha de Milhas: o programa e a pessoa, o nível, o que vence e quantas trocas já dão; o saldo e o Resgatei
export function milesRow(b) {
  const m = milesOf(b);
  const sub = [b.nivel || '', m.vence ? `vencem ${NF0.format(m.vence.qtd)} em ${fData(pData(m.vence.data))}` : '',
    m.da.length ? (m.da.length === 1 ? 'dá para 1 troca' : `dá para ${m.da.length} trocas`) : ''].filter(Boolean).join(' · ');
  return html`<div class="ben-row mil-row"><button class="ben-t" data-a="ben-editar" data-id="${b.id}"><b>${milesName(b)}</b><span>${sub || 'Milhas'}</span></button>
    <div class="ben-v"><b>${NF0.format(m.saldo)}</b><small>milhas</small></div>
    <button class="btn peq out ben-usar" data-a="ben-usar" data-id="${b.id}" ?disabled=${!(m.saldo > 0)}>${ic('check', 'ic-s')}Resgatei</button></div>`;
}
// As linhas de cada grupo no quadro recuado
export const benBox = rows => html`<div class="sub-op ben-sub"><div class="sub-box ben-box">${rows}</div></div>`;
export const noBenefit = outside => html`<p class="vazio">Nenhum benefício${outside.length ? ' valendo' : ''}. Toque em Adicionar.</p>`;
export function moreBenefits() {
  requestBenefitBatch();
  // os vencidos e os de um fixo que acabou ou de uma conta que saiu: no fim, recolhidos (as milhas ficam sempre em cima)
  const ended = b => !isMiles(b) && (benefitCycle(b).vencido || (!!b.origem && !benefitSource(b).ativa));
  // Os de uma conta com cartão de crédito ficam no Benefícios de Cartões
  const general = b => !isFromCard(b);
  const M = S.d.beneficios.filter(isMiles), L = S.d.beneficios.filter(b => !isMiles(b) && !ended(b) && general(b)), outside = S.d.beneficios.filter(b => ended(b) && general(b));
  let h = doMerge(chunks([moreHeader('gift', 'Benefícios Gerais', '', L.length || M.length ? foldLabel('#beneficios > .ben-grupo > .ben-grupo-cab', '#beneficios') : ''), moreLead('O que você ganha por pagar um plano ou ter uma conta: créditos, vantagens e milhas. Toque no ✓ para descontar.')]));
  h = doMerge(h, (!L.length && !M.length) ? noBenefit(outside) : '');
  // Os grupos de dentro do cartão, com o Abrir tudo no título. Cada grupo (as milhas, cada conta ou fixo) fecha num toque no cabeçalho;
  // fechado, quantos ao lado
  h = doMerge(h, M.length ? html`<div class="ben-grupo dobra-c" data-dobra="ben-g:milhas"><div class="ben-grupo-cab">${ic('plane', 'ic-s')}<b>Milhas</b><span class="fl-val">${M.length}</span></div>${benBox(chunks(M.map(milesRow)))}</div>` : '');
  h = doMerge(h, byBenefitSource(L));
  // Sem o Novo benefício no fim (o Adicionar do alto, nesta tela, abre o Novo benefício)
  return html`<section class="card" id="beneficios">${h}${batchBlock('gerais')}${
    collapsed('ben-encerrados', 'Encerrados', outside.length, byBenefitSource(outside))}</section>${benCardsCard(ended)}${goalsCard()}`;
}
