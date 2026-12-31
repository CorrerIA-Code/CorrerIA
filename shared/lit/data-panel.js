// Configurações › Dados: exportar, backup, apagados, importar, versões anteriores e começar do zero, e as janelas com a lista de
// cada um. O que cada app diz e o que a mais ele tem vem do _dataTexts dele; restaurar, importar e apagar tudo são de cada um.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { icon } from "../helpers/icon.js";
import { APP } from "../core/app.js";
import { ServerCalls } from "../core/server-calls.js";
import { again, didNotCome } from "./search.js";
import { backupEvery, DELETED_NUMBERS, HISTORY_NUMBERS, keptFor, PHOTO_NUMBERS, USAGE_NUMBERS } from "./number-field.js";
import { HouseNumbers } from "./number-options.js";

export const size = (n) => (n > 1048576 ? `${(n / 1048576).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);
const dateBR = (ymd) => String(ymd).split("-").reverse().join("/");
const noFolder = () => window.appsDoSite.casa().noFolder(APP.nome);

export const DataPanelBase = (Base) =>
  class extends HouseNumbers(ServerCalls(Base)) {
    /** O que está andando na aba («backup»…). */
    get _dataGoing() {
      return this._busy;
    }
    set _dataGoing(o) {
      this._busy = o;
    }

    /** «por 30 dias»: quanto tempo os apagados ficam. */
    _keptFor() {
      return keptFor(this._app("apagados_dias", null) ?? undefined);
    }

    /** Por que a lista de uma janela não veio. */
    _whyNotCame(err) {
      return didNotCome(err, APP.nome);
    }

    // ------------------------------------------------------------ as janelas com uma lista

    /** erro, com o Tentar de novo; null: ainda vindo; vazia: a frase; senão uma linha para cada um ({ic, nome, sub, dica, botao}). */
    _dialogList({ titulo: title, ic, erro: error, deNovoFn: retryFn, lista: itemList, vazio: empty, linha: row, cls = "" }) {
      return html`
        ${this._sheetHead(title, null, ic)}
        ${error
          ? again(error, retryFn)
          : itemList == null
            ? html`<div class="imp-loading"><span class="spin">${icon("loader-circle")}</span><span>Carregando…</span></div>`
            : !itemList.length
              ? typeof empty === "string" ? html`<p class="sheet-note top">${empty}</p>` : empty
              : html`<div class="data-list ${cls}">
                  ${itemList.map((x) => {
                    const l = row(x);
                    return html`<div class="data-item">
                      <div><b>${l.ic ? icon(l.ic, "lbl-ic") : nothing}${l.nome}</b><span title=${l.dica || nothing}>${l.sub}</span></div>
                      ${l.botao}
                    </div>`;
                  })}
                </div>`}
      `;
    }

    _restoreButton(fn) {
      return html`<button class="btn outline sm" @click=${fn}>${icon("archive-restore")}Restaurar</button>`;
    }

    // ---------- Backups

    async _loadBackups() {
      if (!this._knows("backups")) return;
      try {
        this._backups = await this._asks("backups");
      } catch (err) {
        this._backups = { erro: this._whyNotCame(err), backups: [] }; // dizia que a pasta não deixa gravar
      }
      this.requestUpdate();
    }

    _backupsAgain() {
      this._backups = null;
      this.requestUpdate();
      return this._loadBackups();
    }

    /** PADROES.md: o Restaurar fica dentro do Ver backups, como no Ver versões. */
    async _openBackups() {
      this._openSheet("backups", {});
      await this._loadBackups();
      if (this._sheet === "backups") this.requestUpdate();
    }

    _backupCreated() {
      return "Backup criado";
    }

    async _createBackup() {
      this._dataGoing = "backup";
      this.requestUpdate();
      try {
        this._showToast(this._backupCreated(await this._asks("createBackup")));
        this._haptic("success");
        await this._loadBackups();
      } catch (err) {
        this._showToast(this._didNotWork("Não consegui criar o backup.", err));
      }
      this._dataGoing = null;
      this.requestUpdate();
    }

    _noBackups() {
      return "Nenhum backup. Toque em Criar backup.";
    }

    _renderBackups() {
      const b = this._backups;
      return this._dialogList({
        titulo: "Backups",
        ic: "archive",
        erro: b && b.erro,
        deNovoFn: () => this._backupsAgain(),
        lista: b && (b.available === false ? [] : (b.backups || []).slice(0, 10)),
        vazio: b && b.available === false ? html`<div class="imp-error">${icon("circle-alert")}<span>${noFolder()}</span></div>` : this._noBackups(),
        linha: (x) => ({ nome: this._dateTime(x.date), dica: x.name, sub: `${size(x.size)} · ${x.name}`, botao: this._restoreButton(() => this._confirmRestoreBackup(x)) }),
      });
    }

    // ---------- Versões anteriores

    async _openVersions() {
      this._openSheet("versions", { list: null, error: null });
      await this._readVersions();
    }

    async _readVersions() {
      try {
        const list = await this._asks("versions");
        if (this._sheet === "versions") this._setForm({ list });
      } catch (err) {
        if (this._sheet === "versions") this._setForm({ error: this._whyNotCame(err) });
      }
    }

    _renderVersions() {
      const f = this._form;
      return this._dialogList({
        titulo: "Versões anteriores",
        ic: "archive-restore",
        erro: f.error,
        deNovoFn: () => (this._setForm({ list: null, error: null }), this._readVersions()),
        lista: f.list,
        vazio: "Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.",
        linha: (v) => ({ nome: this._dateTime(v.when), sub: this._whatItHas(v), botao: this._restoreButton(() => this._confirmRestoreVersion(v)) }),
      });
    }

    // ---------- Apagados

    async _openDeleted() {
      this._openSheet("apagados", { list: null, error: null });
      await this._readDeleted();
    }

    async _readDeleted() {
      try {
        const list = await this._asks("apagados");
        if (this._sheet === "apagados") this._setForm({ list, error: null });
      } catch (err) {
        if (this._sheet === "apagados") this._setForm({ error: this._whyNotCame(err) });
      }
    }

    _renderDeleted() {
      const f = this._form;
      return this._dialogList({
        titulo: "Apagados",
        ic: "rotate-ccw",
        cls: "deleted",
        erro: f.error,
        deNovoFn: () => (this._setForm({ list: null, error: null }), this._readDeleted()),
        lista: f.list,
        vazio: "Nada apagado.",
        linha: (x) => this._deletedRow(x, f),
      });
    }

    // ------------------------------------------------------------ Tabelas

    /** O que muda por lei ou pelo governo, e vem de fora sozinho (shared/live-tables.js). Sem nada que use uma tabela, não aparece. O _tables e o
     *  _askTables são de cada módulo. */
    _tablesCard() {
      const tables = this._tables();
      if (!tables.length) return nothing;
      const busy = this._dataGoing === "tables";
      return html`<div class="panel" id="tabelas">
        ${this._secHead("sheet", "Tabelas", `Preços e outros valores que mudam de fora. O ${APP.nome} atualiza sozinho.`)}
        <ul class="opts">${tables.map((t) => html`<li><div class="ot"><b>${icon("sheet", "lbl-ic")}${t.nome}</b><span>Conferida em ${dateBR(t.conferida)}. <a class="site" href=${t.fonte} target="_blank" rel="noopener noreferrer">Ver a fonte</a></span></div></li>`)}</ul>
        <div class="btn-row sec-actions"><button class="btn outline sm" ?disabled=${busy} @click=${() => this._refreshTables()}>${icon("rotate-cw")}${busy ? "Buscando…" : "Atualizar agora"}</button></div>
      </div>`;
    }

    async _refreshTables() {
      this._dataGoing = "tables";
      try {
        const { changed, failed } = await this._askTables();
        this._showToast(failed ? "Não consegui buscar agora. Continua valendo a tabela que está aqui." : changed.length ? `Tabela nova: ${changed.join(", ")}` : "As tabelas já estão em dia");
      } catch (err) {
        this._showToast(err.message);
      } finally {
        this._dataGoing = null;
      }
    }

    // ------------------------------------------------------------ a aba

    _pickDataImport() {
      const input = this.renderRoot.querySelector(`#${APP.prefixo}-data-import`);
      if (!input) return;
      input.value = "";
      input.click();
    }

    /** Uma linha do Exportar: o ícone, o que é e o botão; sem os dados, o botão fica apagado. */
    _exportRow([ic, title, text, button]) {
      const [fmt, label] = button;
      return html`<li>
        <div class="ot"><b>${icon(ic, "lbl-ic")}${title}</b><span>${text}</span></div>
        ${!fmt
          ? label
          : this._dataFailedToOpen()
            ? html`<button class="btn outline sm" disabled>${icon("download")}${label}</button>`
            : html`<a class="btn outline sm" href=${this._dataUrl(fmt) || "#"} download @click=${(e) => this._exportData(fmt, e)}>${icon("download")}${label}</a>`}
      </li>`;
    }

    /** Um cartão da aba com um botão ou dois. */
    _dataCard({ id, ic, titulo: title, lead, botoes: buttons, campos: fields }) {
      return html`<div class="panel" id=${id || nothing}>
        ${this._secHead(ic, title, lead)}
        ${buttons ? html`<div class="btn-row sec-actions">${buttons}</div>` : nothing}
        ${fields || nothing}
      </div>`;
    }

    _exportData(fmt, ev) {
      if (this._dataUrl(fmt)) return true;
      ev.preventDefault();
      this._showToast("Na prévia os arquivos não são baixados.");
      return false;
    }

    /** Export, backup, import, versions and start over. For who does not administer Home Assistant, only the Exportar, the Criar
     *  backup and where the data is. */
    _renderDataPanel() {
      const t = this._dataTexts();
      const b = this._backups;
      const can = this._manages();
      const bank = ["database", "Banco de dados (SQLite)", "Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.", ["banco", "Baixar banco de dados"]];
      return html`<div id="dados" class="cfg-together ${can ? "" : "de-todos"}">
        ${this._cardData(true)}
        <div class="panel">
          ${this._secHead("download", "Exportar")}
          <ul class="opts">${[...t.exportar, ...(can ? [bank] : [])].map((l) => this._exportRow(l))}</ul>
        </div>
        <div class="panel">
          ${this._secHead("archive", "Backup na pasta share", `Uma cópia completa do ${APP.nome}, para restaurar quando precisar.`)}
          <div class="btn-row sec-actions ${can ? "two" : ""}">
            <button class="btn primary sm" ?disabled=${this._dataFailedToOpen() || this._dataGoing === "backup" || (b && b.available === false)} @click=${() => this._createBackup()}>${icon("archive")}${this._dataGoing === "backup" ? "Criando…" : "Criar backup"}</button>
            ${can ? html`<button class="btn outline sm" @click=${() => this._openBackups()}>${icon("archive-restore")}Ver backups</button>` : nothing}
          </div>
          ${b && b.available === false ? html`<p class="data-note">${noFolder()}</p>` : nothing}
          ${b && b.sem_espaco && this._app("backup_auto", null) !== false ? html`<p class="data-note">O backup sozinho está parado: falta espaço livre no ${window.appsDoSite.casa().maquina}. Libere espaço.</p>` : nothing}
          <div class="row switch-row">
            <div class="grow"><div class="label">${icon("calendar-clock", "lbl-ic")}Criar backup sozinho</div><div class="hint" style="white-space:normal">${backupEvery(this._app("backup_dias", null) || 7)}</div></div>
            ${this._switch(this._app("backup_auto", null) !== false, "Criar backup sozinho", (e) => this._storesOptions({ backup_auto: e.target.checked ? null : false }))}
          </div>
          ${this._copyNumbers.backup(this._copyValues(), this._app("backup_auto", null) !== false)}
        </div>
        ${this._dataCard({ id: "apagados", ic: "rotate-ccw", titulo: "Apagados", lead: t.apagados, campos: can ? this._copyNumbers.of("deleted", DELETED_NUMBERS, this._copyValues()) : nothing, botoes: html`<button class="btn outline sm" @click=${() => this._openDeleted()}>${icon("rotate-ccw")}Ver apagados</button>` })}
        ${t.mais || nothing}
        ${can
          ? html`${this._dataCard({ id: t.importar.id, ic: "upload", titulo: "Importar", lead: t.importar.lead, botoes: t.importar.botoes })}
              ${this._dataCard({ ic: "archive-restore", titulo: "Versões anteriores", lead: `O ${APP.nome} guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.`, campos: this._copyNumbers.versions(this._copyValues()), botoes: html`<button class="btn outline sm" @click=${() => this._openVersions()}>${icon("archive-restore")}Ver versões</button>` })}`
          : nothing}
        ${this._dataCard({ id: t.onde.id, ic: "database", titulo: "Onde ficam os dados", lead: window.appsDoSite.casa().dados(APP.chave, t.onde.lead),
          campos: can && this._copyNumbers.of("where", { ...HISTORY_NUMBERS, ...(APP.guardaFotos ? PHOTO_NUMBERS : {}), ...(this._aiOn() ? USAGE_NUMBERS : {}) }, this._copyValues()) })}
        ${can
          ? html`${this._dataCard({ id: "zerar", ic: "trash", titulo: "Começar do zero", lead: t.zerar, botoes: html`<button class="btn danger sm" @click=${() => this._confirmErase()}>${icon("trash")}Apagar tudo</button>` })}
              ${t.arquivo ? html`<input id="${APP.prefixo}-data-import" class="sr" type="file" accept=${t.arquivo} tabindex="-1" aria-hidden="true" @change=${(e) => this._onDataImport(e)} />` : nothing}`
          : nothing}
      </div>`;
    }
  };
