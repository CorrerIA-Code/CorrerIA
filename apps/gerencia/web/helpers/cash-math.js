/* As contas do Caixa: vencimentos, repetição, faturas, saldo e previsão. */
import { semAcento } from "../components/photos.js";
import { S } from "../core/state.js";
import { mensalRec } from "../screens/benefits.js";
import { abrirLancamento, round2 } from "../screens/entry-form-parts.js";
import { MESES, brl, clone, corOk, hoje, iso, pData, pct, uid } from "./format.js";

/* ------------------------------------------------------------------ caixa: base */
export const CATEGORIAS_PADRAO = [
  ['c-moradia', 'Moradia', 'despesa', '#62B5FF'], ['c-mercado', 'Mercado', 'despesa', '#4ED3A6'],
  ['c-restaurantes', 'Restaurantes', 'despesa', '#FFA23E'], ['c-transporte', 'Transporte', 'despesa', '#B99BFF'],
  ['c-contas', 'Contas da casa', 'despesa', '#F2C14E'], ['c-saude', 'Saúde', 'despesa', '#FF77A9'],
  ['c-educacao', 'Educação', 'despesa', '#FF8A65'], ['c-lazer', 'Lazer', 'despesa', '#3CCBDA'],
  ['c-assinaturas', 'Assinaturas', 'despesa', '#FF5A4F'], ['c-compras', 'Compras', 'despesa', '#B5B9C2'],
  ['c-pets', 'Pets', 'despesa', '#8BD45F'], ['c-impostos', 'Impostos e taxas', 'despesa', '#FFA23E'],
  ['c-outros-gastos', 'Outros gastos', 'despesa', '#B5B9C2'], ['c-investimentos', 'Investimentos', 'despesa', '#8F9BFF'],
  ['c-salario', 'Salário', 'receita', '#4ED3A6'], ['c-freelance', 'Freelance', 'receita', '#62B5FF'],
  ['c-rendimentos', 'Rendimentos', 'receita', '#B99BFF'], ['c-vendas', 'Vendas', 'receita', '#FFA23E'],
  ['c-reembolso', 'Reembolso', 'receita', '#F2C14E'], ['c-outros-receb', 'Outros recebimentos', 'receita', '#B5B9C2'],
].map(([id, nome, tipo, cor]) => ({ id, nome, tipo, cor }));
export const MESES_LONGOS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
export const DIAS_SEMANA = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];

export const ymDe = s => String(s || '').slice(0, 7);
export const ymHoje = () => iso(hoje()).slice(0, 7);
export function addYm(ym, n) { const [a, m] = ym.split('-').map(Number); return iso(new Date(a, m - 1 + n, 1)).slice(0, 7); }
export function nomeMes(ym, curto) { const [a, m] = ym.split('-').map(Number); return curto ? `${MESES[m - 1]}/${String(a).slice(2)}` : `${MESES_LONGOS[m - 1]} de ${a}`; }
export const maiuscula = t => t.charAt(0).toUpperCase() + t.slice(1);
export function dataNoMes(ym, dia) {
  const [a, m] = ym.split('-').map(Number);
  const ult = new Date(a, m, 0).getDate();
  return `${ym}-${String(Math.min(Math.max(1, +dia || 1), ult)).padStart(2, '0')}`;
}
export const somaMeses = (data, n) => dataNoMes(addYm(ymDe(data), n), +String(data).slice(8, 10));
// Os feriados nacionais. O servidor manda os da BrasilAPI (FERIADOS_API, por ano); o ano que não veio é calculado aqui: as datas fixas e, pela
// Páscoa, o Carnaval, a Sexta-feira Santa e o Corpus Christi. A mesma conta do calc.feriados_calculados.
const FERIADOS_FIXOS = [['01-01', 'Confraternização mundial'], ['04-21', 'Tiradentes'], ['05-01', 'Dia do trabalho'],
  ['09-07', 'Independência do Brasil'], ['10-12', 'Nossa Senhora Aparecida'], ['11-02', 'Finados'],
  ['11-15', 'Proclamação da República'], ['11-20', 'Dia da consciência negra'], ['12-25', 'Natal']];
const FERIADOS_PASCOA = [[-48, 'Carnaval'], [-47, 'Carnaval'], [-2, 'Sexta-feira Santa'], [0, 'Páscoa'], [60, 'Corpus Christi']];
let FERIADOS_API = {};
const FER_CALC = new Map();
function pascoa(a) {
  const g = a % 19, b = Math.floor(a / 100), c = a % 100;
  const h = (19 * g + b - Math.floor(b / 4) - Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3) + 15) % 30;
  const l = (32 + 2 * (b % 4) + 2 * Math.floor(c / 4) - h - (c % 4)) % 7, m = Math.floor((g + 11 * h + 22 * l) / 451);
  const n = h + l - 7 * m + 114;
  return iso(new Date(a, Math.floor(n / 31) - 1, (n % 31) + 1));
}
function feriadosCalculados(a) {
  if (!FER_CALC.has(a)) {
    const p = pascoa(a), out = {};
    for (const [x, n] of FERIADOS_PASCOA) out[somaDia(p, x)] = n;
    for (const [md, n] of FERIADOS_FIXOS) if (md !== '11-20' || a >= 2024) out[`${a}-${md}`] = n;  // Tiradentes na Páscoa
    FER_CALC.set(a, out);
  }
  return FER_CALC.get(a);
}
export const feriadosDoAno = a => FERIADOS_API[a] || feriadosCalculados(a);
// o nome do feriado nacional no dia (AAAA-MM-DD); '' se não é feriado
export const feriado = s => /^\d{4}-\d{2}-\d{2}/.test(String(s || '')) ? feriadosDoAno(+String(s).slice(0, 4))[String(s).slice(0, 10)] || '' : '';
export const diaUtil = s => { const w = pData(s).getDay(); return w !== 0 && w !== 6 && !feriado(s); };
// os do servidor: {ano: {AAAA-MM-DD: nome}}; o que não é uma lista de datas fica de fora
export function definirFeriados(f) {
  FERIADOS_API = {};
  for (const [a, l] of Object.entries(f && typeof f === 'object' ? f : {}))
    if (/^\d{4}$/.test(a) && l && typeof l === 'object' && Object.keys(l).length) FERIADOS_API[+a] = l;
}
// O fds do fixo, «seg» ou «sex»; sem ele, o dia fica onde cai. O feriado também: «seg» é o dia útil seguinte e «sex», o dia útil anterior. A mesma
// conta do calc.data_fixo.
export const FDS = ['seg', 'sex'];
const FDS_TXT = { seg: 'no fim de semana ou feriado, no dia útil seguinte', sex: 'no fim de semana ou feriado, no dia útil anterior' };
export function ajustaFds(data, fds) {
  if (!FDS.includes(fds)) return data;
  let s = data;
  while (!diaUtil(s)) s = somaDia(s, fds === 'seg' ? 1 : -1);
  return s;
}
export const dataFixo = (r, ym) => ajustaFds(dataNoMes(ym, r.dia), r.fds);
export const fdsTxt = r => FDS.includes(r && r.fds) ? ` (${FDS_TXT[r.fds]})` : '';
// depois de mudar o dia ou o fim de semana de um fixo: os meses já lançados, a partir de `desde`, ainda não pagos nem pulados
// e no dia que a regra de antes dava, vão para o dia da regra nova (o calc.realinhar)
export function realinharFixo(d, antes, r, desde) {
  for (const l of d.lancamentos) {
    if (l.recorrencia !== r.id || !/^\d{4}-\d{2}$/.test(l.competencia || '') || l.competencia < desde || l.pago || l.pulado) continue;
    if (String(l.data || '').slice(0, 10) === dataFixo(antes, l.competencia)) l.data = dataFixo(r, l.competencia);
  }
}
export const somaDia = (s, n) => { const x = pData(s); x.setDate(x.getDate() + n); return iso(x); };

// memória por versão dos dados (recalcula só quando S.d muda)
export let MEMO = { d: null };
export function setMEMO(v) { return (MEMO = v); }
export function memo(k, fn) { if (MEMO.d !== S.d) MEMO = { d: S.d }; if (!(k in MEMO)) MEMO[k] = fn(); return MEMO[k]; }

/* O mês fecha (Configurações › Opções › Fluxo de caixa) no último dia, num dia fixo ou no dia em que o salário entra. Com o dia 10, «novembro» vai
   de 11/11 a 10/12. O mês tem o nome de onde fica a maior parte dele: fechando até o dia 15, o mês em que começa; depois, o em que termina. As
   mesmas contas do calc.fecha_cfg, fim_comp, ini_comp e comp_ym. Sem escolha, o mês do calendário, como sempre. */
const FECHA_DIA_PADRAO = 10;
export function fechaCfg() {
  return memo('fecha', () => {
    const a = S.d.ajustes;
    if (a.mes_fecha === 'dia') { const d = a.mes_dia; return { modo: 'dia', dia: Number.isInteger(d) && d >= 1 && d <= 28 ? d : FECHA_DIA_PADRAO }; }
    if (a.mes_fecha === 'salario') {
      const r = S.d.recorrencias.find(x => x.id === a.mes_fixo && x.tipo === 'receita');
      if (r) return { modo: 'salario', dia: Math.max(1, Math.min(31, Math.trunc(+r.dia) || 1)), r };
    }
    return { modo: 'ultimo', dia: 31 };
  });
}
export const compOn = () => fechaCfg().modo !== 'ultimo';
export function fimComp(ym) {
  return memo('fc:' + ym, () => {
    const c = fechaCfg();
    if (c.modo === 'ultimo') return dataNoMes(ym, 31);
    const k = c.dia <= 15 ? addYm(ym, 1) : ym;
    if (c.modo === 'salario') {
      const x = S.d.lancamentos.find(l => l.recorrencia === c.r.id && l.competencia === k && !l.pulado);
      if (x && pData(x.data)) return String(x.data).slice(0, 10);
      return dataFixo(c.r, k);  // O salário no fim de semana vai para a segunda (ou a sexta)
    }
    return dataNoMes(k, c.dia);
  });
}
const iniComp = ym => somaDia(fimComp(addYm(ym, -1)), 1);
// o mês do caixa (AAAA-MM) de uma data AAAA-MM-DD
export function compYm(dt) {
  const ym = ymDe(dt);
  if (!compOn()) return ym;
  for (const k of [addYm(ym, -1), ym]) if (dt <= fimComp(k)) return k;
  return addYm(ym, 1);
}
export const compHoje = () => compYm(iso(hoje()));
export const diaMes = s => `${s.slice(8, 10)}/${s.slice(5, 7)}`;
export const faixaComp = ym => `${diaMes(iniComp(ym))} a ${diaMes(fimComp(ym))}`;

export function contas() {
  return memo('contas', () => {
    const out = [];
    for (const b of S.d.bancos) for (const c of b.contas || []) out.push(Object.assign({}, c, { banco: b.id, bancoNome: b.nome, cor: b.cor }));
    return out;
  });
}
export const contaDe = id => contas().find(c => c.id === id);
export const nomeConta = c => c ? c.bancoNome + (c.pessoa ? ' · ' + c.pessoa : '') : 'Sem conta';
export const ehRec = l => l.tipo === 'receita';
export const sinal = l => ehRec(l) ? 1 : -1;
// O estorno é um recebimento no cartão (a compra devolvida): desconta da fatura e não entra na conta. No que entrou e saiu do mês, é uma saída a
// menos; se ele passa das compras, o que sobra conta como entrada (o estorno e o sem_negativo do calc.py)
export const ehEstorno = l => ehRec(l) && !!l.cartao;
export const ehEntrada = l => ehRec(l) && !ehEstorno(l);
export const valorSaida = l => (ehEstorno(l) ? -1 : 1) * (+l.valor || 0);
export const semNegativo = (ent, sai) => sai < 0 ? [ent - sai, 0] : [ent, sai];
export const catDe = id => S.d.categorias.find(c => c.id === id);
export const corCat = l => l.ajuste ? '#B5B9C2' : (corOk(catDe(l.categoria)?.cor) || '#B5B9C2');

export function dataCaixa(l) {
  if (l.vinculo && l.tipo !== 'receita') { const dv = dataVinculo(l); if (dv) return dv; }
  if (!l.cartao) return l.data;
  if (l.pago && l.fatura) return l.fatura;  // A compra paga fica na fatura em que foi paga
  const c = contaDe(l.conta), d = pData(l.data);
  return c && c.cartao && d ? faturaDe(c, d, l, l.grupo ? memo('parcelas', () => primeirasParcelas(S.d)).get(l.grupo) : null) : l.data;
}
// o vencimento da fatura que pega a compra do dia d: do dia do fechamento em diante, a seguinte (o fatura_de do calc.py). Num mês mais curto que o
// dia do fechamento (fecha 31, compra em 30/11), o último dia do mês é o do fechamento; e as parcelas de uma compra caem uma em cada fatura: quem
// diz se é a do mês ou a seguinte é a primeira (o dia 30 vira 28 em fevereiro). A parcela que mudou de dia à mão segue a data dela
export function faturaDe(c, d, l, primeira) {
  const fech = +c.fechamento || 1, venc = +c.vencimento || 10;
  const fechou = x => x.getDate() >= Math.min(fech, new Date(x.getFullYear(), x.getMonth() + 1, 0).getDate());
  const k = primeira ? numParcela(l) : 0;
  let passou = fechou(d);
  if (k && dataNoMes(addYm(ymDe(iso(primeira.d)), k - primeira.k), primeira.dia) === iso(d)) passou = primeira.d.getDate() === primeira.dia ? fechou(primeira.d) : primeira.dia >= fech;
  return dataNoMes(iso(new Date(d.getFullYear(), d.getMonth() + (passou ? 1 : 0) + (venc <= fech ? 1 : 0), 1)).slice(0, 7), venc);
}
const numParcela = l => +(/^(\d+)\/\d+$/.exec(l.parcela || '') || [])[1] || 0;
// a primeira parcela de cada compra parcelada no cartão: a data, o número e o dia da compra (o maior do grupo)
function primeirasParcelas(d) {
  const out = new Map();
  for (const l of d.lancamentos) {
    const k = l.grupo && l.cartao ? numParcela(l) : 0, x = k ? pData(l.data) : null;
    if (!x) continue;
    const era = out.get(l.grupo), dia = Math.max(x.getDate(), era ? era.dia : 0);
    out.set(l.grupo, !era || k < era.k ? { d: x, k, dia } : { d: era.d, k: era.k, dia });
  }
  return out;
}
// O dia em que o que está pago mexeu no saldo: o do caixa ou, pago antes de vencer, o em que foi pago (pago_em)
export const diaPago = (l, dc = l.dc || dataCaixa(l)) => l.pago_em && l.pago_em < dc ? l.pago_em : dc;
// A compra paga guarda a fatura em que ficou, e o que é pago antes de vencer, o dia: quem grava isso é o servidor (o carimbar_pagos do calc.py);
// aqui, a mesma conta para a prévia
export const chavePago = l => [l.data, l.conta || '', !!l.cartao].join('|');
function faturaEm(l, d, parcelas) {
  const c = l.cartao && d.bancos.flatMap(b => b.contas || []).find(x => x.id === l.conta), dt = pData(l.data);
  return c && c.cartao && dt ? faturaDe(c, dt, l, parcelas.get(l.grupo)) : '';
}
export function pagosDe(d) {
  const p = primeirasParcelas(d);
  return new Map(d.lancamentos.filter(l => l.pago).map(l => [l.id, [chavePago(l), l.fatura || faturaEm(l, d, p)]]));
}
export function carimbarPagos(d, antes) {
  const hj = iso(hoje()), p = primeirasParcelas(d);
  for (const l of d.lancamentos) {
    if (!l.pago || l.pulado) { delete l.fatura; delete l.pago_em; continue; }
    const era = antes.get(l.id);
    if (era && era[0] === chavePago(l)) { if (era[1] && !l.fatura) l.fatura = era[1]; continue; }
    // a fatura que veio diferente da gravada é a do Desfazer: fica
    if (!l.fatura || (era && l.fatura === era[1])) { const f = faturaEm(l, d, p); if (f) l.fatura = f; else delete l.fatura; }
    if (!l.pago_em && (l.fatura || l.data) > hj) l.pago_em = hj;
  }
}

// O que o app aprende com o uso, sem a IA (as mesmas contas do calc.py: chave_descricao e categoria_aprendida)
const MES_DESC_RE = /\b(?:de |do |da )?(?:janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b/g;
export const chaveDescricao = t => semAcento(t).replace(MES_DESC_RE, ' ').replace(/[^a-z ]+/g, ' ').split(' ').filter(Boolean).join(' ');
function maisComum(cats) {
  const conta = new Map();
  cats.forEach((c, i) => conta.set(c, [(conta.get(c) || [0])[0] + 1, i]));
  let melhor = null;
  for (const [c, v] of conta) if (!melhor || v[0] > melhor[1][0] || (v[0] === melhor[1][0] && v[1] > melhor[1][1])) melhor = [c, v];
  return [melhor[0], melhor[1][0]];
}
/* A compra separada por categoria (a nota do mercado, do InventarIA): um lançamento para cada uma, todos com a mesma `compra`. No banco ela é uma
   linha só. As mesmas contas do calc.py: partes_da_compra, juntar_compra e igualar_compra */
const COMPRA_RE = /^[A-Za-z0-9_-]{4,40}$/;
const chaveCompra = l => l.compra ? l.compra + '|' + (l.parcela || '') : '';
export const somaValor = ls => round2(ls.reduce((s, l) => s + (+l.valor || 0), 0));
export const partesDaCompra = (d, l) => l.compra ? d.lancamentos.filter(x => chaveCompra(x) === chaveCompra(l)) : [l];
export const limparCompra = l => !('compra' in l) || (typeof l.compra === 'string' && COMPRA_RE.test(l.compra)) ? l : (({ compra, ...resto }) => resto)(l);
function gruposDaCompra(ls) {
  const m = new Map();
  for (const l of ls) { const k = chaveCompra(l) || l; if (m.has(k)) m.get(k).push(l); else m.set(k, [l]); }
  return m;
}
export const juntarCompra = ls => [...gruposDaCompra(ls).values()].map(g => g.length === 1 ? g[0]
  : Object.assign({}, g.reduce((m, x) => (+x.valor || 0) > (+m.valor || 0) ? x : m), { valor: somaValor(g), pago: g.every(x => x.pago), _partes: g }));
export function igualarCompra(d, l) {
  for (const x of partesDaCompra(d, l)) for (const k of ['data', 'conta', 'cartao', 'pago', 'pago_em']) if (k in l) x[k] = l[k]; else delete x[k];
}
// a parte, na linha do lançamento: de quanto é a compra (ou a parcela dela)
export function textoParte(l) {
  const g = l.compra && memo('compras', () => gruposDaCompra(S.d.lancamentos.filter(x => x.compra))).get(chaveCompra(l));
  return g && g.length > 1 ? `parte da ${l.parcela ? 'parcela' : 'compra'} de ${brl(somaValor(g)).replace(/ /g, '\u00a0')}` : '';
}
export function categoriaAprendida(tipo, descricao) {
  const k = chaveDescricao(descricao);
  if (!k) return '';
  const padrao = tipo === 'receita' ? 'c-outros-receb' : 'c-outros-gastos';
  const cats = new Set(S.d.categorias.filter(c => (c.tipo || 'despesa') === tipo).map(c => c.id));
  const usados = juntarCompra(S.d.lancamentos).filter(l => (l.tipo || 'despesa') === tipo && !l.ajuste && cats.has(l.categoria) && l.categoria !== padrao)
    .map(l => [chaveDescricao(l.descricao), l.categoria]);
  const iguais = usados.filter(u => u[0] === k).map(u => u[1]).slice(-12);
  if (iguais.length) return maisComum(iguais)[0];
  const p = k.split(' ')[0];
  if (p.length < 4) return '';
  const parecidos = usados.filter(u => u[0].split(' ')[0] === p).map(u => u[1]).slice(-12);
  if (parecidos.length >= 3) { const [c, n] = maisComum(parecidos); if (n / parecidos.length >= 0.8) return c; }
  return '';
}

export function ocorrencia(r, ym) {
  const o = Object.assign({}, r, { id: `v:${r.id}:${ym}`, virtual: true, recorrencia: r.id, competencia: ym, data: dataFixo(r, ym), pago: false });
  delete o.inicio; delete o.fim; delete o.dia; delete o.fds;
  o.dc = dataCaixa(o);
  return o;
}
// O Outro do Repetir é o fixo de tantos em tantos meses, guardado com freq 'meses' e o cada (24 = a cada 2 anos). As contas são as do calc.py:
// meses_fixo, repeticao, cada_fixo, ativa_em, ainda_vale
export const OUTRO_ATE = { minutos: 600, horas: 10, dias: 365, meses: 120, anos: 10 };  // o número do Outro: de 1 a tanto
export const numeroOutro = (v, un) => Number.isInteger(v) && v >= 1 && v <= OUTRO_ATE[un] ? v : 0;
export const mesesFixo = r => r.freq === 'anual' ? 12 : r.freq === 'meses' && numeroOutro(r.cada, 'meses') || 1;
export const repeticao = n => n === 12 ? { freq: 'anual' } : n > 1 ? { freq: 'meses', cada: n } : {};
export const cadaTxt = n => n === 1 ? 'todo mês' : n === 12 ? 'todo ano' : n % 12 ? `a cada ${n} meses` : `a cada ${n / 12} anos`;
export const diasTxt = n => n === 1 ? 'todo dia' : `a cada ${n} dias`;
export const porTempo = t => t.replace(/^todo /, 'por ');  // depois de um valor: por mês, por ano, a cada 3 meses
// todo dia 10; todo ano em março, dia 10; a cada 3 meses, dia 10
export const quandoFixo = r => { const n = mesesFixo(r); return n === 1 ? `todo dia ${r.dia}` : `${cadaTxt(n)}${n % 12 ? '' : ` em ${MESES_LONGOS[+String(r.inicio).slice(5, 7) - 1]}`}, dia ${r.dia}`; };
// A recorrência acontece na competência ym? Todo mês; no mês em que começou, todo ano; ou de tantos em tantos meses, contados do começo.
export const difYm = (a, b) => (+b.slice(0, 4) - +a.slice(0, 4)) * 12 + +b.slice(5, 7) - +a.slice(5, 7);  // de um mês ao outro
export function ativaEm(r, ym) {
  const ini = r.inicio || '9999-99', n = mesesFixo(r);
  return ini <= ym && !(r.fim && r.fim < ym) && (n === 1 || difYm(ini, ym) % n === 0);
}
/* A data de um fixo de tantos em tantos meses levada para outro mês, no Salvar todas as vezes: antes, só o dia mudava. As vezes que faltam andam a
   mesma distância. A que já passou sem pagar fica no mês dela, e a que já foi paga, com a data de quando foi. */
export function andarFixo(d, antes, r, ymc, salto) {
  const de = ymc < ymHoje() ? ymc : ymHoje(), da = ym => d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
  let ym = antes.inicio;
  for (let l; ativaEm(antes, ym) && (l = da(ym), ym < de || (l && (l.pago || l.pulado))); ym = addYm(ym, mesesFixo(antes))) {
    if (!l) d.lancamentos.push(materializar(Object.assign(ocorrencia(r, ym), { data: dataFixo(antes, ym) })));
  }
  if (!ativaEm(antes, ym)) return;  // o fixo já acabou: não falta nenhuma
  r.inicio = addYm(ym, salto);
  if (r.fim) r.fim = addYm(r.fim, salto);
  for (const l of d.lancamentos) {
    if (l.recorrencia !== r.id || !(l.competencia >= ym)) continue;
    const vai = addYm(l.competencia, salto);
    if (!l.pago && !l.pulado && String(l.data || '').slice(0, 10) === dataFixo(antes, l.competencia)) l.data = dataFixo(r, vai);
    l.competencia = vai;
  }
}
// o fixo ainda acontece depois do mês ym? 12 meses à frente, ou uma volta inteira do de 2 anos
export function aindaVale(r, ym) {
  for (let k = Math.max(12, mesesFixo(r)); k > 0; k--) if (ativaEm(r, addYm(ym, k))) return true;
  return false;
}
export function proximaYm(r) {
  let ym = addYm(ymHoje(), 1) < (r.inicio || '') ? r.inicio : addYm(ymHoje(), 1);
  for (let k = 0; k < Math.max(12, mesesFixo(r)) && !ativaEm(r, ym); k++) ym = addYm(ym, 1);
  return ym;
}
// a próxima data do fixo, de hoje em diante; o que acabou não tem
export function proximaVez(r) {
  const hj = iso(hoje());
  let ym = ymHoje() < (r.inicio || '') ? r.inicio : ymHoje();
  for (let k = 0; k <= Math.max(12, mesesFixo(r)); k++, ym = addYm(ym, 1)) if (ativaEm(r, ym) && dataFixo(r, ym) >= hj) return dataFixo(r, ym);
  return '';
}
// 2 de fevereiro; 2 de fevereiro de 2028 (o ano, só quando não é este)
export const diaExtenso = d => `${+d.slice(8, 10)} de ${MESES_LONGOS[+d.slice(5, 7) - 1]}${d.slice(0, 4) === iso(hoje()).slice(0, 4) ? '' : ` de ${d.slice(0, 4)}`}`;
// Aporte: um tipo de conta a pagar, o compromisso de aplicar nos seus investimentos. Os aportes fixos
// (todo mês, todo ano dividido por 12, ou a cada 3 meses dividido por 3) somam o aporte por mês da projeção na aba Invest.
export const recPorId = () => memo('recId', () => new Map(S.d.recorrencias.map(r => [r.id, r])));
export const ehAporte = l => !!(l.aporte || (l.recorrencia && recPorId().get(l.recorrencia)?.aporte));
export const aportesFixos = () => S.d.recorrencias.filter(r => r.aporte && (!r.fim || r.fim >= ymHoje()));
export const aporteMensal = () => round2(aportesFixos().reduce((s, r) => s + mensalRec(r), 0));
export function novoAporte() {
  abrirLancamento(null, { tipo: 'despesa', aporte: true, categoria: 'c-investimentos', repete: 'mensal', cartao: false });
}
/* --------- créditos e descontos do recebimento: o bruto entra, impostos e plano descontados na fonte saem no mesmo dia */
export const temPartes = l => Array.isArray(l.partes) && l.partes.length > 0;
export const temDescontos = l => ehRec(l) && Array.isArray(l.descontos) && l.descontos.length > 0;
export const somaPartes = partes => round2((partes || []).reduce((s, p) => s + (+p.valor || 0), 0));
function parteDe(l, id) { return id && temPartes(l) ? l.partes.find(p => p.id === id) : null; }
const baseDesc = (l, x) => { const p = parteDe(l, x.base); return p ? (+p.valor || 0) : (+l.valor || 0); };
export const valorDesc = (l, x) => round2(x.modo === 'pct' ? baseDesc(l, x) * (+x.valor || 0) / 100 : (+x.valor || 0));
export function descontosDe(l) {
  if (!temDescontos(l) || l.desconto) return [];
  const out = [];
  for (const x of l.descontos) {
    const v = valorDesc(l, x);
    if (!(v > 0)) continue;
    out.push({ id: `d:${l.id}:${x.id}`, pai: l.id, paiDesc: l.descricao, desconto: true, tipo: 'despesa', descricao: x.descricao || 'Desconto',
      valor: v, categoria: x.categoria || '', conta: l.conta || '', cartao: false, data: l.data, dc: l.dc || l.data, pago: !!l.pago, pago_em: l.pago_em,
      competencia: l.competencia || null, regra: x, baseNome: parteDe(l, x.base)?.descricao || '' });
  }
  return out;
}
export const totalDescontos = l => round2(descontosDe(l).reduce((s, d) => s + d.valor, 0));
export const liquidoDe = l => round2((+l.valor || 0) - totalDescontos(l));
// O que cai na conta de um recebimento fixo: sem os descontos e sem os gastos que saem dele (o plano de saúde descontado do salário), a mesma conta
// do Caixa e da janela; os Fixos esqueciam os gastos ligados
export const ligadosDoFixo = (r, ym = ymHoje()) => S.d.recorrencias.filter(x => x.tipo !== 'receita' && x.vinculo === r.id && ativaEm(x, ym));
export const liquidoFixo = r => round2(liquidoDe(r) - ligadosDoFixo(r).reduce((s, x) => s + (+x.valor || 0), 0));
export const regraDesc = d => d.regra.modo === 'pct' ? `${pct(+d.regra.valor)}% ${d.baseNome ? 'de ' + d.baseNome : 'do bruto'}` : 'valor fixo';
export const NA_FONTE = 'já pago, na fonte';
export function comDescontos(lista) { const out = []; for (const l of lista) { out.push(l); for (const d of descontosDe(l)) out.push(d); } return out; }

/* --------- despesa ligada a um recebimento fixo (plano de saúde descontado do salário): a baixa dela vem com a do recebimento */
export const recMat = () => memo('recMat', () => { const m = new Map(); for (const l of S.d.lancamentos) if (l.recorrencia && l.competencia) m.set(l.recorrencia + '|' + l.competencia, l); return m; });
export const compDe = l => l.competencia || ymDe(l.data);
function dataVinculo(l) {
  const r = recPorId().get(l.vinculo);
  if (!r) return null;
  const ym = compDe(l), m = recMat().get(r.id + '|' + ym);
  return m && !m.pulado ? m.data : (ativaEm(r, ym) ? dataFixo(r, ym) : null);
}
export const nomeVinculo = l => recPorId().get(l.vinculo)?.descricao || 'recebimento';
export const recebimentosFixos = () => S.d.recorrencias.filter(r => r.tipo === 'receita' && (!r.fim || r.fim >= ymHoje()));
// quando um recebimento fixo muda de situação, as despesas ligadas a ele naquele mês acompanham (mesma data e conta)
export function baixaVinculados(d, rec) {
  if (!rec || !rec.recorrencia || rec.tipo !== 'receita') return;
  const ym = rec.competencia || ymDe(rec.data);
  for (const r of d.recorrencias) {
    if (r.tipo === 'receita' || r.vinculo !== rec.recorrencia || !ativaEm(r, ym)) continue;
    const x = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
    if (x) { if (!x.pulado) Object.assign(x, { pago: !!rec.pago, data: rec.data, conta: rec.conta || x.conta, cartao: false }); }
    else if (rec.pago) d.lancamentos.push(materializar(Object.assign({}, r, { data: rec.data, recorrencia: r.id, competencia: ym, pago: true, conta: rec.conta || r.conta, cartao: false })));
  }
  for (const x of d.lancamentos) {
    if (x.tipo !== 'receita' && !x.recorrencia && x.vinculo === rec.recorrencia && ymDe(x.data) === ym) Object.assign(x, { pago: !!rec.pago, data: rec.data, conta: rec.conta || x.conta, cartao: false });
  }
}

export function feitos() { return memo('feitos', () => new Set(S.d.lancamentos.filter(l => l.recorrencia).map(l => l.recorrencia + '|' + l.competencia))); }

// Tudo o que entra ou sai do caixa entre dois meses (pela data do caixa: no cartão, o vencimento da fatura)
export function lancamentosEntre(ymIni, ymFim) {
  return memo(`e:${ymIni}:${ymFim}`, () => {
    const out = [];
    for (const l of S.d.lancamentos) {
      if (l.pulado) continue;
      const dc = dataCaixa(l), ym = compYm(dc);
      if (ym >= ymIni && ym <= ymFim) out.push(Object.assign({ dc }, l));
    }
    const f = feitos();
    // Com O mês fecha, o fixo do mês seguinte pode cair neste (o salário de 10/12 em novembro)
    for (let ym = addYm(ymIni, -2), ate = addYm(ymFim, 1); ym <= ate; ym = addYm(ym, 1)) {
      for (const r of S.d.recorrencias) {
        if (!ativaEm(r, ym) || f.has(r.id + '|' + ym)) continue;
        const o = ocorrencia(r, ym), y = compYm(o.dc);
        if (y >= ymIni && y <= ymFim) out.push(o);
      }
    }
    return comDescontos(out).sort((a, b) => a.dc < b.dc ? -1 : a.dc > b.dc ? 1 : (ehRec(b) - ehRec(a)));
  });
}
// Lançamentos pela data da compra (para as categorias)
export function lancamentosCompetencia(ym) {
  return memo('c:' + ym, () => {
    const out = S.d.lancamentos.filter(l => !l.pulado && compYm(String(l.data || '').slice(0, 10)) === ym).map(l => Object.assign({ dc: dataCaixa(l) }, l));
    const f = feitos();
    // o mês antes e o depois: com O mês fecha, ou com o fim de semana levando o fixo para o mês vizinho
    for (const y of [addYm(ym, -1), ym, addYm(ym, 1)]) {
      for (const r of S.d.recorrencias) {
        if (!ativaEm(r, y) || f.has(r.id + '|' + y)) continue;
        const o = ocorrencia(r, y);
        if (compYm(o.data) === ym) out.push(o);
      }
    }
    return comDescontos(out);
  });
}
export function acharLanc(id) {
  if (String(id).startsWith('d:')) return acharLanc(String(id).slice(2, String(id).lastIndexOf(':')));
  if (String(id).startsWith('v:')) {
    const [, rid, ym] = id.split(':');
    const r = S.d.recorrencias.find(x => x.id === rid);
    return r ? ocorrencia(r, ym) : null;
  }
  const l = S.d.lancamentos.find(x => x.id === id);
  return l ? Object.assign({ dc: dataCaixa(l) }, l) : null;
}
export function materializar(l, extra) {
  const o = { id: uid(), tipo: l.tipo, descricao: l.descricao, valor: +l.valor || 0, categoria: l.categoria || '', conta: l.conta || '',
    cartao: !!l.cartao, data: l.data, pago: !!l.pago, obs: l.obs || '', recorrencia: l.recorrencia || null, competencia: l.competencia || null };
  if (l.aporte) o.aporte = true;
  if (l.vinculo) o.vinculo = l.vinculo;
  if (l.codigo) o.codigo = l.codigo;
  if ('ir' in l && !l.virtual) o.ir = l.ir;
  if ('racha' in l && !l.virtual) o.racha = l.racha;
  if ('reembolso' in l && !l.virtual) o.reembolso = l.reembolso;
  if (temPartes(l)) o.partes = clone(l.partes);
  if (Array.isArray(l.descontos) && l.descontos.length) o.descontos = clone(l.descontos);
  return Object.assign(o, extra || {});
}

export function saldoCaixa(ate = iso(hoje())) {
  return memo('s:' + ate, () => {
    let s = 0;
    for (const l of S.d.lancamentos) if (!l.pulado && l.pago && diaPago(l) <= ate) s += sinal(l) * (+l.valor || 0) - totalDescontos(l);
    return s;
  });
}
export function resumoMes(ym) {
  let entrou = 0, saiu = 0, aEntrar = 0, aSair = 0;
  for (const l of lancamentosEntre(ym, ym)) {
    if (l.ajuste) continue;
    const v = valorSaida(l);
    if (ehEntrada(l)) { if (l.pago) entrou += v; else aEntrar += v; } else if (l.pago) saiu += v; else aSair += v;
  }
  [entrou, saiu] = semNegativo(entrou, saiu);
  [aEntrar, aSair] = semNegativo(aEntrar, aSair);
  return { entrou, saiu, aEntrar, aSair, sobra: entrou - saiu, previsto: entrou + aEntrar - saiu - aSair };
}
export function saldoPrevisto(ym) {
  let s = saldoCaixa(fimComp(ym));
  const ini = addYm(compHoje(), -2);
  if (ym < ini) return s;
  for (const l of lancamentosEntre(ini, ym)) if (!l.pago) s += sinal(l) * (+l.valor || 0);
  return s;
}
export function faturasDe(lista) {
  const m = new Map();
  for (const l of lista) {
    if (!l.cartao || !contaDe(l.conta)?.cartao) continue;
    const k = l.conta + '|' + l.dc;
    const f = m.get(k) || { k, conta: l.conta, dc: l.dc, itens: [], total: 0, pago: true };
    f.itens.push(l);
    f.total += (ehRec(l) ? -1 : 1) * (+l.valor || 0);
    if (!l.pago) f.pago = false;
    m.set(k, f);
  }
  return [...m.values()];
}
export function temCaixa() { return S.d.lancamentos.length > 0 || S.d.recorrencias.length > 0; }
