// Mais › Relatório: o que entra, a folha feita pelo servidor e o Baixar PDF. Mixed into <memoria-app>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { reportCards } from "../../../rootfs/app/services/chart-data.js";
import { downloadAtTop, partData, drawEmojis } from "../shared/report-screen.js";
import { again, didNotCome } from "../shared/search.js";
import { colorById, colorVars, local, hasSheet } from "../helpers/util.js";
import { noSentence } from "../api/api.js";
import { icon } from "../core/keys.js";

const REPORT_KEY = "memoria.relatorio";
const REPORT_FOLD_KEY = "memoria.relatorio.filtros"; // o Filtros do Relatório, fechado ou aberto

export const ReportScreen = (Base) => class extends Base {
  /**
   * Mais › Relatório: uma tela do app (/relatorio), com a barra lateral e o ‹ Mais; o relatório é a parte que o servidor faz (relatorio?parte=1), no
   * <rel-corpo> (report-screen.js); a categoria e o bloco escolhidos ficam para a próxima vez (memoria.relatorio).
   */
  _openReport() {
    if (this._view().name !== "relatorio") this._go("/relatorio");
  }

  /** As consultas do relatório: a parte da tela (com o tema) e o PDF (a categoria, o bloco, os cartões da Ordem dos cartões e a cor do app). */
  _repQuery(part) {
    const last = local.get(REPORT_KEY, {}) || {};
    const q = new URLSearchParams();
    if (part) q.set("parte", "1");
    if (last.categoria && (last.categoria === "sem" || this._cat(last.categoria))) q.set("categoria", last.categoria);
    if (last.bloco && this._block(last.bloco)) q.set("bloco", last.bloco);
    if (part) q.set("tema", this._dark ? "escuro" : "claro");
    q.set("cor", this._accent().fill);
    q.set("ordem", reportCards(this._data.app).join(",")); // Vai no pedido, para a tela não esperar o ajuste ser gravado
    return q.toString();
  }

  /** Uma escolha do alto do relatório (a categoria tira o bloco), guardada para a próxima vez. */
  _repChoose(k, v) {
    const last = { ...(local.get(REPORT_KEY, {}) || {}) };
    last[k] = v || "";
    if (k === "categoria") last.bloco = "";
    local.set(REPORT_KEY, last);
    this.requestUpdate();
  }

  /**
   * Busca a parte do relatório quando a tela abre ou uma escolha, o tema ou a cor mudam (sair da tela esquece). Na casa sem folha nenhuma (ou com os
   * dados que não abriram) não há o que pedir; com a primeira, de qualquer aparelho, ele vem.
   */
  _repLoad() {
    if (this._view().name !== "relatorio" || this._dataFailedToOpen() || !hasSheet(this._data)) {
      this._repKey = null;
      this._repErro = "";
      return;
    }
    // O <rel-corpo> tem o Shadow DOM só dele, sem o CSS do app: o estilo do aviso vai junto, como no relatório
    const notice = (t) => `<style>p{margin:16px 0;color:var(--rv-text-2,#888)}</style><p>${t}</p>`;
    if (!this.api.reportUrl) {
      if (this._repKey !== "previa") {
        this._repKey = "previa";
        this._repHtml = notice("Na prévia, o relatório não abre.");
        this.requestUpdate();
      }
      return;
    }
    const key = this._repQuery(true);
    if (this._repKey === key) return;
    this._repKey = key;
    if (!this._repHtml) this._repHtml = notice("Abrindo o relatório…");
    fetch(this.api.reportUrl(key))
      .then((res) => (res.ok ? res.text() : Promise.reject(noSentence(res))))
      .then((t) => {
        if (this._repKey !== key) return;
        const d = partData(t);
        this._repErro = "";
        this._repHtml = t;
        this._repEscolhas = d.escolhas;
        this.requestUpdate();
        this._repEmojis(d.faltam);
      })
      .catch((e) => {
        if (this._repKey !== key) return;
        // A chave fica (sem ela, cada desenho da tela pedia o relatório outra vez, sem parar)
        this._repErro = e.code === "sessao" ? e.message : didNotCome(e, "MemorIA");
        this.requestUpdate();
      });
  }

  /** O Tentar de novo do relatório; a volta da conexão faz o mesmo. */
  _repeatAgain() {
    this._repErro = "";
    this._repKey = null;
    this.requestUpdate();
  }

  /** Os emojis que o PDF ainda não tem: desenhados aqui e mandados ao servidor; o Baixar PDF espera (até 4 segundos). */
  _repEmojis(stillMissing) {
    const g = stillMissing && stillMissing.length ? drawEmojis(stillMissing) : {};
    if (!Object.keys(g).length) return;
    const end = () => {
      clearTimeout(t);
      this._repEsperando = false;
      this.requestUpdate();
    };
    const t = setTimeout(end, 4000);
    this._repEsperando = true;
    this.requestUpdate();
    fetch(new URL("relatorio/emojis", location.href), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ glifos: g }) }).then(end, end);
  }

  /** O Baixar PDF: pela página do Home Assistant (o app do Android); na prévia, o aviso. */
  _downloadPdf(e) {
    if (!this.api.reportUrl) {
      e.preventDefault();
      return this._showToast("Na prévia o PDF não é baixado.");
    }
    if (this._repEsperando) return e.preventDefault();
    if (downloadAtTop(e)) this._showToast("Baixando o PDF…");
  }

  /** A tela do relatório (como a do InventarIA): o alto de toda tela com o ‹ Mais, as escolhas e o Baixar PDF, e o relatório. */
  _renderReport() {
    // O alto de toda tela, com o título; o ‹ Mais só sem a barra lateral
    const head = this._renderHead("Relatório", null, !this._sideOn());
    // Sem folha nenhuma, quando o relatório aparece e o próximo passo (dizia só «Nenhum bloco.»)
    if (this._dataFailedToOpen() || !hasSheet(this._data)) return html`<section class="page relatorio-tela">${head}${this._blank("clipboard-list", "Nenhuma folha", html`<p>O relatório aparece quando houver folhas escritas.</p>`, !this._allBlocks().length, true)}</section>`;
    const esc = this._repEscolhas;
    const pdf = this.api.reportUrl ? this.api.reportUrl(this._repQuery(false)).replace(/\/relatorio\?/, "/relatorio.pdf?") : "#";
    const nothingVal = !reportCards(this._data.app).length; // Todos os cartões escondidos, não há PDF
    // Um botão por categoria e por bloco, na cor dele (eram duas caixas fechadas); os arquivados no fim, com a caixa de arquivo no lugar da cor
    const color = (k, id) => {
      const b = k === "bloco" && this._allBlocks().find((x) => x.id === id);
      const c = k === "categoria" && this._cat(id);
      return b ? this._cv(b) : c ? colorVars(colorById(c.color) || colorById("grafite"), this._dark) : "";
    };
    const opt = (k, v, name, ic, cv = "") => {
      const on = (esc[k] || "") === v;
      return html`<button type="button" class="pick ${cv ? "list" : ""} ${on ? "on" : ""}" style=${cv} role="radio" aria-checked=${on ? "true" : "false"} @click=${() => {
        this._haptic("light");
        this._repChoose(k, v);
      }}>${cv ? html`<span class="dot"></span>` : icon(ic)}<span>${name}</span></button>`;
    };
    const group = (id, ic, title, options) => html`<div class="field"><span class="flabel" id=${id}>${icon(ic, "lbl-ic")}${title}</span><div class="chip-row grid" role="radiogroup" aria-labelledby=${id}>${options}</div></div>`;
    const name = (itemList, id) => (itemList.find((x) => x.id === id) || {}).nome;
    const val = esc && ([esc.categoria === "sem" ? "Sem categoria" : name(esc.categorias, esc.categoria), name(esc.blocos, esc.bloco)].filter(Boolean).join(", ") || "Todos os blocos");
    // No Filtros de Blocos, cada escolha com o título e o ícone (eram duas caixas sem nome)
    const filters = esc
      ? this._renderFilters(
          "filtros",
          REPORT_FOLD_KEY,
          val,
          html`${esc.categorias.length
            ? group("rep-cat", "tag", "Categoria", [opt("categoria", "", "Todas", "layers"), ...esc.categorias.map((c) => opt("categoria", c.id, c.nome, "tag", color("categoria", c.id))), ...(esc.sem ? [opt("categoria", "sem", "Sem categoria", "x")] : [])])
            : nothing}
          ${group("rep-bloco", "notebook", "Bloco", [opt("bloco", "", "Todos", "layers"), ...[...esc.blocos].sort((a, b) => !!a.arquivado - !!b.arquivado).map((b) => opt("bloco", b.id, b.nome, b.arquivado ? "archive" : "notebook", b.arquivado ? "" : color("bloco", b.id)))])}`,
        )
      : nothing;
    return html`<section class="page relatorio-tela">
      ${head}
      ${/* Só o Filtros no cartão, e o Baixar PDF fora */ ""}
      <div class="rep-tools">
        ${esc ? html`<div class="panel alto-lista">${filters}</div>` : nothing}
        ${nothingVal
          ? html`<button type="button" class="btn primary" disabled>${icon("download")}Baixar PDF</button>`
          : html`<a class="btn primary" href=${pdf} download=${(esc && esc.pdf) || "anotacoes.pdf"} aria-disabled=${this._repEsperando ? "true" : "false"} @click=${(e) => this._downloadPdf(e)}>${icon("download")}Baixar PDF</a>`}
      </div>
      ${this._repErro
        ? again(this._repErro, () => this._repeatAgain())
        : html`<rel-corpo class="rep-corpo" .html=${this._repHtml || ""}></rel-corpo>
          ${this._repHtml ? html`<button type="button" class="now-order" @click=${() => this._openSheet("relatorio")}>${icon("sliders-horizontal")}Ordem dos cartões</button>` : nothing}`}
    </section>`;
  }
};
