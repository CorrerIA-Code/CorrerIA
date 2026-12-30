/* Abrir uma tela, o Voltar e o histórico do navegador. */
import { api } from "../api/server.js";
import { closeCamera } from "../components/camera.js";
import { WAS_MISSING, came } from "../components/news-badge.js";
import { stopSpeech } from "../components/voice.js";
import { discardEditor, editorChanged } from "../components/window.js";
import { menuChanged, requestCloseNew } from "../screens/add-menu.js";
import { stopAlexa } from "../screens/alexa.js";
import { loadAlexa } from "../screens/external-mcps.js";
import { YT, setBackInFull } from "../screens/full-screen.js";
import { loadPackages } from "../screens/gov-emails.js";
import { loadProg } from "../screens/program.js";
import { loadPhone } from "../screens/settings-house.js";
import { loadRounds } from "../screens/settings-messages.js";
import { loadTopics } from "../screens/followed-topics.js";
import { loadWatchedPages } from "../screens/watched-pages.js";
import { ytWide } from "../screens/youtube.js";
import { showConversation } from "../screens/chat-pages.js";
import { CAM } from "../shared/camera.js";
import { html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { render } from "./render.js";
import { S } from "./state.js";

/* ---------- telas: as Opções e o Sobre ocupam uma entrada no histórico cada (o Voltar do celular volta um passo) */
export function openScreen(t) {
  if (S.tela === t) return;
  stopSpeech(); stopAlexa();
  S.busca = {}; S.convAchadas = null;  // A busca rápida é da tela de onde se saiu
  S.outro = {}; S.num = {};  // O Outro que não foi salvo também
  S.dadosPedidos = false; S.gBlocosPedidos = false; S.saiuPedido = false; S.despPedido = false; S.caixasPedidas = false;
  // A Conversa abre sempre no chat: o que ficou aberto nela (perguntas prontas, Editar perguntas, o menu do clipe) fecha ao sair
  if (t || S.tela === 'ronda-escolha') Object.assign(S.ch, { rondas: null, rapidas: false, editando: null, menu: false });
  S.tela = t;
  // o que a tela nova já abre por cima (a escolha da ronda, vindo do Começar) vai na mesma entrada: um Voltar só. A entrada do painel que
  // acabou de fechar vira a da tela nova (senão sobrava uma entrada vazia no caminho da volta)
  const newItem = { tela: t, ...(S.cheia ? { cheia: 1 } : {}), ...(hasPanel() ? { painel: 1 } : {}) };
  if (history.state && history.state.painel && !hasPanel()) history.replaceState(newItem, '');
  else history.pushState(newItem, '');
  window.scrollTo(0, 0);
  render();
}
/* Tudo que abre por cima da tela (a escolha da ronda, o menu do clipe, uma confirmação) ocupa uma entrada do histórico enquanto está
   aberto: o Voltar do celular fecha isso, em vez de sair do app. A cada render o histórico é acertado: abriu, entra a entrada; fechou
   pelo botão, ela sai. */
let GOING_BACK = false;
let SKIP = false;  // O history.forward que o próprio app pediu (a pergunta de sair sem salvar)
// O Falar ouvindo (ou entendendo) também ocupa uma entrada; o Voltar para a gravação e joga fora o que foi gravado
const isRecording = () => ['abrindo', 'ouvindo', 'entendendo'].includes(S.ch.fala);
const hasPanel = () => !!((!S.tela && (S.ch.rondas || S.ch.rapidas || S.ch.editando || S.ch.menu)) || S.confirma || S.janela || (S.qd && S.tela === 'quadros') || isRecording() || !!S.add || !!S.novo);
function closeAllPanels() {
  if (isRecording()) stopSpeech();
  Object.assign(S.ch, { rondas: null, rapidas: false, editando: null, menu: false });
  S.confirma = ''; S.importar = null; S.janela = null; S.qd = null; S.chg = null;
  S.add = null;  // O menu do Adicionar (a janela do app decide sozinha: o popstate manda o fechar)
}
export function fixHistory() {
  // No meio do history.forward que o próprio app pediu, nada: a entrada de agora ainda é a de baixo, e uma posta sem um toque o Chrome pula no
  // Voltar seguinte. O popstate do forward desenha de novo e acerta
  if (SKIP) return;
  const st = history.state || {};
  if (hasPanel() && !st.painel) history.pushState({ ...st, painel: 1 }, '');
  else if (!hasPanel() && st.painel && !GOING_BACK) {
    // fechou pelo botão: a entrada sai, mas só depois deste toque, porque ele pode abrir outra coisa com a entrada dela
    // (a câmera, uma tela): aí a de cima fica, e esta sai quando se voltar a ela
    GOING_BACK = true;
    setTimeout(() => {
      if (!hasPanel() && history.state && history.state.painel) history.back();
      else GOING_BACK = false;
    }, 0);
  }
}
export function goBack() {
  // Com um painel aberto por cima da tela, a entrada dele sai junto
  if (S.tela && history.state && history.state.tela) {
    const n = history.state.painel && history.state.tela === S.tela ? 2 : 1;
    if (n === 2) closeAllPanels();
    history.go(-n);
  } else { S.tela = ''; render(); }
}
window.addEventListener('popstate', () => {
  if (SKIP) { SKIP = false; render(); return; }  // de volta à entrada do editor: a pergunta aparece (ou some)
  // O Voltar com a janela de um app aberta: a entrada dela volta (o app pode perguntar se salva) e o app decide; com a pergunta aberta, o Voltar
  // seguinte manda o fechar de novo e o app fecha sem salvar
  if (S.novo && !GOING_BACK && !(history.state && history.state.painel)) {
    SKIP = true;
    history.forward();
    setTimeout(() => { if (SKIP) { SKIP = false; render(); } }, 800);
    requestCloseNew();
    return;
  }
  // Com a Prévia do quadro aberta, o Voltar fecha só ela (a entrada do editor volta, como na pergunta de salvar)
  if (S.qdVer && S.qd && !GOING_BACK && !(history.state && history.state.painel)) {
    S.qdVer = false;
    SKIP = true;
    history.forward();
    setTimeout(() => { if (SKIP) { SKIP = false; render(); } }, 800);
    return;
  }
  const st0 = history.state || {};
  if (!GOING_BACK && editorChanged() && (S.tela === 'ronda-editor' ? st0.tela !== 'ronda-editor' : !st0.painel)) {
    // Saiu do editor com mudanças: volta para a entrada dele e pergunta; com a pergunta aberta, o Voltar fecha o editor sem salvar
    if (S.sair) { discardEditor(); return; }
    SKIP = true;
    S.sair = true;
    history.forward();
    setTimeout(() => { if (SKIP) { SKIP = false; render(); } }, 800);
    return;
  }
  const myOne = GOING_BACK;  // o Voltar que o próprio app pediu (a entrada de um painel já fechado) não fecha o que abriu depois
  GOING_BACK = false;
  if (!myOne && S.add && !(history.state && history.state.painel)) {
    // O Voltar com só o menu do Adicionar aberto fecha o menu, sem desenhar a tela (a Conversa fica onde estava)
    S.add = null;
    const st = history.state || {};
    if (!hasPanel() && (st.tela || '') === S.tela && !(CAM && !st.cam) && !(S.cheia && !st.cheia)) { menuChanged(); return; }
  }
  if (!myOne && !(history.state && history.state.painel) && hasPanel()) closeAllPanels();  // o Voltar do celular fecha o que estava aberto por cima
  if (CAM && !(history.state && history.state.cam)) { closeCamera(true); return; }  // o Voltar do celular fecha a câmera
  if (YT.amplo && !(history.state && history.state.ytAmplo)) { ytWide(false, true); return; }  // E volta do Ampliar
  // O Voltar fica na Tela cheia (a entrada dela volta); sair é pelo Esc e pelo Sair da tela cheia
  if (S.cheia && !(history.state && history.state.cheia)) { setBackInFull(Date.now()); history.pushState({ ...(history.state || {}), cheia: 1 }, ''); return; }
  const before = S.tela;
  S.tela = (history.state && history.state.tela) || '';
  // Saindo da escolha da ronda pelo Voltar, a escolha acaba (e o botão das Rondas apaga)
  if (before === 'ronda-escolha' && S.tela !== 'ronda-escolha') S.ch.rondas = null;
  window.scrollTo(0, 0);
  render();
  if (S.tela === 'rondas' && !S.rondas) loadRounds();
  if (S.tela === 'encomendas' && !S.enc) loadPackages();
  if (S.tela === 'paginas' && !S.pages) loadWatchedPages();
  if (S.tela === 'assuntos' && !S.topics) loadTopics();
  if (S.tela === 'alexa' && !S.alexa) loadAlexa();
  if (S.tela === 'programar') loadProg();
  if (S.tela === 'celular' && !S.cel && !WAS_MISSING.celular) loadPhone();
  if (S.tela === 'ronda-editor' && !S.ed) { S.tela = 'rondas'; render(); }
  if (S.tela === 'ronda-escolha' && !S.ch.rondas) { S.tela = ''; render(); }  // a escolha não volta pelo Avançar do navegador
  if (!S.tela) S.rondaDaConversa = false;
});
export function loadConversation(how = f => f()) {  // como: o noScrollDown, na leitura que a tela faz sozinha
  return api.conversa().then(r => { came('conversa'); showConversation(r); S.ch.pessoa = r.pessoa || ''; S.ch.ola = r.ola || ''; S.ch.ronda = (r.ronda && r.ronda.ativa) || null; S.ch.rondaFeitos = (r.ronda && r.ronda.feitos) || []; how(render); })
    .catch(err => { S.ch.msgs = S.ch.msgs || []; WAS_MISSING.conversa = err; if (S.ch.msgs.length) toast(err.message); how(render); });
}
/* As Rondas dentro da Conversa. O botão no alto abre a escolha (a ronda e o cômodo); em andamento, a faixa em cima da caixa diz a etapa
   e tem Voltar, Próxima e Sair. Cada etapa chega como uma mensagem da IA, que leu o app e faz a pergunta. */
export const nBehind = e => ((e.rondas || {}).atrasados || []).length;
// O número no lugar do ponto, no menu, no botão de cima e no cartão de cada ronda atrasada
export const nBehindB = n => n ? html`<span class="n-behind" aria-hidden="true">${n > 99 ? '99+' : n}</span>` : '';
