// Mudanças sem salvar: numa janela com Salvar, o que estava no formulário ao abrir fica guardado (_guardaAbriu); mudou e a pessoa toca no X, no
// Cancelar, fora da janela (_requestClose) ou no Voltar (_storesPop), aparece a pergunta «Salvar as mudanças?», com Descartar e Salvar. Tocar fora da
// pergunta continua editando; o Voltar de novo fecha sem salvar. O Voltar já tirou a entrada da janela quando o app fica sabendo: o app volta para
// ela com o history.forward, que não cria entrada nova (uma entrada posta sem um toque o Chrome pula, e o Voltar seguinte sairia do app). Arquivo
// igual nos três apps em Lit. Quem usa tem o _sheet, o _form, o _closeSheet e diz, em _storeSave(sheet), o que salva cada
// janela guardada (o nome do método), ou nada para as outras.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.star || "")}</svg>`;

// o que é só da tela (uma busca dentro da janela, o mostrar mais, o carregando, o erro) não conta como mudança
const SCREEN_ONLY = /(Q|More|Adding|Busy|Open|Shut)$|^(busy|err|erro|step|rec|shut|aberto|loading)$/;

export const storeStyles = `
  .leave-backdrop { position: fixed; inset: 0; z-index: 60; background: rgba(0, 0, 0, .45); display: flex; align-items: center; justify-content: center; padding: 20px; }
  .leave-box { width: 100%; max-width: 420px; box-sizing: border-box; background: var(--rv-surface, var(--rv-bg)); color: var(--rv-text); border-radius: 22px; padding: 20px 18px 18px; box-shadow: 0 20px 60px rgba(0, 0, 0, .4); }
  .leave-box .leave-header { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; }
  .leave-box .leave-header .ic { flex: none; width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center; background: var(--rv-accent-soft); color: var(--rv-accent-ink); }
  .leave-box .leave-header .ic .i { width: 20px; height: 20px; }
  .leave-box h2 { margin: 0; font-family: var(--rv-display); font-size: 23px; font-weight: 700; line-height: 1.1; }
  .leave-box p { margin: 0 0 16px; color: var(--rv-muted); }
  .leave-box .leave-bts { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .leave-box .leave-bts button { height: 50px; border-radius: 12px; font: inherit; font-weight: 600; display: flex; align-items: center; justify-content: center; gap: 8px; cursor: pointer; }
  .leave-box .leave-bts .i { width: 18px; height: 18px; }
  .leave-box .leave-discard { background: transparent; border: 1.5px solid color-mix(in srgb, var(--rv-late) 55%, transparent); color: var(--rv-late); }
  .leave-box .leave-save { background: var(--action, #1a7f37); border: 0; color: #fff; }
`;

const signal = (f, keys) => JSON.stringify(keys.map((k) => (f ? f[k] : undefined)));

export const StoreMixin = (Base) =>
  class extends Base {
    /** Ao abrir uma janela: guarda o que estava no formulário (só as janelas com Salvar). */
    _storeOpened() {
      const f = this._form;
      if (!this._sheet || !f || !this._storeSave(this._sheet)) {
        this._stores = null;
        return;
      }
      const keys = Object.keys(f).filter((k) => !SCREEN_ONLY.test(k));
      this._stores = { sheet: this._sheet, chaves: keys, sinal: signal(f, keys) };
      this._leaving = false;
    }

    /** Mudou algo na janela aberta desde que ela abriu. */
    _hasChanged() {
      const g = this._stores;
      return !!(g && this._sheet === g.sheet && this._form && signal(this._form, g.chaves) !== g.sinal);
    }

    /** O X, o Cancelar e o toque fora da janela: com mudança, a pergunta; sem, fecha. */
    _requestClose() {
      if (this._hasChanged()) {
        this._leaving = true;
        this.requestUpdate();
        return;
      }
      this._closeSheet();
    }

    /** No popstate, quando o Voltar tirou a entrada da janela: true quando a janela fica (a pergunta aparece ou some). */
    _storesPop() {
      if (this._guardaPula) {
        this._guardaPula = false;
        this.requestUpdate();
        return true;
      }
      if (!this._hasChanged()) return false;
      // o Voltar com a pergunta aberta fecha sem salvar
      if (this._leaving) {
        this._leaving = false;
        this._stores = null;
        return false;
      }
      this._guardaPula = true;
      this._leaving = true;
      history.forward();
      setTimeout(() => {
        if (this._guardaPula) {
          this._guardaPula = false;
          this.requestUpdate();
        }
      }, 800);
      return true;
    }

    _leaveDiscard() {
      this._leaving = false;
      this._stores = null;
      this._closeSheet();
    }

    async _leaveSave() {
      this._leaving = false;
      const m = this._storeSave(this._sheet);
      this.requestUpdate();
      if (m && typeof this[m] === "function") await this[m]();
    }

    _renderLeave() {
      if (!this._leaving || !this._hasChanged()) return nothing;
      return html`<div class="leave-backdrop" @click=${(e) => {
        if (e.target === e.currentTarget) {
          this._leaving = false;
          this.requestUpdate();
        }
      }}>
        <div class="leave-box" role="alertdialog" aria-modal="true" aria-labelledby="leave-t">
          <div class="leave-header"><span class="ic">${icon("circle-alert")}</span><h2 id="leave-t">Salvar as mudanças?</h2></div>
          <p>Você mudou e não salvou.</p>
          <div class="leave-bts">
            <button class="leave-discard" @click=${() => this._leaveDiscard()}>${icon("x")}Descartar</button>
            <button class="leave-save" @click=${() => this._leaveSave()}>${icon("check")}Salvar</button>
          </div>
        </div>
      </div>`;
    }
  };
