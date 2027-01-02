/* O que cada um não pode comer, num lugar só: Não pode e Evita, por pessoa ou para a casa toda. As alergias do CronologIA aparecem aqui e se mudam lá. */
import { toast } from "../api/server.js";
import { bIc } from "../components/title-icons.js";
import { closeDialog, openDialog } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { save } from "../core/save.js";
import { MODE, state } from "../core/state.js";
import { cuts, norm } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { chunks, desenhoSvg, draw, html } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { joinWithAnd } from "./lists.js";
import { renderList } from "./list.js";
import { renderScreenOffers } from "./offers.js";
import { ALLERG, asksAllergy } from "./settings-extras.js";

// Os ids são os do food_rules.py e da tabela de alergias, que o CronologIA também lê
export var FOODS = [['leite', 'Leite'], ['lactose', 'Lactose'], ['gluten', 'Glúten'], ['ovo', 'Ovo'], ['amendoim', 'Amendoim'], ['castanhas', 'Castanhas'], ['soja', 'Soja'], ['peixe', 'Peixe'], ['mar', 'Frutos do mar'],
  ['gergelim', 'Gergelim'], ['vegetariano', 'Carne'], ['acucar', 'Açúcar'], ['sal', 'Sal'], ['gordura', 'Gordura']];
export var HOUSE = 'A casa toda';
function foodName(id){ return (FOODS.filter(function(f){ return f[0] === id; })[0] || ['', id])[1]; }
function lower(t){ return t.charAt(0).toLowerCase() + t.slice(1); }
/* As pessoas limpas; sem o `comida`, as Restrições de antes viram a linha da casa toda. A mesma leitura do own_people do servidor */
export function readPeople(c){
  var ids = FOODS.map(function(f){ return f[0]; }), only = function(l){ return ids.filter(function(k){ return arr(l).indexOf(k) >= 0; }); };
  if (!Array.isArray(c.comida)){
    var old = only(arr((c.perfil || {}).restricoes).filter(function(k){ return ['lactose', 'gluten', 'vegetariano', 'acucar'].indexOf(k) >= 0; }));
    return old.length ? [{nome:'', nao_pode:old, evita:[], outras:[]}] : [];
  }
  return c.comida.filter(function(p){ return p && typeof p === 'object'; }).map(function(p){
    var cannot = only(p.nao_pode);
    return {nome:cuts(String(p.nome || '').trim(), 40), nao_pode:cannot, evita:only(p.evita).filter(function(k){ return cannot.indexOf(k) < 0; }),
      outras:arr(p.outras).filter(function(o){ return typeof o === 'string' && o.trim().length > 2; }).map(function(o){ return o.trim(); })};
  }).filter(function(p){ return p.nao_pode.length || p.evita.length || p.outras.length; });
}
export function summaryOf(p){
  var cannot = p.nao_pode.map(function(k){ return lower(foodName(k)); }).concat(p.outras), soft = p.evita.map(function(k){ return lower(foodName(k)); });
  return [cannot.length ? 'Não pode ' + joinWithAnd(cannot) : '', soft.length ? 'evita ' + joinWithAnd(soft) : ''].filter(Boolean).join('; ') + '.';
}
// a casa toda é o que some das Ofertas; as Restrições de antes acompanham, para quem ainda as lê
function keepOldField(){ var h = state.comida.filter(function(p){ return !p.nome; })[0]; state.perfil.restricoes = h ? h.nao_pode.filter(function(k){ return ['lactose', 'gluten', 'vegetariano', 'acucar'].indexOf(k) >= 0; }) : []; }
function fromCronologia(){ return MODE === 'addon' ? arr(ALLERG && ALLERG.de_la) : []; }
var IC_TRASH = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.TRASH)}</svg>`;
var PEOPLE_ARROW = html`<svg class="restock-go" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_RIGHT)}</svg>`;
export function renderFoodPeople(){
  var el = $('food-people'); if (!el || !state) return;
  var theirs = fromCronologia(), mine = state.comida;
  draw(chunks([mine.length || theirs.length ? html`<ul class="restock-rows">${mine.map(function(p, i){
    return html`<li class="restock-row"><button type="button" class="hist-add" data-food="${i}"><b>${p.nome || HOUSE}</b><small>${summaryOf(p)}</small></button>${PEOPLE_ARROW}</li>`; })}${theirs.map(function(p){
    return html`<li class="restock-row"><span class="hist-add"><b>${p.nome}<span class="restock-from">CronologIA</span></b><small>${summaryOf({nao_pode:arr(p.nao_pode), evita:[], outras:arr(p.outras)})} Para mudar, abra a pessoa no CronologIA.</small></span></li>`; })}</ul>` : '',
  html`<button type="button" class="ghost big" id="food-new">${bIc('plus')}Adicionar pessoa</button>`]), el);
}
var DRAFT = null;
function picksOf(field, label, hint){
  return html`<div class="window-field"><div class="window-heading">${label}</div>${hint ? html`<p class="hint">${hint}</p>` : ''}<div class="picks food-picks" role="group" aria-label="${label}">${FOODS.map(function(f){
    return html`<button type="button" class="pick" data-food-pick="${f[0]}" data-field="${field}" aria-pressed="${DRAFT[field].indexOf(f[0]) >= 0}">${f[1]}</button>`; })}</div></div>`;
}
function drawWindow(){
  draw(html`<form class="window-form" id="food-form" novalidate><div class="window-field"><label class="window-heading" for="food-name">Nome</label><input class="field" id="food-name" maxlength="40" autocomplete="off" placeholder="${HOUSE}" .value=${DRAFT.nome} enterkeyhint="done"><p
    class="hint">Sem um nome, vale para a casa toda, e as ofertas com isso somem.</p></div>${picksOf('nao_pode', 'Não pode')}${picksOf('evita', 'Evita', 'Açúcar, sal e gordura: só nos itens com código de barras, pela tabela da embalagem.')}<div
    class="window-field"><label class="window-heading" for="food-others">Outras</label><input class="field" id="food-others" maxlength="200" autocomplete="off" placeholder="Ex.: kiwi, corante" .value=${DRAFT.outras.join(', ')} enterkeyhint="done"></div><p
    class="hint">Não é conselho de saúde. Sem aviso não quer dizer que pode: leia o rótulo.</p><div class="row-form window-actions">${DRAFT.i >= 0 ? html`<button type="button" class="ghost big risk only-ic" id="food-delete" aria-label="Apagar" title="Apagar">${IC_TRASH}</button>` : ''}<button
    type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`, $('food-window'));
}
function keepTexts(){ DRAFT.nome = $('food-name').value; DRAFT.outras = $('food-others').value.split(',').map(function(o){ return o.trim(); }).filter(Boolean); }
function openPerson(i){
  var p = state.comida[i] || {nome:'', nao_pode:[], evita:[], outras:[]};
  DRAFT = {i:state.comida[i] ? i : -1, nome:p.nome, nao_pode:p.nao_pode.slice(), evita:p.evita.slice(), outras:p.outras.slice()};
  openDialog(DRAFT.i >= 0 ? p.nome || HOUSE : 'O que não pode comer', '', html`<div id="food-window"></div>`, function(e){
    var b = e.target.closest('[data-food-pick]');
    if (b){  // Não pode e Evita são um ou outro
      keepTexts();
      var field = b.dataset.field, other = field === 'evita' ? 'nao_pode' : 'evita', k = b.dataset.foodPick, on = DRAFT[field].indexOf(k) >= 0;
      DRAFT[field] = DRAFT[field].filter(function(x){ return x !== k; }); DRAFT[other] = DRAFT[other].filter(function(x){ return x !== k; });
      if (!on) DRAFT[field].push(k);
      drawWindow(); return;
    }
    if (e.target.closest('#food-delete')){ var name = p.nome || HOUSE; state.comida.splice(DRAFT.i, 1); closeDialog(); changed(name + ' saiu da lista'); }
  });
  draw(html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.BAN)}</svg>`, $('window-ic'));
  drawWindow();
  $('food-window').addEventListener('submit', function(e){ e.preventDefault(); savePerson(); });
}
function savePerson(){
  keepTexts();
  var p = {nome:cuts(DRAFT.nome.replace(/\s+/g, ' ').trim(), 40), nao_pode:DRAFT.nao_pode, evita:DRAFT.evita, outras:DRAFT.outras};
  if (norm(p.nome) === norm(HOUSE)) p.nome = '';
  if (!p.nao_pode.length && !p.evita.length && !p.outras.length){ toast('Marque o que não pode ou o que evita.'); return; }
  if (state.comida.some(function(x, i){ return i !== DRAFT.i && norm(x.nome) === norm(p.nome); })){ toast((p.nome || HOUSE) + ' já está aqui. Toque no nome para mudar.'); refuse($('food-name')); return; }
  if (DRAFT.i >= 0) state.comida[DRAFT.i] = p; else state.comida.push(p);
  closeDialog(); changed('Salvo');
}
function changed(msg){
  keepOldField();
  var done = save(msg); renderFoodPeople(); renderScreenOffers(); renderList();
  if (done && done.then) done.then(function(){ asksAllergy(true); });
}
$('food-people').addEventListener('click', function(e){
  var b = e.target.closest('[data-food]');
  if (b) openPerson(Number(b.dataset.food)); else if (e.target.closest('#food-new')) openPerson(-1);
});
