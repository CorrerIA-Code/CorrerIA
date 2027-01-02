/* O Não mostrar mais do CPF na nota: esconde de vez, para a casa toda. */
import { save } from "../core/save.js";
import { state } from "../core/state.js";

document.addEventListener('click', function(e){
  if (!e.target.closest('#invoice-hide')) return;
  state.opcoes.sem_cpf_nota = true; document.getElementById('invoice-note').remove(); save('O lembrete do CPF na nota não aparece mais');
});
