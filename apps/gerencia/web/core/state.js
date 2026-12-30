/* O estado da tela e o que se guarda no aparelho. */
import { DEFAULT_CATEGORIES, clearPurchase } from "../helpers/cash-math.js";
import { clone, iso, pData, store } from "../helpers/format.js";
import { DIALOG } from "../shared/window-mode.js";
import { DEFAULT_SETTINGS, DEFAULT_INDICES } from "./constants.js";

/* ------------------------------------------------------------------ estado */
// Até a 1.25, Mais era em abas (maisAba). Agora Mais é um menu: Bancos, Caixa e Invest viraram telas (maisTela) e as
// outras abas ficaram em Configurações. Quem abre o app atualizado volta no mesmo lugar, já no caminho novo.
function storedUi() {
  const u = store.get('ui', {});
  if (u && typeof u === 'object' && u.maisTela === undefined && u.maisAba) {
    const screen = ['bancos', 'caixa', 'invest'].includes(u.maisAba) ? u.maisAba : 'config';
    u.maisTela = u.tab === 'mais' ? screen : '';
    if (screen !== 'config') u.maisAba = 'integracoes';
  }
  return u;
}
export const S = {
  d: null,
  usuario: null,
  oculto: store.get('oculto', false),
  ui: Object.assign({
    tab: 'inicio', filtro: 'todos', pessoa: null, banco: null, busca: '', buscaAberta: false, cxBusca: '', agoraBusca: '',
    gAnos: 5, gIR: false, gSemBens: false, gAgrup: 'banco', gSel: null, gVenc: '', gVencSel: null,
    cxModo: 'lista', cxMes: null, cxFiltro: 'tudo', cxPeriodo: 'meio', cxAtras: 24, cxFrente: 0, cxSel: null, faturaAberta: null,
    catPer: 'mes', catMes: null,  // O período das Categorias (o Mês atual de início)
    maisTela: '', maisAba: 'integracoes',
  }, storedUi(), { gIR: false, gSemBens: false }), // Descontar IR e Ocultar bens começam desligados toda vez
  ia: null,
  dicas: null,
  bens: null,
  bensSign: {},  // com 0% por ano, o Perde (1) ou Valoriza (-1) escolhido em cada categoria: o número não guarda o sinal
};
// A janela do CorrerIA abre com o que a tela diria de início (o Agora) e não muda a tela guardada do app
if (DIALOG) Object.assign(S.ui, { tab: 'inicio', maisTela: '' });
export const saveUI = () => {
  if (DIALOG) return;
  const { tab, filtro: filterSel, gAnos: gYears, gAgrup: gGroup, gVenc: gDue, cxModo: cashMode, cxFiltro: cashFilter, cxPeriodo: cashPeriod, cxAtras: cashBehind, cxFrente: cashFront, catPer, catMes: catMonth, maisTela: moreSection, maisAba: moreTab } = S.ui;
  store.set('ui', { tab, filtro: filterSel, gAnos: gYears, gAgrup: gGroup, gVenc: gDue, cxModo: cashMode, cxFiltro: cashFilter, cxPeriodo: cashPeriod, cxAtras: cashBehind, cxFrente: cashFront, catPer, catMes: catMonth, maisTela: moreSection, maisAba: moreTab });
};

// O Salário sempre existe, com esse nome (o calc.salario_fixo do servidor); só a cor muda, e os Descontos na fonte são só dele
export const SALARY = 'c-salario';
function recurringSalary(cats) {
  const s = cats.find(c => c && c.id === SALARY);
  if (s) Object.assign(s, { nome: 'Salário', tipo: 'receita' });
  else { const k = cats.findIndex(c => c && c.tipo === 'receita'); cats.splice(k < 0 ? cats.length : k, 0, clone(DEFAULT_CATEGORIES.find(c => c.id === SALARY))); }
  return cats;
}
// Os dias marcados com Não trabalhei (o limpar_folgas do hourly_salary.py) e os avisos já vistos (o normalizar do server.py)
export const clearDaysOff = v => [...new Set((Array.isArray(v) ? v : []).filter(x => typeof x === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(x) && iso(pData(x)) === x))].sort().slice(-400);
export const clearSeen = v => [...new Set((Array.isArray(v) ? v : []).filter(x => typeof x === 'string' && x && x.length <= 160))].slice(-100);
/* O reembolso de cada despesa, o limpar do refund.py: os campos certos, só em despesa, e o que perdeu a entrada (apagada, ou que deixou de ser um
   recebimento) volta a esperar */
export const REFUND_DUE_DATE = 30, REFUND_MISSING = 7;  // o que a tela propõe para quem não é o plano (o do plano: planRefundDays); sem pedir há 7 dias, o Agora avisa
const validDay = s => typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s) && iso(pData(s)) === s;
export function clearRefund(x, recurring) {
  if (!x || typeof x !== 'object' || !['plano', 'empresa', 'pessoa', 'outro'].includes(x.a)) return null;
  const o = { a: x.a }, name = String(x.nome || '').trim().split(/\s+/).join(' ').slice(0, 60), v = k => typeof x[k] === 'number' && x[k] > 0 && x[k] < 1e9 ? Math.round(x[k] * 100) / 100 : 0;
  if (name && (x.a === 'pessoa' || x.a === 'outro')) o.nome = name;
  if (v('espera')) o.espera = v('espera');
  if (typeof x.prazo === 'number' && x.prazo >= (x.a === 'plano' ? 1 : 0) && x.prazo <= 365) o.prazo = Math.floor(x.prazo);  // no plano, só o do contrato
  else if (x.a !== 'plano') o.prazo = REFUND_DUE_DATE;
  if (recurring) return /^\d{4}-(0[1-9]|1[0-2])$/.test(x.desde || '') ? Object.assign(o, { desde: x.desde }) : o;
  if (validDay(x.pedido)) o.pedido = x.pedido;
  if (validDay(x.desistiu)) o.desistiu = x.desistiu;
  else if (typeof x.entrada === 'string' && x.entrada && validDay(x.ok)) Object.assign(o, { entrada: x.entrada.slice(0, 60), ok: x.ok }, v('voltou') ? { voltou: v('voltou') } : {});
  return o;
}
function clearRefunds(entries, recurrences) {
  const enterAll = new Set(entries.filter(l => l.tipo === 'receita' && !l.pulado).map(l => l.id));
  const one = (l, recurring) => {
    if (!('reembolso' in l)) return l;
    const { reembolso: refundPayment, ...rest } = l, x = l.tipo === 'receita' || l.aporte || l.ajuste ? null : clearRefund(refundPayment, recurring);
    if (x && x.entrada && !enterAll.has(x.entrada)) for (const k of ['entrada', 'voltou', 'ok']) delete x[k];
    return x || !recurring && refundPayment === null && l.recorrencia ? Object.assign(rest, { reembolso: x }) : rest;
  };
  return { lancamentos: entries.map(l => one(l)), recorrencias: recurrences.map(r => one(r, true)) };
}
export function normalize(d) {
  d = d || {};
  const itemList = v => Array.isArray(v) ? v : [];
  const settings = Object.assign({}, DEFAULT_SETTINGS, d.ajustes || {});
  Object.assign(settings, { hora_folgas: clearDaysOff(settings.hora_folgas), avisos_vistos: clearSeen(settings.avisos_vistos) });
  return {
    schema: 1, rev: d.rev || 0, exemplo: !!d.exemplo,
    bancos: itemList(d.bancos).map(b => Object.assign({}, b, {
      contas: Array.isArray(b.contas) && b.contas.length ? b.contas : [{ id: b.id + '-c1', pessoa: '', cartao: false, fechamento: 1, vencimento: 10 }],
    })),
    ...clearRefunds(itemList(d.lancamentos).map(clearPurchase), itemList(d.recorrencias)),
    categorias: recurringSalary(Array.isArray(d.categorias) ? d.categorias : clone(DEFAULT_CATEGORIES)),
    investimentos: Array.isArray(d.investimentos) ? d.investimentos : [],
    beneficios: itemList(d.beneficios),
    metas: itemList(d.metas),
    horas: itemList(d.horas),
    cofrinhos: itemList(d.cofrinhos).map(c => Object.assign({}, c, { mov: itemList(c.mov) })),
    financiamentos: itemList(d.financiamentos).map(f => Object.assign({}, f, { extras: itemList(f.extras) })),
    indices: Object.assign({}, DEFAULT_INDICES, d.indices || {}),
    ajustes: settings,
    historico: Array.isArray(d.historico) ? d.historico : [],
    pedidos: itemList(d.pedidos),  // Os números das últimas gravações (o pedido do persistir)
    dados: d.dados || {},  // O arquivo dos dados que não abriu ({voltou} ou {nao_abriu}, do servidor)
  };
}
