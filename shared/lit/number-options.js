// Os números das Configurações que cada casa escolhe (number-field.js), com a cara dos módulos em Lit: quem mostra um deles (os Dados, o Falar) e quem usa (as
// fotos, o microfone) parte daqui.
import { html, live } from "../../vendor/lit-all.min.js";
import { APP } from "../core/app.js";
import { icon } from "../helpers/icon.js";
import { COPY_NUMBERS, DELETED_NUMBERS, HISTORY_NUMBERS, numberFields, PHOTO_NUMBERS, VOICE_NUMBERS } from "./number-field.js";

export const HouseNumbers = (Base) =>
  class extends Base {
    /** Os campos de número das cópias: quantas guardar, de quanto em quanto tempo e quanto deixar livre. */
    get _copyNumbers() {
      return (this._numberFields ||= numberFields({
        html,
        live,
        look: {
          field: "field", group: "chip-row grid number-choice", choice: "pick", other: "time-row", input: "num", error: "field-hint",
          label: (ic, title) => html`<span class="flabel">${icon(ic, "lbl-ic")}${title}</span>`, ic: (name) => icon(name), redraw: () => this.requestUpdate(),
          rowIc: (name) => icon(name, "lbl-ic"), arrow: () => icon("chevron-down", "arrow"), box: (fields) => html`<div class="sub-box">${fields}</div>`, ...APP.numeros,
        },
        save: (key, n) => this._storesOptions({ [key]: n }),
      }));
    }
    /** O lado maior de uma foto nova, em pixels. */
    _photoSide() {
      return this._app("foto_lado", null) || PHOTO_NUMBERS.foto_lado.start;
    }
    _copyValues() {
      return Object.fromEntries(Object.keys({ ...COPY_NUMBERS, ...DELETED_NUMBERS, ...HISTORY_NUMBERS, ...VOICE_NUMBERS, ...PHOTO_NUMBERS }).map((key) => [key, this._app(key, null) ?? undefined]));
    }
  };
