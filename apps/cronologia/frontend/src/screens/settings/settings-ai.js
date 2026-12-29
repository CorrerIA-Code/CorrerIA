// Configurações › Integrações: Usar IA, Falar, Uso da IA, Memória da IA e os sensores. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { temHA } from "../../shared/basics.js";
import { icon } from "../../core/keys.js";
import { AiPanels } from "../../shared/ai-panels.js";
import { aiLabel } from "../../shared/usage-panel.js";

export const SettingsAi = (Base) => class extends AiPanels(Base) {
  _renderAiPanel() {
    const ai = this._aiInfo();
    const ents = ai.entities || [];
    const agents = ai.agents || [];
    const sel = this._app("ai_entity", "");
    const busca = this._app("ai_search", "");
    const paraPesquisar = ents.filter((e) => !e.central || e.pesquisar);
    const nota = temHA() && !ents.some((e) => e.central && e.pesquisar) && sel && /^correria\.(claude|gemini|chatgpt)$/.test(sel) && !busca
      ? `Para o ${aiLabel(sel)} pesquisar na internet, atualize o CorrerIA. Ou escolha aqui uma IA do Home Assistant com busca na web.`
      : `Pesquisa a bula dos remédios.${temHA() ? " No Home Assistant, a busca na web precisa estar ligada na IA." : ""}`;
    return this._renderAiCard("A IA lê fotos e PDFs e conversa com você, por escrito ou falando.", {
      detalhe: ai.search ? `Para pesquisar, ${ai.search.name}.` : "",
      tem: agents.length > 0 || !!busca,
      campo: html`<label class="field">
        <span class="flabel">Para pesquisar na internet</span>
        <select class="select" aria-label="IA para pesquisar na internet" @change=${(e) => this._chooseAi(e.target.value, "ai_search")}>
          <option value="" ?selected=${!busca}>Igual à de conversar</option>
          ${paraPesquisar.length ? html`<optgroup label="Tarefas de IA">${this._opcoesIa(paraPesquisar, busca, [...paraPesquisar, ...agents, { id: busca }])}</optgroup>` : nothing}
          ${agents.length ? html`<optgroup label="Assistentes de conversa">${this._opcoesIa(agents, busca, [...agents, { id: busca }])}</optgroup>` : nothing}
          ${this._opcoesIa([], busca, [...paraPesquisar, ...agents])}
        </select>
        <span class="field-hint">${nota}</span>
      </label>`,
    });
  }

  /** Falar, at the top right of every screen: speak, the AI finds the events, you check and add. */
  _renderMicBtn() {
    const v = this._voice;
    if (!v || !v.ready || !this._aiOn() || !(this._ai && this._ai.ready)) return nothing;
    return html`<button class="mic-top" aria-label="Falar: adicionar compromisso falando" title="Falar" @click=${() => this._openImport("voice")}>${icon("mic")}<span class="top-lbl">Falar</span></button>`;
  }

  /** Mais › Configurações › Integrações › Sensores no Home Assistant: off unless turned on; off removes them. */
  _renderSensorsPanel() {
    if (!temHA()) return nothing;
    const on = this._app("sensors_on", false) === true;
    // without Usar recompensas: no sensor of the placar, no demérito, no points
    const sc = this._score && this._score();
    const score = !!(sc && sc.enabled && sc.participants.length);
    const list = [
      ["sensor.cronologia_remedios_hoje", "doses a tomar hoje"],
      ["binary_sensor.cronologia_remedio_atrasado", "ligado quando um remédio atrasa"],
      ["sensor.cronologia_proximo_remedio", "a hora da próxima dose de hoje"],
      ["sensor.cronologia_rotinas_pendentes", "rotinas da casa que faltam hoje"],
      ["sensor.cronologia_rotinas_atrasadas", "rotinas atrasadas agora"],
      ["sensor.cronologia_manutencoes_vencidas", "manutenções vencidas"],
      ["sensor.cronologia_proxima_manutencao", "o dia da próxima manutenção"],
      ["sensor.cronologia_proximo", "quando começa o próximo compromisso"],
      ["binary_sensor.cronologia_ferias", "ligado no modo férias"],
      ...(score ? [["sensor.cronologia_placar", "quem lidera o placar"]] : []),
      ...(this._aiOn() ? [["sensor.cronologia_ia_hoje", "pedidos à IA hoje"]] : []),
    ];
    return html`<div class="panel" id="sensores">
      ${this._secHead("activity", "Sensores no Home Assistant")}
      <div class="row switch-row">
        <div class="grow"><div class="label">Criar sensores</div><div class="hint" style="white-space:normal">O que o CronologIA acompanha aparece no Home Assistant, para usar em painéis e automações.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(e) => this._saveAppPrefs({ sensors_on: e.target.checked ? true : null })} aria-label="Criar sensores" /><span class="track"></span></label>
      </div>
      ${on ? html`<div class="sub-op"><div class="sub-box sensor-list">${list.map(([id, t]) => html`<div class="sensor-row"><code>${id.split(/(?<=_)/).map((part) => html`${part}<wbr>`)}</code><span>${t}</span></div>`)}</div></div>` : nothing}
      <div class="ha-events">
        <b>Eventos para automações</b>
        <span class="ha-ev-lead">Marque sem abrir o CronologIA, por uma automação, uma rotina da Alexa ou uma etiqueta NFC. Os eventos valem mesmo com os sensores desligados.</span>
        <div class="sensor-list">
          <div class="sensor-row"><code>cronologia_feito</code><span>com <code>nome: Filtro de água</code>: marca como feito o remédio, a rotina ou a manutenção de hoje com esse nome.${score ? html` Se valer pontos, mande também <code>quem: Davi</code>.` : nothing}</span></div>
          ${score ? html`<div class="sensor-row"><code>cronologia_demerito</code><span>com <code>nome</code> e <code>quem</code>: desconta esse demérito de quem foi.</span></div>` : nothing}
        </div>
      </div>
    </div>`;
  }
};
