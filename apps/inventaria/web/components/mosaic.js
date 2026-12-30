/* Os cartões em duas colunas, em mosaico. */
import { $$ } from "../helpers/format.js";

/* Os cartões em duas colunas (os gráficos do relatório e os da tela Gráficos, o .mosaico) são um mosaico, como o mosaico dos Gráficos do
   CorrerIA. As linhas da grade têm 2 px e cada cartão ocupa as linhas da altura dele (com o vão, --mos-vao, na margem de baixo), então o
   seguinte entra na coluna mais curta, logo embaixo do que acabou, na ordem de leitura. No fim, o último de cada coluna estica até o fim
   do mais comprido (as bordas de baixo alinhadas); o fechado não estica. Só com as duas colunas: no celular, uma, como sempre. */
const MOSAIC_ROW = 2;
export function mosaic() {
  for (const g of $$("#view .mosaico")) {
    const cards = [...g.children];
    cards.forEach((c) => c.style.removeProperty("--mos"));
    g.classList.remove("mos-on");
    // escondido (o «Onde está o valor» fechado) não tem altura: mede quando abrir
    if (!g.getClientRects().length || getComputedStyle(g).gridTemplateColumns.split(" ").length < 2) continue;
    g.classList.add("mos-on", "medindo"); // as alturas sem esticar
    const gap = parseFloat(getComputedStyle(g).getPropertyValue("--mos-vao")) || 0;
    const span = cards.map((c) => Math.max(1, Math.ceil((c.getBoundingClientRect().height + gap) / MOSAIC_ROW)));
    g.classList.remove("medindo");
    cards.forEach((c, i) => c.style.setProperty("--mos", span[i]));
    const last = new Map(); // o último de cada coluna
    cards.forEach((c, i) => {
      const r = c.getBoundingClientRect(), x = Math.round(r.left);
      if (!last.has(x) || r.bottom > last.get(x).b) last.set(x, { i, b: r.bottom });
    });
    const max = Math.max(...[...last.values()].map((u) => u.b));
    last.forEach(({ i, b }) => {
      const n = Math.round((max - b) / MOSAIC_ROW);
      if (n > 0 && !cards[i].classList.contains("fechada")) cards[i].style.setProperty("--mos", span[i] + n);
    });
  }
}
/* As Configurações (o #mp, .cfg-pares) em linhas de dois, como as Rondas do CorrerIA (o CSS: os dois de uma linha com a altura do maior); aqui só o
   .mos-um, o cartão que a busca deixou sozinho usa a largura toda. */
export function cfgPairs() {
  for (const g of $$("#view .cfg-pares")) g.classList.toggle("mos-um", [...g.children].filter((c) => !c.hidden).length < 2);
}
let scheduledMosaic = false;
export function mosaicLater() {
  if (scheduledMosaic) return;
  scheduledMosaic = true;
  requestAnimationFrame(() => { scheduledMosaic = false; mosaic(); });
}
window.addEventListener("resize", mosaicLater);
if (document.fonts && document.fonts.ready) document.fonts.ready.then(mosaicLater);
// o que muda dentro de um cartão (o título de um que fecha) acaba de mudar no fim da transição: o mosaico mede de novo (com o
// «reduzir movimento» do aparelho não há transição, e a medida feita na hora já vale)
document.addEventListener("transitionend", (e) => { if (e.target.closest && e.target.closest("#view .mosaico")) mosaicLater(); });
