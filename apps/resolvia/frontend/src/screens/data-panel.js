// Mais › Configurações › Dados: exports (ZIP, CSV, JSON), backups in share/resolvia, imports
// and automatic versions, like the other apps. Mixed into <resolvia-panel>.
// Only in the app (hass.resolvia.data); the preview fakes it.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { plural, clip, failedMsg, has, F, FAILED_MSG } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { DataPanelBase } from "../shared/data-panel.js";


/** The biggest file Importar takes (the server has the same one, and says the same). */
export const MAX_IMPORT = 500 * 1024 * 1024;
/** Chamados; Chamados e Avisos; Chamados, Avisos e mais 3 listas. */
const mergedList = (names) => (names.length > 3 ? [names.slice(0, 2).join(", "), `mais ${names.length - 2} listas`] : [names.slice(0, -1).join(", "), names.at(-1)]).filter(Boolean).join(" e ");
/** Chamados, Avisos e Casa: a lista não respondeu, ou as listas não responderam. */
const didNotAnswer = (names) => `${names.join(", ").replace(/, ([^,]*)$/, " e $1")}: ${names.length === 1 ? "a lista não respondeu" : "as listas não responderam"}`;
const WHY = {
  "antes-de-importar": "antes de importar",
  "antes-de-restaurar": "antes de restaurar",
  "antes-de-apagar": "antes de começar do zero",
  "ficou-de-fora": "de quando o ResolvIA estava numa versão antiga",
};

export const DataMixin = (Base) =>
  class extends DataPanelBase(Base) {
    get _dataGoing() {
      return this._dataBusy;
    }
    set _dataGoing(o) {
      this._dataBusy = o;
    }
    _dataUrl(fmt) {
      const api = this._data();
      return api && api.url(fmt);
    }

    _backupCreated({ fora: outside = [] }) {
      return outside.length ? `Backup criado sem ${didNotAnswer(outside)}.` : super._backupCreated();
    }

    _tables() {
      return (this._data() || {}).tables || [];
    }
    _askTables() {
      return this._data().refreshTables();
    }

    _dataTexts() {
      return {
        exportar: [
          ["sheet", "Planilha (CSV)", "Abre no Excel e no Google Planilhas, com o que há em cada lista.", ["csv", "Baixar CSV"]],
          ["braces", "Dados completos (JSON)", "Todos os campos, para backup ou para outro sistema.", ["json", "Baixar JSON"]],
          ["archive", "Tudo (ZIP)", "As listas inteiras, até o que já foi concluído, a planilha e as configurações do ResolvIA num arquivo só.", ["zip", "Baixar ZIP"]],
        ],
        apagados: `O que você apaga nas listas fica aqui ${this._keptFor()}.`,
        mais: this._tablesCard(),
        importar: {
          lead: "Um .zip ou .json exportado pelo ResolvIA, sem duplicar.",
          botoes: html`<button class="btn outline sm" @click=${() => this._pickDataImport()}>${icon("upload")}Escolher arquivo</button>`,
        },
        onde: { lead: "Os backups do Home Assistant guardam as listas e as configurações." },
        zerar: "Apaga tudo o que está nas listas ligadas aqui, as repetições, os pontos, os cômodos, os equipamentos, quem faz, os consertos, os passos, os lugares e o histórico dos Gráficos. As configurações ficam. Antes, o ResolvIA guarda uma cópia em Versões anteriores.",
        arquivo: ".zip,.json,application/zip,application/json",
      };
    }
    _renderDataPanel() {
      return this._data() ? super._renderDataPanel() : nothing;
    }

    /** O que uma versão tem, sem o que é zero, e por que ela foi guardada. */
    _whatItHas(v) {
      const t = [v.items && plural(v.items, "pendente", "pendentes"), v.lists && plural(v.lists, "lista personalizada", "listas personalizadas"), v.rules && plural(v.rules, "repetição", "repetições"), WHY[v.reason] || "automática"].filter(Boolean).join(" · ");
      return t.charAt(0).toUpperCase() + t.slice(1);
    }

    // ---------- Apagados (os mesmos nomes do MemorIA)

    async _readDeleted() {
      try {
        const list = (await this._data().apagados()).map((x) => ({ ...x, tinha: { ...x.tinha, room: (x.tinha.rooms || [])[0] || null } }));
        if (this._sheet === "apagados") this._setForm({ list, error: null });
      } catch (err) {
        if (this._sheet === "apagados") this._setForm({ error: this._whyNotCame(err) });
      }
    }

    _deletedRow(x, f) {
      const l = this._list(x.lista);
      const back = !!l && !l.unavailable && has(l.features, F.CREATE);
      return {
        ic: "square-check-big",
        nome: x.item.summary,
        sub: `${back ? l.name : `A lista ${x.nome} não está mais aqui`} · ${this._dateTime(x.em)}`,
        botao: back ? html`<button class="btn outline sm" aria-label="Trazer de volta: ${x.item.summary}" ?disabled=${!!f.busy} @click=${() => this._bringsBack(x)}>${this._icSave(f, x.id, "rotate-ccw")}Trazer de volta</button>` : nothing,
      };
    }

    _data() {
      return (this.hass && this.hass.resolvia && this.hass.resolvia.data) || null;
    }

    /** Os dados da casa trocaram de uma vez (importar, restaurar, começar do zero): a tela lê tudo de novo, também o histórico dos Gráficos. */
    async _dataSwapped() {
      this._hist = null;
      this._histAt = 0;
      await this._loadPrefs();
    }

    /** What came back, in one line. */
    _restoredText(n, what) {
      let t =
        n.added || n.added === 0
          ? `${what}: ${n.added ? plural(n.added, "voltou", "voltaram") + " para as listas" : "nada faltava nas listas"}, ${plural(n.rules, "repetição", "repetições")}`
          : `${what}: ${plural(n.rules, "repetição", "repetições")}`;
      if (n.missing && n.missing.length) t += `. ${n.missing.length === 1 ? "Lista não encontrada" : "Listas não encontradas"}: ${n.missing.join(", ")}`;
      if (n.unsupported) t += `. ${plural(n.unsupported, "ficou", "ficaram")} de fora (a lista não deixa adicionar)`;
      if (n.failed) t += `. ${plural(n.failed, "falhou", "falharam")}`;
      if (n.faltou && n.faltou.length) t += `. Sem ${didNotAnswer(n.faltou.map((l) => l.nome))}. Tente de novo mais tarde`;
      if (n.fora && n.fora.length) t += `. O backup foi criado sem ${didNotAnswer(n.fora)} no dia`;
      return t;
    }

    _onDataImport(ev) {
      const file = ev.target.files && ev.target.files[0];
      ev.target.value = "";
      if (!file) return;
      if (file.size > MAX_IMPORT) return this._showToast(`O arquivo passa de 500 MB, o máximo para importar. Copie o .zip para a pasta share/resolvia do ${window.appsDoSite.casa().maquina} e use Ver backups.`);
      this._openSheet("confirm", {
        title: "Importar arquivo?",
        text: `Os nomes, as cores e os ícones das listas e as repetições passam a ser os de “${clip(file.name, 40)}”. O que estava pendente e não está mais nas listas volta, sem duplicar. Antes, o ResolvIA guarda uma cópia de hoje em Versões anteriores.`,
        label: "Importar",
        run: async () => {
          this._closeSheet();
          this._showToast("Importando…");
          try {
            const n = await this._data().import(file);
            await this._dataSwapped();
            this._haptic("success");
            this._showToast(this._restoredText(n, "Importado"));
          } catch (err) {
            this._showToast(failedMsg("Não consegui importar.", err));
          }
        },
      });
    }

    _confirmRestoreBackup(b) {
      this._openSheet("confirm", {
        title: "Restaurar este backup?",
        text: `As configurações do ResolvIA voltam a ser as do backup de ${this._dateTime(b.date)}. O que estava pendente e não está mais nas listas volta, sem duplicar. Antes, o ResolvIA guarda uma cópia de hoje.`,
        label: "Restaurar",
        run: async () => {
          this._closeSheet();
          this._showToast("Restaurando…");
          try {
            const n = await this._data().restoreBackup(b.name);
            await this._dataSwapped();
            this._haptic("success");
            this._showToast(this._restoredText(n, "Backup restaurado"));
          } catch (err) {
            this._showToast(failedMsg("Não consegui restaurar.", err));
          }
        },
      });
    }

    /**
     * As listas ligadas cujos itens o Começar do zero deixa como estão (a mesma conta do servidor): as que não deixam apagar ou não aceitam itens
     * novos, para onde o Restaurar não teria como devolver.
     */
    _stayOnReset() {
      return (this._L || []).filter((l) => !l.hidden && !l.unavailable && l.items && l.items.length && !has(l.features, F.CREATE | F.DELETE)).map((l) => l.name);
    }

    /** Começar do zero: asks first; then what the app keeps of the tasks goes (the lists and the settings stay). */
    _confirmErase() {
      const theyStay = this._stayOnReset();
      const stays = theyStay.length ? ` O que está em ${mergedList(theyStay)} fica: ${theyStay.length > 1 ? "essas listas não deixam" : "essa lista não deixa"} o ResolvIA apagar e devolver.` : "";
      this._openSheet("confirm", {
        title: "Começar do zero?",
        text: `Apaga tudo o que está nas listas ligadas aqui e o que o ResolvIA guarda: repetições, pontos, cômodos, equipamentos, quem faz, consertos, passos, lugares e o histórico dos Gráficos.${stays} As configurações continuam. Antes, o ResolvIA guarda uma cópia em Versões anteriores, e restaurar traz de volta o que estava pendente.`,
        label: "Apagar tudo",
        run: async () => {
          this._closeSheet();
          try {
            await this._data().erase();
            await this._dataSwapped();
            this._haptic("warning");
            this._showToast("Pronto: começando do zero. A cópia está em Versões anteriores.");
          } catch (err) {
            this._showToast(failedMsg("Não consegui apagar.", err)); // sem a cópia, o servidor não apaga nada e diz por quê (no_copy)
          }
        },
      });
    }

    _confirmRestoreVersion(v) {
      this._openSheet("confirm", {
        title: "Restaurar esta versão?",
        text: v.items != null
          ? `As configurações do ResolvIA e as repetições voltam a ser as de ${this._dateTime(v.when)}. O que estava pendente e não está mais nas listas volta, sem duplicar. Antes, o ResolvIA guarda uma cópia de hoje.`
          : `As configurações do ResolvIA e as repetições voltam a ser as de ${this._dateTime(v.when)}. O que está nas listas não muda. Antes, o ResolvIA guarda uma cópia de hoje.`,
        label: "Restaurar",
        run: async () => {
          this._closeSheet();
          try {
            const n = await this._data().restoreVersion(v.name);
            await this._dataSwapped();
            this._haptic("success");
            this._showToast(v.items != null ? this._restoredText(n, "Versão restaurada") : "Versão restaurada");
          } catch (err) {
            this._showToast(failedMsg("Não consegui restaurar.", err));
          }
        },
      });
    }

    /** Volta para a lista dele com tudo o que tinha, como no Desfazer; o servidor o tira dos Apagados quando ele entra. */
    async _bringsBack(x) {
      if (this._form.busy) return;
      const s = this._saveStarts(x.id);
      x.l = this._list(x.lista);
      const wasDone = await this._givesBack(x);
      const missing = this._saveEnd(s);
      if (this._saveHere(s)) this._setForm({ busy: "" });
      if (wasDone) this._haptic("success");
      this._showToast(!wasDone ? (missing && missing.porque) || FAILED_MSG : missing ? `“${clip(x.item.summary, 28)}” voltou, mas faltou salvar ${missing.oque}.` : `De volta em ${clip(x.l.name, 28)}`);
      if (this._sheet === "apagados") await this._readDeleted();
    }
  };
