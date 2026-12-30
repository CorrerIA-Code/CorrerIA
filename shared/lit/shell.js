// A moldura dos três apps em Lit: a marca, a barra lateral que recolhe, os títulos dos cartões e das janelas, os avisos (toast),
// a confirmação e o Atalho no celular. Cada app põe no components/shell.js dele o que é só dele.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { icon } from "../helpers/icon.js";
import { appIcon } from "../components/app-icon.js";
import { inTime, noticeTime } from "./basics.js";
import { APP } from "../core/app.js";

/** O ícone do botão que confirma, pelo que ele diz. */
export const confirmIc = (label = "") =>
  /^Apagar/.test(label) ? "trash" : /^Restaurar/.test(label) ? "archive-restore" : /^Importar/.test(label) ? "upload" : /^Limpar/.test(label) ? "brush-cleaning" : /^Desligar/.test(label) ? "toggle-right" : /^Pular/.test(label) ? "skip-forward" : "circle-alert";

/** O que a moldura dos três apps tem igual: a marca, a barra lateral que recolhe, os títulos, os avisos, a confirmação e o atalho. */
export const ShellBase = (Base) =>
  class extends Base {
    /** O X e o Cancelar de uma janela. */
    _sheetBack() {
      this._requestClose();
    }
    /** O que a confirmação tem a mais (o CronologIA pergunta dos preparativos). */
    _confirmExtra() {
      return nothing;
    }
    /** O ícone de uma janela, pelo título dela. */
    _sheetIc() {
      return "";
    }
    _switch(on, label, ev) {
      return html`<label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${ev} aria-label=${label} /><span class="track"></span></label>`;
    }

    /** o ícone e o nome do app, no alto e na barra lateral, levam ao Agora. */
    _brand(cls, so = false) {
      return html`<button type="button" class="${cls} brand-mark" tabindex="-1" aria-label="${APP.nome}: ir para o Agora" title="Agora" @click=${() => this._goTab("")}>${appIcon()}${so ? nothing : html`${APP.nome.slice(0, -2)}<span>IA</span>`}</button>`;
    }

    /**
     * O botão ao lado do nome recolhe a barra para só os ícones das telas, e a tela ganha a largura; o aparelho lembra. O lado-curto do elemento só
     * vale com a barra à vista (styles.js).
     */
    _foldsSide() {
      const name = this._ladoCurto ? "Abrir o menu" : "Recolher o menu";
      return html`<button type="button" class="side-fold" tabindex="-1" aria-label=${name} title=${name} @click=${() => this._foldSide()}>${icon(this._ladoCurto ? "panel-left-open" : "panel-left-close")}</button>`;
    }

    _foldSide() {
      this._ladoCurto = !this._ladoCurto;
      this._storesSide(this._ladoCurto);
      this.toggleAttribute("lado-curto", this._ladoCurto); // antes do desenho: as colunas já contam a largura nova
      this.updateComplete.then(() => window.dispatchEvent(new Event("resize")));
    }

    _secHead(ic, title, lead = null) {
      return html`<div class="more-head"><span class="more-ic" aria-hidden="true">${icon(ic)}</span><h2>${title}</h2></div>${lead ? html`<p class="panel-lead">${lead}</p>` : nothing}`;
    }

    /** 2.65.0 (padrão da família): quando as abas não cabem, a ponta de onde há mais some aos poucos, com uma seta. */
    _markTabs() {
      const t = this.renderRoot && this.renderRoot.querySelector(".tabs-wrap > .more-tabs");
      if (!t) return;
      t.parentElement.classList.toggle("has-left", t.scrollLeft > 2);
      t.parentElement.classList.toggle("has-right", t.scrollLeft + t.clientWidth < t.scrollWidth - 2);
      // a largura das abas muda quando a fonte do app termina de carregar: o tamanho de cada uma é acompanhado
      if (window.ResizeObserver && (!this._tabsRo || this._tabsRo.t !== t)) {
        if (this._tabsRo) this._tabsRo.ro.disconnect();
        const ro = new ResizeObserver(() => this._markTabs());
        ro.observe(t);
        t.querySelectorAll("button").forEach((b) => ro.observe(b));
        this._tabsRo = { t, ro };
      }
    }

    _sheetHead(title, back, ic = "") {
      return html`<div class="sheet-head">
        ${back ? html`<button class="icon-btn back" @click=${back} aria-label="Voltar">${icon("chevron-left")}</button>` : nothing}
        <h3 class="display">${icon(ic || this._sheetIc(title), "sh-ic")}${title}</h3>
        <button class="icon-btn" tabindex="-1" @click=${() => this._sheetBack()} aria-label="Fechar">${icon("x")}</button>
      </div>`;
    }

    _renderToast() {
      if (!this._toast) return nothing;
      const t = this._toast;
      const [backAgain, goTo] = APP.icAviso || ["undo-2", "arrow-right"];
      return html`<div class="toast ${this._sheet ? "has-sheet" : ""}" role="status">
        <span>${t.text}</span>
        ${t.action
          ? html`<button @click=${() => {
              this._toast = null;
              t.action.run();
            }}>${icon(t.action.icon || (t.action.label === "Desfazer" ? backAgain : goTo))}${t.action.label}</button>`
          : nothing}
      </div>`;
    }

    _showToast(text, action = null) {
      this._toastTimer?.();
      this._toast = { text, action, id: Date.now() };
      this._toastTimer = inTime(noticeTime(text, !!action), () => (this._toast = null));
    }

    // ------------------------------------------------------------ feedback

    _haptic(type) {
      if (this.env && this.env.haptic) this.env.haptic(type);
    }

    _renderConfirm() {
      const f = this._form;
      const ic = f.icon || confirmIc(f.label);
      // andando, o botão diz o que está fazendo («Restaurando…»)
      return html`
        <div class="sheet-head"><h3 class="display">${icon(ic, "sh-ic")}${f.title}</h3></div>
        <p class="confirm-text">${f.text}</p>
        ${this._confirmExtra()}
        <div class="sheet-actions">
          <button class="btn outline" ?disabled=${!!f.andando} @click=${() => this._sheetBack()}>${icon("x")}Cancelar</button>
          <button class="btn ${f.danger || /^Apagar/.test(f.label) ? "danger" : "primary"}" ?disabled=${!!f.andando} @click=${() => f.run()}>${icon(ic)}${f.andando || f.label}</button>
        </div>
      `;
    }

    _renderFoot() {
      // o nome, a versão e o que o app é (a linha do Sobre), só embaixo do Mais
      return html`<p class="foot"><b>${APP.nome.slice(0, -2)}<span class="ai-mark">IA</span></b><br />v${this._version} · ${APP.lema}</p>`;
    }

    /**
     * Opções › Atalho no celular: the path of the panel, for a pinned shortcut of the Home Assistant app (Android) that
     * opens the app straight from the home screen. Only inside Home Assistant (the path comes from the server).
     */
    _renderShortcut() {
      if (!this._shortcut) return nothing;
      return html`<div class="panel shortcut" id="atalho">
        ${this._secHead("smartphone", "Atalho no celular", `Um ícone na tela inicial do celular que abre o ${APP.nome} direto.`)}
        <ol class="steps">
          <li>No app do Home Assistant: <b>Configurações › Aplicativo complementar › Gerenciar atalhos</b>.</li>
          <li>Em <b>Atalho fixado</b>, escolha o tipo <b>Painel</b> e cole o <b>Caminho</b> abaixo.</li>
        </ol>
        <label class="field">
          <span class="flabel">${APP.semIcone ? nothing : icon("smartphone", "lbl-ic")}Caminho</span>
          <span class="copy-row"
            ><input type="text" id="${APP.prefixo}-shortcut" readonly .value=${this._shortcut} @focus=${(e) => e.target.select()} /><button
              type="button"
              class="btn outline"
              @click=${() => this._copyShortcut()}
            >
              ${icon("copy")}Copiar
            </button></span
          >
        </label>
      </div>`;
    }

    /** Copiar of Atalho no celular: over http there is no clipboard, so the text stays selected for a long press. */
    async _copyShortcut() {
      const input = this.renderRoot.querySelector(`#${APP.prefixo}-shortcut`);
      try {
        await navigator.clipboard.writeText(input.value);
        this._showToast("Caminho copiado");
      } catch {
        input.focus();
        input.select();
        this._showToast("Toque e segure no texto para copiar");
      }
    }

    _dateTime(ms) {
      const d = new Date(ms);
      const p = (n) => String(n).padStart(2, "0");
      return `${p(d.getDate())}/${p(d.getMonth() + 1)}/${d.getFullYear()} às ${p(d.getHours())}:${p(d.getMinutes())}`;
    }

    /** Mais › Configurações › Aparência › Cor do dia: on unless turned off. */
    _accentDaily() {
      return this._app("accent_daily", true) !== false;
    }

    /** The person of the house using this screen ("": a login that is not a person, like a shared tablet: sees all). */
    _me() {
      return (this._user && this._user.person) || "";
    }

    /** Mais › Configurações › Integrações › Usar IA: off hides everything that reads messages and photos with AI. */
    _aiOn() {
      return !this._app("ai_off", false);
    }
  };
