// Lembrar alguém, na ficha de uma rotina ou manutenção que falta: o botão abre as pessoas da casa por cima dela; o toque numa manda «Ana lembrou» ao
// celular dela, com Concluir e Mais tarde (o servidor: shared/remind.js).
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { colorVars, NO_CONNECTION, noResponse } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS["calendar-clock"])}</svg>`;
const initial = (name) => (name || "?").trim().charAt(0).toUpperCase();
const merge = (names) => (names.length > 1 ? `${names.slice(0, -1).join(", ")} e ${names.at(-1)}` : names[0]);

export const RememberMixin = (Base) =>
  class extends Base {
    /** O botão, embaixo do Pular; it: {key, summary}. */
    _rememberButton(it) {
      return html`<button type="button" class="btn outline lembrar" @click=${() => this._openRemember(it)}>${icon("bell")}Lembrar alguém</button>`;
    }

    _openRemember(it) {
      this._openSubSheet("lembrar", { key: it.key, nome: it.summary, indo: "" });
      this._readReminderPeople();
    }

    async _readReminderPeople() {
      this._comCelular = undefined;
      this.requestUpdate();
      try {
        this._comCelular = await this.api.lembrarPessoas();
      } catch {
        this._comCelular = null;
      }
      this.requestUpdate();
    }

    _renderRemember() {
      const f = this._form;
      const allItems = this._comCelular;
      const with_ = (allItems || []).filter((p) => p.phone);
      const without = (allItems || []).filter((p) => !p.phone).map((p) => p.name);
      return html`${this._sheetHead("Lembrar alguém", null, "bell")}
        <p class="confirm-text">${f.nome}</p>
        <div class="field">
          ${allItems === undefined
            ? html`<p class="field-hint">Procurando as pessoas da casa…</p>`
            : allItems === null
              ? html`<p class="field-hint">Não consegui ver as pessoas da casa.</p><button type="button" class="btn outline" style="width:100%" @click=${() => this._readReminderPeople()}>${icon("rotate-cw")}Tentar de novo</button>`
              : with_.length
                ? html`<div class="who-grid" role="group" aria-label="Quem recebe o lembrete">${with_.map(
                    (p) => html`<button type="button" class="who-btn" style=${colorVars(this._pColor(p.name), this._dark)} ?disabled=${!!f.indo} @click=${() => this._remember(p)}><span class="avatar xl">${f.indo === p.id ? icon("loader-circle", "spin") : initial(p.name)}</span><b>${p.name}</b></button>`
                  )}</div>`
                : html`<p class="field-hint">${icon("info")}<span>${without.length ? window.appsDoSite.casa().ninguemTem : window.appsDoSite.casa().ha ? "Nenhuma pessoa da casa no Home Assistant." : "Nenhuma pessoa cadastrada no site."}</span></p>`}
          ${with_.length && without.length ? html`<p class="field-hint">${icon("info")}<span>Sem celular para ${merge(without)}: ${window.appsDoSite.casa().comoLigar}</span></p>` : nothing}
          ${f.falhou ? html`<p class="field-hint" role="alert">${icon("circle-alert")}<span>${f.falhou}</span></p>` : nothing}
        </div>`;
    }

    async _remember(p) {
      const f = this._form;
      if (f.indo) return;
      this._haptic("light");
      this._setForm({ indo: p.id, falhou: "" });
      try {
        await this.api.lembrar(f.key, p.id);
        this._showToast(p.me ? "O lembrete foi para o seu celular." : `O lembrete foi para o celular de ${p.name}.`);
        if (this._sheet === "lembrar") this._requestClose();
      } catch (err) {
        // o que o servidor diz já é a frase inteira («Beto recebeu este lembrete às 10:05…»)
        if (this._sheet === "lembrar") this._setForm({ indo: "", falhou: noResponse(err) ? NO_CONNECTION : err.message });
      }
    }
  };
