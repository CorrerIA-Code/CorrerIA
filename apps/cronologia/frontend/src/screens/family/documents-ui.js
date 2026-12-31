// Os documentos que vencem: a lista de cada pessoa e pet (Mais › Família), a janela de um documento (a validade e, se quiser, a foto, nos Anexos), o
// cartão do Agora, a linha vermelha do cartão das Férias e as opções. As contas ficam em services/document-rules.js; o que se guarda, em
// people[nome].docs (nunca o número).
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { withName, ofTrip, inOrder, MAX_DOCS, docName, newIdFor, pendingItems, docsSummary, situation, KINDS, kindsOf } from "../../../../rootfs/app/services/document-rules.js";
import { personColor } from "./calendar-owners.js";
import { datePickField } from "../../components/date-picker.js";
import { failedMsg } from "../../helpers/util.js";
import { daysBeforeField, noticeHourField } from "../settings/house-hours-ui.js";
import { icon } from "../../helpers/icon.js";

const initial = (n) => (n || "?").trim().charAt(0).toUpperCase();
const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);

export const DocumentsMixin = (Base) =>
  class extends Base {
    _docOptions() {
      return { on: false, avisar: false, ...(this._app("documentos", null) || {}) };
    }

    _docsOf(name) {
      return ((this._app("people", null) || {})[this._personKey(name)] || {}).docs || [];
    }

    _docAvatar(who, pet) {
      return html`<span class="avatar pc" style=${personColor(this, who)} aria-hidden="true">${pet ? icon("paw-print") : initial(who)}</span>`;
    }

    /** O que venceu ou vence em até 30 dias (o cartão do Agora e o número vermelho). */
    _docPending() {
      return this._docOptions().on && !this._fullOn() ? pendingItems(this._app("people", null) || {}, this._vacToday()) : [];
    }

    /** O passaporte e o visto que não valem até o fim da viagem com voo marcado. Na Tela cheia, não. */
    _travelDoc() {
      if (!this._docOptions().on || this._fullOn()) return [];
      const outside = this._away();
      return ofTrip(this._app("people", null) || {}, (this._voos && this._voos.voos) || [], outside ? outside.to : "", this._vacToday());
    }

    // ---------------------------------------------------------------- Mais › Família, o Agora e as Férias

    _renderDocumentsPanel() {
      const people = this._ix().people || [];
      if (!this._docOptions().on || !people.length) return nothing;
      const today = this._vacToday();
      return html`<div class="panel" id="documentos">
        ${this._secHead("id-card", "Documentos que vencem")}
        <div class="field people-field">
          ${people.map(
            (p) => html`<button type="button" class="row person-row" @click=${() => this._openDocuments(p.name)}>
              ${this._docAvatar(p.name, p.pet)}
              <span class="grow"><div class="label">${p.name}</div><div class="hint">${docsSummary(this._docsOf(p.name), today)}</div></span>
              ${icon("chevron-right")}
            </button>`,
          )}
        </div>
      </div>`;
    }

    _renderDocumentsNow() {
      const today = this._vacToday();
      const l = this._docPending().flatMap(({ quem: who, pet, docs }) => docs.map((d) => ({ quem: who, pet, d, texto: situation(d, today).texto, cor: situation(d, today).cor })));
      // com o cartão das Férias na tela, o que vence antes do voo aparece lá
      const journey = this._renderAwayBanner() === nothing ? this._travelDoc().filter((x) => !l.some((y) => y.d.id === x.d.id)) : [];
      const rows = [...l, ...journey.map((x) => ({ ...x, cor: "late" }))];
      if (!rows.length) return nothing;
      return html`<div class="panel documents" id="documentos-agora">
        ${this._panelHead("id-card", "accent", "Documentos que vencem")}
        ${rows.map(
          ({ quem: who, pet, d, texto: text, cor: color }) => html`<button type="button" class="bill gerencia-notice" @click=${() => this._openDocuments(who)}>
            ${this._docAvatar(who, pet)}
            <span class="bill-tx"><b>${docName(d)} de ${who}</b><small class=${color === "late" ? "late" : ""}>${capitalize(text)}</small></span>
            ${icon("chevron-right")}
          </button>`,
        )}
      </div>`;
    }

    /** No cartão das Férias, embaixo dos voos. */
    _renderTripDocs() {
      const l = this._travelDoc();
      if (!l.length) return nothing;
      return html`<div class="aw-docs">
        ${l.map(({ quem: who, d, texto: text }) => html`<button type="button" class="aw-doc" @click=${() => this._openDocuments(who)}>${icon("triangle-alert")}<span><b>${docName(d)} de ${who}</b> ${text}</span>${icon("chevron-right")}</button>`)}
      </div>`;
    }

    // ---------------------------------------------------------------- as janelas

    _openDocuments(who) {
      this._openSheet("documentos", { quem: who });
    }

    _openDocument(who, d = null) {
      this._openSubSheet("documento", { quem: who, id: d ? d.id : "", kind: "documento", t: d ? d.t : "", nome: (d && d.nome) || "", vence: (d && d.vence) || "", nunca: !!d && !d.vence, anexosNovos: [] });
    }

    _renderDocumentsSheet() {
      const { quem: who } = this._form;
      const today = this._vacToday();
      const docs = inOrder(this._docsOf(who));
      return html`${this._sheetHead(`Documentos de ${who}`, null, "id-card")}
        ${docs.length
          ? html`<div class="field people-field">${docs.map((d) => {
              const s = situation(d, today);
              return html`<button type="button" class="row person-row doc-row" @click=${() => this._openDocument(who, d)}>
                <span class="tile doc-ic">${icon(KINDS[d.t].icone)}</span>
                <span class="grow"><div class="label">${docName(d)}</div><div class="hint ${s.cor}">${capitalize(s.texto)}</div></span>
                ${icon("chevron-right")}
              </button>`;
            })}</div>`
          : html`<p class="field-hint">${icon("info")}<span>Nenhum documento. Guarde a habilitação, o passaporte ou o seguro com a validade.</span></p>`}
        ${docs.length < MAX_DOCS ? html`<div class="sheet-actions"><button type="button" class="btn primary" @click=${() => this._openDocument(who)}>${icon("plus")}Novo documento</button></div>` : nothing}`;
    }

    _renderDocumentSheet() {
      const f = this._form;
      const pet = this._vacOf(f.quem).pet;
      const ctx = f.id ? { chave: `documento|${f.id}`, tipo: "documento", titulo: "" } : null;
      return html`${this._sheetHead(f.id ? "Editar documento" : "Novo documento", () => this._backToParent(), "id-card")}
        <div class="field" data-obrigatorio="t"><span class="flabel">Documento</span>
          <div class="chip-row grid" role="group" aria-label="Documento">
            ${kindsOf(pet).map((t) => html`<button type="button" class="pick ${f.t === t ? "on" : ""}" aria-pressed=${f.t === t ? "true" : "false"} @click=${() => this._setForm({ t })}>${icon(KINDS[t].icone)}<span>${KINDS[t].nome}</span></button>`)}
          </div>
        </div>
        ${withName(f.t)
          ? html`<label class="field"><span class="flabel">Nome</span>
              <input type="text" id="doc-name" maxlength="200" data-obrigatorio="nome" aria-required=${f.t === "outro" ? "true" : "false"} aria-invalid=${this._missing === "nome" ? "true" : "false"}
                placeholder=${{ visto: "Ex.: Visto dos Estados Unidos", seguro: "Ex.: Seguro do carro" }[f.t] || "Ex.: Carteirinha do clube"} .value=${f.nome}
                @input=${(e) => this._setForm({ nome: e.target.value })} @keydown=${(e) => e.key === "Enter" && !e.isComposing && this._saveDocument()} /></label>`
          : nothing}
        ${f.nunca ? nothing : html`<div data-obrigatorio="vence">${datePickField("Vence em", f.vence, (v) => this._setForm({ vence: v }), { kind: "nenhum", weekStart: this._app("week_start", 1), bid: "doc-vence" })}</div>`}
        <div class="field doc-never"><div class="opt-rows"><div class="row">
          <div class="grow"><div class="label">Não vence</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${f.nunca} @change=${(e) => this._setForm({ nunca: e.target.checked })} aria-label="Não vence" /><span class="track"></span></label>
        </div></div></div>
        ${ctx ? this._renderAttachments(ctx) : this._renderNewAttachments(f)}
        <p class="field-hint">${icon("lock")}<span>A foto fica só no CronologIA: não vai para a IA nem para os outros módulos.</span></p>
        <div class="sheet-actions">
          ${f.id ? html`<button type="button" class="btn danger trash" @click=${() => this._deletesDocument()} aria-label="Apagar">${icon("trash")}</button>` : nothing}
          <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._saveDocument()}>${icon("check")}${f.saving ? "Salvando…" : "Salvar"}</button>
        </div>`;
    }

    async _saveDocument() {
      const f = this._form;
      if (f.saving) return;
      const missing = (field, sentence) => (this._showToast(sentence), this._refuse(field));
      const name = withName(f.t) ? f.nome.replace(/\s+/g, " ").trim() : "";
      if (!f.t) return missing("t", "Escolha o documento");
      if (f.t === "outro" && !name) return missing("nome", "Escreva o nome do documento");
      if (!f.nunca && !f.vence) return missing("vence", "Escolha quando ele vence, ou marque Não vence");
      const d = { id: f.id || newIdFor(), t: f.t, ...(name ? { nome: name } : {}), vence: f.nunca ? "" : f.vence };
      const docs = this._docsOf(f.quem);
      const here = this._ofThisWindow({ saving: true });
      if (!(await this._vacWrite(f.quem, { docs: f.id ? docs.map((x) => (x.id === f.id ? d : x)) : [...docs, d] }, `${docName(d)} de ${f.quem}: salvo`))) {
        if (here()) this._setForm({ saving: false });
        return;
      }
      this._haptic("success");
      for (const n of f.anexosNovos) {
        await this.api.anexar({ chave: `documento|${d.id}`, tipo: "documento" }, n.file).catch((err) => this._showToast(failedMsg("O documento está salvo, mas a foto não foi", err)));
      }
      if (here()) this._backToParent();
    }

    async _deletesDocument() {
      const { quem: who, id, saving } = this._form;
      const docs = this._docsOf(who);
      const d = docs.find((x) => x.id === id);
      if (saving || !d) return;
      const here = this._ofThisWindow({ saving: true });
      const wasDone = await this._vacWrite(who, { docs: docs.filter((x) => x.id !== id) }, `${docName(d)} de ${who}: apagado`);
      if (here()) wasDone ? this._backToParent() : this._setForm({ saving: false });
    }

    // ---------------------------------------------------------------- Opções › Família

    _renderDocumentsOptions() {
      const o = this._docOptions();
      const key = (id, name, sentence) => html`<div class="row switch-row">
        <div class="grow"><div class="label">${name}</div><div class="hint">${sentence}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${o[id]} @change=${(e) => this._saveAppPrefs({ documentos: { ...o, [id]: e.target.checked } })} aria-label=${name} /><span class="track"></span></label>
      </div>`;
      return html`${key("on", "Documentos que vencem", "A validade da habilitação, do passaporte e do seguro de cada pessoa, em Mais › Família.")}
        ${o.on ? html`<div class="sub-op"><div class="sub-box cleaner-op">${key("avisar", "Avisar dos documentos no celular", "Antes de cada um vencer.")}
          ${o.avisar ? html`${daysBeforeField(this, "documentos", o.antes, (antes) => this._saveAppPrefs({ documentos: { ...o, antes } }))}${noticeHourField("documentos", o.hora, (hora) => this._saveAppPrefs({ documentos: { ...o, hora } }))}` : nothing}</div></div>` : nothing}`;
    }
  };
