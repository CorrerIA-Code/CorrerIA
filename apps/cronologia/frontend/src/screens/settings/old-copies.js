// Mais › Configurações › Dados: as cópias antigas de rotinas que ficaram no Google (data/old-copies.js, no servidor). O cartão só aparece quando há
// alguma.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { plural, failedMsg } from "../../helpers/util.js";
import { didNotCome, again } from "../../shared/search.js";
import { calLabel } from "../family/calendar-owners.js";
import { KIND_UI } from "../routines/labels.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.calendar)}</svg>`;
const calOf = (key) => key.split("|")[0];
const br = (day) => day.split("-").reverse().join("/");

export const BackupsMixin = (Base) =>
  class extends Base {
    /** As que dão para tirar, e onde estão: num calendário do Google ou em outro que também só cria e apaga. */
    _oldCopies() {
      const keys = (this._ix().copias || []).filter((k) => (this._cal(calOf(k)) || {}).canDelete);
      const google = keys.every((k) => ((this._entities || {})[calOf(k)] || {}).platform === "google");
      return { chaves: keys, no: google ? "no Google" : "no calendário", do: google ? "do Google" : "do calendário" };
    }

    _copiesCard() {
      const c = this._oldCopies();
      const n = c.chaves.length;
      if (!n) return nothing;
      return html`<div class="panel" id="copias">
        ${this._secHead("copy", `Limpeza ${c.do}`, `${n === 1 ? "1 cópia antiga de uma rotina" : `${n} cópias antigas de rotinas`} ${c.no}.`)}
        <div class="btn-row sec-actions">
          <button class="btn outline sm" @click=${() => this._openBackupCopies()}>${icon("eye")}Ver as cópias</button>
          <button class="btn danger sm" @click=${() => this._confirmCopies()}>${icon("trash")}Tirar ${c.do}</button>
        </div>
      </div>`;
    }

    async _openBackupCopies() {
      this._openSheet("copias", { list: null, error: null });
      const change = (ch) => this._sheet === "copias" && this._setForm(ch);
      try {
        change({ list: await this.api.copias() });
      } catch (err) {
        change({ error: didNotCome(err, "CronologIA") });
      }
    }

    _renderBackupCopies() {
      const f = this._form;
      const several = new Set((f.list || []).map((x) => x.cal)).size > 1;
      return html`
        ${this._sheetHead("Cópias antigas", null, "copy")}
        ${f.error
          ? again(f.error, () => this._openBackupCopies())
          : f.list == null
            ? html`<div class="imp-loading"><span class="spin">${icon("loader-circle")}</span><span>Carregando…</span></div>`
            : !f.list.length
              ? html`<p class="sheet-note top">Nenhuma cópia antiga.</p>`
              : html`<p class="sheet-note top">Ficaram ${this._oldCopies().no} quando a rotina mudou de dia. O CronologIA já esconde todas.</p>
                <div class="data-list">
                  ${f.list.map((x) => html`<div class="data-item"><div><b>${icon(KIND_UI.rotina.icon, "lbl-ic")}${x.summary}</b><span>${br(x.dia)}${several ? ` · ${calLabel(this, x.cal)}` : ""}</span></div></div>`)}
                </div>`}
      `;
    }

    _confirmCopies() {
      const c = this._oldCopies();
      const n = c.chaves.length;
      this._openSheet("confirm", {
        title: `Tirar ${plural(n, "cópia", "cópias")} ${c.do}?`,
        text: "As rotinas de verdade e o que já foi feito ficam como estão.",
        label: `Tirar ${c.do}`,
        icon: "trash",
        danger: true,
        run: async () => {
          const opened = this._ofThisWindow({ andando: "Tirando…" });
          try {
            const r = await this.api.tirarCopias(c.chaves);
            if (opened()) await this._closeSheet();
            this._haptic(r.sairam ? "medium" : "warning");
            const theyLeft = plural(r.sairam, "cópia saiu", "cópias saíram");
            this._showToast(!r.faltam ? (r.sairam ? `${theyLeft} ${c.do}` : `As cópias já saíram ${c.do}`) : `${theyLeft} e ${plural(r.faltam, "falta", "faltam")}. ${r.erro}`);
          } catch (err) {
            if (opened()) this._setForm({ andando: "" });
            this._showToast(failedMsg("Não consegui tirar", err));
          }
        },
      });
    }
  };
