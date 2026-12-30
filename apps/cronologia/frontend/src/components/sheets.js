// Qual janela aparece agora, com o título e o X. Mixed into <cronologia-app>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { renderGraficosOrdem, renderRelatorioOrdem } from "../screens/reports/card-order.js";
import { JANELAS_LARGAS } from "../core/labels.js";
import { icon } from "../core/keys.js";

export const SheetsMixin = (Base) => class extends Base {
  _renderSheet() {
    if (!this._sheet) return nothing;
    let body = nothing;
    // A janela fica com a cor do app; a cor do calendário, da tarefa ou da conta só no que mostra aquilo (os botões .pick.list, o .ev-head do
    // evento, o .preview-tile do Personalizar, as amostras e os .tile de cada um, cada um com o seu style)
    if (this._sheet === "event") body = this._renderEventSheet();
    else if (this._sheet === "form") body = this._renderFormSheet();
    else if (this._sheet === "scope") body = this._renderScope();
    else if (this._sheet === "mudou") body = this._renderMudou();
    else if (this._sheet === "confirm") body = this._renderConfirm();
    else if (this._sheet === "comprovante") body = this._renderComprovanteSheet();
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
    else if (this._sheet === "apagados") body = this._renderApagados();
    else if (this._sheet === "copias") body = this._renderCopias();
    else if (this._sheet === "faltou") body = this._renderFaltou();
    else if (this._sheet === "who") body = this._renderWhoSheet();
    else if (this._sheet === "lembrar") body = this._renderLembrar();
    else if (this._sheet === "medico") body = this._renderFolhaSheet();
    else if (this._sheet === "vacinas") body = this._renderVacinasSheet();
    else if (this._sheet === "vacina") body = this._renderVacinaSheet();
    else if (this._sheet === "medidas") body = this._renderMedidasSheet();
    else if (this._sheet === "medida") body = this._renderMedidaSheet();
    else if (this._sheet === "documentos") body = this._renderDocumentosSheet();
    else if (this._sheet === "documento") body = this._renderDocumentoSheet();
    else if (this._sheet === "aparelho") body = this._renderAparelhoSheet();
    else if (this._sheet === "sensores") body = this._renderSensoresSheet();
    else if (this._sheet === "sensor") body = this._renderSensorSheet();
    else if (this._sheet === "preparar") body = this._renderPreparar();
    else if (this._sheet === "livre") body = this._renderLivreSheet();
    else if (this._sheet === "mandar") body = this._renderMandarSheet();
    else if (this._sheet === "contar") body = this._renderContarSheet();
    else if (this._sheet === "mala") body = this._renderMalaSheet();
    else if (this._sheet === "carro") body = this._renderCarroSheet();
    else if (this._sheet === "carro-ed") body = this._renderCarroEdSheet();
    else if (this._sheet === "kmfeito") body = this._renderKmFeitoSheet();
    else if (this._sheet === "parte") body = this._renderPartSheet();
    else if (this._sheet === "periodlog") body = this._renderPeriodLogSheet();
    else if (this._sheet === "todo") body = this._renderTodoSheet();
    else if (this._sheet === "rvtodo") body = this._renderRvTarefa();
    else if (this._sheet === "bring") body = this._renderBringSheet();
    else if (this._sheet === "nowcards") body = this._renderNowCardsSheet();
    else if (this._sheet === "graficos") body = renderGraficosOrdem(this, icon); // Gráficos › Ordem dos cartões
    else if (this._sheet === "relatorio") body = renderRelatorioOrdem(this, icon); // E a do Relatório
    else if (this._sheet === "chat") body = this._renderChatSheet();
    else if (this._sheet === "extra") body = this._renderExtraSheet();
    else if (this._sheet === "demerit") body = this._renderDemeritSheet();
    else if (this._sheet === "fora") body = this._renderForaSheet();
    else if (this._sheet === "pessoa") body = this._renderPessoaSheet();
    else if (this._sheet === "prize") body = this._renderPrizeSheet();
    else if (this._sheet === "bill") body = this._renderBillSheet();
    else if (this._sheet === "estreia") body = this._renderEstreiaSheet();
    else if (this._sheet === "match") body = this._renderMatchSheet();
    else if (this._sheet === "noite") body = this._renderNoiteSheet();
    else if (this._sheet === "comprei") body = this._renderCompreiSheet();
    let style = "";
    // A janela do ResolvIA com a altura de dentro dela (o _rvMedir)
    if (this._sheet === "rvtodo" && this._rvq && this._rvq.alt) style += `height:${this._rvq.alt}px;`;
    const falar = this._passoFalar();
    return html`
      ${this._janela ? nothing : html`<div class="scrim ${this._sheet === "chat" ? "chat-scrim" : ""}" @click=${() => this._fechar()}></div>`}
      <div class="sheet ${JANELAS_LARGAS.has(this._sheet) && !falar ? "larga" : ""} ${falar ? "falar" : ""} ${this._sheet === "chat" ? "sheet-chat" : ""} ${this._sheet === "rvtodo" ? `sheet-rv ${this._rvq && this._rvq.pronto ? "pronto" : ""}` : ""}" tabindex="-1" role="dialog" aria-modal="true" style=${style} @keydown=${(e) => e.key === "Escape" && this._fechar()}>
        ${body}
      </div>
      ${this._renderSair()}
    `;
  }

  /** As janelas com Salvar e o que salva cada uma (o GuardaMixin pergunta antes de fechar sem salvar). */
  _guardaSalvar(sheet) {
    const f = this._form || {};
    if (sheet === "form") return f.kind === "tarefa" ? "_saveTodoForm" : f.kind ? "_saveKindForm" : "_saveForm";
    if (sheet === "pessoa" && f.aba === "voo") return "_saveVooForm";
    return { calendar: "_saveCalSheet", prize: "_savePrize", catbulk: "_cselSave", demerit: "_saveDemeritForm", extra: "_saveExtra", pessoa: "_savePessoa", comprei: "_saveComprei", vacina: "_saveVacina", medida: "_saveMedida", documento: "_saveDocumento", aparelho: "_saveAparelho", carro: "_anotaKm", "carro-ed": "_saveCarro" }[sheet] || null;
  }
};
