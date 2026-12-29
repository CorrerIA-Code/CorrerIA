/* O estado da tela e o que se guarda no aparelho. */
import { CATEGORIAS_PADRAO, limparCompra } from "../helpers/cash-math.js";
import { clone, iso, pData, store } from "../helpers/format.js";
import { JANELA } from "../shared/window-mode.js";
import { AJUSTES_PADRAO, INDICES_PADRAO } from "./constants.js";

/* ------------------------------------------------------------------ estado */
// Até a 1.25, Mais era em abas (maisAba). Agora Mais é um menu: Bancos, Caixa e Invest viraram telas (maisTela) e as
// outras abas ficaram em Configurações. Quem abre o app atualizado volta no mesmo lugar, já no caminho novo.
function uiGuardada() {
  const u = store.get('ui', {});
  if (u && typeof u === 'object' && u.maisTela === undefined && u.maisAba) {
    const tela = ['bancos', 'caixa', 'invest'].includes(u.maisAba) ? u.maisAba : 'config';
    u.maisTela = u.tab === 'mais' ? tela : '';
    if (tela !== 'config') u.maisAba = 'integracoes';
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
  }, uiGuardada(), { gIR: false, gSemBens: false }), // Descontar IR e Ocultar bens começam desligados toda vez
  ia: null,
  dicas: null,
  bens: null,
  bensSign: {},  // com 0% por ano, o Perde (1) ou Valoriza (-1) escolhido em cada categoria: o número não guarda o sinal
};
// A janela do CorrerIA abre com o que a tela diria de início (o Agora) e não muda a tela guardada do app
if (JANELA) Object.assign(S.ui, { tab: 'inicio', maisTela: '' });
export const salvarUI = () => {
  if (JANELA) return;
  const { tab, filtro, gAnos, gAgrup, gVenc, cxModo, cxFiltro, cxPeriodo, cxAtras, cxFrente, catPer, catMes, maisTela, maisAba } = S.ui;
  store.set('ui', { tab, filtro, gAnos, gAgrup, gVenc, cxModo, cxFiltro, cxPeriodo, cxAtras, cxFrente, catPer, catMes, maisTela, maisAba });
};

// O Salário sempre existe, com esse nome (o calc.salario_fixo do servidor); só a cor muda, e os Descontos na fonte são só dele
export const SALARIO = 'c-salario';
function salarioFixo(cats) {
  const s = cats.find(c => c && c.id === SALARIO);
  if (s) Object.assign(s, { nome: 'Salário', tipo: 'receita' });
  else { const k = cats.findIndex(c => c && c.tipo === 'receita'); cats.splice(k < 0 ? cats.length : k, 0, clone(CATEGORIAS_PADRAO.find(c => c.id === SALARIO))); }
  return cats;
}
// Os dias marcados com Não trabalhei (o limpar_folgas do hourly_salary.py) e os avisos já vistos (o normalizar do server.py)
export const limparFolgas = v => [...new Set((Array.isArray(v) ? v : []).filter(x => typeof x === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(x) && iso(pData(x)) === x))].sort().slice(-400);
export const limparVistos = v => [...new Set((Array.isArray(v) ? v : []).filter(x => typeof x === 'string' && x && x.length <= 160))].slice(-100);
/* O reembolso de cada despesa, o limpar do refund.py: os campos certos, só em despesa, e o que perdeu a entrada (apagada, ou que deixou de ser um
   recebimento) volta a esperar */
export const REEMB_PRAZO = 30, REEMB_FALTA = 7;  // o que a tela propõe para quem não é o plano (o do plano: planRefundDays); sem pedir há 7 dias, o Agora avisa
const diaCerto = s => typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s) && iso(pData(s)) === s;
export function limparReembolso(x, fixo) {
  if (!x || typeof x !== 'object' || !['plano', 'empresa', 'pessoa', 'outro'].includes(x.a)) return null;
  const o = { a: x.a }, nome = String(x.nome || '').trim().split(/\s+/).join(' ').slice(0, 60), v = k => typeof x[k] === 'number' && x[k] > 0 && x[k] < 1e9 ? Math.round(x[k] * 100) / 100 : 0;
  if (nome && (x.a === 'pessoa' || x.a === 'outro')) o.nome = nome;
  if (v('espera')) o.espera = v('espera');
  if (typeof x.prazo === 'number' && x.prazo >= (x.a === 'plano' ? 1 : 0) && x.prazo <= 365) o.prazo = Math.floor(x.prazo);  // no plano, só o do contrato
  else if (x.a !== 'plano') o.prazo = REEMB_PRAZO;
  if (fixo) return /^\d{4}-(0[1-9]|1[0-2])$/.test(x.desde || '') ? Object.assign(o, { desde: x.desde }) : o;
  if (diaCerto(x.pedido)) o.pedido = x.pedido;
  if (diaCerto(x.desistiu)) o.desistiu = x.desistiu;
  else if (typeof x.entrada === 'string' && x.entrada && diaCerto(x.ok)) Object.assign(o, { entrada: x.entrada.slice(0, 60), ok: x.ok }, v('voltou') ? { voltou: v('voltou') } : {});
  return o;
}
function limparReembolsos(lancamentos, recorrencias) {
  const entram = new Set(lancamentos.filter(l => l.tipo === 'receita' && !l.pulado).map(l => l.id));
  const um = (l, fixo) => {
    if (!('reembolso' in l)) return l;
    const { reembolso, ...resto } = l, x = l.tipo === 'receita' || l.aporte || l.ajuste ? null : limparReembolso(reembolso, fixo);
    if (x && x.entrada && !entram.has(x.entrada)) for (const k of ['entrada', 'voltou', 'ok']) delete x[k];
    return x || !fixo && reembolso === null && l.recorrencia ? Object.assign(resto, { reembolso: x }) : resto;
  };
  return { lancamentos: lancamentos.map(l => um(l)), recorrencias: recorrencias.map(r => um(r, true)) };
}
export function normalizar(d) {
  d = d || {};
  const lista = v => Array.isArray(v) ? v : [];
  const ajustes = Object.assign({}, AJUSTES_PADRAO, d.ajustes || {});
  Object.assign(ajustes, { hora_folgas: limparFolgas(ajustes.hora_folgas), avisos_vistos: limparVistos(ajustes.avisos_vistos) });
  return {
    schema: 1, rev: d.rev || 0, exemplo: !!d.exemplo,
    bancos: lista(d.bancos).map(b => Object.assign({}, b, {
      contas: Array.isArray(b.contas) && b.contas.length ? b.contas : [{ id: b.id + '-c1', pessoa: '', cartao: false, fechamento: 1, vencimento: 10 }],
    })),
    ...limparReembolsos(lista(d.lancamentos).map(limparCompra), lista(d.recorrencias)),
    categorias: salarioFixo(Array.isArray(d.categorias) ? d.categorias : clone(CATEGORIAS_PADRAO)),
    investimentos: Array.isArray(d.investimentos) ? d.investimentos : [],
    beneficios: lista(d.beneficios),
    metas: lista(d.metas),
    horas: lista(d.horas),
    cofrinhos: lista(d.cofrinhos).map(c => Object.assign({}, c, { mov: lista(c.mov) })),
    financiamentos: lista(d.financiamentos).map(f => Object.assign({}, f, { extras: lista(f.extras) })),
    indices: Object.assign({}, INDICES_PADRAO, d.indices || {}),
    ajustes,
    historico: Array.isArray(d.historico) ? d.historico : [],
    pedidos: lista(d.pedidos),  // Os números das últimas gravações (o pedido do persistir)
    dados: d.dados || {},  // O arquivo dos dados que não abriu ({voltou} ou {nao_abriu}, do servidor)
  };
}
