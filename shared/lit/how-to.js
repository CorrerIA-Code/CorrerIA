// Como se faz: a folha do MemorIA que explica uma tarefa ou uma rotina. Igual no ResolvIA e no CronologIA: a chave em Integrações › MemorIA, a
// escolha da folha na janela de editar e o botão que a abre no MemorIA. Quem usa diz o tipo da mensagem (`<app>/folhas/get`) e abre o caminho pelo
// _abreNoHA(path).
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { fold } from "../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || "")}</svg>`;
const VEM = 6; // quantas antes do Ver mais

export const ComoSeFazMixin = (Base) =>
  class extends Base {
    _folhasOn() {
      return this._app("folhas_on", false) === true;
    }

    /** {tem, abre, fechado?}, e com a lista (ao escolher) {folhas, erro}. */
    async _loadFolhas(lista = false) {
      if (!this.hass || !this._folhasTipo) return;
      if (lista) this._folhasLendo = true;
      try {
        this._folhas = { ...(this._folhas || {}), ...(await this.hass.callWS({ type: this._folhasTipo, lista })) };
      } catch {
        this._folhas = { ...(this._folhas || {}), erro: "O MemorIA não respondeu. Confira se ele está ligado." };
      }
      if (lista) this._folhasLendo = false;
      this.requestUpdate();
    }

    /** O botão Como se faz de uma tarefa ou rotina; sem a folha, a chave ou o MemorIA, nada. */
    _renderComo(folha, cls = "tag como") {
      const abre = folha && this._folhasOn() && this._folhas && this._folhas.abre;
      if (!abre) return nothing;
      return html`<button type="button" class=${cls} aria-label="Como se faz: ${folha.titulo}" @click=${(e) => (e.stopPropagation(), this._abreNoHA(abre + encodeURIComponent(folha.id)))} @keydown=${(e) => e.stopPropagation()}>${icon("book-open")}Como se faz</button>`;
    }

    /** O campo da janela de editar (f.folha): a escolhida, com o X, ou a procura com as mudadas por último na frente. */
    _renderFolhaField(f) {
      if (!this._folhasOn()) return nothing;
      const r = this._folhas || {};
      const cab = html`<span class="flabel">${icon("book-open", "lbl-ic")}Como se faz</span>`;
      if (f.folha) {
        return html`<div class="field folha-campo">${cab}<div class="eq-sel">
          <span class="eq-ic">${icon("notebook-pen")}</span><span class="eq-tx"><b>${f.folha.titulo}</b><small>Folha do MemorIA</small></span>
          <button type="button" class="icon-btn mini" aria-label="Tirar ${f.folha.titulo}" @click=${() => (this._setForm({ folha: null, folhaQ: "", folhaMore: false }), r.folhas || this._loadFolhas(true))}>${icon("x")}</button>
        </div></div>`;
      }
      if (r.fechado) return nothing; // quem não abre o MemorIA não vê as folhas de lá (Quem abre este app)
      if (!r.folhas && !r.erro && !this._folhasLendo) this._loadFolhas(true);
      const q = f.folhaQ || "";
      const termos = fold(q).split(/\s+/).filter(Boolean);
      const achou = (r.folhas || []).filter((x) => termos.every((t) => fold(`${x.titulo} ${x.bloco}`).includes(t)));
      const mostra = f.folhaMore ? achou : achou.slice(0, VEM);
      const resto = achou.length - mostra.length;
      const dica = r.erro || (!r.folhas ? "Lendo as folhas…" : !r.folhas.length ? "Nenhuma folha no MemorIA. Escreva lá o passo a passo e escolha a folha aqui." : !achou.length ? "Nada com esse nome. Tente outra palavra." : "");
      return html`<div class="field folha-campo" data-vazio="Nenhuma folha">${cab}<div class="eq-pick">
        ${(r.folhas || []).length > VEM
          ? html`<label class="eq-search">${icon("search")}<input type="search" .value=${q} placeholder="Procurar" aria-label="Procurar folha" @input=${(e) => this._setForm({ folhaQ: e.target.value, folhaMore: false })} /></label>`
          : nothing}
        ${mostra.length
          ? html`<div class="eq-list" data-resultados>${mostra.map(
              (x) => html`<button type="button" class="eq-row" data-resultado @click=${() => this._setForm({ folha: { id: x.id, titulo: x.titulo }, folhaQ: "", folhaMore: false })}>
                <span class="eq-ic">${icon("notebook-pen")}</span><span class="eq-tx"><b>${x.titulo}</b><small>${x.bloco}</small></span></button>`,
            )}</div>`
          : nothing}
        ${resto > 0 ? html`<button type="button" class="eq-more eq-ver" @click=${() => this._setForm({ folhaMore: true })}>${icon("chevron-down")}Ver mais (${resto})</button>` : nothing}
        ${dica ? html`<p class="eq-hint">${dica}</p>` : nothing}
        ${r.erro ? html`<button type="button" class="btn outline" @click=${() => ((this._folhas = { ...r, erro: "" }), this._loadFolhas(true))}>${icon("rotate-ccw")}Tentar de novo</button>` : nothing}
      </div></div>`;
    }

    /** A linha da chave, no cartão MemorIA das Integrações. */
    _renderFolhasSwitch(diz) {
      const on = this._folhasOn();
      const tem = !!(this._folhas && this._folhas.tem);
      return html`<div class="row switch-row">
        <div class="grow"><div class="label">${icon("book-open", "lbl-ic")}Como se faz</div><div class="hint" style="white-space:normal">${tem || on ? diz : "Instale ou atualize o MemorIA (1.140.0 ou mais novo)."}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} ?disabled=${!tem && !on} @change=${(e) => this._saveAppPrefs({ folhas_on: e.target.checked ? true : null })} aria-label="Como se faz" /><span class="track"></span></label>
      </div>`;
    }
  };

export const comoSeFazStyles = `
  button.tag.como { position: relative; justify-content: flex-start; padding: 2px 6px; font: inherit; font-size: 12px; font-weight: 600; cursor: pointer; border: 1.5px solid var(--rv-accent); background: var(--rv-surface); color: var(--rv-accent-ink); }
  button.tag.como::after { content: ""; position: absolute; inset: -9px -4px; }
  .folha-campo .eq-pick > .btn, .btn.como-btn { width: 100%; }
  .btn.como-btn { margin: 0 0 14px; }
`;
