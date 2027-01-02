/* Os dias de verdade da Reposição: no gráfico real × planejada, um botão abre os itens com o intervalo real já escrito, para conferir e salvar de uma vez. */
import { onWrite } from "../core/new-from-correria.js";
import { toast } from "../api/server.js";
import { bIc } from "../components/title-icons.js";
import { closeDialog, DLG, openDialog, photoJn } from "../components/window.js";
import { arr, $ } from "../core/boot.js";
import { save } from "../core/save.js";
import { state } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { html } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { GR, loadsCharts } from "./charts.js";
import { renderList } from "./list.js";
import { renderRestock } from "./restock.js";

export function adjustDaysButton(b){
  var n = arr(b.ajustar).length;
  return !n ? '' : html`<div class="row-form"><button type="button" class="ghost big" data-real-days>${bIc('repeat')}${n > 1 ? 'Acertar os dias dos ' + n : 'Acertar os dias'}</button></div>`;
}
// os da Reposição de agora: o que saiu dela depois do gráfico fica de fora
export function daysToAdjust(list){
  return arr(list).map(function(x){ return {r:state.reposicao.filter(function(r){ return norm(r.nome) === norm(x.nome); })[0], real:x.real, plan:x.plano}; }).filter(function(x){ return x.r; });
}
// days: o número escrito em cada um; vazio, o item fica como está
export function saveRealDays(rows, days){
  var n = 0;
  rows.forEach(function(x, i){ var d = Number(days[i]); if (!(d >= 1 && d <= 999)) return; x.r.cada = d; x.r.unidade = 'dia'; n++; });
  return n;
}
function openRealDays(){
  var block = arr(GR && GR.blocos).filter(function(b){ return b.id === 'reposicao'; })[0], rows = daysToAdjust(block && block.ajustar); if (!rows.length) return;
  openDialog('Acertar os dias', 'gr-reposicao', html`<form class="window-form" id="real-days" novalidate><p class="hint">Os dias de verdade, pelas últimas compras. Apague o número do que deve ficar como está.</p><ul class="rows">${rows.map(function(x){
    return html`<li class="row"><label class="r-name">${x.r.nome}<small>Hoje, a cada ${x.plan} dias</small></label><span class="real-day"><input class="field num" type="text" inputmode="numeric" maxlength="3" autocomplete="off" value="${x.real}" aria-label="Dias de ${x.r.nome}">dias</span></li>`; })}</ul><div
    class="row-form window-actions"><button type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`, null, true);
  DLG.foto = photoJn(); DLG.salvar = function(){ $('real-days').requestSubmit(); };
  $('real-days').addEventListener('submit', function(e){
    e.preventDefault();
    var fields = [].slice.call(this.querySelectorAll('input')), wrong = fields.filter(function(f){ return f.value.trim() && !(Number(f.value) >= 1); })[0];
    if (wrong){ toast('Escreva os dias com um número.'); refuse(wrong); return; }
    var n = saveRealDays(rows, fields.map(function(f){ return f.value.trim(); }));
    DLG.foto = null;
    if (!n){ closeDialog(); return; }
    onWrite(closeDialog);
    Promise.resolve(save(n > 1 ? n + ' itens com os dias de verdade' : 'Dias acertados')).then(loadsCharts);
    renderRestock(); renderList();
  });
}
document.addEventListener('click', function(e){ if (e.target.closest('[data-real-days]')) openRealDays(); });
