/* Arrastar a linha para mudar a ordem. */
import { soltarGrafico } from "../screens/charts.js";
import { aoPegarAlca, levarLinha, linhasIrmas } from "../shared/drag-rows.js";
import { rolaFolha } from "./sheet.js";

aoPegarAlca((ev, grip) => {
  const linhas = linhasIrmas(grip.closest('[data-cartao]'), '[data-cartao]'), folha = grip.closest('.folha');
  if (folha) levarLinha(ev, grip, linhas, (de, para) => soltarGrafico(linhas[de].dataset.cartao, linhas[para].dataset.cartao, linhas[de].parentElement.dataset.q), { rola: rolaFolha(folha) });
});
// no computador, os cartões em duas colunas, em mosaico (o mosaico do InventarIA): cada um na coluna mais curta, sem buraco embaixo de um baixo; no
// fim, o último de cada coluna estica até o mais comprido. As linhas da grade têm 2 px e cada cartão ocupa as linhas da altura dele. As
// Configurações (cada aba e os cartões de todas na busca) em duas colunas; sem o mosaico, na .g-pares, em linhas de dois (o CSS: os dois de uma
// linha com a altura do maior); aqui só o .mos-um, o cartão que a busca deixou sozinho na largura toda 1.174.0: os Gráficos também na .g-pares (saiu
// o mosaico)
export function mosaicoG() {
  document.querySelectorAll('#app .g-pares').forEach(g => g.classList.toggle('mos-um', [...g.children].filter(c => !c.hidden).length < 2));
}
