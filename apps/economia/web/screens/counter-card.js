/* Mostrar no balcão: o remédio, os genéricos iguais e o preço máximo por lei em letra grande, para virar a tela para o farmacêutico. Só há o que mostrar quando se sabe qual é o remédio. */
import { drawIcon } from "../components/icons.js";
import { openDialog } from "../components/window.js";
import { brl, $ } from "../core/boot.js";
import { yearDate } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { draw, html } from "../shared/lit.js";
import { asksRecipe, GENERICS, genericOf } from "./settings-extras.js";

function counterHtml(product, g){
  var table = GENERICS.data || {}, labs = g.laboratorios || [];
  return html`<div class="counter-card"><p class="counter-name">${g.busca || product}</p>${asksRecipe(product) ? html`<p class="counter-recipe">${drawIcon(icons.FILE_TEXT)}Leve a receita</p>` : ''}${
    g.genericos ? html`<section><h3>${g.genericos === 1 ? '1 genérico igual' : g.genericos + ' genéricos iguais'}</h3><p>${labs.length ? labs.join(' · ') : 'A mesma substância, a mesma dose e a mesma quantidade.'}</p></section>` : ''}${
    g.maximo ? html`<section><h3>Preço máximo por lei</h3><p class="counter-max num">${brl.format(g.maximo)}</p><p>${g.quantos ? g.quantos + '. ' : ''}${table.tabela ? 'Tabela da Anvisa de ' + yearDate(table.tabela) + (table.uf ? ', para ' + table.uf : '') + '.' : ''}</p><p
      class="hint">Cobraram mais? Peça a nota e reclame no Procon da sua cidade e na Anvisa.${table.pagina ? html` <a class="site" href="${table.pagina}" target="_blank" rel="noopener">Página da Anvisa</a>` : ''}</p></section>` : ''}<p
    class="hint">Esta tela não substitui o farmacêutico: é ele quem diz se a troca serve.</p></div>`;
}
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-counter]'), g = b && genericOf(b.dataset.counter); if (!g) return;
  openDialog('No balcão', '', counterHtml(b.dataset.counter, g), null, true); draw(drawIcon(icons.PILL), $('window-ic'));
});
