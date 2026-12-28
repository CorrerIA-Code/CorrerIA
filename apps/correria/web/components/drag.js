/* Arrastar e soltar para mudar a ordem. */
import { acao } from "../api/server.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { mudarQuadro } from "../screens/board-editor.js";
import { ORDEM, ordemInteira } from "../screens/charts.js";
import { aoPegarAlca, levarLinha, linhasIrmas, moverEm, rolante } from "../shared/drag-rows.js";

async function soltou(g, de, para) {
  if (g === 'qd') {  // os quadros: dentro do bloco (a lista toda guarda a ordem)
    const ls = S.e.quadro.listas;
    if (!ls[de] || !ls[para]) return;
    await mudarQuadro({ mover: ls[de].id, para: ls[para].id, depois: de < para }, 'Salvo');
  } else if (g === 'qds' && S.qd) { moverEm(S.qd.sensores, de, para); render(); }  // os sensores do quadro na janela
  else if (g === 'rd' && S.ed) { moverEm(S.ed.etapas, de, para); render(); }  // as etapas da ronda no editor
  else if (ORDEM[g]) {  // A Ordem dos cartões dos Gráficos; E a do Relatório
    const O = ORDEM[g], ids = O.rows(S.e).map(r => r.id);
    if (!ids[de] || !ids[para]) return;
    const ordem = ordemInteira(ids, O.de(S.e).ordem || []);
    moverEm(ordem, ordem.indexOf(ids[de]), ordem.indexOf(ids[para]));
    await acao('config', { [O.ordem]: ordem }, 'Salvo');
  }
}
aoPegarAlca((ev, grip) => {
  const g = grip.dataset.arrasta, linhas = linhasIrmas(grip.closest('[data-ordem]'), '[data-ordem]').filter(x => x.querySelector(`.grip[data-arrasta="${g}"]`)), rola = rolante(grip);
  // O fim da janela é em cima dos botões presos
  levarLinha(ev, grip, linhas, (de, para) => soltou(g, Number(linhas[de].dataset.ordem), Number(linhas[para].dataset.ordem)), { rola, borda: 70, passo: Infinity, pe: rola.querySelector(':scope > .jn-pe') });
});
