// A câmera dentro do app (e a do sistema, quando o navegador não deixa) e as fotos que vão para a IA.
// Cada app diz, no components/camera.js dele: _camOther (as fotos que não são para a IA), _camFromHere e _camAgain (de onde a
// câmera abriu), _openIA (a janela que lê as fotos) e _camText.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { APP } from "../core/app.js";
import { clip, prepareImage } from "./basics.js";
import { chatFiles } from "./chat.js";
import { plural } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";

export const CameraBase = (Base) =>
  class extends Base {
    // ------------------------------------------------------------ camera ("Digitalizar com IA")

    /** As fotos que não vão para a IA (as da tarefa, as de uma folha): {usa(fotos), escolhe()}; null: vão. */
    _camOther() {
      return null;
    }
    /** A entrada da câmera no histórico fica para a escolha da foto (a janela ou o passo a troca)? */
    _camFromHere() {
      return false;
    }
    /** A câmera abriu da janela de um item novo: ela vira a da IA, sem voltar e pôr outra. */
    _camAgain() {
      return false;
    }
    /** The entry of the camera in the history. */
    _camEntry() {
      try {
        history.pushState({ ...(history.state || {}), rvCam: true }, "");
      } catch {
        /* ignore */
      }
    }

    async _openCamera(opts = {}) {
      const md = navigator.mediaDevices;
      // from the clip of the Conversa (Tirar foto), the photos go to the chat
      const { chat = false, ...more } = opts;
      const another = this._camOther(more);
      const cam = { shots: [], chat: !!chat, ...more, flash: 0, appending: !chat && !another && !!(this._form && this._form.step === "review") };
      if (!md || !md.getUserMedia) {
        if (this._camWithoutCamera) return this._camWithoutCamera(another, chat);
        // http:// (not the https address): the browser does not let a page use the camera. Say so
        // instead of opening the gallery as if it were the camera.
        this._cam = {
          ...cam,
          status: "error",
          error: window.isSecureContext === false
            ? "A câmera não abre aqui. Escolha uma foto."
            : `Este navegador não deixa o ${APP.nome} usar a câmera. Escolha uma foto: dá para tirar na hora pela câmera do celular e depois escolher.`,
        };
        this._camEntry(chat);
        return;
      }
      this._cam = { ...cam, status: "starting", torch: false, torchOk: false };
      const turn = (this._camTurn = (this._camTurn || 0) + 1);
      const isLate = () => !this._cam || this._camTurn !== turn; // fechou enquanto abria, e talvez já abriu de novo
      this._camEntry(chat);
      try {
        const stream = await md.getUserMedia({
          audio: false,
          video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1440 } },
        });
        if (isLate()) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        this._stream = stream;
        const track = stream.getVideoTracks()[0];
        const caps = track && track.getCapabilities ? track.getCapabilities() : {};
        this._cam = { ...this._cam, status: "live", torchOk: !!caps.torch };
        await this.updateComplete;
        const video = this.renderRoot.querySelector(".cam video");
        if (video) {
          video.srcObject = stream;
          video.play().catch(() => {});
        }
      } catch (err) {
        if (isLate()) return;
        const denied = err && (err.name === "NotAllowedError" || err.name === "SecurityError");
        this._cam = {
          ...this._cam,
          status: "error",
          error: denied
            ? `Sem permissão para usar a câmera. ${window.appsDoSite.casa().camera}, ou escolha uma foto.`
            : "Não consegui abrir a câmera. Você pode escolher uma foto da galeria.",
        };
      }
    }

    _stopStream() {
      if (this._stream) this._stream.getTracks().forEach((t) => t.stop());
      this._stream = null;
    }

    _closeCamera(fromHistory = false) {
      if (!this._cam) return;
      this._stopStream();
      if (!this._cam.used) for (const s of this._cam.shots || []) URL.revokeObjectURL(s.url);
      this._cam = null;
      if (!fromHistory) this._popEntry("rvCam");
    }

    async _toggleTorch() {
      const track = this._stream && this._stream.getVideoTracks()[0];
      if (!track) return;
      const on = !this._cam.torch;
      try {
        await track.applyConstraints({ advanced: [{ torch: on }] });
        this._cam = { ...this._cam, torch: on };
      } catch {
        this._cam = { ...this._cam, torchOk: false };
      }
    }

    async _shoot() {
      const video = this.renderRoot.querySelector(".cam video");
      if (!video || !video.videoWidth || !this._cam) return;
      const max = this._camSide?.(this._cam) || 1800;
      const scale = Math.min(1, max / Math.max(video.videoWidth, video.videoHeight));
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(video.videoWidth * scale);
      canvas.height = Math.round(video.videoHeight * scale);
      canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.86));
      if (!blob || !this._cam) return;
      const shot = await prepareImage(blob, max);
      this._haptic("light");
      this._cam = { ...this._cam, shots: [...this._cam.shots, shot], flash: Date.now() };
    }

    async _useShots() {
      if (!this._cam || !this._cam.shots.length) return;
      const { shots, appending, chat } = this._cam;
      const another = this._camOther(this._cam);
      this._cam = { ...this._cam, used: true };
      const fromAI = !chat && !another;
      // da janela de um item novo, a entrada da câmera vira a da IA (sem voltar e pôr outra)
      if (fromAI && this._camAgain()) {
        this._closeCamera(true);
        const opens = this._importFromHere(true);
        if (opens) await opens;
        return this._readImages(shots, false);
      }
      // na janela da IA, a entrada da câmera vira a do passo, e o Voltar volta para as opções
      const st = history.state || {};
      if (fromAI && !appending && this._sheet === APP.janelaIa && !this._parentSheet && st.rvCam && !st.rvStep) {
        this._closeCamera(true);
        this._stepEnter(true);
        return this._readImages(shots, false);
      }
      this._closeCamera();
      if (this._popping) await this._popping;
      if (chat) return this._chatAddShots(shots);
      if (another) return another.usa(shots);
      const opens = this._sheet !== APP.janelaIa && this._openIA("pick");
      if (opens) await opens;
      this._readImages(shots, appending && this._form.step === "review");
    }

    _cameraFallback() {
      const { appending, chat } = this._cam || {};
      const another = this._cam && this._camOther(this._cam);
      if (chat || another) {
        this._closeCamera();
        return another ? another.escolhe() : this._chatAttach("fotos");
      }
      // a entrada da câmera fica para a escolha da foto (a janela ou o passo a troca); desistindo, sai (_leftoverGoes)
      if (!appending && this._camFromHere() && history.state && history.state.rvCam && !history.state.rvStep) {
        this._closeCamera(true);
        try {
          history.replaceState({ ...history.state, rvCam: false }, "");
          this._leftover = true;
        } catch {
          /* ignore */
        }
        return this._pickFiles("scan");
      }
      this._closeCamera();
      if (appending && this._form) this._setForm({ step: "review" });
      this._pickFiles("scan");
    }

    _renderCamera() {
      const c = this._cam;
      if (!c) return nothing;
      const n = c.shots.length;
      const another = this._camOther(c);
      const title = c.chat || another ? "Tirar foto" : "Digitalizar com IA";
      const [single, several, hint] = another ? ["foto", "fotos", "Enquadre e toque no botão"] : this._camText;
      return html`
        <div class="cam" role="dialog" aria-label=${title}>
          <video playsinline muted autoplay></video>
          ${c.flash ? html`<div class="cam-flash" .key=${c.flash}></div>` : nothing}
          <div class="cam-top">
            <button class="cam-btn" aria-label="Fechar" @click=${() => this._closeCamera()}>${icon("x")}</button>
            <span class="cam-title">${title}</span>
            ${c.torchOk
              ? html`<button class="cam-btn ${c.torch ? "on" : ""}" aria-label="Lanterna" @click=${() => this._toggleTorch()}>${icon("zap")}</button>`
              : html`<span class="cam-btn ghost"></span>`}
          </div>
          ${c.status === "error"
            ? html`<div class="cam-msg">
                ${icon("camera")}
                <p>${c.error}</p>
                <button class="btn primary" @click=${() => this._cameraFallback()}>${icon("image")}Escolher foto</button>
              </div>`
            : html`<div class="cam-frame"><i></i><i></i><i></i><i></i></div>
                <p class="cam-hint">${c.status === "starting" ? "Abrindo a câmera…" : n ? `${plural(n, single, several)}. Fotografe outra ou toque em Pronto.` : hint}</p>`}
          <div class="cam-bottom">
            <div class="cam-shots">${c.shots.slice(-3).map((s) => html`<img src=${s.url} alt="" width="44" height="44" decoding="async" />`)}${n > 3 ? html`<span>+${n - 3}</span>` : nothing}</div>
            <button class="cam-shutter" aria-label="Fotografar" ?disabled=${c.status !== "live"} @click=${() => this._shoot()}><span></span></button>
            <button class="cam-done" ?disabled=${!n} @click=${() => this._useShots()}>${icon("check")}Pronto${n ? ` (${n})` : ""}</button>
          </div>
        </div>
      `;
    }

    // ------------------------------------------------------------ as fotos escolhidas

    async _onFiles(ev) {
      // a PDF too (Escolher fotos ou PDF), as it is; one PDF goes alone
      const isPdf = (f) => f.type === "application/pdf" || /\.pdf$/i.test(f.name || "");
      let files = [...(ev.target.files || [])].filter((f) => !f.type || f.type.startsWith("image/") || isPdf(f));
      ev.target.value = "";
      const pdf = files.find(isPdf);
      if (pdf && files.length > 1) this._showToast(`Lendo só ${clip(pdf.name || "o primeiro", 40)}: um PDF de cada vez.`);
      if (pdf) files = [pdf];
      if (!files.length) return this._leftoverGoes();
      const opens = this._sheet !== APP.janelaIa && this._openIA("daqui");
      if (opens) await opens;
      const appending = this._form.step === "review";
      this._setForm({ step: "loading", error: null, loadingText: "Preparando as fotos…", prevStep: appending ? "review" : "pick" });
      const goesBack = (why) => this._sheet === APP.janelaIa && this._setForm(appending ? { step: "review", note: why } : { step: "pick", error: why });
      const images = [];
      let closed = 0; // a que o aparelho não entrega: só na nuvem, ou apagada depois de escolhida
      for (const file of files) {
        if (isPdf(file)) {
          const { files: got, error } = await chatFiles([file]);
          // o PDF que não serve (grande demais): a janela volta com o porquê
          if (!got[0]) return goesBack(error);
          images.push({ mime: "application/pdf", data: got[0].data, url: "", pdf: true, nome: got[0].nome });
        } else
          try {
            images.push(await prepareImage(file));
          } catch {
            closed++;
          }
      }
      const why = `Não consegui abrir ${plural(closed, "foto", "fotos")}. Se está só na nuvem, baixe no aparelho antes.`;
      if (!images.length) return goesBack(why);
      if (closed) this._showToast(why);
      this._readImages(images, appending);
    }

    /** Send photos to the AI. With `appending`, what is found is added to what is under review. */
    _readImages(images, appending) {
      if (this._sheet !== APP.janelaIa || !images.length) return;
      if (!appending) this._stepEnter(); // o Voltar volta para as opções
      const all = appending ? [...(this._form.images || []), ...images] : (this._releaseImages(), images);
      this._setForm({
        step: "loading",
        images: all,
        prevStep: appending ? "review" : "pick",
        loadingText: images.some((i) => i.pdf) ? "Lendo o PDF com IA…" : images.length > 1 ? `Lendo ${images.length} fotos com IA…` : "Lendo a foto com IA…",
      });
      this._runExtract({ images, appending });
    }

    _releaseImages() {
      const f = this._form;
      if (f && f.images) for (const img of [...f.images, f.foto || {}]) if (img.url) URL.revokeObjectURL(img.url);
    }

    /** O campo escondido de cada escolha: <início>-scan, <início>-photos… */
    _pickFiles(kind) {
      const input = this.renderRoot.querySelector(`#${APP.prefixo}-${kind === "scan" || kind === "ics" ? kind : "photos"}`);
      if (!input) return;
      input.value = "";
      input.click();
    }

    /**
     * The Home Assistant Android app (2026.10.x and older) drops selections made
     * with `multiple` and ignores `capture`, so it gets one photo at a time and
     * our own camera screen instead.
     */
    _isHaAndroid() {
      return /Home Assistant\//.test(navigator.userAgent) && /Android/.test(navigator.userAgent);
    }

    /** Whether this page may use the camera (not over http://: the browser and the HA app refuse it). */
    _camOk() {
      return !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
    }

    /**
     * Whether the Colar button can read what was copied: not over http:// (the browser has no clipboard
     * there), and not after this device refused it once. Without it, there is no Colar button (the field
     * takes a paste as always).
     */
    _clipOk() {
      return !!(navigator.clipboard && navigator.clipboard.readText) && !this._clipFailed;
    }

    async _pasteClipboard() {
      let t = "";
      try {
        t = await navigator.clipboard.readText();
      } catch {
        // refused (permission, or the app of Home Assistant): no Colar button from now on
        this._clipFailed = true;
        this._focusSheetText();
        this._showToast(`Este aparelho não deixa o ${APP.nome} ler o que foi copiado. Toque e segure no campo e escolha Colar.`);
        this.requestUpdate();
        return;
      }
      if (!t) {
        this._focusSheetText();
        this._showToast("Não há nada copiado.");
        return;
      }
      this._setForm({ text: t, error: null });
    }
  };
