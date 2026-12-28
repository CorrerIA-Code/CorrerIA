/* Desenhar a tela inteira e trocar de tela. */
function render() {
  if (!S.d) return;
  aplicarTema();
  const telas = { inicio: telaInicio, caixa: telaCaixa, investimentos: telaInvest, mais: telaMais };
  if (S.lsel && !(S.ui.tab === 'caixa' && S.ui.cxModo === 'lista' && temCaixa())) S.lsel = null;
  if (maisTela() !== 'config') for (const k of Object.keys(BUSCA)) if (k !== 'mais-' + maisTela()) delete BUSCA[k];  // A busca é da tela de onde se saiu
  const foco = document.activeElement && document.activeElement.dataset && document.activeElement.dataset.ui;
  const pos = foco ? document.activeElement.selectionStart : null;
  DESENHOS.clear();
  $('#app').innerHTML = (telas[S.ui.tab] || telaInicio)();
  aplicarDobras();
  aplicarCampos($('#app'));
  iconesCampos($('#app'));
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
  if (foco) { const el = $(`[data-ui="${foco}"]`); if (el) { el.focus(); try { el.setSelectionRange(pos, pos); } catch { /* ok */ } } }
  aplicarBuscas();
  focoInvest();
  pintarRelatorio();
  if (FOLHA) pintarFolha();
  if (maisTela() === 'beneficios') verAvisos();
}

// Uma tela de Mais ocupa uma entrada no histórico ({ tela }): o Voltar do celular (ou do navegador) volta para onde
// se estava, o menu (ou a aba do atalho que abriu a tela). Saindo da tela de outro jeito (‹ Mais, a barra de baixo,
// arrastar), a entrada dela é desfeita, para o Voltar seguinte não cair nela. As janelas (folhas) ficam por cima.
let TELA_VISTA = '', TELA_DE = null;
const histTela = () => { try { return (history.state && history.state.tela) || ''; } catch { return ''; } };
function marcarTela() {
  if (FOLHA || CAM) return;
  if (VOLTA !== null) { TELA_PEND = true; return; }  // o pushState antes do Voltar pendente: o Voltar o desfaria
  const agora = maisTela(), antes = TELA_VISTA;
  TELA_VISTA = agora;
  if (agora === antes) return;
  try {
    if (agora) { if (histTela()) history.replaceState({ tela: agora }, ''); else history.pushState({ tela: agora }, ''); }
    else if (histTela() === antes) history.back();
  } catch { /* ok */ }
}
// um atalho para um quadro de Mais (Índices, Dicas...) abre a tela (e a aba de Configurações) onde ele está
const MAIS_ANCORA = { indices: ['invest'], oportunidades: ['invest'], 'op-oport': ['config', 'opcoes'], 'op-ben': ['config', 'opcoes'], 'perda-bens': ['config', 'opcoes'], dicas: ['invest'], fixos: ['caixa'], categorias: ['categorias'], ia: ['config', 'integracoes'], bens: ['config', 'integracoes'] };
function irPara(tab, ancora, tela = '') {
  if (tela === 'relob') { S.ui.relAba = 'ob'; tela = 'relatorio'; }  // A aba Benefícios e oportunidades do Relatório
  const de = S.ui.tab, antes = maisTela();
  S.ui.tab = tab;
  S.ui.maisTela = tab === 'mais' && Object.keys(MAIS_TELAS).includes(tela) ? tela : '';
  const agora = maisTela();
  if (!agora) TELA_DE = null;
  else if (agora !== antes) TELA_DE = (antes || de === 'mais') ? null : de; // do menu (ou de outra tela de Mais), o Voltar vai ao menu
  salvarUI();
  render();
  if (entraDe) { // arrastou para o lado: a tela nova entra pelo lado para onde o dedo foi
    const d = entraDe;
    entraDe = 0;
    const app = $('#app');
    if (app.animate && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      app.animate([{ opacity: 0, transform: `translateX(${d > 0 ? 40 : -40}px)` }, { opacity: 1, transform: 'none' }], { duration: 280, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
    }
  }
  if (ancora) { const el = document.getElementById(ancora); if (el) { el.scrollIntoView({ block: 'start' }); return; } }
  window.scrollTo(0, 0);
}
