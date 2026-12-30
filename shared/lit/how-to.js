// Como se faz: a folha do MemorIA que explica uma tarefa ou uma rotina. Igual no ResolvIA e no CronologIA: a chave em Integrações › MemorIA, a
// escolha da folha na janela de editar e o botão que a abre no MemorIA. Quem usa diz o tipo da mensagem (`<app>/folhas/get`) e abre o caminho pelo
// _openHAPath(path).
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { fold } from "../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || "")}</svg>`;
const COMES = 6; // quantas antes do Ver mais

export const HowToMixin = (Base) =>
  class extends Base {
    _sheetsOn() {
      return this._app("folhas_on", false) === true;
    }

    /** {tem, abre, fechado?}, e com a lista (ao escolher) {folhas, erro}. */
    async _loadSheets(itemList = false) {
      if (!this.hass || !this._sheetsKind) return;
      if (itemList) this._folhasLendo = true;
      try {
        this._folhas = { ...(this._folhas || {}), ...(await this.hass.callWS({ type: this._sheetsKind, lista: itemList })) };
      } catch {
        this._folhas = { ...(this._folhas || {}), erro: "O MemorIA não respondeu. Confira se ele está ligado." };
      }
      if (itemList) this._folhasLendo = false;
      this.requestUpdate();
    }

    /** O botão Como se faz de uma tarefa ou rotina; sem a folha, a chave ou o MemorIA, nada. */
    _renderHow(sheet, cls = "tag how-to") {
      const opens = sheet && this._sheetsOn() && this._folhas && this._folhas.abre;
      if (!opens) return nothing;
      return html`<button type="button" class=${cls} aria-label="Como se faz: ${sheet.titulo}" @click=${(e) => (e.stopPropagation(), this._openHAPath(opens + encodeURIComponent(sheet.id)))} @keydown=${(e) => e.stopPropagation()}>${icon("book-open")}Como se faz</button>`;
    }

    /** O campo da janela de editar (f.folha): a escolhida, com o X, ou a procura com as mudadas por último na frente. */
    _renderSheetField(f) {
      if (!this._sheetsOn()) return nothing;
      const r = this._folhas || {};
      const hdr = html`<span class="flabel">${icon("book-open", "lbl-ic")}Como se faz</span>`;
      if (f.folha) {
        return html`<div class="field dialog-field">${hdr}<div class="eq-sel">
          <span class="eq-ic">${icon("notebook-pen")}</span><span class="eq-tx"><b>${f.folha.titulo}</b><small>Folha do MemorIA</small></span>
          <button type="button" class="icon-btn mini" aria-label="Tirar ${f.folha.titulo}" @click=${() => (this._setForm({ folha: null, folhaQ: "", folhaMore: false }), r.folhas || this._loadSheets(true))}>${icon("x")}</button>
        </div></div>`;
      }
      if (r.fechado) return nothing; // quem não abre o MemorIA não vê as folhas de lá (Quem abre este app)
      if (!r.folhas && !r.erro && !this._folhasLendo) this._loadSheets(true);
      const q = f.folhaQ || "";
      const termList = fold(q).split(/\s+/).filter(Boolean);
      const didFind = (r.folhas || []).filter((x) => termList.every((t) => fold(`${x.titulo} ${x.bloco}`).includes(t)));
      const shows = f.folhaMore ? didFind : didFind.slice(0, COMES);
      const rest = didFind.length - shows.length;
      const hint = r.erro || (!r.folhas ? "Lendo as folhas…" : !r.folhas.length ? "Nenhuma folha no MemorIA. Escreva lá o passo a passo e escolha a folha aqui." : !didFind.length ? "Nada com esse nome. Tente outra palavra." : "");
      return html`<div class="field dialog-field" data-vazio="Nenhuma folha">${hdr}<div class="eq-pick">
        ${(r.folhas || []).length > COMES
          ? html`<label class="eq-search">${icon("search")}<input type="search" .value=${q} placeholder="Procurar" aria-label="Procurar folha" @input=${(e) => this._setForm({ folhaQ: e.target.value, folhaMore: false })} /></label>`
          : nothing}
        ${shows.length
          ? html`<div class="eq-list" data-results>${shows.map(
              (x) => html`<button type="button" class="eq-row" data-resultado @click=${() => this._setForm({ folha: { id: x.id, titulo: x.titulo }, folhaQ: "", folhaMore: false })}>
                <span class="eq-ic">${icon("notebook-pen")}</span><span class="eq-tx"><b>${x.titulo}</b><small>${x.bloco}</small></span></button>`,
            )}</div>`
          : nothing}
        ${rest > 0 ? html`<button type="button" class="eq-more eq-see" @click=${() => this._setForm({ folhaMore: true })}>${icon("chevron-down")}Ver mais (${rest})</button>` : nothing}
        ${hint ? html`<p class="eq-hint">${hint}</p>` : nothing}
        ${r.erro ? html`<button type="button" class="btn outline" @click=${() => ((this._folhas = { ...r, erro: "" }), this._loadSheets(true))}>${icon("rotate-cw")}Tentar de novo</button>` : nothing}
      </div></div>`;
    }

    /** A linha da chave, no cartão MemorIA das Integrações. */
    _renderSheetsSwitch(says) {
      const on = this._sheetsOn();
      const has = !!(this._folhas && this._folhas.tem);
      return html`<div class="row switch-row">
        <div class="grow"><div class="label">${icon("book-open", "lbl-ic")}Como se faz</div><div class="hint" style="white-space:normal">${has || on ? says : "Instale ou atualize o MemorIA (1.140.0 ou mais novo)."}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} ?disabled=${!has && !on} @change=${(e) => this._saveAppPrefs({ folhas_on: e.target.checked ? true : null })} aria-label="Como se faz" /><span class="track"></span></label>
      </div>`;
    }
  };

export const howToStyles = `
  button.tag.how-to { position: relative; justify-content: flex-start; padding: 2px 6px; font: inherit; font-size: 12px; font-weight: 600; cursor: pointer; border: 1.5px solid var(--rv-accent); background: var(--rv-surface); color: var(--rv-accent-ink); }
  button.tag.how-to::after { content: ""; position: absolute; inset: -9px -4px; }
  .dialog-field .eq-pick > .btn, .btn.how-to-btn { width: 100%; }
  .btn.how-to-btn { margin: 0 0 14px; }
`;
