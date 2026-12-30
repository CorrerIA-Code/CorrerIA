// Configurações › Dados: exportar, backup, apagados, importar, versões anteriores e começar do zero, e as janelas com a lista de
// cada um. O que cada app diz e o que a mais ele tem vem do _dadosTextos dele; restaurar, importar e apagar tudo são de cada um.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { APP } from "../core/app.js";
import { icon } from "../core/keys.js";
import { ServerCalls } from "../core/server-calls.js";
import { deNovo, naoVeio } from "./search.js";

export const size = (n) => (n > 1048576 ? `${(n / 1048576).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);
const dateBR = (ymd) => String(ymd).split("-").reverse().join("/");
const semPasta = () => window.appsDoSite.casa().semPasta(APP.nome);

export const DataPanelBase = (Base) =>
  class extends ServerCalls(Base) {
    /** O que está andando na aba («backup»…). */
    get _dadosIndo() {
      return this._busy;
    }
    set _dadosIndo(o) {
      this._busy = o;
    }

    /** Por que a lista de uma janela não veio. */
    _porqueNaoVeio(err) {
      return naoVeio(err, APP.nome);
    }

    // ------------------------------------------------------------ as janelas com uma lista

    /** erro, com o Tentar de novo; null: ainda vindo; vazia: a frase; senão uma linha para cada um ({ic, nome, sub, dica, botao}). */
    _janelaLista({ titulo, ic, erro, deNovoFn, lista, vazio, linha, cls = "" }) {
      return html`
        ${this._sheetHead(titulo, null, ic)}
        ${erro
          ? deNovo(erro, deNovoFn)
          : lista == null
            ? html`<div class="imp-loading"><span class="spin">${icon("loader-circle")}</span><span>Carregando…</span></div>`
            : !lista.length
              ? typeof vazio === "string" ? html`<p class="sheet-note top">${vazio}</p>` : vazio
              : html`<div class="data-list ${cls}">
                  ${lista.map((x) => {
                    const l = linha(x);
                    return html`<div class="data-item">
                      <div><b>${l.ic ? icon(l.ic, "lbl-ic") : nothing}${l.nome}</b><span title=${l.dica || nothing}>${l.sub}</span></div>
                      ${l.botao}
                    </div>`;
                  })}
                </div>`}
      `;
    }

    _botaoRestaurar(fn) {
      return html`<button class="btn outline sm" @click=${fn}>${icon("archive-restore")}Restaurar</button>`;
    }

    // ---------- Backups

    async _loadBackups() {
      if (!this._sabe("backups")) return;
      try {
        this._backups = await this._pede("backups");
      } catch (err) {
        this._backups = { erro: this._porqueNaoVeio(err), backups: [] }; // dizia que a pasta não deixa gravar
      }
      this.requestUpdate();
    }

    _backupsDeNovo() {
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

    _backupCriado() {
      return "Backup criado";
    }

    async _createBackup() {
      this._dadosIndo = "backup";
      this.requestUpdate();
      try {
        this._showToast(this._backupCriado(await this._pede("createBackup")));
        this._haptic("success");
        await this._loadBackups();
      } catch (err) {
        this._showToast(this._naoDeu("Não consegui criar o backup.", err));
      }
      this._dadosIndo = null;
      this.requestUpdate();
    }

    _semBackups() {
      return "Nenhum backup. Toque em Criar backup.";
    }

    _renderBackups() {
      const b = this._backups;
      return this._janelaLista({
        titulo: "Backups",
        ic: "archive",
        erro: b && b.erro,
        deNovoFn: () => this._backupsDeNovo(),
        lista: b && (b.available === false ? [] : (b.backups || []).slice(0, 10)),
        vazio: b && b.available === false ? html`<div class="imp-error">${icon("circle-alert")}<span>${semPasta()}</span></div>` : this._semBackups(),
        linha: (x) => ({ nome: this._dateTime(x.date), dica: x.name, sub: `${size(x.size)} · ${x.name}`, botao: this._botaoRestaurar(() => this._confirmRestoreBackup(x)) }),
      });
    }

    // ---------- Versões anteriores

    async _openVersions() {
      this._openSheet("versions", { list: null, error: null });
      await this._lerVersoes();
    }

    async _lerVersoes() {
      try {
        const list = await this._pede("versions");
        if (this._sheet === "versions") this._setForm({ list });
      } catch (err) {
        if (this._sheet === "versions") this._setForm({ error: this._porqueNaoVeio(err) });
      }
    }

    _renderVersions() {
      const f = this._form;
      return this._janelaLista({
        titulo: "Versões anteriores",
        ic: "archive-restore",
        erro: f.error,
        deNovoFn: () => (this._setForm({ list: null, error: null }), this._lerVersoes()),
        lista: f.list,
        vazio: "Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.",
        linha: (v) => ({ nome: this._dateTime(v.when), sub: this._oQueTem(v), botao: this._botaoRestaurar(() => this._confirmRestoreVersion(v)) }),
      });
    }

    // ---------- Apagados

    async _openApagados() {
      this._openSheet("apagados", { list: null, error: null });
      await this._lerApagados();
    }

    async _lerApagados() {
      try {
        const list = await this._pede("apagados");
        if (this._sheet === "apagados") this._setForm({ list, error: null });
      } catch (err) {
        if (this._sheet === "apagados") this._setForm({ error: this._porqueNaoVeio(err) });
      }
    }

    _renderApagados() {
      const f = this._form;
      return this._janelaLista({
        titulo: "Apagados",
        ic: "rotate-ccw",
        cls: "apagados",
        erro: f.error,
        deNovoFn: () => (this._setForm({ list: null, error: null }), this._lerApagados()),
        lista: f.list,
        vazio: "Nada apagado nos últimos 30 dias.",
        linha: (x) => this._linhaApagado(x, f),
      });
    }

    // ------------------------------------------------------------ Tabelas

    /** O que muda por lei ou pelo governo, e vem de fora sozinho (shared/live-tables.js). Sem nada que use uma tabela, não aparece. O _tables e o
     *  _askTables são de cada módulo. */
    _tablesCard() {
      const tables = this._tables();
      if (!tables.length) return nothing;
      const busy = this._dadosIndo === "tables";
      return html`<div class="panel" id="tabelas">
        ${this._secHead("sheet", "Tabelas", `O que muda por decisão do governo. O ${APP.nome} busca a versão nova todo dia.`)}
        <ul class="opts">${tables.map((t) => html`<li><div class="ot"><b>${icon("sheet", "lbl-ic")}${t.nome}</b><span>Conferida em ${dateBR(t.conferida)}. <a class="site" href=${t.fonte} target="_blank" rel="noopener noreferrer">Ver a fonte</a></span></div></li>`)}</ul>
        <div class="btn-row sec-actions"><button class="btn outline sm" ?disabled=${busy} @click=${() => this._refreshTables()}>${icon("rotate-cw")}${busy ? "Buscando…" : "Atualizar agora"}</button></div>
      </div>`;
    }

    async _refreshTables() {
      this._dadosIndo = "tables";
      try {
        const { changed, failed } = await this._askTables();
        this._showToast(failed ? "Não consegui buscar agora. Continua valendo a tabela que está aqui." : changed.length ? `Tabela nova: ${changed.join(", ")}` : "As tabelas já estão em dia");
      } catch (err) {
        this._showToast(err.message);
      } finally {
        this._dadosIndo = null;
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
    _linhaExportar([ic, title, text, botao]) {
      const [fmt, label] = botao;
      return html`<li>
        <div class="ot"><b>${icon(ic, "lbl-ic")}${title}</b><span>${text}</span></div>
        ${!fmt
          ? label
          : this._dadosNaoAbriu()
            ? html`<button class="btn outline sm" disabled>${icon("download")}${label}</button>`
            : html`<a class="btn outline sm" href=${this._dadosUrl(fmt) || "#"} download @click=${(e) => this._exportData(fmt, e)}>${icon("download")}${label}</a>`}
      </li>`;
    }

    /** Um cartão da aba com um botão ou dois. */
    _cartaoDados({ id, ic, titulo, lead, botoes }) {
      return html`<div class="panel" id=${id || nothing}>
        ${this._secHead(ic, titulo, lead)}
        ${botoes ? html`<div class="btn-row sec-actions">${botoes}</div>` : nothing}
      </div>`;
    }

    _exportData(fmt, ev) {
      if (this._dadosUrl(fmt)) return true;
      ev.preventDefault();
      this._showToast("Na prévia os arquivos não são baixados.");
      return false;
    }

    /** Export, backup, import, versions and start over. For who does not administer Home Assistant, only the Exportar, the Criar
     *  backup and where the data is. */
    _renderDataPanel() {
      const t = this._dadosTextos();
      const b = this._backups;
      const pode = this._administra();
      const banco = ["database", "Banco de dados (SQLite)", "Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.", ["banco", "Baixar banco"]];
      return html`<div id="dados" class="cfg-junto ${pode ? "" : "de-todos"}">
        ${this._dadosCard(true)}
        <div class="panel">
          ${this._secHead("download", "Exportar")}
          <ul class="opts">${[...t.exportar, ...(pode ? [banco] : [])].map((l) => this._linhaExportar(l))}</ul>
        </div>
        <div class="panel">
          ${this._secHead("archive", "Backup na pasta share", `Uma cópia completa do ${APP.nome}, para restaurar quando precisar.`)}
          <div class="btn-row sec-actions ${pode ? "two" : ""}">
            <button class="btn primary sm" ?disabled=${this._dadosNaoAbriu() || this._dadosIndo === "backup" || (b && b.available === false)} @click=${() => this._createBackup()}>${icon("archive")}${this._dadosIndo === "backup" ? "Criando…" : "Criar backup"}</button>
            ${pode ? html`<button class="btn outline sm" @click=${() => this._openBackups()}>${icon("archive-restore")}Ver backups</button>` : nothing}
          </div>
          ${b && b.available === false ? html`<p class="data-note">${semPasta()}</p>` : nothing}
          ${b && b.sem_espaco && this._app("backup_auto", null) !== false ? html`<p class="data-note">O backup sozinho está parado: há menos de 2 GB livres no ${window.appsDoSite.casa().maquina}. Libere espaço.</p>` : nothing}
          <div class="row switch-row">
            <div class="grow"><div class="label">${icon("calendar-clock", "lbl-ic")}Criar backup sozinho</div><div class="hint" style="white-space:normal">Um por semana. Ficam os 10 últimos.</div></div>
            ${this._switch(this._app("backup_auto", null) !== false, "Criar backup sozinho", (e) => this._guardaOpcoes({ backup_auto: e.target.checked ? null : false }))}
          </div>
        </div>
        ${this._cartaoDados({ id: "apagados", ic: "rotate-ccw", titulo: "Apagados", lead: t.apagados, botoes: html`<button class="btn outline sm" @click=${() => this._openApagados()}>${icon("rotate-ccw")}Ver apagados</button>` })}
        ${t.mais || nothing}
        ${pode
          ? html`${this._cartaoDados({ id: t.importar.id, ic: "upload", titulo: "Importar", lead: t.importar.lead, botoes: t.importar.botoes })}
              ${this._cartaoDados({ ic: "archive-restore", titulo: "Versões anteriores", lead: `O ${APP.nome} guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.`, botoes: html`<button class="btn outline sm" @click=${() => this._openVersions()}>${icon("archive-restore")}Ver versões</button>` })}`
          : nothing}
        ${this._cartaoDados({ id: t.onde.id, ic: "database", titulo: "Onde ficam os dados", lead: window.appsDoSite.casa().dados(APP.chave, t.onde.lead) })}
        ${pode
          ? html`${this._cartaoDados({ id: "zerar", ic: "trash", titulo: "Começar do zero", lead: t.zerar, botoes: html`<button class="btn danger sm" @click=${() => this._confirmErase()}>${icon("trash")}Apagar tudo</button>` })}
              ${t.arquivo ? html`<input id="${APP.prefixo}-data-import" class="sr" type="file" accept=${t.arquivo} tabindex="-1" aria-hidden="true" @change=${(e) => this._onDataImport(e)} />` : nothing}`
          : nothing}
      </div>`;
    }
  };
