// Os cartões e os campos que fecham pelo título, no ResolvIA e no MemorIA (o CronologIA, com o mosaico, tem o dele). O que ficou
// fechado vale para o aparelho.
import { APP } from "../core/app.js";
import { paintFieldVals } from "./field-value.js";

const FOLD_KEY = `${APP.chave}-fechadas`;
const FIELD_KEY = `${APP.chave}-campos`;

export const FoldsBase = (Base) =>
  class extends Base {
    /** Os campos de uma janela que fecham: os de escolha, e os que cada app disser. */
    get _camposQueFecham() {
      return ":scope > .chip-row, :scope > .tag-swatches, :scope > .opt-rows, :scope > .eq-pick";
    }
    _campoEra(k) {
      return k;
    }

    /** Each card with a heading folds: closed ones show only the heading (the arrow turns). */
    _applyFolds() {
      const root = this.renderRoot;
      if (!root || !root.querySelectorAll) return;
      const shut = this._closedCards();
      for (const head of root.querySelectorAll(".panel > .mais-head")) {
        const card = head.parentElement;
        const key = foldKeyOf(card);
        if (!key) continue;
        // Um cartão com o data-inicio-fechado (as Inativas de Mais › Listas) começa fechado, e a chave guardada diz que a pessoa abriu; procurando
        // (.buscando), fica aberto
        const off = shut.has(key) !== card.hasAttribute("data-inicio-fechado") && !card.classList.contains("buscando");
        card.classList.add("dobra");
        card.classList.toggle("fechada", off);
        head.setAttribute("role", "button");
        // Fora do Tab; o toque e o clique continuam
        head.setAttribute("tabindex", "-1");
        head.setAttribute("aria-expanded", off ? "false" : "true");
      }
    }

    /** The sections closed on this device (a tap on the heading closes or opens; kept for the next time). */
    _closedCards() {
      if (!this._fechadas) {
        try {
          this._fechadas = new Set(JSON.parse(localStorage.getItem(FOLD_KEY) || "[]"));
        } catch {
          this._fechadas = new Set();
        }
      }
      return this._fechadas;
    }

    _toggleFold(head) {
      const key = foldKeyOf(head.parentElement);
      if (!key) return;
      const shut = this._closedCards();
      if (shut.has(key)) shut.delete(key);
      else shut.add(key);
      try {
        localStorage.setItem(FOLD_KEY, JSON.stringify([...shut]));
      } catch {
        /* private window: only for now */
      }
      this._haptic("light");
      // O título tocado fica no mesmo lugar da tela, também no fim da página (o steady-title.js)
      window.semPular.segurar(head);
      this._applyFolds();
      window.semPular.acertar();
    }

    /** The fields of choices of the windows fold (see _chaveDoCampo). */
    _applyFieldFolds() {
      const root = this.renderRoot;
      if (!root || !root.querySelectorAll) return;
      const shut = this._closedFields();
      for (const field of root.querySelectorAll(".sheet .field")) {
        const lab = field.querySelector(":scope > .flabel");
        if (!lab || !field.querySelector(this._camposQueFecham)) continue;
        const key = this._chaveDoCampo(field);
        if (!key) continue;
        const off = shut.has(key);
        field.classList.add("dobravel");
        field.classList.toggle("shut", off);
        lab.setAttribute("role", "button");
        lab.setAttribute("tabindex", "-1");
        lab.setAttribute("aria-expanded", off ? "false" : "true");
      }
      // closed, what is chosen or written comes after the title ("Lista · Casa"), as in the CronologIA
      paintFieldVals(root);
    }

    _closedFields() {
      if (!this._camposFechados) {
        try {
          this._camposFechados = new Set(JSON.parse(localStorage.getItem(FIELD_KEY) || "[]").map((k) => this._campoEra(k)));
        } catch {
          this._camposFechados = new Set();
        }
      }
      return this._camposFechados;
    }

    _toggleField(lab) {
      const key = this._chaveDoCampo(lab.parentElement);
      if (!key) return;
      const shut = this._closedFields();
      if (shut.has(key)) shut.delete(key);
      else shut.add(key);
      try {
        localStorage.setItem(FIELD_KEY, JSON.stringify([...shut]));
      } catch {
        /* private window: only for now */
      }
      this._haptic("light");
      this._applyFieldFolds();
    }
  };

export const foldKeyOf = (card) => {
  if (!card) return "";
  const h2 = card.querySelector(":scope > .mais-head h2");
  return card.id || (card.dataset && card.dataset.card) || (h2 ? h2.textContent.trim() : "");
};
