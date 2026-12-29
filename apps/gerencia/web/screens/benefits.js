/* Os benefícios. */
import { ic } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { dobrarRot, maisCab, maisLead } from "../components/search.js";
import { S } from "../core/state.js";
import { addYm, aindaVale, cadaTxt, compYm, contaDe, diasTxt, ehAporte, ehRec, lancamentosEntre, mesesFixo, numeroOutro, porTempo, ymHoje } from "../helpers/cash-math.js";
import { NF0, NF2, OC, diasEntre, fData, hoje, iso, pData } from "../helpers/format.js";
import { attrs, emTexto, html, juntar, pedacos } from "../shared/lit.js";
import { RE_PAG_FATURA, ehPagamentoFatura } from "./ai-reader.js";
import { investidoNaConta, recolhido } from "./bank-form.js";
import { blocoLote, cardCartoesBen, ehDeCartao, pedirLoteBen, porOrigemBen } from "./benefit-cards.js";
import { comGarantia, fixosBen, garantiaMeses, mesesTempo } from "./benefit-form.js";
import { cardMetas } from "./goals.js";
import { r2 } from "./opportunities.js";

/* --------- Benefícios: o que você ganha por pagar um plano (um fixo) ou ter uma conta ou um cartão (Mais › Bancos): salas VIP (quantidade),
   créditos (saldo) ou vantagens. Cada um renova todo mês, todo ano, de tantos em tantos dias ou meses ou não renova; Usei desconta. As contas são as
   do calc.py (passo_beneficio, renova_txt, ciclo_beneficio e origem_beneficio). */
export function passoBeneficio(b) {  // ['meses', 1], ['dias', 15]…; vazio, no que não renova
  if (b.renova === 'mes' || b.renova === 'ano') return ['meses', b.renova === 'mes' ? 1 : 12];
  const n = ['dias', 'meses'].includes(b.renova) && numeroOutro(b.cada, b.renova);
  return n ? [b.renova, n] : [];
}
export const renovaTxt = b => { const [un, n] = passoBeneficio(b); return !n ? '' : un === 'dias' ? diasTxt(n) : cadaTxt(n); };
const somaDias = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
export function maisMesesD(d, n) { const m = d.getMonth() + n, a = d.getFullYear() + Math.floor(m / 12), mm = ((m % 12) + 12) % 12; const ult = new Date(a, mm + 1, 0).getDate(); return new Date(a, mm, Math.min(d.getDate(), ult)); }
export function cicloBeneficio(b, h = hoje()) {
  const ancora = pData(b.desde) || h, [un, passo] = passoBeneficio(b);
  let inicio = ancora, fim = null;
  if (un === 'dias') { inicio = somaDias(ancora, Math.max(0, Math.floor(diasEntre(ancora, h) / passo)) * passo); fim = somaDias(inicio, passo); }
  else if (passo) { let k = 0; while (maisMesesD(ancora, (k + 1) * passo) <= h) k++; inicio = maisMesesD(ancora, k * passo); fim = maisMesesD(ancora, (k + 1) * passo); }
  let usado = 0;
  for (const u of b.usos || []) { const d = pData(u && u.data); if (d && d >= inicio && (!fim || d < fim)) usado += +u.qtd || 0; }
  const validade = pData(b.validade), ates = [fim ? somaDias(fim, -1) : null, validade].filter(Boolean);
  const ate = ates.length ? ates.reduce((a, x) => (x < a ? x : a)) : null, conta = ['contagem', 'saldo'].includes(b.tipo);
  return { inicio: iso(inicio), fim: fim ? iso(fim) : null, usado: r2(usado), restante: conta ? r2(Math.max(0, (+b.total || 0) - usado)) : null,
    ate: ate ? iso(ate) : null, vencido: !!(validade && validade < h) };
}
// a origem pelo nome escrito, na prévia (a regra do beneficios.origem_pelo_nome do servidor): o fixo mais comprido; senão o
// banco, com a conta da pessoa citada ou a primeira
export function simOrigem(texto) {
  const nrm = x => ' ' + semAcento(x).replace(/[^a-z0-9]+/g, ' ').trim() + ' ', t = nrm(texto);
  const fx = fixosBen('').filter(([, n]) => nrm(n).length >= 6 && t.includes(nrm(n))).sort((a, b) => b[1].length - a[1].length)[0];
  if (fx) return fx[0];
  let ach = null;
  for (const b of S.d.bancos) {
    const n = nrm(b.nome).replace(/^ banco /, ' '), ks = (b.contas || []).filter(k => k.id);
    if (n.length >= 5 && ks.length && t.includes(n) && (!ach || n.length > ach[0].length)) ach = [n, ks];
  }
  if (!ach) return '';
  return 'conta:' + (ach[1].find(k => k.pessoa && t.includes(nrm(k.pessoa))) || ach[1][0]).id;
}
export function origemBeneficio(b, d = S.d) {
  const o = String(b.origem || '');
  if (o.startsWith('fixo:')) {
    const r = d.recorrencias.find(x => x.id === o.slice(5));
    if (!r) return { tipo: 'fixo', nome: 'Fixo apagado', ativa: false };
    return { tipo: 'fixo', nome: r.descricao || 'Fixo', ativa: aindaVale(r, ymHoje()) };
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
export function milhasDe(b, h = hoje()) {
  const desde = pData(b.saldo_em);
  let resgatado = 0;
  for (const u of b.usos || []) { const d = pData(u && u.data); if (d && (!desde || d >= desde)) resgatado += +u.qtd || 0; }
  const saldo = Math.max(0, Math.round((+b.saldo || 0) - resgatado));
  const lotes = (b.vencem || []).map(v => ({ qtd: Math.round(+(v && v.qtd) || 0), data: v && v.data })).filter(v => v.qtd > 0 && pData(v.data) && pData(v.data) >= h)
    .sort((a, c) => String(a.data).localeCompare(String(c.data)));
  const p = b.proximo || {}, pede = Math.round(+p.pede || 0), tem = Math.round(+p.tem || 0);
  const proximo = p.nivel && pede > 0 ? { nivel: String(p.nivel), pede, tem, falta: Math.max(0, pede - tem), pct: Math.round(Math.min(100, Math.max(0, tem) / pede * 100) * 10) / 10,
    ja: tem >= pede, unidade: p.unidade === 'trechos' ? 'trechos' : 'milhas' } : null;
  const trocas = (b.resgates || []).filter(r => r && r.nome && +r.milhas > 0).map(r => ({ nome: String(r.nome), milhas: Math.round(+r.milhas), trecho: String(r.trecho || '') }))
    .sort((a, c) => a.milhas - c.milhas);
  return { saldo, vence: lotes[0] || null, proximo, da: trocas.filter(r => r.milhas <= saldo), falta: trocas.find(r => r.milhas > saldo) || null };
}
export const ehMilhas = b => b && b.tipo === 'milhas';
export const nomeMilhas = b => (b.nome || 'Milhas') + (b.pessoa ? ' · ' + b.pessoa : '');
// o próximo nível de cada programa também é uma oportunidade (como o próximo nível de uma conta)
export function metasMilhas(d = S.d) {
  return (d.beneficios || []).filter(b => ehMilhas(b) && b.id).map(b => ({ b, p: milhasDe(b).proximo })).filter(x => x.p)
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
const DEBITO_FORA = l => !!(l.ajuste || ehAporte(l) || l.recorrencia || l.vinculo || l.desconto || l.pagamento_fatura === true || RE_PAG_FATURA.test(semAcento(l.descricao || '')));
function gastoNaConta(contaId, cartoes, h = hoje(), meses = 3) {
  const ym = compYm(iso(h)), por = new Map(), cred = cartoes.includes('credito'), deb = cartoes.includes('debito');
  for (const l of lancamentosEntre(addYm(ym, -meses), addYm(ym, -1))) {
    if (l.conta !== contaId) continue;
    let s;
    if (l.cartao) { if (!cred || ehPagamentoFatura(l, true)) continue; s = ehRec(l) ? -1 : 1; }
    else { if (!deb || ehRec(l) || DEBITO_FORA(l)) continue; s = 1; }
    const m = compYm(l.dc);
    por.set(m, (por.get(m) || 0) + s * (+l.valor || 0));
  }
  return por.size ? r2([...por.values()].reduce((a, b) => a + b, 0) / por.size) : null;
}
// os cartões de uma oportunidade, só os que a conta tem; uma de gasto de antes (sem a lista), o crédito; a lista vazia é o Nenhum: no
// gasto, todo gasto da conta
export const CARTOES_META = ['debito', 'credito'];
export const cartoesDaConta = c => CARTOES_META.filter(x => x === 'credito' ? !!(c && c.cartao) : !!c && c.debito !== false);
export const listaCartoes = m => Array.isArray(m.cartoes) ? m.cartoes : m.tipo === 'gasto' ? ['credito'] : [];
export function cartoesMeta(m, c) {
  const q = listaCartoes(m);
  return CARTOES_META.filter(x => q.includes(x) && cartoesDaConta(c).includes(x));
}
export const noCartoes = q => { q = q || ['credito']; return !q.length ? 'na conta' : q.includes('debito') ? (q.includes('credito') ? 'no débito e no crédito' : 'no débito') : 'no crédito'; };
// Os cartões de uma oportunidade de investido (só para lembrar a qual cartão ela vale)
export const nomeCartoes = q => !(q || []).length ? '' : q.length > 1 ? 'cartões de débito e crédito' : q[0] === 'debito' ? 'cartão de débito' : 'cartão de crédito';
export const mensalRec = r => (+r.valor || 0) / mesesFixo(r);
// o próximo nível de cada conta (Próximo nível e Investimento pedido, em Editar banco) também é uma oportunidade de investir
export function metasConta(d = S.d) {
  return d.bancos.flatMap(b => (b.contas || []).filter(c => c && c.id && c.meta_nivel && +c.meta_valor > 0)
    .map(c => ({ id: 'nivel:' + c.id, origem: 'conta:' + c.id, tipo: 'investido', valor: +c.meta_valor, ganha: String(c.meta_nivel), nivel: true })));
}
// {tem, pede, falta, pct, ja (já dá), sem (sem como saber: origem, cartao ou faturas)}
export const mesesMeta = m => mesesFixo({ freq: m.periodo === 'ano' ? 'anual' : m.periodo, cada: m.cada });  // de quantos meses é o valor
export function progressoMeta(m, d = S.d, h = hoje()) {
  const o = String(m.origem || ''), pede = (+m.valor || 0) / (m.tipo === 'gasto' || m.tipo === 'plano' ? mesesMeta(m) : 1);
  const out = { tem: null, pede: r2(pede), falta: r2(pede), pct: 0, ja: false, sem: '' };
  if (m.tipo === 'investido' || m.tipo === 'gasto') {
    const c = o.startsWith('conta:') ? contaDe(o.slice(6)) : null;
    if (!c) return Object.assign(out, { sem: 'origem' });
    let tem;
    if (m.tipo === 'investido') tem = investidoNaConta(c, c.banco, d);
    else {
      const q = cartoesMeta(m, c), todos = !listaCartoes(m).length;
      if (!todos && !q.length) return Object.assign(out, { sem: 'cartao' });
      tem = gastoNaConta(c.id, todos ? CARTOES_META : q, h);
      if (tem == null) return Object.assign(out, { sem: 'faturas' });
    }
    return Object.assign(out, { tem: r2(tem), falta: r2(Math.max(0, pede - tem)), pct: pede > 0 ? Math.round(Math.min(100, Math.max(0, tem) / pede * 100) * 10) / 10 : 0, ja: tem >= pede });
  }
  if (m.tipo === 'milhas') {
    const b = (d.beneficios || []).find(x => x.id === m.milhas), p = b ? milhasDe(b, h).proximo : null;
    if (!p) return Object.assign(out, { sem: 'origem' });
    return Object.assign(out, { tem: p.tem, pede: p.pede, falta: p.falta, pct: p.pct, ja: p.ja });
  }
  if (m.tipo === 'plano') {
    const r = o.startsWith('fixo:') ? d.recorrencias.find(x => x.id === o.slice(5)) : null;
    if (!r) return Object.assign(out, { sem: 'origem' });
    const tem = mensalRec(r);
    return Object.assign(out, { tem: r2(tem), falta: r2(Math.max(0, pede - tem)), ja: pede <= tem });
  }
  return Object.assign(out, { sem: 'origem' });
}
export const MOEDA_BEN = { BRL: 'R$', USD: 'US$' };
// O saldo em dinheiro de um benefício também some com o olho fechado
export const qtdBen = (b, v) => b.tipo === 'saldo' ? `${MOEDA_BEN[b.moeda] || 'R$'}\u00a0${S.oculto ? OC : NF2.format(v).replace(/,00$/, '')}` : NF0.format(v);
export const nBeneficios = origem => S.d.beneficios.filter(b => b.origem === origem).length;
// O cartão de que o benefício vem (Crédito Black, Débito), na linha dele
function cartoesBen(b) {
  const c = String(b.origem || '').startsWith('conta:') ? contaDe(b.origem.slice(6)) : null, q = c && Array.isArray(b.cartoes) ? cartoesMeta(b, c) : [];
  return q.map(x => x === 'debito' ? 'Débito' : 'Crédito' + (c.cartao_nivel ? ' ' + c.cartao_nivel : '')).join(' e ');
}
// O botão da linha redondo, só com o ícone (o .ia-b.so-ic do InventarIA); o nome no aria-label e no title
export const botaoRedondo = (a, icone, nome, attributes = null, cls = '') =>
  html`<button type="button" class="btn peq out redondo${cls}" data-a="${a}" ${attrs(attributes)} aria-label="${nome}" title="${nome}">${ic(icone)}<span class="bt-t">${nome}</span></button>`;
export function linhaBeneficio(b) {
  const c = cicloBeneficio(b), conta = c.restante != null;
  const sub = [conta ? `${qtdBen(b, +b.total || 0)} ${porTempo(renovaTxt(b))}`.trim() : 'Vantagem', comGarantia(b) ? `até ${mesesTempo(garantiaMeses(b))} a mais` : '', cartoesBen(b),
    c.vencido ? `venceu em ${fData(pData(b.validade))}` : c.fim ? `renova em ${fData(pData(c.fim))}` : c.ate ? `vale até ${fData(pData(c.ate))}` : '', b.obs || ''].filter(Boolean).join(' · ');
  const pct = conta && +b.total > 0 ? Math.min(100, (c.usado / +b.total) * 100) : 0;
  return html`<div class="ben-row${c.vencido ? ' vencido' : ''}"><button class="ben-t" data-a="ben-editar" data-id="${b.id}"><b>${b.nome}</b><span>${sub}</span>${b.descricao ? html`<small class="ben-desc">${b.descricao}</small>` : ''}
      ${conta ? html`<span class="ben-barra" aria-hidden="true"><i style="width:${pct.toFixed(1)}%"></i></span>` : ''}</button>
    ${conta ? html`<div class="ben-v"><b>${c.restante > 0 ? 'restam ' + emTexto(qtdBen(b, c.restante)) : 'acabou'}</b><small>de ${qtdBen(b, +b.total || 0)}</small></div>
      ${botaoRedondo('ben-usar', 'check', b.tipo === 'saldo' ? 'Usei' : 'Usei 1', { 'data-id': b.id, ...(c.restante > 0 && !c.vencido ? null : { disabled: true }) }, ' ben-usar')}` : ''}</div>`;
}
// uma linha de Milhas: o programa e a pessoa, o nível, o que vence e quantas trocas já dão; o saldo e o Resgatei
export function linhaMilhas(b) {
  const m = milhasDe(b);
  const sub = [b.nivel || '', m.vence ? `vencem ${NF0.format(m.vence.qtd)} em ${fData(pData(m.vence.data))}` : '',
    m.da.length ? (m.da.length === 1 ? 'dá para 1 troca' : `dá para ${m.da.length} trocas`) : ''].filter(Boolean).join(' · ');
  return html`<div class="ben-row mil-row"><button class="ben-t" data-a="ben-editar" data-id="${b.id}"><b>${nomeMilhas(b)}</b><span>${sub || 'Milhas'}</span></button>
    <div class="ben-v"><b>${NF0.format(m.saldo)}</b><small>milhas</small></div>
    <button class="btn peq out ben-usar" data-a="ben-usar" data-id="${b.id}" ?disabled=${!(m.saldo > 0)}>${ic('check', 'ic-s')}Resgatei</button></div>`;
}
// As linhas de cada grupo no quadro recuado
export const caixaBen = linhas => html`<div class="sub-op ben-sub"><div class="sub-box ben-box">${linhas}</div></div>`;
export const semBeneficio = fora => html`<p class="vazio">Nenhum benefício${fora.length ? ' valendo' : ''}. Toque em Adicionar.</p>`;
export function maisBeneficios() {
  pedirLoteBen();
  // os vencidos e os de um fixo que acabou ou de uma conta que saiu: no fim, recolhidos (as milhas ficam sempre em cima)
  const encerrado = b => !ehMilhas(b) && (cicloBeneficio(b).vencido || (!!b.origem && !origemBeneficio(b).ativa));
  // Os de uma conta com cartão de crédito ficam no Benefícios de Cartões
  const geral = b => !ehDeCartao(b);
  const M = S.d.beneficios.filter(ehMilhas), L = S.d.beneficios.filter(b => !ehMilhas(b) && !encerrado(b) && geral(b)), fora = S.d.beneficios.filter(b => encerrado(b) && geral(b));
  let h = juntar(pedacos([maisCab('gift', 'Benefícios Gerais', '', L.length || M.length ? dobrarRot('#beneficios > .ben-grupo > .ben-grupo-cab', '#beneficios') : ''), maisLead('O que você ganha por pagar um plano ou ter uma conta: créditos, vantagens e milhas. Toque no ✓ para descontar.')]));
  h = juntar(h, (!L.length && !M.length) ? semBeneficio(fora) : '');
  // Os grupos de dentro do cartão, com o Abrir tudo no título. Cada grupo (as milhas, cada conta ou fixo) fecha num toque no cabeçalho;
  // fechado, quantos ao lado
  h = juntar(h, M.length ? html`<div class="ben-grupo dobra-c" data-dobra="ben-g:milhas"><div class="ben-grupo-cab">${ic('plane', 'ic-s')}<b>Milhas</b><span class="fl-val">${M.length}</span></div>${caixaBen(pedacos(M.map(linhaMilhas)))}</div>` : '');
  h = juntar(h, porOrigemBen(L));
  // Sem o Novo benefício no fim (o Adicionar do alto, nesta tela, abre o Novo benefício)
  return html`<section class="card" id="beneficios">${h}${blocoLote('gerais')}${
    recolhido('ben-encerrados', 'Encerrados', fora.length, porOrigemBen(fora))}</section>${cardCartoesBen(encerrado)}${cardMetas()}`;
}
