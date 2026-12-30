/* Desenhar a tela inteira e trocar de tela. */
import { stashes } from "../components/fields.js";
import { markAllTabs } from "../components/header.js";
import { $ } from "../components/icons.js";
import { renderNav } from "../components/nav.js";
import { applySearches } from "../components/search.js";
import { renderDialogWindow, selectionOf, voltarAoCampo } from "../components/window.js";
import { libraryScreen, categoriesScreen } from "../screens/categories.js";
import { marcarLendo, mosaicG, screenGr, chartsScreen, reportScreen } from "../screens/charts.js";
import { screenNow } from "../screens/home.js";
import { newsActive, configScreen, moreScreen, aboutScreen } from "../screens/more.js";
import { libraryOn } from "../screens/prices.js";
import { loadNews, researchScreen } from "../screens/research.js";
import { searchScreen, watchedScreen } from "../screens/search.js";
import { draw, keyed } from "../shared/lit.js";
import { ovSync } from "./navigation.js";
import { DIALOG, S, notify } from "./state.js";

export function render() {
  if (!S.e) return;
  if (S.tela === 'vistos' && !stashes()) S.tela = 'agora';  // Sem guardar o que foi concluído, não há o Concluídos
  if (S.tela === 'pesquisas' && !newsActive()) S.tela = 'mais';  // Sem as Novidades dos jogos, não há as Pesquisas da IA
  if (S.tela === 'biblioteca' && !libraryOn()) S.tela = 'mais';  // Sem loja ligada, não há a Biblioteca
  if (S.novSujo && !S.folha) { S.novSujo = false; loadNews(true); }  // abriu as novidades de um jogo: o Novo dele sai da lista
  document.body.dataset.screen = S.tela;
  const h = S.tela === 'pesquisas' ? researchScreen() : S.tela === 'biblioteca' ? libraryScreen() : S.tela === 'graficos' ? chartsScreen() : S.tela === 'relatorio' ? reportScreen() : S.tela === 'buscar' ? searchScreen() : S.tela === 'vistos' ? watchedScreen() : S.tela === 'mais' ? moreScreen() : S.tela === 'categorias' ? categoriesScreen() : S.tela === 'config' ? configScreen() : S.tela === 'sobre' ? aboutScreen() : screenNow();
  const app = $('#app');
  const focus = document.activeElement && app.contains(document.activeElement) ? document.activeElement.id : '';
  const sel = focus && selectionOf(document.activeElement);
  draw(keyed(S.tela, h), app);  // outra tela nasce de novo; na mesma, só o que mudou
  if (screenGr()) marcarLendo();
  mosaicG();
  const back = focus && document.getElementById(focus);  // Pelo id inteiro (o de uma pessoa tem ponto)
  if (back) voltarAoCampo(back, sel);
  renderNav();
  renderDialogWindow();
  markAllTabs(true);
  applySearches();
  ovSync();
  if (DIALOG) checkDialog();
}
/* A janela do CorrerIA fechou (o X, o Esc, a ordem fechar): «salvo» quando o título aberto por cima foi criado ali (o toque na capa põe em Quero ver
   e abre a ficha; fechar a ficha é o fim), senão «fechou» */
function checkDialog() {
  const J = DIALOG;
  if (!J.aberta || J.fim) return;
  if (J.criado && !S.e.titulos.some(t => t.id === J.criado.id)) J.criado = null;  // apagado ali mesmo: nada foi criado
  const didCreate = !!J.criado && S.folhas.length < J.criado.n;
  if (didCreate) { notify('salvo', { nome: J.criado.nome }); J.criado = null; }
  if (!S.folhas.length) { J.fim = true; if (!didCreate) notify('fechou'); }
}
// o Quero ver, o Já vi e a coleção inteira, na janela do CorrerIA: salvo (ele fecha a janela e diz «Salvo no OdisseIA»)
export const savedInDialog = name => { if (DIALOG && DIALOG.aberta && !DIALOG.fim) notify('salvo', { nome: name }); };
