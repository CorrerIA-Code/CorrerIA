// Mudanças sem salvar: numa janela com Salvar, o que estava no formulário ao abrir fica guardado (_guardaAbriu); mudou e a pessoa toca no X, no
// Cancelar, fora da janela (_requestClose) ou no Voltar (_storesPop), aparece a pergunta «Salvar as mudanças?», com Descartar e Salvar. Tocar fora da
// pergunta continua editando; o Voltar de novo fecha sem salvar. O Voltar já tirou a entrada da janela quando o app fica sabendo: o app volta para
// ela com o history.forward, que não cria entrada nova (uma entrada posta sem um toque o Chrome pula, e o Voltar seguinte sairia do app). Arquivo
// igual nos três apps em Lit. Quem usa tem o _sheet, o _form, o _closeSheet e diz, em _storeSave(sheet), o que salva cada
// janela guardada (o nome do método), ou nada para as outras. O link que chega de fora com a janela aberta (_fromOutside) pergunta também, e abre
// depois da resposta.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { icon } from "../helpers/icon.js";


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

// o que a janela põe no formulário enquanto grava
const SAVING = ["saving", "busy", "adding", "prepBusy"];

const waits = (ms) => new Promise((ok) => setTimeout(ok, ms));
const signal = (f, keys) => JSON.stringify(keys.map((k) => (f ? f[k] : undefined)));

export const StoreMixin = (Base) =>
  class extends Base {
    /** Ao abrir uma janela: guarda o que estava no formulário (só as janelas com Salvar). */
    _storeOpened() {
      this._leaving = false;
      const f = this._form;
      if (!this._sheet || !f || !this._storeSave(this._sheet)) {
        this._stores = null;
        return;
      }
      const keys = Object.keys(f).filter((k) => !SCREEN_ONLY.test(k));
      this._stores = { sheet: this._sheet, chaves: keys, sinal: signal(f, keys) };
    }

    /** Mudou algo na janela aberta desde que ela abriu. */
    _hasChanged() {
      const g = this._stores;
      return !!(g && this._sheet === g.sheet && this._form && signal(this._form, g.chaves) !== g.sinal);
    }

    /** O X, o Cancelar, o Esc e o toque fora da janela: com mudança, a pergunta; sem, fecha. Com a pergunta já aberta, o Esc é como tocar fora dela. */
    _requestClose() {
      if (this._asking()) return this._staysEditing();
      if (this._hasChanged()) return this._askToSave();
      this._closeSheet();
    }

    /** A pergunta está na tela. */
    _asking() {
      return !!this._leaving && this._hasChanged();
    }

    /** Ficou na janela: a pergunta some, e o link que esperava é esquecido. */
    _staysEditing() {
      this._forgetsLink();
      this._leaving = false;
      this.requestUpdate();
    }

    /** O Salvar da janela aberta foi e ainda não voltou. */
    _isSaving() {
      const f = this._form;
      return !!(this._sheet && f && this._storeSave(this._sheet) && SAVING.some((k) => f[k]));
    }

    /** A pergunta aparece. go: o link de fora que espera a resposta (ou o que já esperava o Salvar). */
    _askToSave(go = this._goAfter) {
      this._goAfter = go;
      this._leaving = true;
      this.requestUpdate();
    }

    /** A janela aberta é a de outro módulo, que pergunta por ela: cada app diz qual é a dele. */
    _asksItself() {
      return false;
    }

    /** Algo mudou na janela de baixo, coberta por uma que abriu de dentro dela. */
    _parentChanged() {
      const { form, guarda: g } = this._parentSheet || {};
      return !!(g && form && signal(form, g.chaves) !== g.sinal);
    }

    /** A janela acabou de fechar, com a entrada dela fora do histórico, ou a de baixo voltou. */
    async _windowSettles() {
      const at = () => history.state || {};
      const settled = () => (!this._sheet ? !at().rvSheet : this._parentSheet ? !!this._stores : !at().rvSub);
      for (let i = 0; i < 20 && !settled(); i++) await waits(30);
    }

    /**
     * Um link de fora (o Home Assistant, o CorrerIA) que troca de tela. go o abre: na hora ou, se algo não foi salvo, depois da resposta, do Salvar que já
     * tinha ido ou da janela de outro módulo. Vale o último que chegou.
     */
    async _fromOutside(go) {
      const turn = (this._linkTurn = (this._linkTurn || 0) + 1);
      this._goAfter = go;
      if (this._asksItself()) this._requestClose({ link: true });
      else if (!this._isSaving()) {
        if (!this._hasChanged() && this._parentChanged()) this._closesSub(); // a de baixo volta, com o que foi escrito nela
        if (!this._hasChanged()) {
          this._goAfter = null;
          return go();
        }
        this._askToSave(go);
      }
      // deixado de lado (_forgetsLink), respondido (_answers) ou com outro mais novo, este não abre mais
      const mine = () => this._linkTurn === turn && this._goAfter === go;
      while (mine() && (this._asksItself() || this._isSaving() || this._asking())) await waits(100);
      if (mine()) await this._windowSettles();
      if (mine()) return this._fromOutside(go);
    }

    /**
     * A pessoa ficou na janela, ou saiu pelo Voltar: o link que esperava a resposta é esquecido, e não abre quando ela salvar, minutos depois. A janela que
     * está dentro de outro módulo diz isso a ele ({novo: "continua"}), que esquece o dele.
     */
    _forgetsLink(go = this._goAfter) {
      this._goAfter = null;
      if (go && this._dialog) this._dialogStays();
    }

    /** O Descartar e o Salvar da pergunta. A janela fechou (ou a de baixo voltou): o link que esperava abre. Não deu para salvar: ela fica, e ele não. */
    async _answers(answer) {
      const go = this._goAfter;
      const parent = this._parentSheet;
      this._goAfter = null;
      await answer();
      if (go) await this._windowSettles();
      if (!go || this._goAfter) return; // um link mais novo chegou enquanto isso: vale ele
      if (!this._sheet || (parent && this._stores === parent.guarda)) await this._fromOutside(go);
      else this._forgetsLink(go);
    }

    /** No popstate, quando o Voltar tirou a entrada da janela: true quando a janela fica (a pergunta aparece ou some). */
    _storesPop() {
      if (this._guardaPula) return this._entryIsBack();
      if (!this._hasChanged()) return false;
      // o Voltar com a pergunta aberta fecha sem salvar
      if (this._leaving) {
        this._forgetsLink();
        this._leaving = false;
        this._stores = null;
        return false;
      }
      this._leaving = true;
      return this._entryReturns();
    }

    /** O Voltar tirou a entrada de uma janela que fica: o app volta para ela. then: o que só se faz com ela de volta (fechar antes deixaria uma a mais). */
    _entryReturns(then = null) {
      this._guardaPula = true;
      this._entryThen = then;
      // as duas entradas saíram de uma vez: a da janela de baixo e a da que abriu de dentro dela
      if (this._parentSheet && !(history.state && history.state.rvSheet)) history.go(2);
      else history.forward();
      setTimeout(() => this._guardaPula && this._entryIsBack(), 800);
      return true;
    }

    _entryIsBack() {
      const then = this._entryThen;
      this._guardaPula = false;
      this._entryThen = null;
      this.requestUpdate();
      if (then) then();
      return true;
    }

    /** O Descartar: numa janela aberta de dentro de outra, só ela sai, e a de baixo volta com o que foi escrito nela. */
    _leaveDiscard() {
      this._forgetsLink(); // (o da pergunta está com o _answers: aqui, só o de quem saiu pelo Voltar)
      this._leaving = false;
      this._stores = null;
      if (this._parentSheet && this._closesSub()) return;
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
        if (e.target === e.currentTarget) this._staysEditing();
      }}>
        <div class="leave-box" role="alertdialog" aria-modal="true" aria-labelledby="leave-t">
          <div class="leave-header"><span class="ic">${icon("circle-alert")}</span><h2 id="leave-t">Salvar as mudanças?</h2></div>
          <p>Você mudou e não salvou.</p>
          <div class="leave-bts">
            <button class="leave-discard" @click=${() => this._answers(() => this._leaveDiscard())}>${icon("x")}Descartar</button>
            <button class="leave-save" @click=${() => this._answers(() => this._leaveSave())}>${icon("check")}Salvar</button>
          </div>
        </div>
      </div>`;
    }
  };
