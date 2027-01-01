// Qual janela aparece agora, com o título e o X. Mixed into <cronologia-app>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { icon } from "../helpers/icon.js";
import { renderChartsOrder, renderReportOrder } from "../screens/reports/card-order.js";
import { WIDE_DIALOGS } from "../core/labels.js";

export const SheetsMixin = (Base) => class extends Base {
  _renderSheet() {
    if (!this._sheet) return nothing;
    let body = nothing;
    // A janela fica com a cor do app; a cor do calendário, da tarefa ou da conta só no que mostra aquilo (os botões .pick.list, o .ev-head do
    // evento, o .preview-tile do Personalizar, as amostras e os .tile de cada um, cada um com o seu style)
    if (this._sheet === "event") body = this._renderEventSheet();
    else if (this._sheet === "form") body = this._renderFormSheet();
    else if (this._sheet === "scope") body = this._renderScope();
    else if (this._sheet === "mudou") body = this._renderChanged();
    else if (this._sheet === "confirm") body = this._renderConfirm();
    else if (this._sheet === "comprovante") body = this._renderReceiptSheet();
    else if (this._sheet === "catbulk") body = this._renderCatBulkSheet();
    else if (this._sheet === "import") body = this._renderImportSheet();
    else if (this._sheet === "calendar") body = this._renderCalSheet();
    else if (this._sheet === "export") body = this._renderExportSheet();
    else if (this._sheet === "outlook") body = this._renderOutlookSheet();
    else if (this._sheet === "nocal") body = this._renderNoCalSheet();
    else if (this._sheet === "maint") body = this._renderMaintSheet();
    else if (this._sheet === "anyday") body = this._renderAnyDaySheet();
    else if (this._sheet === "versions") body = this._renderVersions();
    else if (this._sheet === "backups") body = this._renderBackups();
    else if (this._sheet === "apagados") body = this._renderDeleted();
    else if (this._sheet === "copias") body = this._renderBackupCopies();
    else if (this._sheet === "faltou") body = this._renderWasMissing();
    else if (this._sheet === "who") body = this._renderWhoSheet();
    else if (this._sheet === "lembrar") body = this._renderRemember();
    else if (this._sheet === "medico") body = this._renderPageSheet();
    else if (this._sheet === "vacinas") body = this._renderVaccinesSheet();
    else if (this._sheet === "vacina") body = this._renderVaccineSheet();
    else if (this._sheet === "medidas") body = this._renderMeasuresSheet();
    else if (this._sheet === "medida") body = this._renderMeasureSheet();
    else if (this._sheet === "documentos") body = this._renderDocumentsSheet();
    else if (this._sheet === "documento") body = this._renderDocumentSheet();
    else if (this._sheet === "aparelho") body = this._renderDeviceSheet();
    else if (this._sheet === "sensores") body = this._renderSensoresSheet();
    else if (this._sheet === "sensor") body = this._renderSensorSheet();
    else if (this._sheet === "preparar") body = this._renderPrepare();
    else if (this._sheet === "livre") body = this._renderFreeSheet();
    else if (this._sheet === "mandar") body = this._renderSendSheet();
    else if (this._sheet === "contar") body = this._renderCountSheet();
    else if (this._sheet === "mala") body = this._renderSuitcaseSheet();
    else if (this._sheet === "carro") body = this._renderCarSheet();
    else if (this._sheet === "carro-ed") body = this._renderCarEditSheet();
    else if (this._sheet === "kmfeito") body = this._renderKmDoneSheet();
    else if (this._sheet === "parte") body = this._renderPartSheet();
    else if (this._sheet === "periodlog") body = this._renderPeriodLogSheet();
    else if (this._sheet === "todo") body = this._renderTodoSheet();
    else if (this._sheet === "rvtodo") body = this._renderRvTask();
    else if (this._sheet === "bring") body = this._renderBringSheet();
    else if (this._sheet === "nowcards") body = this._renderNowCardsSheet();
    else if (this._sheet === "graficos") body = renderChartsOrder(this, icon); // Gráficos › Ordem dos cartões
    else if (this._sheet === "relatorio") body = renderReportOrder(this, icon); // E a do Relatório
    else if (this._sheet === "chat") body = this._renderChatSheet();
    else if (this._sheet === "extra") body = this._renderExtraSheet();
    else if (this._sheet === "demerit") body = this._renderDemeritSheet();
    else if (this._sheet === "fora") body = this._renderOutsideSheet();
    else if (this._sheet === "pessoa") body = this._renderPersonSheet();
    else if (this._sheet === "prize") body = this._renderPrizeSheet();
    else if (this._sheet === "bill") body = this._renderBillSheet();
    else if (this._sheet === "estreia") body = this._renderReleaseSheet();
    else if (this._sheet === "match") body = this._renderMatchSheet();
    else if (this._sheet === "noite") body = this._renderNightSheet();
    else if (this._sheet === "comprei") body = this._renderBoughtSheet();
    let style = "";
    // A janela do ResolvIA com a altura de dentro dela (o _rvMeasure)
    if (this._sheet === "rvtodo" && this._rvq && this._rvq.alt) style += `height:${this._rvq.alt}px;`;
    const speak = this._stepSpeak();
    return html`
      ${this._dialog ? nothing : html`<div class="scrim ${this._sheet === "chat" ? "chat-scrim" : ""}" @click=${() => this._requestClose()}></div>`}
      <div class="sheet ${WIDE_DIALOGS.has(this._sheet) && !speak ? "is-wide" : ""} ${speak ? "speak" : ""} ${this._sheet === "chat" ? "sheet-chat" : ""} ${this._sheet === "rvtodo" ? `sheet-rv ${this._rvq && this._rvq.pronto ? "ready" : ""}` : ""}" tabindex="-1" role="dialog" aria-modal="true" style=${style} @keydown=${(e) => e.key === "Escape" && this._requestClose()}>
        ${body}
      </div>
      ${this._renderLeave()}
    `;
  }

  /** As janelas com Salvar e o que salva cada uma (o StoreMixin pergunta antes de fechar sem salvar). */
  _storeSave(sheet) {
    const f = this._form || {};
    if (sheet === "form") return f.kind === "tarefa" ? "_saveTodoForm" : f.kind ? "_saveKindForm" : "_saveForm";
    if (sheet === "pessoa" && f.aba === "voo") return "_saveFlightForm";
    return { import: "_importSave", calendar: "_saveCalSheet", prize: "_savePrize", catbulk: "_cselSave", demerit: "_saveDemeritForm", extra: "_saveExtra", pessoa: "_savePerson", comprei: "_saveBought", vacina: "_saveVaccine", medida: "_saveMeasure", documento: "_saveDocument", aparelho: "_saveDevice", carro: "_noteKm", "carro-ed": "_saveCarInfo", preparar: "_savePrepare" }[sheet] || null;
  }
};
