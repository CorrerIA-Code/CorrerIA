// Fotos numa tarefa. Na Nova tarefa e no Editar tarefa, Tirar foto (a câmera do celular) e Escolher fotos (a galeria): até 6 por tarefa. A tela diminui
// cada foto (1600 px, JPEG) antes de mandar; o servidor guarda o arquivo em /data/fotos e, como os pontos e o cômodo, lembra de qual tarefa é pelo
// nome dela. Na lista, a tarefa mostra quantas fotos tem; um toque na foto abre ela grande. Mixed into <resolvia-panel>. O campo Fotos virou Anexos:
// as fotos e os PDFs (um boleto, uma guia, um orçamento, um manual, uma nota fiscal), no mesmo lugar e no mesmo limite de 6. O PDF vai como está
// (até 15 MB). Cada anexo tem o nome, o tipo, o tamanho e a data; Baixar; Apagar, com confirmação; Ler com a IA (com o Usar IA ligado), que sugere o
// nome e o prazo e a pessoa usa um por um; e Mandar ao Gemini Notebook (só com o CorrerIA conectado a ele), com como foi o envio.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { didNotSave, failedMsg, why, taskOrItem } from "../helpers/util.js";
import { taskKey } from "../../../rootfs/app/helpers/task-key.js";
import { loadInto, renamedFrom, saveTask } from "../core/load.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS["circle"])}</svg>`;

export const MAX_PHOTOS = 6;
export const MAX_ATTACHMENT = 15 * 1024 * 1024;
const FILE_RE = /^[a-f0-9]{16}\.(?:jpg|png|pdf)$/;
const clean = (v) => (Array.isArray(v) ? v.filter((f) => typeof f === "string" && (FILE_RE.test(f) || f.startsWith("blob:"))) : []).slice(0, MAX_PHOTOS);
const same = (a, b) => a.length === b.length && a.every((f, i) => f === b[i]);
const isPdf = (x) => !!x && (x.type === "application/pdf" || /\.pdf$/i.test(x.name || ""));

/** 120 KB, 1,2 MB */
export function dimension(n) {
  if (!(n > 0)) return "";
  return n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
}
const pad = (n) => String(n).padStart(2, "0");
/** 13/12/2026 (ms) */
export function dateOf(ms) {
  if (!(ms > 0)) return "";
  const d = new Date(ms);
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
}
/** "2027-01-10" -> 10/01/2027 */
const brDate = (ymd) => String(ymd || "").split("-").reverse().join("/");

/** A photo made small for sending: at most 1600 px on its longer side, JPEG. Resolves to a Blob. */
export async function shrinkPhoto(file, max = 1600, quality = 0.82) {
  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise((ok, no) => {
      const i = new Image();
      i.onload = () => ok(i);
      i.onerror = () => no(new Error("Essa foto não abriu. Use uma foto JPG ou PNG, ou um PDF."));
      i.src = url;
    });
    const k = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight, 1));
    const c = document.createElement("canvas");
    c.width = Math.max(1, Math.round(img.naturalWidth * k));
    c.height = Math.max(1, Math.round(img.naturalHeight * k));
    const x = c.getContext("2d");
    x.fillStyle = "#fff";
    x.fillRect(0, 0, c.width, c.height);
    x.drawImage(img, 0, 0, c.width, c.height);
    return await new Promise((ok, no) => c.toBlob((b) => (b ? ok(b) : no(new Error("Essa foto não abriu. Tente outra."))), "image/jpeg", quality));
  } finally {
    URL.revokeObjectURL(url);
  }
}

export const PhotosMixin = (Base) =>
  class extends Base {
    /** What the server says: the photos map, the info of each attachment and the Gemini Notebook. */
    _takePhotos(r) {
      this._photos = (r && r.photos) || {};
      if (r && r.info) this._anexoInfo = { ...(this._anexoInfo || {}), ...r.info };
      if (r && r.notebook) this._nb = r.notebook;
    }

    _loadPhotos() {
      return loadInto(this, "resolvia/photos/get", (r) => this._takePhotos(r), () => (this._photos = this._photos || {}));
    }

    /** The photos of a task (file names). */
    _photosOf(listId, summary) {
      const map = this._photos && this._photos[listId];
      return clean(map && map[taskKey(summary)]);
    }

    /** Where a photo is (a file of the server, or one only of this screen, in the preview). */
    _photoUrl(file) {
      if (String(file).startsWith("blob:")) return file;
      const api = this.hass && this.hass.resolvia;
      return api && api.photoUrl ? api.photoUrl(file) : "";
    }

    /** The name, the type, the size and the date of an attachment ({} when unknown). */
    _attachment(file) {
      return (this._anexoInfo && this._anexoInfo[file]) || {};
    }

    _isPdfFile(file) {
      return /\.pdf$/.test(file) || this._attachment(file).tipo === "PDF";
    }

    // antes: as fotos que a tela via ao abrir a tarefa; a que chegou depois (a anexar_foto do CorrerIA) o servidor guarda
    // false: não foi (e já foi dito)
    async _setTaskPhotos(listId, summary, files, previous = null, before = null) {
      if (!this.hass || !this.hass.resolvia) return true;
      const msg = { type: "resolvia/photos/set", entity_id: listId, summary, photos: clean(files), ...renamedFrom(previous), ...(before ? { antes: clean(before) } : {}) };
      return saveTask(this, msg, (r) => this._takePhotos(r), "os anexos");
    }

    /** Saves them from the item sheet when they changed (or the task was renamed). */
    async _saveTaskPhotos(listId, summary, f, previous = null) {
      const now = clean(f.photos);
      const before = clean(f.photosOrig);
      // renomeada, sempre: as fotos que chegaram com o nome de antes vão junto
      if (!same(now, before) || previous) await this._setTaskPhotos(listId, summary, now, previous, before);
    }

    /** The files chosen (from the camera or the gallery) into the form: made small, sent, shown. */
    async _addPhotos(e) {
      const input = e.target;
      const files = [...(input.files || [])];
      input.value = "";
      return this._addPhotoFiles(files);
    }

    /** The photos are made small (JPEG); a PDF goes as it is, up to 15 MB. */
    async _addPhotoFiles(list) {
      const files = [...(list || [])].filter((x) => isPdf(x) || /^image\//.test(x.type || "image/"));
      const f = this._form;
      if (!f || !files.length) return;
      const room = MAX_PHOTOS - clean(f.photos).length;
      if (room <= 0) return this._showToast(taskOrItem(this._list(f.target), `No máximo ${MAX_PHOTOS} anexos por tarefa`, `No máximo ${MAX_PHOTOS} anexos por item`));
      const api = this.hass && this.hass.resolvia;
      // Só no formulário de onde partiram (também com outra janela por cima): com outro item aberto no meio do envio, a foto ia para ele
      const src = f.fotosDe || (this._fotosDe = (this._fotosDe || 0) + 1);
      this._setForm({ fotosDe: src, photosBusy: (f.photosBusy || 0) + Math.min(room, files.length) });
      const change = (fn) => {
        const parent = this._parentSheet;
        if (this._form && this._form.fotosDe === src) this._setForm(fn(this._form));
        else if (parent && parent.form && parent.form.fotosDe === src) this._parentSheet = { ...parent, form: { ...parent.form, ...fn(parent.form) } };
      };
      for (const file of files.slice(0, room)) {
        try {
          const pdf = isPdf(file);
          if (pdf && file.size > MAX_ATTACHMENT) throw new Error("O arquivo é grande demais (até 15 MB).");
          const blob = pdf ? file : await shrinkPhoto(file);
          const itemName = String(file.name || "").slice(0, 120);
          const name = api && api.uploadPhoto ? await api.uploadPhoto(blob, itemName) : URL.createObjectURL(blob);
          this._anexoInfo = { ...(this._anexoInfo || {}), [name]: { nome: itemName, tipo: pdf ? "PDF" : "JPG", tam: blob.size || 0, em: Date.now() } };
          change((x) => ({ photos: [...clean(x.photos), name].slice(0, MAX_PHOTOS) }));
        } catch (err) {
          didNotSave(this, err, "um anexo", why(err, "Não consegui guardar o arquivo. Tente de novo."));
        }
        change((x) => ({ photosBusy: Math.max(0, (x.photosBusy || 1) - 1) }));
      }
      if (files.length > room) this._showToast(taskOrItem(this._list(f.target), `No máximo ${MAX_PHOTOS} anexos por tarefa`, `No máximo ${MAX_PHOTOS} anexos por item`));
    }

    /**
     * O app do Home Assistant no Android ignora o capture e perde o que se escolhe com multiple. Tirar foto abre a câmera do app (a do Digitalizar
     * com IA); sem ela (http), o seletor do celular com a câmera.
     */
    _taskPhotoCamera() {
      if (this._camOk && this._camOk()) return this._openCamera({ fotos: true });
      return this._taskPhotoInput(true);
    }

    /** The chooser, made on the spot in the document (like the clip of the Conversa); one at a time in the Android app. */
    _taskPhotoInput(camera = false) {
      const input = document.createElement("input");
      input.type = "file";
      // Escolher arquivo: uma foto ou um PDF
      input.accept = camera ? "image/*" : "image/*,application/pdf,.pdf";
      if (camera) input.setAttribute("capture", "environment");
      else input.multiple = !(this._isHaAndroid && this._isHaAndroid());
      input.style.display = "none";
      input.addEventListener("change", () => {
        const list = [...(input.files || [])];
        input.remove();
        this._addPhotoFiles(list);
      });
      document.body.appendChild(input);
      input.click();
    }

    /** The photos of the camera (Pronto): they join the task, like the chosen ones. */
    async _addTaskShots(shots) {
      const files = [];
      for (const s of shots || []) {
        try {
          files.push(await (await fetch(s.url)).blob());
        } catch {
          /* a shot that is gone */
        }
        if (s.url) URL.revokeObjectURL(s.url);
      }
      return this._addPhotoFiles(files);
    }

    /** On the task in a list: how many attachments it has. */
    _renderPhotoTag(listId, item) {
      const n = this._photosOf(listId, item.summary).length;
      return n ? html`<span class="tag photos" title="${n === 1 ? "1 anexo" : `${n} anexos`}">${icon("paperclip")}${n}</span>` : nothing;
    }

    /** Apagar, confirmed: a saved one leaves the task now; a new one (not saved yet) leaves the server now. */
    async _deleteAttachment(file) {
      const f = this._form;
      if (!f) return;
      const saved = clean(f.photosOrig);
      const was = saved.includes(file);
      this._setForm({ photos: clean(f.photos).filter((x) => x !== file), anexoApagar: null, ...(was ? { photosOrig: saved.filter((x) => x !== file) } : {}), ...(f.anexoSug && f.anexoSug.file === file ? { anexoSug: null } : {}) });
      if (was && f.photosAt) {
        if (!(await this._setTaskPhotos(f.photosAt.list, f.photosAt.summary, saved.filter((x) => x !== file), null, saved))) {
          // não foi (já dito): o anexo continua na tarefa e na janela
          if (this._form && this._form.photosAt === f.photosAt) this._setForm({ photos: f.photos, photosOrig: f.photosOrig });
          return;
        }
      } else if (!String(file).startsWith("blob:") && this.hass && this.hass.resolvia) {
        try {
          await this.hass.callWS({ type: "resolvia/anexos/apagar", file });
        } catch {
          /* the sweep takes it later */
        }
      }
      this._showToast("Anexo apagado");
    }

    /** Ler com a IA: the suggestions (the name and the prazo) under the attachment; nothing changes by itself. */
    async _readAttachment(file) {
      const f = this._form;
      if (!f || f.anexoLendo) return;
      this._setForm({ anexoLendo: file, anexoSug: null });
      try {
        const r = await this.hass.callWS({ type: "resolvia/anexos/ler", file });
        const s = (r && r.sugestoes) || {};
        const sug = { file, ...(s.titulo ? { titulo: s.titulo } : {}), ...(s.prazo && (!this._dueOn || this._dueOn()) ? { prazo: s.prazo } : {}) };
        if (!sug.titulo && !sug.prazo) this._showToast("A IA não achou o nome nem o prazo nesse anexo");
        if (this._form) this._setForm({ anexoLendo: null, anexoSug: sug.titulo || sug.prazo ? sug : null });
      } catch (err) {
        if (this._form) this._setForm({ anexoLendo: null });
        this._showToast(why(err, "A IA não conseguiu ler o anexo. Tente de novo."));
      }
    }

    /** Usar: one suggestion goes into its field (the person still saves). */
    _useSuggestion(field) {
      const f = this._form;
      const s = f && f.anexoSug;
      if (!s || !s[field]) return;
      const rest = { ...s };
      delete rest[field];
      const remains = rest.titulo || rest.prazo ? rest : null;
      if (field === "titulo") this._setForm({ summary: s.titulo, anexoSug: remains });
      else this._setForm({ date: s.prazo, cal: null, anexoSug: remains });
    }

    /** Mandar ao Gemini Notebook: a copy in the drop folder of the CorrerIA; the state comes from it. */
    async _sendAttachment(file) {
      const f = this._form;
      try {
        const r = await this.hass.callWS({ type: "resolvia/notebook/mandar", file, titulo: (f && f.summary) || "" });
        if (r && r.notebook) this._nb = r.notebook;
        this._showToast("Na fila do CorrerIA para o Gemini Notebook");
        this.requestUpdate();
      } catch (err) {
        this._showToast(why(err, "Não consegui mandar ao Gemini Notebook. Tente de novo."));
      }
    }

    /** One attachment: the thumbnail (a photo) or the PDF, the name, type · size · date, and what can be done with it. */
    _renderAttachment(f, file, i) {
      const info = this._attachment(file);
      const pdf = this._isPdfFile(file);
      const kind = pdf ? "PDF" : info.tipo || "JPG";
      const name = info.nome || `${pdf ? "PDF" : "Foto"} ${i + 1}`;
      const url = this._photoUrl(file);
      const local = String(file).startsWith("blob:");
      const download = local ? url : url ? `${url}?baixar=1` : "";
      const meta = [kind, dimension(info.tam), dateOf(info.em)].filter(Boolean).join(" · ");
      const saved = clean(f.photosOrig).includes(file);
      const nb = this._nb || {};
      const st = nb.anexos && nb.anexos[file];
      const isReading = f.anexoLendo === file;
      const sug = f.anexoSug && f.anexoSug.file === file ? f.anexoSug : null;
      return html`<div class="attachment" data-file=${file}>
        ${pdf
          ? html`<a class="attachment-thumb pdf" href=${url} target="_blank" rel="noopener" aria-label="Abrir ${name}">${icon("file-text")}</a>`
          : html`<button class="attachment-thumb photo-open" @click=${(e) => this._openPhoto(file, e)} aria-label="Abrir a foto ${i + 1}"><img src=${url} alt="Foto ${i + 1}" width="56" height="56" loading="lazy" decoding="async" /></button>`}
        <div class="attachment-txt">
          <span class="attachment-name" title=${name}>${name}</span>
          <span class="attachment-meta">${meta}</span>
          ${st ? html`<span class="attachment-nb ${st.estado === "erro" ? "error" : ""}">${st.texto}</span>` : nothing}
        </div>
        <div class="attachment-acts">
          ${download ? html`<a class="text-btn" href=${download} download=${name}>${icon("download")}Baixar</a>` : nothing}
          ${this._aiOn && this._aiOn() && !local && this.hass && this.hass.resolvia
            ? html`<button class="text-btn" ?disabled=${!!f.anexoLendo} @click=${() => this._readAttachment(file)}>${icon(isReading ? "loader-circle" : "sparkles", isReading ? "ai-spin" : "")}${isReading ? "Lendo…" : "Ler com a IA"}</button>`
            : nothing}
          ${nb.conectado && saved ? html`<button class="text-btn" @click=${() => this._sendAttachment(file)}>${icon("send")}Mandar ao Gemini Notebook</button>` : nothing}
          <button class="text-btn risk" @click=${() => this._setForm({ anexoApagar: file })} aria-label="Apagar o anexo ${i + 1}">${icon("trash")}Apagar</button>
        </div>
        ${f.anexoApagar === file
          ? html`<div class="attachment-confirm" role="alert">
              <span>Apagar ${name}? ${saved ? taskOrItem(this._list(f.target), "O anexo sai da tarefa agora.", "O anexo sai do item agora.") : "O anexo ainda não foi salvo."}</span>
              <button class="btn outline sm" @click=${() => this._setForm({ anexoApagar: null })}>${icon("x")}Cancelar</button>
              <button class="btn danger sm" @click=${() => this._deleteAttachment(file)}>${icon("trash")}Apagar</button>
            </div>`
          : nothing}
        ${sug
          ? html`<div class="attachment-sug">
              <span class="attachment-sug-t">${icon("sparkles")}Sugestões da IA</span>
              ${sug.titulo ? html`<div class="attachment-sug-l"><span>${taskOrItem(this._list(f.target), "Tarefa", "Item")}: <b>${sug.titulo}</b></span><button class="btn outline sm" @click=${() => this._useSuggestion("titulo")} aria-label="Usar o nome sugerido">${icon("check")}Usar</button></div>` : nothing}
              ${sug.prazo ? html`<div class="attachment-sug-l"><span>Prazo: <b>${brDate(sug.prazo)}</b></span><button class="btn outline sm" @click=${() => this._useSuggestion("prazo")} aria-label="Usar o prazo sugerido">${icon("check")}Usar</button></div>` : nothing}
              <button class="text-btn" @click=${() => this._setForm({ anexoSug: null })}>${icon("x")}Fechar</button>
            </div>`
          : nothing}
      </div>`;
    }

    /** Item sheet: Anexos, with Tirar foto and Escolher arquivo; each attachment in a row. */
    _renderPhotosField(f) {
      if (f.mirrored) return nothing;
      const list = clean(f.photos);
      const full = list.length + (f.photosBusy || 0) >= MAX_PHOTOS;
      const rows =
        list.length || f.photosBusy
          ? html`<div class="attachment-list">
              ${list.map((file, i) => this._renderAttachment(f, file, i))}
              ${Array.from({ length: f.photosBusy || 0 }, () => html`<div class="attachment busy" aria-label="Enviando">${icon("loader-circle", "ai-spin")}<span>Enviando…</span></div>`)}
            </div>`
          : nothing;
      return html`<div class="field photos-field">
        <span class="flabel">${icon("paperclip", "lbl-ic")}Anexos${list.length ? html` <span class="count">(${list.length})</span>` : nothing}</span>
        <div class="chip-row photo-acts">
          <button class="pick" ?disabled=${full} @click=${() => this._taskPhotoCamera()}>${icon("camera")}<span>Tirar foto</span></button>
          <button class="pick" ?disabled=${full} @click=${() => this._taskPhotoInput()}>${icon("upload")}<span>Escolher arquivo</span></button>
        </div>
        ${rows}
      </div>`;
    }

    /**
     * A foto grande tem uma entrada no histórico, posta no toque; o Voltar, o Esc e o Fechar fecham só ela, e a janela de baixo fica como estava. O
     * foco vai para o Fechar e volta para a miniatura.
     */
    _openPhoto(file, ev) {
      this._fotoDe = (ev && ev.currentTarget) || null;
      this._photoView = file;
      this._fotoNao = "";
      try {
        history.pushState({ ...(history.state || {}), rvFoto: true }, "");
      } catch {
        /* sem o histórico, o Fechar e o Esc bastam */
      }
      this._photoFocus(() => this.renderRoot.querySelector(".photo-view .photo-close"));
    }

    /** doVoltar: a entrada dela já saiu do histórico. */
    _closePhoto(ofGoBack = false) {
      if (!this._photoView) return;
      const src = this._fotoDe;
      this._photoView = null;
      this._fotoDe = null;
      if (!ofGoBack) {
        try {
          if (history.state && history.state.rvFoto) {
            this._fotoVolta = true;
            history.back();
          }
        } catch {
          /* sem o histórico */
        }
      }
      this._photoFocus(() => src);
    }

    _photoFocus(who) {
      if (!this.updateComplete) return;
      this.updateComplete.then(() => {
        const el = who();
        if (el && el.isConnected) el.focus({ preventScroll: true });
      });
    }

    /** No popstate: true quando quem saiu do histórico foi a foto grande (o resto da tela fica como está). */
    _photoPop() {
      if (this._fotoVolta) {
        this._fotoVolta = false;
        return true;
      }
      if (!this._photoView || (history.state && history.state.rvFoto)) return false;
      this._closePhoto(true);
      return true;
    }

    /** A foto grande que não veio: a que não está mais guardada (404) ou a que pode vir depois. */
    async _photoDidNotOpen(file) {
      const r = await fetch(this._photoUrl(file), { method: "HEAD" }).catch((err) => err);
      if (this._photoView === file) this._fotoNao = r.status === 404 ? "Esta foto não está mais guardada." : failedMsg("Não consegui abrir a foto.", r instanceof Error ? r : null);
    }

    /** A photo opened big, over everything; a tap (or Fechar) closes it. */
    _renderPhotoView() {
      const file = this._photoView;
      if (!file) return nothing;
      const close = () => this._closePhoto();
      const keyName = (e) => {
        if (e.key !== "Escape") return;
        e.stopPropagation();
        close();
      };
      return html`<div class="photo-view" role="dialog" aria-modal="true" aria-label="Foto" tabindex="-1" @click=${close} @keydown=${keyName}>
        ${this._fotoNao ? html`<p class="photo-missing" role="status">${this._fotoNao}</p>` : html`<img src=${this._photoUrl(file)} alt="Foto anexada" decoding="async" fetchpriority="high" @error=${() => this._photoDidNotOpen(file)} />`}
        <button class="icon-btn photo-close" @click=${close} aria-label="Fechar">${icon("x")}</button>
      </div>`;
    }
  };
