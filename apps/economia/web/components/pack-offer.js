/* A pergunta da embalagem que compensa: «Galão de 5 L: R$ 62,41 a mais agora, R$ 1,51 a menos por litro», com o Levar. Quem pede um litro leva um litro,
   e o galão é de quem quiser. */
import { brl } from "../core/boot.js";
import { G, state } from "../core/state.js";
import { html } from "../shared/lit.js";
import { bIc } from "./title-icons.js";

/* t: o takeOf do item; dc: a dica do bestSize. Nada quando a pessoa já escolheu, ou quando não sai mais barato por litro, quilo ou unidade */
export function packTxt(t, dc){
  if (!dc || t.es || !t.y) return '';
  var less = Math.round((t.y.v / dc.q0 - dc.porUn) * 100) / 100, more = Math.round((dc.total - t.v) * 100) / 100;
  return less < 0.01 ? '' : dc.como + (dc.id === t.y.id ? '' : ' no ' + G[dc.id].nome) + ': ' + (more ? brl.format(Math.abs(more)) + (more > 0 ? ' a mais' : ' a menos') + ' agora' : 'pelo mesmo preço')
    + ', ' + brl.format(less) + ' a menos por ' + dc.un;
}
export function packOffer(t, dc){
  var txt = packTxt(t, dc); if (!txt) return '';
  return html`<div class="pack-offer num"><span>${txt}</span>${
    dc.packs === 1 ? html`<button type="button" class="ghost" data-esc-i="${state.lista.indexOf(t.it)}" data-esc-rede="${dc.id}" data-esc-q="${dc.q}" data-esc-obs="${dc.obs}">${bIc('check')}Levar</button>` : ''}</div>`;
}
/* A embalagem que a pessoa escolheu levar, com a volta */
export function packTaken(t){
  var e = t.it.escolha;
  if (!t.es || !e || !e.q || e.sim) return '';
  return html`<div class="pack-offer is-taken"><span>${t.es.emb}, sua escolha</span><button type="button" class="link" data-desescolher="${state.lista.indexOf(t.it)}">Desfazer</button></div>`;
}
