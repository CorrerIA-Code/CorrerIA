// Configurações › Integrações: Usar IA, Falar, Uso da IA e Memória da IA. Mixed into <memoria-app>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { icon } from "../helpers/icon.js";
import { AiPanels } from "../shared/ai-panels.js";

export const SettingsAi = (Base) => class extends AiPanels(Base) {
  _enableAi(on) {
    return this._setAiOn(on);
  }

  _renderAiPanel() {
    return this._renderAiCard("A IA organiza o que você fala, lê fotos e mensagens e conversa com você.");
  }

  _renderVoicePanel() {
    return super._renderVoicePanel("Quem transforma a sua fala em texto.", this._renderRecordToggle());
  }

  /** Falar, at the top right of the screens: say a sheet; the AI organizes it and you review. */
  _renderMicBtn() {
    if (!this._aiOn() || !this._voice || !this._voice.ready) return nothing;
    return html`<button class="mic-top" aria-label="Falar: adicionar folha falando" title="Falar" @click=${() => this._openNew("voice")}>${icon("mic")}<span class="top-lbl">Falar</span></button>`;
  }
};
