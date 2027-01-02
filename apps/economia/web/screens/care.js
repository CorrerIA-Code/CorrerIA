/* Na tela: a fruta da época, o que estraga antes de acabar (o Estragou, o congelador e os dias de cada tipo) e o porte de cada cachorro. */
import { takenOn } from "../helpers/pace.js";
import { fieldIcon } from "../components/item-fields.js";
import { changeList } from "../components/selection.js";
import { bIc, onOpen } from "../components/title-icons.js";
import { $, arr, brl } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { G, state } from "../core/state.js";
import { careTable } from "../helpers/care-tables.js";
import { DOG_GRAMS, gramsADay, sizeGrams } from "../helpers/dog-food.js";
import { todayISO, joinWithAnd } from "../helpers/format.js";
import { canSpoil, keepKindOf, keepKinds, ownKeepDays } from "../helpers/keeping.js";
import { departmentOf, itemOf } from "../helpers/price-math.js";
import { seasonNames, seasonOf, seasonTxt } from "../helpers/season.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, draw, html, live, nothing } from "../shared/lit.js";

// ----- a época -----
export function seasonRow(product){ var t = seasonTxt(product); return t ? html`<p class="i-sub i-season">${t}.</p>` : ''; }
// na linha da feira: só o que foge do comum
export function seasonSmall(product){ return seasonOf(product) ? html`<small>${seasonTxt(product)}</small>` : nothing; }
export function seasonLine(){ var l = seasonNames(); return l.length ? html`<p class="hint">Na época: ${joinWithAnd(l)}.</p>` : nothing; }

// ----- o Estragou e o congelador, em Mais ações -----
export function careButtons(x){
  var it = x.it, food = ['farmacias', 'petshops'].indexOf(departmentOf(it.produto)) < 0 && canSpoil(it.produto); if (!food && !it.estragou && !it.congela) return '';
  return html`<button type="button" class="ghost big ic-btn" data-spoiled="${x.i}" aria-pressed="${!!it.estragou}">${fieldIcon(icons.TRASH)}${it.estragou ? 'Estragou da última vez' : 'Estragou'}</button>${
    keepKindOf(it.produto) ? html`<button type="button" class="ghost big ic-btn" data-freezes="${x.i}" aria-pressed="${!!it.congela}">${fieldIcon(icons.SNOWFLAKE)}Vai para o congelador</button>` : ''}`;
}
// de quanto foi a compra que estragou, na medida do item
function boughtAmount(it){ var b = (itemOf(it.produto) || {}).base, day = arr(it.compras).toSorted().pop(); return b ? {q:Math.round(Number(b.quantidade) * (day ? takenOn(it, day) : 1) * 10000) / 10000, un:b.unidade} : {}; }
$('wish').addEventListener('click', function(e){
  var s = e.target.closest('[data-spoiled]'), f = e.target.closest('[data-freezes]'); if (!s && !f) return;
  var it = state.lista[Number(s ? s.dataset.spoiled : f.dataset.freezes)]; if (!it) return;
  changeList(function(){
    if (s){ it.estragou = it.estragou ? undefined : Object.assign({em:todayISO()}, boughtAmount(it)); return it.estragou ? it.produto + ': na próxima, um pacote menor' : it.produto + ': sem a marca de que estragou'; }
    it.congela = it.congela ? undefined : true; return it.congela ? it.produto + ' vai para o congelador: vale o seu estoque' : it.produto + ' não vai para o congelador';
  });
  everything();
});
/* mt: o bestSize do item. Depois do Estragou: o pacote menor, com o Levar */
export function spoiledRow(x, mt){
  if (!x.it.estragou) return '';
  var s = mt && mt.menor;
  return html`<div class="pack-offer num"><span>Da última vez estragou. ${s ? 'O menor que há: ' + s.como + ' no ' + G[s.id].nome + ', ' + brl.format(s.total) : 'Não achei um pacote menor'}.</span>${
    s && !x.it.escolha ? html`<button type="button" class="ghost" data-esc-i="${x.i}" data-esc-rede="${s.id}" data-esc-q="${s.q}" data-esc-obs="${s.obs}">${bIc('check')}Levar</button>` : ''}</div>`;
}

// ----- Configurações › Casa -----
var KEEP_OPEN = false;
function drawKeepDays(){
  var own = ownKeepDays(), n = Object.keys(own).length;
  draw(html`<details class="inactive keep-days" ?open=${live(KEEP_OPEN)}><summary>Quanto dura o que estraga${n ? ' (' + n + (n > 1 ? ' mudados)' : ' mudado)') : ''}</summary><p class="hint">Do que estraga, a embalagem maior só é sugerida se acabar dentro destes dias. Em branco, vale o número em cinza; sem ele, o seu estoque.</p><div class="people">${
    keepKinds().map(function(k){ return html`<label><span class="lbl-t">${k.nome}</span><input class="field num" type="text" inputmode="numeric" maxlength="3" autocomplete="off" data-keep="${k.id}" placeholder="${k.dias || 'Dias'}" aria-label="${'Dias que dura: ' + k.nome}" .value=${live(own[k.id] ? String(own[k.id]) : '')}></label>`; })}</div></details>`, $('keep-days'));
}
onOpen($('keep-days'), function(d, didOpen){ KEEP_OPEN = didOpen; });
function onlyDigits(el){ var v = el.value.replace(/\D/g, ''); if (v !== el.value) el.value = v; }
$('keep-days').addEventListener('input', function(e){ onlyDigits(e.target); });
$('keep-days').addEventListener('change', function(e){
  var k = e.target.dataset.keep, n = Number(e.target.value), own = Object.assign({}, ownKeepDays()); if (!k) return;
  if (n >= 1 && n <= 365) own[k] = n; else delete own[k];
  state.cotidiano.dura = Object.keys(own).length ? own : undefined;
  save(); everything();
});
function dogs(){ var l = arr(state.perfil.caes).slice(0, state.perfil.pets.cachorro); while (l.length < state.perfil.pets.cachorro) l.push({}); return l; }
function drawDogs(){
  var grams = gramsADay(), l = dogs();
  draw(!l.length ? nothing : html`${l.map(function(d, i){ var name = l.length > 1 ? 'Porte do cachorro ' + (i + 1) : 'Porte do cachorro';
    return html`<div class="group dog-size"><h3><svg class="t-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.DOG)}</svg>${name}</h3><div class="seg choices" role="group" aria-label="${name}">${careTable('racao').portes.map(function(p){
      return html`<button type="button" data-dog="${i}" data-size="${p.id}" aria-pressed="${!d.gramas && d.porte === p.id}"><span>${p.nome}<small>${p.de} a ${p.ate} kg</small></span></button>`; })}</div><label class="dog-grams"><span class="lbl-t">Ou quantos gramas de ração por dia</span><input
      class="field num" type="text" inputmode="numeric" maxlength="4" autocomplete="off" data-dog-grams="${i}" placeholder="${d.porte ? sizeGrams(d.porte) : 'Ex.: 250'}" .value=${live(d.gramas ? String(d.gramas) : '')}></label></div>`; })}<p
    class="hint">${grams ? 'Dá uns ' + grams + ' g de ração seca por dia. ' : ''}Serve para dizer quanto dura o saco até o EconomIA aprender o ritmo das suas compras.</p>`, $('dogs-size'));
}
function keepsDogs(l){ state.perfil.caes = l.some(function(d){ return d.porte || d.gramas; }) ? l : undefined; save(); everything(); }
$('dogs-size').addEventListener('click', function(e){
  var b = e.target.closest('[data-size]'); if (!b) return;
  var l = dogs(), i = Number(b.dataset.dog); l[i] = l[i].porte === b.dataset.size && !l[i].gramas ? {} : {porte:b.dataset.size}; keepsDogs(l);
});
$('dogs-size').addEventListener('input', function(e){ onlyDigits(e.target); });
$('dogs-size').addEventListener('change', function(e){
  var i = e.target.dataset.dogGrams, g = Number(e.target.value); if (i == null) return;
  var l = dogs(); l[Number(i)] = g >= DOG_GRAMS[0] && g <= DOG_GRAMS[1] ? {gramas:g} : l[Number(i)].porte ? {porte:l[Number(i)].porte} : {}; keepsDogs(l);
});
export function renderCare(){ drawKeepDays(); drawDogs(); }
