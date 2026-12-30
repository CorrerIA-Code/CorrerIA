// Levar para o médico, em Rotinas › Remédios: a pessoa, o período e a folha em PDF, com as receitas dos Anexos à parte
// (reports/doctor-sheet.js). Só sai pela mão de quem pede.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { foldText } from "../../../../rootfs/app/services/kinds.js";
import { personColor } from "../family/calendar-owners.js";
import { otherButton, otherRow, isValid } from "../now/other-number.js";
import { ymd } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { dayOf, textSize, formatOf } from "./attachments-ui.js";


const initial = (n) => (n || "?").trim().charAt(0).toUpperCase();
const READY_LIST = [[30, "30 dias"], [90, "3 meses"], [180, "6 meses"], [365, "1 ano"]];
const MAX = { dias: 3650, semanas: 520, meses: 120 };
const DAYS = { dias: 1, semanas: 7, meses: 30 };

export const SheetMixin = (Base) =>
  class extends Base {
    /** O botão, no fim dos remédios. */
    _renderSheetButton() {
      return html`<div class="intro-acts"><button type="button" class="btn outline" @click=${() => this._openDoctorSheet()}>${icon("stethoscope")}Levar para o médico</button></div>`;
    }

    _openDoctorSheet() {
      this._openSheet("medico", { quem: "", dias: 30, outro: null });
      this._readSheet();
    }

    async _readSheet() {
      this._doctorSheet = null;
      this.requestUpdate();
      let r;
      try {
        r = await this.api.medicalSheet();
      } catch (err) {
        r = { erro: err.message };
      }
      this._doctorSheet = r;
      if (this._sheet === "medico" && r.pessoas && r.pessoas.length === 1) this._setForm({ quem: r.pessoas[0].nome });
      this.requestUpdate();
    }

    _renderPageSheet() {
      const f = this._form;
      const r = this._doctorSheet;
      const head = this._sheetHead("Levar para o médico", this._parentSheet ? () => this._backToParent() : null);
      if (!r) return html`${head}<p class="field-hint">Lendo…</p>`;
      if (r.erro) return html`${head}<p class="field-hint" role="alert">${icon("circle-alert")}<span>${r.erro}</span></p><div class="sheet-actions"><button type="button" class="btn outline" @click=${() => this._readSheet()}>${icon("rotate-cw")}Tentar de novo</button></div>`;
      if (!r.pessoas.length) return html`${head}<p class="field-hint">${icon("info")}<span>${this._medOptions().on ? "Nenhum remédio no último ano nem medida anotada." : "Nenhum remédio no último ano."}</span></p>`;
      const days = f.outro ? (isValid(f.outro, MAX) ? Number(f.outro.n) * DAYS[f.outro.unit] : 0) : f.dias;
      const p = r.pessoas.find((x) => x.nome === f.quem);
      const recipes = (p && p.receitas) || [];
      const acc = this._accent ? this._accent() : null;
      const isPet = (n) => (this._ix().people || []).some((x) => x.pet && foldText(x.name) === foldText(n));
      const since = r.marcas_desde || "";
      const before = days && since > ymd(new Date((this._now || Date.now()) - (days - 1) * 864e5));
      const file = `remedios-${foldText(f.quem).replace(/[^a-z0-9]+/g, "-") || "pessoa"}-${ymd(new Date(this._now || Date.now()))}.pdf`;
      return html`${head}
        ${f.fixo ? nothing : html`<div class="field">
          <span class="flabel">Quem</span>
          <div class="chip-row" role="group" aria-label="Quem">
            ${r.pessoas.map(({ nome: n }) => {
              const on = f.quem === n;
              return html`<button type="button" class="pick person list ${on ? "on" : ""}" style=${personColor(this, n)} aria-pressed=${on ? "true" : "false"} @click=${() => this._setForm({ quem: n })}><span class="avatar sm">${isPet(n) ? icon("paw-print") : initial(n)}</span><span>${n}</span></button>`;
            })}
          </div>
        </div>`}
        <div class="field">
          <span class="flabel">Período</span>
          <div class="chip-row five-cols two-narrow">
            ${READY_LIST.map(([d, name]) => {
              const on = !f.outro && f.dias === d;
              return html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => this._setForm({ dias: d, outro: null })}>${icon("calendar-range")}<span>${name}</span></button>`;
            })}
            ${otherButton({ on: !!f.outro, abre: () => !f.outro && this._setForm({ outro: { n: 6, unit: "semanas" } }) })}
          </div>
          ${f.outro ? otherRow({ e: f.outro, max: MAX, antes: "Últimos", rotulo: "Quantos dias, semanas ou meses", muda: (e) => this._setForm({ outro: e }) }) : nothing}
          ${before ? html`<p class="field-hint">${icon("info")}<span>As doses contam desde ${dayOf(since)}: antes disso, o CronologIA não tem as marcas.</span></p>` : nothing}
        </div>
        ${recipes.length
          ? html`<div class="field attachments">
              <span class="flabel">Receitas</span>
              <ul class="attachment-list">${recipes.map((a) => html`<li class="attachment-row">
                <span class="attachment-ic">${icon(a.mime === "application/pdf" ? "file-text" : "images")}</span>
                <div class="attachment-txt"><b class="attachment-name" title=${a.nome}>${a.nome}</b><span class="attachment-meta">${[formatOf(a.mime), textSize(a.tamanho), dayOf(a.em)].filter(Boolean).join(" · ")}</span></div>
                <div class="attachment-acts"><a class="btn outline sm" href=${this.api.attachmentUrl(a)} download=${a.nome}>${icon("download")}<span>Baixar</span></a></div>
              </li>`)}</ul>
            </div>`
          : nothing}
        ${r.fora.length ? html`<p class="field-hint" role="alert">${icon("circle-alert")}<span>Falta o que está em ${r.fora.join(", ")}: o calendário não respondeu.</span></p>` : nothing}
        <div class="sheet-actions">
          ${p && days
            ? html`<a class="btn primary" href=${this.api.sheetPdfUrl({ quem: p.nome, dias: days, cor: acc && acc.fill })} download=${file}>${icon("download")}Baixar PDF</a>`
            : html`<button type="button" class="btn primary" disabled>${icon("download")}Baixar PDF</button>`}
        </div>`;
    }
  };
