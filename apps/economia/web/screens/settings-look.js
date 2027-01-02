/* Configurações › Aparência. */
import { renderFoodPeople } from "./food-people.js";
import { renderDueDate } from "../components/custom-field.js";
import { IC_PICK, IC_TAG, icPick } from "../components/icons.js";
import { $ } from "../core/boot.js";
import { writeColor } from "../core/navigation.js";
import { D, DAYS, NEVER, PETS, LABEL_TAG, cap, describePets, state, petsTotal, ui } from "../core/state.js";
import { applyColor, appliesTheme, currentColor, dayColorOn, saveUI, setColorDay } from "../core/theme.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, chunks } from "../shared/lit.js";
import { PALETTE, numberOfDay } from "../shared/palette.js";
import { renderAI } from "./ai-settings.js";
import { renderSyncUI } from "./home-assistant-lists.js";
import { renderHomeCep } from "./settings-house.js";
import { renderSettings, renderFuelOp, renderStoresOp } from "./settings-options.js";

// ===== Perfil =====
export function picks(el, items, sel){
  $(el).setAttribute('data-choice-grid', '');  // As colunas são as do CSS da .picks
  draw(chunks(items.map(function(x){ return html`<button type="button" class="pick" data-v="${x.id}" aria-pressed="${sel.indexOf(x.id) >= 0}">${
    icPick(x.ic)}<span>${x.nome}</span></button>`; })), $(el));
}
// "Avisar no celular" fica de fora da tela enquanto o aviso não existe (cotidiano.avisar continua guardado na config)
export function renderProfile(){
  if (typeof renderFuelOp === 'function') renderFuelOp();
  if (typeof renderStoresOp === 'function') renderStoresOp();
  var p = state.perfil, r = state.cotidiano;
  if (state.cep && document.activeElement !== $('cep')) $('cep').value = state.cep;
  renderHomeCep();
  renderDueDate('raio');
  // a auditoria UX de 9/12: os tipos de loja em botões com a borda, de 50 px, como os outros grupos do Perfil (eram as caixinhas do navegador); a
  // escolha vale no Salvar do Onde
  // E os Postos de combustível, junto dos tipos de loja (não entram na busca das lojas)
  picks('catsCfg', D.categorias.map(function(c){ return {id:c.id, nome:c.nome, ic:IC_PICK[c.id]}; }).concat({id:'postos', nome:'Postos de combustível', ic:IC_PICK.comb}),
    state.categorias.concat(state.postos !== false ? 'postos' : []));
  $('online-options').hidden = state.categorias.indexOf('online') < 0;  // Em Configurações › Casa › Onde
  var noStations = state.postos === false;
  $('menu-fuel').parentNode.hidden = noStations; $('opCombSec').hidden = noStations; $('sensors-gas').hidden = noStations;
  $('household-adults').value = p.adultos; $('household-children').value = p.criancas; $('household-babies').value = p.bebes;
  PETS.forEach(function(x){ $(x.campo).value = p.pets[x.id]; });
  var tot = petsTotal(), so = p.pets.cachorro && !p.pets.gato ? ' para cães' : p.pets.gato && !p.pets.cachorro ? ' para gatos' : '';
  $('house-hint').textContent = (p.criancas + p.bebes === 0 ? 'Sem crianças: produtos de bebê ficam escondidos. ' : 'Com crianças: produtos infantis aparecem. ')
    + (tot ? 'Com ' + describePets(p.pets) + ': aparecem ração, areia e cuidados' + so + '.' : 'Sem pets: ração e itens de pet ficam escondidos.');
  renderFoodPeople();
  // sem criança ou sem pet em Quem mora, esses produtos já ficam escondidos: os dois botões só voltam com um Nada de pet numa oferta
  picks('household-never', NEVER.filter(function(t){ return ['bebe', 'pet'].indexOf(t) < 0 || p.nunca.indexOf(t) >= 0; }).map(function(t){ return {id:t, nome:cap(LABEL_TAG[t]), ic:IC_TAG[t]}; }), p.nunca);
  draw(chunks(p.nunca_produtos.map(function(t){ return html`<button type="button" class="never-t" data-termo="${t}" aria-label="Voltar a mostrar ${t}"><span>${t}</span><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg></button>`; })), $('household-never-prod'));
  picks('d-market', DAYS.map(function(d){ return {id:d.id, nome:d.n}; }), r.mercado);
  picks('d-fair', DAYS.map(function(d){ return {id:d.id, nome:d.n}; }), r.feira);
  renderDueDate('estoque');
  renderThemeChoice(); renderColors(); renderSyncUI(); renderAI(); renderSettings();
}
var TAG_SW = 'M8 0h20a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8L0 13V7z', SW_HOLE = 'M9.7 10a2.7 2.7 0 1 0-5.4 0a2.7 2.7 0 1 0 5.4 0z';
export function renderColors(){
  var current = currentColor();  // com a Cor do dia, a do dia fica marcada
  $('color-day').checked = dayColorOn();
  draw(chunks(PALETTE.map(function(c){
    var sel = c.id === current;
    return html`<button type="button" class="tsw" role="radio" aria-checked="${sel}" style="--a:${c.fill}" data-v="${c.id}"><svg
      viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="${TAG_SW}"/><path class="sw-gap" d="${TAG_SW}"/><path class="sw-fill" d="${TAG_SW}${SW_HOLE}"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg><span
      >${c.nome}</span></button>`;
  })), $('colors'));
}
$('colors').addEventListener('click', function(e){
  var b = e.target.closest('button[data-v]'); if (!b) return;
  // escolher uma cor desliga a Cor do dia; vale para a casa toda
  ui.cor = state.cor = b.dataset.v; ui.corDia = state.cor_dia = false; saveUI(); applyColor(ui.cor); renderColors(); writeColor('Cor do módulo: ' + b.textContent.trim());
});
$('color-day').addEventListener('change', function(){
  ui.corDia = state.cor_dia = this.checked; setColorDay(numberOfDay()); saveUI(); applyColor(currentColor()); renderColors();  // desligada: a última cor escolhida
  writeColor(this.checked ? 'Cor do dia ligada' : 'Cor do dia desligada');
});
function renderThemeChoice(){
  var current = ui.tema || 'auto';
  var ic = {auto:desenhoSvg(icons.SMARTPHONE),
    claro:desenhoSvg(icons.SUN),
    escuro:desenhoSvg(icons.MOON)};
  draw(chunks([['auto', 'Sistema'], ['claro', 'Claro'], ['escuro', 'Escuro']].map(function(t){
    return html`<button type="button" role="radio" data-v="${t[0]}" aria-checked="${current === t[0]}"><svg viewBox="0 0 24 24" aria-hidden="true">${ic[t[0]]}</svg><span>${t[1]}</span></button>`;
  })), $('theme'));
}
$('theme').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  ui.tema = b.dataset.v; saveUI(); appliesTheme(ui.tema); renderThemeChoice();
});
