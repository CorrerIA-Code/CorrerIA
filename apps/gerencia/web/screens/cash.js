/* O Caixa: o mês, os filtros, o Selecionar e as linhas. */
import { nadaAchado } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { cabecalho } from "../components/header.js";
import { linhaCodigo } from "../components/payment-code.js";
import { dobraTxt, temTudo } from "../components/search.js";
import { abrirFolha, confirmar, fecharFolha } from "../components/sheet.js";
import { render } from "../core/render.js";
import { persistir } from "../core/save.js";
import { S } from "../core/state.js";
import { DIAS_SEMANA, acharLanc, addYm, baixaVinculados, catDe, compDe, compHoje, compOn, contaDe, corCat, diaMes, ehAporte, ehEntrada, ehEstorno, ehRec, faixaComp, faturasDe, fimComp, igualarCompra, juntarCompra, lancamentosEntre, maiuscula, materializar, nomeConta, nomeMes, nomeVinculo, resumoMes, saldoCaixa, saldoPrevisto, sinal, temCaixa, temDescontos, textoParte, totalDescontos, ymHoje } from "../helpers/cash-math.js";
import { MESES, brl, corOk, esc, fData, fDataC, hoje, iso, junta, pData, plural, sobrou, store } from "../helpers/format.js";
import { bancoDe } from "../helpers/investments-math.js";
import { toast } from "../shared/toast.js";
import { caixaCategorias } from "./cash-categories.js";
import { caixaFluxo, cardCofrinhos } from "./cash-flow.js";
import { ateMesmoDia, mesLongo } from "./charts.js";
import { blocoDescontos } from "./income-deductions.js";
import { abasHtml } from "./report.js";

/* ------------------------------------------------------------------ Caixa (telas) */
export function mesCaixa() { return S.ui.cxMes || compHoje(); }
function navMes(ym) {
  // Com O mês fecha, embaixo do nome, de que dia a que dia ele vai
  const sub = [compOn() ? faixaComp(ym) : '', ym === compHoje() ? '' : 'voltar para hoje'].filter(Boolean).join(' · ');
  return `<div class="mes-nav"><button class="icbtn" data-a="cx-mes" data-v="-1" aria-label="Mês anterior">${ic('chevL')}</button>
    <button class="mes-nome" data-a="cx-mes" data-v="0">${ic('calendar', 'ic-s')}${maiuscula(nomeMes(ym))}${sub ? `<small>${sub}</small>` : ''}</button>
    <button class="icbtn" data-a="cx-mes" data-v="1" aria-label="Próximo mês">${ic('chev')}</button></div>`;
}

const CX_ABAS = [['lista', 'Lançamentos', 'list-checks'], ['fluxo', 'Fluxo', 'fluxo'], ['categorias', 'Categorias', 'tag']];
export function telaCaixa() {
  const u = S.ui;
  let html = cabecalho('Caixa', `<button class="icbtn" data-a="olho" aria-label="${S.oculto ? 'Mostrar' : 'Esconder'} valores">${ic(S.oculto ? 'eyeOff' : 'eye')}</button>`);
  html += abasHtml(CX_ABAS, CX_ABAS.some(([k]) => k === u.cxModo) ? u.cxModo : 'lista', 'cx-modo', 'Partes do Caixa', 'cx-abas');
  if (!temCaixa()) {
    return html + `<div class="vazio"><b>Comece pelo que entra e sai todo mês.</b><br><br>
      <div class="btns"><button class="btn nova" data-a="lanc-novo" data-v="despesa">${ic('minus')}Despesa</button>
      <button class="btn out" data-a="lanc-novo" data-v="receita">${ic('plus')}Recebimento</button>
      <button class="btn out" data-a="ia" data-v="caixa">${ic('ia')}Ler com IA</button></div></div>` + (u.cxModo === 'fluxo' ? cardCofrinhos() : '');
  }
  if (u.cxModo === 'fluxo') return html + caixaFluxo();
  if (u.cxModo === 'categorias') return html + caixaCategorias();
  return html + caixaLista();
}

function resumoCaixaHTML(ym) {
  const r = resumoMes(ym), [nome, valor] = sobrou(r.sobra);
  return `<div class="cx-resumo">
    <div><span>Entrou</span><b class="ent">${brl(r.entrou, 0)}</b>${r.aEntrar ? `<small>+ ${brl(r.aEntrar, 0)} a receber</small>` : ''}</div>
    <div><span>Saiu</span><b class="sai">${brl(r.saiu, 0)}</b>${r.aSair ? `<small>+ ${brl(r.aSair, 0)} a pagar</small>` : ''}</div>
    <div><span>${nome}</span><b>${valor}</b><small>previsto ${brl(r.previsto, 0)}</small></div>${linhaMesmoDia(ym)}</div>`;
}
// No mês de hoje, os gastos contra os do mês passado até o mesmo dia (o ateMesmoDia), no pé do Entrou, Saiu e Sobrou. Com O mês fecha noutro dia, só
// enquanto o mês do Caixa é o do calendário: a conta é a dos dias 1 até hoje
function linhaMesmoDia(ym) {
  const c = ym === compHoje() && ym === ymHoje() ? ateMesmoDia() : null;
  if (!c) return '';
  const como = c.dif ? `<b class="${c.dif > 0 ? 'sai' : 'ent'}">${brl(Math.abs(c.dif), 0)} a ${c.dif > 0 ? 'mais' : 'menos'}</b> que` : 'o mesmo que';
  return `<p class="cx-mesmo">Até o dia ${c.dia}: ${como} em ${mesLongo(c.antes)}</p>`;
}

function caixaLista() {
  const u = S.ui, ym = mesCaixa(), atual = ym === compHoje(), hj = iso(hoje());
  // 1.147.0 / 1.153.0: o Procurar e o cartão do Filtros e Agrupar por no alto, na largura toda; logo abaixo, o mês, o
  // Entrou/Saiu/Sobrou e o saldo (no computador, em uma linha só quando há espaço) e embaixo a lista na largura toda
  let lado = '<div class="cx-duas"><div class="cx-lado">' + navMes(ym) + resumoCaixaHTML(ym);
  const saldoTxt = atual ? 'Saldo em caixa hoje' : ym < compHoje() ? 'Saldo no fim do mês' : 'Saldo previsto no fim do mês';
  const saldoV = atual ? saldoCaixa() : ym < compHoje() ? saldoCaixa(fimComp(ym)) : saldoPrevisto(ym);
  lado += `<div class="cx-saldo"><div><span>${saldoTxt}</span><b>${brl(saldoV)}</b>${atual ? `<small>${compOn() ? 'Em ' + diaMes(fimComp(ym)) : 'No fim do mês'}: ${brl(saldoPrevisto(ym), 0)}</small>` : ''}</div>
    ${atual ? `<button class="btn peq" data-a="cx-ajuste">${ic('sliders', 'ic-s')}Ajustar saldo</button>` : ''}</div></div><div class="cx-lista" data-resultados>`;
  const CX_F = [['tudo', 'Tudo'], ['entradas', 'Entradas'], ['saidas', 'Saídas'], ['pendentes', 'A pagar e receber']];
  // O Filtros e o Agrupar por num cartão só (.card.alto-lista)
  const filHtml = filtrosHtml('caixa', (CX_F.find(([k]) => k === u.cxFiltro) || CX_F[0])[1], `<div class="chips c4">${CX_F.map(([k, n]) =>
    `<button class="chip${u.cxFiltro === k ? ' on' : ''}" data-a="cx-filtro" data-v="${k}">${ic({ tudo: 'layers', entradas: 'plus', saidas: 'minus', pendentes: 'clock' }[k], 'ic-s')}${n}</button>`).join('')}</div>`);
  let lista = lancamentosEntre(ym, ym);
  const q = dobraTxt(u.cxBusca);
  if (u.cxFiltro === 'entradas') lista = lista.filter(ehEntrada);
  if (u.cxFiltro === 'saidas') lista = lista.filter(l => !ehEntrada(l));
  if (u.cxFiltro === 'pendentes') {
    lista = lista.filter(l => !l.pago);
    // no mês de hoje, o que ficou para trás sem pagar (os 2 meses que o aviso de atrasadas conta) aparece primeiro
    if (atual) lista = [...lancamentosEntre(addYm(ym, -2), addYm(ym, -1)).filter(l => !l.pago && !l.ajuste && !l.vinculo && !l.desconto && l.dc < hj), ...lista];
  }
  // O que se escreve no Procurar, na descrição, na categoria, na conta, no valor ou na obs
  if (q) lista = lista.filter(l => achaLanc(l, q));
  const faturas = faturasDe(lista);
  const naFatura = new Set(faturas.flatMap(f => f.itens.map(l => l.id)));
  // impostos na fonte e despesas ligadas (plano de saúde) ficam dentro do recebimento; no filtro Saídas aparecem soltos
  const aninha = u.cxFiltro !== 'saidas';
  const ligadosDe = new Map();
  if (aninha) {
    const recs = new Map(lista.filter(l => ehRec(l) && l.recorrencia).map(l => [l.recorrencia + '|' + compDe(l), l.id]));
    for (const x of lista) if (!ehRec(x) && x.vinculo) { const pid = recs.get(x.vinculo + '|' + compDe(x)); if (pid) { if (!ligadosDe.has(pid)) ligadosDe.set(pid, []); ligadosDe.get(pid).push(x); } }
  }
  const dentro = new Set([...ligadosDe.values()].flat().map(x => x.id));
  const pais = new Set(lista.filter(l => temDescontos(l)).map(l => l.id));
  const soltos = lista.filter(l => !naFatura.has(l.id) && !dentro.has(l.id) && !(aninha && l.desconto && pais.has(l.pai)));
  const como = cxAgrupar(), porCat = como === 'categoria', op = { data: como !== 'data', semCat: porCat };
  const sel = selLanc(lista, [...soltos, ...faturas.filter(f => porCat || S.ui.faturaAberta === f.k).flatMap(f => f.itens)]);
  const entradas = [
    ...soltos.map(l => {
      const lig = ligadosDe.get(l.id) || [], ds = aninha && (pais.has(l.id) || lig.length);
      const menos = ds ? totalDescontos(l) + lig.reduce((s2, x) => s2 + (+x.valor || 0), 0) : 0;
      return { dc: l.dc, html: linhaLanc(l, false, op) + (ds ? blocoDescontos(l, lig) : ''), net: sinal(l) * (+l.valor || 0) - menos, ord: ehRec(l) ? 0 : 1, l };
    }),
    // por Categoria, cada compra do cartão vai para a categoria dela; nos outros, a fatura é uma linha só
    ...(porCat ? faturas.flatMap(f => f.itens.map(l => ({ dc: l.data || l.dc, html: linhaLanc(l, 'cartao', op), net: sinal(l) * (+l.valor || 0), ord: 1, l })))
      : faturas.map(f => ({ dc: f.dc, html: linhaFatura(f), net: -f.total, ord: 2, f }))),
  ].sort((a, b) => a.dc < b.dc ? -1 : a.dc > b.dc ? 1 : a.ord - b.ord);
  // o Procurar no alto da lista, com o Abrir tudo e o Fechar tudo ao lado; também no Nenhum
  const dobrar = '<button type="button" class="dobrar-tudo" data-cabecas=".cx-grupo > .cx-grupo-h" data-escopo="#app" data-min="1" hidden></button>';
  const busca = `<div class="busca-linha cx-busca-linha"><div class="busca cx-busca">${ic('search', 'ic-s')}<input id="cx-q" type="search" data-ui="cx-busca" value="${esc(u.cxBusca || '')}" placeholder="Procurar" autocomplete="off" enterkeyhint="search" aria-label="Procurar nos lançamentos"><kbd aria-hidden="true">/</kbd>
    ${u.cxBusca ? `<button class="icbtn mini" data-a="cx-busca-limpar" aria-label="Limpar a busca">${ic('x', 'ic-s')}</button>` : ''}</div>${dobrar}</div>`;
  if (!entradas.length) {
    const mes = nomeMes(ym).split(' ')[0];
    return `${busca}<div class="card alto-lista">${filHtml}</div>${lado}<div class="vazio">${q ? nadaAchado('data-a="cx-busca-limpar"', ` em ${mes}`) : `Nada ${u.cxFiltro === 'tudo' ? 'lançado' : 'com esse filtro'} em ${mes}.<br><br>
      <button class="btn nova" data-a="lanc-novo" data-v="despesa">${ic('plus')}Lançar</button>`}</div></div></div>`;
  }
  let html = `${busca}<div class="card alto-lista">${filHtml}${cxAgruparHtml()}</div>${lado}` + sel.cab;
  return html + gruposCaixa(entradas, como, hj) + sel.pe + '</div></div>';
}

/* --------- Agrupar por: o título pequeno que fecha o bloco (fechado, o escolhido ao lado), as escolhas numa barra só, do mesmo tamanho; cada grupo
   com o ícone, o nome, quantos e a soma, que fecha pelo título. O aparelho lembra (gerencia.agrupar, gerencia.agrupar-fechado e gerencia.cx-grupos). */
// O Nenhum por último, a lista sem os dias em cima, cada linha com a data. A lista toda num grupo só, Lançamentos, que fecha como os outros (com o
// Abrir tudo ao lado do Procurar)
const CX_AGRUPAR = [['data', 'Data', 'calendar'], ['categoria', 'Categoria', 'tag'], ['conta', 'Conta', 'bank'], ['situacao', 'Situação', 'clock'], ['nenhum', 'Nenhum', 'x']];
const cxAgrupar = () => { const v = store.get('agrupar', {}).caixa; return CX_AGRUPAR.some(o => o[0] === v) ? v : 'data'; };
// 1.192.0 (quem abre a tela quer ver a lista: no celular, a primeira tela inteira era só dos filtros): na primeira vez, sem a
// barra lateral, o Filtros e o Agrupar por do alto de uma lista começam fechados, com o escolhido ao lado do nome; no
// computador, abertos. Depois do primeiro toque, vale o que o aparelho guardou. O Horizonte, o Agrupar por da Divisão e o do
// Uso da IA ficam dentro do cartão deles, sem lista atrás: abertos
const comLado = () => matchMedia('(min-width: 1000px)').matches;
const NO_CARTAO = ['horizonte', 'divisao', 'uso'];
const altoFechado = (onde, chave) => { const v = store.get(onde, {})[chave]; return v == null ? !comLado() && !NO_CARTAO.includes(chave) : v === true; };
export const alternarAlto = (onde, chave) => { const f = store.get(onde, {}); f[chave] = !altoFechado(onde, chave); store.set(onde, f); };
export function agruparHtml(chave, opcoes, atual, attrs) {
  if (opcoes.length < 2) return '';  // o PADROES.md: só com duas escolhas ou mais (com uma só, os grupos dela ficam)
  const shut = altoFechado('agrupar-fechado', chave);
  const nome = (opcoes.find(o => o[0] === atual) || opcoes[0])[1];
  return `<div class="agrupar${shut ? ' fechado' : ''}"><button class="agrupar-l" id="agrupar-${chave}" tabindex="-1" data-a="agrupar-dobra" data-v="${chave}" aria-expanded="${!shut}">${ic('layers', 'ic-s')}<span>Agrupar por</span>${shut ? `<span class="agrupar-val">· ${esc(nome)}</span>` : ''}</button>
    ${shut ? '' : `<div class="seg agrupar-seg" role="radiogroup" aria-labelledby="agrupar-${chave}" style="--n:${opcoes.length}">${opcoes.map(([k, n, i]) =>
      `<button class="${k === atual ? 'on' : ''}" role="radio" aria-checked="${k === atual}" ${attrs(k)}>${ic(i, 'ic-s')}<span>${n}</span></button>`).join('')}</div>`}</div>`;
}
// 1.109.2 (PADROES.md, «O alto das listas»: embaixo da busca, o Filtros e o Agrupar por, cada um uma linha que fecha): o bloco dos filtros, com o
// escolhido ao lado do nome quando fechado (o aparelho lembra) (o mesmo bloco, com outro nome e ícone, para o Horizonte da Evolução)
export function filtrosHtml(chave, val, corpo, titulo = 'Filtros', icone = 'sliders-horizontal') {
  const shut = altoFechado('filtros-fechado', chave);
  return `<div class="agrupar filtros${shut ? ' fechado' : ''}"><button class="agrupar-l" id="filtros-${chave}" tabindex="-1" data-a="filtros-dobra" data-v="${chave}" aria-expanded="${!shut}">${ic(icone, 'ic-s')}<span>${titulo}</span>${shut ? `<span class="agrupar-val">· ${esc(val)}</span>` : ''}</button>
    ${shut ? '' : `<div class="filtros-corpo">${corpo}</div>`}</div>`;
}
const cxAgruparHtml = () => S.lsel ? '' : agruparHtml('caixa', CX_AGRUPAR, cxAgrupar(), k => `data-a="cx-agrupar" data-v="${k}"`);
// As linhas de cada grupo numa .cx-itens, cada uma (com os descontos ou as compras da fatura aberta) numa .cx-it; no computador, em duas colunas; no
// celular, como antes
function gruposCaixa(entradas, como, hj) {
  const fechados = new Set(store.get('cx-grupos', []));
  const chave = {
    categoria: e => e.l.ajuste ? '_ajuste' : catDe(e.l.categoria) ? e.l.categoria : '',
    conta: e => ((e.f ? e.f.conta : e.l.conta) && contaDe(e.f ? e.f.conta : e.l.conta) ? (e.f ? e.f.conta : e.l.conta) : ''),
    situacao: e => (e.f ? e.f.pago : e.l.pago) ? 'pago' : e.dc < hj ? 'atras' : 'pend',
    data: e => e.dc,
    nenhum: () => 'todos',
  }[como];
  const info = k => {
    // Cada dia é um grupo que fecha, como os outros, na ordem dos dias
    if (como === 'data') { const d = pData(k); return [`${k === hj ? 'Hoje' : DIAS_SEMANA[d.getDay()]}, ${d.getDate()} de ${MESES[d.getMonth()]}`, 'calendar', k === hj ? 'var(--accent)' : '#B5B9C2']; }
    if (como === 'categoria') return k === '_ajuste' ? ['Ajuste de saldo', 'sliders', '#B5B9C2'] : k ? [catDe(k).nome, 'tag', corCat({ categoria: k })] : ['Sem categoria', 'tag', '#B5B9C2'];
    if (como === 'conta') { const c = contaDe(k); return c ? [nomeConta(c), c.cartao ? 'card' : 'bank', corOk(bancoDe(c.banco)?.cor) || '#B5B9C2'] : ['Sem conta', 'wallet', '#B5B9C2']; }
    if (como === 'nenhum') return ['Lançamentos', 'list-checks', 'var(--accent)'];
    return { atras: ['Atrasados', 'alert', 'var(--danger)'], pend: ['A pagar e receber', 'clock', 'var(--terc)'], pago: ['Pagos e recebidos', 'check', 'var(--good)'] }[k];
  };
  const m = new Map();
  for (const e of entradas) { const k = chave(e); if (!m.has(k)) m.set(k, []); m.get(k).push(e); }
  const soma = es => es.reduce((s2, e) => s2 + e.net, 0);
  const ordem = como === 'data' ? [...m.keys()] : como === 'situacao' ? ['atras', 'pend', 'pago'].filter(k => m.has(k))
    : [...m.keys()].sort((a, b) => (a === '') - (b === '') || (como === 'categoria' ? Math.abs(soma(m.get(b))) - Math.abs(soma(m.get(a))) : info(a)[0].localeCompare(info(b)[0], 'pt-BR')));
  return ordem.map(k => {
    const es = m.get(k), [nome, icone, cor] = info(k), net = soma(es), id = como + ':' + (k || '-'), off = fechados.has(id);
    return `<section class="cx-grupo${como === 'data' ? ' dia' : ''}${off ? ' fechado' : ''}"><button class="cx-grupo-h" tabindex="-1" data-a="cx-grupo" data-v="${esc(id)}" aria-expanded="${!off}">
      <span class="ini" style="--c:${cor}">${ic(icone)}</span><span class="cx-grupo-t"><b>${esc(nome)}</b><span>${plural(es.length, 'lançamento', 'lançamentos')}</span></span>
      <span class="cx-grupo-v ${net >= 0 ? 'ent' : 'sai'}">${net >= 0 ? '+' : '−'} ${brl(Math.abs(net), 0)}</span></button>${off ? '' : `<div class="cx-itens">${es.map(e => `<div class="cx-it">${e.html}</div>`).join('')}</div>`}</section>`;
  }).join('');
}

/* --------- Selecionar (como no InventarIA, no ResolvIA e no MemorIA): marcar vários lançamentos e mudar de uma vez a categoria e a situação, ou
   apagar, com o Desfazer. Uma seleção é de um tipo só (despesas ou recebimentos); os descontos, as despesas que dão baixa com um recebimento, os
   ajustes e os aportes ficam de fora (têm regras próprias). Um fixo do mês ainda não lançado é lançado com a mudança; apagar um fixo tira só o deste
   mês, e uma parcela, só ela. Vale só para o que está na lista (mudou o mês ou o filtro, sai o que sumiu); o Voltar do celular sai. */
// O lançamento casa com o Procurar (sem acento nem maiúscula): a descrição, a categoria, a conta, a obs ou o valor
export function achaLanc(l, q) {
  const cat = l.ajuste ? 'Ajuste de saldo' : (catDe(l.categoria)?.nome || 'Sem categoria');
  const c = contaDe(l.conta), v = +l.valor || 0;
  const txt = [l.descricao, cat, c ? nomeConta(c) : '', l.obs, textoParte(l).replace(/\u00a0/g, ' '), brl(v), brl(v, 0), String(v).replace('.', ',')].join(' ');
  return temTudo(dobraTxt(txt), q);
}
const podeSel = l => !String(l.id).startsWith('d:') && !l.desconto && !(l.vinculo && !ehRec(l)) && !l.ajuste && !ehAporte(l);
let LSEL_TIPO = '';
const SEM_MARCA = '<span class="lmarca-vaga" aria-hidden="true"></span>';  // A coluna da marca, na linha que não se marca
function selLanc(lista, visiveis) {
  const LS = S.lsel;
  if (!LS) {
    LSEL_TIPO = '';
    const n = lista.filter(l => !l.desconto).length;
    // O Abrir tudo e o Fechar tudo dos grupos foram para o lado do Procurar
    const selBt = lista.some(podeSel) ? `<button class="btn peq" data-a="lsel-comecar">${ic('list-checks', 'ic-s')}Selecionar</button>` : '';
    return { cab: selBt ? `<div class="lsum"><span>${plural(n, 'lançamento', 'lançamentos')}</span>${selBt}</div>` : '', pe: '' };
  }
  const daLista = new Map(lista.filter(podeSel).map(l => [l.id, l]));
  for (const id of [...LS]) if (!daLista.has(id)) LS.delete(id);
  const marcados = [...LS].map(id => daLista.get(id));
  const vis = visiveis.filter(podeSel);
  // nada marcado: qualquer um pode ser o primeiro (e o Todos marca os do tipo do primeiro da lista)
  LSEL_TIPO = marcados.length ? marcados[0].tipo : '';
  const podem = vis.filter(l => l.tipo === (LSEL_TIPO || (vis[0] || {}).tipo));
  S.lselPodem = podem.map(l => l.id);
  const n = LS.size, todos = n > 0 && podem.every(l => LS.has(l.id)), soma = marcados.reduce((s, l) => s + (+l.valor || 0), 0);
  const nome = plural(n, 'lançamento', 'lançamentos');
  return {
    cab: `<div class="lsum sel"><button class="icbtn" data-a="lsel-fim" aria-label="Cancelar seleção">${ic('x')}</button><span class="sel-n">${n ? plural(n, 'selecionado', 'selecionados') : 'Selecionar'}</span>${n ? `<b>${brl(soma)}</b>` : ''}
      <button class="btn peq" data-a="lsel-todos"${podem.length ? '' : ' disabled'}>${ic('list-checks', 'ic-s')}${todos ? 'Nenhum' : 'Todos'}</button></div>`,
    pe: `<div class="selbar"><button class="btn perigo" data-a="lsel-apagar"${n ? '' : ' disabled'}>${ic('trash', 'ic-s')}Apagar</button><button class="btn pri" data-a="lsel-alterar"${n ? '' : ' disabled'}>${ic('edit', 'ic-s')}${n ? 'Alterar ' + nome : 'Alterar'}</button></div>`,
  };
}
const lselMarcados = () => {
  if (!S.lsel) return [];
  return [...S.lsel].map(id => acharLanc(id)).filter(Boolean);
};
export function lselComecar(id) {
  S.lsel = new Set(id ? [id] : []);
  try { history.pushState({ lsel: 1 }, ''); } catch { /* sem histórico */ }
  render();
}
export function lselFim() {
  if (history.state && history.state.lsel) { try { history.back(); return; } catch { /* ok */ } }
  S.lsel = null;
  render();
}
export let LT = null;
const LT_MANTER = '__manter__';
export function lselAlterar() {
  const ls = lselMarcados();
  if (!ls.length) return;
  LT = { ids: ls.map(l => l.id), tipo: ls[0].tipo, cat: LT_MANTER, sit: LT_MANTER, cartao: ls.some(l => l.cartao) };
  abrirFolha(() => {
    const rec = LT.tipo === 'receita', n = plural(LT.ids.length, 'lançamento', 'lançamentos');
    const chip = (k, val, rot, extra = '') => `<button class="chip${LT[k] === val ? ' on' : ''}" data-a="lt-set" data-k="${k}" data-v="${esc(val)}"${extra}>${rot}</button>`;
    const cats = S.d.categorias.filter(c => c.tipo === LT.tipo && c.id !== 'c-investimentos');
    let c = `<div class="campo"><div class="lbl">Categoria</div><div class="chips" style="margin:0">${chip('cat', LT_MANTER, `${ic('check', 'ic-s')}Manter`)}${cats.map(k =>
      chip('cat', k.id, `<span class="bol"></span>${esc(k.nome)}`, ` style="--c:${corOk(k.cor) || '#B5B9C2'}"`)).join('')}</div></div>`;
    // no cartão, quem paga é a fatura
    if (!LT.cartao) c += `<div class="campo"><div class="lbl">Situação</div><div class="chips c3" style="margin:0">${chip('sit', LT_MANTER, `${ic('check', 'ic-s')}Manter`)}${chip('sit', 'pago', `${ic('wallet', 'ic-s')}${rec ? 'Recebido' : 'Pago'}`)}${chip('sit', 'aberto', `${ic('clock', 'ic-s')}${rec ? 'A receber' : 'A pagar'}`)}</div></div>`;
    return { titulo: `Alterar ${n}`, icone: 'edit', corpo: c,
      pe: `<button class="btn pri" data-a="lt-ok">${ic('check')}Salvar</button>` };
  });
}
export function lselSalvar() {
  const f = LT;
  if (!f) return;
  if (f.cat === LT_MANTER && f.sit === LT_MANTER) { fecharFolha(); return; }
  const ls = f.ids.map(id => acharLanc(id)).filter(Boolean);
  // Como no confirmarPagar (entravam pagos com R$ 0,00)
  const sem = f.sit === 'pago' && !f.cartao ? ls.filter(l => !l.pago && !(+l.valor > 0)) : [];
  if (sem.length) { toast(sem.length > 1 ? `${sem.length} lançamentos estão sem valor. Coloque o valor de cada um antes.` : `${sem[0].descricao} está sem valor. Coloque o valor antes.`); return; }
  persistir(d => mutLote(d, ls, { categoria: f.cat === LT_MANTER ? null : f.cat, pago: f.sit === LT_MANTER || f.cartao ? null : f.sit === 'pago' }),
    `${plural(ls.length, 'lançamento alterado', 'lançamentos alterados')}`, true).then(ok => { if (!ok) return; fecharFolha(); S.lsel = null; render(); });
}
// a mudança de vários de uma vez: a categoria e a situação; um fixo do mês ainda não lançado é lançado com ela
function mutLote(d, ls, { categoria = null, pago = null }) {
  for (const l of ls) {
    const muda = {};
    if (categoria !== null && (l.categoria || '') !== categoria) muda.categoria = categoria;
    if (pago !== null && !l.cartao && !!l.pago !== pago) muda.pago = pago;
    if (!Object.keys(muda).length) continue;
    let x;
    if (l.virtual) d.lancamentos.push(x = materializar(l, muda));
    else { x = d.lancamentos.find(y => y.id === l.id); if (x) Object.assign(x, muda); }
    if (x && 'pago' in muda) { baixaVinculados(d, x); igualarCompra(d, x); }
  }
}
export function lselApagar() {
  const ls = lselMarcados();
  if (!ls.length) return;
  const fixos = ls.filter(l => l.recorrencia).length, parcelas = ls.filter(l => l.grupo).length, soma = ls.reduce((s, l) => s + (+l.valor || 0), 0);
  const nota = [fixos ? (fixos === 1 ? 'O fixo sai só deste mês' : 'Os fixos saem só deste mês') : '', parcelas ? (parcelas === 1 ? 'a parcela, só ela' : 'as parcelas, só elas') : ''].filter(Boolean).join('; ');
  confirmar({ titulo: `Apagar ${plural(ls.length, 'lançamento', 'lançamentos')}?`, botao: 'Apagar', perigo: true,
    texto: `<b>${plural(ls.length, 'lançamento', 'lançamentos')}</b>, ${brl(soma)}.${nota ? ' ' + nota.charAt(0).toUpperCase() + nota.slice(1) + '.' : ''} Uma cópia fica em Versões anteriores.`,
    acao: () => persistir(d => apagarLote(d, ls), `${plural(ls.length, 'lançamento apagado', 'lançamentos apagados')}`, true).then(ok => { if (ok) { S.lsel = null; render(); } }) });
}
function apagarLote(d, ls) {
  for (const l of ls) {
    if (l.recorrencia) {
      if (l.virtual) d.lancamentos.push(materializar(l, { pulado: true }));
      else { const x = d.lancamentos.find(y => y.id === l.id); if (x) x.pulado = true; }
    } else d.lancamentos = d.lancamentos.filter(x => x.id !== l.id);
  }
}
// segurar o dedo num lançamento (no celular, o contextmenu) começa o Selecionar com ele marcado, como nos outros apps
document.addEventListener('contextmenu', ev => {
  const row = ev.target.closest && ev.target.closest('.cx-lista .lanc[data-id]');
  if (!row || S.lsel) return;
  const l = acharLanc(row.dataset.id);
  if (!l || !podeSel(l)) return;
  ev.preventDefault();
  try { navigator.vibrate && navigator.vibrate(12); } catch { /* sem vibração */ }
  lselComecar(l.id);
});

// dentroFatura: true (a linha dentro da fatura aberta) ou 'cartao' (a compra do cartão solta, no Agrupar por Categoria: com a conta e a data da
// compra, sem a baixa, que é a da fatura); op.data põe a data na frente (nos outros agrupamentos) e op.semCat tira a categoria (no Agrupar por
// Categoria, o grupo já diz)
export function linhaLanc(l, dentroFatura, op = {}) {
  const cat = catDe(l.categoria);
  const nomeCat = l.ajuste ? 'Ajuste de saldo' : (cat?.nome || 'Sem categoria');
  const atras = !l.pago && (l.dc || l.data) < iso(hoje());
  const rec = ehRec(l);
  const conta = dentroFatura !== true && l.conta ? nomeConta(contaDe(l.conta)) + (l.cartao ? ' · cartão' : '') : '';
  // Nos achados do Procurar do Agora (op.ano), a data de outro ano com o ano
  const quando = op.data && !dentroFatura && l.dc ? (op.ano && l.dc.slice(0, 4) !== String(hoje().getFullYear()) ? fData(pData(l.dc)) : fDataC(pData(l.dc)))
    : dentroFatura === 'cartao' ? fDataC(pData(l.data)) : '';
  const extras = [l.parcela ? 'parcela\u00a0' + l.parcela : '', l.recorrencia ? 'fixo' : '', dentroFatura === true ? fDataC(pData(l.data)) : '',
    l.desconto ? 'descontado de ' + (l.paiDesc || 'recebimento') : '', l.vinculo && !ehRec(l) ? 'baixa com ' + nomeVinculo(l) : ''].filter(Boolean);
  const apo = ehAporte(l);
  const estado = op.tag ? `<span class="tag alerta">${op.tag}</span>` : l.pago || dentroFatura || l.desconto || l.vinculo ? '' : `<span class="tag ${atras ? 'alerta' : 'pend'}">${atras ? (rec || apo ? 'Atrasado' : 'Atrasada') : (ehEstorno(l) ? 'A descontar' : rec ? 'A receber' : apo ? 'A aplicar' : 'A pagar')}</span>`;
  // como no CronologIA: o que já foi pago fica verde, com o visto; o que falta tem o círculo do lado para dar baixa
  const baixa = !dentroFatura && !l.desconto && !l.vinculo && !l.ajuste;
  const verbo = rec ? 'Recebi' : apo ? 'Apliquei' : 'Paguei', feito = rec ? 'Recebido' : apo ? 'Aplicado' : 'Pago';
  const LS = S.lsel, pode = LS && podeSel(l) && (!LSEL_TIPO || l.tipo === LSEL_TIPO), on = pode && LS.has(l.id);
  // A marca do Selecionar é o primeiro da linha, antes da inicial; fora da seleção, o visto da baixa continua no fim
  const selMarca = !LS ? '' : pode ? `<span class="lmarca${on ? ' on' : ''}" aria-hidden="true">${ic('check')}</span>` : SEM_MARCA;
  const marca = LS ? ''
    : !baixa ? '' : l.pago ? `<span class="visto on" role="img" aria-label="${feito}" title="${feito}">${ic('check')}</span>`
    : `<button class="visto${atras ? ' atras' : ''}" data-a="lanc-pagar" data-id="${esc(l.id)}" aria-label="${verbo}: ${esc(l.descricao)}" title="${verbo}">${ic('check')}</button>`;
  const acao = !LS ? 'data-a="lanc"' : pode ? `data-a="lsel-marcar" aria-pressed="${on}"` : 'aria-disabled="true"';
  return `<div class="lanc${dentroFatura === true ? ' sub' : ''}${baixa && l.pago ? ' feito' : ''}${LS && !pode ? ' fora' : ''}${on ? ' marcado' : ''}" data-resultado ${acao} data-id="${esc(l.id)}" role="button" tabindex="0">${selMarca}
    <span class="ini${apo ? ' apo' : ''}" style="--c:${corCat(l)}">${apo ? ic('wallet') : esc((l.descricao || '?').slice(0, 1).toUpperCase())}</span>
    <span class="lanc-m"><span class="lanc-t"><b>${esc(l.descricao)}</b><span>${esc(junta([quando, op.semCat ? '' : nomeCat, textoParte(l), conta, ...extras]))}</span></span>
    <span class="lanc-d"><b class="${rec ? 'ent' : 'sai'}">${rec ? '+' : '−'} ${brl(+l.valor || 0)}</b>${estado}</span></span>${marca}
  </div>${LS || dentroFatura ? '' : linhaCodigo(l)}`;
}

// «Fatura Banco Lua» e embaixo, com a seta de tudo o que abre, «Ana · vence 02/12 · 3 compras» (a 390 px, o nome e a data ficavam atrás do «…» e o
// que sobrava era «toque para ver»); as compras com os estornos, «3 compras e 1 estorno»
export function itensFatura(f) {
  const e = f.itens.filter(ehEstorno).length, n = juntarCompra(f.itens).length - e;
  return [n ? plural(n, 'compra', 'compras') : '', e ? plural(e, 'estorno', 'estornos') : ''].filter(Boolean).join(' e ');
}
function linhaFatura(f) {
  const c = contaDe(f.conta);
  const aberta = S.ui.faturaAberta === f.k;
  const atras = !f.pago && f.dc < iso(hoje());
  const itens = f.itens.toSorted((a, b) => a.data < b.data ? -1 : 1);
  return `<div class="lanc fatura${aberta ? ' aberta' : ''}${f.pago ? ' feito' : ''}" data-resultado data-a="fatura-abrir" data-v="${esc(f.k)}" role="button" tabindex="0" aria-expanded="${aberta}">${S.lsel ? SEM_MARCA : ''}
    <span class="ini" style="--c:${corOk(bancoDe(c?.banco)?.cor) || '#B5B9C2'}">${ic('card', 'ic-s')}</span>
    <span class="lanc-m"><span class="lanc-t"><b>Fatura ${esc(c ? c.bancoNome : nomeConta(c))}</b><span class="fat-abre">${ic('chev', 'ic-s')}${esc(junta([c?.pessoa, 'vence\u00a0' + fDataC(pData(f.dc)), itensFatura(f).replace(/(\d) /g, '$1\u00a0')]))}</span></span>
    <span class="lanc-d"><b class="${f.total < 0 ? 'ent' : 'sai'}">${f.total < 0 ? '+' : '−'} ${brl(Math.abs(f.total))}</b>${f.pago ? '' : `<span class="tag ${atras ? 'alerta' : 'pend'}">${atras ? 'Atrasada' : 'Aberta'}</span>`}</span></span>
    ${S.lsel ? '' : f.pago ? `<span class="visto on" role="img" aria-label="Paga" title="Paga">${ic('check')}</span>` : `<button class="visto${atras ? ' atras' : ''}" data-a="fatura-pagar" data-v="${esc(f.k)}" aria-label="Paguei a fatura ${esc(nomeConta(c))}" title="Paguei">${ic('check')}</button>`}
  </div>${aberta ? `<div class="fatura-itens">${itens.map(l => linhaLanc(l, true)).join('')}</div>` : ''}`;
}
