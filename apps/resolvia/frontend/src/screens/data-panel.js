// Mais › Configurações › Dados: exports (ZIP, CSV, JSON), backups in share/resolvia, imports
// and automatic versions, like the other apps. Mixed into <resolvia-panel>.
// Only in the app (hass.resolvia.data); the preview fakes it.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { plural, clip, naoDeu, has, F, NAO_DEU } from "../helpers/util.js";
import { DataPanelBase } from "../shared/data-panel.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS["list-checks"])}</svg>`;

/** The biggest file Importar takes (the server has the same one, and says the same). */
export const MAX_IMPORT = 500 * 1024 * 1024;
/** Chamados; Chamados e Avisos; Chamados, Avisos e mais 3 listas. */
const juntas = (nomes) => (nomes.length > 3 ? [nomes.slice(0, 2).join(", "), `mais ${nomes.length - 2} listas`] : [nomes.slice(0, -1).join(", "), nomes.at(-1)]).filter(Boolean).join(" e ");
const WHY = {
  "antes-de-importar": "antes de importar",
  "antes-de-restaurar": "antes de restaurar",
  "antes-de-apagar": "antes de começar do zero",
  "ficou-de-fora": "de quando o ResolvIA estava numa versão antiga",
};

export const DataMixin = (Base) =>
  class extends DataPanelBase(Base) {
    get _dadosIndo() {
      return this._dataBusy;
    }
    set _dadosIndo(o) {
      this._dataBusy = o;
    }
    _dadosUrl(fmt) {
      const api = this._data();
      return api && api.url(fmt);
    }

    _tables() {
      return (this._data() || {}).tables || [];
    }
    _askTables() {
      return this._data().refreshTables();
    }

    _dadosTextos() {
      return {
        exportar: [
          ["sheet", "Planilha (CSV)", "Abre no Excel e no Google Planilhas, com um item por linha.", ["csv", "Baixar CSV"]],
          ["braces", "Dados completos (JSON)", "Todos os campos, para backup ou para outro sistema.", ["json", "Baixar JSON"]],
          ["archive", "Tudo (ZIP)", "As listas com todos os itens, até os concluídos, a planilha e os ajustes do ResolvIA num arquivo só.", ["zip", "Baixar ZIP"]],
        ],
        apagados: "Os itens apagados ficam aqui por 30 dias.",
        mais: this._tablesCard(),
        importar: {
          lead: "Um .zip ou .json exportado pelo ResolvIA, sem duplicar.",
          botoes: html`<button class="btn outline sm" @click=${() => this._pickDataImport()}>${icon("upload")}Escolher arquivo</button>`,
        },
        onde: { lead: "Os backups do Home Assistant guardam os itens e os ajustes." },
        zerar: "Apaga os itens das listas ligadas aqui, as repetições, os pontos, os cômodos, os equipamentos, quem faz, os consertos, os passos, os lugares e o histórico dos Gráficos. As configurações ficam. Antes, o ResolvIA guarda uma cópia em Versões anteriores.",
        arquivo: ".zip,.json,application/zip,application/json",
      };
    }
    _renderDataPanel() {
      return this._data() ? super._renderDataPanel() : nothing;
    }

    /** O que uma versão tem, sem o que é zero, e por que ela foi guardada. */
    _oQueTem(v) {
      const t = [v.items && plural(v.items, "item", "itens"), v.lists && plural(v.lists, "lista personalizada", "listas personalizadas"), v.rules && plural(v.rules, "repetição", "repetições"), WHY[v.reason] || "automática"].filter(Boolean).join(" · ");
      return t.charAt(0).toUpperCase() + t.slice(1);
    }

    // ---------- Apagados (os mesmos nomes do MemorIA)

    async _lerApagados() {
      try {
        const list = (await this._data().apagados()).map((x) => ({ ...x, tinha: { ...x.tinha, room: (x.tinha.rooms || [])[0] || null } }));
        if (this._sheet === "apagados") this._setForm({ list, error: null });
      } catch (err) {
        if (this._sheet === "apagados") this._setForm({ error: this._porqueNaoVeio(err) });
      }
    }

    _linhaApagado(x, f) {
      const l = this._list(x.lista);
      const volta = !!l && !l.unavailable && has(l.features, F.CREATE);
      return {
        ic: "square-check-big",
        nome: x.item.summary,
        sub: `${volta ? l.name : `A lista ${x.nome} não está mais aqui`} · ${this._dateTime(x.em)}`,
        botao: volta ? html`<button class="btn outline sm" aria-label="Trazer de volta: ${x.item.summary}" ?disabled=${!!f.busy} @click=${() => this._trazDeVolta(x)}>${this._icSalva(f, x.id, "rotate-ccw")}Trazer de volta</button>` : nothing,
      };
    }

    _data() {
      return (this.hass && this.hass.resolvia && this.hass.resolvia.data) || null;
    }

    /** Os dados da casa trocaram de uma vez (importar, restaurar, começar do zero): a tela lê tudo de novo, também o histórico dos Gráficos. */
    async _dadosTrocados() {
      this._hist = null;
      this._histAt = 0;
      await this._loadPrefs();
    }

    /** What came back, in one line. */
    _restoredText(n, what) {
      let t =
        n.added || n.added === 0
          ? `${what}: ${n.added ? plural(n.added, "item voltou", "itens voltaram") + " para as listas" : "nenhum item faltava nas listas"}, ${plural(n.rules, "repetição", "repetições")}`
          : `${what}: ${plural(n.rules, "repetição", "repetições")}`;
      if (n.missing && n.missing.length) t += `. ${n.missing.length === 1 ? "Lista não encontrada" : "Listas não encontradas"}: ${n.missing.join(", ")}`;
      if (n.unsupported) t += `. ${plural(n.unsupported, "item ficou", "itens ficaram")} de fora (a lista não aceita itens novos)`;
      if (n.failed) t += `. ${plural(n.failed, "item falhou", "itens falharam")}`;
      return t;
    }

    _onDataImport(ev) {
      const file = ev.target.files && ev.target.files[0];
      ev.target.value = "";
      if (!file) return;
      if (file.size > MAX_IMPORT) return this._showToast(`O arquivo passa de 500 MB, o máximo para importar. Copie o .zip para a pasta share/resolvia do ${window.appsDoSite.casa().maquina} e use Ver backups.`);
      this._openSheet("confirm", {
        title: "Importar arquivo?",
        text: `Os nomes, as cores e os ícones das listas e as repetições passam a ser os de “${clip(file.name, 40)}”. Os itens pendentes que faltarem voltam, sem duplicar. Antes, o ResolvIA guarda uma cópia de hoje em Versões anteriores.`,
        label: "Importar",
        run: async () => {
          this._closeSheet();
          this._showToast("Importando…");
          try {
            const n = await this._data().import(file);
            await this._dadosTrocados();
            this._haptic("success");
            this._showToast(this._restoredText(n, "Importado"));
          } catch (err) {
            this._showToast(naoDeu("Não consegui importar.", err));
          }
        },
      });
    }

    _confirmRestoreBackup(b) {
      this._openSheet("confirm", {
        title: "Restaurar este backup?",
        text: `Os ajustes do ResolvIA voltam a ser os do backup de ${this._dateTime(b.date)}. Os itens pendentes que faltarem voltam, sem duplicar. Antes, o ResolvIA guarda uma cópia de hoje.`,
        label: "Restaurar",
        run: async () => {
          this._closeSheet();
          this._showToast("Restaurando…");
          try {
            const n = await this._data().restoreBackup(b.name);
            await this._dadosTrocados();
            this._haptic("success");
            this._showToast(this._restoredText(n, "Backup restaurado"));
          } catch (err) {
            this._showToast(naoDeu("Não consegui restaurar.", err));
          }
        },
      });
    }

    /**
     * As listas ligadas cujos itens o Começar do zero deixa como estão (a mesma conta do servidor): as que não deixam apagar ou não aceitam itens
     * novos, para onde o Restaurar não teria como devolver.
     */
    _ficamNoZerar() {
      return (this._L || []).filter((l) => !l.hidden && !l.unavailable && l.items && l.items.length && !has(l.features, F.CREATE | F.DELETE)).map((l) => l.name);
    }

    /** Começar do zero: asks first; then what the app keeps of the tasks goes (the lists and the settings stay). */
    _confirmErase() {
      const ficam = this._ficamNoZerar();
      const fica = ficam.length ? ` Os itens de ${juntas(ficam)} ficam: ${ficam.length > 1 ? "essas listas não deixam" : "essa lista não deixa"} o ResolvIA apagar e devolver.` : "";
      this._openSheet("confirm", {
        title: "Começar do zero?",
        text: `Apaga os itens das listas ligadas aqui e o que o ResolvIA guarda deles: repetições, pontos, cômodos, equipamentos, quem faz, consertos, passos, lugares e o histórico dos Gráficos.${fica} As configurações continuam. Antes, o ResolvIA guarda uma cópia em Versões anteriores, e restaurar traz de volta os itens pendentes.`,
        label: "Apagar tudo",
        run: async () => {
          this._closeSheet();
          try {
            await this._data().erase();
            await this._dadosTrocados();
            this._haptic("warning");
            this._showToast("Pronto: começando do zero. A cópia está em Versões anteriores.");
          } catch (err) {
            this._showToast(naoDeu("Não consegui apagar.", err)); // sem a cópia, o servidor não apaga nada e diz por quê (no_copy)
          }
        },
      });
    }

    _confirmRestoreVersion(v) {
      this._openSheet("confirm", {
        title: "Restaurar esta versão?",
        text: v.items != null
          ? `Os ajustes do ResolvIA e as repetições voltam a ser os de ${this._dateTime(v.when)}. Os itens pendentes que faltarem voltam, sem duplicar. Antes, o ResolvIA guarda uma cópia de hoje.`
          : `Os ajustes do ResolvIA e as repetições voltam a ser os de ${this._dateTime(v.when)}. Os itens das listas não mudam. Antes, o ResolvIA guarda uma cópia de hoje.`,
        label: "Restaurar",
        run: async () => {
          this._closeSheet();
          try {
            const n = await this._data().restoreVersion(v.name);
            await this._dadosTrocados();
            this._haptic("success");
            this._showToast(v.items != null ? this._restoredText(n, "Versão restaurada") : "Versão restaurada");
          } catch (err) {
            this._showToast(naoDeu("Não consegui restaurar.", err));
          }
        },
      });
    }

    /** Volta para a lista dele com tudo o que tinha, como no Desfazer; o servidor o tira dos Apagados quando ele entra. */
    async _trazDeVolta(x) {
      if (this._form.busy) return;
      const s = this._salvaComeca(x.id);
      x.l = this._list(x.lista);
      const foi = await this._devolve(x);
      const falta = this._salvaFim(s);
      if (this._salvaAqui(s)) this._setForm({ busy: "" });
      if (foi) this._haptic("success");
      this._showToast(!foi ? (falta && falta.porque) || NAO_DEU : falta ? `“${clip(x.item.summary, 28)}” voltou, mas faltou salvar ${falta.oque}.` : `De volta em ${clip(x.l.name, 28)}`);
      if (this._sheet === "apagados") await this._lerApagados();
    }
  };
