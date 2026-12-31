// A foto entra na folha onde está o cursor, tirada na hora ou escolhida, e um toque abre em tela cheia. No texto fica só a marca [Foto <id>]
// (helpers/links.js); os arquivos ficam no servidor (data/photos.js).
import { html, nothing } from "../../vendor/lit-all.min.js";
import { newId, plural, prepareImage } from "../helpers/util.js";
import { spokenOf, photosOf, photoMark } from "../../../rootfs/app/helpers/links.js";
import { putPhotos, takePhoto } from "../../../rootfs/app/helpers/writing.js";
import { icon } from "../helpers/icon.js";
import { HouseNumbers } from "../shared/number-options.js";


const PREPARED = 6; // quantas fotos de cada vez

export const PhotosMixin = (Base) =>
  class extends HouseNumbers(Base) {
    // ------------------------------------------------------------ pôr

    /** Onde a foto entra: a folha aberta e o lugar do cursor nela. Numa folha nova, também o caderno, que diz a folha que ela virou (_onInkText). */
    _photoPlace() {
      const ta = this._inkReady();
      const pad = this._pad;
      return { ...pad, ...(pad.page === "new" ? { pad } : {}), pos: ta ? this._absOf(ta, ta.selectionStart) : Infinity };
    }

    _deleteSheetPhoto() {
      const sheet = this._photoPlace();
      this._wpop = "";
      this._inkDone(); // o teclado desce: a câmera usa a tela toda
      return this._openCamera({ folha: sheet });
    }

    _chooseSheetPhoto(sheet = this._photoPlace()) {
      this._wpop = "";
      this._inkDone();
      const input = document.createElement("input");
      input.type = "file";
      input.accept = "image/*";
      input.multiple = !this._isHaAndroid(); // o app do Android perde as escolhidas quando são várias
      input.style.display = "none";
      input.addEventListener("cancel", () => input.remove());
      input.addEventListener("change", async () => {
        const files = [...(input.files || [])];
        input.remove();
        if (!files.length) return;
        this._showToast("Preparando a foto…");
        // de poucas em poucas: muitas fotos grandes abertas ao mesmo tempo não cabem na memória do celular
        for (let i = 0; i < files.length; i += PREPARED) {
          const photos = [];
          for (const f of files.slice(i, i + PREPARED)) photos.push(await prepareImage(f, this._photoSide()));
          sheet = (await this._putPhotosOnSheet(photos, sheet)) || sheet;
        }
      });
      document.body.appendChild(input);
      input.click();
    }

    /** Guarda as fotos no servidor e põe as marcas na folha; a que não foi diz por quê. Devolve onde entram as seguintes: na mesma folha, depois delas. */
    async _putPhotosOnSheet(photos, sheet) {
      const ids = [];
      let failed = "";
      for (const f of photos) {
        try {
          if (!failed) ids.push((await this.api.mandaFoto(f.blob)).id);
        } catch (err) {
          failed = err.message;
        }
        URL.revokeObjectURL(f.url);
      }
      if (sheet.page === "new" && sheet.pad && sheet.pad.virou) sheet = { ...sheet, page: sheet.pad.virou }; // escreveram na folha nova enquanto a foto chegava
      const page = sheet.page === "new" ? null : this._page(sheet.page);
      if (ids.length && (sheet.page !== "new" ? !page : !this._block(sheet.block))) return void this._showToast("A folha foi apagada enquanto a foto chegava.");
      if (ids.length) {
        const now = Date.now();
        const newOne = page || { id: newId(), block: sheet.block, text: "", times: [], created: now, updated: now };
        const text = putPhotos(newOne.text, sheet.pos, ids);
        const last = photoMark(ids[ids.length - 1]);
        this._putPage({ ...newOne, text });
        this._queueSave(newOne.id, 0);
        if (!page && this._pad && this._pad.block === sheet.block && this._pad.page === "new") this._pad = { ...this._pad, page: newOne.id };
        sheet = { ...sheet, page: newOne.id, pos: text.indexOf(last) + last.length, postas: (sheet.postas || 0) + ids.length };
        this._haptic("success");
      }
      if (failed) this._showToast(`Não consegui guardar a foto: ${failed}`);
      else this._showToast(sheet.postas > 1 ? `${sheet.postas} fotos na folha` : "Foto na folha");
      return sheet;
    }

    // ------------------------------------------------------------ na folha

    /** A foto no lugar da marca dela. O espaço é sempre o mesmo (7 linhas), então a folha não pula quando a foto chega. */
    _photoInSheet(id, at, live) {
      return html`<button type="button" class="photo-dialog photo-${id.slice(-1)}" data-o=${at} tabindex=${live ? "0" : "-1"} aria-label="Abrir a foto" @click=${(e) => this._opensPhoto(e, id)}><img src=${this.api.fotoUrl(id)} alt="" decoding="async" @error=${(e) => e.target.parentElement.classList.add("missing")} /><span>Foto não encontrada</span></button>`;
    }

    _opensPhoto(e, id) {
      e.stopPropagation();
      if (e.currentTarget.classList.contains("missing") && this._fullOn()) return;
      this._foto = { id, falta: e.currentTarget.classList.contains("missing"), de: e.currentTarget };
      try {
        history.pushState({ ...(history.state || {}), rvFoto: true }, "");
      } catch {
        /* sem o histórico, o Fechar e o Esc bastam */
      }
      this.updateComplete.then(() => {
        const x = this.renderRoot.querySelector(".photo-screen .cam-btn");
        if (x) x.focus({ preventScroll: true });
      });
    }

    async _closesPhoto(ofGoBack = false) {
      if (!this._foto) return;
      const { de: src } = this._foto;
      this._foto = null;
      if (!ofGoBack) await this._popEntry("rvFoto");
      await this.updateComplete;
      if (src && src.isConnected) src.focus({ preventScroll: true });
    }

    /** A folha que tem esta foto: a aberta, se ela a tem. */
    _photoSheet(id) {
      const has = (p) => p && p.text.includes(photoMark(id));
      const opened = this._pad && this._page(this._pad.page);
      return has(opened) ? opened : this._data.pages.find(has);
    }

    // ------------------------------------------------------------ O que há na foto, para o Procurar

    /** Procurar nas fotos: ligado e com a IA. */
    _hasLook() {
      return this._aiOn() && !!this._app("fotos_ia", 0);
    }

    _fixPhoto() {
      this._foto = { ...this._foto, texto: spokenOf(this._photoSheet(this._foto.id))[this._foto.id] || "" };
      this.updateComplete.then(() => this.renderRoot.querySelector(".photo-screen textarea").focus());
    }

    async _saveSaid() {
      const { id, texto: text } = this._foto;
      const page = this._photoSheet(id);
      try {
        this._putPage({ ...this._photoSheet(id), fotos: (await this.api.descreveFoto(page && page.id, id, text)).fotos });
        if (this._foto) this._foto = { ...this._foto, texto: null };
        this._showToast("Salvo");
      } catch (err) {
        this._showToast(`Não consegui salvar: ${err.message}`);
      }
    }

    /** As fotos das folhas sem nada escrito, fora as dos blocos Só eu vejo. */
    _photosWithoutWords() {
      const so = new Set(this._data.blocks.filter((b) => b.so).map((b) => b.id));
      return new Set(this._data.pages.filter((p) => !so.has(p.block)).flatMap((p) => photosOf(p.text).filter((id) => !(id in (p.fotos || {}))))).size;
    }

    /** Mais › Configurações › Opções › Procurar (desligada de início; sem a IA, não aparece). */
    _renderSearchOptions() {
      if (!this._aiOn()) return nothing;
      const ai = this._aiEff();
      const on = this._hasLook();
      const stillMissing = on ? this._photosWithoutWords() : 0;
      return html`<div class="panel" id="procurar">
        ${this._secHead("search", "Procurar")}
        <div class="row switch-row">
          <div class="grow"><div class="label">${icon("images", "lbl-ic")}Procurar nas fotos</div><div class="hint" style="white-space:normal">Quem procura «chuveiro» acha a foto do quadro de luz com esse nome. A IA lê as fotos novas, menos as dos blocos Só eu vejo.</div></div>
          ${this._switch(on, "Procurar nas fotos", (e) => this._saveSettings({ app: { fotos_ia: e.target.checked ? true : null } }))}
        </div>
        ${on && !ai.images && ai.reason ? html`<p class="hint">${ai.reason}</p>` : nothing}
        ${!stillMissing || !ai.images
          ? nothing
          : this._lendoFotos
          ? html`<p class="hint" role="status">Lendo as fotos: ${stillMissing === 1 ? "falta 1" : `faltam ${stillMissing}`}.</p>`
          : html`<div class="ai-actions"><button class="btn outline" @click=${() => this._readOlder()}>${icon("images")}${stillMissing === 1 ? "Ler a foto de antes" : `Ler as ${plural(stillMissing, "foto", "fotos")} de antes`}</button></div>`}
      </div>`;
    }

    async _readOlder() {
      this._lendoFotos = true;
      this._lendoFotos = await this._saveSettings({ app: { fotos_ia: "antes" } }); // não guardou: nada está sendo lido
      this.requestUpdate();
    }

    /** O botão que põe também tira: a foto sai da folha, com o Desfazer. */
    async _removeSheetPhoto() {
      const { id } = this._foto;
      const page = this._photoSheet(id);
      await this._closesPhoto();
      if (!page) return;
      const text = takePhoto(page.text, id);
      this._putPage({ ...page, text });
      this._queueSave(page.id, 0);
      this._haptic("light");
      this._showToast("Foto tirada da folha", { label: "Desfazer", run: () => this._restoreText(page.id, page.text, text, "Foto de volta na folha") });
    }

    /** A foto por cima de tudo: um toque nela, o Fechar, o Esc ou o Voltar do celular fecham. */
    _renderPhoto() {
      const f = this._foto;
      if (!f) return nothing;
      const page = this._photoSheet(f.id);
      const spoken = spokenOf(page)[f.id] || "";
      const writesText = f.texto != null;
      const keyName = (e) => {
        if (writesText || e.key === "Escape" || e.key === "ArrowLeft" || e.key === "ArrowRight") e.stopPropagation(); // na Tela cheia, elas mexem na folha
        if (e.key === "Escape") writesText ? (this._foto = { ...f, texto: null }) : this._closesPhoto();
      };
      const canSay = page && !f.falta && (spoken || this._hasLook());
      return html`<div class="photo-screen" role="dialog" aria-modal="true" aria-label="Foto" tabindex="-1" @keydown=${keyName} @click=${() => writesText || this._closesPhoto()}>
        ${f.falta ? html`<p>Esta foto não está mais guardada.</p>` : html`<img src=${this.api.fotoUrl(f.id)} alt=${spoken || "Foto da folha"} decoding="async" />`}
        <button class="cam-btn" @click=${(e) => (e.stopPropagation(), this._closesPhoto())} aria-label="Fechar">${icon("x")}</button>
        ${this._fullOn()
          ? nothing
          : html`<div class="photo-footer" @click=${(e) => e.stopPropagation()}>
              ${writesText
                ? html`<div class="field photo-field"><textarea rows="3" maxlength="600" aria-label="O que há na foto" placeholder="O que há na foto" .value=${f.texto} @input=${(e) => (this._foto.texto = e.target.value)}></textarea></div>
                    <button class="btn outline" @click=${() => (this._foto = { ...f, texto: null })}>${icon("x")}Cancelar</button>
                    <button class="btn primary" @click=${() => this._saveSaid()}>${icon("check")}Salvar</button>`
                : html`${spoken ? html`<p class="photo-said">${spoken}</p>` : nothing}
                    <button class="btn photo-remove" @click=${() => this._removeSheetPhoto()}>${icon("trash")}Tirar da folha</button>
                    ${canSay ? html`<button class="btn photo-fix" @click=${() => this._fixPhoto()}>${icon("pencil")}${spoken ? "Corrigir" : "O que há na foto"}</button>` : nothing}`}
            </div>`}
      </div>`;
    }
  };

export const photosStyles = `
  /* 224 px são 7 linhas da folha: o texto de baixo continua em cima das linhas */
  .photo-dialog {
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
  .photo-h {
    width: 300px;
  }
  .photo-v {
    width: 170px;
  }
  .photo-q {
    width: 226px;
  }
  .photo-dialog img {
    display: block;
    width: 100%;
    height: 100%;
    object-fit: cover;
    border-radius: 10px;
    background: var(--rule);
  }
  .photo-dialog:focus-visible {
    outline: 0;
  }
  .photo-dialog:focus-visible img {
    outline: 2px solid var(--rv-accent-ink);
    outline-offset: 2px;
  }
  .photo-dialog > span {
    display: none;
  }
  .photo-dialog.missing img {
    display: none;
  }
  .photo-dialog.missing > span {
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
  .photo-screen {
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
  .photo-screen img {
    min-height: 0;
    max-width: 100%;
    max-height: 100%;
    align-self: center;
    object-fit: contain;
    border-radius: 8px;
  }
  .photo-screen p {
    align-self: center;
    margin: 0;
    color: #fff;
    font-size: 16px;
    text-align: center;
  }
  .photo-screen .cam-btn {
    position: absolute;
    top: 12px;
    right: 12px;
    background: rgba(0, 0, 0, 0.6);
  }
  /* 1.139.0: embaixo da foto, o que há nela (até 3 linhas) e os botões, que dividem a largura */
  .photo-footer {
    width: min(100%, 560px);
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }
  .photo-footer .photo-said,
  .photo-footer .photo-field {
    flex: 1 0 100%;
    margin: 0;
  }
  .photo-footer .photo-said {
    max-height: 4.2em;
    overflow-y: auto;
    font: 400 15px/1.4 var(--rv-body);
  }
  .photo-footer .btn {
    flex: 1 1 0;
    margin: 0;
  }
  .photo-footer .btn:not(.primary) {
    border-color: rgba(255, 255, 255, 0.55);
    background: rgba(0, 0, 0, 0.6);
    color: #fff;
  }
`;
