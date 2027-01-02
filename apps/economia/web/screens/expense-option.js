/* A opção A compra vira gasto: o que se respondeu no Quanto pagou? entra no GerencIA, na categoria da loja. */
import { getJson } from "../api/server.js";
import { $, arr } from "../core/boot.js";
import { save } from "../core/save.js";
import { MODE, state } from "../core/state.js";
import { draw, html, live } from "../shared/lit.js";

var EXPENSE_SAID = null, EXPENSE_AT = 0, EXPENSE_ASKS = false;
var EXPENSE_STORES = [['mercados', 'Mercados'], ['farmacias', 'Farmácias'], ['petshops', 'Pet shops'], ['online', 'Online']];
var EXPENSE_SAMPLE = {tem:true, ligado:true, aviso:'', quantos:2, categorias:[{id:'c1', nome:'Mercado'}, {id:'c2', nome:'Farmácia'}, {id:'c3', nome:'Pets'}], escolhidas:{mercados:'c1', farmacias:'c2', petshops:'c3', online:'c1'}};
function asksExpense(already){
  if (MODE !== 'addon' || EXPENSE_ASKS || !already && EXPENSE_SAID && Date.now() - EXPENSE_AT < 60000) return;
  EXPENSE_ASKS = true;
  var came = function(j){ EXPENSE_ASKS = false; EXPENSE_AT = Date.now(); EXPENSE_SAID = j || {aviso:'Não consegui perguntar agora. Tento de novo em alguns minutos.'}; renderExpenseOp(); };
  getJson('api/gasto', undefined, {priority:'low'}).then(came, function(){ came(null); });
}
export function renderExpenseOp(){
  var on = state.repor.gasto, x = MODE === 'addon' ? EXPENSE_SAID || {} : EXPENSE_SAMPLE, cats = on ? arr(x.categorias) : [], n = x.quantos || 0;
  if (on) asksExpense();
  $('option-expense').checked = on;
  $('option-expense-st').textContent = !on ? 'O Quanto pagou? entra no GerencIA, na categoria da loja.' : x.aviso || (n ? n + (n === 1 ? ' compra lançada.' : ' compras lançadas.') : 'Vale da próxima compra em diante.');
  $('option-expense-st').className = 'ai-st' + (on && x.aviso ? ' error' : on && n ? ' ok' : '');
  $('option-expense-g').hidden = !cats.length;
  draw(!cats.length ? '' : html`<div class="expense-cats">${EXPENSE_STORES.filter(function(s){ return state.categorias.indexOf(s[0]) >= 0; }).map(function(s){
    var at = state.repor.gasto_cats[s[0]] || (x.escolhidas || {})[s[0]] || '';
    return html`<label for="${'expense-' + s[0]}">${s[1]}<select class="field" id="${'expense-' + s[0]}" data-expense-of="${s[0]}">${at ? '' : html`<option value="">Sem categoria</option>`}${cats.map(function(c){ return html`<option value="${c.id}" ?selected=${live(c.id === at)}>${c.nome}</option>`; })}</select></label>`;
  })}</div>`, $('option-expense-cats'));
}
$('option-expense').addEventListener('change', function(){
  state.repor.gasto = this.checked; EXPENSE_SAID = null;
  var p = save('A compra vira gasto' + (this.checked ? ': ligado' : ': desligado')); renderExpenseOp();
  if (this.checked && p && p.then) p.then(function(){ asksExpense(true); });
});
$('option-expense-cats').addEventListener('change', function(e){
  var s = e.target.closest('[data-expense-of]'); if (!s || !s.value) return;
  state.repor.gasto_cats = Object.assign({}, state.repor.gasto_cats, {[s.dataset.expenseOf]:s.value}); save('Categoria salva');
});
