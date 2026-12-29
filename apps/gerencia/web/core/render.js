/* Desenhar a tela inteira e trocar de tela. */
import { FALTA } from "../api/server.js";
import { aplicarCampos } from "../components/fields.js";
import { pintarLado, pintarNav } from "../components/nav.js";
import { BUSCA, MAIS_TELAS, aplicarBuscas, iaOn, maisAba, maisTela, temBusca } from "../components/search.js";
import { FOLHA, VOLTA, clearDecorations, iconesCampos, pintarFolha, setTELA_PEND } from "../components/sheet.js";
import { ajustarTextos, aplicarDobras, desenharGraficos } from "../components/tabs-and-folds.js";
import { carregarIA, carregarUso, usoVelho } from "../components/voice.js";
import { temCaixa } from "../helpers/cash-math.js";
import { telaCaixa } from "../screens/cash.js";
import { DESENHOS } from "../screens/charts.js";
import { verAvisos } from "../screens/goals.js";
import { telaInicio } from "../screens/home.js";
import { focoInvest, telaInvest } from "../screens/investments.js";
import { telaMais } from "../screens/more.js";
import { pintarRelatorio, relAba } from "../screens/report.js";
import { pedirBackups } from "../screens/settings-data.js";
import { CAM } from "../shared/camera.js";
import { holdPlace } from "../shared/hold-place.js";
import { desenhar, keyed } from "../shared/lit.js";
import { marcarAbas } from "../shared/tab-edges.js";
import { $, DEMO } from "./constants.js";
import { entraDe, setEntraDe } from "./events-input.js";
import { S, salvarUI } from "./state.js";
import { aplicarTema } from "./theme.js";

// a tela e a aba dela, e a que está desenhada
let paintedKey = '';
const pageKey = () => [S.ui.tab, maisTela(), S.ui.tab === 'caixa' && S.ui.cxModo, maisTela() === 'config' && maisAba(), maisTela() === 'relatorio' && relAba()].filter(Boolean).join('/');

export function render() {
  if (!S.d) return;
  aplicarTema();
  const telas = { inicio: telaInicio, caixa: telaCaixa, investimentos: telaInvest, mais: telaMais };
  if (S.lsel && !(S.ui.tab === 'caixa' && S.ui.cxModo === 'lista' && temCaixa())) S.lsel = null;
  if (maisTela() !== 'config') for (const k of Object.keys(BUSCA)) if (k !== 'mais-' + maisTela()) delete BUSCA[k];  // A busca é da tela de onde se saiu
  const foco = document.activeElement && document.activeElement.dataset && document.activeElement.dataset.ui;
  const pos = foco ? document.activeElement.selectionStart : null;
  DESENHOS.clear();
  const app = $('#app'), page = (telas[S.ui.tab] || telaInicio)(), key = pageKey(), focused = document.activeElement;
  clearDecorations(app);
  // o botão tocado sai com a tela dele: tirado com o foco, o navegador mede a página pela metade, e a rolagem guardada para o Voltar fica menor
  if (key !== paintedKey && focused && focused.matches('button, a') && app.contains(focused)) focused.blur();
  paintedKey = key;
  desenhar(keyed(key, page), app);  // outra tela nasce de novo; na mesma, só o que mudou
  aplicarDobras();
  aplicarCampos(app);
  iconesCampos(app);
  pintarNav();
  pintarLado();
  marcarTela();
  desenharGraficos();
  { const t = $('.mais-abas'), on = t && $('button.on', t); if (on) { const l = on.offsetLeft - 8, r = on.offsetLeft + on.offsetWidth + 8; if (l < t.scrollLeft) t.scrollLeft = l; else if (r > t.scrollLeft + t.clientWidth) t.scrollLeft = r - t.clientWidth; } }
  marcarAbas();
  ajustarTextos();
  requestAnimationFrame(ajustarTextos);
  // um pedido de cada vez: enquanto a resposta não chega, redesenhar Mais não pede de novo
  if (S.ui.tab === 'mais' && !S.ia && !S.iaPedido && !DEMO && iaOn() && !FALTA.has('ia')) carregarIA();
  // O Uso da IA dos Gráficos lê o mesmo uso das Configurações
  if ((maisTela() === 'graficos' || (maisTela() === 'config' && (maisAba() === 'integracoes' || temBusca('config')))) && usoVelho()) carregarUso();
  if (maisTela() === 'config' && (maisAba() === 'dados' || temBusca('config')) && !FALTA.has('backups')) pedirBackups();
  if (foco) { const el = $(`[data-ui="${foco}"]`); if (el && el !== document.activeElement) { el.focus(); try { el.setSelectionRange(pos, pos); } catch { /* ok */ } } }
  aplicarBuscas();
  focoInvest();
  pintarRelatorio();
  if (FOLHA) pintarFolha();
  if (maisTela() === 'beneficios') verAvisos();
}

// Uma tela de Mais ocupa uma entrada no histórico ({ tela }): o Voltar do celular (ou do navegador) volta para onde
// se estava, o menu (ou a aba do atalho que abriu a tela). Saindo da tela de outro jeito (‹ Mais, a barra de baixo,
// arrastar), a entrada dela é desfeita, para o Voltar seguinte não cair nela. As janelas (folhas) ficam por cima.
export let TELA_VISTA = '', TELA_DE = null;
export function setTELA_VISTA(v) { return (TELA_VISTA = v); }
export function setTELA_DE(v) { return (TELA_DE = v); }
// saiu sem ser pelo Voltar: a entrada da tela é desfeita, e o navegador poria na tela nova a rolagem de antes; aqui ela começa onde o irPara a pôs
let leaving = false, startOfPage = null;
export function keepStart() {
  const start = leaving && startOfPage;
  leaving = false;
  if (start) holdPlace(start);
}
export const histTela = () => { try { return (history.state && history.state.tela) || ''; } catch { return ''; } };
export function marcarTela() {
  if (FOLHA || CAM) return;
  if (VOLTA !== null) { setTELA_PEND(true); return; }  // o pushState antes do Voltar pendente: o Voltar o desfaria
  const agora = maisTela(), antes = TELA_VISTA;
  TELA_VISTA = agora;
  if (agora === antes) return;
  try {
    if (agora) { if (histTela()) history.replaceState({ tela: agora }, ''); else history.pushState({ tela: agora }, ''); }
    else if (histTela() === antes) { leaving = true; history.back(); }
  } catch { /* ok */ }
}
// um atalho para um quadro de Mais (Índices, Dicas...) abre a tela (e a aba de Configurações) onde ele está
export const MAIS_ANCORA = { indices: ['invest'], oportunidades: ['invest'], 'op-oport': ['config', 'opcoes'], 'op-ben': ['config', 'opcoes'], 'perda-bens': ['config', 'opcoes'], dicas: ['invest'], fixos: ['caixa'], categorias: ['categorias'], ia: ['config', 'integracoes'], energia: ['config', 'integracoes'], bens: ['config', 'integracoes'] };
export function irPara(tab, ancora, tela = '') {
  if (tela === 'relob') { S.ui.relAba = 'ob'; tela = 'relatorio'; }  // A aba Benefícios e oportunidades do Relatório
  const de = S.ui.tab, antes = maisTela(), toMenu = tab === 'mais' && !tela && !!antes && !TELA_DE;  // o ‹ Mais volta ao lugar do menu em que se tocou
  S.ui.tab = tab;
  S.ui.maisTela = tab === 'mais' && Object.keys(MAIS_TELAS).includes(tela) ? tela : '';
  const agora = maisTela();
  if (!agora) TELA_DE = null;
  else if (agora !== antes) TELA_DE = (antes || de === 'mais') ? null : de; // do menu (ou de outra tela de Mais), o Voltar vai ao menu
  salvarUI();
  render();
  if (entraDe) { // arrastou para o lado: a tela nova entra pelo lado para onde o dedo foi
    const d = entraDe;
    setEntraDe(0);
    const app = $('#app');
    if (app.animate && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      app.animate([{ opacity: 0, transform: `translateX(${d > 0 ? 40 : -40}px)` }, { opacity: 1, transform: 'none' }], { duration: 280, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
    }
  }
  const start = () => { const el = ancora && document.getElementById(ancora); if (el) el.scrollIntoView({ block: 'start' }); else window.scrollTo(0, 0); };
  startOfPage = toMenu ? null : start;
  start();
}
