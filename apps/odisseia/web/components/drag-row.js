/* Arrastar a linha para mudar a ordem. */
import { dropCard } from "../screens/charts.js";
import { onGrabHandle, moveRow, siblingRows } from "../shared/drag-rows.js";

onGrabHandle((ev, grip) => {
  const rows = siblingRows(grip.closest('[data-cartao]'), '[data-cartao]'), scrolls = grip.closest('.dialog-body');
  if (scrolls) moveRow(ev, grip, rows, (src, to) => dropCard(rows[src].dataset.cartao, rows[to].dataset.cartao), { rola: scrolls, pe: scrolls.querySelector(':scope > .dialog-footer') });
});
