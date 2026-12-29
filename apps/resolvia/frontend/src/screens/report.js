// Mais › Relatório: o que entra, a folha feita pelo servidor e o Baixar PDF. Mixed into <resolvia-panel>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { altoFechado, deNovo, naoVeio } from "../shared/search.js";
import { baixarNoTopo, nomeDoDia } from "../shared/report-screen.js";
import { colorVars, semFrase } from "../helpers/util.js";
import { icon, store } from "../core/keys.js";

// O Mostrar itens do Relatório, no aparelho (como o do InventarIA), desligado de início
const REP_ITENS_KEY = "resolvia.relatorioItens";
const REP_FILTROS_KEY = "resolvia-relatorio-filtros-fechado"; // O Filtros do Relatório

/**
 * O aviso no lugar do relatório (abrindo, sem prévia, deu erro). O <rel-corpo> tem o Shadow DOM só dele, sem o CSS do app: o estilo vai junto, como
 * no relatório que vem do servidor.
 */
const repAviso = (t) => `<style>p{margin:16px 0;color:var(--rv-text-2,#888)}</style><p>${t}</p>`;

export const ReportScreen = (Base) => class extends Base {
  /**
   * Mais › Relatório: uma tela do app (/relatorio), com a barra lateral e o ‹ Mais; o relatório é a parte que o servidor faz (relatorio?parte=1), no
   * <rel-corpo> (report-screen.js), e o Baixar PDF continua o do servidor.
   */
  _openReport() {
    if (this._view().name !== "relatorio") this._go("/relatorio");
  }

  /** As consultas do relatório: a parte da tela (com o tema) e o PDF (a lista escolhida, a cor do app e o Mostrar itens). */
  _repQuery(parte) {
    const q = new URLSearchParams();
    if (parte) q.set("parte", "1");
    if (this._repLista) q.set("lista", this._repLista);
    if (parte) q.set("tema", this._dark ? "escuro" : "claro");
    q.set("cor", this._accent().fill);
    q.set("itens", this._repItens() ? "1" : "0");
    return q.toString();
  }

  /** O Mostrar itens do Relatório (guardado no aparelho; desligado de início). */
  _repItens() {
    return store.get(REP_ITENS_KEY, false) === true;
  }

  _setRepItens(on) {
    store.set(REP_ITENS_KEY, !!on);
    this.requestUpdate();
  }

  /**
   * Busca a parte do relatório quando a tela abre ou a lista, o tema ou a cor mudam (sair da tela esquece: volta nova). A chave é o `_repChave`; com
   * o nome `_repKey` ela tomava o lugar do `_repKey(f)` da repetição e nenhum item abria.
   */
  _repLoad() {
    if (this._view().name !== "relatorio") {
      this._repChave = null;
      this._repErro = "";
      return;
    }
    const r = this.hass && this.hass.resolvia;
    if (!r || !r.report) {
      if (this._repChave !== "previa") {
        this._repChave = "previa";
        this._repHtml = repAviso("Na prévia, o relatório não abre.");
        this.requestUpdate();
      }
      return;
    }
    if (this._dadosNaoAbriu()) {
      // Sem os dados, os números não são verdade: nada a pedir; quando eles voltam, o relatório abre sozinho
      this._repChave = null;
      this._repErro = this._repHtml = "";
      this._repVeio = false;
      return;
    }
    if (this._repGravando) return; // A Ordem dos cartões ainda indo para o servidor, que é quem põe na ordem
    const busca = this._repQuery(true);
    // E a ordem da casa, também a mudada em outro aparelho
    const key = JSON.stringify([busca, this._app("relatorio_ordem", null), this._app("relatorio_ocultos", null)]);
    if (this._repChave === key) return;
    this._repChave = key;
    if (!this._repHtml) this._repHtml = repAviso("Abrindo o relatório…");
    fetch(r.report(busca))
      .then((res) => (res.ok ? res.text() : Promise.reject(semFrase(res))))
      .then((t) => {
        if (this._repChave !== key) return;
        this._repErro = "";
        this._repHtml = t;
        this._repVeio = true;
        this.requestUpdate();
      })
      .catch((e) => {
        if (this._repChave !== key) return;
        // A chave fica (sem ela, cada desenho da tela pedia o relatório outra vez, sem parar)
        this._repErro = e.code === "sessao" ? e.message : naoVeio(e, "ResolvIA");
        this.requestUpdate();
      });
  }

  /** Relatório › Ordem dos cartões: grava e, com o servidor já sabendo, pede o relatório outra vez (o _repLoad). */
  async _saveRep(changes) {
    this._repGravando = (this._repGravando || 0) + 1;
    await this._saveAppPrefs(changes);
    this._repGravando--;
    this.requestUpdate();
  }

  /** O Tentar de novo do relatório; a volta da conexão faz o mesmo. */
  _repDeNovo() {
    this._repErro = "";
    this._repChave = null;
    this.requestUpdate();
  }

  /** A conexão voltou: o relatório e os gráficos que não tinham carregado, sozinhos. E a fila (offline-queue.js). */
  _voltou() {
    this._filaDepois(400);
    if (this._repErro) this._repDeNovo();
    if (this._histErro) this._histDeNovo();
  }

  /** O Baixar PDF: pela página do Home Assistant (o app do Android); na prévia, o aviso. */
  _baixarPdf(e) {
    const r = this.hass && this.hass.resolvia;
    if (!r || !r.report) {
      e.preventDefault();
      return this._showToast("Na prévia o PDF não é baixado.");
    }
    if (baixarNoTopo(e)) this._showToast("Baixando o PDF…");
  }

  /** A tela do relatório (como a do InventarIA): o alto de toda tela com o ‹ Mais, a lista e o Baixar PDF, e o relatório. */
  _renderReport() {
    const sem = this._semLista("clipboard-list");
    if (sem) return html`<section class="page relatorio-tela">${this._renderPageHead("Relatório", null, "lateral")}${sem}</section>`;
    const r = this.hass && this.hass.resolvia;
    const marked = this._L.filter((l) => !l.hidden);
    const pdf = r && r.report ? r.report(this._repQuery(false)).replace(/\/relatorio\?/, "/relatorio.pdf?") : "#";
    const shut = altoFechado(store.get(REP_FILTROS_KEY));
    const val = [(marked.find((l) => l.id === this._repLista) || {}).name || "Todas as listas marcadas", this._repItens() && "com os itens"].filter(Boolean).join(", ");
    // Um botão por lista, com a cor dela (era uma caixa fechada)
    const escolha = (id, nome, cor = "") => {
      const on = (this._repLista || "") === id;
      return html`<button type="button" class="pick ${cor ? "list" : ""} ${on ? "on" : ""}" style=${cor} role="radio" aria-checked=${on ? "true" : "false"} @click=${() => {
        this._haptic("light");
        this._repLista = id;
        this.requestUpdate();
      }}>${cor ? html`<span class="dot"></span>` : icon("layers")}<span>${nome}</span></button>`;
    };
    const naoAbriu = this._dadosNaoAbriu(); // O PDF desligado e, no lugar do relatório, o cartão que diz por quê
    const nada = naoAbriu || this._repCards().rows.every((c) => c.off); // Com todos os cartões escondidos, também
    // O alto de toda tela, com o título; o ‹ Mais só sem a barra lateral
    return html`<section class="page relatorio-tela">
      ${this._renderPageHead("Relatório", null, "lateral")}
      ${/* O que se escolhe no Filtros, e só o Baixar PDF fora */ ""}
      <div class="rep-tools">
        <div class="panel alto-lista">
        <button type="button" class="filters-label" id="rep-filtros" tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => {
          this._haptic("light");
          store.set(REP_FILTROS_KEY, !shut);
          this.requestUpdate();
        }}>${icon("sliders-horizontal", "lbl-ic")}Filtros${shut ? html`<span class="filters-val">· ${val}</span>` : nothing}</button>
        <div class="incluir ${shut ? "shut" : ""}"><div class="rep-fil">
        <div class="field"><span class="flabel" id="rep-lista">${icon("list-todo", "lbl-ic")}Lista</span>
          <div class="chip-row grid" role="radiogroup" aria-labelledby="rep-lista">${escolha("", "Todas")}${marked.map((l) => escolha(l.id, l.name, colorVars(l.color, this._dark)))}</div>
        </div>
        <label class="btn outline rep-sw"><span class="rep-sw-l">${icon("list")}<span>Mostrar itens</span></span><span class="switch"><input type="checkbox" switch role="switch" .checked=${this._repItens()} @change=${(e) => this._setRepItens(e.target.checked)} aria-label="Mostrar itens" /><span class="track"></span></span></label>
        </div></div>
        </div>
        ${nada
          ? html`<button class="btn primary" disabled>${icon("download")}Baixar PDF</button>`
          : html`<a class="btn primary" href=${pdf} download=${nomeDoDia("pendencias")} @click=${(e) => this._baixarPdf(e)}>${icon("download")}Baixar PDF</a>`}
      </div>
      ${naoAbriu
        ? this._dadosCard()
        : this._repErro
          ? deNovo(this._repErro, () => this._repDeNovo())
          : html`<rel-corpo class="rep-corpo" .html=${this._repHtml || ""}></rel-corpo>
            ${/* No fim, como no Agora e nos Gráficos */ ""}
            ${this._repVeio && marked.length ? html`<button class="add-line now-order" @click=${() => this._openSheet("relatorio")}>${icon("sliders-horizontal")}Ordem dos cartões</button>` : nothing}`}
    </section>`;
  }
};
