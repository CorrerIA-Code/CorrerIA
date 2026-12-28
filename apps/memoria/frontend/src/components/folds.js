// Os cartões e os campos que abrem e fecham, e o que cada aparelho lembra deles. Mixed into <memoria-app>.
import { FoldsBase } from "../shared/folds.js";
import { fieldKeyOf } from "../core/memoria-app.js";

export const FoldsMixin = (Base) => class extends FoldsBase(Base) {
  _chaveDoCampo(field) {
    return fieldKeyOf(field);
  }

  /** Também os papéis, os horários, o Equipamento de um só e o Onde. */
  get _camposQueFecham() {
    return `${super._camposQueFecham}, :scope > .papers, :scope > .time-list, :scope > .eq-sel, :scope > .seg.where`;
  }
};
