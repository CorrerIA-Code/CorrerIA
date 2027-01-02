/* A carteirinha do clube: guardar o número, pela câmera ou digitado, e mostrar o código bem grande no caixa. Funciona sem internet. */
import { toast } from "../api/server.js";
import { camCan, openCam, readCardPhoto } from "../components/barcode.js";
import { drawIcon } from "../components/icons.js";
import { fieldIcon } from "../components/item-fields.js";
import { bIc } from "../components/title-icons.js";
import { closeDialog, DLG, openDialog, photoJn } from "../components/window.js";
import { $ } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { state } from "../core/state.js";
import { cardCode, darkRuns, MAX_CARD } from "../helpers/card-code.js";
import { cardAt, storeTitle } from "../helpers/store-have.js";
import { refuse } from "../shared/refuse-field.js";
import * as icons from "../shared/icon-set.js";
import { draw, html, svg } from "../shared/lit.js";

/* o código em preto no branco, também no tema escuro: é assim que o leitor do caixa lê */
export function cardDrawing(card){
  var c = cardCode(card.numero, card.qr), m = c && c.qr, bars = c && c.barras; if (!c) return '';
  var rects = m ? m.flatMap(function(l, y){ return darkRuns(l.map(Number).join('')).map(function(r){ return [r[0], y, r[1], 1]; }); }) : darkRuns(bars || '').map(function(r){ return [r[0], 0, r[1], 50]; });
  var wide = m ? m.length : bars.length, tall = m ? m.length : 50, edge = m ? 4 : 10;
  return html`<div class="card-code${m ? ' is-qr' : ''}"><svg viewBox="${-edge} ${m ? -edge : -4} ${wide + 2 * edge} ${tall + (m ? 2 * edge : 8)}" role="img" aria-label="${'Código da carteirinha ' + card.numero}" shape-rendering="crispEdges" preserveAspectRatio="${m ? 'xMidYMid' : 'none'}">${
    rects.map(function(r){ return svg`<rect x="${r[0]}" y="${r[1]}" width="${r[2]}" height="${r[3]}"></rect>`; })}</svg><p class="num">${card.numero}</p></div>`;
}
export function openCard(id){
  var card = cardAt(id); if (!card) return openCardForm(id);
  openDialog(storeTitle(id), '', html`<div class="window-form">${cardDrawing(card)}<p class="hint">Não leu? Aumente o brilho da tela ou diga o número.</p></div>`, null, true);
  draw(drawIcon(icons.ID_CARD), $('window-ic'));
  return DLG;
}
export function openCardForm(id){
  var card = cardAt(id) || {numero:''}, qr = !!card.qr;
  var preview = function(){ var n = $('card-number').value.trim(); draw(n ? cardDrawing({numero:n, qr:qr}) : '', $('card-preview')); };
  var got = function(read){ if (!read || !$('card-number')){ if ($('card-number')) toast('Não consegui ler o código. Tente de mais perto, ou digite o número.'); return; } $('card-number').value = read.numero; qr = !!read.qr; kind(); preview(); };
  var kind = function(){ [].forEach.call($('card-kind').querySelectorAll('button'), function(b){ b.setAttribute('aria-pressed', String((b.dataset.kind === 'qr') === qr)); }); };
  openDialog('Carteirinha do clube', '', html`<form class="window-form" id="card-form" novalidate><p class="hint">${storeTitle(id)}: o número fica na sua casa e à vista de quem abre o EconomIA.</p><div
    class="window-field"><label class="window-heading" for="card-number">${fieldIcon(icons.HASH)}Número do cartão</label><input class="field num" id="card-number" maxlength="${MAX_CARD}" autocomplete="off" placeholder="Como está no cartão ou no aplicativo da loja" .value=${card.numero}><div class="row-form"><button
    type="button" class="ghost big ic-btn" id="card-camera">${drawIcon(icons.CAMERA)}Ler com a câmera</button><button type="button" class="ghost big ic-btn" id="card-photo">${drawIcon(icons.IMAGE)}Escolher uma foto</button></div><input type="file" id="card-file" accept="image/*" hidden></div><div
    class="window-field"><span class="window-heading">${fieldIcon(icons.SCAN_BARCODE)}O código do cartão</span><div class="seg choices" id="card-kind" role="group" aria-label="O código do cartão"><button type="button" data-kind="barras" aria-pressed="${String(!qr)}">${fieldIcon(icons.SCAN_BARCODE)}<span>De barras</span></button><button
    type="button" data-kind="qr" aria-pressed="${String(qr)}">${fieldIcon(icons.LAYOUT_GRID)}<span>QR Code</span></button></div></div><div id="card-preview"></div><div
    class="row-form window-actions">${cardAt(id) ? html`<button type="button" class="ghost big risk" id="card-remove">${bIc('trash')}Tirar</button>` : ''}<button type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`, function(e){
    var k = e.target.closest('[data-kind]');
    if (k){ qr = k.dataset.kind === 'qr'; kind(); preview(); }
    if (e.target.closest('#card-camera')){ if (camCan()) openCam('cartao', got); else $('card-file').click(); }
    if (e.target.closest('#card-photo')) $('card-file').click();
    if (e.target.closest('#card-remove')) keepCard(id, null);
  });
  draw(drawIcon(icons.ID_CARD), $('window-ic')); preview();
  $('card-number').addEventListener('input', preview);
  $('card-file').addEventListener('change', function(){ var f = this.files[0]; this.value = ''; if (f) readCardPhoto(f).then(got); });
  DLG.foto = photoJn(); DLG.salvar = function(){ $('card-form').requestSubmit(); };
  $('card-form').addEventListener('submit', function(e){
    e.preventDefault();
    var n = $('card-number').value.trim();
    if (n.length < 4){ toast('Escreva o número do cartão.'); refuse($('card-number')); return; }
    keepCard(id, qr ? {numero:n, qr:true} : {numero:n});
  });
}
function keepCard(id, card){
  var all = Object.assign({}, state.lojas.cartoes); delete all[id]; if (card) all[id] = card;
  state.lojas.cartoes = all; DLG.foto = null; closeDialog(); save(card ? 'Carteirinha de ' + storeTitle(id) + ' guardada' : 'Carteirinha tirada: ' + storeTitle(id)); everything();
}
document.addEventListener('click', function(e){ var b = e.target.closest('[data-card]'); if (b) openCard(b.dataset.card); });
