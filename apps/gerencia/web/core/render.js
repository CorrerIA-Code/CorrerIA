/* Desenhar a tela inteira e trocar de tela. */
import { MISSING } from "../api/server.js";
import { applyFields } from "../components/fields.js";
import { paintSide, renderNav } from "../components/nav.js";
import { SEARCHES, MORE_SCREENS, applySearches, iaOn, moreTab, moreSection, hasSearch } from "../components/search.js";
import { TOP_SHEET, RETURN, clearDecorations, fieldIcons, renderSheet, setSCREENPEND } from "../components/sheet.js";
import { adjustTexts, applyFolds, drawCharts } from "../components/tabs-and-folds.js";
import { loadIA, loadUsage, staleUsage } from "../components/voice.js";
import { hasBox } from "../helpers/cash-math.js";
import { cashScreen } from "../screens/cash.js";
import { DRAWINGS } from "../screens/charts.js";
import { viewNotices } from "../screens/goals.js";
import { startScreen } from "../screens/home.js";
import { investFocus, investScreen } from "../screens/investments.js";
import { moreScreen } from "../screens/more.js";
import { drawReport, relTab } from "../screens/report.js";
import { requestBackups } from "../screens/settings-data.js";
import { CAM } from "../shared/camera.js";
import { holdPlace } from "../shared/hold-place.js";
import { draw, keyed } from "../shared/lit.js";
import { markAllTabs } from "../shared/tab-edges.js";
import { $, DEMO } from "./constants.js";
import { comesInFrom, setJoinsFrom } from "./events-input.js";
import { S, saveUI } from "./state.js";
import { applyTheme } from "./theme.js";

// a tela e a aba dela, e a que está desenhada
let paintedKey = '';
const pageKey = () => [S.ui.tab, moreSection(), S.ui.tab === 'caixa' && S.ui.cxModo, moreSection() === 'config' && moreTab(), moreSection() === 'relatorio' && relTab()].filter(Boolean).join('/');

export function render() {
  if (!S.d) return;
  applyTheme();
  const screenList = { inicio: startScreen, caixa: cashScreen, investimentos: investScreen, mais: moreScreen };
  if (S.lsel && !(S.ui.tab === 'caixa' && S.ui.cxModo === 'lista' && hasBox())) S.lsel = null;
  if (moreSection() !== 'config') for (const k of Object.keys(SEARCHES)) if (k !== 'mais-' + moreSection()) delete SEARCHES[k];  // A busca é da tela de onde se saiu
  const focus = document.activeElement && document.activeElement.dataset && document.activeElement.dataset.ui;
  const pos = focus ? document.activeElement.selectionStart : null;
  DRAWINGS.clear();
  const app = $('#app'), page = (screenList[S.ui.tab] || startScreen)(), key = pageKey(), focused = document.activeElement;
  clearDecorations(app);
  // o botão tocado sai com a tela dele: tirado com o foco, o navegador mede a página pela metade, e a rolagem guardada para o Voltar fica menor
  if (key !== paintedKey && focused && focused.matches('button, a') && app.contains(focused)) focused.blur();
  paintedKey = key;
  draw(keyed(key, page), app);  // outra tela nasce de novo; na mesma, só o que mudou
  applyFolds();
  applyFields(app);
  fieldIcons(app);
  renderNav();
  paintSide();
  markScreen();
  drawCharts();
  { const t = $('.more-tab-row'), on = t && $('button.on', t); if (on) { const l = on.offsetLeft - 8, r = on.offsetLeft + on.offsetWidth + 8; if (l < t.scrollLeft) t.scrollLeft = l; else if (r > t.scrollLeft + t.clientWidth) t.scrollLeft = r - t.clientWidth; } }
  markAllTabs();
  adjustTexts();
  requestAnimationFrame(adjustTexts);
  // um pedido de cada vez: enquanto a resposta não chega, redesenhar Mais não pede de novo
  if (S.ui.tab === 'mais' && !S.ia && !S.iaPedido && !DEMO && iaOn() && !MISSING.has('ia')) loadIA();
  // O Uso da IA dos Gráficos lê o mesmo uso das Configurações
  if ((moreSection() === 'graficos' || (moreSection() === 'config' && (moreTab() === 'integracoes' || hasSearch('config')))) && staleUsage()) loadUsage();
  if (moreSection() === 'config' && (moreTab() === 'dados' || hasSearch('config')) && !MISSING.has('backups')) requestBackups();
  if (focus) { const el = $(`[data-ui="${focus}"]`); if (el && el !== document.activeElement) { el.focus(); try { el.setSelectionRange(pos, pos); } catch { /* ok */ } } }
  applySearches();
  investFocus();
  drawReport();
  if (TOP_SHEET) renderSheet();
  if (moreSection() === 'beneficios') viewNotices();
}

// Uma tela de Mais ocupa uma entrada no histórico ({ tela }): o Voltar do celular (ou do navegador) volta para onde
// se estava, o menu (ou a aba do atalho que abriu a tela). Saindo da tela de outro jeito (‹ Mais, a barra de baixo,
// arrastar), a entrada dela é desfeita, para o Voltar seguinte não cair nela. As janelas (folhas) ficam por cima.
export let SCREEN_VIEW = '', SCREEN_OF = null;
export function setSCREENVIEW(v) { return (SCREEN_VIEW = v); }
export function setSCREENOF(v) { return (SCREEN_OF = v); }
// saiu sem ser pelo Voltar: a entrada da tela é desfeita, e o navegador poria na tela nova a rolagem de antes; aqui ela começa onde o goTo a pôs
let leaving = false, startOfPage = null;
// onde a pessoa estava ao abrir a tela de Mais: pelo Voltar ela volta para lá. O navegador, sozinho, erra o lugar quando algo acima muda de altura
let leftAt = 0;
export function keepStart() {
  const start = leaving && startOfPage, isBack = leaving || (!!SCREEN_VIEW && !histScreen());
  leaving = false;
  if (start) holdPlace(start);
  else if (isBack) { const y = leftAt; holdPlace(() => window.scrollTo(0, y)); }
}
export const histScreen = () => { try { return (history.state && history.state.tela) || ''; } catch { return ''; } };
export function markScreen() {
  if (TOP_SHEET || CAM) return;
  if (RETURN !== null) { setSCREENPEND(true); return; }  // o pushState antes do Voltar pendente: o Voltar o desfaria
  const now = moreSection(), before = SCREEN_VIEW;
  SCREEN_VIEW = now;
  if (now === before) return;
  try {
    if (now) { if (histScreen()) history.replaceState({ tela: now }, ''); else history.pushState({ tela: now }, ''); }
    else if (histScreen() === before) { leaving = true; history.back(); }
  } catch { /* ok */ }
}
// um atalho para um quadro de Mais (Índices, Dicas...) abre a tela (e a aba de Configurações) onde ele está
export const MORE_ANCHOR = { indices: ['invest'], oportunidades: ['invest'], 'op-oport': ['config', 'opcoes'], 'op-ben': ['config', 'opcoes'], 'perda-bens': ['config', 'opcoes'], dicas: ['invest'], fixos: ['caixa'], categorias: ['categorias'], ia: ['config', 'integracoes'], energia: ['config', 'integracoes'], bens: ['config', 'integracoes'] };
export function goTo(tab, anchor, screen = '') {
  if (screen === 'relob') { S.ui.relAba = 'ob'; screen = 'relatorio'; }  // A aba Benefícios e oportunidades do Relatório
  const src = S.ui.tab, before = moreSection(), toMenu = tab === 'mais' && !screen && !!before && !SCREEN_OF;  // o ‹ Mais volta ao lugar do menu em que se tocou
  if (!before) leftAt = window.scrollY;
  S.ui.tab = tab;
  S.ui.maisTela = tab === 'mais' && Object.keys(MORE_SCREENS).includes(screen) ? screen : '';
  const now = moreSection();
  if (!now) SCREEN_OF = null;
  else if (now !== before) SCREEN_OF = (before || src === 'mais') ? null : src; // do menu (ou de outra tela de Mais), o Voltar vai ao menu
  saveUI();
  render();
  if (comesInFrom) { // arrastou para o lado: a tela nova entra pelo lado para onde o dedo foi
    const d = comesInFrom;
    setJoinsFrom(0);
    const app = $('#app');
    if (app.animate && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      app.animate([{ opacity: 0, transform: `translateX(${d > 0 ? 40 : -40}px)` }, { opacity: 1, transform: 'none' }], { duration: 280, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
    }
  }
  const start = () => { const el = anchor && document.getElementById(anchor); if (el) el.scrollIntoView({ block: 'start' }); else window.scrollTo(0, 0); };
  startOfPage = toMenu ? null : start;
  start();
}
