// A foto entra na folha onde está o cursor, tirada na hora ou escolhida, e um toque abre em tela cheia. No texto fica só a marca [Foto <id>]
// (helpers/links.js); os arquivos ficam no servidor (data/photos.js).
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { newId, plural, prepareImage } from "../helpers/util.js";
import { ditosDe, fotosDe, marcaDaFoto } from "../../../rootfs/app/helpers/links.js";
import { poeFotos, tiraFoto } from "../../../rootfs/app/helpers/writing.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

/** O lado maior de uma foto guardada: a letra de uma receita à mão se lê, e cada uma fica com uns 500 KB. */
export const LADO_DA_FOTO = 1600;
const MAX_DE_UMA_VEZ = 6; // o mesmo da câmera

export const FotosMixin = (Base) =>
  class extends Base {
    // ------------------------------------------------------------ pôr

    /** Onde a foto entra: a folha aberta e o lugar do cursor nela. */
    _lugarDaFoto() {
      const ta = this._inkReady();
      return { ...this._pad, pos: ta ? this._absOf(ta, ta.selectionStart) : Infinity };
    }

    _tirarFotoDaFolha() {
      const folha = this._lugarDaFoto();
      this._wpop = "";
      this._inkDone(); // o teclado desce: a câmera usa a tela toda
      return this._openCamera({ folha });
    }

    _escolherFotoDaFolha(folha = this._lugarDaFoto()) {
      this._wpop = "";
      this._inkDone();
      const input = document.createElement("input");
      input.type = "file";
      input.accept = "image/*";
      input.multiple = !this._isHaAndroid(); // o app do Android perde as escolhidas quando são várias
      input.style.display = "none";
      input.addEventListener("cancel", () => input.remove());
      input.addEventListener("change", async () => {
        const files = [...(input.files || [])].slice(0, MAX_DE_UMA_VEZ);
        input.remove();
        if (!files.length) return;
        this._showToast("Preparando a foto…");
        const fotos = [];
        for (const f of files) fotos.push(await prepareImage(f, LADO_DA_FOTO));
        await this._poeFotosNaFolha(fotos, folha);
      });
      document.body.appendChild(input);
      input.click();
    }

    /** Guarda as fotos no servidor e põe as marcas na folha; a que não foi diz por quê. */
    async _poeFotosNaFolha(fotos, folha) {
      const ids = [];
      let falhou = "";
      for (const f of fotos) {
        try {
          if (!falhou) ids.push((await this.api.mandaFoto(f.blob)).id);
        } catch (err) {
          falhou = err.message;
        }
        URL.revokeObjectURL(f.url);
      }
      const page = folha.page === "new" ? null : this._page(folha.page);
      if (ids.length && (folha.page !== "new" ? !page : !this._block(folha.block))) return this._showToast("A folha foi apagada enquanto a foto chegava.");
      if (ids.length) {
        const now = Date.now();
        const nova = page || { id: newId(), block: folha.block, text: "", times: [], created: now, updated: now };
        this._putPage({ ...nova, text: poeFotos(nova.text, folha.pos, ids) });
        this._queueSave(nova.id, 0);
        if (!page && this._pad && this._pad.block === folha.block && this._pad.page === "new") this._pad = { ...this._pad, page: nova.id };
        this._haptic("success");
      }
      if (falhou) this._showToast(`Não consegui guardar a foto: ${falhou}`);
      else this._showToast(ids.length > 1 ? `${ids.length} fotos na folha` : "Foto na folha");
    }

    // ------------------------------------------------------------ na folha

    /** A foto no lugar da marca dela. O espaço é sempre o mesmo (7 linhas), então a folha não pula quando a foto chega. */
    _fotoNaFolha(id, at, live) {
      return html`<button type="button" class="foto-folha foto-${id.slice(-1)}" data-o=${at} tabindex=${live ? "0" : "-1"} aria-label="Abrir a foto" @click=${(e) => this._abreFoto(e, id)}><img src=${this.api.fotoUrl(id)} alt="" decoding="async" @error=${(e) => e.target.parentElement.classList.add("falta")} /><span>Foto não encontrada</span></button>`;
    }

    _abreFoto(e, id) {
      e.stopPropagation();
      if (e.currentTarget.classList.contains("falta") && this._fullOn()) return;
      this._foto = { id, falta: e.currentTarget.classList.contains("falta"), de: e.currentTarget };
      try {
        history.pushState({ ...(history.state || {}), rvFoto: true }, "");
      } catch {
        /* sem o histórico, o Fechar e o Esc bastam */
      }
      this.updateComplete.then(() => {
        const x = this.renderRoot.querySelector(".foto-tela .cam-btn");
        if (x) x.focus({ preventScroll: true });
      });
    }

    async _fechaFoto(doVoltar = false) {
      if (!this._foto) return;
      const { de } = this._foto;
      this._foto = null;
      if (!doVoltar) await this._popEntry("rvFoto");
      await this.updateComplete;
      if (de && de.isConnected) de.focus({ preventScroll: true });
    }

    /** A folha que tem esta foto: a aberta, se ela a tem. */
    _folhaDaFoto(id) {
      const tem = (p) => p && p.text.includes(marcaDaFoto(id));
      const aberta = this._pad && this._page(this._pad.page);
      return tem(aberta) ? aberta : this._data.pages.find(tem);
    }

    // ------------------------------------------------------------ O que há na foto, para o Procurar

    /** Procurar nas fotos: ligado e com a IA. */
    _temOlhar() {
      return this._aiOn() && !!this._app("fotos_ia", 0);
    }

    _corrigeFoto() {
      this._foto = { ...this._foto, texto: ditosDe(this._folhaDaFoto(this._foto.id))[this._foto.id] || "" };
      this.updateComplete.then(() => this.renderRoot.querySelector(".foto-tela textarea").focus());
    }

    async _salvaDito() {
      const { id, texto } = this._foto;
      const page = this._folhaDaFoto(id);
      try {
        this._putPage({ ...this._folhaDaFoto(id), fotos: (await this.api.descreveFoto(page && page.id, id, texto)).fotos });
        if (this._foto) this._foto = { ...this._foto, texto: null };
        this._showToast("Salvo");
      } catch (err) {
        this._showToast(`Não consegui salvar: ${err.message}`);
      }
    }

    /** As fotos das folhas sem nada escrito, fora as dos blocos Só eu vejo. */
    _fotosSemDito() {
      const so = new Set(this._data.blocks.filter((b) => b.so).map((b) => b.id));
      return new Set(this._data.pages.filter((p) => !so.has(p.block)).flatMap((p) => fotosDe(p.text).filter((id) => !(id in (p.fotos || {}))))).size;
    }

    /** Mais › Configurações › Opções › Procurar (desligada de início; sem a IA, não aparece). */
    _renderOpcoesProcurar() {
      if (!this._aiOn()) return nothing;
      const ai = this._aiEff();
      const on = this._temOlhar();
      const faltam = on ? this._fotosSemDito() : 0;
      return html`<div class="panel" id="procurar">
        ${this._secHead("search", "Procurar")}
        <div class="row switch-row">
          <div class="grow"><div class="label">${icon("images", "lbl-ic")}Procurar nas fotos</div><div class="hint" style="white-space:normal">Quem procura «chuveiro» acha a foto do quadro de luz com esse nome. A IA lê cada foto nova uma vez, menos as dos blocos Só eu vejo.</div></div>
          ${this._switch(on, "Procurar nas fotos", (e) => this._saveSettings({ app: { fotos_ia: e.target.checked ? true : null } }))}
        </div>
        ${on && !ai.images && ai.reason ? html`<p class="hint">${ai.reason}</p>` : nothing}
        ${!faltam || !ai.images
          ? nothing
          : this._lendoFotos
          ? html`<p class="hint" role="status">Lendo as fotos: ${faltam === 1 ? "falta 1" : `faltam ${faltam}`}.</p>`
          : html`<div class="ai-actions"><button class="btn outline" @click=${() => this._leAsDeAntes()}>${icon("images")}${faltam === 1 ? "Ler a foto de antes" : `Ler as ${plural(faltam, "foto", "fotos")} de antes`}</button></div>`}
      </div>`;
    }

    async _leAsDeAntes() {
      this._lendoFotos = true;
      this._lendoFotos = await this._saveSettings({ app: { fotos_ia: "antes" } }); // não guardou: nada está sendo lido
      this.requestUpdate();
    }

    /** O botão que põe também tira: a foto sai da folha, com o Desfazer. */
    async _tiraFotoDaFolha() {
      const { id } = this._foto;
      const page = this._folhaDaFoto(id);
      await this._fechaFoto();
      if (!page) return;
      const text = tiraFoto(page.text, id);
      this._putPage({ ...page, text });
      this._queueSave(page.id, 0);
      this._haptic("light");
      this._showToast("Foto tirada da folha", { label: "Desfazer", run: () => this._voltaTexto(page.id, page.text, text, "Foto de volta na folha") });
    }

    /** A foto por cima de tudo: um toque nela, o Fechar, o Esc ou o Voltar do celular fecham. */
    _renderFoto() {
      const f = this._foto;
      if (!f) return nothing;
      const page = this._folhaDaFoto(f.id);
      const dito = ditosDe(page)[f.id] || "";
      const escreve = f.texto != null;
      const tecla = (e) => {
        if (escreve || e.key === "Escape" || e.key === "ArrowLeft" || e.key === "ArrowRight") e.stopPropagation(); // na Tela cheia, elas mexem na folha
        if (e.key === "Escape") escreve ? (this._foto = { ...f, texto: null }) : this._fechaFoto();
      };
      const podeDizer = page && !f.falta && (dito || this._temOlhar());
      return html`<div class="foto-tela" role="dialog" aria-modal="true" aria-label="Foto" tabindex="-1" @keydown=${tecla} @click=${() => escreve || this._fechaFoto()}>
        ${f.falta ? html`<p>Esta foto não está mais guardada.</p>` : html`<img src=${this.api.fotoUrl(f.id)} alt=${dito || "Foto da folha"} decoding="async" />`}
        <button class="cam-btn" @click=${(e) => (e.stopPropagation(), this._fechaFoto())} aria-label="Fechar">${icon("x")}</button>
        ${this._fullOn()
          ? nothing
          : html`<div class="foto-pe" @click=${(e) => e.stopPropagation()}>
              ${escreve
                ? html`<div class="field foto-campo"><textarea rows="3" maxlength="600" aria-label="O que há na foto" placeholder="O que há na foto" .value=${f.texto} @input=${(e) => (this._foto.texto = e.target.value)}></textarea></div>
                    <button class="btn outline" @click=${() => (this._foto = { ...f, texto: null })}>${icon("x")}Cancelar</button>
                    <button class="btn primary" @click=${() => this._salvaDito()}>${icon("check")}Salvar</button>`
                : html`${dito ? html`<p class="foto-dito">${dito}</p>` : nothing}
                    <button class="btn foto-tirar" @click=${() => this._tiraFotoDaFolha()}>${icon("trash")}Tirar da folha</button>
                    ${podeDizer ? html`<button class="btn foto-corrige" @click=${() => this._corrigeFoto()}>${icon("pencil")}${dito ? "Corrigir" : "O que há na foto"}</button>` : nothing}`}
            </div>`}
      </div>`;
    }
  };

export const fotosStyles = `
  /* 224 px são 7 linhas da folha: o texto de baixo continua em cima das linhas */
  .foto-folha {
    display: inline-block;
    position: relative;
    height: 224px;
    max-width: 100%;
    margin: 0;
    padding: 6px 8px 6px 0;
    border: 0;
    background: none;
    vertical-align: bottom;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .foto-h {
    width: 300px;
  }
  .foto-v {
    width: 170px;
  }
  .foto-q {
    width: 226px;
  }
  .foto-folha img {
    display: block;
    width: 100%;
    height: 100%;
    object-fit: cover;
    border-radius: 10px;
    background: var(--rule);
  }
  .foto-folha:focus-visible {
    outline: 0;
  }
  .foto-folha:focus-visible img {
    outline: 2px solid var(--rv-accent-ink);
    outline-offset: 2px;
  }
  .foto-folha > span {
    display: none;
  }
  .foto-folha.falta img {
    display: none;
  }
  .foto-folha.falta > span {
    height: 100%;
    display: grid;
    place-items: center;
    padding: 12px;
    border: 1.5px dashed var(--ink-soft);
    border-radius: 10px;
    color: var(--ink-soft);
    font: 400 15px/1.4 var(--rv-body);
    text-align: center;
  }
  .foto-tela {
    position: fixed;
    inset: 0;
    z-index: 70;
    display: grid;
    grid-template-rows: minmax(0, 1fr) auto;
    justify-items: center;
    gap: 12px;
    padding: 12px;
    padding-bottom: calc(12px + env(safe-area-inset-bottom, 0px));
    background: rgba(0, 0, 0, 0.92);
    outline: 0;
  }
  .foto-tela img {
    min-height: 0;
    max-width: 100%;
    max-height: 100%;
    align-self: center;
    object-fit: contain;
    border-radius: 8px;
  }
  .foto-tela p {
    align-self: center;
    margin: 0;
    color: #fff;
    font-size: 16px;
    text-align: center;
  }
  .foto-tela .cam-btn {
    position: absolute;
    top: 12px;
    right: 12px;
    background: rgba(0, 0, 0, 0.6);
  }
  /* 1.139.0: embaixo da foto, o que há nela (até 3 linhas) e os botões, que dividem a largura */
  .foto-pe {
    width: min(100%, 560px);
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }
  .foto-pe .foto-dito,
  .foto-pe .foto-campo {
    flex: 1 0 100%;
    margin: 0;
  }
  .foto-pe .foto-dito {
    max-height: 4.2em;
    overflow-y: auto;
    font: 400 15px/1.4 var(--rv-body);
  }
  .foto-pe .btn {
    flex: 1 1 0;
    margin: 0;
  }
  .foto-pe .btn:not(.primary) {
    border-color: rgba(255, 255, 255, 0.55);
    background: rgba(0, 0, 0, 0.6);
    color: #fff;
  }
`;
