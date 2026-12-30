// «Faltam 12 dias para a praia». O Contar os dias, na ficha de um compromisso, abre a janela das figuras; daí em diante, os dias que faltam aparecem
// no Agora e na Tela cheia, até três contagens, e no dia o cartão faz festa. As contas e quem acompanha o compromisso: services/countdown.js.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { FIGURES, keyOf, missingText, figure, suggestsFigure } from "../../../../rootfs/app/services/countdown.js";
import { betweenDays } from "../../../../rootfs/app/services/preparation-rules.js";
import { addDays, clip, dayLabel, fromYmd, failedMsg, ymd } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

export const CountdownMixin = (Base) =>
  class extends Base {
    _countdownOn() {
      return this._app("contagem_on", false) === true;
    }

    _countdownToday() {
      return ymd(new Date(this._now));
    }

    /** As contagens que esta pessoa vê: as dos calendários à vista, da mais perto para a mais longe. */
    _countdowns() {
      if (!this._countdownOn()) return [];
      const today = this._countdownToday();
      return (this._ix().contagens || []).filter((c) => c.data >= today && this._visible().some((cal) => cal.id === c.cal));
    }

    _countOf(e) {
      return (this._countdownOn() && e.uid && (this._ix().contagens || []).find((c) => c.chave === keyOf(e.cal, e.uid, e.rid))) || null;
    }

    // ---------------------------------------------------------------- na ficha

    /** O botão: num compromisso que não passou, para contar ou, contando, para mudar a figura e parar. */
    _renderCountButton(e) {
      const c = this._countOf(e);
      if (!this._countdownOn() || !e.uid || ymd(e.start) < this._countdownToday()) return nothing;
      return html`<button type="button" class="btn outline kind-act" id="count" @click=${() => this._openSubSheet("contar", { ev: e, chave: c ? c.chave : "", figura: c ? c.figura : suggestsFigure(e.summary) })}>${icon("hourglass")}${c ? "Mudar a contagem" : "Contar os dias"}</button>`;
    }

    _renderCountSheet() {
      const { ev, chave: key, figura: fig } = this._form;
      const now = new Date(this._now);
      return html`${this._sheetHead("Contar os dias", () => this._requestClose(), "hourglass")}
        <p class="sheet-note top">${clip(ev.summary, 60)} · ${dayLabel(ev.start, now, { cap: false })}</p>
        <div class="field"><span class="flabel">Figura</span>
          <div class="chip-row grid" role="radiogroup" aria-label="Figura">
            ${FIGURES.map((f) => html`<button type="button" class="pick ${f.id === fig ? "on" : ""}" role="radio" aria-checked=${f.id === fig ? "true" : "false"} @click=${() => this._setForm({ figura: f.id })}>${icon(f.ic)}<span>${f.nome}</span></button>`)}
          </div>
        </div>
        <div class="sheet-actions">
          ${key ? html`<button type="button" class="btn danger trash" @click=${() => this._forCount()} aria-label="Parar de contar">${icon("trash")}</button>` : nothing}
          <button type="button" class="btn primary" @click=${() => this._putCount(ev, fig)}>${icon("check")}${key ? "Salvar" : "Contar os dias"}</button>
        </div>`;
    }

    async _putCount(ev, fig, back = true) {
      try {
        await this.api.putCountdown(ev.cal, ev.uid, ev.rid, fig, { summary: ev.summary, start: ev.allDay ? ymd(ev.start) : ev.start.toISOString(), description: ev.description || "" });
      } catch (err) {
        return this._showToast(failedMsg("Não consegui contar", err));
      }
      this._haptic("light");
      this._showToast(missingText(ymd(ev.start), this._countdownToday()));
      if (back && this._sheet === "contar") this._backToParent();
    }

    async _forCount() {
      const { ev, chave: key } = this._form;
      const was = this._countOf(ev);
      try {
        await this.api.removeCountdown(key);
      } catch (err) {
        return this._showToast(failedMsg("Não consegui parar", err));
      }
      this._haptic("light");
      this._showToast("Parou de contar", { label: "Desfazer", run: () => this._putCount(ev, was ? was.figura : "", false) });
      if (this._sheet === "contar") this._backToParent();
    }

    // ---------------------------------------------------------------- no Agora e na Tela cheia

    async _openCount(c) {
      const src = fromYmd(c.data);
      const until = addDays(src, 1);
      const finds = () => this._store.query(src, until).find((e) => keyOf(e.cal, e.uid, e.rid) === c.chave);
      for (let i = 0; i < 50 && !finds() && !this._store.ensure(src, until); i++) await new Promise((r) => setTimeout(r, 100));
      const e = finds();
      if (e) this._openEvent(e);
      else this._showToast("Não achei na agenda. Tente de novo daqui a pouco.");
    }

    _renderCountNow() {
      const l = this._countdowns();
      if (!l.length) return nothing;
      const [today, now] = [this._countdownToday(), new Date(this._now)];
      return html`<div class="panel countdown" id="contagem-agora">
        ${this._panelHead("hourglass", "accent", "Contando os dias")}
        ${l.map((c) => {
          const n = betweenDays(today, c.data);
          return html`<button type="button" class="bill gerencia-notice bill-line ${n ? "" : "hoje"}" aria-label="${c.nome}: ${missingText(c.data, today)}" @click=${() => this._openCount(c)}>
            <span class="bill-fig">${icon(figure(c.figura).ic)}</span>
            <span class="bill-tx"><b>${c.nome}</b><small>${dayLabel(fromYmd(c.data), now)}</small></span>
            ${n ? html`<span class="gerencia-notice-n bill-n">${n}<small>${n === 1 ? "dia" : "dias"}</small></span>` : html`<span class="gerencia-notice-n bill-n">É hoje!</span>`}
          </button>`;
        })}
      </div>`;
    }

    /** No alto do painel da casa, lado a lado. */
    _renderCountPanel() {
      const l = this._countdowns();
      if (!l.length) return nothing;
      const today = this._countdownToday();
      return html`<div class="wall-bills" id="countdown-panel">
        ${l.map((c) => html`<button type="button" class="wall-account ${c.data === today ? "hoje" : ""}" @click=${() => this._openCount(c)}>
          <span class="bill-fig">${icon(figure(c.figura).ic)}</span>
          <span class="wall-account-tx"><b>${missingText(c.data, today)}</b><small>${c.nome}</small></span>
        </button>`)}
      </div>`;
    }
  };
