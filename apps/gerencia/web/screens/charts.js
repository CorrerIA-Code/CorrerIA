/* Os Gráficos. */
import { FALTA, quandoVoltar } from "../api/server.js";
import { cardUsoIAG } from "../components/ai-usage.js";
import { ic } from "../components/date-field.js";
import { cabecalho } from "../components/header.js";
import { attrsAdicionar } from "../components/nav.js";
import { semAcento } from "../components/photos.js";
import { MAIS_TELAS, maisTela, rotIc } from "../components/search.js";
import { abrirFolha } from "../components/sheet.js";
import { $ } from "../core/constants.js";
import { render } from "../core/render.js";
import { api, persistir } from "../core/save.js";
import { S } from "../core/state.js";
import { MESES_LONGOS, addYm, ativaEm, catDe, comDescontos, compHoje, compYm, contas, dataCaixa, ehAporte, ehEstorno, ehRec, feitos, lancamentosEntre, maiuscula, memo, nomeConta, nomeMes, ocorrencia, resumoMes, saldoCaixa, saldoPrevisto, semNegativo, temCaixa } from "../helpers/cash-math.js";
import { MESES, NF0, brl, compacto, corOk, hoje, iso, pct, plural, sobrou } from "../helpers/format.js";
import { valorHoje } from "../helpers/investments-math.js";
import { cartoesGraf, moverGrafico, ordemGraficos } from "../shared/card-order.js";
import { attrs, html, intercalar, juntar, keyed, nothing, pedacos, svg } from "../shared/lit.js";
import { ehAssinatura } from "./benefits-reader.js";
import { caixaDoMes, corpoFluxo, corpoSaldo, cxSec, fraseVariacao, passadoFluxo, periodosFluxo, serieFluxo } from "./cash-flow.js";
import { filtrosHtml } from "./cash.js";
import { round2 } from "./entry-form-parts.js";
import { linhaCaixaNegativo } from "./home.js";
import { avisoSemBens, bensOn } from "./house-goods.js";
import { CACHE, comBensG, grafEvolucao, niceStep } from "./investments-charts.js";
import { listaGraf } from "./investments.js";
import { faltaFin } from "./purchase-simulator.js";
import { carregarCotacoes, cotaBrapiHtml } from "./quotes-and-passwords.js";
import { REL, REL_GR, REL_OB, cartoesRel, relAba } from "./report.js";
import { estadoHoras, fmtH, horasDoMes } from "./salary-hours.js";

/* ---------: a tela Gráficos do Mais (no computador, na barra lateral, acima do Relatório). O Filtros (o período do fluxo e o De quem do patrimônio,
   os mesmos do Caixa › Fluxo e do Investimentos), o Resumo com os números e os gráficos do Caixa e do Investimentos, cada um num cartão que fecha;
   no computador, em linhas de dois. Trocar o filtro desenha a tela de uma vez, sem esperar nada do servidor: nada pisca. */
export const QUEM_G = [['todos', 'Todos', 'layers'], ['meus', 'Meus', 'user'], ['terc', 'De terceiros', 'users']];
// As escolhas do De quem, iguais nos Investimentos (com quantos há de cada um) e nos Gráficos, e as do Mostrar do Relatório
export function segQuem(atual, acao, conta, opcoes = QUEM_G) {
  const sel = (opcoes.find(o => o[0] === atual) || opcoes[0])[0];
  return html`<div class="seg rel-quem">${opcoes.map(([k, n, i]) => html`<button class="${sel === k ? 'on' : ''}" data-a="${acao}" data-v="${k}" aria-pressed="${sel === k}">${ic(i, 'ic-s')}<span>${n}</span>${conta ? html` <small>${conta[k]}</small>` : ''}</button>`)}</div>`;
}
// Cada grupo do Filtros com o nome de um campo (o ícone e o nome, como o Vários de uma vez) e o vão de baixo igual ao dos lados; Também nos
// Investimentos e no Relatório
export const grupoFil = (icone, nome, corpo) => html`<div class="g-fil-g" role="group" aria-label="${nome}"><div class="lbl">${ic(icone, 'ic-s')}${nome}</div>${corpo}</div>`;
// o banco e a pessoa do Filtros do Investimentos não valem aqui (esta tela não os mostra)
function semBancoNemPessoa(fn) {
  const { banco, pessoa } = S.ui;
  S.ui.banco = null; S.ui.pessoa = null;
  try { return fn(); } finally { S.ui.banco = banco; S.ui.pessoa = pessoa; }
}
/* ---------: os gráficos que levam a uma ação, cada um com o seu sinal (ruim, bom ou neutro): a Renda comprometida, O que mais subiu, Quanto sobrou,
   as Horas × previsão e os Cartões. As contas e os desenhos são os do graficos.py (o Relatório › Gráficos e a ferramenta indicadores do CorrerIA): o
   dadosGraficos devolve o mesmo que o dados de lá (os testes conferem). */
export const GF = { renda: 70, subidas: 3, meta: [10, 20], seguidos: 3, cartao: 70, subiuMin: 20, subiuPct: 10, meses: 12, mesesHoras: 6, mesesFatura: 6, ranking: 8 };
export const um1 = v => Math.round(v * 10) / 10;
const CAMPOS_MOV = ['renda', 'descontos', 'aportes', 'gastos', 'fixos', 'parcelas', 'assinaturas'];
// os lançamentos de um mês pela data da compra, com os fixos que faltam lançar (o ocorrencias_mes do calc.py)
function ocorrenciasMes(ym) {
  return memo('om:' + ym, () => {
    const f = feitos(), out = S.d.lancamentos.filter(l => String(l.data || '').slice(0, 7) === ym);
    for (const r of S.d.recorrencias) if (ativaEm(r, ym) && !f.has(r.id + '|' + ym)) out.push(ocorrencia(r, ym));
    return comDescontos(out.filter(l => !l.pulado));
  });
}
// Os com a data dentro do mês, também o fixo que o dia útil trouxe do mês vizinho (o ocorrencias_da_data do calc.py)
const ocorrenciasDaData = ym => [-1, 0, 1].flatMap(k => ocorrenciasMes(addYm(ym, k))).filter(l => String(l.data || '').slice(0, 7) === ym);
// o gasto que entra no mês contra mês (o conta_no_mes do calc.py): pela data da compra, até um dia
const contaNoMes = (l, ym, ate = 31) => {
  const dt = String(l.data || '').slice(0, 10), dia = dt.slice(8, 10);
  return dt.slice(0, 7) === ym && /^\d+$/.test(dia) && +dia <= ate && !(l.tipo === 'receita' || l.ajuste || l.aporte || l.vinculo || l.pulado);
};
function gastosCategorias(ym, ate = 31) {
  const out = {};
  for (const l of ocorrenciasDaData(ym)) if (contaNoMes(l, ym, ate)) { const k = l.categoria || ''; out[k] = (out[k] || 0) + (+l.valor || 0); }
  return out;
}
/* o total dos gastos do mês até hoje contra o do mês passado até o mesmo dia, pela conta do O que mais subiu (o gastosCategorias). dif
   em reais inteiros, como a frase mostra; sem gasto no mês passado até esse dia, null. O ate_mesmo_dia do calc.py */
export function ateMesmoDia(h = hoje()) {
  const mes = iso(h).slice(0, 7), antes = addYm(mes, -1), dia = h.getDate();
  const soma = ym => round2(Object.values(gastosCategorias(ym, dia)).reduce((s, v) => s + v, 0));
  const anterior = soma(antes);
  if (anterior <= 0) return null;
  const atual = soma(mes), d = atual - anterior;
  return { dia, mes, antes, atual, anterior, dif: Math.sign(d) * Math.floor(Math.abs(d) + 0.5) || 0 };
}
// o que entrou e saiu num mês do caixa: a renda, os descontos na fonte, os aportes e os gastos (fixos, parcelas e assinaturas)
function movMes(ym) {
  return memo('mov:' + ym, () => {
    const m = {};
    for (const k of CAMPOS_MOV) m[k] = 0;
    for (const l of lancamentosEntre(ym, ym)) {
      if (l.ajuste) continue;
      const v = +l.valor || 0;
      if (ehEstorno(l)) m.gastos -= v;
      else if (ehRec(l)) m.renda += v;
      else if (l.desconto) m.descontos += v;
      else if (ehAporte(l)) m.aportes += v;
      else { m.gastos += v; if (l.recorrencia) m[ehAssinatura(l.categoria) ? 'assinaturas' : 'fixos'] += v; else if (l.grupo) m.parcelas += v; }
    }
    [m.renda, m.gastos] = semNegativo(m.renda, m.gastos);
    for (const k of CAMPOS_MOV) m[k] = round2(m[k]);
    return m;
  });
}
// do primeiro mês com algum movimento em diante (os meses antes do app não contam)
const comMovimento = (lista, movs) => { const k = lista.findIndex(x => CAMPOS_MOV.some(c => movs[x.mes][c])); return k < 0 ? [] : lista.slice(k); };
function rendaG(movs, meses) {
  const out = comMovimento(meses.map(y => {
    const m = movs[y], base = round2(m.renda - m.descontos), comp = round2(m.fixos + m.parcelas + m.assinaturas);
    return { mes: y, renda: base, fixos: m.fixos, parcelas: m.parcelas, assinaturas: m.assinaturas, comprometido: comp, pct: base > 0 ? um1(comp / base * 100) : null };
  }), movs);
  const pcts = out.slice(-(GF.subidas + 1)).map(x => x.pct), atual = out.length ? out[out.length - 1].pct : null;
  const sobe = pcts.length === GF.subidas + 1 && !pcts.includes(null) && pcts.every((p, i) => !i || pcts[i - 1] < p);
  const motivo = atual !== null && atual > GF.renda ? 'passou' : sobe ? 'subiu' : '';
  return { meses: out, pct: atual, sinal: motivo ? 'ruim' : 'neutro', motivo };
}
function sobraG(movs, meses) {
  const out = comMovimento(meses.map(y => {
    const m = movs[y], base = round2(m.renda - m.descontos), sobrou = round2(base - m.gastos);
    return { mes: y, renda: base, gastos: m.gastos, aportes: m.aportes, sobrou, pct: base > 0 ? um1(sobrou / base * 100) : null };
  }), movs);
  let seguidos = 0;
  for (let i = out.length - 1; i >= 0 && out[i].sobrou > 0; i--) seguidos++;
  const ult = out[out.length - 1];
  return { meses: out, pct: ult ? ult.pct : null, seguidos, sinal: ult && ult.sobrou < 0 ? 'ruim' : seguidos >= GF.seguidos ? 'bom' : 'neutro' };
}
// a categoria subiu de verdade: pelo menos R$ 20 e 10% a mais que no mês anterior (ou, campo media, que a média de 3 meses)
const subiuDe = (x, campo = 'anterior') => { const base = x[campo], dif = x.atual - base; return dif >= GF.subiuMin && (base <= 0 || dif / base * 100 >= GF.subiuPct); };
function subiuG(h) {
  const ym = iso(h).slice(0, 7), dia = h.getDate(), g = [0, 1, 2, 3].map(k => gastosCategorias(addYm(ym, -k), dia)), ids = new Set();
  g.forEach(o => Object.keys(o).forEach(k => ids.add(k)));
  const itens = [...ids].map(c => {
    const cat = catDe(c) || {};
    return { cat: c, nome: String(cat.nome || '') || 'Sem categoria', cor: corOk(cat.cor) || '', atual: round2(g[0][c] || 0), anterior: round2(g[1][c] || 0),
      media: round2(((g[1][c] || 0) + (g[2][c] || 0) + (g[3][c] || 0)) / 3) };
  });
  itens.sort((a, b) => { const x = semAcento(a.nome), y = semAcento(b.nome); return x < y ? -1 : x > y ? 1 : a.cat < b.cat ? -1 : a.cat > b.cat ? 1 : 0; });
  const subindo = itens.filter(x => subiuDe(x)).length;
  return { mes: ym, dia, itens, subindo, sinal: subindo ? 'ruim' : itens.length ? 'bom' : 'neutro' };
}
function horasG(h) {
  const e = estadoHoras(S.d, h);
  if (!e.pronto) return null;
  const meses = [];
  for (let k = GF.mesesHoras - 1; k >= 0; k--) { const y = addYm(e.mes, -k); meses.push({ mes: y, horas: y === e.mes ? e.horas : horasDoMes(y) }); }
  while (meses.length > 1 && !meses[0].horas) meses.shift();
  meses[meses.length - 1].previsao = e.previsao;
  let dif = e.fonte === 'media' ? round2(e.previsao - e.estimativa) : 0;
  if (Math.abs(dif) < 0.5) dif = 0;
  return { meses, estimativa: e.estimativa, valor: e.valor, previsao: e.previsao, fonte: e.fonte, para: e.para, dif_h: dif, dif_valor: round2(dif * e.valor),
    sinal: dif < 0 ? 'ruim' : dif > 0 ? 'bom' : 'neutro' };
}
// o limite usado: as compras do cartão ainda não pagas (as parcelas que vêm também), a conta do sensor da fatura
function usoCartao(cid) {
  let s = 0;
  for (const l of S.d.lancamentos) if (l.conta === cid && l.cartao && !l.pago && !l.pulado && !l.ajuste) s += (ehRec(l) ? -1 : 1) * (+l.valor || 0);
  return Math.max(0, round2(s));
}
function cartoesG(h) {
  const ym = iso(h).slice(0, 7), meses = [], cs = contas().filter(c => c.cartao), tot = {};
  for (let k = 2 - GF.mesesFatura; k < 2; k++) meses.push(addYm(ym, k));
  for (const c of cs) { tot[c.id] = {}; for (const m of meses) tot[c.id][m] = 0; }
  for (let y = addYm(meses[0], -2); y <= meses[meses.length - 1]; y = addYm(y, 1)) {
    for (const l of ocorrenciasMes(y)) {
      if (!Object.prototype.hasOwnProperty.call(tot, l.conta) || !l.cartao || l.ajuste) continue;
      const k = String(dataCaixa(l) || '').slice(0, 7);
      if (k in tot[l.conta]) tot[l.conta][k] += (ehRec(l) ? -1 : 1) * (+l.valor || 0);
    }
  }
  const out = [];
  for (const c of cs) {
    const lim = round2(+c.limite || 0), usado = usoCartao(c.id), fat = meses.map(m => ({ mes: m, total: round2(tot[c.id][m]) }));
    if (lim <= 0 && !fat.some(f => f.total)) continue;
    out.push({ id: c.id, nome: nomeConta(c), limite: Math.max(0, lim), usado, pct: lim > 0 ? um1(usado / lim * 100) : null, faturas: fat });
  }
  const pcts = out.map(x => x.pct).filter(p => p !== null), pior = pcts.length ? Math.max(...pcts) : null;
  return { cartoes: out, pior, sinal: pior !== null && pior > GF.cartao ? 'ruim' : 'neutro' };
}
function dadosGraficos(h = hoje()) {
  return memo('graf:' + iso(h), () => {
    const ym = compYm(iso(h)), meses = [], movs = {};
    for (let k = GF.meses; k >= 0; k--) meses.push(addYm(ym, -k));
    for (const y of meses) movs[y] = movMes(y);
    return { mes: ym, renda: rendaG(movs, meses.slice(1)), sobra: sobraG(movs, meses.slice(0, -1)), subiu: subiuG(h), horas: horasG(h), cartoes: cartoesG(h) };
  });
}
// os textos (os texto_* do graficos.py)
export const brlG = (v, c = 0) => brl(v, c);
export const pctG = v => pct(v) + '%';
export const mesLongo = ym => MESES_LONGOS[+ym.slice(5, 7) - 1];
export const mesCurto = ym => MESES[+ym.slice(5, 7) - 1];
function textoRenda(r) {
  const m = r.meses[r.meses.length - 1];
  if (!m || m.pct === null) return '';
  const base = `${brlG(m.comprometido)} de ${brlG(m.renda)} em fixos, parcelas e assinaturas`;
  return r.motivo === 'passou' ? `${base}: passou de ${pctG(GF.renda)} da renda` : r.motivo === 'subiu' ? `${base}: subiu ${GF.subidas} meses seguidos` : base;
}
function textoSobra(s) {
  const m = s.meses[s.meses.length - 1];
  if (!m) return '';
  if (m.sobrou < 0) return `${maiuscula(mesLongo(m.mes))} fechou no vermelho: faltaram ${brlG(-m.sobrou)}`;
  return `Em ${mesLongo(m.mes)}, sobrou ${brlG(m.sobrou)}${m.pct !== null ? ` (${pctG(m.pct)} da renda)` : ''}${s.seguidos >= GF.seguidos ? `; ${s.seguidos} meses seguidos sobrando` : ''}`;
}
function textoHorasG(h) {
  const para = mesLongo(h.para);
  if (h.dif_h < 0) return `Previsão de ${fmtH(h.previsao)} h, ${fmtH(-h.dif_h)} h abaixo da estimativa: o salário de ${para} vem ${brlG(-h.dif_valor)} menor`;
  if (h.dif_h > 0) return `Previsão de ${fmtH(h.previsao)} h, ${fmtH(h.dif_h)} h acima da estimativa: o salário de ${para} vem ${brlG(h.dif_valor)} maior`;
  return `Previsão de ${fmtH(h.previsao)} h para uma estimativa de ${fmtH(h.estimativa)} h`;
}
function textoCartao(c) {
  const x = c.cartoes.filter(y => y.pct !== null).reduce((a, y) => (!a || y.pct > a.pct ? y : a), null);
  return x ? `${x.nome}: ${brlG(x.usado)} de ${brlG(x.limite)}${x.pct > GF.cartao ? `, passou de ${pctG(GF.cartao)}` : ''}` : '';
}
const textoSubiu = (s, campo = 'anterior') => s.itens.filter(x => subiuDe(x, campo)).sort((a, b) => (b.atual - b[campo]) - (a.atual - a[campo])).slice(0, 3).map(x => `${x.nome} +${brlG(x.atual - x[campo])}`).join(', ');

/* os desenhos (os do graficos.py): uma lista de formas, depois o SVG. Cada gráfico é desenhado depois de ir para a tela, na largura do
   cartão e com a letra sempre de 12 px. A margem da escala é a do número mais largo, e o mês e o número que não cabem são pulados */
const COR_PILHA = { fixos: '#62B5FF', parcelas: '#FFA23E', assinaturas: '#B99BFF' };
const COR_G = { a: 'var(--accent)', ruim: 'var(--danger)', bom: 'var(--good)', mut: 'var(--muted)', linha: 'var(--line)', txt: 'var(--text)' };
const corG = c => COR_G[c] || COR_PILHA[c] || c;
const LETRA_G = 12;
let LAPIS = null;
function medirG(texto, forte = false) {
  if (!LAPIS) LAPIS = document.createElement('canvas').getContext('2d');
  LAPIS.font = `${forte ? 700 : 500} ${LETRA_G}px ${getComputedStyle(document.body).fontFamily}`;
  return LAPIS.measureText(texto).width;
}
const cortarG = (t, larg) => { t = String(t); if (medirG(t) <= larg) return t; while (t && medirG(t + '…') > larg) t = t.slice(0, -1); return t.trimEnd() + '…'; };
// de quantos em quantos os textos cabem lado a lado, cada um num vão (1: todos)
export const saltoG = (textos, vao) => Math.max(1, Math.ceil((Math.max(0, ...textos.filter(Boolean).map(t => medirG(t, true))) + 4) / vao));
// a margem da escala: a do número mais largo ([valor, texto]; o da referência também), com o espaço até o gráfico
export const margemG = (marcas, ref = '') => Math.ceil(Math.max(medirG(ref, true), ...marcas.map(m => medirG(m[1])))) + 8;
export const marcasG = (de, ate, st, fmt = eixo) => Array.from({ length: Math.round((ate - de) / st) + 1 }, (_, k) => [de + k * st, fmt(de + k * st, st)]);
// o número da escala, com as casas que o passo pede (de 2,5 em 2,5: «2,5», e não «2»), para ser o valor da linha
const UNIDADES = [[1e9, ' bi'], [1e6, ' mi'], [1e3, ' mil'], [1, '']];
const NFE = [0, 1, 2, 3].map(c => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: c }));
function eixoG(v, st) {
  const a = Math.abs(v), [u, nome] = UNIDADES.find(x => a >= x[0] - 1e-6) || UNIDADES[3], x = st / u;
  const casas = [0, 1, 2].findIndex(c => Math.abs(x * 10 ** c - Math.round(x * 10 ** c)) < 1e-6);
  return (v < -1e-9 ? '−' : '') + NFE[casas < 0 ? 3 : casas].format(a / u) + nome;
}
const eixo = (v, st) => S.oculto ? '•••' : eixoG(v, st);
const eixoPct = (v, st) => eixoG(v, st) + '%';
const eixoH = (v, st) => eixoG(v, st) + ' h';
// o que o leitor de tela lê de um desenho: cada mês com o número dele («nov, R$ 1.200; dez, R$ 900»); partes: o nome de cada pedaço da barra
const sayG = (v, axis) => axis === eixoPct ? pct(um1(v)) + '%' : axis === eixoH ? eixoG(v, 0.1) + ' h' : brl(v, 0);
const numbersG = (rotulos, valores, axis) => rotulos.map((r, i) => valores[i] === null ? '' : `${r}, ${sayG(valores[i], axis)}`).filter(Boolean).join('; ');
const stacksG = (rotulos, pilhas, axis, partes) => rotulos.map((r, i) => `${r}, ${sayG(pilhas[i].reduce((s, x) => s + x[0], 0), axis)}`
  + (partes ? ` (${pilhas[i].map((x, k) => x[0] > 0 ? `${partes[k]} ${sayG(x[0], axis)}` : '').filter(Boolean).join(', ')})` : '')).join('; ').replaceAll(' ()', '');
export const barrasG = (rotulos, pilhas, o = {}) => W => {
  const H = o.H || 170, pr = 6, pt = 16, pb = 20, n = Math.max(1, rotulos.length), f = [], ref = o.ref;
  const mx = Math.max(...pilhas.map(p => p.reduce((s, x) => s + x[0], 0)), ref ? ref[0] : 0, 1), st = niceStep(mx / 3), alto = Math.ceil(mx / st) * st;
  const y = v => pt + (1 - v / alto) * (H - pt - pb), marcas = marcasG(0, alto, st, o.eixo), pl = margemG(marcas, ref ? ref[1] : '');
  for (const [v, t] of marcas) {
    f.push(['lin', pl, y(v), W - pr, y(v), 'linha', 1, false]);
    if (!ref || Math.abs(y(v) - y(ref[0])) >= LETRA_G) f.push(['txt', pl - 6, y(v) + 4, t, LETRA_G, 'mut', 'direita', false]);  // o número que encostaria no da referência sai
  }
  const banda = (W - pl - pr) / n, bw = Math.min(22, banda * 0.62), somas = [];
  pilhas.forEach((p, i) => {
    const x = pl + i * banda + (banda - bw) / 2;
    let acc = 0;
    for (const [val, cor] of p) {
      if (val <= 0) continue;
      const y0 = y(acc + val), y1 = y(acc), prev = cor.endsWith('~');  // a cor com ~ no fim: a parte prevista, mais clara
      f.push(['ret', x, y0, bw, Math.max(0.5, y1 - y0), prev ? cor.slice(0, -1) : cor, 0, (o.tracejar || []).includes(i) || prev ? 0.45 : 1]);
      acc += val;
    }
    somas.push(acc);
  });
  if (ref) { f.push(['lin', pl, y(ref[0]), W - pr, y(ref[0]), ref[2], 1.4, true]); f.push(['txt', pl - 6, y(ref[0]) + 4, ref[1], LETRA_G, ref[2], 'direita', true]); }
  const topo = o.topo || [], fim = o.destaque === undefined ? n - 1 : o.destaque, sm = saltoG(rotulos, banda), stp = saltoG(topo, banda);
  rotulos.forEach((r, i) => {
    const xc = pl + (i + 0.5) * banda;
    if (topo[i] && (i - fim) % stp === 0) f.push(['txt', xc, y(somas[i]) - 4, topo[i], LETRA_G, 'txt', 'centro', true, true]);  // com o fundo do cartão atrás, para a linha não cortar o número
    if ((i - fim) % sm === 0) f.push(['txt', xc, H - 6, r, LETRA_G, i === o.destaque ? 'txt' : 'mut', 'centro', i === o.destaque]);
  });
  return { w: W, h: H, formas: f, numbers: stacksG(rotulos, pilhas, o.eixo, o.partes) };
};
// a barra para a direita quando subiu (vermelha, a que conta no sinal; cinza, a que subiu pouco) e para a esquerda (verde) quando caiu
const divergenteG = (itens, campo) => W => {
  const lh = 24, pt = 4, H = pt + lh * Math.max(1, itens.length) + 4, difs = itens.map(i => i.atual - i[campo]);
  const tanto = difs.map(v => (v > 0 ? '+' : v < 0 ? '−' : '') + brl(Math.abs(v), 0));
  const x0 = Math.min(Math.max(...itens.map(i => medirG(i.nome))), W * 0.4) + 12, x1 = W - Math.max(...tanto.map(t => medirG(t, true))) - 12;
  const meio = (x0 + x1) / 2, mx = Math.max(...difs.map(Math.abs), 1), f = [['lin', meio, pt, meio, H - 4, 'linha', 1, false]];
  itens.forEach((i, k) => {
    const dif = difs[k], yc = pt + k * lh + lh / 2, w = (x1 - x0) / 2 * Math.abs(dif) / mx, cor = dif < 0 ? 'bom' : subiuDe(i, campo) ? 'ruim' : 'mut';
    f.push(['txt', 0, yc + 4, cortarG(i.nome, x0 - 8), LETRA_G, 'txt', 'esquerda', false]);
    if (w >= 0.5) f.push(['ret', dif > 0 ? meio : meio - w, yc - 6, w, 12, cor, 3, 1]);
    f.push(['txt', W, yc + 4, tanto[k], LETRA_G, cor, 'direita', true]);
  });
  return { w: W, h: H, formas: f, numbers: itens.map((i, k) => `${i.nome}, ${tanto[k]}`).join('; ') };
};
const linhaG = (rotulos, valores, o = {}) => W => {
  const H = o.H || 170, faixa = o.faixa, pr = 8, pt = 12, pb = 20, n = Math.max(1, rotulos.length), f = [];
  const vs = valores.filter(v => v !== null);
  let lo = Math.min(...vs, 0, faixa ? faixa[0] : 0), hi = Math.max(...vs, faixa ? faixa[1] : 1, 1);
  const st = niceStep((hi - lo) / 3 || 1);
  lo = Math.floor(lo / st) * st; hi = Math.ceil(hi / st) * st;
  const marcas = marcasG(lo, hi, st, o.eixo || eixoPct), pl = margemG(marcas);
  const y = v => pt + (1 - (v - lo) / ((hi - lo) || 1)) * (H - pt - pb), x = i => pl + (i + 0.5) * (W - pl - pr) / n;
  if (faixa) f.push(['ret', pl, y(faixa[1]), W - pl - pr, y(faixa[0]) - y(faixa[1]), 'bom', 0, 0.14]);
  for (const [v, t] of marcas) {
    const zero = Math.abs(v) < 1e-9;
    f.push(['lin', pl, y(v), W - pr, y(v), zero ? 'mut' : 'linha', zero ? 1.2 : 1, false]);
    f.push(['txt', pl - 6, y(v) + 4, t, LETRA_G, 'mut', 'direita', false]);
  }
  let trecho = [];
  valores.concat([null]).forEach((val, i) => {
    if (val === null) { if (trecho.length > 1) f.push(['cam', trecho, 'a', 2]); trecho = []; } else trecho.push([x(i), y(val)]);
  });
  valores.forEach((val, i) => { if (val !== null) f.push(['cir', x(i), y(val), 3.6, (o.cores || {})[i] || 'a']); });
  const sm = saltoG(rotulos, (W - pl - pr) / n);
  rotulos.forEach((r, i) => { if ((i - n + 1) % sm === 0) f.push(['txt', x(i), H - 6, r, LETRA_G, 'mut', 'centro', false]); });
  return { w: W, h: H, formas: f, numbers: numbersG(rotulos, valores, o.eixo || eixoPct) };
};
function anelG(p, cor) {
  const raio = 26, esp = 7, c = raio + esp, f = [['anel', c, c, raio, esp, 100, 'linha']];
  if (p) f.push(['anel', c, c, raio, esp, Math.min(100, p), cor]);
  f.push(['txt', c, c + 5, pct(um1(p || 0)) + '%', 13, 'txt', 'centro', true]);
  return { w: 2 * c, h: 2 * c, formas: f };
}
const n1 = v => Math.round(v * 10) / 10;
// o lugar de um gráfico na página; o desenharGraficos o desenha na largura do cartão (o anel tem o tamanho dele)
export const DESENHOS = new Map();
export function svgG(desenho, rotulo, cls = '') {
  if (typeof desenho !== 'function') return svgDe(desenho, rotulo, cls);
  const k = 'g' + DESENHOS.size;
  DESENHOS.set(k, () => svgDe(desenho(Math.max(200, $(`[data-des="${k}"]`).clientWidth)), rotulo, cls));
  return html`<div class="g-des" data-des="${k}"></div>`;
}
function svgDe(g, rotulo, cls = '') {
  const p = [];
  for (const s of g.formas) {
    const k = s[0];
    if (k === 'lin') p.push(svg`<line x1="${n1(s[1])}" y1="${n1(s[2])}" x2="${n1(s[3])}" y2="${n1(s[4])}" stroke="${corG(s[5])}" stroke-width="${s[6]}" stroke-dasharray=${s[7] ? '5 4' : nothing}/>`);
    else if (k === 'txt') p.push(svg`<text x="${n1(s[1])}" y="${n1(s[2])}" font-size="${s[4]}" fill="${corG(s[5])}" text-anchor="${{ esquerda: 'start', centro: 'middle', direita: 'end' }[s[6]]}" font-weight=${s[7] ? '700' : nothing} stroke=${s[8] ? 'var(--card)' : nothing} stroke-width=${s[8] ? '4' : nothing} stroke-linejoin=${s[8] ? 'round' : nothing} paint-order=${s[8] ? 'stroke' : nothing}>${String(s[3])}</text>`);
    else if (k === 'ret') p.push(svg`<rect x="${n1(s[1])}" y="${n1(s[2])}" width="${n1(s[3])}" height="${n1(s[4])}" rx="${s[6]}" fill="${corG(s[5])}" opacity=${s[7] !== 1 ? s[7] : nothing}/>`);
    else if (k === 'cam') p.push(svg`<polyline points="${s[1].map(([a, b]) => `${n1(a)},${n1(b)}`).join(' ')}" fill="none" stroke="${corG(s[2])}" stroke-width="${s[3]}" stroke-linejoin="round" stroke-linecap="round"/>`);
    else if (k === 'cir') p.push(svg`<circle cx="${n1(s[1])}" cy="${n1(s[2])}" r="${s[3]}" fill="${corG(s[4])}"/>`);
    else if (k === 'anel') {
      const [, cx, cy, r, e, pc, cor] = s, comp = 2 * Math.PI * r;
      p.push(svg`<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${corG(cor)}" stroke-width="${e}" stroke-dasharray=${pc < 100 ? `${(comp * pc / 100).toFixed(2)} ${comp.toFixed(2)}` : nothing} stroke-linecap=${pc < 100 ? 'round' : nothing} transform=${pc < 100 ? `rotate(-90 ${cx} ${cy})` : nothing}/>`);
    }
  }
  return html`<svg class="g-svg${cls ? ' ' + cls : ''}" viewBox="0 0 ${g.w} ${Math.round(g.h)}" role="img" aria-label="${g.numbers ? `${rotulo}: ${g.numbers}` : rotulo}">${p}</svg>`;
}
export const legG = itens => html`<div class="leg">${itens.map(([c, t]) => html`<span><i class="sw-q" style="--kc:${c.endsWith('~') ? `color-mix(in srgb, ${corG(c.slice(0, -1))} 45%, transparent)` : corG(c)}"></i>${t}</span>`)}</div>`;
export const tomSinal = s => s === 'ruim' ? 'falta' : s === 'bom' ? 'bom' : '';
const corpoG = (sinal, texto, miolo, nota) => html`<div class="graf-card g-novo">${texto ? html`<p class="g-txt${sinal === 'ruim' || sinal === 'bom' ? ' ' + sinal : ''}">${texto}</p>` : ''}${miolo}</div>${nota ? html`<p class="nota">${nota}</p>` : ''}`;
export const vazioG = t => html`<div class="vazio g-vazio">${t}</div>`;
// as seções novas dos Gráficos (a ordem do Relatório › Gráficos)
function secoesGraficos() {
  const g = dadosGraficos();
  const h = {};  // Um cartão por id (a Ordem dos cartões)
  const r = g.renda, ms = r.meses;
  h.renda = cxSec('renda', 'percent', 'Renda comprometida', corpoG(r.sinal, textoRenda(r), ms.filter(x => x.pct !== null).length < 2 ? vazioG('O gráfico aparece depois de 2 meses de renda.')
    : pedacos([svgG(barrasG(ms.map(x => mesCurto(x.mes)), ms.map(x => x.renda > 0 ? [[x.fixos / x.renda * 100, 'fixos'], [x.parcelas / x.renda * 100, 'parcelas'], [x.assinaturas / x.renda * 100, 'assinaturas']] : []),
      { eixo: eixoPct, partes: ['fixos', 'parcelas', 'assinaturas'], ref: [GF.renda, pctG(GF.renda), 'ruim'], topo: ms.map(x => x.pct !== null ? NF0.format(x.pct) + '%' : ''), destaque: ms.length - 1 }), 'Renda comprometida por mês'), legG([['fixos', 'Fixos'], ['parcelas', 'Parcelas'], ['assinaturas', 'Assinaturas']])]),
  `Da renda de cada mês (menos os descontos na fonte). Vermelho: passou de ${pctG(GF.renda)} ou subiu ${GF.subidas} meses seguidos.`), tomSinal(r.sinal), false, 'g-');
  h.subiu = secaoSubiu(g.subiu, 'anterior');
  h.subiu3 = secaoSubiu(g.subiu, 'media');
  const s = g.sobra, ss = s.meses, seg = s.seguidos >= GF.seguidos ? ss.length - s.seguidos : ss.length, cores = {};
  ss.forEach((x, i) => { cores[i] = x.sobrou < 0 ? 'ruim' : i >= seg ? 'bom' : 'a'; });
  h.sobra = cxSec('sobra', 'wallet', 'Quanto sobrou', corpoG(s.sinal, textoSobra(s), ss.filter(x => x.pct !== null).length < 2 ? vazioG('O gráfico aparece depois de 2 meses fechados.')
    : pedacos([svgG(linhaG(ss.map(x => mesCurto(x.mes)), ss.map(x => x.pct), { faixa: GF.meta, cores }), 'Quanto sobrou da renda por mês'), legG([['a', 'Da renda'], ['bom', `Meta: ${pctG(GF.meta[0])} a ${pctG(GF.meta[1])}`]])]),
  'Os meses fechados: a renda menos os gastos (os aportes contam como sobra).'), tomSinal(s.sinal), false, 'g-');
  const hr = g.horas;
  if (hr) {
    const mh = hr.meses;
    h.horas = cxSec('horas', 'clock', 'Horas × previsão', corpoG(hr.sinal, textoHorasG(hr), pedacos([svgG(barrasG(mh.map(x => mesCurto(x.mes)),
      mh.map(x => [[x.horas, 'a']].concat('previsao' in x ? [[Math.max(0, x.previsao - x.horas), 'a~']] : [])),
      { eixo: eixoH, partes: ['feitas', 'previstas'], ref: [hr.estimativa, fmtH(hr.estimativa) + ' h', 'mut'], topo: mh.map(x => fmtH('previsao' in x ? x.previsao : x.horas)), destaque: mh.length - 1 }), 'Horas por mês'), legG([['a', 'Horas'], ['a~', 'Previsão'], ['mut', 'Estimativa']])]),
    `No mês de agora, a previsão pela média dos dias úteis. A hora vale ${brlG(hr.valor, 2)}.`), tomSinal(hr.sinal), false, 'g-');
  }
  const c = g.cartoes;
  if (c.cartoes.length) {
    const uso = (S.usoCartoes && S.usoCartoes.meses) || {};
    const miolo = intercalar(c.cartoes.map(x => {
      const pts = Object.keys(uso).sort().filter(m => uso[m] && typeof uso[m][x.id] === 'number').slice(-GF.meses).map(m => [m, uso[m][x.id]]);
      const anel = x.pct !== null ? svgG(anelG(x.pct, x.pct > GF.cartao ? 'ruim' : 'a'), `${x.nome}: ${pct(x.pct)}% do limite`, 'g-anel') : '';
      return html`<div class="g-cartao">${anel}<div class="g-cartao-t"><b>${x.nome}</b><span>${x.limite ? `${brlG(x.usado)} de ${brlG(x.limite)}` : 'Sem limite cadastrado'}</span></div></div>
        ${svgG(barrasG(x.faturas.map(f => mesCurto(f.mes)), x.faturas.map(f => [[Math.max(0, f.total), 'a']]), { H: 120, topo: x.faturas.map(f => f.total ? compacto(f.total) : ''), destaque: GF.mesesFatura - 2, tracejar: [GF.mesesFatura - 1] }), `Faturas de ${x.nome}`)}
        ${pts.length < 2 ? '' : svgG(linhaG(pts.map(([m]) => mesCurto(m)), pts.map(([, p]) => p), { H: 110, cores: Object.fromEntries(pts.map(([, p], i) => [i, p > GF.cartao ? 'ruim' : 'a'])) }), `Uso do limite de ${x.nome}`)}`;
    }), html`<div class="sep g-sep"></div>`);
    h.cartoes = cxSec('cartoes', 'card', 'Cartões', corpoG(c.sinal, textoCartao(c) || 'Cadastre o limite em Bancos para ver o uso', miolo,
      `O limite usado: as compras ainda não pagas, as parcelas que vêm também. Vermelho: passou de ${pctG(GF.cartao)}.`), tomSinal(c.sinal), false, 'g-');
  }
  return h;
}
// O que mais subiu: contra o mês anterior ou contra a média de 3 meses (cada um até o mesmo dia). Um cartão para cada comparação, cada um com o seu
// sinal (o subiu, contra o mês anterior; o subiu3, a média)
function secaoSubiu(s, campo) {
  const media = campo === 'media', dif = x => x.atual - x[campo];
  let rank = s.itens.filter(x => Math.abs(dif(x)) >= 0.5).sort((a, b) => dif(b) - dif(a) || (a.nome < b.nome ? -1 : a.nome > b.nome ? 1 : 0));
  if (rank.length > GF.ranking) { const manter = new Set(rank.slice().sort((a, b) => Math.abs(dif(b)) - Math.abs(dif(a))).slice(0, GF.ranking)); rank = rank.filter(x => manter.has(x)); }
  const mes = mesLongo(s.mes), n = s.itens.filter(x => subiuDe(x, campo)).length, sinal = n ? 'ruim' : s.itens.length ? 'bom' : 'neutro';
  const texto = n ? `${plural(n, 'categoria subiu', 'categorias subiram')}${n > 3 ? '. As 3 maiores' : ''}: ${textoSubiu(s, campo)}` : 'Nenhuma categoria subiu mais de R$ 20 e 10%';
  return cxSec(media ? 'subiu3' : 'subiu', 'trend', media ? 'O que mais subiu em 3 meses' : 'O que mais subiu no mês', corpoG(sinal, texto,
    rank.length ? pedacos([svgG(divergenteG(rank, campo), 'Gastos por categoria contra ' + (media ? 'a média de 3 meses' : 'o mês anterior')), legG([['ruim', 'Subiu'], ...(rank.some(x => dif(x) > 0 && !subiuDe(x, campo)) ? [['mut', 'Subiu pouco']] : []), ['bom', 'Caiu']])])
      : vazioG(`Nenhuma mudança nos gastos de ${mes} até o dia ${s.dia}.`),
  `${maiuscula(mes)} até o dia ${s.dia}, contra ${media ? 'a média dos 3 meses antes' : 'o mês anterior'} até o mesmo dia. Pela data da compra. Vermelho: subiu pelo menos R$ 20 e 10%.`), tomSinal(sinal), false, 'g-');
}
// o uso do limite mês a mês (o /data/cartoes_uso.json que o servidor guarda)
export function carregarUsoCartoes() {
  api.usoCartoes().then(r => { S.usoCartoes = r; if (maisTela() === 'graficos') render(); })
    .catch(e => { S.usoCartoes = { meses: {} }; if (e.semRede) quandoVoltar('usoCartoes', carregarUsoCartoes); });
}
// Em que gasto a categoria conta nos indicadores do CorrerIA (o indicador_de do graficos.py, pelo nome)
const IND_RE = {
  mercado: /\b(?:supermercados?|mercados?|hortifruti|sacolao|atacadao|atacadista|padaria|acougue|quitanda)\b/,
  farmacia: /\b(?:farmacias?|drogarias?|remedios?)\b/,
  combustivel: /\b(?:combustivel|combustiveis|gasolina|etanol|diesel|posto|abastecimento)\b/,
};
export const IND_NOMES = [['', 'Automático'], ['mercado', 'Mercado'], ['farmacia', 'Farmácia'], ['combustivel', 'Combustível'], ['nenhum', 'Nenhum']];
export const indicadorPeloNome = nome => { const t = semAcento(nome); return Object.keys(IND_RE).find(k => t && IND_RE[k].test(t)) || ''; };
const numG = (icone, nome, valor, sub = '', tom = '') => html`<div class="g-num${tom ? ' ' + tom : ''}"><span class="g-num-ic" aria-hidden="true">${ic(icone)}</span><span class="g-num-n">${nome}</span><b>${valor}</b>${sub ? html`<small>${sub}</small>` : ''}</div>`;
export function telaGraficos() {
  if (S.cotacoes === undefined && !S.cotacoesPedido && !FALTA.has('cotacoes')) carregarCotacoes();
  const u = S.ui, d = S.d, temInv = d.investimentos.length > 0 || bensOn();
  const olho = html`<button class="icbtn" data-a="olho" aria-label="${S.oculto ? 'Mostrar' : 'Esconder'} valores">${ic(S.oculto ? 'eyeOff' : 'eye')}</button>`;
  let page = juntar(cabecalho(MAIS_TELAS.graficos, olho, false, 'lateral'));
  if (!temCaixa() && !d.investimentos.length) return juntar(page, html`<div class="vazio">Os gráficos aparecem com o primeiro lançamento no Caixa ou o primeiro investimento.<div class="btns"><button class="btn nova" data-a="novo" ${attrs(attrsAdicionar())}>${ic('plus')}Adicionar</button></div></div>`);
  const serie = serieFluxo();
  CACHE.fluxo = serie;
  const [perNome, chipsPer] = periodosFluxo(true);
  const quem = QUEM_G.find(q => q[0] === u.filtro) || QUEM_G[0];
  const fil = pedacos([temCaixa() ? grupoFil('calendar', 'Período do caixa', chipsPer) : '', temInv ? grupoFil('user', 'De quem', segQuem(u.filtro, 'filtro')) : '']);
  // A linha fina do Abrir tudo antes do cartão do Filtros
  page = juntar(page, html`<div class="dobrar-linha g-dobrar"><button type="button" class="dobrar-tudo" data-cabecas="#app .card.g-sec > .rot" data-escopo="#app" hidden></button></div>`);
  page = juntar(page, html`<div class="card alto-lista g-filtros">${filtrosHtml('graficos', [temCaixa() ? perNome : '', temInv ? quem[1] : ''].filter(Boolean).join(' · '), fil)}</div>`);
  return semBancoNemPessoa(() => {
    const g = temInv ? listaGraf() : [], bens = temInv && comBensG() ? S.bens.hoje || 0 : 0;
    const deve = temInv && quem[0] !== 'terc' && !S.ui.gSemBens && !S.ui.banco ? faltaFin() : 0;
    const pat = g.reduce((s, i) => s + valorHoje(i), 0) + bens - deve;
    const ym = compHoje(), r = resumoMes(ym), passado = passadoFluxo(serie);
    // o Resumo: um cartão por número, com o ícone e o nome em cima e o número embaixo
    let nums = '';
    const cm = temCaixa() ? caixaDoMes() : null;  // O sinal e a frase do Saldo em caixa; No Resumo também
    if (temCaixa()) {
      nums = juntar(nums, numG('wallet', 'Saldo em caixa', brl(saldoCaixa(), 0), html`No fim de ${MESES_LONGOS[+ym.slice(5) - 1]}: ${brl(saldoPrevisto(ym), 0)}${linhaCaixaNegativo(cm, 'g-num-neg')}`));
      nums = juntar(nums, numG('minus', `Saiu em ${MESES_LONGOS[+ym.slice(5) - 1]}`, brl(r.saiu, 0), r.aSair ? `+ ${brl(r.aSair, 0)} a pagar` : ''));
      const [nome, valor] = sobrou(passado.length ? passado.reduce((s, m) => s + m.net, 0) / passado.length : 0);
      nums = juntar(nums, passado.length ? numG('fluxo', `${nome} por mês`, valor, `Média de ${nomeMes(passado[0].ym, true)} a ${nomeMes(passado[passado.length - 1].ym, true)}`) : '');
    }
    nums = juntar(nums, temInv ? numG('trend', quem[0] === 'terc' ? 'De terceiros' : 'Patrimônio', brl(pat, 0), `${plural(g.length, 'investimento', 'investimentos')}${bens ? ' e os bens da casa' : ''}${deve ? ', menos o que falta dos financiamentos' : ''}`) : '');
    const semBens = temInv && quem[0] !== 'terc' && !S.ui.gSemBens && !S.ui.banco ? avisoSemBens() : '';
    const C = { resumo: cxSec('resumo', 'layers', 'Resumo', html`<div class="g-nums">${nums}</div>${semBens}`, '', false, 'g-') };  // Um por id
    if (temCaixa()) {
      // Primeiro os que levam a uma ação (com o sinal); O que mais subiu no lugar dos Gastos por categoria de um mês só
      Object.assign(C, secoesGraficos());
      C.fluxo = cxSec('fluxo', 'chart', 'Fluxo de caixa mensal', corpoFluxo(serie, false), '', false, 'g-');
      C.saldo = cxSec('saldo', 'wallet', 'Saldo em caixa', corpoSaldo(serie, cm), tomSinal(cm.sinal), false, 'g-');
    }
    if (temInv) {
      const sec = (id, icone, titulo, corpo, tom = '') => html`<section class="card inv-sec g-sec" id="g-${id}"><div class="rot">${rotIc(icone, tom)}<span class="rot-t">${titulo}</span></div>${corpo}</section>`;
      if (!g.length && !comBensG()) C.evolucao = sec('evolucao', 'trend', 'Evolução do patrimônio', html`<div class="vazio">Nada nesse filtro.</div>`);
      else {
        // «subiu ou caiu N% em 12 meses», do De quem escolhido, com o sinal (o Relatório: os seus)
        const v = fraseVariacao(g);
        C.evolucao = sec('evolucao', 'trend', 'Evolução do patrimônio', pedacos([v.html, grafEvolucao(g)]), v.tom);  // Sem a Divisão (fica no Investimentos)
      }
    }
    if (S.cotacoes && S.cotacoes.tem && S.cotacoes.cota && S.cotacoes.cota.limite) {
      const b3Html = html`<div class="g-cota-item"><div class="g-cota-nome"><b>Cotações da B3 (brapi.dev)</b><small>${S.cotacoes.papeis ? plural(S.cotacoes.papeis, 'investimento com código', 'investimentos com código') : 'Chave ativa'}</small></div>${cotaBrapiHtml(S.cotacoes.cota)}</div>`;
      C.cotas = html`<section class="card inv-sec g-sec" id="g-cotas"><div class="rot">${rotIc('gauge')}<span class="rot-t">Cotas das integrações</span></div>${b3Html}</section>`;
    }
    const usoH = cardUsoIAG(S.uso);  // O Uso da IA, só com custo neste mês
    if (usoH) C.uso_ia = usoH;
    return juntar(page, cartoesGraficos(C));
  });
}
/* A Ordem dos cartões do ResolvIA (o _renderOrderSheet). Os cartões na ordem de sempre, com o ícone e o nome da linha da janela; a ordem
   e os escondidos ficam nos ajustes (graficos_ordem, graficos_ocultos), os mesmos em todo aparelho. As contas são as do calc.py
   (cartoes_graficos, ordem_graficos, graficos_a_mostrar). */
export const botaoOrdem = acao => html`<button type="button" class="ordem-fim" data-a="${acao}">${ic('sliders-horizontal')}Ordem dos cartões</button>`;
const GRAF_CARTOES = [['resumo', 'layers', 'Resumo'], ['renda', 'percent', 'Renda comprometida'], ['subiu', 'trend', 'O que mais subiu no mês'],
  ['subiu3', 'trend', 'O que mais subiu em 3 meses'],
  ['sobra', 'wallet', 'Quanto sobrou'], ['horas', 'clock', 'Horas × previsão'], ['cartoes', 'card', 'Cartões'],
  ['fluxo', 'chart', 'Fluxo de caixa mensal'], ['saldo', 'wallet', 'Saldo em caixa'], ['evolucao', 'trend', 'Evolução do patrimônio'],
  ['cotas', 'gauge', 'Cotas das integrações'], ['uso_ia', 'ia', 'Uso da IA']];
export const GRAF_IDS = GRAF_CARTOES.map(c => c[0]);
// Os cartões do Agora que mudam de ordem, o calc.AGORA_CARTOES (o placar, o Procurar e o Resumo ficam fixos no alto); a ordem e os
// escondidos em agora_ordem e agora_ocultos, com as mesmas funções e a mesma janela (o ordCfg do InventarIA)
const AGORA_CARTOES = [['horas', 'clock', 'Horas do mês'], ['fim', 'trend', 'Fim do mês'], ['caixa', 'fluxo', 'Caixa do mês'],
  ['dicas', 'percent', 'Dicas de economia'], ['avisos', 'alert', 'Avisos']];
export const AGORA_IDS = AGORA_CARTOES.map(c => c[0]);
export let AGORA_VISTOS = [];
export function setAGORA_VISTOS(v) { return (AGORA_VISTOS = v); }
/* Os cartões de cada aba do Relatório, o calc.REL_CARTOES: os números (o Resumo), cada gráfico e cada lista. As três abas numa lista só
   (relatorio_ordem, relatorio_ocultos); a janela mostra e muda os da aba aberta, e a página e o PDF, feitos no servidor, seguem a mesma ordem */
const REL_CARTOES = {
  patrimonio: [['p_resumo', 'layers', 'Resumo'], ['dinheiro', 'trend', 'Seu dinheiro'], ['bens', 'car', 'Bens'], ['terceiros', 'user', 'De terceiros'], ['bancos', 'bank', 'Por banco']],
  graficos: [['g_resumo', 'layers', 'Resumo'], ...GRAF_CARTOES.filter(([id]) => !['resumo', 'cotas', 'uso_ia'].includes(id)), ['imposto', 'receipt', 'Imposto de renda'], ['apontamento', 'clock', 'Apontamento de horas']],
  ob: [['o_resumo', 'layers', 'Resumo'], ['beneficios', 'gift', 'Benefícios'], ['milhas', 'plane', 'Milhas'], ['metas', 'trend', 'Para ganhar mais'], ['pos', 'percent', 'Pós-fixado'],
    ['pre', 'calendar', 'Prefixado'], ['ipca', 'trend', 'IPCA+'], ['promos', 'percent', 'Assinaturas em promoção'], ['dicas', 'wallet', 'Dicas de economia']],
};
export const REL_IDS = Object.values(REL_CARTOES).flat().map(c => c[0]);
function ordRel() {
  const R = { patrimonio: REL, graficos: REL_GR, ob: REL_OB }[relAba()], meus = REL_CARTOES[relAba()];
  // o cartão dos bens com o nome que ele tem no relatório
  const cartoes = R.escolhas && R.escolhas.imoveis ? meus.map(c => (c[0] === 'bens' ? ['bens', 'car', 'Bens e imóveis'] : c)) : meus;
  return { cartoes, ids: REL_IDS, meus: meus.map(c => c[0]), vistos: cartoesRel(R), ordem: 'relatorio_ordem', ocultos: 'relatorio_ocultos',
    nota: 'A ordem desta aba e quais cartões aparecem, na tela e no PDF, para todos da casa.' };
}
// meus: os que o Voltar à ordem de sempre põe no lugar (os da aba aberta do Relatório; no Agora e nos Gráficos, todos)
const ordCfg = q => q === 'relatorio' ? ordRel() : q === 'agora'
  ? { cartoes: AGORA_CARTOES, ids: AGORA_IDS, meus: AGORA_IDS, vistos: AGORA_VISTOS, ordem: 'agora_ordem', ocultos: 'agora_ocultos', nota: 'A ordem do Agora e quais cartões aparecem, para todos da casa.' }
  : { cartoes: GRAF_CARTOES, ids: GRAF_IDS, meus: GRAF_IDS, vistos: GRAF_VISTOS, ordem: 'graficos_ordem', ocultos: 'graficos_ocultos', nota: 'A ordem dos Gráficos e quais cartões aparecem, para todos da casa.' };
// na ordem da casa, sem os escondidos (um novo entra ligado)
export function graficosAMostrar(aj, todos = GRAF_IDS) {
  const oc = new Set(cartoesGraf(aj && aj.graficos_ocultos, todos));
  return ordemGraficos(aj && aj.graficos_ordem, todos).filter(id => !oc.has(id));
}
// A aba: os cartões na Ordem dos cartões, sem os escondidos; um cartão sem nada para mostrar segue a regra dele (C não o tem). O Resumo vai na
// largura toda e os outros em linhas de dois: um grupo antes e outro depois do Resumo, quando ele não vem primeiro. Sem o mosaico; na .g-pares, como
// o .g-grid do ResolvIA, os dois de uma linha com a altura do maior No fim da aba, o botão da Ordem dos cartões (o .now-order do ResolvIA).
// GRAF_VISTOS: os que a aba tem, para a janela.
let GRAF_VISTOS = [];
function cartoesGraficos(C) {
  GRAF_VISTOS = ordemGraficos(S.d.ajustes.graficos_ordem).filter(id => C[id]);
  let h = '', mos = '';
  const fecha = () => { h = juntar(h, mos ? html`<div class="g-pares g-cartoes">${mos}</div>` : ''); mos = ''; };
  for (const id of graficosAMostrar(S.d.ajustes).filter(x => C[x])) {
    const card = keyed(id, C[id]);
    if (id === 'resumo' || id === 'uso_ia') { fecha(); h = juntar(h, card); } else mos = juntar(mos, card);  // O Uso da IA também na largura toda
  }
  fecha();
  return pedacos([h || html`<div class="vazio">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</div>`, botaoOrdem('graf-ordem')]);
}
// A janela: a frase do ResolvIA, uma linha por cartão (o ícone, o nome, a alça e a chave Mostrar; o desligado fica apagado) e, sempre no
// fim, o Voltar à ordem de sempre (na ordem de sempre, desativado); ele volta só a ordem. Q = 'agora', a do Agora (o ordCfg); a lista leva
// o q (data-q), para a chave, a alça e o Voltar à ordem de sempre. Q = 'relatorio', a da aba aberta do Relatório; o Voltar à ordem de
// sempre no pé da janela, sempre à vista
export function abrirOrdemGraficos(q = 'graficos') {
  abrirFolha(() => {
    const cfg = ordCfg(q), aj = S.d.ajustes, ordem = ordemGraficos(aj[cfg.ordem], cfg.ids), oc = new Set(cartoesGraf(aj[cfg.ocultos], cfg.ids));
    const vistos = ordem.filter(id => cfg.vistos.includes(id));
    const linhas = pedacos(vistos.map(id => {
      const [, icone, nome] = cfg.cartoes.find(c => c[0] === id), off = oc.has(id);
      return html`<li class="ord-linha${off ? ' off' : ''}" data-cartao="${id}"><span class="mais-ic" aria-hidden="true">${ic(icone)}</span><b class="ord-nome">${nome}</b>${
        vistos.length > 1 ? html`<button type="button" class="icbtn grip" data-arrasta="graf" tabindex="-1" aria-label="Arrastar ${nome}" title="Arrastar para mudar a ordem">${ic('grip-vertical')}</button>` : ''}<button
        type="button" class="sw${off ? '' : ' on'}" data-a="graf-mostrar" data-v="${id}" data-q="${q}" role="switch" aria-checked="${!off}" aria-label="Mostrar ${nome}"></button></li>`;
    }));
    return { titulo: 'Ordem dos cartões', icone: 'sliders-horizontal',
      corpo: html`<p class="da-intro ord-nota">${cfg.nota}</p><ol class="ord-lista" data-q="${q}">${linhas}</ol>`,
      pe: html`<button type="button" class="btn out ord-voltar" data-a="graf-ordem-voltar" data-q="${q}" ?disabled=${ordem.filter(id => cfg.meus.includes(id)).join() === cfg.meus.join()}>${ic('rotate-ccw')}Voltar à ordem de sempre</button>` };
  });
}
export function mostrarGrafico(id, q = 'graficos') {
  const cfg = ordCfg(q);
  if (!cfg.ids.includes(id)) return;
  persistir(d => {
    const oc = cartoesGraf(d.ajustes[cfg.ocultos], cfg.ids);
    d.ajustes[cfg.ocultos] = oc.includes(id) ? oc.filter(x => x !== id) : oc.concat(id);
  });
}
export function soltarGrafico(id, para, q = 'graficos') {
  const cfg = ordCfg(q);
  persistir(d => {
    const nova = moverGrafico(ordemGraficos(d.ajustes[cfg.ordem], cfg.ids), id, para);
    d.ajustes[cfg.ordem] = nova.join() === cfg.ids.join() ? [] : nova;
  });
}
// só a ordem (o escondido continua escondido) e só a da janela: no Relatório, as outras duas abas ficam como estão
export function voltarOrdem(q) {
  const cfg = ordCfg(q);
  persistir(d => {
    let k = 0;
    const nova = ordemGraficos(d.ajustes[cfg.ordem], cfg.ids).map(id => (cfg.meus.includes(id) ? cfg.meus[k++] : id));
    d.ajustes[cfg.ordem] = nova.join() === cfg.ids.join() ? [] : nova;
  });
}
