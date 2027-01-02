/* A janela Abasteci: anotar, corrigir e apagar um abastecimento. */
import { toast } from "../api/server.js";
import { comma } from "../components/custom-field.js";
import { IC_PICK } from "../components/icons.js";
import { bIc } from "../components/title-icons.js";
import { DLG, closeDialog, dialogBody, openDialog, photoJn } from "../components/window.js";
import { $, brl } from "../core/boot.js";
import { onWrite } from "../core/new-from-correria.js";
import { save } from "../core/save.js";
import { COMB_KINDS, state } from "../core/state.js";
import { todayISO, total, yearDate } from "../helpers/format.js";
import { GAS, LITER_RANGE, prettyName, readRefuels } from "../helpers/refuels.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, html, nothing } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { choicesHtml } from "./compare.js";
import { COMB, combSel, loadsFuel } from "./fuel.js";
import { readDate } from "./restock-form.js";

var OTHER = '#outro';
// o que a janela mostra: o abastecimento aberto (null: novo), o combustível, o dia, o posto e o carro escolhidos
var F = null;
function icon(d){ return html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(d)}</svg>`; }
function decimal(v){ v = String(v || '').replace(/[^\d.,]/g, ''); return Number(v.indexOf(',') >= 0 ? v.replace(/\./g, '').replace(',', '.') : v) || 0; }
function wholeKm(v){ return Number(String(v || '').split(',')[0].replace(/\D/g, '')) || 0; }

function stationsToPick(){
  var l = ((COMB && COMB.postos) || []).map(function(s){ return {posto:s.posto, rua:s.rua, nome:[s.nome, s.endereco].filter(Boolean).join(', ')}; });
  if (F.old && F.old.posto && !l.some(function(s){ return s.posto === F.old.posto && s.rua === (F.old.rua || ''); })) l.unshift({posto:F.old.posto, rua:F.old.rua || '', nome:prettyName(F.old.posto)});
  return l;
}
function days(){ return [['hoje', 'Hoje', todayISO()], ['ontem', 'Ontem', total(todayISO(), -1)]]; }
function literTxt(){
  var each = decimal($('refuel-paid') && $('refuel-paid').value) / decimal($('refuel-liters') && $('refuel-liters').value);
  return isFinite(each) && each > 0 ? brl.format(each) + (F.fuel === 'gnv' ? ' o m³.' : ' o litro.') : '';
}
function dayField(){
  var chosen = F.otherDay ? 'outro' : (days().filter(function(d){ return d[2] === F.day; })[0] || ['outro'])[0];
  return html`<div class="window-field"><div class="window-heading">${icon(icons.CALENDAR)}Dia</div><div class="seg choices" id="refuel-day" role="group" aria-label="Dia">${choicesHtml(days().map(function(d){ return [d[0], d[1], IC_PICK.cal]; }).concat([['outro', 'Outro dia', IC_PICK.cal]]), chosen)}</div>${chosen === 'outro'
    ? html`<input class="field num" id="refuel-date" type="text" inputmode="numeric" maxlength="10" placeholder="dd/mm/aaaa" aria-label="Data do abastecimento" autocomplete="off" value="${F.day ? yearDate(F.day) : ''}">` : nothing}</div>`;
}
function stationField(){
  var l = stationsToPick();
  return html`<div class="window-field"><label class="window-heading" for="refuel-station">${icon(icons.MAP_PIN)}Posto</label><select class="field" id="refuel-station"><option value="">Não informar</option>${l.map(function(s, i){ return html`<option value="${i}" ?selected=${F.station === String(i)}>${s.nome}</option>`; })}<option
    value="${OTHER}" ?selected=${F.station === OTHER}>Outro posto</option></select>${F.station === OTHER ? html`<input class="field" id="refuel-station-name" maxlength="80" placeholder="Ex.: Posto da Praça" aria-label="Nome do posto" autocomplete="off">` : nothing}</div>`;
}
function carField(){
  if (state.carros.length < 2) return nothing;
  return html`<div class="window-field"><div class="window-heading">${icon(icons.CAR)}Carro</div><div class="seg choices" id="refuel-car" role="group" aria-label="Carro">${choicesHtml(state.carros.map(function(c){ return [c, c, IC_PICK.carro]; }), F.car)}</div></div>`;
}
function fuelsToPick(){
  var sel = combSel();
  return COMB_KINDS.filter(function(k){ return k[0] !== GAS && (sel.indexOf(k[0]) >= 0 || k[0] === F.fuel); }).map(function(k){ return [k[0], k[1], IC_PICK.comb]; });
}
function body(){
  var o = F.old || {};
  return html`<form class="window-form" id="refuel-form" novalidate @submit=${submit}><div class="window-field"><div class="window-heading">${icon(icons.FUEL)}Combustível</div><div class="seg choices" id="refuel-fuel" role="group" aria-label="Combustível">${choicesHtml(fuelsToPick(), F.fuel)}</div></div><div
    class="refuel-pair"><div class="window-field"><label class="window-heading" for="refuel-liters">${icon(icons.DROPLET)}${F.fuel === 'gnv' ? 'Metros cúbicos' : 'Litros'}</label><input class="field num" id="refuel-liters" type="text" inputmode="decimal" maxlength="8" autocomplete="off" aria-required="true" value="${o.litros ? comma(o.litros) : ''}" @input=${render}></div><div
    class="window-field"><label class="window-heading" for="refuel-paid">${icon(icons.WALLET)}Quanto custou</label><input class="field num" id="refuel-paid" type="text" inputmode="decimal" maxlength="9" autocomplete="off" aria-required="true" placeholder="R$" value="${o.valor ? o.valor.toFixed(2).replace('.', ',') : ''}" @input=${render}></div><p class="hint" id="refuel-each" aria-live="polite">${literTxt()}</p></div><div
    class="window-field"><label class="window-heading" for="refuel-km">${icon(icons.GAUGE)}Quilômetros do painel</label><input class="field num" id="refuel-km" type="text" inputmode="numeric" maxlength="9" autocomplete="off" value="${o.km ? o.km.toLocaleString('pt-BR') : ''}"></div><div
    class="set-row restock-opt"><div><h3 class="set-t"><label for="refuel-full">Enchi o tanque</label></h3><p class="sec-meta">O consumo só sai de um tanque cheio a outro.</p></div><input type="checkbox" class="switch" role="switch" id="refuel-full" ?checked=${!o.parcial}></div>${carField()}${stationField()}${dayField()}<div
    class="row-form window-actions">${F.old ? html`<button type="button" class="ghost big risk only-ic" id="refuel-delete" aria-label="Apagar" title="Apagar" @click=${remove}>${icon(icons.TRASH)}</button>` : nothing}<button type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`;
}
function render(){ dialogBody(body()); }
function picked(e){
  var b = e.target.closest('button[data-v]'), g = b && b.parentNode.id, v = b && b.dataset.v;
  if (g === 'refuel-fuel') F.fuel = v;
  else if (g === 'refuel-car') F.car = v;
  else if (g === 'refuel-day'){ F.otherDay = v === 'outro'; if (!F.otherDay) F.day = days().filter(function(d){ return d[0] === v; })[0][2]; }
  else return;
  render();
  if (g === 'refuel-day' && F.otherDay) $('refuel-date').focus({preventScroll:true});
}
function lastRefuel(){ return state.abastecimentos.toSorted(function(a, b){ return a.dia < b.dia ? 1 : -1; })[0] || {}; }
export function openRefuel(id){
  var old = state.abastecimentos.filter(function(x){ return x.id === id; })[0] || null, src = old || lastRefuel(), answer = COMB && COMB.resposta;
  F = {old:old, fuel:old ? old.combustivel : (answer && answer.abasteca) || src.combustivel || (combSel().filter(function(k){ return k !== GAS; })[0]), day:old ? old.dia : todayISO(), otherDay:false, station:'', car:src.carro || state.carros[0] || ''};
  if (old && old.posto) F.station = String(stationsToPick().findIndex(function(s){ return s.posto === old.posto && s.rua === (old.rua || ''); }));
  openDialog(old ? 'Editar abastecimento' : 'Abasteci', 'menu-fuel', body(), picked, true);
  $('refuel-station').addEventListener('change', function(){ F.station = this.value; render(); if (F.station === OTHER) $('refuel-station-name').focus({preventScroll:true}); });
  DLG.foto = photoJn(); DLG.salvar = function(){ $('refuel-form').requestSubmit(); };
}
function stationChosen(){
  if (F.station === OTHER) return {posto:$('refuel-station-name').value};
  var s = F.station !== '' && stationsToPick()[Number(F.station)];
  return s ? {posto:s.posto, rua:s.rua} : {};
}
function submit(e){
  e.preventDefault();
  var liters = decimal($('refuel-liters').value), paid = decimal($('refuel-paid').value), km = wholeKm($('refuel-km').value), day = $('refuel-date') ? readDate($('refuel-date').value) : F.day;
  if (!liters){ toast('Quantos litros?'); refuse($('refuel-liters')); return; }
  if (!paid){ toast('Quanto custou?'); refuse($('refuel-paid')); return; }
  if (paid / liters < LITER_RANGE[0] || paid / liters > LITER_RANGE[1]){ toast('O litro sairia por ' + brl.format(paid / liters) + '. Confira os litros e o valor.'); refuse($('refuel-paid')); return; }
  if (!day){ toast('Que dia foi? Escreva a data, como 05/12/2026.'); refuse($('refuel-date')); return; }
  var x = readRefuels([{id:F.old ? F.old.id : 'a' + Date.now().toString(36) + Math.floor(Math.random() * 1296).toString(36), dia:day, combustivel:F.fuel, litros:liters, valor:paid, km:km, parcial:!$('refuel-full').checked,
    carro:state.carros.length > 1 ? F.car : F.old && F.old.carro, ...stationChosen()}])[0];
  state.abastecimentos = state.abastecimentos.filter(function(y){ return y.id !== x.id; }).concat([x]);
  keep(F.old ? 'Salvo' : 'Abastecimento anotado');
}
function remove(){ state.abastecimentos = state.abastecimentos.filter(function(y){ return y.id !== F.old.id; }); keep('Abastecimento apagado'); }
// a resposta, o preço do posto e o consumo mudam com ele: a tela lê de novo depois de gravar
function keep(msg){
  onWrite(closeDialog);
  save(msg).then(function(){ loadsFuel(false); });
}
