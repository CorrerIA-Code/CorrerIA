/* Arrastar a linha para mudar a ordem. */
import { dropChart } from "../screens/charts.js";
import { onGrabHandle, moveRow, siblingRows } from "../shared/drag-rows.js";
import { scrollSheet } from "./sheet.js";

onGrabHandle((ev, grip) => {
  const rows = siblingRows(grip.closest('[data-cartao]'), '[data-cartao]'), sheet = grip.closest('.page-sheet');
  if (sheet) moveRow(ev, grip, rows, (src, to) => dropChart(rows[src].dataset.cartao, rows[to].dataset.cartao, rows[src].parentElement.dataset.q), { rola: scrollSheet(sheet) });
});
// no computador, os cartões em duas colunas, em mosaico (o mosaico do InventarIA): cada um na coluna mais curta, sem buraco embaixo de um
// baixo; no fim, o último de cada coluna estica até o mais comprido. As linhas da grade têm 2 px e cada cartão ocupa as linhas da altura
// dele. As Configurações (cada aba e os cartões de todas na busca) em duas colunas; sem o mosaico, na .g-pairs, em linhas de dois (o CSS:
// os dois de uma linha com a altura do maior); aqui só o .mosaic-one, o cartão que a busca deixou sozinho na largura toda. Os Gráficos também
// na .g-pairs (saiu o mosaico)
export function mosaicG() {
  document.querySelectorAll('#app .g-pairs').forEach(g => g.classList.toggle('mosaic-one', [...g.children].filter(c => !c.hidden).length < 2));
}
