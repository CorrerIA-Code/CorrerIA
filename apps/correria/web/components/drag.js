/* Arrastar e soltar para mudar a ordem. */
import { action } from "../api/server.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { changeBoard } from "../screens/board-editor.js";
import { ORDER, fullOrder } from "../screens/charts.js";
import { onGrabHandle, moveRow, siblingRows, moveAt, scrollable } from "../shared/drag-rows.js";

async function dropped(g, src, to) {
  if (g === 'qd') {  // os quadros: dentro do bloco (a lista toda guarda a ordem)
    const ls = S.e.quadro.listas;
    if (!ls[src] || !ls[to]) return;
    await changeBoard({ mover: ls[src].id, para: ls[to].id, depois: src < to }, 'Salvo');
  } else if (g === 'qds' && S.qd) { moveAt(S.qd.sensores, src, to); render(); }  // os sensores do quadro na janela
  else if (g === 'rd' && S.ed) { moveAt(S.ed.etapas, src, to); render(); }  // as etapas da ronda no editor
  else if (ORDER[g]) {  // A Ordem dos cartões dos Gráficos; E a do Relatório
    const O = ORDER[g], ids = O.rows(S.e).map(r => r.id);
    if (!ids[src] || !ids[to]) return;
    const order = fullOrder(ids, O.de(S.e).ordem || []);
    moveAt(order, order.indexOf(ids[src]), order.indexOf(ids[to]));
    await action('config', { [O.ordem]: order }, 'Salvo');
  }
}
onGrabHandle((ev, grip) => {
  const g = grip.dataset.arrasta, rows = siblingRows(grip.closest('[data-ordem]'), '[data-ordem]').filter(x => x.querySelector(`.grip[data-arrasta="${g}"]`)), scrolls = scrollable(grip);
  // O fim da janela é em cima dos botões presos
  moveRow(ev, grip, rows, (src, to) => dropped(g, Number(rows[src].dataset.ordem), Number(rows[to].dataset.ordem)), { rola: scrolls, borda: 70, passo: Infinity, pe: scrolls.querySelector(':scope > .window-footer') });
});
