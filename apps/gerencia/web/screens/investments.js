/* Os Investimentos: a carteira, os filtros e a reserva. */
import { nadaAchado } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { cabecalho, tagDono } from "../components/header.js";
import { semAcento } from "../components/photos.js";
import { iaOn, rotIc, temTudo } from "../components/search.js";
import { abrirFolha } from "../components/sheet.js";
import { alternarDobra } from "../components/tabs-and-folds.js";
import { nomeCatBem } from "../core/constants.js";
import { S } from "../core/state.js";
import { addYm, aporteMensal, compHoje, ehAporte, ehEntrada, lancamentosCompetencia, mesesFixo, recPorId, valorSaida, ymHoje } from "../helpers/cash-math.js";
import { brl, corOk, diasEntre, fData, fDataC, hoje, iso, junta, pData, plural, store } from "../helpers/format.js";
import { bancoDe, chipPessoa, dono, perdeMesInv, pessoas, porEscopo, rendeMes, rotuloTaxa, taxaAnual, tipoDe, valorHoje } from "../helpers/investments-math.js";
import { emTexto, html, juntar, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { bancoDoInvest } from "./bank-form.js";
import { deVezEmQuando, fraseVariacao } from "./cash-flow.js";
import { agruparHtml, filtrosHtml } from "./cash.js";
import { QUEM_G, grupoFil, segQuem } from "./charts.js";
import { btOutro, numOutro, round2 } from "./entry-form-parts.js";
import { avisoSemBens, bensOn } from "./house-goods.js";
import { aporteInfo, chaveIR, chaveSemBens, comBensG, grafComposicao, grafEvolucao } from "./investments-charts.js";

/* ------------------------------------------------------------------ Investimentos */
function listaFiltrada() {
  const u = S.ui;
  let l = porEscopo(u.filtro === 'meus' ? 'meu' : u.filtro === 'terc' ? 'terc' : 'tudo');
  if (u.filtro === 'terc' && u.pessoa) l = l.filter(i => dono(i) === u.pessoa);
  if (u.banco) l = l.filter(i => (i.banco || '-') === u.banco); // "-": Sem banco
  if (u.gSemBens) l = l.filter(i => i.tipo !== 'bens');
  const q = semAcento(u.busca);
  if (q) l = l.filter(i => temTudo(semAcento([i.nome, bancoDe(i.banco)?.nome, tipoDe(i.tipo).nome, dono(i), i.obs].join(' ')), q));
  return l.map(i => ({ i, v: valorHoje(i) })).sort((a, b) => b.v - a.v);
}

// O Agrupar por da Carteira, no cartão do Filtros; cada grupo fecha (gerencia.inv-grupos)
const INV_AGRUPAR = [['banco', 'Banco', 'bank'], ['quem', 'De quem', 'user'], ['vencimento', 'Vencimento', 'calendar'], ['nenhum', 'Nenhum', 'x']];
const invAgrupar = () => { const v = store.get('agrupar', {}).invest; return INV_AGRUPAR.some(o => o[0] === v) ? v : 'banco'; };
const VENC_GRUPOS = [['venceu', 'Venceu', 'alert', 'var(--danger)'], ['mes', 'Este mês', 'calendar', 'var(--terc)'], ['prox', 'Mês que vem', 'calendar', 'var(--accent)'],
  ['ano', 'Nos próximos 12 meses', 'calendar', 'var(--accent)'], ['depois', 'Mais tarde', 'calendar', '#B5B9C2'], ['sem', 'Sem vencimento', 'clock', '#B5B9C2']];
function grupoVencimento(i) {
  const v = pData(i.vencimento);
  if (!v) return 'sem';
  const h = hoje();
  if (v < h) return 'venceu';
  const ym = iso(v).slice(0, 7), y0 = ymHoje();
  return ym === y0 ? 'mes' : ym === addYm(y0, 1) ? 'prox' : ym <= addYm(y0, 12) ? 'ano' : 'depois';
}
function gruposCarteira(l, como, bens) {
  const fechados = new Set(store.get('inv-grupos', []));
  const grupo = (id, nome, icone, cor, n, soma, corpo) => {
    const off = fechados.has(id);
    return html`<section class="cx-grupo inv-grupo${off ? ' fechado' : ''}"><button class="cx-grupo-h" tabindex="-1" data-a="inv-grupo" data-v="${id}" aria-expanded="${!off}">
      <span class="ini" style="--c:${cor}">${ic(icone)}</span><span class="cx-grupo-t"><b>${nome}</b><span>${plural(n, 'investimento', 'investimentos')}</span></span>
      <span class="cx-grupo-v">${brl(soma, 0)}</span></button>${off ? '' : html`<div class="inv-lista">${corpo}</div>`}</section>`;
  };
  // No Nenhum, a Carteira toda num grupo só, Investimentos (os bens da casa dentro dele, no fim)
  if (como === 'nenhum') {
    return html`<div class="inv-grupos um">${grupo('nenhum:todos', 'Investimentos', 'trend', 'var(--accent)', l.length + (bens ? 1 : 0), l.reduce((s, x) => s + x.v, 0) + (bens ? S.bens.hoje || 0 : 0),
      pedacos([l.map(x => cardInv(x.i, x.v)), bens ? cardBensInventaria() : '']))}</div>`;
  }
  const chave = x => como === 'banco' ? x.i.banco || '' : como === 'quem' ? dono(x.i) : grupoVencimento(x.i);
  const info = k => {
    if (como === 'banco') { const b = bancoDe(k); return b ? [b.nome, 'bank', corOk(b.cor) || '#B5B9C2'] : ['Sem banco', 'wallet', '#B5B9C2']; }
    if (como === 'quem') return k === 'Meu' ? ['Meus', 'user', 'var(--accent)'] : [k, 'users', 'var(--terc)'];
    const g = VENC_GRUPOS.find(x => x[0] === k); return [g[1], g[2], g[3]];
  };
  const m = new Map();
  for (const x of l) { const k = chave(x); if (!m.has(k)) m.set(k, []); m.get(k).push(x); }
  const ordem = como === 'vencimento' ? VENC_GRUPOS.map(g => g[0]).filter(k => m.has(k))
    : [...m.keys()].sort((a, b) => (como === 'quem' ? (b === 'Meu') - (a === 'Meu') : (a === '') - (b === '')) || info(a)[0].localeCompare(info(b)[0], 'pt-BR'));
  // Os grupos numa .inv-grupos, lado a lado no computador; com um grupo só (.um), ele usa a largura toda
  const n = ordem.length + (bens ? 1 : 0);
  return html`<div class="inv-grupos${n < 2 ? ' um' : ''}" data-resultados>${ordem.map(k => { const xs = m.get(k), [nome, icone, cor] = info(k);
    return grupo(como + ':' + (k || '-'), nome, icone, cor, xs.length, xs.reduce((s, x) => s + x.v, 0), pedacos(xs.map(x => cardInv(x.i, x.v)))); })}${
    bens ? grupo(como + ':_bens', 'Bens da casa', 'sofa', '#B5B9C2', 1, S.bens.hoje || 0, cardBensInventaria()) : ''}</div>`;
}

export function telaInvest() {
  const u = S.ui, d = S.d;
  if (!d.investimentos.length) {
    return html`${cabecalho('Investimentos')}<div class="vazio">Nenhum investimento.<br><br>
      <div class="btns"><button class="btn nova" data-a="novo-inv">${ic('plus')}Cadastrar investimento</button>
      <button class="btn out" data-a="ia" data-v="invest">${ic('ia')}Ler print com IA</button></div></div>`;
  }
  const nMeu = porEscopo('meu').length, nTerc = porEscopo('terc').length;
  // A Carteira, a Evolução e a Divisão são seções (cartões que fecham), e o Filtros vale para as três (o «De quem» dos gráficos é o Todos, Meus e
  // Terceiros dele)
  let page = juntar(cabecalho('Investimentos', html`<button class="icbtn" data-a="olho" aria-label="${S.oculto ? 'Mostrar' : 'Esconder'} valores">${ic(S.oculto ? 'eyeOff' : 'eye')}</button>`));
  // Buscar no alto, sempre à mostra, como no ResolvIA; no computador, a tecla / põe o cursor nele; à direita, o Abrir tudo
  page = juntar(page, html`<div class="busca-linha inv-busca-linha"><div class="busca inv-busca">${ic('search', 'ic-s')}<input id="q" type="search" data-ui="busca" .value=${valorVivo(u.busca)} placeholder="Procurar" autocomplete="off" enterkeyhint="search" aria-label="Procurar por nome, banco ou pessoa"><kbd aria-hidden="true">/</kbd>
    ${u.busca ? html`<button class="icbtn mini" data-a="busca-limpar" aria-label="Limpar busca">${ic('x', 'ic-s')}</button>` : ''}</div>
    <button type="button" class="dobrar-tudo" data-cabecas=".card.inv-sec > .rot" data-escopo="#app" data-min="1" hidden></button></div>`);
  // Cada grupo com o nome dele, como nos Gráficos
  let quem = juntar(segQuem(u.filtro, 'filtro', { todos: d.investimentos.length, meus: nMeu, terc: nTerc }));
  const ps = pessoas();
  if (u.filtro === 'terc' && ps.length > 1) {
    quem = juntar(quem, html`<div class="chips fil-chips"><button class="chip${!u.pessoa ? ' on' : ''}" data-a="pessoa-f" data-v="">${ic('users', 'ic-s')}Todas as pessoas</button>
      ${ps.map(p => chipPessoa(p, u.pessoa === p, { 'data-a': 'pessoa-f', 'data-v': p }))}</div>`);
  }
  let fil = juntar(grupoFil('user', 'De quem', quem));
  const usados = [...new Set(d.investimentos.map(i => i.banco || ''))];
  if (usados.length > 1) {
    fil = juntar(fil, grupoFil('bank', 'Banco', html`<div class="chips fil-chips"><button class="chip${!u.banco ? ' on' : ''}" data-a="banco-f" data-v="">${ic('bank', 'ic-s')}Todos os bancos</button>
      ${usados.map(id => { const b = bancoDe(id); return html`<button class="chip${u.banco === (id || '-') ? ' on' : ''}" data-a="banco-f" data-v="${id || '-'}" style="--c:${corOk(b?.cor) || 'var(--c0)'}"><span class="bol"></span>${b?.nome || 'Sem banco'}</button>`; })}</div>`));
  }
  // O Ocultar bens e imóveis, dentro do Filtros: as chaves num grupo só
  fil = juntar(fil, html`<div class="filtros-sw">${chaveSemBens()}${chaveIR()}</div>`);
  const filVal = [(QUEM_G.find(x => x[0] === u.filtro) || QUEM_G[0])[1], u.filtro === 'terc' && u.pessoa ? u.pessoa : '',
    u.banco ? (u.banco === '-' ? 'Sem banco' : (bancoDe(u.banco) || {}).nome || '') : 'Todos os bancos', u.gSemBens ? 'Sem bens' : '', u.gIR ? 'Sem o IR' : ''].filter(Boolean).join(' · ');
  // O Filtros num cartão (.card.alto-lista), como no Caixa
  page = juntar(page, html`<div class="card alto-lista">${filtrosHtml('invest', filVal, fil)}${agruparHtml('invest', INV_AGRUPAR, invAgrupar(), k => ({ 'data-a': 'inv-agrupar', 'data-v': k }))}</div>`);
  page = juntar(page, (u.filtro === 'terc' && nTerc && iaOn()) ? html`<button class="btn out larga ia-saldos-btn" data-a="ia-saldos" data-v="${u.pessoa || ''}">${ic('ia', 'ic-s')}Atualizar investimentos${u.pessoa ? ' de ' + emTexto(u.pessoa) : ''} com IA</button>` : '');
  const l = listaFiltrada();
  const soma = l.reduce((s, x) => s + x.v, 0);
  const mes = l.reduce((s, x) => s + rendeMes(x.v, taxaAnual(x.i)), 0);
  // os bens do InventarIA aparecem como um cartão só de leitura (o valor muda lá), nos seus e em Todos
  const q = semAcento(u.busca || '');
  const comBens = !u.gSemBens && u.filtro !== 'terc' && !u.banco && !u.pessoa, bensCard = bensOn() && comBens && (!q || ['bens da casa', 'inventaria'].some(t => temTudo(t, q)));
  // No Nenhum, um grupo só
  const como = invAgrupar(), agrupa = !!(l.length || bensCard);
  // o Abrir tudo dos grupos, no título da Carteira, à direita
  page = juntar(page, html`<section class="card inv-sec" id="inv-carteira"><div class="rot">${rotIc('wallet')}<span class="rot-t">Carteira</span><b>${brl(soma + (bensCard ? S.bens.hoje || 0 : 0), 0)}</b>${agrupa ? html`<button type="button" class="dobrar-tudo dt-rot" data-cabecas="#inv-carteira .inv-grupo > .cx-grupo-h" data-escopo="#inv-carteira" hidden></button>` : ''}</div>
    <div class="resumo-lista"><span>${junta([plural(l.length, 'investimento', 'investimentos'), `rende ≈ ${brl(mes, 0)}/mês`, bensCard && `mais ${brl(S.bens.hoje || 0, 0)} em bens`])}</span>${bensCard && S.bens.hoje ? html`<b>${brl(soma, 0)}</b>` : ''}</div>${comBens && !q ? avisoSemBens() : ''}
    ${agrupa ? gruposCarteira(l, como, bensCard) : html`<div class="vazio">${q ? nadaAchado({ 'data-a': 'busca-limpar' }) : 'Nenhum investimento com esse filtro. Escolha outro em Filtros.'}</div>`}</section>`);
  const g = listaGraf();
  const sec = (id, icone, titulo, corpo, tom = '') => html`<section class="card inv-sec" id="inv-${id}"><div class="rot">${rotIc(icone, tom)}<span class="rot-t">${titulo}</span></div>${corpo}</section>`;
  page = juntar(page, cartaoReserva(sec));
  const aporte = sec('aporte', 'repeat', 'Aporte por mês', aporteInfo(escopoFiltro() === 'terc' ? 0 : aporteMensal()));
  if (!g.length && !comBensG()) return juntar(page, sec('evolucao', 'trend', 'Evolução', html`<div class="vazio">Nada nesse filtro.</div>`), aporte);
  const v = fraseVariacao(g);  // A frase e o sinal da Evolução do patrimônio dos Gráficos
  return juntar(page, sec('evolucao', 'trend', 'Evolução', pedacos([v.html, grafEvolucao(g)]), v.tom), aporte, sec('divisao', 'chart-column', 'Divisão', grafComposicao(g)));
}
/* Quantos meses a casa vive com o que dá para sacar na hora. Contam os seus com liquidez diária, sem ações, ouro e bens; o gasto é o do meio dos
   últimos 6 meses fechados, mais a parte por mês do que vence de vez em quando. O emergency_fund.py */
const RESERVA_FORA = ['acoes', 'fii', 'ouro', 'bens'];
const gastoDoLanc = l => l.ajuste || ehAporte(l) || l.vinculo || l.desconto || ehEntrada(l) ? 0 : valorSaida(l);
function gastoDeCostume() {
  const recs = recPorId(), tot = [];
  for (let k = 1; k <= 6; k++) {
    const t = lancamentosCompetencia(addYm(compHoje(), -k)).reduce((s, l) => s + (l.recorrencia && mesesFixo(recs.get(l.recorrencia) || {}) > 1 ? 0 : gastoDoLanc(l)), 0);
    if (t > 0) tot.push(t);
  }
  tot.sort((a, b) => a - b);
  const n = tot.length;
  return n ? round2((tot[(n - 1) >> 1] + tot[n >> 1]) / 2 + deVezEmQuando(false).reduce((s, x) => s + x.valor / x.n, 0)) : 0;
}
function reservaDaCasa() {
  const gasto = gastoDeCostume();
  if (!gasto || !porEscopo('meu').length) return null;
  const itens = porEscopo('meu').filter(i => i.liquidez === 'diaria' && !RESERVA_FORA.includes(i.tipo) && i.indexador !== 'deprecia')
    .map(i => ({ i, v: round2(valorHoje(i)) })).sort((a, b) => b.v - a.v || a.i.nome.localeCompare(b.i.nome));
  const tem = round2(itens.reduce((s, x) => s + x.v, 0)), meta = S.d.ajustes.reserva_meta || 6;
  return { tem, gasto, meses: Math.floor(Math.round(tem / gasto * 1e4) / 1e4), meta, falta: Math.max(0, Math.ceil(round2(meta * gasto - tem))), itens };
}
const cobreMeses = n => n < 1 ? 'menos de 1 mês' : plural(n, 'mês', 'meses');
// é da casa toda: some com o filtro de um banco, de uma pessoa ou na busca
function cartaoReserva(sec) {
  const u = S.ui, r = u.filtro === 'terc' || u.banco || u.pessoa || u.busca ? null : reservaDaCasa();
  if (!r) return '';
  const pct = Math.min(100, Math.round(r.tem / (r.meta * r.gasto) * 100));
  return sec('reserva', 'umbrella', 'Reserva', html`<p class="g-txt${r.falta ? '' : ' bom'}">A reserva cobre ${cobreMeses(r.meses)} de gastos.${r.falta ? ` Faltam ${brl(r.falta, 0)} para ${cobreMeses(r.meta)}.` : ''}</p>
    <span class="ben-barra res-barra" role="progressbar" aria-label="Meta de ${cobreMeses(r.meta)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></span>
    <div class="stat-duo"><div><span>Dá para sacar</span><b>${brl(r.tem, 0)}</b><small>a meta é de ${cobreMeses(r.meta)}</small></div>
      <div><span>Gasto por mês</span><b>${brl(r.gasto, 0)}</b><small>num mês comum</small></div></div>
    <div class="btns ano-btns"><button class="btn out" data-a="reserva-ajustar">${ic('sliders')}Mudar a meta</button></div>`, r.falta ? '' : 'bom');
}
export function abrirReserva() {
  abrirFolha(() => {
    const r = reservaDaCasa(), v = S.d.ajustes.reserva_meta || 6, prontas = [3, 6, 12], outro = !prontas.includes(v) || S.resOutro;
    const bt = n => html`<button class="${!outro && v === n ? 'on' : ''}" role="radio" aria-checked="${!outro && v === n}" data-a="reserva-meta" data-v="${n}">${ic('calendar', 'ic-s')}${n} meses</button>`;
    return { titulo: 'Reserva', icone: 'umbrella', corpo: html`<div class="campo"><div class="lbl">${ic('target', 'ic-s')}Meta</div>
        <div class="seg mini" data-sc-grade role="radiogroup" aria-label="Meta">${prontas.map(bt)}${btOutro(outro, { role: 'radio', 'aria-checked': !!outro, 'data-a': 'reserva-outro' })}</div>
        ${outro ? numOutro(v, { 'data-reserva-meta': '', 'aria-label': 'Quantos meses' }, { antes: '', depois: v === 1 ? 'mês' : 'meses' }) : ''}</div>
      <div class="campo"><div class="lbl">${ic('wallet', 'ic-s')}O que conta</div>
        ${r && r.itens.length ? r.itens.map(x => html`<button class="banco-row" data-a="inv" data-id="${x.i.id}"><span class="ini" style="--c:${corOk(bancoDe(x.i.banco)?.cor) || 'var(--c0)'}">${(x.i.nome || '?').slice(0, 1).toUpperCase()}</span>
          <div class="op-t"><b>${x.i.nome}</b></div><span class="op-n">${brl(x.v, 0)}</span></button>`) : html`<p class="ajuda" style="margin:0">Nenhum investimento seu com liquidez diária.</p>`}
        <div class="ajuda">Ações, ouro e bens ficam de fora: podem valer menos no dia de vender.</div></div>` };
  }, () => { S.resOutro = false; });
}
// o «De quem» dos gráficos sai do Filtros; com um banco ou uma pessoa, só os dele
export const escopoFiltro = () => S.ui.filtro === 'meus' ? 'meu' : S.ui.filtro === 'terc' ? 'terc' : 'tudo';
export function listaGraf() {
  const u = S.ui;
  let l = porEscopo(escopoFiltro()).filter(i => !(u.gSemBens && i.tipo === 'bens'));
  if (u.filtro === 'terc' && u.pessoa) l = l.filter(i => dono(i) === u.pessoa);
  if (u.banco) l = l.filter(i => (i.banco || '-') === u.banco);
  return l;
}
// O Abrir tudo e um toque num atalho (o Rende por mês do Agora, o Maior banco) levam à seção, aberta
export function focoInvest() {
  const k = S.invFoco;
  S.invFoco = null;
  if (!k || S.ui.tab !== 'investimentos') return;
  const card = document.getElementById('inv-' + k);
  if (!card) return;
  if (card.classList.contains('fechada')) alternarDobra(card.querySelector(':scope > .rot'));
  card.scrollIntoView({ block: 'start' });
}
function cardBensInventaria() {
  const b = S.bens;
  return html`<button class="inv inv-ro" data-resultado data-a="bens" style="--c:var(--c4)" aria-label="Bens da casa, do InventarIA, só leitura">
    <div class="inv-top"><div class="inv-nome">Bens da casa</div><div class="inv-valor">${brl(b.hoje)}</div></div>
    <div class="inv-meta"><i></i>InventarIA · ${plural(b.n, 'item', 'itens')}</div>
    <div class="tags"><span class="tag">${ic('lock')}Só leitura</span><span class="tag meu">${ic('user')}Meu</span></div>
    <div class="inv-pe"><span>${b.perde_ano > 0 ? `perde ≈ ${brl(b.perde_ano / 12)} por mês` : b.perde_ano < 0 ? `valoriza ≈ ${brl(-b.perde_ano / 12)} por mês` : 'mantém o valor'}</span><span>o valor muda no InventarIA</span></div>
  </button>`;
}

export function cardInv(i, v) {
  const h = hoje();
  const b = bancoDe(i.banco);
  const venc = pData(i.vencimento);
  const dv = pData(i.data_valor);
  let liq;
  if (i.tipo === 'bens' || i.tipo === 'dinheiro') liq = '';
  else if (venc && venc < h) liq = html`<span class="tag alerta">${ic('alert')}Venceu ${fData(venc)}</span>`;
  else if (i.liquidez === 'diaria') liq = html`<span class="tag">Liquidez diária</span>`;
  else liq = html`<span class="tag">${ic('calendar')}${venc ? 'Vence ' + fData(venc) : 'No vencimento'}</span>`;
  const r = taxaAnual(i);
  const velho = dv && diasEntre(dv, h) > 60 && i.indexador !== 'parado';
  // Os dois embaixo do cartão, os mesmos do Editar investimento (o Transferir só com outro investimento)
  const acoes = html`<div class="inv-acoes inv-acoes-c"><button class="btn out" data-a="inv-aplicar" data-v="${i.id}">${ic('plus', 'ic-s')}Aplicar mais</button>
    ${S.d.investimentos.length > 1 ? html`<button class="btn out" data-a="inv-transferir" data-v="${i.id}">${ic('swap', 'ic-s')}Transferir</button>` : ''}</div>`;
  return html`<div class="inv-c" data-resultado style="--c:${corOk(b?.cor) || 'var(--line-2)'}"><button class="inv" data-a="inv" data-id="${i.id}">
    <div class="inv-top"><div class="inv-nome">${i.nome}</div><div class="inv-valor">${brl(v)}</div></div>
    <div class="inv-meta"><i></i>${i.tipo === 'dinheiro' && !b ? 'Em espécie' : i.tipo === 'bens' ? `Bens · ${i.partes && i.partes.length > 1 ? plural(i.partes.length, 'categoria', 'categorias') : nomeCatBem(i.partes && i.partes.length ? i.partes[0].categoria : i.categoria_bem)}` : `${emTexto(bancoDoInvest(i) || 'Sem banco')} · ${emTexto(tipoDe(i.tipo).nome)}`}</div>
    <div class="tags"><span class="tag taxa">${rotuloTaxa(i)}</span>${tagDono(i)}${liq}</div>
    <div class="inv-pe"><span>${r > 0 ? `≈ ${brl(rendeMes(v, r))} por mês` : r < 0 ? `perde ≈ ${brl(perdeMesInv(i, v))} por mês` : 'Não rende'}</span>
      <span style=${velho ? 'color:var(--danger)' : nothing}>${dv ? 'valor de ' + fDataC(dv) + (dv.getFullYear() !== h.getFullYear() ? '/' + String(dv.getFullYear()).slice(2) : '') : ''}</span></div>
  </button>${acoes}</div>`;
}
