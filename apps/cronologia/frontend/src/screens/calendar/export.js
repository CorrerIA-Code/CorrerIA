// Exportar os eventos (.ics) e as janelas de quem não acha o calendário. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { otherButton, datesLine, datesText } from "../now/other-number.js";
import { calColor } from "../family/calendar-owners.js";
import { ymd, fromYmd, startOfDay, addDays, addMonths, isoLocal } from "../../helpers/util.js";
import { sameDayAfter } from "../../../../rootfs/app/services/kinds.js";
import { icon } from "../../helpers/icon.js";

export const ExportScreen = (Base) => class extends Base {
  _openExport() {
    this._openSheet("export", { cals: this._visible().map((c) => c.id), range: "12m" });
  }

  _exportRange(range, { de: src, ate: until } = {}) {
    if (range === "outro") return [fromYmd(src), addDays(fromYmd(until), 1)];
    const t = startOfDay(new Date());
    // até o mesmo dia do mês lá na frente, inteiro: até o dia 1, os 3 meses pedidos em 31 de dezembro paravam em fevereiro
    const ahead = (months) => addDays(sameDayAfter(t, months), 1);
    if (range === "3m") return [t, ahead(3)];
    if (range === "year") return [addMonths(t, -12), ahead(12)];
    return [t, ahead(12)];
  }

  _renderExportSheet() {
    const f = this._form;
    const cals = this._cals();
    const other = f.range === "outro";
    const [a, b] = this._exportRange(f.range, f);
    const url = f.cals.length ? this.api.exportUrl({ calendars: f.cals, start: isoLocal(a), end: isoLocal(b) }) : null;
    const toggle = (id) => this._setForm({ cals: f.cals.includes(id) ? f.cals.filter((x) => x !== id) : [...f.cals, id] });
    return html`
      ${this._sheetHead("Exportar agenda")}
      <div class="field">
        <span class="flabel">Calendários</span>
        <div class="chip-row">${cals.map((c) => html`<button class="pick list ${f.cals.includes(c.id) ? "on" : ""}" style=${calColor(this, c)} @click=${() => toggle(c.id)}><span class="dot"></span><span>${this._calLabel(c)}</span></button>`)}</div>
      </div>
      <div class="field">
        <span class="flabel">Período</span>
        <div class="chip-row">
          ${[
            ["3m", "Próximos 3 meses"],
            ["12m", "Próximos 12 meses"],
            ["year", "Do ano passado ao ano que vem"],
          ].map(([k, label]) => html`<button class="pick ${f.range === k ? "on" : ""}" @click=${() => this._setForm({ range: k })}>${icon("calendar-range")}<span>${label}</span></button>`)}
          ${/* O Outro abre com as datas do que estava marcado */ ""}
          ${otherButton({ on: other, dito: other ? datesText(f.de, f.ate) : "", abre: () => !other && this._setForm({ range: "outro", de: ymd(a), ate: ymd(addDays(b, -1)) }) })}
        </div>
        ${other ? datesLine({ de: f.de, ate: f.ate, max: 3_660, limite: "Até 10 anos por vez.", semana: this._app("week_start", 1), bid: "exp", muda: (d) => this._setForm(d) }) : nothing}
      </div>
      <p class="sheet-note">O que se repete vai uma vez só, com a repetição. Abre no Google Agenda, no Outlook e no iPhone.</p>
      <div class="sheet-actions">
        ${url && this.api.exportUrl({ calendars: ["calendar.x"], start: "a", end: "b" })
          ? html`<a class="btn primary" href=${url} download @click=${() => setTimeout(() => this._closeSheet(), 300)}>${icon("download")}Baixar .ics</a>`
          : html`<button class="btn primary" ?disabled=${!url} @click=${() => this._showToast("Na prévia os arquivos não são baixados.")}>${icon("download")}Baixar .ics</button>`}
      </div>
    `;
  }

  _renderOutlookSheet() {
    const admin = this._isAdmin(), steps = (this._ix().pages || {}).ms365_calendar;
    return html`
      ${this._sheetHead("Outlook no Home Assistant")}
      <p class="sheet-note top">O mais fácil é pelo CorrerIA. Sem ele, há dois caminhos pelo Home Assistant.</p>
      <div class="help-card">
        <b>${icon("calendar")}Conta do Outlook no CorrerIA</b>
        <p>No CorrerIA, abra Mais › Configurações › Integrações › Conta do Outlook, ligue <b>Agenda do Outlook</b> e entre com a sua conta. As agendas aparecem aqui.</p>
      </div>
      <div class="help-card">
        <b>${icon("briefcase")}MS365 Calendar (HACS)</b>
        <p>Cria calendários normais no Home Assistant e, com a opção de editar ligada, deixa <b>criar, mudar e apagar</b> compromissos do Outlook por aqui. Precisa de um registro de app no Microsoft Entra (Azure), que é gratuito; desde 2024 isso pede uma conta de trabalho/escola ou um diretório do Entra.</p>
        ${steps ? html`<a class="text-btn" href=${steps} target="_blank" rel="noopener noreferrer">Ver o passo a passo ${icon("external-link", "sm")}</a>` : html`<p>Para o passo a passo, procure por <b>MS365 Calendar</b> no HACS.</p>`}
      </div>
      <div class="help-card">
        <b>${icon("link")}Link .ics publicado</b>
        <p>No Outlook na web: Configurações › Calendário › Calendários compartilhados › Publicar um calendário, e copie o link ICS. No Home Assistant, adicione um <b>Calendário remoto</b> com esse link. É só leitura, e o Home Assistant atualiza sozinho.</p>
        ${admin ? html`<button class="text-btn" @click=${() => this._openInHA("/config/integrations/dashboard/add?domain=remote_calendar")}>Adicionar calendário remoto ${icon("chevron-right", "sm")}</button>` : nothing}
      </div>
    `;
  }

  _renderNoCalSheet() {
    return html`
      ${this._sheetHead("Nenhum calendário aceita compromissos")}
      <p class="sheet-note top">Os calendários daqui são só de leitura. Adicione um que aceite edição:</p>
      ${this._renderAddCalendars()}
    `;
  }
};
