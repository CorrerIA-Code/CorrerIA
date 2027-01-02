/* «Peça o CPF na nota», no alto do Comprar agora: só nos estados que devolvem algo, e um toque esconde de vez. */
import { INVOICE_PROGRAM } from "../core/server-data.js";
import { save } from "../core/save.js";
import { MODE, state } from "../core/state.js";
import * as icons from "../shared/icon-set.js";
import { html } from "../shared/lit.js";
import programs from "../../app/tables/invoice-programs.json";
import { drawIcon } from "./icons.js";

// na página solta, o estado do exemplo
function programHere(){ return MODE === 'addon' ? INVOICE_PROGRAM : programs.data.programas.filter(function(p){ return p.uf === 'ES'; })[0] || null; }
export function invoiceNote(){
  var p = programHere(); if (!p || state.opcoes.sem_cpf_nota) return '';
  return html`<div class="invoice-note" id="invoice-note">${drawIcon(icons.RECEIPT)}<p>Peça o CPF na nota: aqui, ${p.volta}. <a class="site" href="${p.pagina}" target="_blank" rel="noopener">${p.nome}</a> · <button type="button" class="link" id="invoice-hide">Não mostrar mais</button></p></div>`;
}
document.addEventListener('click', function(e){
  if (!e.target.closest('#invoice-hide')) return;
  state.opcoes.sem_cpf_nota = true; document.getElementById('invoice-note').remove(); save('O lembrete do CPF na nota não aparece mais');
});
