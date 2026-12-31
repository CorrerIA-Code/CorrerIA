// Mais › Configurações › Dados: exportar, importar, os backups, os apagados, as versões e o Começar do zero. Mixed into <memoria-app>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { again } from "../shared/search.js";
import { plural, clip, firstLine } from "../helpers/util.js";
import { linksToText } from "../../../rootfs/app/helpers/links.js";
import { icon } from "../helpers/icon.js";
import { readTexts, textOf } from "../../../rootfs/app/services/text-files.js";
import { didNotCome } from "../shared/search.js";
import { DataPanelBase } from "../shared/data-panel.js";

const VERSIONS_SHOWN = 10; // versões de uma folha, a cada Mostrar mais
export const DataScreen = (Base) => class extends DataPanelBase(Base) {
  /**
   * Por que a lista de uma janela não veio. O motivo que o servidor deu (quem pode, a folha que saiu) fica; sem rede ou sem resposta, a frase da
   * família.
   */
  _whyNotCame(err) {
    return ["unauthorized", "unavailable", "gone"].includes(err.code) ? err.message : didNotCome(err, "MemorIA");
  }

  _dataUrl(fmt) {
    return this.api.exportUrl(fmt);
  }

  _dataTexts() {
    return {
      exportar: [
        ["sheet", "Planilha (CSV)", "Abre no Excel e no Google Planilhas, com uma folha por linha.", ["csv", "Baixar CSV"]],
        ["braces", "Dados completos (JSON)", "Todos os campos, para backup ou para outro sistema.", ["json", "Baixar JSON"]],
        ["archive", "Tudo (ZIP)", "Um arquivo de texto por bloco, a planilha e os dados completos.", ["zip", "Baixar ZIP"]],
      ],
      apagados: `As folhas e os blocos apagados ficam aqui ${this._keptFor()}.`,
      importar: {
        lead: "Um .zip ou .json do MemorIA troca tudo o que existe hoje, e o MemorIA guarda uma cópia antes. Cada .txt ou .md vira um bloco novo.",
        botoes: html`<button class="btn outline sm" @click=${() => this._pickImport()}>${icon("upload")}Escolher arquivos</button>`,
      },
      onde: { id: "onde", lead: "Os backups do Home Assistant guardam os blocos, as folhas, as configurações e as versões anteriores." },
      zerar: "Apaga os blocos e as folhas. As categorias, os horários e as configurações ficam. Antes, o MemorIA guarda uma cópia em Versões anteriores.",
    };
  }

  _whatItHas(v) {
    const why = { "antes-de-importar": "antes de importar", "antes-de-restaurar": "antes de restaurar", "antes-de-apagar": "antes de apagar tudo", "ficou-de-fora": "de quando o MemorIA estava numa versão antiga" };
    return `${plural(v.blocks, "bloco", "blocos")} · ${plural(v.pages, "folha", "folhas")} · ${why[v.reason] || "automática"}`;
  }

  _deletedRow(x) {
    const block = x.tipo === "bloco";
    return {
      ic: block ? "notebook" : "file-text",
      nome: x.nome,
      sub: `${block ? `Bloco com ${plural(x.folhas, "folha", "folhas")}` : x.bloco} · ${this._dateTime(x.em)}`,
      botao: html`<button class="btn outline sm" aria-label="Trazer de volta: ${x.nome}" @click=${() => this._bringsBack(x)}>${icon("rotate-ccw")}Trazer de volta</button>`,
    };
  }

  _pickImport() {
    const input = this.renderRoot.querySelector("#mm-import");
    if (!input) return;
    input.value = "";
    input.click();
  }

  _onImportFile(ev) {
    const files = [...(ev.target.files || [])];
    ev.target.value = "";
    const file = files[0];
    if (!file) return;
    // Os .txt e os .md entram como blocos novos, conferidos antes
    const texts = files.filter((f) => /\.(txt|md|markdown)$/i.test(f.name) || /^text\/(plain|markdown)$/.test(f.type || ""));
    if (texts.length === files.length) return this._checksTexts(files);
    if (files.length > 1) return this._showToast("Escolha um backup sozinho ou só arquivos de texto.");
    this._openConfirm({
      title: "Importar arquivo?",
      text: `Os blocos e folhas de agora são trocados pelos de “${clip(file.name, 40)}”. Antes, o MemorIA guarda uma cópia do que existe hoje em Versões anteriores.`,
      label: "Importar",
      run: async () => {
        this._closeSheet();
        try {
          const n = await this.api.importFile(file);
          this._haptic("success");
          this._showToast(`Importado: ${plural(n.blocks, "bloco", "blocos")} e ${plural(n.pages, "folha", "folhas")}`);
        } catch (err) {
          // a recusa de quem não administra o Home Assistant é uma frase inteira
          this._showToast(["unauthorized", "unavailable"].includes(err.code) ? err.message : `Não consegui importar. ${err.message}`);
        }
      },
    });
  }

  /** Importar arquivos de texto: a janela mostra os blocos que vão entrar, antes. */
  async _checksTexts(files) {
    const texts = [];
    for (const f of files) {
      const text = textOf(await f.arrayBuffer());
      if (text == null) return this._showToast(`“${clip(f.name, 40)}” não é um arquivo de texto.`);
      texts.push({ nome: f.name, texto: text });
    }
    const blocks = readTexts(texts, this._data);
    if (!blocks.length) return this._showToast("Nenhum texto nesses arquivos.");
    this._openSheet("textos", { textos: texts, blocos: blocks });
  }

  _renderTexts() {
    const f = this._form;
    const names = (b) => b.folhas.map((x) => firstLine(linksToText(x.texto)) || "Folha em branco").join(", ");
    return html`
      ${this._sheetHead("Trazer anotações", null, "upload")}
      <p class="sheet-note top">Cada arquivo vira um bloco novo, e cada título com ##, uma folha.</p>
      <div class="data-list">
        ${f.blocos.map(
          (b) => html`<div class="data-item"><div><b>${icon("notebook", "lbl-ic")}${b.nome}</b><span title=${names(b)}>${plural(b.folhas.length, "folha", "folhas")}${b.arquivado ? " · arquivado" : ""} · ${names(b)}</span></div></div>`,
        )}
      </div>
      <div class="sheet-actions">
        <button class="btn outline" @click=${() => this._sheetBack()}>${icon("x")}Cancelar</button>
        <button class="btn primary" ?disabled=${f.busy} @click=${() => this._bringsTexts()}>${icon("check")}${f.busy ? "Trazendo…" : `Trazer ${plural(f.blocos.length, "bloco", "blocos")}`}</button>
      </div>
    `;
  }

  async _bringsTexts() {
    const f = this._form;
    if (f.busy) return;
    this._setForm({ busy: true });
    try {
      const n = await this.api.importTexts(f.textos);
      if (this._sheet === "textos") this._closeSheet(); // a resposta que demora não fecha a janela que abriu depois
      this._haptic("success");
      this._showToast(`${plural(n.blocks, "bloco novo", "blocos novos")}, com ${plural(n.pages, "folha", "folhas")}`, { label: "Ver", run: () => this._go("/blocos") });
    } catch (err) {
      if (this._sheet === "textos") this._setForm({ busy: false });
      this._showToast(["unauthorized", "unavailable"].includes(err.code) ? err.message : `Não consegui trazer. ${err.message}`);
    }
  }

  async _bringsBack(x) {
    try {
      const back = await this.api.voltaApagado(x.id);
      this._onEvent({ kind: "block_restored", ...back });
      this._haptic("success");
      this._showToast(x.tipo === "bloco" ? "Bloco de volta aos blocos" : `Folha de volta ao bloco ${clip(back.block.name, 22)}`, {
        label: "Ver",
        run: () => this._openPage(back.block.id, x.tipo === "folha" ? x.id : null),
      });
    } catch (err) {
      this._showToast(err.message);
    }
    await this._readDeleted();
  }

  // ---------- O ⋯ da folha › Versões desta folha

  async _openSheetVersions(id) {
    this._openSubSheet("folhaversoes", { page: id, list: null, error: null });
    await this._readSheetVersions(id);
  }

  async _readSheetVersions(id) {
    const opened = () => this._sheet === "folhaversoes" && this._form.page === id;
    try {
      await this._flushSave(id);
      const list = await this.api.versoesDaFolha(id);
      if (opened()) this._setForm({ list });
    } catch (err) {
      if (opened()) this._setForm({ error: this._whyNotCame(err) });
    }
  }

  async _rollbackVersion(id, v) {
    const before = (this._page(id) || {}).text;
    try {
      const p = await this.api.voltarFolha(id, v.em);
      if (this._sheet === "folhaversoes" && this._form.page === id) this._closeSheet();
      this._confirms(p);
      this._putSheet(p);
      this._haptic("success");
      this._showToast(`Folha como estava em ${this._dateTime(v.em)}`, { label: "Desfazer", run: () => this._restoreText(id, before, p.text, "Folha como estava antes") });
    } catch (err) {
      this._showToast(err.message);
    }
  }

  _renderSheetVersions() {
    const f = this._form;
    return html`
      ${this._sheetHead("Versões desta folha", null, "archive-restore")}
      ${f.error
        ? again(f.error, () => (this._setForm({ list: null, error: null }), this._readSheetVersions(f.page)))
        : f.list == null
          ? html`<div class="imp-loading"><span class="spin">${icon("loader-circle")}</span><span>Carregando…</span></div>`
          : !f.list.length
            ? html`<p class="sheet-note top">Nenhuma versão desta folha. A primeira aparece quando ela mudar depois de uma hora parada.</p>`
            : html`${f.list.slice(0, f.shown || VERSIONS_SHOWN).map(
                (v) => html`<div class="version">
                  <div class="data-item"><div><b>${this._dateTime(v.em)}</b></div>
                    <button class="btn outline sm" aria-label="Voltar a ${this._dateTime(v.em)}" @click=${() => this._rollbackVersion(f.page, v)}>${icon("archive-restore")}Voltar a esta</button></div>
                  <div class="version-txt" tabindex="0" role="group" aria-label="Texto de ${this._dateTime(v.em)}">${linksToText(v.text)}</div>
                </div>`,
              )}${f.list.length > (f.shown || VERSIONS_SHOWN) ? html`<button type="button" class="btn outline" @click=${() => this._setForm({ shown: (f.shown || VERSIONS_SHOWN) + VERSIONS_SHOWN })}>${icon("chevron-down")}Mostrar mais</button>` : nothing}`}
    `;
  }

  _confirmRestoreBackup(b) {
    this._openConfirm({
      title: "Restaurar este backup?",
      text: `Os blocos e folhas de agora são trocados pelos do backup de ${this._dateTime(b.date)}. Antes, o MemorIA guarda uma cópia do que existe hoje.`,
      label: "Restaurar",
      run: async () => {
        this._closeSheet();
        try {
          const n = await this.api.restoreBackup(b.name);
          this._showToast(`Backup restaurado: ${plural(n.pages, "folha", "folhas")}`);
        } catch (err) {
          this._showToast(err.message);
        }
      },
    });
  }

  _confirmRestoreVersion(v) {
    this._openConfirm({
      title: "Restaurar esta versão?",
      text: `Os blocos e folhas de agora são trocados pelos de ${this._dateTime(v.when)}. Antes, o MemorIA guarda uma cópia do que existe hoje.`,
      label: "Restaurar",
      run: async () => {
        this._closeSheet();
        try {
          await this.api.restoreVersion(v.name);
          this._showToast("Versão restaurada");
        } catch (err) {
          this._showToast(err.message);
        }
      },
    });
  }

  _confirmErase() {
    const d = this._data;
    this._openConfirm({
      title: "Apagar tudo?",
      text: `Saem ${plural(d.blocks.length, "bloco", "blocos")} e ${plural(d.pages.length, "folha", "folhas")}. Uma cópia fica guardada em Versões anteriores.`,
      label: "Apagar tudo",
      danger: true,
      run: async () => {
        this._closeSheet();
        try {
          await this.api.eraseAll();
          this._showToast("Tudo apagado. Uma cópia ficou em Versões anteriores.");
        } catch (err) {
          this._showToast(err.message);
        }
      },
    });
  }
};
