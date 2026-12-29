// Na Nova folha, a Receita da internet. A pessoa cola o link, o servidor abre a página (integrations/web-page.js, services/recipe.js), e a folha
// chega à Revisar folha com os ingredientes e o modo de preparo. A foto fica ao lado e entra embaixo do nome ao adicionar.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { enterKey, prepareImage } from "../helpers/util.js";
import { LADO_DA_FOTO } from "../components/photos.js";
import { poeFotos } from "../../../rootfs/app/helpers/writing.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

export const RECEITA_DA_INTERNET = "Receita da internet";

/** A foto que veio do site, em base64, reduzida e em JPEG, como a da câmera; null se este aparelho não a abre. */
export async function fotoDoSite(foto) {
  if (!foto || !foto.data) return null;
  try {
    const bytes = Uint8Array.from(atob(foto.data), (c) => c.charCodeAt(0));
    const { blob, url } = await prepareImage(new Blob([bytes], { type: foto.mime }), LADO_DA_FOTO);
    return blob.type === "image/jpeg" ? { blob, url } : null;
  } catch {
    return null;
  }
}

export const ReceitaMixin = (Base) =>
  class extends Base {
    _temReceita() {
      return this._app("receita_on", false) === true;
    }

    _abreReceita() {
      this._passoEntra(); // o Voltar volta para as opções
      this._setForm({ step: "receita", url: "", error: null, note: null });
      this._cursorNo('.sheet textarea[aria-label="Link da receita"]');
    }

    async _colaReceita() {
      try {
        const t = (await navigator.clipboard.readText()).trim();
        if (!t) throw new Error("vazio");
        this._setForm({ url: t, error: null });
      } catch {
        this._cursorNo('.sheet textarea[aria-label="Link da receita"]');
        this._showToast("Toque e segure no campo para colar");
      }
    }

    async _buscaReceita() {
      const url = (this._form.url || "").trim();
      if (!url) return this._recusar("url");
      const token = (this._importToken = Date.now());
      const vale = () => token === this._importToken && this._sheet === "new";
      this._setForm({ step: "loading", prevStep: "receita", loadingText: "Lendo a receita…", error: null, note: null });
      try {
        const r = await this.api.receita(url);
        const foto = await fotoDoSite(r.foto);
        if (!vale()) return foto && URL.revokeObjectURL(foto.url);
        this._haptic("success");
        this._setForm({ step: "review", receita: true, result: r.texto, foto, provider: r.provider || null, note: r.passos ? null : "O site não trouxe o modo de preparo. O link dele está no fim da folha." });
      } catch (err) {
        if (vale()) this._setForm({ step: "receita", error: err.message || "Não consegui ler a receita. Tente de novo." });
      }
    }

    /** O Adicionar da Revisar folha com a foto: ela vai para o servidor, e a marca entra embaixo do nome. */
    async _criaComFoto(texto, outro) {
      const { foto, busy } = this._form;
      if (busy) return;
      const token = (this._importToken = Date.now());
      this._setForm({ busy: true });
      let t = texto.trim();
      let foi = true;
      try {
        t = poeFotos(t, 0, [(await this.api.mandaFoto(foto.blob)).id]);
      } catch {
        foi = false;
      }
      if (token !== this._importToken || this._sheet !== "new") return; // a janela fechou no meio
      URL.revokeObjectURL(foto.url);
      this._setForm({ foto: null, busy: false });
      await this._createFromText(t, outro);
      if (!foi) this._showToast("A folha foi criada, mas a foto não foi guardada.");
    }

    _renderPassoReceita(voltar) {
      const f = this._form;
      const erro = f.error || (this._falta === "url" ? "Cole o link da receita." : "");
      return html`
        ${this._sheetHead(RECEITA_DA_INTERNET, voltar)}
        <label class="field">
          <span class="flabel">${icon("link", "lbl-ic")}Link</span>
          <textarea class="grow" rows="1" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" data-obrigatorio="url" aria-required="true" aria-invalid=${erro ? "true" : "false"} .value=${f.url || ""} placeholder="https://…" aria-label="Link da receita" @input=${(e) => this._setForm({ url: e.target.value, error: null })} @keydown=${(e) => enterKey(e) && (e.preventDefault(), this._buscaReceita())}></textarea>
          ${erro ? html`<span class="field-error" role="alert">${erro}</span>` : nothing}
        </label>
        <div class="sheet-actions">
          <button class="btn outline" @click=${() => this._colaReceita()}>${icon("clipboard-paste")}Colar</button>
          <button class="btn primary" @click=${() => this._buscaReceita()}>${icon("search")}Buscar</button>
        </div>
      `;
    }

    /** Mais › Configurações › Opções › Nova folha (desligada de início). */
    _renderOpcoesNova() {
      return html`<div class="panel" id="nova-folha">
        ${this._secHead("notebook-pen", "Nova folha")}
        <div class="row switch-row">
          <div class="grow"><div class="label">${icon("chef-hat", "lbl-ic")}${RECEITA_DA_INTERNET}</div><div class="hint" style="white-space:normal">Cole o link, e a folha sai com a foto, os ingredientes e o modo de preparo, sem a propaganda.</div></div>
          ${this._switch(this._temReceita(), RECEITA_DA_INTERNET, (e) => this._saveSettings({ app: { receita_on: e.target.checked ? true : null } }))}
        </div>
      </div>`;
    }
  };
