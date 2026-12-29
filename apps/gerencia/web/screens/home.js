/* A tela Início. */
import { nadaAchado, quandoVoltar } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { cabecalho, placar, quandoVence } from "../components/header.js";
import { pintarLado, pintarNav } from "../components/nav.js";
import { dobraTxt, maisLead, rotIc, temTudo } from "../components/search.js";
import { FOLHA, abrirFolha, fecharFolha } from "../components/sheet.js";
import { render } from "../core/render.js";
import { api, persistir } from "../core/save.js";
import { S } from "../core/state.js";
import { MESES_LONGOS, addYm, aporteMensal, cadaTxt, compHoje, compOn, compYm, contaDe, dataCaixa, dataFixo, diaExtenso, diaMes, ehEntrada, faixaComp, fechaCfg, fimComp, lancamentosEntre, mesesFixo, nomeConta, resumoMes, saldoCaixa, saldoPrevisto, temCaixa, valorSaida } from "../helpers/cash-math.js";
import { brl, diasEntre, fData, fDataC, hoje, iso, numf, pData, pct, plural, sobrou } from "../helpers/format.js";
import { bancoDe, dono, porEscopo, projetar, rotuloTaxa, taxaAnual, tipoDe, totais, valorHoje } from "../helpers/investments-math.js";
import { cartoesGraf, ordemGraficos } from "../shared/card-order.js";
import { administra } from "../shared/home-assistant.js";
import { attrs, emTexto, html, juntar, keyed, pedacos, valorVivo } from "../shared/lit.js";
import { bankNoticeAlerts } from "./bank-notices.js";
import { avisosEmail } from "./bill-emails.js";
import { limitesDoMes } from "./cash-categories.js";
import { caixaDoMes } from "./cash-flow.js";
import { energyTariffAlerts } from "./energy.js";
import { achaLanc, linhaLanc } from "./cash.js";
import { AGORA_IDS, AGORA_VISTOS, botaoOrdem, brlG, graficosAMostrar, setAGORA_VISTOS } from "./charts.js";
import { round2 } from "./entry-form-parts.js";
import { avisosBeneficios } from "./goals.js";
import { avisoSemBens, bensOn } from "./house-goods.js";
import { varAno } from "./investment-form.js";
import { cardInv } from "./investments.js";
import { faltaFin } from "./purchase-simulator.js";
import { avisosReembolso } from "./refunds.js";
import { avisosHoras, cardHoras } from "./salary-hours.js";
import { cardDicas } from "./saving-tips.js";

/* ------------------------------------------------------------------ Início */
export function telaInicio() {
  const d = S.d;
  if (!d.investimentos.length && !temCaixa()) return telaBoasVindas();
  const h = hoje();
  const t = totais();
  const olho = html`<button class="icbtn" data-a="olho" aria-label="${S.oculto ? 'Mostrar' : 'Esconder'} valores">${ic(S.oculto ? 'eyeOff' : 'eye')}</button>`;
  let page = juntar(cabecalho('Agora', olho), cardDadosAviso());
  page = juntar(page, d.exemplo ? avisoExemplo() : '');
  // O alto fixo, como no InventarIA (o hero e o hero-side): o placar e, ao lado dele no computador, o Procurar com o Abrir tudo e o Fechar tudo à
  // direita (saiu a linha fina solta do alto, a .agora-dobrar) e o Resumo embaixo dele; depois, os cartões na Ordem dos cartões (o cartoesAgora) e,
  // no fim, o botão dela. Com algo escrito no Procurar, os achados no lugar do Resumo e dos cartões.
  const q = dobraTxt(S.ui.agoraBusca);
  if (!d.investimentos.length) {
    const r = resumoMes(compHoje());
    page = juntar(page, html`<div class="ini-g so-caixa">${placar({ cab: 'Saldo em caixa', data: fData(h), valor: numf(saldoCaixa(), 0), rotulo: `Saldo em caixa de ${brl(saldoCaixa(), 0)}`,
      cols: [['Entrou', brl(r.entrou, 0), 'ent'], ['Saiu', brl(r.saiu, 0), 'sai'], [...sobrou(r.sobra), true]] })}<div class="ini-lado">${buscaAgora()}</div></div>`);
    if (q) return juntar(page, achadosAgora(q));
    // sem investimentos, o placar é o caixa: sem o Caixa do mês
    return juntar(page, cartoesAgora({ horas: cardHoras() || null, fim: cardFimDoMes(), caixa: null, dicas: dicasAgora(), avisos: cardAvisos(avisosAgora(h)) }));
  }

  // o patrimônio é só o seu: investimentos seus e, com o InventarIA, os bens da casa (o dinheiro de terceiros fica de fora)
  const B = bensOn() ? S.bens : null;
  // bens: os do InventarIA e os seus cadastrados aqui (tipo Bens, um carro…); perdem valor e não contam como investido
  const meus = porEscopo('meu'), meusInv = meus.filter(i => i.tipo !== 'bens'), tm = totais(meusInv);
  const bensT = (B ? B.hoje : 0) + meus.filter(i => i.tipo === 'bens').reduce((a, i) => a + valorHoje(i), 0), deve = faltaFin(), pat = tm.total + bensT - deve;
  const topo = placar({
    cab: 'Patrimônio', data: fData(h), valor: numf(pat, 0), rotulo: `Patrimônio de ${brl(pat, 0)}`, aviso: avisoSemBens(),
    cols: deve ? [  // O que falta dos financiamentos
      ['Investido', brl(tm.total, 0), 'meu'],
      ...(bensT > 0 ? [['Bens', brl(bensT, 0)]] : []),
      ['Falta pagar', brl(deve, 0), 'sai'],
      ...(bensT > 0 ? [] : [['Por mês', (S.oculto ? '' : '+') + brl(tm.mes, 0), true]]),
    ] : bensT > 0 ? [
      ['Investido', brl(tm.total, 0), 'meu'],
      ['Bens', brl(bensT, 0)],
      ['Por mês', (S.oculto ? '' : '+') + brl(tm.mes, 0), true],
    ] : [
      ['Investimentos', String(meusInv.length)],
      ['Bancos', String(new Set(meusInv.map(i => i.banco).filter(Boolean)).size)],
      ['Por mês', (S.oculto ? '' : '+') + brl(tm.mes, 0), true],
    ],
  });
  const top = beside => html`<div class="ini-g">${topo}<div class="ini-lado">${buscaAgora()}${beside}</div></div>`;  // um template só: o campo da busca é o mesmo ao escrever
  if (q) return juntar(page, top(''), achadosAgora(q));

  // destaques
  const rows = [];
  // Só o rendimento do que é seu (o de terceiros fica no Invest, filtro Terceiros); sem nada seu, sem a linha
  if (tm.total > 0) rows.push(html`<button class="hl-row" data-a="inv-modo" data-v="evolucao"><div><div class="hl-k">${ic('trend', 'ic-s')}Rende por mês</div>
    <div class="hl-v">Média de ${pct(tm.rMed * 100)}% a.a.</div></div><div class="hl-n">${brl(tm.mes, 0)}<small>antes do IR</small></div></button>`);
  const fixos = d.investimentos.filter(i => i.indexador !== 'estimado' && i.indexador !== 'parado');
  if (fixos.length) {
    const melhor = fixos.reduce((a, b) => taxaAnual(b) > taxaAnual(a) ? b : a);
    rows.push(html`<button class="hl-row" data-a="inv" data-id="${melhor.id}"><div><div class="hl-k">${ic('percent', 'ic-s')}Melhor rendimento</div>
      <div class="hl-v">${melhor.nome}</div></div><div class="hl-n">${pct(taxaAnual(melhor) * 100)}%<small>${rotuloTaxa(melhor)}</small></div></button>`);
  }
  const comVenc = vencendo(h);
  if (comVenc.length) {
    const { i, dt } = comVenc[0];
    const dias = diasEntre(h, dt);
    rows.push(html`<button class="hl-row" data-a="inv" data-id="${i.id}"><div><div class="hl-k">${ic('calendar', 'ic-s')}Vence primeiro</div>
      <div class="hl-v">${i.nome}</div></div><div class="hl-n${dias <= 30 ? ' alerta' : ''}">${dias <= 90 ? quandoVence(dias) : fData(dt)}<small>${brl(valorHoje(i), 0)}</small></div></button>`);
  }
  if (B) rows.push(html`<button class="hl-row" data-a="bens"><div><div class="hl-k">${ic('sofa', 'ic-s')}Bens da casa</div>
      <div class="hl-v">${plural(B.n, 'item', 'itens')} no InventarIA</div></div><div class="hl-n">${brl(B.hoje, 0)}<small>${varAno(B.perde_ano)}</small></div></button>`);
  const pb = {};
  for (const i of d.investimentos) pb[i.banco || ''] = (pb[i.banco || ''] || 0) + valorHoje(i);
  const [bId, bVal] = Object.entries(pb).sort((a, b) => b[1] - a[1])[0] || [];
  if (bVal) {
    rows.push(html`<button class="hl-row" data-a="graf-comp" data-v="banco"><div><div class="hl-k">${ic('bank', 'ic-s')}Maior banco</div>
      <div class="hl-v">${bancoDe(bId)?.nome || 'Sem banco'}</div></div><div class="hl-n">${pct(Math.round(bVal / t.total * 100))}%<small>${brl(bVal, 0)}</small></div></button>`);
  }
  const alvo = meus.length ? meus : d.investimentos;
  const apM = aporteMensal();
  const pr = projetar(alvo, 1, apM, false).pts;
  const ganho = pr[12].valor - pr[0].valor;
  rows.push(html`<button class="hl-row" data-a="inv-modo" data-v="evolucao"><div><div class="hl-k">${ic('chart', 'ic-s')}${meus.length ? 'Seu dinheiro em 1 ano' : 'Em 1 ano'}</div>
    <div class="hl-v">${apM ? `Com aporte de ${brl(apM, 0)} por mês` : 'Sem novos aportes'}</div></div><div class="hl-n">${brl(pr[12].valor, 0)}<small>+${brl(ganho, 0)}</small></div></button>`);
  // O cartão Resumo, que fecha pelo título como os outros (o aplicarDobras, pelo id)
  const resumo = html`<section class="card flush hl-card" id="ini-resumo"><div class="rot">${rotIc('table')}<span class="rot-t">Resumo</span></div><div class="hl">${rows}</div></section>`;
  page = juntar(page, top(resumo));

  // o dinheiro de terceiros fica no Invest (filtro Terceiros), fora do Início

  // as Horas, o Fim do mês, o Caixa do mês e as Dicas, os Avisos por último (a ordem de sempre)
  return juntar(page, cartoesAgora({ horas: cardHoras() || null, fim: temCaixa() ? cardFimDoMes() : null, caixa: temCaixa() ? cardCaixaInicio() : null,
    dicas: dicasAgora(), avisos: cardAvisos(avisosAgora(h)) }));
}
// os investimentos que ainda vão vencer, o mais perto primeiro
const vencendo = h => S.d.investimentos.map(i => ({ i, dt: pData(i.vencimento) })).filter(x => x.dt && x.dt >= h).sort((a, b) => a.dt - b.dt);
const cardAvisos = av => av.length ? html`<div class="card flush avisos"><div class="rot">${rotIc('alert', 'aviso')}<span class="rot-t">Avisos</span></div>${av.map(x => x.html)}</div>` : '';
/* Os Avisos e o número em vermelho do Agora (no menu do lado e na barra de baixo) saem desta lista, e um nunca discorda do outro. Cada aviso é {n,
   html}: n é quanto ele soma no número, 0 no que só avisa (a conta dos próximos dias, a fatura que a IA está lendo). */
function avisosAgora(h = hoje()) {
  if (!S.d || (!S.d.investimentos.length && !temCaixa())) return [];
  return [...avisosEmail(), ...bankNoticeAlerts(), ...avisosGratis(h), ...avisosReembolso(), ...avisosCaixa(h), ...avisosHoras(), ...energyTariffAlerts(), ...avisosInv(h), ...avisosBeneficios(h), ...avisosLimite()];
}
/* O teste grátis que acaba. Ele é um fixo que ainda não cobrou nada: a primeira vez é o dia em que acaba, e o fixo guarda o gratis {link}. De 3 dias
   antes até uma semana depois, o Agora pergunta. O free_trials.py */
export const acabaGratis = r => dataFixo(r, r.inicio);
const gratisAbertos = (h = hoje()) => S.d.recorrencias.filter(r => r.gratis && r.tipo !== 'receita' && !r.fim && pData(acabaGratis(r)))
  .map(r => ({ r, dia: acabaGratis(r), dias: diasEntre(h, pData(acabaGratis(r))) })).filter(x => x.dias <= 3 && x.dias >= -7)
  .sort((a, b) => a.dia.localeCompare(b.dia) || a.r.descricao.localeCompare(b.r.descricao));
const quandoGratis = n => n < 0 ? 'acabou' : n === 0 ? 'acaba hoje' : n === 1 ? 'acaba amanhã' : `acaba em ${n} dias`;
const avisosGratis = h => gratisAbertos(h).map(({ r, dias }) => aviso(1, { 'data-a': 'gratis', 'data-id': r.id }, dias < 1 ? 'alerta' : 'terc', 'hourglass',
  `O teste grátis ${quandoGratis(dias)}`, r.descricao, html`<div class="op-n${dias < 1 ? ' alerta' : ''}">${brl(r.valor)}</div>`));
export function abrirGratis(id) {
  abrirFolha(() => {
    const r = S.d.recorrencias.find(x => x.id === id), g = r && r.gratis, dia = g && acabaGratis(r), n = g ? diasEntre(hoje(), pData(dia)) : 0;
    if (!g) return { titulo: 'Teste grátis', icone: 'hourglass', corpo: html`<p class="acerto-diz">Esse teste já foi resolvido.</p>` };
    return { titulo: 'Teste grátis', icone: 'hourglass', corpo: html`<div class="campo"><p class="acerto-diz"><b>${r.descricao}</b> ${quandoGratis(n)}${n < 0 || n > 1 ? `, em ${diaExtenso(dia)}` : ''}.</p>
        <div class="ajuda">${n < 0 ? 'Agora custa' : 'Depois, custa'} ${brl(r.valor)} ${cadaTxt(mesesFixo(r))}.</div></div>
        ${g.link ? html`<div class="campo"><a class="btn out larga" href="${g.link}" target="_blank" rel="noopener noreferrer">${ic('external-link')}Abrir a página para cancelar</a></div>` : ''}`,
    pe: html`<button class="btn" data-a="gratis-cancelei" data-id="${id}">${ic('x')}Cancelei</button><button class="btn pri" data-a="gratis-fico" data-id="${id}">${ic('check')}Vou ficar</button>` };
  });
}
// Cancelei: o fixo sai com o que não foi pago; o que já foi cobrado continua no Caixa
export function resolverGratis(id, fica) {
  const r0 = S.d.recorrencias.find(x => x.id === id);
  fecharFolha();
  if (!r0) return;
  persistir(d => {
    const r = d.recorrencias.find(x => x.id === id);
    if (!r) return;
    if (fica) { delete r.gratis; return; }
    d.lancamentos = d.lancamentos.filter(x => x.recorrencia !== id || x.pago);
    if (d.lancamentos.some(x => x.recorrencia === id)) { delete r.gratis; r.fim = d.lancamentos.filter(x => x.recorrencia === id).map(x => x.competencia).sort().at(-1); }
    else d.recorrencias = d.recorrencias.filter(x => x.id !== id);
  }, fica ? `${r0.descricao} fica nos seus fixos` : `${r0.descricao} saiu dos seus fixos`, true);
}
// A categoria que chegou a 90% do Limite por mês; só informa (0 no número), e o toque abre a categoria no Caixa
const avisosLimite = () => limitesDoMes().map(({ c, v, lim }) => aviso(0, { 'data-a': 'cat-limite', 'data-v': c.id }, v > lim ? 'alerta' : 'terc', 'gauge',
  `${emTexto(c.nome)} ${v > lim ? 'passou do' : v === lim ? 'chegou ao' : 'perto do'} limite`, `${brl(v, 0)} de ${brl(lim, 0)} neste mês`));
// uma linha dos Avisos: o ícone (com a cor), o título, a frase e, no fim, o valor
export const aviso = (n, acao, tom, icone, titulo, texto, valor = '') => ({ n, html: html`<button class="op" ${attrs(acao)}><div class="op-ic ${tom}">${ic(icone)}</div>
  <div class="op-t"><b>${titulo}</b><span>${texto}</span></div>${valor}${ic('chev', 'chev')}</button>` });
// o número: com os Avisos escondidos na Ordem dos cartões, nenhum
export const numeroAgora = () => !S.d || cartoesGraf(S.d.ajustes.agora_ocultos, AGORA_IDS).includes('avisos') ? 0 : avisosAgora().reduce((a, x) => a + x.n, 0);
export let NUMERO = 0;
export function setNUMERO(v) { return (NUMERO = v); }  // o que está à vista (o pintarNav)
export const seloAgora = () => NUMERO ? html`<span class="side-badge" aria-hidden="true">${NUMERO > 99 ? '99+' : NUMERO}</span>` : '';
export const falaAgora = () => NUMERO ? { 'aria-label': `Agora: ${NUMERO === 1 ? '1 item precisa' : `${NUMERO} itens precisam`} de atenção` } : null;
// de minuto em minuto e ao voltar para o app (cadaMinuto): o número mudou?
export function conferirNumero() {
  if (!S.d || numeroAgora() === NUMERO) return;
  if (S.ui.tab === 'inicio' && !FOLHA) render(); else { pintarNav(); pintarLado(); }
}
// os dos investimentos: os que venceram, os que vencem hoje (os de amanhã avisam, sem contar), os que estão sem atualizar e os índices parados. O
// que vai vencer só avisa na véspera e no dia; Todos os do dia, e não só o primeiro
function avisosInv(h) {
  const l = S.d.investimentos, nomes = xs => xs.map(i => i.nome).join(', '), do1 = xs => ({ 'data-a': 'inv', 'data-id': xs[0].id });
  if (!l.length) return [];
  const av = [], vencidos = l.filter(i => { const v = pData(i.vencimento); return v && v < h; });
  if (vencidos.length) av.push(aviso(vencidos.length, do1(vencidos), 'alerta', 'alert', vencidos.length === 1 ? 'Um investimento venceu' : `${vencidos.length} investimentos venceram`, nomes(vencidos)));
  for (const dias of [0, 1]) {
    const xs = vencendo(h).filter(x => diasEntre(h, x.dt) === dias).map(x => x.i);
    if (xs.length) av.push(aviso(dias ? 0 : xs.length, do1(xs), 'terc', 'calendar', `${xs.length === 1 ? 'Vence' : 'Vencem'} ${quandoVence(dias)}`,
      `${nomes(xs)} · decida para onde vai o dinheiro`, html`<div class="op-n">${brl(xs.reduce((a, i) => a + valorHoje(i), 0), 0)}</div>`));
  }
  const velhos = l.filter(i => i.indexador !== 'parado' && diasEntre(pData(i.data_valor) || h, h) > 60);
  if (velhos.length) av.push(aviso(velhos.length, do1(velhos), 'neutro', 'clock', 'Atualize os valores', `${velhos.length === 1 ? velhos[0].nome + ' está' : velhos.length + ' investimentos estão'} sem atualizar há mais de 2 meses`,
    html`<div class="op-n">${velhos.length}</div>`));
  // Avisos são só o que pede uma ação: os índices ficam em Mais › Invest e só entram aqui parados há mais de 3 dias (o Banco Central sem responder),
  // para conferir ou digitar à mão; sem nada a fazer, nenhum cartão
  const ind = avisoIndices(S.d.indices, h);
  return ind ? av.concat({ n: 1, html: ind }) : av;
}
// as Dicas existem com o caixa e a opção ligada; sem dica hoje, o cartão fica de fora, mas a Ordem dos cartões o mostra
const dicasAgora = () => temCaixa() && S.d.ajustes.dicas !== false ? cardDicas() : null;
// O Procurar do Agora, igual aos outros do app (o do Caixa: a lupa, «Procurar» e o X no fim, com algo escrito), com o Abrir tudo e o Fechar tudo dos
// cartões que fecham à direita
function buscaAgora() {
  const v = S.ui.agoraBusca || '';
  return html`<div class="busca-linha ini-busca-linha"><div class="busca ini-busca">${ic('search', 'ic-s')}<input id="ini-q" type="search" data-ui="ini-busca" .value=${valorVivo(v)} placeholder="Procurar" autocomplete="off" enterkeyhint="search" aria-label="Procurar nos lançamentos${S.d.investimentos.length ? ' e nos investimentos' : ''}"><kbd aria-hidden="true">/</kbd>
    ${v ? html`<button class="icbtn mini" data-a="ini-busca-limpar" aria-label="Limpar a busca">${ic('x', 'ic-s')}</button>` : ''}</div><button type="button" class="dobrar-tudo" data-cabecas=".card > .rot" data-escopo="#app" data-min="1" hidden></button></div>`;
}
// O que o Procurar acha: os lançamentos (o achaLanc do Caixa) do primeiro mês até o que vem, os mais novos primeiro, e os
// investimentos (o que o Procurar da Carteira olha), cada grupo no seu cartão; um toque abre o lançamento ou o investimento
const AGORA_ACHA = 30;
function achadosAgora(q) {
  const d = S.d, fim = addYm(compHoje(), 1);
  const ini = d.lancamentos.filter(l => !l.pulado).map(l => compYm(dataCaixa(l))).reduce((a, b) => b < a ? b : a, compHoje());
  const ls = temCaixa() ? lancamentosEntre(ini, fim).filter(l => achaLanc(l, q)).sort((a, b) => a.dc < b.dc ? 1 : a.dc > b.dc ? -1 : 0) : [];
  const invs = d.investimentos.filter(i => temTudo(dobraTxt([i.nome, bancoDe(i.banco)?.nome, tipoDe(i.tipo).nome, dono(i), i.obs].join(' ')), q))
    .map(i => ({ i, v: valorHoje(i) })).sort((a, b) => b.v - a.v);
  if (!ls.length && !invs.length) return html`<div class="vazio ini-nada">${nadaAchado({ 'data-a': 'ini-busca-limpar' })}</div>`;
  const C = {};
  if (ls.length) C.lanc = html`<section class="card ini-achados" id="ini-achados-lanc"><div class="rot">${rotIc('receipt')}<span class="rot-t">Lançamentos</span><b>${ls.length}</b></div>
    <div class="ini-achados-l">${ls.slice(0, AGORA_ACHA).map(l => linhaLanc(l, false, { data: true, ano: true }))}</div>
    ${ls.length > AGORA_ACHA ? html`<p class="nota ini-mais">Os ${AGORA_ACHA} mais recentes de ${ls.length}.</p>` : ''}</section>`;
  if (invs.length) C.inv = html`<section class="card ini-achados" id="ini-achados-inv"><div class="rot">${rotIc('wallet')}<span class="rot-t">Investimentos</span><b>${invs.length}</b></div>
    <div class="ini-achados-l">${invs.map(x => cardInv(x.i, x.v))}</div></section>`;
  return html`<div data-resultados>${gradeAgora(Object.keys(C), C)}</div>`;
}
// A grade dos cartões de baixo: no computador, em linhas de dois, os dois com a altura do maior (o mesmo vão das colunas do
// placar e do Resumo); os Avisos na largura toda, com duas colunas por dentro, e o que fica sozinho numa linha também
function gradeAgora(ids, C) {
  let h = '', col = 0;
  ids.forEach((id, k) => {
    const largo = id === 'avisos', so = !largo && col === 0 && (k + 1 >= ids.length || ids[k + 1] === 'avisos');
    h = juntar(h, html`<div class="ini-c${largo || so ? ' ini-larga' : ''}" data-agora="${id}">${keyed(id, C[id])}</div>`);
    col = largo || so ? 0 : 1 - col;
  });
  return h ? html`<div class="ini-cards">${h}</div>` : '';
}
// Os cartões na Ordem dos cartões, sem os escondidos; null é o cartão que esta casa não tem (fora da janela) e '' o que não
// tem nada hoje (na janela, fora da tela). No fim, o botão da Ordem dos cartões (o dos Gráficos)
function cartoesAgora(C) {
  const aj = S.d.ajustes, oc = new Set(cartoesGraf(aj.agora_ocultos, AGORA_IDS));
  setAGORA_VISTOS(ordemGraficos(aj.agora_ordem, AGORA_IDS).filter(id => C[id] != null));
  const ids = graficosAMostrar({ graficos_ordem: aj.agora_ordem, graficos_ocultos: aj.agora_ocultos }, AGORA_IDS).filter(id => C[id]);
  const vazio = !ids.length && AGORA_VISTOS.some(id => oc.has(id) && C[id]) ? html`<div class="vazio">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</div>` : '';
  return pedacos([gradeAgora(ids, C), vazio, botaoOrdem('agora-ordem')]);
}

function avisoIndices(I, h) {
  const em = I && I.fonte === 'bcb' && I.auto !== false && I.atualizado_em ? new Date(I.atualizado_em) : null;
  if (!em || isNaN(em) || diasEntre(em, h) <= 3) return '';
  return html`<button class="op" data-a="tab" data-v="mais" data-ancora="indices"><div class="op-ic alerta">${ic('trend')}</div>
    <div class="op-t"><b>Índices sem atualizar</b><span>${I.erro ? 'O Banco Central não responde' : 'Sem os do Banco Central'} desde ${fDataC(em)}</span></div>${ic('chev', 'chev')}</button>`;
}
// A previsão de gastos do mês (a conta é do servidor, calc.previsao_mes; pedida de novo quando os dados mudam)
function pedirPrevisao() {
  if (S.previsaoRev === S.d.rev) return;
  S.previsaoRev = S.d.rev;
  api.previsao().then(p => { S.previsao = p && p.mes === compHoje() ? p : null; if (S.ui.tab === 'inicio' && !FOLHA) render(); })
    .catch(e => { S.previsao = null; if (e.semRede) quandoVoltar('previsao', () => { S.previsaoRev = null; pedirPrevisao(); }); });
}
function linhaPrevisao() {
  const p = S.previsao;
  if (!p || !(p.previsto > 0)) return '';
  const dif = p.media > 0 ? Math.round((p.previsto - p.media) / p.media * 100) : null;
  return html`<div class="cx-card-pe cx-prev" id="cx-previsao"><span>Gasto previsto no mês <b>${brl(p.previsto, 0)}</b>${dif == null ? '' : ` · ${Math.abs(dif)}% ${dif >= 0 ? 'acima' : 'abaixo'} da média`}</span></div>`;
}
// O que entra no mês menos o que sai, pela data do caixa, e menos o dia a dia que ainda deve vir (o dia_a_dia do calc.previsao_mes, pedido ao
// servidor); a conta do calc.fim_do_mes
export function fimDoMes(ym = compHoje()) {
  const r = resumoMes(ym), p = S.previsao && S.previsao.mes === ym ? S.previsao : null;
  const dia = p ? Math.max(0, +p.dia_a_dia || 0) : 0, ent = r.entrou + r.aEntrar, sai = r.saiu + r.aSair;
  return Object.assign({}, r, { ent, sai, dia, res: round2(ent - sai - dia) });
}
// As Horas antes do Fim do mês (a ordem de sempre do AGORA_CARTOES; no computador, os dois lado a lado)
function cardFimDoMes() {
  if (!temCaixa()) return '';
  pedirPrevisao();
  const ym = compHoje(), f = fimDoMes(ym), h = hoje();
  if (!f.ent && !f.sai && !f.dia) return '';
  const r0 = Math.round(f.res), cls = r0 < 0 ? 'falta' : 'sobra';
  const diz = r0 > 0 ? 'Vai sobrar' : r0 < 0 ? 'Vai faltar' : 'Fecha no zero', valor = brl(Math.abs(f.res), 0);
  // Com O mês fecha, o mês acaba no dia escolhido (ou no salário)
  const dias = Math.max(0, diasEntre(h, pData(fimComp(ym))));
  const quando = (dias > 1 ? `Faltam ${dias} dias` : dias === 1 ? 'Falta 1 dia' : 'Último dia do mês')
    + (compOn() ? ` · fecha em ${diaMes(fimComp(ym))}${fechaCfg().modo === 'salario' ? ', com o salário' : ''}` : '');
  const escala = Math.max(f.ent, f.sai + f.dia, 1), w = v => `${(Math.max(0, v) / escala * 100).toFixed(2)}%`;
  const partes = l => l.filter(x => x[0] > 0.004).map(x => `${brl(x[0], 0)} ${x[1]}`).join(' · ');
  // O caixa que fica negativo em algum dia do mês (o caixaDoMes, o sinal do Saldo em caixa), numa linha, em vermelho
  const cm = caixaDoMes(h);
  const linha = (k, nome, total, barras, txt) => html`<div class="fim-b ${k}"><div class="fim-bk"><span>${nome}</span><b>${brl(total, 0)}</b></div>
    <div class="fim-trilho" aria-hidden="true">${barras}</div>${txt ? html`<small>${txt}</small>` : ''}</div>`;
  return html`<div class="card fim-mes ${cls}" id="fim-mes"><div class="rot">${rotIc(r0 < 0 ? 'trendDown' : 'trend', cls)}<span class="rot-t">Fim de ${MESES_LONGOS[+ym.slice(5) - 1]}</span>
      <b class="fim-rv">${r0 ? (r0 > 0 ? '+' : '−') + valor : valor}</b></div>
    <div class="fim-hero"><span class="fim-diz">${diz}</span><b class="fim-v">${valor}</b><span class="fim-q">${quando}</span></div>
    ${linhaCaixaNegativo(cm, 'fim-neg')}
    ${linha('ent', 'Entra', f.ent, html`<i class="ja" style="width:${w(f.entrou)}"></i><i class="vem" style="width:${w(f.aEntrar)}"></i>`,
      partes([[f.entrou, 'já entrou'], [f.aEntrar, 'a receber']]))}
    ${linha('sai', 'Sai', f.sai + f.dia, html`<i class="ja" style="width:${w(f.saiu)}"></i><i class="vem" style="width:${w(f.aSair)}"></i><i class="dia" style="width:${w(f.dia)}"></i>`,
      partes([[f.saiu, 'já saiu'], [f.aSair, 'a pagar'], [f.dia, 'do dia a dia']]))}</div>`;
}
// A frase do caixa negativo (a do Saldo em caixa), só quando ele fica negativo: no Agora (o Fim do mês) e no Resumo dos Gráficos, com o sinal de
// ruim
export const linhaCaixaNegativo = (cm, cls) => cm && cm.sinal === 'ruim' ? html`<span class="${cls} ruim">${ic('alert', 'ic-s')}${cm.texto}</span>` : '';
function cardCaixaInicio() {
  const ym = compHoje(), r = resumoMes(ym), falta = r.sobra < -0.004;
  pedirPrevisao();
  const faixa = compOn() ? html`<small class="comp-faixa">${faixaComp(ym)}</small>` : '';
  const entTot = Math.max(0, (+r.entrou || 0) + (+r.aEntrar || 0));
  const saiTot = Math.max(0, (+r.saiu || 0) + (+r.aSair || 0));
  const teto = Math.max(entTot, saiTot, 1);
  const wPct = v => Math.max(0, Math.min(100, Math.round((Math.max(0, +v || 0) / teto) * 1000) / 10));
  const entJa = wPct(r.entrou), entVem = Math.min(100 - entJa, wPct(r.aEntrar));
  const saiJa = wPct(r.saiu), saiVem = Math.min(100 - saiJa, wPct(r.aSair));
  // anel visual de saúde do mês (sobre o total previsto de entradas; se não há entradas, mostra 0%)
  const pctLivre = entTot > 0 ? Math.max(0, Math.min(100, Math.round(((entTot - saiTot) / entTot) * 100))) : (saiTot > 0 ? 0 : 100);
  const pctGasto = entTot > 0 ? Math.min(100, Math.round((saiTot / entTot) * 100)) : (saiTot > 0 ? 100 : 0);
  const circ = 157.08;
  const dash = Math.round(((pctLivre / 100) * circ) * 10) / 10;
  const ringCor = falta || r.previsto < -0.004 ? 'var(--danger)' : pctLivre < 20 ? 'var(--terc)' : 'var(--good)';
  const ringHtml = (entTot > 0 || saiTot > 0)
    ? html`<div class="cxv-ring" aria-hidden="true"><svg viewBox="0 0 64 64"><circle class="cxv-rt" cx="32" cy="32" r="25"/><circle class="cxv-rf" cx="32" cy="32" r="25" style="stroke:${ringCor};stroke-dasharray:${dash} ${circ}"/></svg><div class="cxv-rn"><b>${pctLivre}%</b><span>livre</span></div></div>`
    : '';
  const barra = (ja, vem) => html`<div class="cxv-bar" aria-hidden="true"><i class="ja" style="width:${ja}%"></i><i class="vem" style="width:${vem}%"></i></div>`;
  const linha = (k, icone, nome, v, sub, extra = '') => html`<div class="cxv-l ${k}"><span class="cxv-ic" aria-hidden="true">${ic(icone)}</span>
      <span class="cxv-k">${nome}</span><b class="cxv-v">${v}</b>${sub ? html`<small class="cxv-s">${sub}</small>` : ''}${extra}</div>`;
  const balHtml = (entTot > 0 || saiTot > 0)
    ? html`<div class="cxv-bal"><div class="cxv-bal-top"><span>Comprometido <b>${pctGasto}%</b></span><span>Livre <b>${pctLivre}%</b></span></div>
        <div class="cxv-bal-track" aria-hidden="true"><i class="sai" style="width:${pctGasto}%"></i><i class="sob" style="width:${Math.max(0, 100 - pctGasto)}%"></i></div></div>`
    : '';
  return html`<div class="card cx-card cx-valores${falta ? ' falta' : ''}"><div class="rot">${rotIc('fluxo', falta ? 'falta' : 'sobra')}<span class="rot-t">Caixa de ${MESES_LONGOS[+ym.slice(5) - 1]}${faixa}</span>
      <b class="cx-rv">${brlG(r.sobra)}</b></div>
    <div class="cxv">${linha('ent', 'plus', 'Entrou', brl(r.entrou, 0), r.aEntrar ? `+ ${brl(r.aEntrar, 0)} a receber` : '', barra(entJa, entVem))}
      ${linha('sai', 'minus', 'Saiu', brl(r.saiu, 0), r.aSair ? `+ ${brl(r.aSair, 0)} a pagar` : '', barra(saiJa, saiVem))}
      ${linha('sob', 'wallet', ...sobrou(r.sobra), `previsto ${brlG(r.previsto)}`, ringHtml)}${balHtml}</div>
    <div class="cx-card-pes">${linhaPrevisao()}<button class="cx-card-pe cx-saldo-pe" data-a="tab" data-v="caixa"><span>Saldo hoje <b>${brl(saldoCaixa(), 0)}</b> · ${compOn() ? 'em ' + diaMes(fimComp(ym)) : 'fim do mês'} <b>${brl(saldoPrevisto(ym), 0)}</b></span>${ic('chev', 'chev')}</button></div></div>`;
}
// as contas e as faturas sem pagar, uma por nome. As de hoje numa linha própria, para o número do Agora (as atrasadas e as de hoje) ser o que se lê;
// as dos próximos 5 dias só avisam
function avisosCaixa(h) {
  if (!temCaixa()) return [];
  const hj = iso(h), testes = new Set(gratisAbertos(h).map(x => x.r.id));  // O teste grátis tem a linha dele
  const pend = lancamentosEntre(addYm(compHoje(), -2), addYm(compHoje(), 1)).filter(l => !l.pago && !(testes.has(l.recorrencia) && l.dc >= hj) && !l.ajuste && !ehEntrada(l) && !l.vinculo && !l.desconto);
  const nomes = l => l.cartao && contaDe(l.conta)?.cartao ? 'Fatura ' + nomeConta(contaDe(l.conta)) : l.descricao;
  const agrupar = lista => { const m = new Map(); for (const l of lista) { const k = nomes(l); m.set(k, (m.get(k) || 0) + valorSaida(l)); }
    return new Map([...m].filter(x => x[1] > 0.004)); };  // a fatura só com estorno não é conta a pagar
  const linha = (m, n, tom, icone, titulo) => m.size ? [aviso(n, { 'data-a': 'cx-ir', 'data-v': 'pendentes' }, tom, icone, titulo, [...m.keys()].join(', '),
    html`<div class="op-n${tom === 'alerta' ? ' alerta' : ''}">${brl([...m.values()].reduce((a, b) => a + b, 0), 0)}</div>`)] : [];
  const atras = agrupar(pend.filter(l => l.dc < hj)), deHoje = agrupar(pend.filter(l => l.dc === hj)), breve = agrupar(pend.filter(l => l.dc > hj && diasEntre(h, pData(l.dc)) <= 5));
  return [...linha(atras, atras.size, 'alerta', 'alert', atras.size === 1 ? 'Uma conta atrasada' : `${atras.size} contas atrasadas`),
    ...linha(deHoje, deHoje.size, 'terc', 'calendar', deHoje.size === 1 ? 'Uma conta vence hoje' : `${deHoje.size} contas vencem hoje`),
    ...linha(breve, 0, 'terc', 'calendar', 'Vence nos próximos 5 dias')];
}

function avisoExemplo() {
  return html`<div class="exemplo"><b>Exemplo.</b> Estes valores são de demonstração. Quando quiser usar com os seus, apague o exemplo e comece a cadastrar.
    <div><button class="btn perigo peq" data-a="apagar-exemplo">${ic('trash', 'ic-s')}Apagar exemplo</button></div></div>`;
}

/* O arquivo dos dados estragou. O app voltou sozinho à última versão que abre (o cartão fica até alguém da casa tocar em Entendi) ou, sem nenhuma,
   não grava nada por cima até restaurar, importar ou começar do zero. */
export const naoAbriu = () => `Não consegui abrir os dados guardados. Nada foi apagado. ${administra() ? 'Restaure um backup ou importe um arquivo.' : 'Quem administra pode restaurar uma versão.'}`;
function cardDadosAviso() {
  const a = S.d.dados, q = a.voltou ? new Date(a.voltou) : null, dono = administra();
  if (!a.nao_abriu && (!q || isNaN(q))) return '';
  return html`<section class="card dados-aviso" id="dados-aviso"><div class="rot">${rotIc('alert', 'aviso')}<span class="rot-t">Os dados não abriram</span></div>
    ${maisLead(a.nao_abriu ? naoAbriu() : `O arquivo dos dados estragou. Voltei à versão de ${fData(q)}, ${q.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}. O que mudou depois dela se perdeu.`)}
    ${a.nao_abriu ? (dono ? html`<button class="btn out" data-a="ver-backups">${ic('archive-restore')}Ver backups</button>` : '')
    : dono ? html`<div class="btns-2"><button class="btn out" data-a="dados-entendi">${ic('check')}Entendi</button><button class="btn out" data-a="versoes">${ic('archive-restore')}Ver versões</button></div>`
      : html`<button class="btn out" data-a="dados-entendi">${ic('check')}Entendi</button>`}</section>`;
}

function telaBoasVindas() {
  if (S.d.dados.nao_abriu) return pedacos([cabecalho('Agora'), cardDadosAviso()]);
  return html`${cabecalho('Agora')}${cardDadosAviso()}
    ${placar({ cab: 'Bem-vindo', data: fData(hoje()), valor: 'GERENCIA', palavra: true, rotulo: 'GerencIA', texto: 'Seu dinheiro, seus investimentos e quanto eles vão render.' })}
    <section class="card comeco" id="comeco"><div>
      <div class="rot">${rotIc('flag')}<h2 class="rot-t">Vamos começar</h2></div>
      ${maisLead('Comece pelo que entra e sai todo mês e pelos seus investimentos.')}
      <div class="comeco-acts">
        <button class="btn nova" data-a="lanc-novo" data-v="receita">${ic('plus')}Cadastrar salário e gastos fixos</button>
        <button class="btn out" data-a="novo-inv">${ic('wallet')}Cadastrar investimento</button>
        <button class="btn out" data-a="ia" data-v="caixa">${ic('ia')}Ler fatura ou print com IA</button>
        ${administra() ? html`<button class="btn out" data-a="importar">${ic('upload')}Importar backup</button>` : ''}
      </div>
      <button class="link" data-a="carregar-exemplo">${ic('eye', 'ic-s')}Ver com dados de exemplo</button>
    </div></section>`;
}
