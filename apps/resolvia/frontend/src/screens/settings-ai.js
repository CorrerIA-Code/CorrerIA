// Configurações › Integrações: Usar IA, Falar, Uso da IA, Memória da IA e os sensores. Mixed into <resolvia-panel>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { hasHA } from "../shared/basics.js";
import { icon } from "../core/keys.js";
import { AiPanels } from "../shared/ai-panels.js";

export const SettingsAi = (Base) => class extends AiPanels(Base) {
  _aiInfo() {
    return this._ai || (this.hass && this.hass.resolvia && this.hass.resolvia.ai) || { ready: false, images: false, entities: [] };
  }

  _renderAiPanel() {
    return this.hass.resolvia ? this._renderAiCard("A IA lê fotos e mensagens, escolhe o Comece por aqui e conversa com você.") : nothing;
  }

  /** Falar, at the top right of the screens: speak the items, they are separated, you check and add.
   *  Mais › Configurações › Integrações › Usar IA off: no Falar. */
  _renderMicBtn(listId = null) {
    if (!this._aiOn() || !this._voice || !this._voice.ready) return nothing;
    return html`<button class="mic-top" aria-label="Falar: adicionar falando" title="Falar" @click=${() => this._openImport(listId, "voice")}>${icon("mic")}<span class="top-lbl">Falar</span></button>`;
  }

  /** Mais › Configurações › Integrações › Sensores no Home Assistant: off unless turned on; off removes it. */
  _renderSensorsPanel() {
    if (!this.hass.resolvia || !hasHA()) return nothing;
    const on = this._app("sensors_on", false) === true;
    return html`<div class="panel" id="sensores">
      ${this._secHead("activity", "Sensores no Home Assistant")}
      <div class="row switch-row">
        <div class="grow"><div class="label">${icon("activity", "lbl-ic")}Criar sensores</div><div class="hint" style="white-space:normal">O que o ResolvIA acompanha aparece no Home Assistant, para usar em painéis e automações.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(e) => this._saveAppPrefs({ sensors_on: e.target.checked ? true : null })} aria-label="Criar sensores" /><span class="track"></span></label>
      </div>
      ${on
        ? html`<div class="sub-op"><div class="sub-box sensor-list">
            ${[
              ["sensor.resolvia_atrasados", "tarefas atrasadas"],
              ["sensor.resolvia_vence_hoje", "o que vence hoje"],
              ["sensor.resolvia_paradas", "tarefas paradas há mais de 30 dias"],
              ["binary_sensor.resolvia_compras", "ligado com algo para comprar"],
              ...(this._aiOn() ? [["sensor.resolvia_ia_hoje", "pedidos à IA hoje"]] : []),
            ].map(([id, what]) => html`<div class="sensor-row"><code>${id.split(/(?<=_)/).map((part) => html`${part}<wbr>`)}</code><span>${what}</span></div>`)}
          </div></div>`
        : nothing}
    </div>`;
  }

  // ---------- sheets

  /** A janela de cadastro sozinha sem onde criar: o porquê e o Fechar (o fechou para o CorrerIA). */
  _renderEmptyDialog() {
    if (this._dialog.fase !== "vazia") return nothing;
    // A Nova lista sem quem administra o Home Assistant
    const itemList = this._dialog.tipo === "lista";
    const edit = !!this._dialog.editar; // A tarefa que não está mais aberta
    const title = edit ? "Editar tarefa" : itemList ? "Nova lista" : "Nova tarefa";
    const why = edit ? "Essa tarefa não está mais aberta nessa lista." : itemList ? "Só quem administra cria listas." : "Nenhuma lista deixa adicionar nada.";
    return html`<div class="window-empty">
      <div class="sheet-head"><h3 class="display">${icon(edit ? "pencil" : itemList ? "list-plus" : "plus", "sh-ic")}${title}</h3></div>
      <p class="sheet-note with-icon">${icon("circle-alert")}<span>${why}</span></p>
      <div class="sheet-actions"><button class="btn outline" @click=${() => this._dialogOrder()}>${icon("x")}Fechar</button></div>
    </div>`;
  }
};
