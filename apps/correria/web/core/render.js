/* Desenhar a tela inteira e trocar de tela. */
import { openSheet, redo, setRedo } from "../components/ai-card.js";
import { $ } from "../components/icons.js";
import { mosaic } from "../components/mosaic.js";
import { paintSide } from "../components/nav.js";
import { readNew } from "../components/news-badge.js";
import { applySearches } from "../components/search.js";
import { renderDialogWindow } from "../components/window.js";
import { panelHdr, renderAdd } from "../screens/add-menu.js";
import { alexaScreen } from "../screens/alexa.js";
import { boardsScreen } from "../screens/boards.js";
import { conversation } from "../screens/chat.js";
import { conversationsScreen } from "../screens/conversations.js";
import { parcelsScreen } from "../screens/find-things.js";
import { rail } from "../screens/full-screen.js";
import { findScreen } from "../screens/gov-emails.js";
import { arriveCharts, screenNow } from "../screens/home.js";
import { aboutMore, moreScreen } from "../screens/more.js";
import { scheduleScreen } from "../screens/program.js";
import { radioScreen } from "../screens/radio.js";
import { markReading, reportScreen } from "../screens/report.js";
import { iaOn, roundChoiceScreen } from "../screens/rounds-ask.js";
import { roundsScreen } from "../screens/rounds.js";
import { phoneScreen } from "../screens/settings-house.js";
import { options } from "../screens/settings.js";
import { topicsScreen } from "../screens/followed-topics.js";
import { watchedPagesScreen } from "../screens/watched-pages.js";
import { yearScreen } from "../screens/year.js";
import { ytDraw } from "../screens/youtube.js";
import { watchEnds } from "../screens/chat-pages.js";
import { focusOf, keyboard, returnFocus } from "../shared/keep-focus.js";
import { draw, keyed } from "../shared/lit.js";
import { markAllTabs } from "../shared/tab-edges.js";
import { fixHistory } from "./navigation.js";
import { reportToPanel, holdEnd } from "./panel-messages.js";
import { S, lateral } from "./state.js";
import { applyColor, closeCards } from "./theme.js";

const SCREENS = {
  opcoes: e => options(e), sobre: () => aboutMore(), rondas: e => roundsScreen(e), 'ronda-editor': e => roundsScreen(e), 'ronda-escolha': () => roundChoiceScreen(), encomendas: () => parcelsScreen(), paginas: () => watchedPagesScreen(), assuntos: () => topicsScreen(),
  alexa: () => alexaScreen(), radio: () => radioScreen(), programar: () => scheduleScreen(), celular: () => phoneScreen(), procurar: e => findScreen(e), relatorio: () => reportScreen(), ano: () => yearScreen(),
  quadros: e => boardsScreen(e), mais: () => moreScreen(), agora: e => screenNow(e, false), conversas: () => conversationsScreen(),
};
function screenMarkup(e) {
  if (S.cheia && !S.aberta) return panelHdr() ? '' : rail();
  if (SCREENS[S.tela]) return SCREENS[S.tela](e);
  return !iaOn(e) ? screenNow(e, true) : conversation(e);
}
// Só a tela, sem o histórico nem a rolagem do render: outra tela nasce de novo; a mesma só muda o que mudou. O editor da ronda é uma janela por cima
// das Rondas
export function drawScreen() {
  const name = S.cheia && !S.aberta ? 'trilho' : S.tela === 'ronda-editor' ? 'rondas' : document.body.dataset.screen;
  draw(keyed(name, screenMarkup(S.e)), $('#app'));
}
export function render() {
  const e = S.e;
  if (!e) return;
  setRedo(openSheet());
  if (redo) return;
  const focused = document.activeElement, active = focused && focused.id;
  const sel = active && 'selectionStart' in focused ? [focused.selectionStart, focused.selectionEnd] : null;
  // Editando as perguntas, a tela fica onde está (cada toque redesenha); ao abrir, o começo do Editar perguntas
  const rapBefore = document.querySelector('.ch-quick'), rapTop = rapBefore ? rapBefore.scrollTop : 0, yBefore = window.scrollY;
  const withMsgs = () => !!document.querySelector('#ch-lista .ch-msg'), hadMsgs = withMsgs();
  if (!iaOn(e) && S.tela === 'conversas') S.tela = '';  // Sem a IA, não há conversas
  if (!iaOn(e) && S.cheia && S.aberta && !S.tela) { S.aberta = false; document.body.classList.add('collapsed'); }  // Sem a Conversa, ao lado do painel só fica a Rádio
  document.body.dataset.screen = S.tela || (iaOn(e) ? 'conversa' : 'agora');
  arriveCharts();
  $('#app').toggleAttribute('data-no-cursor', !!S.cheia);  // Na Tela cheia, o cursor num campo ficaria com o que o leitor de código de barras lê
  fixHistory();
  document.body.classList.toggle('sidebar', lateral());
  paintSide();
  applyColor();
  if (S.tela) $('#app').style.paddingBottom = '';
  const appFocus = !active && keyboard() ? focusOf($('#app')) : null;  // Um botão com o foco do teclado continua com ele
  drawScreen();
  markReading();
  renderDialogWindow(e);  // A janela por cima da tela
  renderAdd();  // O menu do Adicionar (fora do #app)
  applySearches();  // A busca rápida filtra o que acabou de ser desenhado
  if (appFocus && !document.querySelector('#window') && document.activeElement !== focused) { if (focused.isConnected) focused.focus({ preventScroll: true }); else returnFocus($('#app'), appFocus); }
  if (active) {
    const el = focused.isConnected ? focused : document.getElementById(active);  // a linha que mudou de lugar larga o foco
    if (el && el !== document.activeElement) el.focus();
    try { if (el && sel && sel[0] != null && (el.selectionStart !== sel[0] || el.selectionEnd !== sel[1])) el.setSelectionRange(sel[0], sel[1]); } catch { /* um campo sem cursor */ }
  }
  if (!S.tela && iaOn(e)) {
    // Enviado o texto, a caixa volta a uma linha (onde o navegador não ajusta a altura sozinho, quem ajusta é o input)
    const box = $('#ch-txt');
    if (box && !box.value) box.style.height = '';
    // O pé da Conversa cresce (a faixa da ronda, a escolha do cômodo, as perguntas prontas): a lista ganha o espaço dele, para a última mensagem não
    // ficar atrás
    const foot = document.querySelector('.ch-footer'), app = $('#app');
    app.style.paddingBottom = foot && getComputedStyle(foot).position === 'fixed' && foot.offsetHeight > 130 ? (foot.offsetHeight + 20) + 'px' : '';
    const ed = S.ch.editando && document.querySelector('.ch-ed'), rap = document.querySelector('.ch-quick');
    if (ed && S.ch.edTopo) {  // acabou de abrir: o começo dele
      S.ch.edTopo = false;
      if (rap && rap.contains(ed)) rap.scrollTop = 0;
      else {  // embaixo do alto da tela, que fica parado
        const hdr = document.querySelector('#app > .header'), topEdge = hdr && getComputedStyle(hdr).position === 'sticky' ? hdr.getBoundingClientRect().bottom : 0;
        window.scrollTo(0, Math.max(0, ed.getBoundingClientRect().top + window.scrollY - topEdge - 12));
      }
    } else if (ed) {  // editando: fica onde estava
      if (rap) rap.scrollTop = rapTop;
      window.scrollTo(0, yBefore);
    } else if (!withMsgs()) {
      // Sem mensagens, o começo: num celular pequeno, a tela ia para o fim das perguntas prontas, com a saudação e os avisos do alto fora da vista
      window.scrollTo(0, hadMsgs ? 0 : yBefore);
    } else {
      window.scrollTo(0, document.body.scrollHeight);
      const l = panelHdr() && $('#ch-lista');  // No lugar da folha, a lista rola dentro do quadro
      if (l) holdEnd(l);
    }
  }
  reportToPanel();
  readNew();
  if (S.cheia) ytDraw();  // A Conversa abriu ou recolheu: o YouTube divide o lugar ou fica com ele
  // as abas não cabem num celular estreito e rolam para o lado: a escolhida fica à vista (a tela é redesenhada)
  const tab = document.querySelector('.tab-row .on');
  if (tab && tab.parentElement) {
    const nav = tab.parentElement, x = tab.offsetLeft - nav.offsetLeft;
    if (x < nav.scrollLeft || x + tab.offsetWidth > nav.scrollLeft + nav.clientWidth) nav.scrollLeft = Math.max(0, x - (nav.clientWidth - tab.offsetWidth) / 2);
  }
  markAllTabs();
  closeCards($('#app'));
  mosaic();  // Os Gráficos no computador
  watchEnds();
}
