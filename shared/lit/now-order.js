// Agora › Ordem dos cartões, no ResolvIA e no CronologIA: arrastar, subir, descer, tirar e pôr de volta.
import { dragCard } from "./card-order.js";

export const NowOrderBase = (Base) =>
  class extends Base {
    /** Pela alça, como os itens de uma lista (o _dragStart); o «row-move» é o Alt com as setas (accessibility.js). */
    _cardDragStart(ev, drop = (id, to) => this._dropNowCard(id, to)) {
      dragCard(ev, drop);
    }

    /** A card dropped where another one was (dragging): it goes to that place in the whole order. */
    _dropNowCard(id, to) {
      const ids = this._nowOrder();
      const i = ids.indexOf(id);
      const j = ids.indexOf(to);
      if (i < 0 || j < 0 || i === j) return;
      ids.splice(i, 1);
      ids.splice(j, 0, id);
      this._saveNowOrder(ids);
    }

    /** Swaps the card with the one next to it in the list on the screen (`to`: its id; a number, how many places). */
    _moveNowCard(id, to) {
      const ids = this._nowOrder();
      const i = ids.indexOf(id);
      const j = typeof to === "number" ? i + to : ids.indexOf(to);
      if (i < 0 || j < 0 || j >= ids.length) return;
      [ids[i], ids[j]] = [ids[j], ids[i]];
      this._saveNowOrder(ids);
    }

    _showNowCard(id, on) {
      const h = [...this._nowHidden()].filter((x) => x !== id);
      if (!on) h.push(id);
      const all = { ...(this._app("now_hidden", null) || {}) };
      if (h.length) all[this._nowKey()] = h;
      else delete all[this._nowKey()];
      this._saveAppPrefs({ now_hidden: Object.keys(all).length ? all : null });
    }

    // Os cartões que a pessoa escondeu (app.now_hidden, como o now_order: {usuário ou "": [ids]}). Saem do Agora e ficam na Ordem dos cartões com a
    // chave Mostrar desligada.
    _nowHidden() {
      const ids = (this._app("now_hidden", null) || {})[this._nowKey()];
      return new Set(Array.isArray(ids) ? ids.filter((id) => this._nowCards().includes(id)) : []);
    }

    _saveNowOrder(ids) {
      const all = { ...(this._app("now_order", null) || {}) };
      if (ids && ids.join() !== this._nowCards().join()) all[this._nowKey()] = ids;
      else delete all[this._nowKey()];
      this._saveAppPrefs({ now_order: Object.keys(all).length ? all : null });
    }

    _nowOrder() {
      return this._applyNowOrder((this._app("now_order", null) || {})[this._nowKey()]);
    }
  };
