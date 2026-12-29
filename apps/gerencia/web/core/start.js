/* Abrir o app: o endereço de entrada, a primeira carga e a ligação com os arquivos comuns. */
import { falhaHtml, quandoVoltar } from "../api/server.js";
import { fecharCamera } from "../components/camera.js";
import { ic } from "../components/date-field.js";
import { irBuscar, pintarNav } from "../components/nav.js";
import { FOLHA, SAIR, fecharFolha, guardaFolha, sairDaPergunta } from "../components/sheet.js";
import { carregarVoz } from "../components/voice.js";
import { definirFeriados, novoAporte, useHolidays } from "../helpers/cash-math.js";
import { store } from "../helpers/format.js";
import { TABLES_BUNDLED, useTaxTable } from "../helpers/investment-tax.js";
import { useOutsideRules } from "../helpers/outside-rules.js";
import { abrirBanco } from "../screens/bank-form.js";
import { abrirBeneficio } from "../screens/benefit-form.js";
import { carregarEmails } from "../screens/bill-emails.js";
import { carregarUsoCartoes } from "../screens/charts.js";
import { abrirCaminho, montarChat } from "../screens/chat.js";
import { abrirLancamento } from "../screens/entry-form-parts.js";
import { abrirMeta } from "../screens/goals.js";
import { carregarBens } from "../screens/house-goods.js";
import { abrirInvestimento } from "../screens/investment-form.js";
import { abrirCategoria } from "../screens/pay.js";
import { abrirHoras, estadoHoras, horasTxt } from "../screens/salary-hours.js";
import { carregarDicas } from "../screens/saving-tips.js";
import { CAM } from "../shared/camera.js";
import { caminhoDoHA } from "../shared/home-assistant.js";
import { desenhar, html } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { pintarTema } from "../shared/theme-paint.js";
import { toast } from "../shared/toast.js";
import { JANELA } from "../shared/window-mode.js";
import { $, DEMO } from "./constants.js";
import { irPara, render } from "./render.js";
import { LISTAS_DESFAZER, api, fila } from "./save.js";
import { S, normalizar } from "./state.js";
import { temaAqui } from "./theme.js";

/* ------------------------------------------------------------------ início */
async function iniciar() {
  if (!DEMO) pintarTema(temaAqui());  // A logo da abertura já no tema escolhido neste aparelho
  pintarNav();
  try {
    const st = await api.state();
    S.usuario = st.usuario || null;
    S.integracaoUltimo = st.integracao_ultimo || null;
    S.correriaUltimo = st.correria_ultimo || null;
    S.correriaUso = st.correria_uso || null;
    S.atalho = st.atalho || null;
    S.luzFixo = st.energia_auto || '';
    S.energyTariff = st.energy_tariff || null;
    useHolidays(st.holiday_rules);
    useOutsideRules(st);
    definirFeriados(st.feriados);  // Os da BrasilAPI
    S.pessoasCor = Array.isArray(st.pessoas_cor) ? st.pessoas_cor : [];  // As cores das pessoas (CronologIA)
    S.tables = st.tables || TABLES_BUNDLED;
    useTaxTable(st.investment_tax);
    S.d = normalizar(st);
    if (S.d.dados.nao_abriu || S.d.dados.voltou) S.ui.tab = 'inicio';  // O cartão dos dados que não abriram fica no Agora
  } catch (e) {
    opening(false);
    $('#app').classList.add('falhou');  // Na janela do CorrerIA também
    desenhar(e.semRede ? falhaHtml(e.curto, { 'data-recarregar': '' })
      : html`<div class="vazio">Não consegui abrir os dados.<br>${e.message}<br><br><button class="btn out" data-recarregar>${ic('refresh')}Tentar de novo</button></div>`, $('#app'));
    if (e.semRede) quandoVoltar('abrir', () => location.reload());
    $('#app [data-recarregar]').addEventListener('click', () => { opening(true); location.reload(); });  // sem onclick: a CSP só roda os scripts do app
    return;
  }
  if (S.ui.tab === 'graficos') { S.ui.tab = 'investimentos'; S.invFoco = 'evolucao'; }
  if (!['inicio', 'caixa', 'investimentos', 'mais'].includes(S.ui.tab)) S.ui.tab = 'inicio';
  delete S.ui.invModo; delete S.ui.gEscopo;  // Sem o menu; o «De quem» sai do Filtros
  S.ui.cxMes = null; S.ui.faturaAberta = null; S.ui.cxSel = null;
  S.ui.busca = ''; S.ui.buscaAberta = false; S.ui.gSel = null; S.ui.cxBusca = ''; S.ui.agoraBusca = '';
  opening(false);
  render();
  irRotaHA();
  if (JANELA) abrirJanelaNovo();
  carregarDicas();
  carregarVoz();
  carregarBens();
  carregarUsoCartoes();
  carregarEmails();
}
// O toque num aviso do celular abre /app/<app>/oportunidades: o painel do Home Assistant (2026.2 ou mais novo) carrega a
// tela e passa o caminho por mensagem (como no InventarIA); a tela vai para Mais › Invest › Oportunidades.
let ROTA_HA = null;
function irRotaHA() {
  if (!S.d || !ROTA_HA) return;
  const r = ROTA_HA;
  ROTA_HA = null;
  if (r === '/oportunidades') { if (FOLHA) fecharFolha(); irPara('mais', 'oportunidades', 'invest'); }
  // O toque num aviso do GerencIA no Agora do CronologIA: os Avisos do Início ou os Benefícios
  else if (r === '/agora') { if (FOLHA) fecharFolha(); irPara('inicio'); }
  else if (r === '/beneficios') { if (FOLHA) fecharFolha(); irPara('mais', null, 'beneficios'); }
  else if (r === '/horas') { if (FOLHA) fecharFolha(); abrirHoras(null, null, false); }  // O aviso das horas do dia
  else if (r === '/promocoes') { if (FOLHA) fecharFolha(); irPara('mais', 'metas', 'beneficios'); }  // O aviso no celular
  // As telas da barra lateral (a aba nova do botão do meio do mouse)
  else if (['/caixa', '/investimentos', '/mais'].includes(r)) { if (FOLHA) fecharFolha(); irPara(r.slice(1)); }
  else if (r === '/graficos') { if (FOLHA) fecharFolha(); irPara('mais', null, 'graficos'); }
  else if (r === '/relatorio') { if (FOLHA) fecharFolha(); S.ui.relAba = 'patrimonio'; irPara('mais', null, 'relatorio'); }
  else if (r === '/relatorio-oportunidades') { if (FOLHA) fecharFolha(); irPara('mais', null, 'relob'); }  // a aba
  else if (r === '/buscar') { if (FOLHA) fecharFolha(); irBuscar(); }
  else if (r.startsWith('/ir/')) {  // O Abrir da Conversa do CorrerIA
    try { abrirCaminho(r.slice(4)); } catch { /* um endereço quebrado */ }
  }
  // O Adicionar do CorrerIA sem o endereço da tela leva a /app/<slug>/novo/<tipo>: o app abre como sempre, com a janela de cadastro daquele tipo já
  // aberta (com a entrada no histórico de sempre); um tipo que não há só abre o app
  else if (r.startsWith('/novo/')) { if (temNovo(r.slice(6))) { if (FOLHA) fecharFolha(); NOVOS[r.slice(6)][0](); } }
  else {
    const m = /^\/(banco|pessoa|lancamento)\/(.+)$/.exec(r);
    if (!m) return;
    let v = m[2];
    try { v = decodeURIComponent(v); } catch { /* como veio */ }
    if (FOLHA) fecharFolha();
    if (m[1] === 'lancamento') { // O Procurar do CorrerIA; um fixo vem com o mês (v:<id>:<mês>)
      const fx = /^v:(.+):\d{4}-\d\d$/.exec(v);
      if (S.d.lancamentos.some(x => x.id === v) || (fx && S.d.recorrencias.some(x => x.id === fx[1]))) { irPara('caixa'); abrirLancamento(v); }
      else toast('Este lançamento não existe mais.');
      return;
    }
    if (m[1] === 'banco') Object.assign(S.ui, { filtro: 'todos', pessoa: null, banco: v, busca: '' });
    else Object.assign(S.ui, { filtro: 'terc', pessoa: v, banco: null });
    irPara('investimentos');
  }
}
/* «Adicionar pelo CorrerIA» (o contrato está no AGENTS.md do CorrerIA). O que dá para criar pela janela de cadastro, na ordem do NOVOS do apps.py
   (que vai no correria.json): como abre e as listas onde o novo entra (o nome dele vai no aviso salvo). Na janela (?novo=<tipo>&janela=1), os avisos
   vão só para a página em volta, com a origem daqui: pronto (a janela desenhada), salvo (fechou depois de salvar, com o nome) e fechou (o X, o
   Cancelar, o Descartar; um tipo que não há: erro tipo); a ordem dela, {novo: 'fechar'}, é o mesmo que tocar no X. O Adicionar e abrir outro também
   aqui; cada um avisa adicionado (com o nome) e a janela fica aberta, limpa; fechar depois só deles avisa fechou, porque a página em volta já soube
   de cada um (depoisDoOutro). */
const NOVOS = {
  despesa: [() => abrirLancamento(null, { tipo: 'despesa' }), ['lancamentos', 'recorrencias']],
  receita: [() => abrirLancamento(null, { tipo: 'receita' }), ['lancamentos', 'recorrencias']],
  aporte: [novoAporte, ['recorrencias', 'lancamentos']],
  investimento: [() => abrirInvestimento(null), ['investimentos']],
  fixo: [() => abrirLancamento(null, { tipo: 'despesa', repete: 'mensal' }), ['recorrencias', 'lancamentos']],
  banco: [() => abrirBanco(null), ['bancos']],
  beneficio: [() => abrirBeneficio(null), ['beneficios']],
  oportunidade: [() => abrirMeta(null), ['metas']],
  categoria: [() => abrirCategoria(null, 'despesa'), ['categorias']],
  horas: [() => abrirHoras(null), ['horas']],  // Só com o salário por hora pronto (o servidor também só oferece assim)
};
const temNovo = t => Object.prototype.hasOwnProperty.call(NOVOS, t) && (t !== 'horas' || estadoHoras().pronto);
export const JAN = { tipo: JANELA ? new URLSearchParams(location.search).get('novo') || '' : '', aberta: false, salvou: false, ids: null };
// o que cada lista tem agora (o nome do que for criado depois é o do que não estava aqui)
export const idsDasListas = () => Object.fromEntries(LISTAS_DESFAZER.map(k => [k, new Set((S.d[k] || []).map(x => x && x.id))]));
export function avisarFora(msg) {
  if (window.parent === window) return false;
  try { window.parent.postMessage(msg, location.origin); return true; } catch { return false; }
}
function abrirJanelaNovo() {
  const t = JAN.tipo;
  if (!temNovo(t)) { avisarFora({ novo: 'fechou', tipo: t, erro: 'tipo' }); return; }
  JAN.ids = idsDasListas();
  NOVOS[t][0]();
  JAN.aberta = true;
  requestAnimationFrame(() => avisarFora({ novo: 'pronto', tipo: t }));
}
// o nome do que foi criado: o último novo na primeira lista do tipo que tem um
export function nomeDoNovo() {
  for (const k of NOVOS[JAN.tipo][1]) {
    const novos = (S.d[k] || []).filter(x => x && !JAN.ids[k].has(x.id));
    const x = novos[novos.length - 1];
    if (x) return String(x.descricao || x.nome || x.ganha || (x.horas ? horasTxt(x.horas) + ' h' : '')).trim();
  }
  return '';
}
// a janela fechou (as sub-janelas voltam para ela e não contam): depois do que ainda está gravando, avisa uma vez
export function janelaFechou() {
  setTimeout(() => fila.then(() => {
    if (FOLHA || !JAN.aberta) return;
    JAN.aberta = false;
    const nome = JAN.salvou ? nomeDoNovo() : '';
    avisarFora(JAN.salvou ? Object.assign({ novo: 'salvo', tipo: JAN.tipo }, nome ? { nome } : {}) : { novo: 'fechou', tipo: JAN.tipo });
  }), 0);
}
// a ordem da página em volta (só dela e da mesma origem): fecha o que abriu por último, como o X (com a pergunta «Salvar as
// mudanças?» se mudou algo); com a pergunta aberta, fecha sem salvar, como o Voltar do PADROES.md
function janelaOrdem(e) {
  if (e.source !== window.parent || e.origin !== location.origin || !e.data || e.data.novo !== 'fechar') return;
  if (window.__selectSheet && window.__selectSheet.isOpen()) history.back();
  else if (SAIR) sairDaPergunta('descartar');
  else if (CAM) fecharCamera();
  else if (FOLHA && !guardaFolha()) fecharFolha(false, true);
}
if (JANELA) window.addEventListener('message', janelaOrdem);
if (!DEMO && !JANELA) caminhoDoHA(p => { ROTA_HA = p; irRotaHA(); });
// Só nos testes (tests/test_screen*.py abrem a página com window.GERENCIA_TESTE = true): qualquer função ou variável
// daqui de dentro pelo nome (GERENCIA_TESTE.totais, GERENCIA_TESTE.S, GERENCIA_TESTE.IAS = ...). No app, nada disso existe.
if (window.GERENCIA_TESTE === true) {
  const ler = nome => { try { return eval(nome); } catch { return undefined; } }; // eslint-disable-line no-eval
  window.GERENCIA_TESTE = new Proxy({}, {
    get: (_, k) => typeof k === 'string' && /^[A-Za-z_$][\w$]*$/.test(k) && k !== 'then' ? ler(k) : undefined,
    set: (_, k, v) => { if (/^[A-Za-z_$][\w$]*$/.test(k)) eval(`${k} = v`); return true; }, // eslint-disable-line no-eval
  });
}
iniciar();
// O Tab preso na janela de cima e as setas nas escolhas, no computador (o keyboard-keys.js, o mesmo em todos os apps). O Abrir tudo e o Fechar
// tudo; Nas janelas também, numa linha no alto
if (window.dobrarTudo) window.dobrarTudo.observar(document, { janelas: [{ janela: '.folha-corpo', topo: '.folha-cab', cabecas: '.dobra-c > [aria-expanded], .campo > .abre.ttl' }] });  // o botão no .folha-cab, antes do X
// Por um instante, as Configurações desenham os cartões de todas as abas, e o Abrir tudo e o Fechar tudo tocam em todos
document.addEventListener('dobrartudo-todas', (e) => { S.cfgTodas = !!e.detail.liga; render(); });
// Sem o ícone, a linha de baixo, a letra menor
if (window.semCorte) window.semCorte.observar(document, { botoes: '.seg > button, .btn, .chip' });
if (window.abaNova) window.abaNova.ligar(document); // A tela numa aba nova pelo botão do meio do mouse
if (window.appsDoSite) window.appsDoSite.ligar(document); // No site do CorrerIA, o nome do app no alto abre a lista de apps
// Os Últimos pedidos abertos continuam abertos quando a tela se desenha de novo (como o S.usoAberto do CorrerIA). Guarda só no toque do título: o
// que já nasce aberto também dispara o toggle, e ficava como se a pessoa tivesse aberto
document.addEventListener('click', ev => {
  const s = ev.target.closest && ev.target.closest('details > summary'), det = s && s.parentElement;
  if (!det || ev.defaultPrevented) return;
  const abre = !det.open;
  if (det.classList.contains('uso-onde')) S.usoOndeAberto = abre;
  else if (det.classList.contains('uso-ult')) S.usoAberto = abre;
  else if (det.classList.contains('ben-achados')) store.set('achados-aberto', abre);
});
if (window.tecladoComputador) window.tecladoComputador({ raiz: () => document, janelas: '#folhas .folha, .sair-caixa', grupos: '.chips, .seg, .imp-tiles, .escolhas, .cores, [role=radiogroup], [role=group]', adicionar: JANELA ? '' : '#nav [data-a="novo"]' });  // Na janela do CorrerIA, sem o F2
// O keyboard-keys.js (igual em todos os apps) abre pelo Conversar e, com uma janela aberta, deixa a tecla passar; aqui, com a Conversa por cima, o F3 fecha
// pelo mesmo caminho do X dela (o 'fechar' das ações)
document.addEventListener('keydown', ev => {
  if (ev.key !== 'F3' || ev.shiftKey || ev.ctrlKey || ev.altKey || ev.metaKey || ev.repeat || ev.defaultPrevented) return;
  if (!FOLHA || FOLHA.montar !== montarChat || SAIR || (window.__selectSheet && window.__selectSheet.isOpen())) return;
  ev.preventDefault();
  if (!guardaFolha()) fecharFolha(false, true);
});
