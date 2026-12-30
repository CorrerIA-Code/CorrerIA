// Os cartões e os campos que abrem e fecham, e o que cada aparelho lembra deles. Mixed into <resolvia-panel>.
import { html } from "../../vendor/lit-all.min.js";
import { FoldsBase } from "../shared/folds.js";
import { fieldKeyOf } from "../core/labels.js";

/**
 * In a window, each field of choices (Trazer de mensagem ou foto, Prazo, Horário, Cômodo, Equipamento, Quem faz, Pontos, Repete, Lista…) folds with
 * a tap on its title: closed, only what is chosen shows. The device keeps the closed ones (resolvia-campos), by the title (Cômodos is Cômodo).
 */
// O que o aparelho guardou fechado com o nome de antes continua fechado
const FIELD_WAS = { Nota: "Observaçõe", Repetir: "Repete" };

export const FoldsMixin = (Base) => class extends FoldsBase(Base) {
  _fieldKey(field) {
    return fieldKeyOf(field);
  }

  /** Também a Cor e o Ícone do Personalizar, as Observações (o textarea com data-fold), o Onde e os Passos. */
  get _fieldsThatClose() {
    return `${super._fieldsThatClose}, :scope > .icon-grid, :scope > .seg, :scope > textarea[data-fold], :scope > .instructions-lines`;
  }
  _fieldWas(k) {
    return FIELD_WAS[k] || k;
  }

  /** O botão do fold-all.js (o mesmo em todos os apps), à direita; linha: numa linha só dele (sem: dentro da linha da contagem). */
  _foldAll(heads, row = true, min = 1, everyOne = false) {
    const b = html`<button type="button" class="fold-all-button" data-cabecas=${heads} data-escopo=".page" data-min=${min} ?data-todas=${everyOne} hidden></button>`;
    return row ? html`<div class="fold-all-line">${b}</div>` : b;
  }
};
