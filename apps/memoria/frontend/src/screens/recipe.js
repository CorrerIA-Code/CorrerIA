// Na Nova folha, a Receita da internet. A pessoa cola o link, o servidor abre a página (integrations/web-page.js, services/recipe.js), e a folha
// chega à Revisar folha com os ingredientes e o modo de preparo. A foto fica ao lado e entra embaixo do nome ao adicionar.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { enterKey, prepareImage } from "../helpers/util.js";
import { putPhotos } from "../../../rootfs/app/helpers/writing.js";
import { icon } from "../helpers/icon.js";
import { HouseNumbers } from "../shared/number-options.js";


export const INTERNET_RECIPE = "Receita da internet";

/** A foto que veio do site, em base64, reduzida e em JPEG, como a da câmera; null se este aparelho não a abre. */
export async function sitePhoto(photo, side) {
  if (!photo || !photo.data) return null;
  try {
    const bytes = Uint8Array.from(atob(photo.data), (c) => c.charCodeAt(0));
    const { blob, url } = await prepareImage(new Blob([bytes], { type: photo.mime }), side);
    return blob.type === "image/jpeg" ? { blob, url } : null;
  } catch {
    return null;
  }
}

export const RecipeMixin = (Base) =>
  class extends HouseNumbers(Base) {
    _hasRecipe() {
      return this._app("receita_on", false) === true;
    }

    _openRecipe() {
      this._stepEnter(); // o Voltar volta para as opções
      this._setForm({ step: "receita", url: "", error: null, note: null });
      this._cursorNo('.sheet textarea[aria-label="Link da receita"]');
    }

    async _pastesRecipe() {
      try {
        const t = (await navigator.clipboard.readText()).trim();
        if (!t) throw new Error("vazio");
        this._setForm({ url: t, error: null });
      } catch {
        this._cursorNo('.sheet textarea[aria-label="Link da receita"]');
        this._showToast("Toque e segure no campo para colar");
      }
    }

    async _searchRecipe() {
      const url = (this._form.url || "").trim();
      if (!url) return this._refuse("url");
      const token = (this._importToken = Date.now());
      const isValid = () => token === this._importToken && this._sheet === "new";
      this._setForm({ step: "loading", prevStep: "receita", loadingText: "Lendo a receita…", error: null, note: null });
      try {
        const r = await this.api.receita(url);
        const photo = await sitePhoto(r.foto, this._photoSide());
        if (!isValid()) return photo && URL.revokeObjectURL(photo.url);
        this._haptic("success");
        this._setForm({ step: "review", receita: true, result: r.texto, foto: photo, provider: r.provider || null, note: r.passos ? null : "O site não trouxe o modo de preparo. O link dele está no fim da folha." });
      } catch (err) {
        if (isValid()) this._setForm({ step: "receita", error: err.message || "Não consegui ler a receita. Tente de novo." });
      }
    }

    /** Quem voltou da receita e trouxe a folha de outro jeito (a mensagem, a fala, as fotos): a foto da receita não vai nela. */
    _leavesRecipe() {
      const { foto: photo, receita } = this._form;
      if (photo) URL.revokeObjectURL(photo.url);
      if (photo || receita) this._setForm({ foto: null, receita: false });
    }

    /** O Adicionar da Revisar folha com a foto: ela vai para o servidor, e a marca entra embaixo do nome. */
    async _createsWithPhoto(text, other) {
      const { foto: photo, busy } = this._form;
      if (busy) return;
      const token = (this._importToken = Date.now());
      this._setForm({ busy: true });
      let t = text.trim();
      let wasDone = true;
      try {
        t = putPhotos(t, 0, [(await this.api.mandaFoto(photo.blob)).id]);
      } catch {
        wasDone = false;
      }
      if (token !== this._importToken || this._sheet !== "new") return; // a janela fechou no meio
      URL.revokeObjectURL(photo.url);
      this._setForm({ foto: null, busy: false });
      await this._createFromText(t, other);
      if (!wasDone) this._showToast("A folha foi criada, mas a foto não foi guardada.");
    }

    _renderRecipeStep(goBack) {
      const f = this._form;
      const error = f.error || (this._missing === "url" ? "Cole o link da receita." : "");
      return html`
        ${this._sheetHead(INTERNET_RECIPE, goBack)}
        <label class="field">
          <span class="flabel">${icon("link", "lbl-ic")}Link</span>
          <textarea class="grow" rows="1" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" data-obrigatorio="url" aria-required="true" aria-invalid=${error ? "true" : "false"} .value=${f.url || ""} placeholder="https://…" aria-label="Link da receita" @input=${(e) => this._setForm({ url: e.target.value, error: null })} @keydown=${(e) => enterKey(e) && (e.preventDefault(), this._searchRecipe())}></textarea>
          ${error ? html`<span class="field-error" role="alert">${error}</span>` : nothing}
        </label>
        <div class="sheet-actions">
          <button class="btn outline" @click=${() => this._pastesRecipe()}>${icon("clipboard-paste")}Colar</button>
          <button class="btn primary" @click=${() => this._searchRecipe()}>${icon("search")}Buscar</button>
        </div>
      `;
    }

    /** Mais › Configurações › Opções › Nova folha (desligada de início). */
    _renderNewOptions() {
      return html`<div class="panel" id="nova-folha">
        ${this._secHead("notebook-pen", "Nova folha")}
        <div class="row switch-row">
          <div class="grow"><div class="label">${icon("chef-hat", "lbl-ic")}${INTERNET_RECIPE}</div><div class="hint" style="white-space:normal">Cole o link, e a folha sai com a foto, os ingredientes e o modo de preparo, sem a propaganda.</div></div>
          ${this._switch(this._hasRecipe(), INTERNET_RECIPE, (e) => this._saveSettings({ app: { receita_on: e.target.checked ? true : null } }))}
        </div>
      </div>`;
    }
  };
