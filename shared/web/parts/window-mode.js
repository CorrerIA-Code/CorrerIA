/* A janela de cadastro aberta pelo CorrerIA, sem o resto da tela. */
/* com ?novo=<tipo>&janela=1 (o Adicionar do CorrerIA, num quadro da mesma origem), só a janela de cadastro daquele tipo (abrirJanelaNovo). O Voltar
   é do CorrerIA, que tem a entrada dele: nada entra no histórico, da janela nem das de dentro, e o back daqui manda um popstate de mentira, que
   fecha a caixa de seleção (o select-sheet.js) sem sair da página. */
export const JANELA = new URLSearchParams(location.search).get('janela') === '1';
if (JANELA) {
  const h = window.history;
  h.pushState = h.replaceState = h.go = h.forward = () => {};
  h.back = () => { setTimeout(() => window.dispatchEvent(new PopStateEvent('popstate', { state: null })), 0); };
  document.documentElement.dataset.janela = '1';
}
