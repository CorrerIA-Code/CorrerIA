/* O Mais: o menu e as telas dele. */
import { FALTA } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { cabecalho, syncInfo } from "../components/header.js";
import { CONFIG_ABAS, MAIS_TELAS, campoBusca, dobraTxt, iaOn, maisAba, maisTela, temBusca, temTudo } from "../components/search.js";
import { DEMO, VERSAO } from "../core/constants.js";
import { S } from "../core/state.js";
import { plural } from "../helpers/format.js";
import { html, nothing, pedacos } from "../shared/lit.js";
import { maisSobre } from "./about.js";
import { maisBeneficios } from "./benefits.js";
import { cardCategorias, fixosAtivos } from "./cash-categories.js";
import { telaGraficos } from "./charts.js";
import { maisBancos, maisCaixa, maisInvest } from "./more-sections.js";
import { cardFin, finOn } from "./purchase-simulator.js";
import { cardReembolsos, reembAbertos, reembOn } from "./refunds.js";
import { abasHtml, abasRelatorio, relAba, telaRelatorio, telaRelatorioGraf, telaRelatorioOB } from "./report.js";
import { maisDados } from "./settings-data.js";
import { maisAparencia, maisIntegracoes, maisOpcoes } from "./settings.js";

// O nome, a versão e o que o app é (a linha do Sobre), só embaixo do menu Mais
const maisPe = () => html`<p class="foot"><b>Gerenc<span class="ia">IA</span></b><br>${DEMO ? 'Prévia' : `v${VERSAO}`} · Caixa, contas, cartões, investimentos, metas e benefícios.</p>`;
export function telaMais() {
  const tela = maisTela();
  if (!tela) return menuMais();
  const d = S.d;
  let status = ['', `GerencIA ${VERSAO}`], corpo;
  if (tela === 'bancos') {
    const cs = d.bancos.flatMap(b => b.contas || []);
    status = ['', d.bancos.length ? `${plural(d.bancos.length, 'banco', 'bancos')} · ${plural(cs.length, 'conta', 'contas')} · ${plural(cs.filter(c => c.cartao).length, 'cartão', 'cartões')}` : 'Nenhum banco'];
    // O .g-duas do CSS, também nos Fixos e nos Benefícios
    corpo = html`<div class="mais-painel g-duas">${maisBancos()}</div>`;
  } else if (tela === 'caixa') {
    const n = fixosAtivos().length;
    status = ['', n ? plural(n, 'fixo', 'fixos') : 'Nenhum fixo'];
    corpo = html`<div class="mais-painel g-duas g-linhas">${maisCaixa()}</div>`;  // Cada cartão na sua linha
  } else if (tela === 'financia') {
    const n = d.financiamentos.length;
    status = ['', n ? plural(n, 'financiamento', 'financiamentos') : 'Nenhum financiamento'];
    corpo = html`<div class="mais-painel">${cardFin()}</div>`;
  } else if (tela === 'reembolsos') {
    const n = reembAbertos().length;
    status = ['', n ? plural(n, 'reembolso', 'reembolsos') : 'Nenhum reembolso'];
    corpo = html`<div class="mais-painel">${cardReembolsos()}</div>`;
  } else if (tela === 'categorias') {
    status = ['', plural(d.categorias.length, 'categoria', 'categorias')];
    corpo = html`<div class="mais-painel">${cardCategorias()}</div>`;
  } else if (tela === 'invest') {
    status = syncInfo();
    corpo = html`<div class="mais-painel">${maisInvest()}</div>`;
  } else if (tela === 'beneficios') {
    const n = d.beneficios.length;
    status = ['', n ? plural(n, 'benefício', 'benefícios') : 'Nenhum benefício'];
    // Os Benefícios Gerais e os de Cartões cada um na sua linha, os grupos de dentro em duas colunas
    corpo = html`<div class="mais-painel g-duas g-linhas">${maisBeneficios()}</div>`;
  } else if (tela === 'graficos') {
    return telaGraficos();
  } else if (tela === 'relatorio') { // O relatório é uma tela do app; Com o título, como as outras, e o
    // ‹ Mais só no celular (no computador ele vem da barra lateral, não do Mais): o de patrimônio e o de benefícios e oportunidades são as duas abas
    // da mesma tela
    return pedacos([cabecalho(MAIS_TELAS.relatorio, '', false, 'lateral'), abasRelatorio(), relAba() === 'ob' ? telaRelatorioOB() : relAba() === 'graficos' ? telaRelatorioGraf() : telaRelatorio()]);
  } else if (tela === 'sobre') { // a versão já está em "Este app": sem a linha embaixo do título nem o rodapé
    return html`${cabecalho('Sobre', '', false, true)}<div class="mais-painel sb-pagina">${maisSobre()}</div>`;
  } else {
    const aba = maisAba();
    if (aba === 'integracoes') status = !iaOn() ? ['manual', 'IA desligada'] : DEMO ? ['', 'IA simulada na prévia'] : !S.ia ? (FALTA.has('ia') ? ['erro', FALTA.get('ia').texto] : ['manual', 'Verificando a IA…']) : S.ia.pronta ? ['', 'IA pronta'] : ['erro', S.ia.motivo || 'IA não está pronta'];
    const fns = { integracoes: maisIntegracoes, dados: maisDados, aparencia: maisAparencia, opcoes: maisOpcoes };
    // O botão do dobrartudo.js (o mesmo em todos os apps), à direita, na linha da busca
    const busca = campoBusca('config', 'Procurar',
      html`<button type="button" class="dobrar-tudo" data-cabecas=".card > .mais-head, .card > .rot" data-escopo=".mais-painel" data-todas hidden></button>`);
    // a busca no mesmo lugar nas duas: o campo é o mesmo ao escrever
    if (temBusca('config') || S.cfgTodas) corpo = pedacos([busca, html`<div class="mais-painel config-tudo g-pares">${CONFIG_ABAS.map(([k]) => fns[k]())}</div>`]);
    else corpo = pedacos([busca, html`${abasHtml(CONFIG_ABAS, aba, 'mais-aba', 'Seções de Configurações', 'cfg')}
      <div class="mais-painel abas g-pares" role="tabpanel" aria-label="${CONFIG_ABAS.find(([k]) => k === aba)[1]}">${fns[aba]()}</div>`]);
  }
  // O campo no alto, com o Abrir tudo à direita; procura nas linhas dos cartões
  if (BUSCA_MAIS[tela]) corpo = pedacos([campoBusca('mais-' + tela, BUSCA_MAIS[tela],
    html`<button type="button" class="dobrar-tudo" data-cabecas=".card > .mais-head" data-escopo=".mais-painel" hidden></button>`), corpo]);
  return pedacos([cabecalho(MAIS_TELAS[tela], '', status, true), corpo]);
}
const BUSCA_MAIS = { bancos: 'Procurar nos bancos', caixa: 'Procurar nos fixos', financia: 'Procurar nos financiamentos', reembolsos: 'Procurar nos reembolsos', categorias: 'Procurar nas categorias', invest: 'Procurar nos índices, oportunidades e dicas', beneficios: 'Procurar nos benefícios' };
// o que a busca de uma tela do Mais esconde: a linha que não casa; o grupo e o cartão sem nenhuma (o título do cartão casando,
// o cartão fica inteiro)
const RESULTADOS = '.banco-row, .ben-row, .idx-row, .ass-row, .op, .chip[data-a="categoria"], .chip[data-a="banco-sug"]';  // A seta para baixo do Procurar anda por elas
const LINHAS_BUSCA = '.banco-row, .ben-row, .idx-row, .ass-row, .op, .bens-tx, .chip[data-a="categoria"], .chip[data-a="banco-sug"], .linha-sw';
export function buscaNasLinhas(q) {
  let algum = false;
  for (const l of document.querySelectorAll('#app .mais-painel')) { l.setAttribute('data-resultados', ''); for (const x of l.querySelectorAll(RESULTADOS)) x.setAttribute('data-resultado', ''); }
  for (const card of document.querySelectorAll('#app .mais-painel > section.card')) {
    const cab = card.querySelector(':scope > .mais-head');
    const inteiro = !q || (cab && temTudo(dobraTxt(cab.textContent), q));
    let tem = inteiro;
    for (const l of card.querySelectorAll(LINHAS_BUSCA)) { const ok = inteiro || temTudo(dobraTxt(l.textContent), q); l.hidden = !ok; if (ok) tem = true; }
    for (const gr of card.querySelectorAll('.ben-grupo, .op-grupo, .chips, .recolhido')) gr.hidden = !inteiro && !gr.querySelector(`${LINHAS_BUSCA.split(', ').map(x => x + ':not([hidden])').join(', ')}`);
    card.hidden = !tem;
    if (tem) algum = true;
  }
  return algum;
}

/* --------- o menu: uma linha por função (o ícone no quadradinho dos títulos das seções), Configurações e Sobre por último */
function menuMais() {
  const linhas = [
    ['bancos', 'bank', 'Bancos', 'Quem tem conta e os cartões.'],
    // Os ajustes do Caixa têm o nome deles
    ['caixa', 'repeat', 'Fixos', 'Os gastos e recebimentos de todo mês.'],
    ...(finOn() ? [['financia', 'hand-coins', 'Financiamentos', 'Quanto falta pagar e se vale antecipar.']] : []),
    ...(reembOn() ? [['reembolsos', 'banknote-down', 'Reembolsos', 'O que pedir de volta e o que falta cair.']] : []),
    ['categorias', 'tag', 'Categorias', 'O nome e a cor de cada categoria.'],
    // O nome do que há na tela (Invest é a aba dos seus investimentos)
    ['invest', 'trend', MAIS_TELAS.invest, 'O CDI e a Selic, onde investir e como economizar.'],
    ['beneficios', 'gift', 'Benefícios', 'Salas VIP, créditos e vantagens dos seus planos e cartões.'],
    ['graficos', 'chart-column', 'Gráficos', 'Fluxo de caixa, gastos e patrimônio.'],
    ['relatorio', 'clipboard-list', 'Relatório', 'Patrimônio, benefícios e oportunidades, em PDF.'],
    ['config', 'sliders', 'Configurações', 'Integrações, dados, aparência e opções.'],
    ['sobre', 'info', 'Sobre', 'CorrerIA Code, os módulos e o GitHub.'],
  ];
  return html`${cabecalho('Mais', '', false)}
    <nav aria-label="Mais"><ul class="menu-list">${linhas.map(([k, i, t, s]) => html`<li class=${k === 'relatorio' || k === 'graficos' ? 'na-lateral' : nothing}><button class="menu-row" data-a="mais-tela" data-v="${k}">
      <span class="mais-ic" aria-hidden="true">${ic(i)}</span><span class="mb"><b>${t}</b><span>${s}</span></span>${ic('chev', 'chev')}</button></li>`)}</ul></nav>
    ${maisPe()}`;
}
