/* A casa viajou: dizer de quando a quando, e a volta antes do dia. */
import { readNextDay } from "../components/item-fields.js";
import { drawIcon } from "../components/icons.js";
import { closeDialog, openDialog } from "../components/window.js";
import { toast } from "../api/server.js";
import { $ } from "../core/boot.js";
import { save } from "../core/save.js";
import { state } from "../core/state.js";
import { awayNext, awayNow, putAway } from "../helpers/away.js";
import { brDate, daysUntil, todayISO } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { draw, html, nothing } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { everything } from "../core/navigation.js";

var LUGGAGE = drawIcon(icons.LUGGAGE, 'b-ic');
export function awayTxt(){
  var p = awayNow(), q = awayNext(); if (!q) return '';
  return (p ? 'Vocês estão fora até ' + brDate(q.ate) : 'Fora de ' + brDate(q.de) + ' a ' + brDate(q.ate)) + (q.origem ? ', pelos Dias fora do CronologIA' : '') + '. A Reposição espera a volta.';
}
export function renderAway(){
  var el = $('restock-away'), q = awayNext(); if (!el) return;
  el.hidden = !state.reposicao.length && !state.lista.length && !q;
  draw(q ? html`<p class="hint">${awayTxt()}</p>${q.origem ? nothing : html`<div class="row-form">${awayNow() ? html`<button type="button" class="ghost big" data-away="back">${drawIcon(icons.HOUSE, 'b-ic')}Já voltamos</button>`
    : html`<button type="button" class="ghost big" data-away="change">${drawIcon(icons.PENCIL, 'b-ic')}Mudar</button><button type="button" class="ghost big risk" data-away="none">${drawIcon(icons.TRASH, 'b-ic')}Apagar</button>`}</div>`}`
    : html`<button type="button" class="ghost big" data-away="change">${LUGGAGE}Vamos viajar</button>`, el);
}
function openAway(){
  var q = awayNext(), old = q && !q.origem ? q : null, day = function(iso){ return iso ? brDate(iso) + '/' + iso.slice(0, 4) : ''; };
  openDialog('Vamos viajar', 'menu-restock', html`<form class="window-form" id="away-form" novalidate><p class="hint">Enquanto a casa está vazia, nada se gasta: os dias fora não contam.</p><div class="sh-row"><label for="away-from">Saímos em<input class="field num" id="away-from" inputmode="numeric" maxlength="10" autocomplete="off" placeholder="dd/mm" .value=${day(old ? old.de : todayISO())}></label><label
    for="away-to">Voltamos em<input class="field num" id="away-to" inputmode="numeric" maxlength="10" autocomplete="off" placeholder="dd/mm" .value=${day(old && old.ate)}></label></div><div class="row-form window-actions"><button type="submit" class="btn">${drawIcon(icons.CHECK, 'b-ic')}Salvar</button></div></form>`);
  draw(LUGGAGE, $('window-ic'));
  $('away-form').addEventListener('submit', function(e){ e.preventDefault(); savesAway(); });
}
function savesAway(){
  var said = $('away-from').value.trim(), today = todayISO(), from = said === brDate(today) || said === brDate(today) + '/' + today.slice(0, 4) ? today : readNextDay(said), to = readNextDay($('away-to').value);
  if (!from){ toast('A saída é hoje ou uma data daqui para a frente, como 25/12.'); refuse($('away-from')); return; }
  if (!to || to <= from){ toast('A volta é depois da saída, como 05/01.'); refuse($('away-to')); return; }
  if (daysUntil(to) > 365){ toast('A volta é em até um ano.'); refuse($('away-to')); return; }
  putAway(from, to); closeDialog(); save('A Reposição espera a volta'); everything();
}
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('[data-away]'); if (!b) return;
  if (b.dataset.away === 'change'){ openAway(); return; }
  putAway(); save(b.dataset.away === 'back' ? 'A Reposição voltou a contar' : 'Viagem apagada'); everything();
});
