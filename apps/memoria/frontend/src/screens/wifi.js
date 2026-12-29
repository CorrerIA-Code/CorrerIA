// O ⋯ da folha › Wi-Fi da visita. A folha ganha o cartão com o QR Code da rede, o Mostrar a senha e o Imprimir (um PDF, do servidor). O nome e a
// senha ficam fora da folha (data.wifi, pelo id dela; o porquê está no services/wifi.js), então nada que lê o texto alcança a senha.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { baixarNoTopo } from "../shared/report-screen.js";
import { enterKey } from "../helpers/util.js";
import { MARGEM, faixas } from "../../../rootfs/app/reports/qr.js";
import { MAX_REDE, MAX_SENHA, erroDoWifi, qrDoWifi, textoDoQr } from "../../../rootfs/app/services/wifi.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

export const WIFI_DA_VISITA = "Wi-Fi da visita";
/** O que as confirmações de apagar dizem a mais: a senha não vai para Dados › Apagados. */
export const SENHA_SAI = "A senha do Wi-Fi não fica em Apagados.";

// o desenho é refeito só quando a rede muda (a folha se desenha a cada letra digitada)
let feito = { de: "", lado: 0, d: "" };
function desenho(wifi) {
  const de = textoDoQr(wifi);
  if (feito.de !== de) {
    const m = qrDoWifi(wifi);
    feito = { de, lado: m.length + 2 * MARGEM, d: faixas(m).map(([x, y, l]) => `M${x + MARGEM} ${y + MARGEM}h${l}v1h-${l}z`).join("") };
  }
  return feito;
}

export const WifiMixin = (Base) =>
  class extends Base {
    /** Ao sair da folha, a senha volta a ficar escondida (o _wifiDa e o _poeWifi, os dados da tela, estão no save.js). */
    _leave(pad) {
      this._senhaVista = "";
      super._leave(pad);
    }

    // ------------------------------------------------------------ na folha

    /** O cartão no alto da folha. As medidas são de 32 em 32 px, as linhas do caderno: o texto de baixo continua em cima delas. */
    _cartaoWifi(id, live = true) {
      const w = this._wifiDa(id);
      if (!w) return nothing;
      const { lado, d } = desenho(w);
      const vista = this._senhaVista === id;
      const tab = live ? "0" : "-1";
      const tecla = (e) => (enterKey(e) || e.key === " ") && e.stopPropagation(); // o botão do cartão, e não a folha
      return html`<div class="wf" @click=${(e) => e.stopPropagation()} @keydown=${tecla}><svg class="wf-qr" viewBox="0 0 ${lado} ${lado}" shape-rendering="crispEdges" role="img" aria-label="QR Code do Wi-Fi ${w.rede}"><rect width=${lado} height=${lado} fill="#fff"></rect><path d=${d} fill="#000"></path></svg><div class="wf-lado"><b class="wf-rede">${w.rede}</b><span class="wf-senha ${vista ? "vista" : ""}">${!w.senha ? "Sem senha" : vista ? w.senha : html`<span aria-label="Senha escondida">••••••••</span>`}</span><div class="wf-btns">${w.senha
        ? html`<button class="btn outline" tabindex=${tab} aria-pressed=${vista ? "true" : "false"} @click=${() => (this._senhaVista = vista ? "" : id)}>${icon(vista ? "eye-off" : "eye")}${vista ? "Esconder a senha" : "Mostrar a senha"}</button>`
        : nothing}${this._fullOn()
        ? nothing
        : html`<a class="btn outline" tabindex=${tab} href=${this.api.wifiPdfUrl ? this.api.wifiPdfUrl(id) : "#"} download="wifi-da-visita.pdf" @click=${(e) => this._imprimeWifi(e)}>${icon("printer")}Imprimir</a>`}</div></div></div>`;
    }

    /** O PDF para imprimir, como o Baixar PDF do Relatório. */
    _imprimeWifi(e) {
      if (!this.api.wifiPdfUrl) {
        e.preventDefault();
        return this._showToast("Na prévia o PDF não é baixado.");
      }
      if (baixarNoTopo(e)) this._showToast("Baixando o PDF para imprimir…");
    }

    // ------------------------------------------------------------ a janela (o ⋯ da folha › Opções)

    _openWifi(id) {
      const w = this._wifiDa(id);
      this._openSheet("wifi", { page: id, tem: !!w, rede: w ? w.rede : "", aberta: !!w && !w.senha, senha: (w && w.senha) || "", oculta: !!(w && w.oculta) });
      // no computador, o cursor no nome; no celular nada abre o teclado sozinho
      if (!w && matchMedia("(hover: hover) and (pointer: fine)").matches) this._cursorNo('.sheet input[data-obrigatorio="rede"]');
    }

    async _salvaWifi() {
      const f = this._form;
      if (f.busy) return;
      const erro = erroDoWifi(f);
      if (erro) {
        this._setForm({ erro });
        return this._recusar(erro.campo);
      }
      const janela = this._guarda;
      this._setForm({ busy: true });
      try {
        await this._flushSave(f.page); // a folha que acabou de ser escrita chega antes do Wi-Fi dela
        this._poeWifi(f.page, await this.api.saveWifi(f.page, { rede: f.rede, senha: f.aberta ? "" : f.senha, oculta: f.oculta }));
        if (this._guarda !== janela) return;
        this._closeSheet();
        this._haptic("success");
        this._showToast(f.tem ? "Wi-Fi salvo" : "Wi-Fi na folha");
      } catch (err) {
        if (this._sheet === "wifi" && this._guarda === janela) this._setForm({ busy: false });
        this._showToast(`Não consegui salvar: ${err.message}`);
      }
    }

    /** O Tirar: o Wi-Fi sai da folha, com o Desfazer. */
    async _tiraWifi() {
      const id = this._form.page;
      const antes = this._wifiDa(id);
      this._closeSheet();
      if (!antes) return;
      try {
        await this.api.saveWifi(id, null);
        this._poeWifi(id, null);
        this._haptic("light");
        this._showToast("Wi-Fi tirado da folha", { label: "Desfazer", run: () => this._voltaWifi({ [id]: antes }, "Wi-Fi de volta na folha") });
      } catch (err) {
        this._showToast(`Não consegui tirar: ${err.message}`);
      }
    }

    /** O Desfazer (do Tirar e do Apagar folha ou bloco): a senha não fica guardada em mais lugar nenhum, volta daqui. */
    async _voltaWifi(mapa, aviso = "") {
      try {
        for (const [id, w] of Object.entries(mapa)) if (this._page(id)) this._poeWifi(id, await this.api.saveWifi(id, w));
        if (aviso) this._showToast(aviso);
      } catch (err) {
        this._showToast(`O Wi-Fi não voltou: ${err.message}`);
      }
    }

    _renderWifi() {
      const f = this._form;
      const erro = (campo) => (f.erro && f.erro.campo === campo && this._falta === campo ? f.erro.texto : "");
      const muda = (c) => this._setForm({ ...c, erro: null });
      const seg = (aberta, ic, nome) => html`<button class=${!!f.aberta === aberta ? "on" : ""} aria-pressed=${!!f.aberta === aberta ? "true" : "false"} @click=${() => ((this._falta = ""), muda({ aberta }))}>${icon(ic)}<span>${nome}</span></button>`;
      const enter = (e) => enterKey(e) && this._salvaWifi();
      return html`
        ${this._sheetHead(WIFI_DA_VISITA, null, "wifi")}
        <label class="field">
          <span class="flabel">${icon("wifi", "lbl-ic")}Nome da rede</span>
          <input type="text" maxlength=${MAX_REDE} autocomplete="off" autocapitalize="off" spellcheck="false" data-obrigatorio="rede" aria-required="true" aria-invalid=${erro("rede") ? "true" : "false"} .value=${f.rede} placeholder="Como aparece no celular" @input=${(e) => muda({ rede: e.target.value })} @keydown=${enter} />
          ${erro("rede") ? html`<span class="field-error" role="alert">${erro("rede")}</span>` : nothing}
        </label>
        <div class="field">
          <span class="flabel">${icon("shield", "lbl-ic")}Segurança</span>
          <div class="seg" role="group" aria-label="Com senha ou sem senha">${seg(false, "lock", "Com senha")}${seg(true, "lock-open", "Sem senha")}</div>
        </div>
        ${f.aberta
          ? nothing
          : html`<div class="field">
              <label class="flabel" for="wf-senha">${icon("key-round", "lbl-ic")}Senha</label>
              <div class="wf-campo">
                <input id="wf-senha" type=${f.senhaOpen ? "text" : "password"} maxlength=${MAX_SENHA} autocomplete="off" autocapitalize="off" spellcheck="false" data-obrigatorio="senha" aria-required="true" aria-invalid=${erro("senha") ? "true" : "false"} .value=${f.senha} placeholder="A senha da rede" @input=${(e) => muda({ senha: e.target.value })} @keydown=${enter} />
                <button type="button" class="icon-btn" aria-label=${f.senhaOpen ? "Esconder a senha" : "Mostrar a senha"} title=${f.senhaOpen ? "Esconder a senha" : "Mostrar a senha"} aria-pressed=${f.senhaOpen ? "true" : "false"} @click=${() => this._setForm({ senhaOpen: !f.senhaOpen })}>${icon(f.senhaOpen ? "eye-off" : "eye")}</button>
              </div>
              ${erro("senha") ? html`<span class="field-error" role="alert">${erro("senha")}</span>` : nothing}
            </div>`}
        <div class="field cat-opts">
          <span class="flabel">${icon("sliders-horizontal", "lbl-ic")}Opções</span>
          <div class="opt-rows">
            <div class="row">
              <div class="grow">
                <div class="label">${icon("eye-off", "lbl-ic")}Rede escondida</div>
                <div class="hint">Para a rede que não aparece na lista do celular.</div>
              </div>
              <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!f.oculta} @change=${(e) => this._setForm({ oculta: e.target.checked })} aria-label="Rede escondida" /><span class="track"></span></label>
            </div>
          </div>
        </div>
        <span class="field-hint">${icon("info")}<span>Quem vê o desenho entra na rede. Prefira a rede de visitas do roteador.</span></span>
        <div class="sheet-actions">
          ${f.tem ? html`<button class="btn danger" ?disabled=${f.busy} @click=${() => this._tiraWifi()} aria-label="Tirar o Wi-Fi da folha" title="Tirar o Wi-Fi da folha">${icon("trash")}</button>` : nothing}
          <button class="btn primary" ?disabled=${f.busy} @click=${() => this._salvaWifi()}>${icon(f.tem ? "check" : "plus")}${f.tem ? "Salvar" : "Adicionar"}</button>
        </div>
      `;
    }
  };

export const wifiStyles = `
  /* o cartão do Wi-Fi no alto da folha: tudo de 32 em 32 px, as linhas do caderno; ao lado do desenho quando cabe */
  .wf {
    position: relative;
    z-index: 2; /* por cima da linha vermelha da margem: ela não pode cortar o desenho */
    display: flex;
    flex-wrap: wrap;
    column-gap: 24px;
    white-space: normal;
    cursor: default;
  }
  .wf-qr {
    flex: none;
    width: 224px;
    width: round(down, min(100% + 44px, 288px), 32px);
    height: auto;
    aspect-ratio: 1;
    margin-left: -20px; /* maior que a coluna do texto, sem encostar na espiral */
    border-radius: 10px;
    background: #fff;
    forced-color-adjust: none;
  }
  /* no Rolar a folha não tem a espiral, e o texto já começa perto da borda */
  .pad.roll .wf-qr {
    width: round(down, min(100%, 288px), 32px);
    margin-left: 0;
  }
  .wf-lado {
    flex: 1 1 200px;
    min-width: 0;
  }
  .wf-rede,
  .wf-senha {
    display: block;
    line-height: 32px;
    overflow-wrap: anywhere;
  }
  .wf-rede {
    font-weight: 700;
  }
  .wf-senha {
    color: var(--ink-soft);
    font-family: var(--rv-body);
    font-size: 16px;
  }
  .wf-senha.vista {
    color: var(--ink);
    font-family: ui-monospace, Consolas, Menlo, monospace; /* o l, o 1 e o I bem diferentes */
    user-select: text;
  }
  .wf-btns {
    display: flex;
    flex-wrap: wrap;
    column-gap: 10px;
  }
  .wf-btns .btn {
    flex: 1 1 auto;
    margin: 0 0 14px;
    background: var(--paper);
    color: var(--ink);
    font-family: var(--rv-body);
    line-height: 1.2;
    text-decoration: none;
    white-space: nowrap;
  }
  @media (min-width: 1000px) {
    .wf-btns .btn {
      flex: none;
    }
  }
  .wf-campo {
    position: relative;
  }
  .wf-campo input {
    padding-right: 52px;
  }
  .wf-campo .icon-btn {
    position: absolute;
    top: 3px;
    right: 3px;
    width: 44px;
    height: 44px;
  }
  /* o caderno aberto em duas páginas: a da esquerda não rola; com o cartão, rola quando a tela é baixa */
  .pad.spread .leaf.left .ink-view:not(.measure):has(.wf) {
    overflow-y: auto;
  }
`;
