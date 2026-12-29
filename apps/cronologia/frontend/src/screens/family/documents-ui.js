// Os documentos que vencem: a lista de cada pessoa e pet (Mais › Família), a janela de um documento (a validade e, se quiser, a foto, nos Anexos), o
// cartão do Agora, a linha vermelha do cartão das Férias e as opções. As contas ficam em services/document-rules.js; o que se guarda, em
// people[nome].docs (nunca o número).
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { comNome, daViagem, emOrdem, MAX_DOCS, nomeDoc, novoId, pendentes, resumoDocs, situacao, TIPOS, tiposDe } from "../../../../rootfs/app/services/document-rules.js";
import { corPessoa } from "./calendar-owners.js";
import { datePickField } from "../../components/date-picker.js";
import { naoDeu } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const inicial = (n) => (n || "?").trim().charAt(0).toUpperCase();
const maiuscula = (s) => s.charAt(0).toUpperCase() + s.slice(1);

export const DocumentosMixin = (Base) =>
  class extends Base {
    _docOpcoes() {
      return { on: false, avisar: false, ...(this._app("documentos", null) || {}) };
    }

    _docsDe(nome) {
      return ((this._app("people", null) || {})[this._pessoaChave(nome)] || {}).docs || [];
    }

    _docAvatar(quem, pet) {
      return html`<span class="avatar pc" style=${corPessoa(this, quem)} aria-hidden="true">${pet ? icon("paw-print") : inicial(quem)}</span>`;
    }

    /** O que venceu ou vence em até 30 dias (o cartão do Agora e o número vermelho). */
    _docPendentes() {
      return this._docOpcoes().on && !this._fullOn() ? pendentes(this._app("people", null) || {}, this._vacHoje()) : [];
    }

    /** O passaporte e o visto que não valem até o fim da viagem com voo marcado. Na Tela cheia, não. */
    _docViagem() {
      if (!this._docOpcoes().on || this._fullOn()) return [];
      const fora = this._away();
      return daViagem(this._app("people", null) || {}, (this._voos && this._voos.voos) || [], fora ? fora.to : "", this._vacHoje());
    }

    // ---------------------------------------------------------------- Mais › Família, o Agora e as Férias

    _renderDocumentosPainel() {
      const people = this._ix().people || [];
      if (!this._docOpcoes().on || !people.length) return nothing;
      const hoje = this._vacHoje();
      return html`<div class="panel" id="documentos">
        ${this._secHead("id-card", "Documentos que vencem")}
        <div class="field people-field">
          ${people.map(
            (p) => html`<button type="button" class="row person-row" @click=${() => this._abreDocumentos(p.name)}>
              ${this._docAvatar(p.name, p.pet)}
              <span class="grow"><div class="label">${p.name}</div><div class="hint">${resumoDocs(this._docsDe(p.name), hoje)}</div></span>
              ${icon("chevron-right")}
            </button>`,
          )}
        </div>
      </div>`;
    }

    _renderDocumentosAgora() {
      const hoje = this._vacHoje();
      const l = this._docPendentes().flatMap(({ quem, pet, docs }) => docs.map((d) => ({ quem, pet, d, texto: situacao(d, hoje).texto, cor: situacao(d, hoje).cor })));
      // com o cartão das Férias na tela, o que vence antes do voo aparece lá
      const viagem = this._renderAwayBanner() === nothing ? this._docViagem().filter((x) => !l.some((y) => y.d.id === x.d.id)) : [];
      const linhas = [...l, ...viagem.map((x) => ({ ...x, cor: "late" }))];
      if (!linhas.length) return nothing;
      return html`<div class="panel documentos" id="documentos-agora">
        ${this._panelHead("id-card", "accent", "Documentos que vencem")}
        ${linhas.map(
          ({ quem, pet, d, texto, cor }) => html`<button type="button" class="bill gav" @click=${() => this._abreDocumentos(quem)}>
            ${this._docAvatar(quem, pet)}
            <span class="bill-tx"><b>${nomeDoc(d)} de ${quem}</b><small class=${cor === "late" ? "late" : ""}>${maiuscula(texto)}</small></span>
            ${icon("chevron-right")}
          </button>`,
        )}
      </div>`;
    }

    /** No cartão das Férias, embaixo dos voos. */
    _renderDocsViagem() {
      const l = this._docViagem();
      if (!l.length) return nothing;
      return html`<div class="aw-docs">
        ${l.map(({ quem, d, texto }) => html`<button type="button" class="aw-doc" @click=${() => this._abreDocumentos(quem)}>${icon("triangle-alert")}<span><b>${nomeDoc(d)} de ${quem}</b> ${texto}</span>${icon("chevron-right")}</button>`)}
      </div>`;
    }

    // ---------------------------------------------------------------- as janelas

    _abreDocumentos(quem) {
      this._openSheet("documentos", { quem });
    }

    _abreDocumento(quem, d = null) {
      this._openSubSheet("documento", { quem, id: d ? d.id : "", kind: "documento", t: d ? d.t : "", nome: (d && d.nome) || "", vence: (d && d.vence) || "", nunca: !!d && !d.vence, anexosNovos: [] });
    }

    _renderDocumentosSheet() {
      const { quem } = this._form;
      const hoje = this._vacHoje();
      const docs = emOrdem(this._docsDe(quem));
      return html`${this._sheetHead(`Documentos de ${quem}`, null, "id-card")}
        ${docs.length
          ? html`<div class="field people-field">${docs.map((d) => {
              const s = situacao(d, hoje);
              return html`<button type="button" class="row person-row doc-row" @click=${() => this._abreDocumento(quem, d)}>
                <span class="tile doc-ic">${icon(TIPOS[d.t].icone)}</span>
                <span class="grow"><div class="label">${nomeDoc(d)}</div><div class="hint ${s.cor}">${maiuscula(s.texto)}</div></span>
                ${icon("chevron-right")}
              </button>`;
            })}</div>`
          : html`<p class="field-hint">${icon("info")}<span>Nenhum documento. Guarde a habilitação, o passaporte ou o seguro com a validade.</span></p>`}
        ${docs.length < MAX_DOCS ? html`<div class="sheet-actions"><button type="button" class="btn primary" @click=${() => this._abreDocumento(quem)}>${icon("plus")}Novo documento</button></div>` : nothing}`;
    }

    _renderDocumentoSheet() {
      const f = this._form;
      const pet = this._vacDe(f.quem).pet;
      const ctx = f.id ? { chave: `documento|${f.id}`, tipo: "documento", titulo: "" } : null;
      return html`${this._sheetHead(f.id ? "Editar documento" : "Novo documento", () => this._voltarAoPai(), "id-card")}
        <div class="field" data-obrigatorio="t"><span class="flabel">Documento</span>
          <div class="chip-row grid" role="group" aria-label="Documento">
            ${tiposDe(pet).map((t) => html`<button type="button" class="pick ${f.t === t ? "on" : ""}" aria-pressed=${f.t === t ? "true" : "false"} @click=${() => this._setForm({ t })}>${icon(TIPOS[t].icone)}<span>${TIPOS[t].nome}</span></button>`)}
          </div>
        </div>
        ${comNome(f.t)
          ? html`<label class="field"><span class="flabel">Nome</span>
              <input type="text" id="doc-nome" maxlength="60" data-obrigatorio="nome" aria-required=${f.t === "outro" ? "true" : "false"} aria-invalid=${this._falta === "nome" ? "true" : "false"}
                placeholder=${{ visto: "Ex.: Visto dos Estados Unidos", seguro: "Ex.: Seguro do carro" }[f.t] || "Ex.: Carteirinha do clube"} .value=${f.nome}
                @input=${(e) => this._setForm({ nome: e.target.value })} @keydown=${(e) => e.key === "Enter" && !e.isComposing && this._saveDocumento()} /></label>`
          : nothing}
        ${f.nunca ? nothing : html`<div data-obrigatorio="vence">${datePickField("Vence em", f.vence, (v) => this._setForm({ vence: v }), { kind: "nenhum", weekStart: this._app("week_start", 1), bid: "doc-vence" })}</div>`}
        <div class="field doc-nunca"><div class="opt-rows"><div class="row">
          <div class="grow"><div class="label">Não vence</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${f.nunca} @change=${(e) => this._setForm({ nunca: e.target.checked })} aria-label="Não vence" /><span class="track"></span></label>
        </div></div></div>
        ${ctx ? this._renderAnexos(ctx) : this._renderAnexosNovos(f)}
        <p class="field-hint">${icon("lock")}<span>A foto fica só no CronologIA: não vai para a IA nem para os outros módulos.</span></p>
        <div class="sheet-actions">
          ${f.id ? html`<button type="button" class="btn danger lixeira" @click=${() => this._apagaDocumento()} aria-label="Apagar">${icon("trash")}</button>` : nothing}
          <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._saveDocumento()}>${icon("check")}${f.saving ? "Salvando…" : "Salvar"}</button>
        </div>`;
    }

    async _saveDocumento() {
      const f = this._form;
      if (f.saving) return;
      const falta = (campo, frase) => (this._showToast(frase), this._recusar(campo));
      const nome = comNome(f.t) ? f.nome.replace(/\s+/g, " ").trim() : "";
      if (!f.t) return falta("t", "Escolha o documento");
      if (f.t === "outro" && !nome) return falta("nome", "Escreva o nome do documento");
      if (!f.nunca && !f.vence) return falta("vence", "Escolha quando ele vence, ou marque Não vence");
      const d = { id: f.id || novoId(), t: f.t, ...(nome ? { nome } : {}), vence: f.nunca ? "" : f.vence };
      const docs = this._docsDe(f.quem);
      this._setForm({ saving: true });
      if (!(await this._vacGrava(f.quem, { docs: f.id ? docs.map((x) => (x.id === f.id ? d : x)) : [...docs, d] }, `${nomeDoc(d)} de ${f.quem}: salvo`))) {
        if (this._sheet === "documento") this._setForm({ saving: false });
        return;
      }
      this._haptic("success");
      for (const n of f.anexosNovos) {
        await this.api.anexar({ chave: `documento|${d.id}`, tipo: "documento" }, n.file).catch((err) => this._showToast(naoDeu("O documento está salvo, mas a foto não foi", err)));
      }
      if (this._sheet === "documento") this._voltarAoPai();
    }

    async _apagaDocumento() {
      const { quem, id } = this._form;
      const docs = this._docsDe(quem);
      const d = docs.find((x) => x.id === id);
      if (await this._vacGrava(quem, { docs: docs.filter((x) => x.id !== id) }, `${nomeDoc(d)} de ${quem}: apagado`)) this._voltarAoPai();
    }

    // ---------------------------------------------------------------- Opções › Família

    _renderDocumentosOpcoes() {
      const o = this._docOpcoes();
      const chave = (id, nome, frase) => html`<div class="row switch-row">
        <div class="grow"><div class="label">${nome}</div><div class="hint">${frase}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${o[id]} @change=${(e) => this._saveAppPrefs({ documentos: { ...o, [id]: e.target.checked } })} aria-label=${nome} /><span class="track"></span></label>
      </div>`;
      return html`${chave("on", "Documentos que vencem", "A validade da habilitação, do passaporte e do seguro de cada pessoa, em Mais › Família.")}
        ${o.on ? html`<div class="sub-op"><div class="sub-box di-op">${chave("avisar", "Avisar dos documentos no celular", "90 e 30 dias antes de cada um vencer, e no dia.")}</div></div>` : nothing}`;
    }
  };
