// O ⋯ da folha › Pôr na lista de compras. Os itens da folha (services/ingredients.js), cada um com o círculo e o nome para corrigir, vão para a
// lista do EconomIA. O que já está nela ou foi comprado há poucos dias vem desmarcado.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { plural } from "../helpers/util.js";
import { again } from "../shared/search.js";
import { weekItems } from "../../../rootfs/app/services/week-menu.js";
import { withWhatHas, sheetItems } from "../../../rootfs/app/services/ingredients.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const capitalize = (s) => s && s[0].toUpperCase() + s.slice(1);

export const ShoppingMixin = (Base) =>
  class extends Base {
    /** A linha do ⋯ aparece: o EconomIA aceita os itens daqui e a folha tem o que comprar. */
    _hasShopping(page) {
      return this._compras === true && sheetItems(page.text).length > 0;
    }

    _openShoppingList(id) {
      const page = this._page(id);
      return page ? this._openShopping(id, sheetItems(page.text)) : this._closeSheet();
    }

    /** O Pôr tudo na lista do Cardápio da semana: os ingredientes de todas as receitas dos próximos dias. */
    _openWeekShopping(b) {
      return this._openShopping(`semana:${b.id}`, weekItems(this._data, b, this._today()));
    }

    _openShopping(src, items) {
      this._openSubSheet("compras", { page: src, da_folha: items, itens: null, error: null });
      return this._readShopping();
    }

    async _readShopping() {
      const { page, da_folha: fromSheet } = this._form;
      const opened = () => this._sheet === "compras" && this._form.page === page;
      try {
        const { itens: items } = await this.api.comprasSaber(fromSheet.map((i) => i.nome));
        if (opened()) this._setForm({ itens: withWhatHas(fromSheet, items), error: null });
      } catch (err) {
        if (opened()) this._setForm({ error: this._whyShopping(err) });
      }
    }

    /** O que o servidor disse do EconomIA; sem o servidor, o motivo de sempre. */
    _whyShopping(err) {
      return String(err.code || "").startsWith("economia") ? err.message : this._whyNotCame(err);
    }

    _purchaseChanges(n, change) {
      this._setForm({ itens: this._form.itens.map((x, i) => (i === n ? { ...x, ...change } : x)) });
    }

    async _putOnList() {
      const f = this._form;
      if (f.busy || !f.itens) return;
      const names = f.itens.filter((i) => i.on).map((i) => i.nome.trim()).filter((n) => n.length > 1);
      if (!names.length) return this._showToast("Marque pelo menos um item.");
      this._setForm({ busy: true });
      try {
        const { postos: gasStations, novos: newOnes, lista: itemList } = await this.api.comprasPor(names);
        this._closeSheet();
        this._haptic("success");
        const where = itemList ? `na lista ${itemList}` : "na lista de compras";
        if (!gasStations.length) this._showToast(names.length === 1 ? `O item já estava ${where}` : `Os itens já estavam ${where}`);
        else this._showToast(`${plural(gasStations.length, "item posto", "itens postos")} ${where}`, newOnes.length ? { label: "Desfazer", run: () => this._removeFromList(newOnes) } : null);
      } catch (err) {
        if (this._sheet === "compras") this._setForm({ busy: false });
        this._showToast(this._whyShopping(err));
      }
    }

    async _removeFromList(names) {
      try {
        await this.api.comprasTirar(names);
        this._showToast(names.length === 1 ? "Item fora da lista de compras" : "Itens fora da lista de compras");
      } catch (err) {
        this._showToast(this._whyShopping(err));
      }
    }

    _renderShopping() {
      const f = this._form;
      const n = (f.itens || []).filter((i) => i.on).length;
      return html`
        ${this._sheetHead("Pôr na lista de compras", null, "shopping-cart")}
        ${f.error
          ? again(f.error, () => (this._setForm({ error: null }), this._readShopping()))
          : !f.itens
            ? html`<div class="imp-loading"><span class="spin">${icon("loader-circle")}</span><span>Carregando…</span></div>`
            : html`<p class="sheet-note top">Confira o nome de cada produto. A quantidade não vai.</p>
                <div class="shopping">${f.itens.map((i, k) => this._renderPurchase(i, k))}</div>
                <div class="sheet-actions">
                  <button class="btn outline" @click=${() => this._sheetBack()}>${icon("x")}Cancelar</button>
                  <button class="btn primary" ?disabled=${f.busy} @click=${() => this._putOnList()}>${icon("plus")}${f.busy ? "Pondo…" : n ? `Pôr ${plural(n, "item", "itens")}` : "Pôr na lista"}</button>
                </div>`}
      `;
    }

    _renderPurchase(i, k) {
      const underneath = capitalize([i.linha.toLowerCase() === i.nome.toLowerCase() ? "" : i.linha, i.diz].filter(Boolean).join(" · "));
      return html`<div class="field purchase ${i.on ? "" : "off"}">
        <button class="purchase-brand" role="checkbox" aria-checked=${i.on ? "true" : "false"} aria-label=${i.nome || i.linha} @click=${() => this._purchaseChanges(k, { on: !i.on })}><span class="sel-mark ${i.on ? "on" : ""}">${i.on ? icon("check") : nothing}</span></button>
        <div class="purchase-txt">
          <input type="text" maxlength="120" autocomplete="off" aria-label="Nome do produto de ${i.linha}" .value=${i.nome} @input=${(e) => this._purchaseChanges(k, { nome: e.target.value, on: true, diz: "" })} />
          ${underneath ? html`<span class="field-hint">${underneath}</span>` : nothing}
        </div>
      </div>`;
    }
  };

export const shoppingStyles = `
  .shopping { display: grid; gap: 12px; }
  .sheet .field.purchase { flex-direction: row; align-items: flex-start; gap: 4px; margin: 0; }
  .purchase-brand { flex: none; display: grid; place-items: center; width: 44px; height: 50px; margin-left: -9px; padding: 0; border: 0; background: none; cursor: pointer; }
  .purchase-txt { flex: 1; min-width: 0; }
  .purchase-txt > input { width: 100%; }
  .purchase-txt > .field-hint { display: block; margin: 4px 2px 0; overflow-wrap: anywhere; }
  .purchase.off .purchase-txt > input { color: var(--rv-muted); }
  .shopping + .sheet-actions { margin-top: 18px; }
  @media (min-width: 1000px) { .shopping { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 24px; } }
`;
