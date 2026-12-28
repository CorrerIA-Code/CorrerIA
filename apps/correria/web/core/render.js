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
import { telaRelatorio } from "../screens/report.js";
import { iaOn, telaEscolhaRonda } from "../screens/rounds-ask.js";
import { telaRondas } from "../screens/rounds.js";
import { telaCelular } from "../screens/settings-house.js";
import { opcoes } from "../screens/settings.js";
import { telaAno } from "../screens/year.js";
import { ytDesenhar } from "../screens/youtube.js";
import { focoDe, teclado, voltarFoco } from "../shared/keep-focus.js";
import { marcarAbas } from "../shared/tab-edges.js";
import { acertarHistorico } from "./navigation.js";
import { contarAoPainel, segurarFim } from "./panel-messages.js";
import { S, lateral } from "./state.js";
import { aplicarCor, fecharCartoes } from "./theme.js";

export function render() {
  const e = S.e;
  if (!e) return;
  setRefazer(folhaAberta());
  if (refazer) return;
  const ativo = document.activeElement && document.activeElement.id;
  const sel = ativo && 'selectionStart' in document.activeElement ? [document.activeElement.selectionStart, document.activeElement.selectionEnd] : null;
  // Editando as perguntas, a tela fica onde está (cada toque redesenha); ao abrir, o começo do Editar perguntas
  const rapAntes = document.querySelector('.ch-rapidas'), rapTopo = rapAntes ? rapAntes.scrollTop : 0, yAntes = window.scrollY;
  const comMsgs = () => !!document.querySelector('#ch-lista .ch-msg'), tinhaMsgs = comMsgs();
  if (!iaOn(e) && S.tela === 'conversas') S.tela = '';  // Sem a IA, não há conversas
  document.body.dataset.tela = S.tela || (iaOn(e) ? 'conversa' : 'agora');
  acertarHistorico();
  document.body.classList.toggle('lado', lateral());
  pintarLado();
  aplicarCor();
  if (S.tela) $('#app').style.paddingBottom = '';
  const focoApp = !ativo && teclado() ? focoDe($('#app')) : null;  // Um botão com o foco do teclado continua com ele
  $('#app').innerHTML = S.cheia && !S.aberta ? (cabPainel() ? '' : trilho()) : S.tela === 'opcoes' ? opcoes(e) : S.tela === 'sobre' ? sobre(e) : S.tela === 'rondas' ? telaRondas(e) : S.tela === 'encomendas' ? telaEncomendas() : S.tela === 'alexa' ? telaAlexa() : S.tela === 'programar' ? telaProgramar() : S.tela === 'celular' ? telaCelular() : S.tela === 'procurar' ? telaProcurar(e) : S.tela === 'relatorio' ? telaRelatorio() : S.tela === 'ano' ? telaAno() : S.tela === 'quadros' ? telaQuadros(e) : S.tela === 'ronda-escolha' ? telaEscolhaRonda() : S.tela === 'ronda-editor' ? telaRondas(e) : S.tela === 'mais' ? telaMais() : S.tela === 'agora' ? telaAgora(e, false) : !iaOn(e) ? telaAgora(e, true) : S.tela === 'conversas' ? telaConversas() : conversa(e);
  pintarJanela(e);  // A janela por cima da tela
  pintarAdd();  // O menu do Adicionar (fora do #app)
  aplicarBuscas();  // A busca rápida filtra o que acabou de ser desenhado
  if (focoApp && !document.querySelector('#janela')) voltarFoco($('#app'), focoApp);
  if (ativo) {
    const el = document.getElementById(ativo);
    if (el && el.focus) el.focus();
    try { if (el && sel && sel[0] != null) el.setSelectionRange(sel[0], sel[1]); } catch { /* um campo sem cursor */ }
  }
  if (!S.tela && iaOn(e)) {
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
