/* Desenhar a tela inteira e trocar de tela. */
import { guarda } from "../components/fields.js";
import { marcarAbas } from "../components/header.js";
import { $ } from "../components/icons.js";
import { pintarNav } from "../components/nav.js";
import { aplicarBuscas } from "../components/search.js";
import { pintarJanela, selecaoDe, voltarAoCampo } from "../components/window.js";
import { telaBiblioteca, telaCategorias } from "../screens/categories.js";
import { marcarLendo, mosaicoG, telaGr, telaGraficos, telaRelatorio } from "../screens/charts.js";
import { telaAgora } from "../screens/home.js";
import { novOn, telaConfig, telaMais, telaSobre } from "../screens/more.js";
import { bibOn } from "../screens/prices.js";
import { carregarNov, telaPesquisas } from "../screens/research.js";
import { telaBuscar, telaVistos } from "../screens/search.js";
import { desenhar, keyed } from "../shared/lit.js";
import { ovSync } from "./navigation.js";
import { JANELA, S, avisar } from "./state.js";

export function render() {
  if (!S.e) return;
  if (S.tela === 'vistos' && !guarda()) S.tela = 'agora';  // Sem guardar o que foi concluído, não há o Concluídos
  if (S.tela === 'pesquisas' && !novOn()) S.tela = 'mais';  // Sem as Novidades dos jogos, não há as Pesquisas da IA
  if (S.tela === 'biblioteca' && !bibOn()) S.tela = 'mais';  // Sem loja ligada, não há a Biblioteca
  if (S.novSujo && !S.folha) { S.novSujo = false; carregarNov(true); }  // abriu as novidades de um jogo: o Novo dele sai da lista
  document.body.dataset.tela = S.tela;
  const h = S.tela === 'pesquisas' ? telaPesquisas() : S.tela === 'biblioteca' ? telaBiblioteca() : S.tela === 'graficos' ? telaGraficos() : S.tela === 'relatorio' ? telaRelatorio() : S.tela === 'buscar' ? telaBuscar() : S.tela === 'vistos' ? telaVistos() : S.tela === 'mais' ? telaMais() : S.tela === 'categorias' ? telaCategorias() : S.tela === 'config' ? telaConfig() : S.tela === 'sobre' ? telaSobre() : telaAgora();
  const app = $('#app');
  const foco = document.activeElement && app.contains(document.activeElement) ? document.activeElement.id : '';
  const sel = foco && selecaoDe(document.activeElement);
  desenhar(keyed(S.tela, h), app);  // outra tela nasce de novo; na mesma, só o que mudou
  if (telaGr()) marcarLendo();
  mosaicoG();
  const volta = foco && document.getElementById(foco);  // Pelo id inteiro (o de uma pessoa tem ponto)
  if (volta) voltarAoCampo(volta, sel);
  pintarNav();
  pintarJanela();
  marcarAbas(true);
  aplicarBuscas();
  ovSync();
  if (JANELA) conferirJanela();
}
/* A janela do CorrerIA fechou (o X, o Esc, a ordem fechar): «salvo» quando o título aberto por cima foi criado ali (o toque na capa põe em Quero ver
   e abre a ficha; fechar a ficha é o fim), senão «fechou» */
function conferirJanela() {
  const J = JANELA;
  if (!J.aberta || J.fim) return;
  if (J.criado && !S.e.titulos.some(t => t.id === J.criado.id)) J.criado = null;  // apagado ali mesmo: nada foi criado
  const criou = !!J.criado && S.folhas.length < J.criado.n;
  if (criou) { avisar('salvo', { nome: J.criado.nome }); J.criado = null; }
  if (!S.folhas.length) { J.fim = true; if (!criou) avisar('fechou'); }
}
// o Quero ver, o Já vi e a coleção inteira, na janela do CorrerIA: salvo (ele fecha a janela e diz «Salvo no OdisseIA»)
export const salvoNaJanela = nome => { if (JANELA && JANELA.aberta && !JANELA.fim) avisar('salvo', { nome }); };
