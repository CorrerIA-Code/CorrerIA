/* A janela do Preciso hoje: as lojas da rua que têm o item, da mais perto para a mais longe, com o horário, o Ligar e o mapa. */
import { drawIcon } from "../components/icons.js";
import { callButtons } from "../components/store-calls.js";
import { openDialog } from "../components/window.js";
import { arr, brl, $ } from "../core/boot.js";
import { STORE, state } from "../core/state.js";
import { byName } from "../helpers/find-item.js";
import { km } from "../helpers/format.js";
import { storesToday } from "../helpers/need-today.js";
import { takeOf } from "../helpers/shopping-account.js";
import { mapUrl } from "../helpers/store-contact.js";
import * as icons from "../shared/icon-set.js";
import { draw, html } from "../shared/lit.js";
import { orderOf } from "./send-list.js";
import { recipeRow } from "./settings-extras.js";

function nearRow(s, message){
  var at = mapUrl(STORE[s.rede] || {}, s.nome);
  return html`<li class="stop"><div class="stop-h"><b>${s.nome}</b><span class="stop-sum num">${s.dist == null ? '' : km(s.dist)}</span></div><p class="hint num">${
    [s.horario || 'Sem horário: ligue antes', s.preco ? brl.format(s.preco) : 'Sem preço guardado', s.endereco].filter(Boolean).join(' · ')}</p><div class="row-form cart-row">${callButtons(s.rede, message,
    at ? html`<a class="ghost big" href="${at}" target="_blank" rel="noopener" aria-label="${'Abrir ' + s.nome + ' no mapa'}">${drawIcon(icons.MAP_PIN)}<span>Mapa</span></a>` : '')}</div></li>`;
}
function openNeedToday(product){
  var found = storesToday(product), it = byName(arr(state.lista), product), message = it ? orderOf([takeOf(it)]) : '', unsure = found.every(function(s){ return !s.horario; });
  openDialog('Preciso hoje', '', html`<div class="window-form"><p class="hint">${product}: ${!found.length ? 'nenhuma loja da rua que você acompanha vende esse tipo de coisa. Marque outras em Mais › Lojas.'
    : unsure ? 'da loja mais perto para a mais longe. Ninguém sabe o horário delas: ligue antes.' : 'da loja mais perto para a mais longe, com as fechadas no fim. Ligue antes de sair.'}</p>${recipeRow([product])}${found.length ? html`<ol class="stops need-today">${found.map(function(s){ return nearRow(s, message); })}</ol>` : ''}</div>`, null, true);
  draw(drawIcon(icons.ZAP), $('window-ic'));
}
document.addEventListener('click', function(e){ var b = e.target.closest('[data-need-today]'); if (b) openNeedToday(b.dataset.needToday); });
