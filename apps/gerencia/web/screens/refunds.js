/* Os reembolsos. */
import { campoData, ic } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { maisCab, maisLead, rotuloCampo } from "../components/search.js";
import { abrirFolha, fecharFolha, pintarFolha } from "../components/sheet.js";
import { persistir, recusar } from "../core/save.js";
import { REEMB_FALTA, REEMB_PRAZO, S, limparReembolso } from "../core/state.js";
import { addYm, ativaEm, contaDe, contas, corCat, diaExtenso, feitos, materializar, memo, nomeConta, ocorrencia, recPorId } from "../helpers/cash-math.js";
import { NF2, brl, corOk, diasEntre, fDataC, hoje, iso, junta, pData, plural, uid } from "../helpers/format.js";
import { planRefundDays } from "../helpers/outside-rules.js";
import { classes, html, pedacos, valorVivo } from "../shared/lit.js";
import { ABERTOS, recolhido } from "./bank-form.js";
import { semDesde } from "./cash-flow.js";
import { QUEM_REEMB, round2, ultimaConta } from "./entry-form-parts.js";
import { aviso } from "./home.js";

/* O reembolso que falta cair. A despesa guarda de quem (reembolso {a, nome, espera, prazo, pedido, entrada, voltou, ok, desistiu}); as parcelas de
   uma compra são um só. As contas do refund.py: itens, entradas e avisos */
export const reembOn = () => S.d.ajustes.reembolsos === true;
export const prazoReemb = x => x.prazo ?? (x.a === 'plano' ? planRefundDays() : REEMB_PRAZO);
const quemReemb = x => x.nome || QUEM_REEMB.find(q => q[0] === x.a)[1];
const haDias = n => n <= 0 ? 'hoje' : n === 1 ? 'ontem' : `há ${n} dias`;
export function reembolsoDe(l) {
  if ('reembolso' in l && !l.virtual) return l.reembolso || null;
  const x = l.recorrencia && recPorId().get(l.recorrencia)?.reembolso;
  return x && String(l.competencia || l.data || '').slice(0, 7) >= (x.desde || '') ? semDesde(x) : null;
}
// um por gasto. estado: pagar (o gasto ainda vai ser pago), pedir, pedido, caiu ou desistiu
const reembolsos = () => memo('reemb:' + iso(hoje()), () => {
  const h = hoje(), hj = iso(h), ls = S.d.lancamentos.filter(l => !l.pulado), f = feitos(), entram = new Map(S.d.lancamentos.filter(l => l.tipo === 'receita').map(l => [l.id, l])), juntos = new Map(), out = [];
  for (const r of S.d.recorrencias) {  // o fixo no cartão não é lançado mês a mês
    let ym = r.cartao && r.reembolso && r.reembolso.desde || '9999-99';
    for (; ym <= addYm(hj.slice(0, 7), 1); ym = addYm(ym, 1)) if (ativaEm(r, ym) && !f.has(r.id + '|' + ym)) { const o = ocorrencia(r, ym); if (o.data <= hj) ls.push(o); }
  }
  for (const l of ls) {
    const x = l.tipo === 'receita' || l.aporte || l.ajuste ? null : reembolsoDe(l), data = String(l.data || '').slice(0, 10), feito = !!(l.pago || l.cartao && data <= hj), k = l.grupo || l.id;
    if (!x || !pData(data) || !(feito || l.reembolso && !l.virtual)) continue;
    if (!juntos.has(k)) juntos.set(k, []);
    juntos.get(k).push({ data, feito, l, x });
  }
  const cmp = (a, b) => a < b ? -1 : a > b ? 1 : 0;
  for (const g of juntos.values()) {
    g.sort((a, b) => cmp(a.data, b.data) || cmp(a.l.id, b.l.id));
    const { data, l, x } = g[0], valor = round2(g.reduce((s, t) => s + (+t.l.valor || 0), 0));
    const i = { id: l.id, ids: g.map(t => t.l.id), l, x, data, nome: (l.descricao || '').trim(), valor, espera: x.espera || valor, quem: quemReemb(x), prazo: prazoReemb(x), dias: 0, passou: false, voltou: 0, dia: data };
    if (x.desistiu) Object.assign(i, { estado: 'desistiu', dia: x.desistiu });
    else if (x.ok && entram.has(x.entrada)) { const e = +entram.get(x.entrada).valor || 0; Object.assign(i, { estado: 'caiu', dia: x.ok, voltou: round2(Math.min(x.voltou || e, e)) }); }
    else if (x.pedido) { i.estado = 'pedido'; i.dia = x.pedido; i.dias = Math.max(0, diasEntre(pData(x.pedido), h)); i.passou = i.prazo > 0 && i.dias > i.prazo; }
    else if (g.some(t => t.feito)) { i.estado = 'pedir'; i.dias = Math.max(0, diasEntre(pData(data), h)); }
    else i.estado = 'pagar';
    i.fechado = i.estado === 'caiu' || i.estado === 'desistiu';
    out.push(i);
  }
  const ordem = { pedir: 1, pedido: 2, pagar: 3 }, vez = i => i.passou ? 0 : ordem[i.estado];
  out.sort((a, b) => cmp(a.dia, b.dia) || cmp(a.id, b.id));
  return [...out.filter(i => !i.fechado).sort((a, b) => vez(a) - vez(b)), ...out.filter(i => i.fechado).reverse()];
});
export const reembAbertos = () => reembOn() ? reembolsos().filter(i => !i.fechado) : [];
const estadoReemb = i => ({ pagar: 'Falta pagar o gasto', pedir: 'Falta pedir', pedido: `Pedido ${haDias(i.dias)}`, desistiu: 'Não vai voltar', caiu: `Voltou ${brl(i.voltou)}` })[i.estado];
// os recebimentos que podem ser o reembolso, do mais parecido ao menos: nada fecha sozinho, a pessoa confirma
function entradasReemb(i) {
  const hj = iso(hoje()), ja = new Map(), palavras = t => semAcento(t).split(/[^a-z0-9]+/).filter(p => p.length > 3), nomes = new Set(palavras(i.quem)), cmp = (a, b) => a < b ? -1 : a > b ? 1 : 0;
  for (const o of reembolsos()) if (o.estado === 'caiu' && o.id !== i.id) ja.set(o.x.entrada, round2((ja.get(o.x.entrada) || 0) + o.voltou));
  return S.d.lancamentos.map(l => {
    const data = String(l.data || '').slice(0, 10), valor = round2(l.valor), livre = round2(valor - (ja.get(l.id) || 0));
    if (l.tipo !== 'receita' || l.pulado || l.ajuste || l.dif_fatura || !(l.pago || l.cartao) || data < i.data || data > hj || livre <= 0) return null;
    let p = Math.abs(livre - i.espera) / Math.max(livre, i.espera);
    if (l.categoria === 'c-reembolso') p -= 0.5;
    if (palavras(l.descricao).some(t => t.startsWith('reembols') || nomes.has(t))) p -= 0.3;
    return { id: l.id, l, data, valor, livre, sugere: Math.min(livre, i.valor), pontos: Math.floor(p * 10000 + 0.5) };
  }).filter(Boolean).sort((a, b) => a.pontos - b.pontos || cmp(b.data, a.data) || cmp(a.id, b.id));
}
// no Agora, uma linha para cada coisa que pede ação; o número vermelho conta os reembolsos
export function avisosReembolso() {
  const ls = reembAbertos(), passou = ls.filter(i => i.passou), falta = ls.filter(i => i.estado === 'pedir' && i.dias >= REEMB_FALTA), ir = { 'data-a': 'mais-tela', 'data-v': 'reembolsos' };
  const um = (x, tom, icone, uma, varias, feito) => !x.length ? [] : [aviso(x.length, ir, tom, icone, x.length === 1 ? uma : varias,
    x.length === 1 ? junta([x[0].nome, x[0].quem, `${feito} ${haDias(x[0].dias)}`]) : x.map(i => i.nome).join(', '), html`<div class="op-n${tom === 'alerta' ? ' alerta' : ''}">${brl(x.reduce((s, i) => s + i.espera, 0))}</div>`)];
  return [...um(passou, 'alerta', 'hourglass', 'Um reembolso passou do prazo', `${passou.length} reembolsos passaram do prazo`, 'pedido'),
    ...um(falta, 'terc', 'banknote-down', 'Falta pedir um reembolso', `Falta pedir ${falta.length} reembolsos`, 'gasto')];
}
export function cardReembolsos() {
  const ls = reembolsos(), vivos = ls.filter(i => !i.fechado), fim = ls.filter(i => i.fechado);
  const linha = i => html`<button class="banco-row" data-a="lanc" data-id="${i.id}"><span class="ini" style="--c:${corCat(i.l)}">${(i.nome || '?').slice(0, 1).toUpperCase()}</span>
      <div class="op-t"><b>${i.nome}</b><span>${junta([i.quem, i.fechado ? '' : fDataC(pData(i.data)), i.ids.length > 1 ? `${i.ids.length} parcelas` : ''])}</span>
        <span class="reemb-st${i.passou || i.estado === 'pedir' && i.dias >= REEMB_FALTA ? ' alerta' : i.estado === 'caiu' ? ' ok' : ''}">${i.fechado ? junta([i.estado === 'caiu' ? 'Voltou' : 'Não vai voltar', diaExtenso(i.dia)]) : estadoReemb(i) + (i.passou ? ', passou do prazo' : '')}</span></div>
      <span class="op-n${i.estado === 'caiu' ? ' ent' : ''}">${brl(i.fechado ? i.voltou : i.espera)}</span></button>`;
  const bt = (a, icone, t, i) => html`<button class="btn out" data-a="${a}" data-id="${i.id}" aria-label="${t}: ${i.nome}">${ic(icone)}${t}</button>`;
  return html`<section class="card" id="reembolsos">${maisCab('banknote-down', 'Reembolsos', vivos.length ? brl(vivos.reduce((s, i) => s + i.espera, 0)) : '')}
    ${maisLead(vivos.length ? 'Quanto falta cair do que você vai pedir de volta.' : 'Nada falta cair. Para pedir um gasto de volta, ligue Vou pedir de volta nas Opções da despesa.')}
    ${vivos.length ? html`<div class="reemb-lista">${vivos.map(i => html`<div class="reemb">${linha(i)}${i.estado === 'pagar' ? '' : html`<div class="btns-2 reemb-btns">${i.estado === 'pedir' ? bt('reemb-pedi', 'send', 'Já pedi', i) : ''}${
      bt('reemb-caiu', 'check', 'O dinheiro caiu', i)}${bt('reemb-nao', 'x', 'Não vai voltar', i)}</div>`}</div>`)}</div>` : html`<button class="btn nova larga pe-banco" data-a="reemb-novo">${ic('plus')}Nova despesa</button>`}
    ${recolhido('reemb-fim', 'Fechados', fim.length, () => pedacos(fim.map(linha)), 'archive')}</section>`;
}
export let RB = null;
const acharReemb = id => reembolsos().find(i => i.id === id);
// muda: o reembolso novo a partir do de agora. O mês de um fixo no cartão, que não estava lançado, passa a estar
function mudarReemb(id, muda, ok) {
  return persistir(d => {
    const i = acharReemb(id);
    if (!i || i.fechado) recusar('Esse reembolso mudou em outro aparelho.', true);
    const { entrada, voltou, ok: fim, desistiu, ...x } = i.x, novo = limparReembolso(Object.assign(x, muda(d)));
    for (const k of i.ids) { const l = d.lancamentos.find(y => y.id === k); if (l) l.reembolso = Object.assign({}, novo); else d.lancamentos.push(materializar(i.l, { reembolso: novo })); }
  }, ok, true);
}
function abrirPedi(id) {
  const i = acharReemb(id);
  if (!i) return;
  RB = { id, data: iso(hoje()) };
  abrirFolha(() => ({ titulo: 'Já pedi', icone: 'send', corpo: html`<p class="acerto-diz">${junta([html`<b>${i.nome}</b>`, brl(i.espera), i.quem])}</p>
      ${campoData('reemb-data', 'Dia do pedido', RB.data, { 'data-reemb': 'data' }, { tipo: 'passado', min: i.data, max: iso(hoje()) })}
      ${i.prazo ? html`<div class="ajuda">Se o dinheiro não cair em ${plural(i.prazo, 'dia', 'dias')}, o Agora avisa.</div>` : ''}`,
    pe: html`<button class="btn pri" data-a="reemb-pedi-ok">${ic('check')}Salvar</button>` }));
}
const ENTRADAS_REEMB = 5;
function abrirCaiu(id) {
  const i = acharReemb(id);
  if (!i) return;
  RB = { id, i, es: entradasReemb(i), entrada: '', valor: i.espera, data: iso(hoje()), conta: ultimaConta('receita').conta, erros: {} };
  if (!RB.es.length) RB.entrada = 'nova';
  abrirFolha(() => {
    const e = RB.entrada, erro = k => RB.erros[k] ? html`<div class="msg-erro">${RB.erros[k]}</div>` : '';
    const linha = (v, nome, embaixo, valor) => html`<button type="button" class="banco-row reemb-e" role="radio" aria-checked="${e === v}" data-a="reemb-entrada" data-v="${v}"><span class="lmarca${e === v ? ' on' : ''}" aria-hidden="true">${ic('check')}</span>
      <div class="op-t"><b>${nome}</b><span>${embaixo}</span></div>${valor}</button>`;
    const uma = x => linha(x.id, x.l.descricao, junta([diaExtenso(x.data), nomeConta(contaDe(x.l.conta))]), html`<span class="op-n ent">${brl(x.valor)}${x.livre < x.valor ? html`<small>sobram ${brl(x.livre)}</small>` : ''}</span>`);
    const outras = RB.es.slice(ENTRADAS_REEMB), aberta = outras.some(x => x.id === e);
    if (aberta) ABERTOS.add('reemb-outras');
    return { titulo: 'O dinheiro caiu', icone: 'banknote-down', corpo: html`<p class="acerto-diz">${junta([html`<b>${i.nome}</b>`, brl(i.espera), i.quem])}</p>
        ${RB.es.length ? html`<div class="campo">${rotuloCampo('list-checks', 'Qual entrada é o reembolso?')}<div role="radiogroup" aria-label="Qual entrada é o reembolso?">${RB.es.slice(0, ENTRADAS_REEMB).map(uma)}${
          recolhido('reemb-outras', 'Outras entradas', outras.length, () => pedacos(outras.map(uma)), 'receipt')}${linha('nova', 'Lançar a entrada agora', 'Quando ela não está no Caixa', '')}</div>${erro('entrada')}</div>` : ''}
        ${e ? html`<div class="campo">${rotuloCampo('banknote-down', 'Quanto voltou', 'reemb-valor')}<div class="pref" ${classes({ erro: RB.erros.valor })}><span>R$</span><input id="reemb-valor" data-reemb="valor" inputmode="numeric" autocomplete="off" .value=${valorVivo(RB.valor ? NF2.format(RB.valor) : '')} placeholder="0,00"></div>${erro('valor')}</div>` : ''}
        ${e === 'nova' ? html`${campoData('reemb-data', 'Dia em que caiu', RB.data, { 'data-reemb': 'data' }, { tipo: 'passado', min: i.data, max: iso(hoje()) })}<div class="campo">${rotuloCampo('wallet', 'Onde entrou')}<div class="chips">
          <button type="button" class="chip${!RB.conta ? ' on' : ''}" data-a="reemb-conta" data-v="" aria-pressed="${!RB.conta}">${ic('x', 'ic-s')}Sem conta</button>${contas().map(k => html`<button type="button" class="chip${RB.conta === k.id ? ' on' : ''}" data-a="reemb-conta" data-v="${k.id}" aria-pressed="${RB.conta === k.id}" style="--c:${corOk(k.cor) || '#B5B9C2'}"><span class="bol"></span>${nomeConta(k)}</button>`)}</div></div>` : ''}`,
      pe: html`<button class="btn pri" data-a="reemb-caiu-ok">${ic('check')}Confirmar</button>` };
  });
}
function salvarCaiu() {
  const { id, i, entrada, data, conta } = RB, valor = round2(RB.valor), e = RB.es.find(x => x.id === entrada), nid = uid();
  RB.erros = !entrada ? { entrada: 'Escolha uma entrada.' } : !(valor > 0) ? { valor: 'Diga quanto voltou.' } : e && valor > e.livre ? { valor: `Dessa entrada só sobram ${brl(e.livre)}.` } : {};
  if (Object.keys(RB.erros).length) { pintarFolha(); return; }
  mudarReemb(id, d => {
    const cat = d.categorias.some(c => c.id === 'c-reembolso') ? 'c-reembolso' : '', l = e && d.lancamentos.find(x => x.id === entrada && x.tipo === 'receita' && !x.pulado);
    if (e && !l) recusar('Essa entrada mudou em outro aparelho.');
    if (!e) d.lancamentos.push({ id: nid, tipo: 'receita', descricao: `Reembolso: ${i.nome}`.slice(0, 120), valor, categoria: cat, conta, cartao: false, data, pago: true, obs: '' });
    else if (cat && ['', 'c-outros-receb'].includes(l.categoria || '')) l.categoria = cat;
    return Object.assign({ entrada: e ? entrada : nid, ok: iso(hoje()) }, e && valor !== round2(l.valor) ? { voltou: valor } : {});
  }, 'Reembolso fechado').then(ok => { if (ok) fecharFolha(); });
}
export function acaoReemb(a, id, v) {
  switch (a) {
    case 'reemb-pedi': abrirPedi(id); break;
    case 'reemb-pedi-ok': { const { data } = RB; mudarReemb(RB.id, () => ({ pedido: data }), 'Pedido anotado').then(ok => { if (ok) fecharFolha(); }); break; }
    case 'reemb-nao': mudarReemb(id, () => ({ desistiu: iso(hoje()) }), 'Fechado: não vai voltar'); break;
    case 'reemb-caiu': abrirCaiu(id); break;
    case 'reemb-entrada': { const e = RB.es.find(x => x.id === v); Object.assign(RB, { entrada: v, valor: e ? e.sugere : RB.i.espera, erros: {} }); pintarFolha(); break; }
    case 'reemb-conta': RB.conta = v; pintarFolha(); break;
    case 'reemb-caiu-ok': salvarCaiu(); break;
  }
}
