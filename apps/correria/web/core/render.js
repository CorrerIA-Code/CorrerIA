/* Desenhar a tela inteira e trocar de tela. */
import { folhaAberta, refazer, setRefazer } from "../components/ai-card.js";
import { $ } from "../components/icons.js";
import { mosaico } from "../components/mosaic.js";
import { pintarLado } from "../components/nav.js";
import { lerNovas } from "../components/news-badge.js";
import { aplicarBuscas } from "../components/search.js";
import { pintarJanela } from "../components/window.js";
import { cabPainel, pintarAdd } from "../screens/add-menu.js";
import { telaAlexa } from "../screens/alexa.js";
import { telaQuadros } from "../screens/boards.js";
import { conversa } from "../screens/chat.js";
import { telaConversas } from "../screens/conversations.js";
import { telaEncomendas } from "../screens/find-things.js";
import { trilho } from "../screens/full-screen.js";
import { telaProcurar } from "../screens/gov-emails.js";
import { telaAgora } from "../screens/home.js";
import { sobre, telaMais } from "../screens/more.js";
import { telaProgramar } from "../screens/program.js";
import { radioScreen } from "../screens/radio.js";
import { markReading, telaRelatorio } from "../screens/report.js";
import { iaOn, telaEscolhaRonda } from "../screens/rounds-ask.js";
import { telaRondas } from "../screens/rounds.js";
import { telaCelular } from "../screens/settings-house.js";
import { opcoes } from "../screens/settings.js";
import { topicsScreen } from "../screens/followed-topics.js";
import { watchedPagesScreen } from "../screens/watched-pages.js";
import { telaAno } from "../screens/year.js";
import { ytDesenhar } from "../screens/youtube.js";
import { focoDe, teclado, voltarFoco } from "../shared/keep-focus.js";
import { desenhar, keyed } from "../shared/lit.js";
import { marcarAbas } from "../shared/tab-edges.js";
import { acertarHistorico } from "./navigation.js";
import { contarAoPainel, segurarFim } from "./panel-messages.js";
import { S, lateral } from "./state.js";
import { aplicarCor, fecharCartoes } from "./theme.js";

const SCREENS = {
  opcoes: e => opcoes(e), sobre: () => sobre(), rondas: e => telaRondas(e), 'ronda-editor': e => telaRondas(e), 'ronda-escolha': () => telaEscolhaRonda(), encomendas: () => telaEncomendas(), paginas: () => watchedPagesScreen(), assuntos: () => topicsScreen(),
  alexa: () => telaAlexa(), radio: () => radioScreen(), programar: () => telaProgramar(), celular: () => telaCelular(), procurar: e => telaProcurar(e), relatorio: () => telaRelatorio(), ano: () => telaAno(),
  quadros: e => telaQuadros(e), mais: () => telaMais(), agora: e => telaAgora(e, false), conversas: () => telaConversas(),
};
function screenMarkup(e) {
  if (S.cheia && !S.aberta) return cabPainel() ? '' : trilho();
  if (SCREENS[S.tela]) return SCREENS[S.tela](e);
  return !iaOn(e) ? telaAgora(e, true) : conversa(e);
}
// Só a tela, sem o histórico nem a rolagem do render: outra tela nasce de novo; a mesma só muda o que mudou. O editor da ronda é uma janela por cima
// das Rondas
export function drawScreen() {
  const name = S.cheia && !S.aberta ? 'trilho' : S.tela === 'ronda-editor' ? 'rondas' : document.body.dataset.tela;
  desenhar(keyed(name, screenMarkup(S.e)), $('#app'));
}
export function render() {
  const e = S.e;
  if (!e) return;
  setRefazer(folhaAberta());
  if (refazer) return;
  const focused = document.activeElement, ativo = focused && focused.id;
  const sel = ativo && 'selectionStart' in focused ? [focused.selectionStart, focused.selectionEnd] : null;
  // Editando as perguntas, a tela fica onde está (cada toque redesenha); ao abrir, o começo do Editar perguntas
  const rapAntes = document.querySelector('.ch-rapidas'), rapTopo = rapAntes ? rapAntes.scrollTop : 0, yAntes = window.scrollY;
  const comMsgs = () => !!document.querySelector('#ch-lista .ch-msg'), tinhaMsgs = comMsgs();
  if (!iaOn(e) && S.tela === 'conversas') S.tela = '';  // Sem a IA, não há conversas
  document.body.dataset.tela = S.tela || (iaOn(e) ? 'conversa' : 'agora');
  $('#app').toggleAttribute('data-no-cursor', !!S.cheia);  // Na Tela cheia, o cursor num campo ficaria com o que o leitor de código de barras lê
  acertarHistorico();
  document.body.classList.toggle('lado', lateral());
  pintarLado();
  aplicarCor();
  if (S.tela) $('#app').style.paddingBottom = '';
  const focoApp = !ativo && teclado() ? focoDe($('#app')) : null;  // Um botão com o foco do teclado continua com ele
  drawScreen();
  markReading();
  pintarJanela(e);  // A janela por cima da tela
  pintarAdd();  // O menu do Adicionar (fora do #app)
  aplicarBuscas();  // A busca rápida filtra o que acabou de ser desenhado
  if (focoApp && !document.querySelector('#janela') && document.activeElement !== focused) { if (focused.isConnected) focused.focus({ preventScroll: true }); else voltarFoco($('#app'), focoApp); }
  if (ativo) {
    const el = focused.isConnected ? focused : document.getElementById(ativo);  // a linha que mudou de lugar larga o foco
    if (el && el !== document.activeElement) el.focus();
    try { if (el && sel && sel[0] != null && (el.selectionStart !== sel[0] || el.selectionEnd !== sel[1])) el.setSelectionRange(sel[0], sel[1]); } catch { /* um campo sem cursor */ }
  }
  if (!S.tela && iaOn(e)) {
    // Enviado o texto, a caixa volta a uma linha (onde o navegador não ajusta a altura sozinho, quem ajusta é o input)
    const box = $('#ch-txt');
    if (box && !box.value) box.style.height = '';
    // O pé da Conversa cresce (a faixa da ronda, a escolha do cômodo, as perguntas prontas): a lista ganha o espaço dele, para a última mensagem não
    // ficar atrás
    const pe = document.querySelector('.ch-pe'), app = $('#app');
    app.style.paddingBottom = pe && getComputedStyle(pe).position === 'fixed' && pe.offsetHeight > 130 ? (pe.offsetHeight + 20) + 'px' : '';
    const ed = S.ch.editando && document.querySelector('.ch-ed'), rap = document.querySelector('.ch-rapidas');
    if (ed && S.ch.edTopo) {  // acabou de abrir: o começo dele
      S.ch.edTopo = false;
      if (rap && rap.contains(ed)) rap.scrollTop = 0;
      else {  // embaixo do alto da tela, que fica parado
        const cab = document.querySelector('#app > .cab'), alto = cab && getComputedStyle(cab).position === 'sticky' ? cab.getBoundingClientRect().bottom : 0;
        window.scrollTo(0, Math.max(0, ed.getBoundingClientRect().top + window.scrollY - alto - 12));
      }
    } else if (ed) {  // editando: fica onde estava
      if (rap) rap.scrollTop = rapTopo;
      window.scrollTo(0, yAntes);
    } else if (!comMsgs()) {
      // Sem mensagens, o começo: num celular pequeno, a tela ia para o fim das perguntas prontas, com a saudação e os avisos do alto fora da vista
      window.scrollTo(0, tinhaMsgs ? 0 : yAntes);
    } else {
      window.scrollTo(0, document.body.scrollHeight);
      const l = cabPainel() && $('#ch-lista');  // No lugar da folha, a lista rola dentro do quadro
      if (l) segurarFim(l);
    }
  }
  contarAoPainel();
  lerNovas();
  if (S.cheia) ytDesenhar();  // A Conversa abriu ou recolheu: o YouTube divide o lugar ou fica com ele
  // as abas não cabem num celular estreito e rolam para o lado: a escolhida fica à vista (a tela é redesenhada)
  const aba = document.querySelector('.abas .on');
  if (aba && aba.parentElement) {
    const nav = aba.parentElement, x = aba.offsetLeft - nav.offsetLeft;
    if (x < nav.scrollLeft || x + aba.offsetWidth > nav.scrollLeft + nav.clientWidth) nav.scrollLeft = Math.max(0, x - (nav.clientWidth - aba.offsetWidth) / 2);
  }
  marcarAbas();
  fecharCartoes($('#app'));
  mosaico();  // Os Gráficos no computador
}
