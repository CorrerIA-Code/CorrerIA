// A Etiqueta de encostar no Opções da rotina e do remédio: Ler agora, encostar o celular na etiqueta, e daí em diante cada toque marca Feito em nome
// de quem encostou (integrations/touch-tags.js). No Editar ela vale na hora, como os Anexos; no Adicionar, vai junto ao salvar. Quem lê é o aplicativo
// do Android (tagReader) ou, fora dele, o do Home Assistant.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { READ_MS, tagKey, tagOfThe } from "../../../../rootfs/app/services/touch-tag.js";
import "../../shared/tag-reader.js"; // os passos do Ler agora no aplicativo do Android (o mesmo arquivo no InventarIA)
import { failedMsg } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";


export const TagMixin = (Base) =>
  class extends Base {
    /** A etiqueta do item da janela; "" sem nenhuma. */
    _tagOf(f) {
      if (f.mode !== "edit") return f.etiqueta || "";
      return (this._ix().etiquetas || {})[tagOfThe(f.raw)] || "";
    }

    _renderTag(f) {
      const { ha, aparelhos: devices } = window.appsDoSite.casa();
      const inApp = window.tagReader.available();
      const isReading = this._etq && this._etq.form === f.uid + f.kind;
      const step = (isReading && this._etq.reading && this._etq.reading.step) || {};
      const has = this._tagOf(f);
      const what = f.kind === "remedio" ? "a dose" : "Feito";
      const hint = isReading
        ? step.hint || "Encoste o celular na etiqueta. Etiqueta nova? Grave antes nas Tags do Home Assistant."
        : has
          ? `Encostar o celular marca ${what} em nome de quem ${ha || inApp || !devices ? "encostou" : f.kind === "remedio" ? "toma" : "faz"}.`
          : inApp || devices
            ? `Encoste o celular numa etiqueta NFC para marcar ${what}.`
            : `Encostar o celular numa etiqueta NFC marca ${what}. ${window.tagReader.needsApp()}`;
      return html`<div class="row ${step.button ? "two-buttons" : ""}" data-etiqueta>
        <div class="grow"><div class="label">Etiqueta de encostar</div><div class="hint" role="status">${hint}</div></div>
        ${step.button ? html`<button type="button" class="btn outline sm" @click=${() => this._etq.reading.press()}>${icon("nfc")}<span>${step.button}</span></button>` : nothing}
        ${isReading
          ? html`<button type="button" class="btn outline sm" @click=${() => this._tagFor()}>${icon("x")}<span>Cancelar</span></button>`
          : has
            ? html`<button type="button" class="btn outline sm" @click=${() => this._tagChange(f, "")}>${icon("x")}<span>Tirar</span></button>`
            : inApp || devices
              ? html`<button type="button" class="btn outline sm" @click=${() => (inApp ? this._readTagInApp(f) : this._tagRead(f))}>${icon("nfc")}<span>Ler agora</span></button>`
              : nothing}
      </div>`;
    }

    /** O Ler agora no aplicativo do Android, que também grava a etiqueta em branco. */
    async _readTagInApp(f) {
      const known = [...Object.values(this._ix().etiquetas || {}), f.etiqueta].filter(Boolean);
      const reading = window.tagReader.start({ known, change: () => this.requestUpdate() });
      const mine = (this._etq = { form: f.uid + f.kind, reading });
      this.requestUpdate();
      let tag = null;
      let failure = null;
      try {
        tag = await reading.done;
      } catch (err) {
        failure = err;
      }
      if (this._etq !== mine) return;
      this._etq = null;
      this.requestUpdate();
      if (failure) return this._showToast(failure.message);
      if (!tag) return this._showToast("Nenhuma etiqueta encostada em 1 minuto");
      if (this._tagStillHere(mine)) await this._tagChange(this._form, tag, this._tagOwner(tag));
    }

    /** O nome do item que já usa a etiqueta; "" sem nenhum. */
    _tagOwner(tag) {
      const ix = this._ix();
      const [key] = Object.entries(ix.etiquetas || {}).find(([, t]) => t === tag) || [];
      const item = key && (ix.catalog || []).find((c) => tagKey(c.kind, c.summary, c.who) === key);
      return item ? item.summary : "";
    }

    /** O Ler agora pelo Home Assistant: espera a etiqueta. O celular que lê pode perder a conexão por um instante: o mesmo pedido continua. */
    async _tagRead(f) {
      const myOwn = (this._etq = { form: f.uid + f.kind, pedido: Math.random().toString(36).slice(2).padEnd(8, "0"), ate: Date.now() + READ_MS });
      this.requestUpdate();
      let r = null;
      let failure = null;
      while (this._etq === myOwn && !r) {
        try {
          r = await this.api.readLabel(myOwn.pedido);
        } catch (err) {
          if (Date.now() >= myOwn.ate) {
            failure = err;
            break;
          }
          await new Promise((ok) => setTimeout(ok, 1000));
        }
      }
      if (this._etq !== myOwn) return;
      this._etq = null;
      this.requestUpdate();
      if (failure) return this._showToast(failedMsg("Não consegui ler a etiqueta", failure));
      if (!r.tag) return this._showToast("Nenhuma etiqueta encostada em 1 minuto");
      if (this._tagStillHere(myOwn)) await this._tagChange(this._form, r.tag, r.de);
    }

    /** A janela aberta ainda é a do item que pediu a etiqueta: a de outro remédio não a recebe. */
    _tagStillHere(reading) {
      return !!this._form && this._form.uid + this._form.kind === reading.form;
    }

    _tagFor() {
      const l = this._etq;
      this._etq = null;
      this.requestUpdate();
      if (l && l.reading) l.reading.cancel();
      else if (l) this.api.stopTag(l.pedido).catch(() => {});
    }

    /** Liga ("" tira) a etiqueta; de: o item que a usava. */
    async _tagChange(f, tag, src = "") {
      const was = this._tagOf(f);
      const name = f.mode === "edit" ? f.raw.summary : "";
      if (f.mode !== "edit") this._setForm({ etiqueta: tag });
      else {
        try {
          await this.api.storeTag(f.origCal, f.uid, tag);
        } catch (err) {
          return this._showToast(failedMsg("Não consegui guardar a etiqueta", err));
        }
      }
      const back = () => this.api.storeTag(f.origCal, f.uid, was).catch((err) => this._showToast(failedMsg("Não consegui ligar de novo", err)));
      const sentence = !tag ? "Etiqueta tirada" : src && src !== name ? `Etiqueta ligada; antes era de ${src}` : "Etiqueta ligada";
      this._showToast(sentence, f.mode === "edit" && !tag ? { label: "Desfazer", run: back } : undefined);
    }
  };
