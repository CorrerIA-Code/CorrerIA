/* A casa inventada da demonstração. */
import { S, normalize } from "../core/state.js";
import { addYm, cashDate, dateInMonth, setMEMO, ymToday } from "../helpers/cash-math.js";
import { addMonths, clone, today, iso, uid } from "../helpers/format.js";
import { recordHistory, totalsList } from "../helpers/investments-math.js";

/* ------------------------------------------------------------------ exemplo */
export function generateSample() {
  const h = today();
  const day = n => iso(new Date(h.getTime() - n * 86400000));
  const future = (m, dd = 15) => { const x = addMonths(h, m); x.setDate(dd); return iso(x); };
  const b = (id, name, color) => ({ id, nome: name, cor: color, obs: '' });
  const banks = [
    b('b-lua', 'Banco Lua', '#B99BFF'), b('b-sol', 'Banco Sol', '#FFA23E'), b('b-coral', 'Banco Coral', '#FF8A65'),
    b('b-norte', 'Corretora Norte', '#B5B9C2'), b('b-azul', 'Banco Azul', '#62B5FF'), b('b-verde', 'Banco Verde', '#4ED3A6'),
  ];
  const inv = (o) => Object.assign({ id: uid(), obs: '', vencimento: null, terceiro: '', titular: 'meu', criado_em: day(200) }, o);
  const investments = [
    inv({ nome: 'Reserva de emergência', banco: 'b-lua', tipo: 'caixinha', valor: 24380.52, data_valor: day(17), indexador: 'cdi_pct', taxa: 100, liquidez: 'diaria' }),
    inv({ nome: 'CDB Sol 2028', banco: 'b-sol', tipo: 'cdb', valor: 15000, data_valor: day(46), indexador: 'cdi_pct', taxa: 112, liquidez: 'vencimento', vencimento: future(17, 13) }),
    inv({ nome: 'LCI Coral', banco: 'b-coral', tipo: 'lci', valor: 20000, data_valor: day(95), indexador: 'cdi_pct', taxa: 94, liquidez: 'vencimento', vencimento: iso(new Date(h.getTime() + 24 * 86400000)) }),
    inv({ nome: 'Tesouro IPCA+ 2035', banco: 'b-norte', tipo: 'tesouro', valor: 18640.1, data_valor: day(30), indexador: 'ipca_mais', taxa: 7.1, liquidez: 'vencimento', vencimento: '2035-05-15' }),
    inv({ nome: 'Tesouro Selic 2029', banco: 'b-norte', tipo: 'tesouro', valor: 8200, data_valor: day(30), indexador: 'selic_mais', taxa: 0.05, liquidez: 'diaria', vencimento: '2029-03-01' }),
    inv({ nome: 'Ações e FIIs', banco: 'b-norte', tipo: 'acoes', valor: 12450, data_valor: day(9), indexador: 'estimado', taxa: 10, liquidez: 'diaria' }),
    inv({ nome: 'Poupança da Carla', banco: 'b-azul', tipo: 'poupanca', valor: 9870.35, data_valor: day(18), indexador: 'poupanca', taxa: 0, liquidez: 'diaria', titular: 'terceiros', terceiro: 'Carla' }),
    inv({ nome: 'CDB do Pedro', banco: 'b-verde', tipo: 'cdb', valor: 5300, data_valor: day(73), indexador: 'cdi_pct', taxa: 105, liquidez: 'vencimento', vencimento: future(26, 2), titular: 'terceiros', terceiro: 'Pedro' }),
    inv({ nome: 'Vaquinha da viagem', banco: 'b-lua', tipo: 'caixinha', valor: 2150, data_valor: day(5), indexador: 'cdi_pct', taxa: 100, liquidez: 'diaria', titular: 'terceiros', terceiro: 'Família' }),
  ];
  sampleAccounts(banks);
  const d = normalize({ exemplo: true, bancos: banks, investimentos: investments });
  Object.assign(d, sampleCash());
  markStatementsPaid(d);
  const t = totalsList(investments, d);
  const historyLog = [];
  for (let k = 9; k >= 1; k--) {
    const factor = Math.pow(1.0108, -k);
    const myOne = Math.max(0, (t.meu - 1400 * k) * factor);
    const trd = Math.max(0, (t.terc - 260 * k) * factor);
    historyLog.push({ d: iso(addMonths(h, -k)), total: +(myOne + trd).toFixed(2), meu: +myOne.toFixed(2), terceiros: +trd.toFixed(2) });
  }
  d.historico = historyLog;
  recordHistory(d);
  return d;
}

/* ------------------------------------------------------------------ caixa: exemplo */
function sampleAccounts(banks) {
  const c = (id, person, card, closing, dueDate) => ({ id, pessoa: person, cartao: card, fechamento: closing, vencimento: dueDate });
  const by = {
    'b-lua': [c('k-lua-ana', 'Ana', true, 3, 10), c('k-lua-beto', 'Beto', true, 28, 5)],
    'b-sol': [c('k-sol-ana', 'Ana', true, 25, 2)],
    'b-coral': [c('k-coral-ana', 'Ana', false, 1, 10)],
    'b-norte': [c('k-norte-ana', 'Ana', false, 1, 10)],
    'b-azul': [c('k-azul-carla', 'Carla', false, 1, 10)],
    'b-verde': [c('k-verde-beto', 'Beto', false, 1, 10)],
  };
  for (const b of banks) b.contas = by[b.id] || [c(b.id + '-c1', '', false, 1, 10)];
}

function sampleCash() {
  let seed = 11;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const between = (a, b) => Math.round((a + rnd() * (b - a)) * 100) / 100;
  const hj = iso(today()), ymCurrent = ymToday();
  const start = addYm(ymCurrent, -6);
  const entry = [], rec = [];
  const L = o => entry.push(Object.assign({ id: uid(), obs: '', conta: '', cartao: false, recorrencia: null, competencia: null, parcela: null, grupo: null }, o));
  const R = o => { rec.push(Object.assign({ obs: '', fim: null, inicio: start, cartao: false }, o)); return o.id; };

  L({ tipo: 'receita', descricao: 'Ajuste de saldo', valor: 6200, data: start + '-01', pago: true, ajuste: true, categoria: '' });
  const recurrings = [
    R({ id: 'r-sal', tipo: 'receita', descricao: 'Salário', valor: 9500, dia: 5, categoria: 'c-salario', conta: 'k-coral-ana',
      descontos: [{ id: 'd-inss', descricao: 'INSS', modo: 'pct', valor: 10, base: '', categoria: 'c-impostos' },
        { id: 'd-ir', descricao: 'Imposto de renda', modo: 'pct', valor: 5, base: '', categoria: 'c-impostos' }] }),
    R({ id: 'r-plano', tipo: 'despesa', descricao: 'Plano de saúde', valor: 650, dia: 5, categoria: 'c-saude', conta: 'k-coral-ana', vinculo: 'r-sal' }),
    R({ id: 'r-alug', tipo: 'despesa', descricao: 'Aluguel', valor: 2300, dia: 10, categoria: 'c-moradia', conta: 'k-coral-ana' }),
    R({ id: 'r-cond', tipo: 'despesa', descricao: 'Condomínio', valor: 680, dia: 10, categoria: 'c-moradia', conta: 'k-coral-ana' }),
    R({ id: 'r-luz', tipo: 'despesa', descricao: 'Conta de luz', valor: 260, dia: 21, categoria: 'c-contas', conta: 'k-coral-ana' }),
    R({ id: 'r-net', tipo: 'despesa', descricao: 'Internet', valor: 119.9, dia: 18, categoria: 'c-contas', conta: 'k-coral-ana' }),
    R({ id: 'r-ingles', tipo: 'despesa', descricao: 'Inglês', valor: 420, dia: 8, categoria: 'c-educacao', conta: 'k-lua-beto', cartao: true }),
    R({ id: 'r-acad', tipo: 'despesa', descricao: 'Academia', valor: 129, dia: 3, categoria: 'c-saude', conta: 'k-lua-ana', cartao: true }),
    R({ id: 'r-stream', tipo: 'despesa', descricao: 'Streaming', valor: 55.9, dia: 15, categoria: 'c-assinaturas', conta: 'k-lua-ana', cartao: true }),
    R({ id: 'r-musica', tipo: 'despesa', descricao: 'Spotify', valor: 23.9, dia: 22, categoria: 'c-assinaturas', conta: 'k-lua-beto', cartao: true }),
    R({ id: 'r-nabu', tipo: 'despesa', descricao: 'Home Assistant Cloud', valor: 34.9, dia: 9, categoria: 'c-assinaturas', conta: 'k-lua-ana', cartao: true }),
    R({ id: 'r-aporte', tipo: 'despesa', descricao: 'Aporte nos investimentos', valor: 800, dia: 6, categoria: 'c-investimentos', conta: 'k-coral-ana', aporte: true }),
    R({ id: 'r-cel', tipo: 'despesa', descricao: 'Celular', valor: 59.99, dia: 14, categoria: 'c-contas', conta: 'k-sol-ana', cartao: true }),
  ];
  // meses passados (e o atual até hoje): ocorrências confirmadas, com variação nos valores que mudam
  for (let ym = start; ym <= ymCurrent; ym = addYm(ym, 1)) {
    for (const id of recurrings) {
      const r = rec.find(x => x.id === id);
      const data = dateInMonth(ym, r.dia);
      if (data > hj) continue;
      let value = r.valor;
      let extra = r.vinculo ? { vinculo: r.vinculo } : {};
      if (id === 'r-sal') {
        value = [9500, 9900, 9500, 9200, 10200, 9500, 9500][(+ym.slice(5)) % 7];
        extra = { descontos: clone(r.descontos) };
      }
      if (id === 'r-luz') value = between(205, 335);
      const o = Object.assign({ tipo: r.tipo, descricao: r.descricao, valor: value, categoria: r.categoria, conta: r.conta, cartao: r.cartao, data, recorrencia: r.id, competencia: ym }, extra);
      o.pago = !r.cartao || o.data < addYm(ymCurrent, 0) + '-01';
      L(o);
    }
    const day = d => dateInMonth(ym, d);
    const expenses = [
      [2, 'Mercado', 'c-mercado', 180, 520, 'k-coral-ana', false], [9, 'Mercado', 'c-mercado', 150, 480, 'k-lua-ana', true],
      [16, 'Mercado', 'c-mercado', 160, 430, 'k-coral-ana', false], [26, 'Hortifruti', 'c-mercado', 60, 140, 'k-lua-beto', true],
      [6, 'iFood', 'c-restaurantes', 45, 120, 'k-lua-ana', true], [13, 'Restaurante', 'c-restaurantes', 90, 220, 'k-lua-beto', true],
      [24, 'Padaria', 'c-restaurantes', 25, 60, 'k-coral-ana', false], [7, 'Combustível', 'c-transporte', 180, 260, 'k-sol-ana', true],
      [20, 'Combustível', 'c-transporte', 170, 250, 'k-sol-ana', true], [11, 'Uber', 'c-transporte', 18, 46, 'k-lua-ana', true],
      [17, 'Cinema', 'c-lazer', 60, 140, 'k-lua-beto', true], [23, 'Pet shop', 'c-pets', 120, 220, 'k-lua-beto', true],
      [19, 'Farmácia', 'c-saude', 35, 160, 'k-lua-ana', true],
    ];
    for (const [d, desc, cat, a, b, account, card] of expenses) {
      const data = day(d);
      if (data > hj) continue;
      const o = { tipo: 'despesa', descricao: desc, valor: between(a, b), categoria: cat, conta: account, cartao: card, data };
      L(o);
    }
  }
  // freelances e reembolsos pontuais
  [[-5, 20, 1800], [-3, 22, 2400], [-1, 19, 1200]].forEach(([k, d, v]) => L({ tipo: 'receita', descricao: 'Freelance', valor: v, categoria: 'c-freelance', conta: 'k-sol-ana', data: dateInMonth(addYm(ymCurrent, k), d), pago: true }));
  L({ tipo: 'receita', descricao: 'Reembolso médico', valor: 340, categoria: 'c-reembolso', conta: 'k-coral-ana', data: dateInMonth(addYm(ymCurrent, -2), 9), pago: true });
  // geladeira em 10x no cartão do Beto: as parcelas futuras aparecem nas próximas faturas
  const g = 'g-geladeira';
  for (let k = 0; k < 10; k++) {
    L({ tipo: 'despesa', descricao: 'Geladeira', valor: 389.9, categoria: 'c-compras', conta: 'k-lua-beto', cartao: true, data: dateInMonth(addYm(ymCurrent, -4 + k), 14), parcela: `${k + 1}/10`, grupo: g, pago: false });
  }
  // seguro do carro: fixo anual
  R({ id: 'r-seguro', tipo: 'despesa', descricao: 'Seguro do carro', valor: 2380, dia: 12, categoria: 'c-transporte', conta: 'k-coral-ana', inicio: addYm(ymCurrent, 3), freq: 'anual' });
  // IPTU atrasado (para mostrar o aviso)
  const behind = iso(new Date(today().getTime() - 3 * 86400000));
  L({ tipo: 'despesa', descricao: 'IPTU', valor: 212.4, categoria: 'c-impostos', conta: 'k-coral-ana', data: behind, pago: false, parcela: '8/10' });
  return { lancamentos: entry, recorrencias: rec };
}

function markStatementsPaid(d) {
  // depois de montar o exemplo: compras no cartão cuja fatura venceu até hoje ficam pagas
  const before = S.d;
  S.d = d;
  setMEMO({ d: null });
  const hj = iso(today());
  for (const l of d.lancamentos) if (l.cartao && !l.ajuste) l.pago = cashDate(l) < hj;
  for (const l of d.lancamentos) if (!l.cartao && !l.ajuste && l.descricao !== 'IPTU' && !l.grupo) l.pago = l.data <= hj;
  S.d = before;
  setMEMO({ d: null });
}
