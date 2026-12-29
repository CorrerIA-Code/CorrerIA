/* Caixa › Categorias, e as categorias e os fixos nas Configurações. */
import { ic } from "../components/date-field.js";
import { maisCab, maisLead } from "../components/search.js";
import { abrirFolha } from "../components/sheet.js";
import { S } from "../core/state.js";
import { MESES_LONGOS, addYm, aindaVale, cadaTxt, catDe, compHoje, contaDe, corCat, diaExtenso, ehRec, fdsTxt, lancamentosCompetencia, ligadosDoFixo, liquidoFixo, maiuscula, mesesFixo, nomeConta, nomeMes, proximaVez, temDescontos, ymHoje } from "../helpers/cash-math.js";
import { MESES, brl, corOk, junta, pct, pct1, plural } from "../helpers/format.js";
import { html, nothing, pedacos } from "../shared/lit.js";
import { recolhido } from "./bank-form.js";
import { nBeneficios } from "./benefits.js";
import { cxSec } from "./cash-flow.js";
import { filtrosHtml } from "./cash.js";
import { luzDoMes, round2 } from "./entry-form-parts.js";
import { horasDoFixo } from "./salary-hours.js";

/* --------- categorias */
// Os Gastos e os Recebimentos por categoria, cada um no seu cartão, os dois sempre à vista (saiu a escolha do tipo), com o Abrir tudo e o Fechar
// tudo dos dois: o período em botões no Filtros, como o do Fluxo, no lugar do mês do alto (o navMes): o Mês atual (de início), o Mês passado, os 12
// meses até este (com ele) e o Outro, um mês escolhido na grade dos meses (abrirMesCat). Quatro, como no Fluxo: com cinco, no celular, o «Mês
// passado» quebrava no meio
export const CAT_PER = [['mes', 'Mês atual'], ['passado', 'Mês passado'], ['12', '12 meses'], ['outro', 'Outro']];
export const ymOk = v => /^\d{4}-(0[1-9]|1[0-2])$/.test(v || '');
function periodoCat() {
  const a = compHoje(), p = S.ui.catPer;
  if (p === 'passado') return [addYm(a, -1), addYm(a, -1)];
  if (p === '12') return [addYm(a, -11), a];
  if (p === 'outro' && ymOk(S.ui.catMes)) return [S.ui.catMes, S.ui.catMes];
  return [a, a];
}
export function caixaCategorias() {
  const [de, ate] = periodoCat(), p = CAT_PER.some(([k]) => k === S.ui.catPer) && (S.ui.catPer !== 'outro' || ymOk(S.ui.catMes)) ? S.ui.catPer : 'mes';
  const rot = k => k === 'outro' && p === 'outro' ? maiuscula(nomeMes(de)) : CAT_PER.find(x => x[0] === k)[1];
  const chips = html`<div class="chips c4">${CAT_PER.map(([k]) => html`<button class="chip${p === k ? ' on' : ''}" data-a="cat-per" data-v="${k}" aria-label=${k === 'outro' ? 'Outro mês' : nothing}>${ic(k === 'outro' ? 'edit' : 'calendar', 'ic-s')}${rot(k)}</button>`)}</div>`;
  return html`<div class="dobrar-linha cx-dobrar"><button type="button" class="dobrar-tudo" data-cabecas=".card.cx-sec > .rot" data-escopo="#app" hidden></button></div><div
    class="card alto-lista per-card">${filtrosHtml('categorias', rot(p), chips)}</div>${
    cxCategoriasTipo(de, 'despesa', 'cx-', ate)}${cxCategoriasTipo(de, 'receita', 'cx-', ate)}`;
}
// o Outro: o ano com os 12 meses (os nomes do campo de data, o .cal-meses); o toque num mês fica com ele
export let CAT_ANO = 0;
export function setCAT_ANO(v) { return (CAT_ANO = v); }
export function abrirMesCat() {
  CAT_ANO = +(ymOk(S.ui.catMes) && S.ui.catPer === 'outro' ? S.ui.catMes : compHoje()).slice(0, 4);
  abrirFolha(() => {
    const y = CAT_ANO, on = S.ui.catPer === 'outro' && ymOk(S.ui.catMes) ? S.ui.catMes : '', hj = compHoje();
    const nav = (n, txt) => html`<button type="button" class="icbtn cal-nav" data-a="cat-ano" data-v="${n}" aria-label="${txt}">${ic(n < 0 ? 'chevL' : 'chev')}</button>`;
    return { titulo: 'Escolher o mês', icone: 'calendar',
      corpo: html`<div class="cal" role="group" aria-label="Escolher o mês"><div class="cal-cab">${nav(-1, 'Ano anterior')}<span class="cal-tit">${y}</span>${nav(1, 'Próximo ano')}</div>
        <div class="cal-meses">${MESES.map((t, k) => { const ym = `${y}-${String(k + 1).padStart(2, '0')}`;
          return html`<button type="button" class="cal-m${ym === on ? ' on' : ''}${ym === hj ? ' hoje' : ''}" data-a="cat-mes" data-v="${ym}" aria-pressed="${ym === on}" aria-label="${MESES_LONGOS[k]} de ${y}">${t}</button>`; })}</div></div>` };
  });
}
// a soma (v) e a conta (n) de uma lista de lançamentos por categoria (k: o id, ou '-' sem), sem os ajustes de saldo
function porCategoria(lista, tipo) {
  const m = new Map();
  for (const l of lista) {
    if (l.ajuste || l.tipo !== tipo) continue;
    const k = l.categoria || '-', g = m.get(k) || { k, v: 0, n: 0 };
    g.v += +l.valor || 0; g.n++;
    m.set(k, g);
  }
  return m;
}
/* O Limite por mês de uma categoria de gasto (0: sem). No mês, a linha dela diz «de R$ 800» e a barra é a do limite, vermelha ao passar; a partir de
   90%, uma linha nos Avisos do Agora. As contas são as do calc.limites_do_mes */
const LIMITE_PERTO = .9;
export const limiteCat = c => (c && c.tipo !== 'receita' && +c.limite > 0 ? round2(c.limite) : 0);
export function limitesDoMes() {
  const cs = S.d.categorias.filter(limiteCat);
  if (!cs.length) return [];
  const g = porCategoria(lancamentosCompetencia(compHoje()), 'despesa');
  return cs.map(c => ({ c, lim: limiteCat(c), v: round2(g.has(c.id) ? g.get(c.id).v : 0) })).filter(x => x.v >= x.lim * LIMITE_PERTO)
    .sort((x, y) => y.v / y.lim - x.v / x.lim || x.c.nome.localeCompare(y.c.nome, 'pt-BR'));
}
function cxCategoriasTipo(ym, tipo, pre = 'cx-', ate = ym) {
  const u = S.ui, gasto = tipo === 'despesa';
  const id = gasto ? 'por-categoria' : 'por-recebimento', titulo = gasto ? 'Gastos por categoria' : 'Recebimentos por categoria';
  const agrupar = lista => porCategoria(lista, tipo);
  // De um mês (ym) até outro (ate); com vários, a soma deles e quanto dá por mês, sem a média dos 3 meses antes
  const meses = [];
  for (let m = ym; m <= ate; m = addYm(m, 1)) meses.push(m);
  const mesL = m => MESES_LONGOS[+m.slice(5) - 1], um = meses.length === 1;
  const quando = um ? `em ${mesL(ym)}` : ym.slice(0, 4) === ate.slice(0, 4) ? `de ${mesL(ym)} a ${mesL(ate)}` : `de ${nomeMes(ym, true)} a ${nomeMes(ate, true)}`;
  const atual = agrupar(meses.flatMap(m => lancamentosCompetencia(m)));
  const ant = um ? [1, 2, 3].map(k => agrupar(lancamentosCompetencia(addYm(ym, -k)))) : [];
  let gs = [...atual.values()].sort((a, b) => b.v - a.v);
  const total = gs.reduce((s, g) => s + g.v, 0);
  if (!gs.length) return cxSec(id, 'chart-column', titulo, html`<div class="vazio">Nenhum ${gasto ? 'gasto' : 'recebimento'} ${quando}.</div>`, '', false, pre);
  // Num mês só, a que tem limite mostra quanto dele já foi, e nunca vai para as Outras
  const lim = g => um && gasto ? limiteCat(catDe(g.k)) : 0;
  const resto = gs.length > 8 ? gs.slice(7).filter(g => !lim(g)) : [];
  if (resto.length > 1) {
    gs = gs.filter(g => !resto.includes(g)).concat([{ k: '_outras', v: resto.reduce((s, g) => s + g.v, 0), n: resto.reduce((s, g) => s + g.n, 0), outras: resto.length }]);
  }
  const chave = g => `${tipo}:${g.k}`, sel = gs.find(g => chave(g) === u.cxSel);
  const nome = g => g.k === '_outras' ? `Outras (${g.outras})` : g.k === '-' ? 'Sem categoria' : (catDe(g.k)?.nome || 'Sem categoria');
  const cor = g => g.k === '_outras' || g.k === '-' ? 'var(--c0)' : (corOk(catDe(g.k)?.cor) || 'var(--c0)');
  return cxSec(id, 'chart-column', titulo, html`<div class="graf-card">
    <div class="stat-duo no-graf"><div><span>${gasto ? 'Gastos' : 'Recebimentos'} ${quando}</span><b>${brl(total, 0)}</b></div>
      ${um ? html`<div><span>Média dos 3 meses antes</span><b>${brl(ant.reduce((s, m) => s + [...m.values()].reduce((a, g) => a + g.v, 0), 0) / 3, 0)}</b></div>`
        : html`<div><span>Por mês</span><b>${brl(total / meses.length, 0)}</b></div>`}</div>
    <div class="pilha-cap">${sel ? html`<b>${nome(sel)}</b> · ${brl(sel.v, 0)} · ${pct1(sel.v / total * 100)}%` : ''}</div>
    <div class="pilha" role="img" aria-label="Divisão por categoria">${gs.map(g => html`<i data-a="cx-sel" data-t="${tipo}" data-v="${g.k}" style="--c:${cor(g)};flex:${g.v / total} 1 0"></i>`)}</div>
    <div class="comps">${gs.map(g => {
      const media = g.k === '_outras' || !um ? null : ant.reduce((s, m) => s + (m.get(g.k)?.v || 0), 0) / 3;
      const dif = media ? (g.v - media) / media * 100 : null, l = lim(g), mais = l ? round2(g.v - l) : 0;
      const pe = l ? html`de ${brl(l, 0)}${mais > 0 ? html` · <b>${brl(mais, mais < 1 ? 2 : 0)} acima</b>` : ''}`
        : `${pct1(g.v / total * 100)}%${dif != null && Math.abs(dif) >= 10 ? ` · ${dif > 0 ? '▲' : '▼'} ${pct(Math.round(Math.abs(dif)))}%` : ''}`;
      return html`<div class="comp${u.cxSel === chave(g) ? ' on' : ''}${mais > 0 ? ' passou' : ''}" data-a="cx-sel" data-t="${tipo}" data-v="${g.k}" style="--c:${cor(g)}">
        <span class="sq"></span><div class="nm"><b>${nome(g)}</b><span class="sub">${plural(g.n, 'lançamento', 'lançamentos')}${media ? ` · média ${brl(media, 0)}` : !um ? ` · ${brl(g.v / meses.length, 0)} por mês` : ''}</span></div>
        <div class="vl">${brl(g.v, 0)}<small>${pe}</small></div>
        <div class="barra"><i style="width:${Math.min(100, g.v / (l || gs[0].v) * 100).toFixed(1)}%"></i></div></div>`;
    })}</div></div>
    ${gasto ? html`<p class="nota">Pela data da compra.</p>` : ''}`, '', false, pre);
}

export function cardCategorias() {
  const grupo = tipo => pedacos(S.d.categorias.filter(c => c.tipo === tipo).map(c =>
    html`<button class="chip" data-a="categoria" data-id="${c.id}" style="--c:${corOk(c.cor) || '#B5B9C2'}"><span class="bol"></span>${c.nome}</button>`));
  // A tela Categorias, os gastos e os recebimentos em cartões separados (como os Fixos); a Nova categoria só sem nenhuma
  const card = (id, tipo, ic_, titulo, lead) => {
    const n = S.d.categorias.filter(c => c.tipo === tipo).length;
    return html`<section class="card" id="${id}">${maisCab(ic_, titulo, n ? String(n) : '')}${lead ? maisLead(lead) : ''}
      ${n ? html`<div class="chips" style="margin:0">${grupo(tipo)}</div>` : html`<button class="btn nova larga" data-a="categoria-nova" data-v="${tipo}">${ic('plus')}Nova categoria</button>`}</section>`;
  };
  return pedacos([card('categorias', 'despesa', 'trendDown', 'Gastos', 'Toque numa categoria para mudar o nome ou a cor.'), card('categorias-rec', 'receita', 'trend', 'Recebimentos', '')]);
}
// só os que ainda vão acontecer (um fixo parado some da lista; o que ele já lançou continua no caixa)
export const fixosAtivos = () => S.d.recorrencias.filter(r => aindaVale(r, ymHoje()));
export function cardFixos() {
  const ativos = fixosAtivos();
  // os que acabaram (o último mês já passou): no fim, recolhidos
  const encerrados = S.d.recorrencias.filter(r => !ativos.includes(r) && r.fim).sort((a, b) => String(b.fim).localeCompare(String(a.fim)));
  if (!ativos.length && !encerrados.length) return '';
  // No de tantos em tantos meses, a próxima vez (o mês dela não se lê no «a cada 3 meses»)
  const quando = r => (mesesFixo(r) === 12 ? `Todo ano, ${r.dia} de ${MESES_LONGOS[+String(r.inicio).slice(5) - 1]}` : mesesFixo(r) === 1 ? `Todo dia\u00a0${r.dia}`
    : `${maiuscula(cadaTxt(mesesFixo(r)))}, ${proximaVez(r) ? 'próxima em ' + diaExtenso(proximaVez(r)) : `dia\u00a0${r.dia}`}`) + fdsTxt(r) + (r.fim ? ` · até ${nomeMes(r.fim, true)}` : '');
  // O fixo da Conta de luz vale o que o lançamento do mês diz (a projeção pelo consumo, a mesma do Caixa), não o valor padrão
  const luzMes = r => luzDoMes(r.id), horaMes = r => horasDoFixo(r.id);
  const valorFixo = r => { const m = mesesFixo(r) === 1 && (luzMes(r) || horaMes(r)); return m ? +m.valor || 0 : +r.valor || 0; };
  const linha = r => html`<button class="banco-row" data-a="fixo" data-id="${r.id}"><span class="ini" style="--c:${corCat(r)}">${(r.descricao || '?').slice(0, 1).toUpperCase()}</span>
    <div class="op-t"><b>${r.descricao}</b><span>${junta([quando(r), r.conta && nomeConta(contaDe(r.conta)), r.conta && r.cartao && 'cartão', nBeneficios('fixo:' + r.id) && plural(nBeneficios('fixo:' + r.id), 'benefício', 'benefícios')])}</span></div>
    <span class="op-n ${r.tipo === 'receita' ? 'ent' : 'sai'}">${brl(valorFixo(r), 0)}<small>${mesesFixo(r) > 1 ? (mesesFixo(r) === 12 ? 'por ano' : 'por vez') : luzMes(r) ? (luzMes(r).pago ? 'este mês' : 'projeção') : horaMes(r) ? (horaMes(r).pago ? 'este mês' : 'pelas horas') : temDescontos(r) || (ehRec(r) && ligadosDoFixo(r).length) ? 'líquido ' + brl(liquidoFixo(r), 0) : 'padrão'}</small></span>${ic('chev', 'chev')}</button>`;
  const mensais = ativos.filter(r => mesesFixo(r) === 1), anuais = ativos.filter(r => mesesFixo(r) === 12), outros = ativos.filter(r => ![1, 12].includes(mesesFixo(r)));
  const rec = mensais.filter(r => r.tipo === 'receita'), des = mensais.filter(r => r.tipo !== 'receita');
  const soma = l => l.reduce((s, r) => s + valorFixo(r), 0);
  // Um cartão para cada; os de uma vez por ano no cartão deles, e os encerrados no fim do último, recolhidos
  const cartoes = [];
  if (rec.length) cartoes.push(['fixos-rec', 'trend', 'Recebimentos', brl(soma(rec), 0) + ' por mês', rec]);
  if (des.length) cartoes.push(['fixos', 'trendDown', 'Gastos', brl(soma(des), 0) + ' por mês', des]);
  if (outros.length) cartoes.push(['fixos-outros', 'repeat', 'De tempos em tempos', '', outros]);  // A cada 3 meses, a cada 2 anos
  if (anuais.length) cartoes.push(['fixos-ano', 'calendar', 'Uma vez por ano', '', anuais]);
  if (!cartoes.length) cartoes.push(['fixos', 'repeat', 'Fixos', '', []]);
  return pedacos(cartoes.map(([id, i, t, meta, l], k) => html`<section class="card" id="${id}">${maisCab(i, t, meta)}
    ${l.map(linha)}
    ${k === cartoes.length - 1 ? recolhido('fixos-encerrados', 'Encerrados', encerrados.length, pedacos(encerrados.map(linha))) : ''}</section>`));
}
