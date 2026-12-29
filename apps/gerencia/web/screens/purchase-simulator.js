/* À vista ou parcelado, e o financiamento. */
import { campoData, ic } from "../components/date-field.js";
import { maisCab, maisLead, rotuloCampo } from "../components/search.js";
import { FOLHA, abrirFolha, confirmar, fecharFolha, pintarFolha } from "../components/sheet.js";
import { persistir, recusar } from "../core/save.js";
import { S } from "../core/state.js";
import { MESES_LONGOS, compHoje, diaExtenso, memo } from "../helpers/cash-math.js";
import { NF2, brl, brlFora, diasEntre, hoje, iso, pData, pct, plural, uid } from "../helpers/format.js";
import { taxBands, taxRate } from "../helpers/investment-tax.js";
import { porEscopo, rotuloTaxa, taxaAnual, valorHoje } from "../helpers/investments-math.js";
import { classes, emTexto, html, pedacos, renderInto, valorVivo } from "../shared/lit.js";
import { lixeiraPe } from "./benefit-form.js";
import { maisMesesD } from "./benefits.js";
import { btOutro, round2 } from "./entry-form-parts.js";
import { parcelaDe } from "./entry-form.js";
import { fimDoMes } from "./home.js";
import { nomeMesH } from "./salary-hours.js";

// Economia real do plano anual: o desconto menos o que o dinheiro das mensalidades renderia nos seus investimentos.
// O dinheiro sai mês a mês, então vale o investimento seu com liquidez diária que rende mais (líquido de IR);
// sem nenhum com liquidez diária, a média dos seus investimentos; sem investimentos, 100% do CDI.
function rendaReserva() {
  return memo('reserva', () => {
    const meus = porEscopo('meu').filter(i => !['estimado', 'parado'].includes(i.indexador) && taxaAnual(i) > 0);
    const liquida = i => taxaAnual(i) * (1 - taxRate(taxBands(i), 200));
    const liq = meus.filter(i => i.liquidez === 'diaria');
    if (liq.length) {
      const i = liq.reduce((a, b) => liquida(b) > liquida(a) ? b : a);
      return { r: taxaAnual(i), tax: taxBands(i), onde: `em ${i.nome} (${rotuloTaxa(i)})`, curto: i.nome };
    }
    if (meus.length) {
      const V = meus.reduce((s, i) => s + valorHoje(i), 0);
      const r = V > 0 ? meus.reduce((s, i) => s + valorHoje(i) * taxaAnual(i), 0) / V : 0;
      return { r, tax: taxBands({}), onde: `na média dos seus investimentos (${pct(r * 100)}% a.a.)`, curto: 'seus investimentos' };
    }
    return { r: (+S.d.indices.cdi || 0) / 100, tax: taxBands({}), onde: `a 100% do CDI (${pct(+S.d.indices.cdi || 0)}% a.a.)`, curto: '100% do CDI' };
  });
}
export function economiaReal(mensal, anual) {
  const rs = rendaReserva(), rm = Math.pow(1 + rs.r, 1 / 12) - 1;
  let pv = 0; // quanto precisa estar investido hoje para pagar as 12 mensalidades
  for (let k = 0; k < 12; k++) pv += mensal / (1 + (Math.pow(1 + rm, k) - 1) * (1 - taxRate(rs.tax, k * 30.44)));
  return { real: pv - anual, rende: 12 * mensal - pv, desconto: 12 * mensal - anual, rs };
}
export const realDe = x => memo('real:' + x.id + ':' + x.valor + ':' + x.preco_anual, () => economiaReal(x.valor, x.preco_anual));

/* À vista ou parcelado? Quanto precisa estar rendendo hoje para pagar as parcelas (a primeira em 30 dias), contra o preço à vista; e se, à vista, o
   mês fecha no vermelho. O cash_or_installments.py */
export let AV = null;
function comparaCompra(avista, vezes, parcela) {
  const rs = rendaReserva(), rm = Math.pow(1 + rs.r, 1 / 12) - 1;
  let pv = 0;
  for (let k = 1; k <= vezes; k++) pv += parcela / (1 + (Math.pow(1 + rm, k) - 1) * (1 - taxRate(rs.tax, k * 30.44)));
  const dif = pv - avista, f = fimDoMes();
  return { melhor: Math.abs(dif) < Math.max(1, avista * 0.005) ? 'tanto_faz' : dif > 0 ? 'avista' : 'parcelado', dif: round2(Math.abs(dif)), total: round2(parcela * vezes),
    falta: f.ent > 0 && f.res >= 0 ? Math.max(0, round2(avista - f.res)) : 0, rs };
}
export function respostaCompra() {
  const f = AV, n = +f.vezes || 0;
  if (!(f.avista > 0 && f.parcela > 0 && n >= 2 && n <= 120)) return '';
  const r = comparaCompra(f.avista, n, f.parcela);
  return html`<p class="acerto-diz">${r.melhor === 'avista' ? html`<b>À vista.</b> Parcelar custa ${brl(r.dif, 0)} a mais, mesmo com o dinheiro rendendo.`
    : r.melhor === 'parcelado' ? html`<b>Parcelado.</b> Sobram ${brl(r.dif, 0)}, se o dinheiro ficar rendendo até pagar as parcelas.` : html`<b>Dá quase na mesma.</b>`}</p>
    ${r.falta && r.melhor !== 'parcelado' ? html`<div class="aviso-fixo">${ic('info', 'ic-s')}<span>À vista, faltam ${brl(r.falta, 0)} para fechar ${nomeMesH(compHoje())}.</span></div>` : ''}
    <div class="ajuda">Parcelado, o total é ${brl(r.total)}. O rendimento usado é o ${r.rs.curto === '100% do CDI' ? 'do CDI' : `de ${emTexto(r.rs.curto)}`}.</div>`;
}
// da Nova despesa vêm as parcelas (o valor dela é o total parcelado); falta só o preço à vista
export function abrirAVista(total, vezes) {
  AV = { avista: 0, vezes: vezes || '', parcela: total && vezes >= 2 ? parcelaDe(total, vezes) : 0 };
  const din = k => html`<div class="pref"><span>R$</span><input id="av-${k}" data-av="${k}" inputmode="numeric" autocomplete="off" .value=${valorVivo(AV[k] ? NF2.format(AV[k]) : '')} placeholder="0,00"></div>`;
  abrirFolha(() => ({ titulo: 'À vista ou parcelado?', icone: 'percent', corpo: html`<div class="campo"><label for="av-avista">Preço à vista</label>${din('avista')}</div>
    <div class="duo"><div class="campo"><label for="av-vezes">Parcelas</label><div class="pref"><input id="av-vezes" data-av="vezes" inputmode="numeric" autocomplete="off" .value=${valorVivo(AV.vezes)} placeholder="10"><span>vezes</span></div></div>
      <div class="campo"><label for="av-parcela">Cada parcela</label>${din('parcela')}</div></div>
    <div class="campo" id="av-resposta" aria-live="polite" ${renderInto(respostaCompra())}></div>` }), null, true);
}
export const cardAVista = () => html`<section class="card" id="avista">${maisCab('percent', 'À vista ou parcelado?')}${maisLead('Compara os dois preços, com o que o seu dinheiro renderia até pagar as parcelas.')}
  <button class="btn out pe-status" data-a="avista">${ic('percent')}Fazer a conta</button></section>`;

/* O financiamento da casa, do carro ou o empréstimo. Quanto falta, e se vale antecipar contra deixar o dinheiro rendendo. As contas são as do
   financing.py, centavo a centavo: parcelas, resumo, simular */
export const finOn = () => S.d.ajustes.financia === true;
const FIN_TIPOS = [['casa', 'Casa', 'home'], ['carro', 'Carro', 'car'], ['emprestimo', 'Empréstimo', 'hand-coins'], ['outro', 'Outro', 'dots']];
const icFin = f => (FIN_TIPOS.find(t => t[0] === f.tipo) || FIN_TIPOS[3])[2];
const taxaMesFin = f => f.juros_em === 'mes' ? f.juros / 100 : Math.pow(1 + f.juros / 100, 1 / 12) - 1;
const prestacaoFin = (saldo, i, n) => round2(i > 0 ? saldo * i / (1 - Math.pow(1 + i, -n)) : saldo / n);
function parcelasFin(f, extra) {
  const i = taxaMesFin(f), b = f.banco, inicio = pData(f.primeira), vence = k => iso(maisMesesD(inicio, k)), sac = f.sac;
  let k = 0, saldo = f.valor, n = f.vezes;
  if (b) { saldo = b.valor; n = b.faltam; while (k < 600 && vence(k) <= b.data) k++; }
  const antes = k, fila = [...f.extras, ...(extra ? [extra] : [])].filter(e => !b || e.data > b.data).sort((x, y) => x.data < y.data ? -1 : x.data > y.data ? 1 : 0), out = [];
  let fixo = sac ? saldo / n : prestacaoFin(saldo, i, n);
  while (saldo > 0 && n > 0) {
    const dia = vence(k++);
    while (fila.length && fila[0].data < dia) {
      const e = fila.shift();
      saldo = Math.max(0, round2(saldo - e.valor));
      if (saldo && e.corta === 'valor') fixo = sac ? saldo / n : prestacaoFin(saldo, i, n);
      else if (saldo) n = Math.min(n, Math.max(1, Math.ceil((sac || i <= 0 ? saldo / fixo : -Math.log(Math.max(1e-12, 1 - saldo * i / fixo)) / Math.log(1 + i)) - 1e-3)));
    }
    if (saldo <= 0) break;
    const juros = round2(saldo * i);
    let v = sac ? round2(fixo) + juros : fixo;
    if (n === 1 || v >= saldo + juros) v = saldo + juros;
    v = round2(v);
    out.push({ data: dia, valor: v, juros, saldo });
    saldo = round2(saldo + juros - v);
    n--;
  }
  return { antes, ps: out };
}
function resumoFin(f, extra) {
  const h = iso(hoje()), { antes, ps } = parcelasFin(f, extra), resta = ps.filter(p => p.data >= h), soma = k => round2(resta.reduce((s, p) => s + p[k], 0));
  return { falta: resta.length ? resta[0].saldo : 0, faltam: resta.length, pagas: antes + ps.length - resta.length, soma: soma('valor'), juros: soma('juros'),
    proxima: resta[0] || null, fim: resta.length ? resta[resta.length - 1].data : '', resta };
}
function simularFin(f, valor, corta) {
  const sem = resumoFin(f), h = hoje(), rs = rendaReserva();
  valor = Math.min(round2(valor), sem.falta);
  if (!(valor > 0)) return null;
  const com = resumoFin(f, { id: '', data: iso(h), valor, corta });
  let poupa = 0, pv = 0;
  sem.resta.forEach((p, k) => {
    const dif = p.valor - (com.resta[k] ? com.resta[k].valor : 0), dias = diasEntre(h, pData(p.data));
    poupa += dif;
    pv += dif / (1 + (Math.pow(1 + rs.r, dias / 365) - 1) * (1 - taxRate(rs.tax, dias)));
  });
  const economia = Math.max(0, round2(poupa - valor)), renderia = pv > 0 ? Math.max(0, round2(valor * poupa / pv - valor)) : 0, dif = economia - renderia;
  return { valor, menos: sem.faltam - com.faltam, economia, renderia, quita: !com.faltam, rs,
    melhor: Math.abs(dif) < Math.max(1, Math.max(economia, renderia) * 0.03) ? 'tanto_faz' : dif > 0 ? 'antecipar' : 'investir', de: sem.proxima.valor, para: com.proxima ? com.proxima.valor : 0 };
}
export const faltaFin = () => finOn() ? memo('faltaFin', () => round2(S.d.financiamentos.reduce((s, f) => s + resumoFin(f).falta, 0))) : 0;
const barraFin = r => html`<span class="ben-barra" aria-hidden="true"><i style="width:${Math.round(r.pagas / Math.max(1, r.pagas + r.faltam) * 100)}%"></i></span>`;
const deQuantas = r => r.faltam ? `${r.faltam === 1 ? 'Falta' : 'Faltam'} ${r.faltam} de ${plural(r.pagas + r.faltam, 'parcela', 'parcelas')}` : 'Tudo pago';
export function cardFin() {
  const fs = S.d.financiamentos;
  return html`<section class="card" id="financiamentos">${maisCab('hand-coins', 'Financiamentos', fs.length > 1 ? brl(faltaFin(), 0) : '')}${maisLead('Quanto falta para quitar hoje. Toque para ver se vale antecipar.')}
    ${pedacos(fs.map(f => { const r = resumoFin(f); return html`<button class="banco-row cofre-row" data-a="fin" data-id="${f.id}"><span class="ini" style="--c:var(--accent)">${ic(icFin(f), 'ic-s')}</span>
      <div class="op-t"><b>${f.nome}</b><span>${deQuantas(r)}</span>${barraFin(r)}</div><span class="op-n">${brl(r.falta, 0)}</span></button>`; }))
      || html`<button class="btn nova larga pe-banco" data-a="fin-novo">${ic('plus')}Novo financiamento</button>`}</section>`;
}
const FIN_VALORES = [1000, 5000, 10000];
export let FIN = null, FFIN = null;
const acharFin = () => S.d.financiamentos.find(x => x.id === (FIN && FIN.id));
const mesAnoFin = s => `${MESES_LONGOS[+s.slice(5, 7) - 1]} de ${s.slice(0, 4)}`;
const dinFin = (k, id = k) => html`<div class="pref" ${classes({ erro: FFIN.erros[k] })}><span>R$</span><input id="fin-${id}" data-fin="${k}" inputmode="numeric" autocomplete="off" .value=${valorVivo(FFIN[k] ? NF2.format(FFIN[k]) : '')} placeholder="0,00"></div>${erroFin(k)}`;
const erroFin = k => FFIN.erros[k] ? html`<div class="msg-erro">${FFIN.erros[k]}</div>` : '';
const segFin = (acao, rotulo, ops, vale) => html`<div class="seg mini" data-sc-grade role="radiogroup" aria-label="${rotulo}">${ops.map(([v, t, i]) =>
  html`<button type="button" class="${v === vale ? 'on' : ''}" role="radio" aria-checked="${v === vale}" data-a="${acao}" data-v="${v}">${ic(i, 'ic-s')}${t}</button>`)}</div>`;
const CORTA_FIN = [['parcelas', 'Cortar parcelas', 'calendar'], ['valor', 'Baixar a parcela', 'trendDown']];
export function respostaFin() {
  const f = acharFin(), r = f && simularFin(f, FIN.valor, FIN.corta);
  if (!r) return '';
  const c = r.rs.curto, onde = c === '100% do CDI' ? 'a 100% do CDI' : c === 'seus investimentos' ? 'como os seus investimentos' : `em ${emTexto(c)}`;
  return html`<p class="acerto-diz">${r.quita ? html`Quitar hoje custa ${brl(r.valor)} e economiza <b>${brl(r.economia, 0)}</b> de juros.`
    : FIN.corta === 'valor' ? html`A parcela cai de ${brl(r.de)} para <b>${brl(r.para)}</b>, e você economiza <b>${brl(r.economia, 0)}</b> de juros.`
      : html`Corta <b>${plural(r.menos, 'parcela', 'parcelas')}</b> e economiza <b>${brl(r.economia, 0)}</b> de juros.`}</p>
    <p class="acerto-diz">${r.melhor === 'antecipar' ? html`<b>Antecipar vale mais.</b>` : r.melhor === 'investir' ? html`<b>Investir vale mais.</b>` : html`<b>Dá quase na mesma.</b>`} Investido ${onde}, esse dinheiro renderia ${brl(r.renderia, 0)}, já sem o imposto.</p>`;
}
function abrirFin(id) {
  FIN = { id, corta: 'parcelas', outro: false, valor: 0 };
  const ini = acharFin();
  if (!ini) return;
  const cabe = FIN_VALORES.filter(v => v < resumoFin(ini).falta);
  FIN.valor = cabe.includes(5000) ? 5000 : cabe[cabe.length - 1] || resumoFin(ini).falta;
  abrirFolha(() => {
    const f = acharFin();
    if (!f) return { titulo: 'Financiamento', icone: 'hand-coins', corpo: html`<p class="conf-txt">Esse financiamento foi apagado em outro aparelho.</p>`, pe: '' };
    const r = resumoFin(f), vs = FIN_VALORES.filter(v => v < r.falta), quita = !FIN.outro && !vs.includes(FIN.valor);
    const bt = (v, t, on, i) => html`<button type="button" class="${on ? 'on' : ''}" role="radio" aria-checked="${on}" data-a="fin-valor" data-v="${v}">${ic(i, 'ic-s')}${t}</button>`;
    const extras = f.extras.slice().sort((x, y) => y.data.localeCompare(x.data)).map(e => html`<button class="banco-row" data-a="fin-extra" data-id="${e.id}"><span class="ini" style="--c:#8BD45F">${ic('check', 'ic-s')}</span>
      <div class="op-t"><b>${diaExtenso(e.data)}</b><span>${e.corta === 'valor' ? 'Baixou a parcela' : 'Cortou parcelas'}</span></div><span class="op-n">${brl(e.valor)}</span></button>`);
    return {
      titulo: f.nome, icone: icFin(f),
      corpo: html`<p class="acerto-diz cofre-tem"><b>${r.faltam ? brl(r.falta) : 'Tudo pago'}</b></p>
        ${r.faltam ? html`<p class="acerto-diz">É o que falta para quitar hoje. ${deQuantas(r)}.</p>${barraFin(r)}
        <div class="stat-duo fin-duo"><div><span>Próxima parcela</span><b>${brl(r.proxima.valor)}</b><small class="neutro">${diaExtenso(r.proxima.data)}</small></div>
          <div><span>Juros até o fim</span><b>${brl(r.juros, 0)}</b><small class="neutro">acaba em ${mesAnoFin(r.fim)}</small></div></div>
        <div class="campo">${rotuloCampo('percent', 'Antecipar quanto?')}<div class="seg mini" data-sc-grade role="radiogroup" aria-label="Antecipar quanto?">${vs.map(v => bt(v, brlFora(v, 0), !FIN.outro && FIN.valor === v, 'wallet'))}${bt('quitar', 'Quitar', quita, 'check')}${
          btOutro(FIN.outro, { role: 'radio', 'aria-checked': FIN.outro, 'data-a': 'fin-outro' })}</div>
          ${FIN.outro ? html`<div class="outro-n"><div class="pref"><span>R$</span><input id="fin-quanto" data-fin-quanto inputmode="numeric" autocomplete="off" aria-label="Antecipar quanto?" .value=${valorVivo(FIN.valor ? NF2.format(FIN.valor) : '')} placeholder="0,00"></div></div>` : ''}</div>
        ${quita ? '' : html`<div class="campo">${rotuloCampo('sliders', 'Para')}${segFin('fin-corta', 'Para', CORTA_FIN, FIN.corta)}</div>`}
        <div class="campo" id="fin-resposta" aria-live="polite" ${renderInto(respostaFin())}></div>
        <div class="ajuda">O número oficial é o do banco: seguros, taxas e correção ficam fora desta conta.${f.banco ? ` Acertado pelo banco em ${diaExtenso(f.banco.data)}.` : ''}</div>
        <div class="cofre-btns"><button class="btn out" data-a="fin-antecipei">${ic('check')}Já antecipei</button><button class="btn out" data-a="fin-banco">${ic('bank')}Acertar pelo banco</button></div>` : ''}
        ${extras.length ? html`<div class="cofre-movs">${extras}</div>` : ''}`,
      pe: html`${lixeiraPe('fin-apagar')}<button class="btn pri" data-a="fin-editar">${ic('edit')}Editar</button>`,
    };
  });
}
// o contrato: Novo e Editar financiamento
export function abrirFormFin(id) {
  const f = id && S.d.financiamentos.find(x => x.id === id);
  FFIN = f ? { id, nome: f.nome, tipo: f.tipo, valor: f.valor, juros: String(f.juros).replace('.', ','), juros_em: f.juros_em, vezes: String(f.vezes), primeira: f.primeira, sac: f.sac, erros: {} }
    : { id: '', nome: '', tipo: 'casa', valor: 0, juros: '', juros_em: 'ano', vezes: '', primeira: '', sac: true, erros: {} };
  abrirFolha(() => {
    const f = FFIN;
    return {
      titulo: f.id ? 'Editar financiamento' : 'Novo financiamento', icone: 'hand-coins',
      corpo: html`<div class="campo"><label for="fin-nome">Nome</label><input id="fin-nome" class="inp" ${classes({ erro: f.erros.nome })} data-fin="nome" maxlength="60" .value=${valorVivo(f.nome)} placeholder="Ex.: Casa" autocomplete="off">${erroFin('nome')}</div>
        <div class="campo">${rotuloCampo('tag', 'O que é')}${segFin('fin-tipo', 'O que é', FIN_TIPOS, f.tipo)}</div>
        <div class="campo"><label for="fin-valor">Valor financiado</label>${dinFin('valor')}</div>
        <div class="campo"><label for="fin-juros">Juros</label><div class="duo"><div><div class="pref" ${classes({ erro: f.erros.juros })}><input id="fin-juros" data-fin="juros" inputmode="decimal" autocomplete="off" .value=${valorVivo(f.juros)} placeholder="0"><span>%</span></div></div>
          <div>${segFin('fin-juros-em', 'Juros', [['mes', 'Ao mês', 'calendar'], ['ano', 'Ao ano', 'calendar-days']], f.juros_em)}</div></div>${erroFin('juros')}<div class="ajuda">No contrato, é a taxa efetiva.</div></div>
        <div class="campo"><label for="fin-vezes">Parcelas</label><div class="pref" ${classes({ erro: f.erros.vezes })}><input id="fin-vezes" data-fin="vezes" inputmode="numeric" maxlength="3" autocomplete="off" .value=${valorVivo(f.vezes)} placeholder="Ex.: 360"><span>vezes</span></div>${erroFin('vezes')}</div>
        <div class="campo">${rotuloCampo('trendDown', 'O valor delas')}${segFin('fin-sac', 'O valor delas', [['iguais', 'Todas iguais', 'minus'], ['menos', 'Vão diminuindo', 'trendDown']], f.sac ? 'menos' : 'iguais')}
          <div class="ajuda">${f.sac ? 'É a tabela SAC, comum na casa.' : 'É a tabela Price, comum no carro e no empréstimo.'}</div></div>
        ${campoData('fin-primeira', 'Primeira parcela', f.primeira, { 'data-fin': 'primeira' }, { tipo: 'livre' })}${erroFin('primeira')}`,
      pe: html`<button class="btn pri" data-a="fin-ok">${ic('check')}${f.id ? 'Salvar' : 'Adicionar'}</button>`,
    };
  }, null, !!FOLHA);
}
function salvarFormFin() {
  const f = FFIN, e = f.erros = {}, juros = +String(f.juros).replace(',', '.'), vezes = +f.vezes;
  if (!f.nome.trim()) e.nome = 'Diga um nome.';
  if (!(f.valor > 0)) e.valor = 'Diga o valor financiado.';
  if (!String(f.juros).trim() || !(juros >= 0 && juros <= 100)) e.juros = 'Diga a taxa, de 0 a 100%.';
  if (!(vezes >= 1 && vezes <= 600)) e.vezes = 'De 1 a 600 parcelas.';
  if (!f.primeira) e.primeira = 'Diga quando venceu ou vence a primeira.';
  if (Object.keys(e).length) { pintarFolha(); return; }
  const v = { nome: f.nome.trim(), tipo: f.tipo, valor: f.valor, juros, juros_em: f.juros_em, vezes, primeira: f.primeira, sac: f.sac }, novo = f.id || 'fi-' + uid();
  persistir(d => {
    if (!f.id) { d.financiamentos.push(Object.assign({ id: novo, extras: [] }, v)); return; }
    const x = d.financiamentos.find(y => y.id === f.id);
    if (!x) recusar('Esse financiamento foi apagado em outro aparelho.');
    Object.assign(x, v);
  }, f.id ? 'Salvo' : 'Financiamento adicionado', true).then(ok => { if (!ok) return; if (f.id) fecharFolha(false, true); else abrirFin(novo); });
}
// Já antecipei (id: a que já está lá) e Acertar pelo banco: o valor e o dia
function abrirExtraFin(id) {
  const f = acharFin(), e = id && f && f.extras.find(x => x.id === id);
  if (!f || id && !e) return;
  FFIN = { id: id || '', valor: e ? e.valor : FIN.valor, corta: e ? e.corta : FIN.corta, data: e ? e.data : iso(hoje()), erros: {} };
  abrirFolha(() => ({
    titulo: 'Já antecipei', icone: 'check',
    corpo: html`<div class="campo"><label for="fin-pago">Quanto</label>${dinFin('valor', 'pago')}</div>
      <div class="campo">${rotuloCampo('sliders', 'O que mudou')}${segFin('fin-extra-corta', 'O que mudou', [['parcelas', 'Cortou parcelas', 'calendar'], ['valor', 'Baixou a parcela', 'trendDown']], FFIN.corta)}</div>
      ${campoData('fin-data', 'Data', FFIN.data, { 'data-fin': 'data' }, { tipo: 'passado', max: iso(hoje()) })}`,
    pe: html`${FFIN.id ? lixeiraPe('fin-extra-apagar') : ''}<button class="btn pri" data-a="fin-extra-ok">${ic('check')}Salvar</button>`,
  }), null, true);
}
function abrirBancoFin() {
  const f = acharFin(), r = f && resumoFin(f);
  if (!f) return;
  FFIN = { valor: 0, faltam: String(r.faltam), data: iso(hoje()), tinha: !!f.banco, erros: {} };
  abrirFolha(() => ({
    titulo: 'Acertar pelo banco', icone: 'bank',
    corpo: html`<p class="painel-lead">Copie do aplicativo do banco. A conta segue daí para a frente.</p>
      <div class="campo"><label for="fin-saldo">Quanto falta para quitar</label>${dinFin('valor', 'saldo')}</div>
      <div class="campo"><label for="fin-faltam">Parcelas que faltam</label><input id="fin-faltam" class="inp" ${classes({ erro: FFIN.erros.faltam })} data-fin="faltam" inputmode="numeric" maxlength="3" autocomplete="off" .value=${valorVivo(FFIN.faltam)}>${erroFin('faltam')}</div>
      ${campoData('fin-data', 'Data', FFIN.data, { 'data-fin': 'data' }, { tipo: 'passado', max: iso(hoje()) })}`,
    pe: html`${FFIN.tinha ? lixeiraPe('fin-banco-tirar') : ''}<button class="btn pri" data-a="fin-banco-ok">${ic('check')}Salvar</button>`,
  }), null, true);
}
function mudarFin(muda, ok) {
  const id = FIN.id;
  return persistir(d => {
    const x = d.financiamentos.find(y => y.id === id);
    if (!x) recusar('Esse financiamento foi apagado em outro aparelho.');
    muda(x);
  }, ok, true).then(foi => { if (foi) fecharFolha(false, true); });
}
function salvarExtraFin() {
  const f = FFIN, fin = acharFin(), sem = fin && Object.assign({}, fin, { extras: fin.extras.filter(e => e.id !== f.id) });
  // o que faltava no dia dela, sem ela
  const falta = sem ? (parcelasFin(sem).ps.find(p => p.data > f.data) || { saldo: 0 }).saldo : 0;
  f.erros = !(f.valor > 0) ? { valor: 'Diga o valor.' } : f.valor > falta ? { valor: `É mais do que falta: ${brl(falta)}.` } : {};
  if (f.erros.valor) { pintarFolha(); return; }
  mudarFin(x => {
    const v = { data: f.data, valor: f.valor, corta: f.corta }, e = f.id && x.extras.find(y => y.id === f.id);
    if (e) Object.assign(e, v); else x.extras.push(Object.assign({ id: 'fx-' + uid() }, v));
  }, f.id ? 'Salvo' : 'Antecipação anotada');
}
function salvarBancoFin() {
  const f = FFIN, n = +f.faltam;
  f.erros = {};
  if (!(f.valor > 0)) f.erros.valor = 'Diga quanto falta.';
  if (!(n >= 1 && n <= 600)) f.erros.faltam = 'De 1 a 600 parcelas.';
  if (Object.keys(f.erros).length) { pintarFolha(); return; }
  mudarFin(x => { x.banco = { valor: f.valor, faltam: n, data: f.data }; }, 'Acertado pelo banco');
}
export function acaoFin(a, id, v) {
  switch (a) {
    case 'fin': abrirFin(id); break;
    case 'fin-novo': abrirFormFin(); break;
    case 'fin-editar': abrirFormFin(FIN.id); break;
    case 'fin-ok': salvarFormFin(); break;
    // a tabela segue o que é: a casa costuma ser a que diminui; o carro e o empréstimo, a de parcelas iguais
    case 'fin-tipo': if (!FFIN.id && !FFIN.sacMexido) FFIN.sac = v === 'casa'; FFIN.tipo = v; pintarFolha(); break;
    case 'fin-juros-em': FFIN.juros_em = v; pintarFolha(); break;
    case 'fin-sac': FFIN.sac = v === 'menos'; FFIN.sacMexido = true; pintarFolha(); break;
    case 'fin-valor': Object.assign(FIN, { outro: false, valor: v === 'quitar' ? resumoFin(acharFin()).falta : +v }); pintarFolha(); break;
    case 'fin-outro': Object.assign(FIN, { outro: true, valor: 0 }); pintarFolha(); break;
    case 'fin-corta': FIN.corta = v; pintarFolha(); break;
    case 'fin-antecipei': abrirExtraFin(); break;
    case 'fin-extra': abrirExtraFin(id); break;
    case 'fin-extra-corta': FFIN.corta = v; pintarFolha(); break;
    case 'fin-extra-ok': salvarExtraFin(); break;
    case 'fin-extra-apagar': { const e = FFIN.id; mudarFin(x => { x.extras = x.extras.filter(y => y.id !== e); }, 'Antecipação apagada'); break; }
    case 'fin-banco': abrirBancoFin(); break;
    case 'fin-banco-ok': salvarBancoFin(); break;
    case 'fin-banco-tirar': mudarFin(x => { delete x.banco; }, 'A conta voltou a ser a do contrato'); break;
    case 'fin-apagar': { const f = acharFin(); if (f) confirmar({ titulo: 'Apagar financiamento?', texto: `Sai ${emTexto(f.nome)}, com as antecipações.`, botao: 'Apagar', perigo: true,
      acao: () => persistir(d => { d.financiamentos = d.financiamentos.filter(x => x.id !== f.id); }, 'Financiamento apagado', true) }); break; }
  }
}
