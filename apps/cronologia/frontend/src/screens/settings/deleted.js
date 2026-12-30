// Mais › Configurações › Dados › Apagados, com os nomes e o desenho do ResolvIA e do MemorIA: o que a pessoa apagou pelo app nos últimos 30 dias
// (data/deleted.js, no servidor), e o Trazer de volta, que é também o Desfazer do aviso de quem apagou. O calendário que não existe mais: a pessoa
// escolhe outro na própria janela.
import { html, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { plural, clip, failedMsg } from "../../helpers/util.js";
import { calOptions, calColor, inCal } from "../family/calendar-owners.js";
import { when, why, day } from "./data-panel.js";
import { KIND_UI } from "../routines/labels.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.calendar)}</svg>`;

/** O que era: «Rotina · todo dia às 20:00», «Rotina · só 25/12/2026 às 20:00», «Conta · todo mês, desde 10/01/2027». */
export const whatItWas = (x) => `${KIND_UI[x.tipo].label} · ${x.escopo === "vez" ? "só " : ""}${when(x, x.escopo === "proximos")}`;
/** «apagada em 20/12/2026». */
const leftAt = (x) => `${["evento", "remedio"].includes(x.tipo) ? "apagado" : "apagada"} em ${day(new Date(x.em))}`;

export const DeletedMixin = (Base) =>
  class extends Base {
    _renderDeleted() {
      return this._form.escolhe ? this._renderChooseWhere(this._form) : super._renderDeleted();
    }

    _deletedRow(x, f) {
      return {
        ic: KIND_UI[x.tipo].icon,
        nome: x.summary,
        sub: `${whatItWas(x)} · ${leftAt(x)}`,
        botao: html`<button class="btn outline sm" aria-label="Trazer de volta: ${x.summary}" ?disabled=${!!f.busy} @click=${() => (x.sem ? this._chooseWhere(x) : this._bringsBack([x.id]))}>${icon("rotate-ccw")}${f.busy === x.id ? "Trazendo…" : "Trazer de volta"}</button>`,
      };
    }

    /** O Desfazer do aviso de quem apagou; ids: os do servidor (sem nenhum, ele não guardou). */
    _undoDelete(ids) {
      const whichOnes = (ids || []).filter(Boolean);
      return whichOnes.length ? { label: "Desfazer", run: () => this._bringsBack(whichOnes) } : null;
    }

    /** cal: outro calendário, quando o de antes não existe mais. */
    async _bringsBack(ids, cal = "") {
      const opened = () => this._sheet === "apagados";
      if (opened() && this._form.busy) return;
      if (opened()) this._setForm({ busy: ids[0] });
      let text;
      try {
        const r = await this.api.trazDeVolta(ids, cal);
        for (const c of r.cals) this._store.refresh(c);
        const n = r.voltaram;
        const where = r.cals.length === 1 ? ` ${inCal(this, this._cal(r.cals[0]) || { name: r.calendario }, 28)}` : "";
        const wasDone = r.haviam === n ? (n > 1 ? "Já estavam" : "Já estava") : n > 1 ? `${n} de volta` : "De volta";
        const [failure] = r.falhas;
        this._haptic(n ? "success" : "warning");
        text = !n ? failure.erro : `${wasDone}${where}${failure ? `, menos ${r.falhas.length === 1 ? `“${clip(failure.nome, 28)}”` : plural(r.falhas.length, "item", "itens")}: ${failure.erro}` : ""}${r.faltou.map((x) => `. ${why(x)}`).join("")}`;
        if (opened() && n) this._setForm({ escolhe: null });
      } catch (err) {
        text = failedMsg("Não consegui trazer de volta", err);
      }
      if (opened()) this._setForm({ busy: "" });
      this._showToast(text);
      if (opened()) await this._readDeleted();
    }

    /** O calendário de antes não existe mais, ou não deixa criar: em qual ele volta. */
    _chooseWhere(x) {
      if (!this._writable().length) return this._openSheet("nocal", {});
      this._setForm({ escolhe: x, cal: this._defaultCal() });
    }

    _renderChooseWhere(f) {
      const x = f.escolhe;
      const op = calOptions(this, this._writable());
      return html`
        ${this._sheetHead("Trazer de volta", () => this._setForm({ escolhe: null }), "rotate-ccw")}
        <p class="sheet-note top">O calendário ${x.calendario} não está mais aqui. Escolha outro para “${clip(x.summary, 40)}”.</p>
        <div class="field">
          <span class="flabel">${op.pessoas ? "De quem" : "Calendário"}</span>
          <div class="chip-row">${op.lista.map(({ c, label }) => html`<button class="pick list ${f.cal === c.id ? "on" : ""}" style=${calColor(this, c)} @click=${() => this._setForm({ cal: c.id })}><span class="dot"></span><span>${label}</span></button>`)}</div>
        </div>
        <div class="sheet-actions">
          <button class="btn primary" ?disabled=${!f.cal || !!f.busy} @click=${() => this._bringsBack([x.id], f.cal)}>${icon("rotate-ccw")}${f.busy ? "Trazendo…" : "Trazer de volta"}</button>
        </div>
      `;
    }
  };
