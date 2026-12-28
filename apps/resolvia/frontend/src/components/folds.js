// Os cartões e os campos que abrem e fecham, e o que cada aparelho lembra deles. Mixed into <resolvia-panel>.
import { html } from "../../vendor/lit-all.min.js";
import { FoldsBase } from "../shared/folds.js";
import { fieldKeyOf } from "../core/resolvia-panel.js";

/**
 * In a window, each field of choices (Trazer de mensagem ou foto, Prazo, Horário, Cômodo, Equipamento, Quem faz, Pontos, Repete, Lista…) folds with
 * a tap on its title: closed, only what is chosen shows. The device keeps the closed ones (resolvia-campos), by the title (Cômodos is Cômodo).
 */
// 2.177.0 (um nome para cada coisa, como no CronologIA): o que o aparelho guardou fechado com o nome de antes continua fechado
const CAMPO_ERA = { Nota: "Observaçõe", Repetir: "Repete" };

export const FoldsMixin = (Base) => class extends FoldsBase(Base) {
  _chaveDoCampo(field) {
    return fieldKeyOf(field);
  }

  /** Também a Cor e o Ícone do Personalizar, as Observações (o textarea com data-fold), o Onde e os Passos. */
  get _camposQueFecham() {
    return `${super._camposQueFecham}, :scope > .icon-grid, :scope > .seg, :scope > textarea[data-fold], :scope > .passos-linhas`;
  }
  _campoEra(k) {
    return CAMPO_ERA[k] || k;
  }

  /** O botão do dobrartudo.js (o mesmo em todos os apps), à direita; linha: numa linha só dele (sem: dentro da linha da contagem). */
  _dobrarTudo(cabecas, linha = true, min = 1, todas = false) {
    const b = html`<button type="button" class="dobrar-tudo" data-cabecas=${cabecas} data-escopo=".page" data-min=${min} ?data-todas=${todas} hidden></button>`;
    return linha ? html`<div class="dobrar-linha">${b}</div>` : b;
  }
};
