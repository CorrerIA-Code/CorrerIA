/* Escolher, encolher e mandar fotos. */
import { API } from "../api/server.js";
import { D, houseNumber } from "../core/state.js";
import { $, $$, ANDROID_APP, MULTI_PICK, ic, src } from "../helpers/format.js";
import { ofHome } from "../shared/house.js";
import { draw, asText, html, chunks, travar } from "../shared/lit.js";
import { openDialog, requestClose, topEntry } from "./dialog.js";
import { dlgT } from "./item-row.js";
import { pastedFiles } from "../shared/pasted-files.js";

// ------------------------------------------------------------------ fotos: processamento e envio
export function loadImg(url) {
  return new Promise((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = () => rej(new Error("Não consegui abrir esta imagem. Use JPG ou PNG.")); im.src = url; });
}
export function toJpeg(img, max, q) {
  const w0 = img.width || img.naturalWidth, h0 = img.height || img.naturalHeight;
  const k = Math.min(1, max / Math.max(w0, h0));
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(w0 * k)); c.height = Math.max(1, Math.round(h0 * k));
  const g = c.getContext("2d");
  g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height);
  g.imageSmoothingQuality = "high";
  g.drawImage(img, 0, 0, c.width, c.height);
  return new Promise((res, rej) => c.toBlob((b) => (b ? res(b) : rej(new Error("Não consegui processar a foto."))), "image/jpeg", q));
}
// a tela fica num quadro da página do Home Assistant, e o app do Home Assistant no Android só baixa o que a página de cima pede: o
// link vai para lá e é clicado, como o Home Assistant faz com os backups (mesma origem, pelo ingress). Noutra origem, false: o
// link baixa sozinho
export function downloadHere(d, href, name) {
  const a = d.createElement("a");
  a.href = href; a.download = name; a.target = "_blank"; a.style.display = "none";
  d.body.appendChild(a); a.dispatchEvent(new MouseEvent("click")); d.body.removeChild(a);
}
export function downloadAtTop(href, name) { try { downloadHere(window.top.document, href, name); return true; } catch { return false; } }
// uma imagem em pé, como foi tirada: [a imagem, o que chamar quando acabar]
export async function opensPhoto(file) {
  try { const img = await createImageBitmap(file, { imageOrientation: "from-image" }); return [img, () => img.close()]; }
  catch {
    const url = URL.createObjectURL(file), release = () => URL.revokeObjectURL(url);
    try { return [await loadImg(url), release]; } catch (e) { release(); throw e; }
  }
}
export const b64 = (blob) => new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(String(r.result).split(",")[1]); r.onerror = () => rej(r.error); r.readAsDataURL(blob); });
export async function uploadPhoto(file) {
  if (!file || !/^image\//.test(file.type || "image/")) throw new Error("Escolha uma foto em JPG ou PNG.");
  let img, release;
  try { [img, release] = await opensPhoto(file); }
  catch (e) {
    if (/hei[cf]/i.test(file.type || "") || /\.hei[cf]$/i.test(file.name || "")) {
      throw new Error("Foto em HEIC, que o navegador não abre. Escolha outra ou desligue o HEIF nas configurações da câmera.");
    }
    throw e;
  }
  try {
    const full = await toJpeg(img, houseNumber("foto_lado"), 0.85);
    const thumb = await toJpeg(img, 480, 0.78);
    const res = await API.post("api/photos", { full: await b64(full), thumb: await b64(thumb) });
    if (window.INV_PHOTO_STORE) window.INV_PHOTO_STORE(res.file, full, thumb);
    return res.file;
  } finally { release(); }
}
let pickCb = null;
export function pickFiles(cb, { camera = false, multiple = true } = {}) {
  pickCb = cb;
  const inp = camera ? $("#pick-camera") : $("#pick-files");
  inp.multiple = multiple && !camera && MULTI_PICK;
  inp.value = "";
  inp.click();
}
// Tirar foto: no celular, a câmera do aparelho; no app do Home Assistant (Android), a câmera do próprio app
export function camera(cb, { max = 1, title = "Tirar foto" } = {}) {
  if (!ANDROID_APP) { pickFiles(cb, { camera: true }); return; }
  takePhotos({ max, title }).then((r) => {
    if (r === "pick") pickFiles(cb, { multiple: max > 1 });
    else if (r.length) cb(r);
  });
}
// Câmera em tela cheia: fotografa até `max` fotos e devolve os arquivos (ou "pick" para escolher da galeria)
function takePhotos({ max = 1, title = "Tirar foto" } = {}) {
  return new Promise((resolve) => {
    let stream = null, track = null, torch = false, out = [], shots = [];
    const stop = () => { if (stream) stream.getTracks().forEach((t) => t.stop()); stream = null; };
    const entry = openDialog({
      cls: "camera", label: title,
      html: html`<div class="cam">
          <video playsinline muted autoplay></video>
          <div class="cam-top"><button type="button" class="cam-btn" data-cam="close" aria-label="Fechar">${ic("close")}</button>
            <span class="cam-title">${title}</span><button type="button" class="cam-btn" data-cam="torch" aria-label="Lanterna" aria-pressed="false" hidden>${ic("flash")}</button></div>
          <div class="cam-mid"><p class="cam-hint" data-cam-hint>Abrindo a câmera…</p></div>
          <div class="cam-bottom"><div class="cam-shots" data-cam-shots></div>
            <button type="button" class="cam-shutter" data-cam="shoot" aria-label="Fotografar" disabled><span></span></button>
            ${max > 1 ? html`<button type="button" class="cam-done" data-cam="done" disabled>${ic("check", "sm")}Pronto</button>` : html`<span></span>`}</div>
        </div>`,
      onClose: () => { stop(); shots.forEach((u) => URL.revokeObjectURL(u)); resolve(out); },
    });
    const dlg = entry.dlg, video = $("video", dlg), hint = $("[data-cam-hint]", dlg), shoot = $('[data-cam="shoot"]', dlg), done = $('[data-cam="done"]', dlg);
    const finish = (r) => { out = r; requestClose(entry, { force: true }); };
    const fail = (msg) => {
      stop();
      draw(html`<div class="cam-msg">${ic("camera", "lg")}<p>${msg}</p><button type="button" class="btn primary" data-cam="pick">${ic("image")}Escolher fotos</button></div>`, $(".cam-mid", dlg));
      travar(shoot);
    };
    const md = navigator.mediaDevices;
    if (!md || !md.getUserMedia) {
      fail(window.isSecureContext === false ? "A câmera não abre aqui. Escolha uma foto." : "Este aparelho não deixa o InventarIA usar a câmera.");
    } else {
      md.getUserMedia({ audio: false, video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1440 } } }).then((st) => {
        if (!document.contains(dlg)) { st.getTracks().forEach((t) => t.stop()); return; }
        stream = st; track = st.getVideoTracks()[0];
        video.srcObject = st; video.play().catch(() => {});
        const caps = track && track.getCapabilities ? track.getCapabilities() : {};
        $('[data-cam="torch"]', dlg).hidden = !caps.torch;
        // O Fotografar só liga com a primeira imagem na tela: antes dela, o toque se perdia
        const turnsOn = () => { hint.textContent = ""; shoot.disabled = false; };
        if (video.videoWidth) turnsOn(); else video.addEventListener("loadedmetadata", turnsOn, { once: true });
      }).catch((err) => {
        if (!document.contains(dlg)) return;
        const n = (err && err.name) || "";
        fail(n === "NotAllowedError" || n === "SecurityError" ? `Sem permissão para a câmera. ${ofHome().camera} ou escolha uma foto.` : n === "NotReadableError" ? "A câmera está sendo usada por outro app. Você pode escolher uma foto." : "Não consegui abrir a câmera. Você pode escolher uma foto.");
      });
    }
    async function snap() {
      if (!video.videoWidth || shoot.disabled) return;
      travar(shoot);
      const scale = Math.min(1, 2000 / Math.max(video.videoWidth, video.videoHeight));
      const c = document.createElement("canvas");
      c.width = Math.round(video.videoWidth * scale); c.height = Math.round(video.videoHeight * scale);
      c.getContext("2d").drawImage(video, 0, 0, c.width, c.height);
      const blob = await new Promise((r) => c.toBlob(r, "image/jpeg", 0.9));
      if (!blob || !document.contains(dlg)) return;
      try { navigator.vibrate && navigator.vibrate(12); } catch { /* sem vibração */ }
      const file = new File([blob], `camera-${Date.now()}.jpg`, { type: "image/jpeg" });
      if (max <= 1) { finish([file]); return; }
      out.push(file);
      const url = URL.createObjectURL(blob); shots.push(url);
      const flash = document.createElement("div"); flash.className = "cam-flash"; $(".cam", dlg).append(flash); setTimeout(() => flash.remove(), 400);
      const n = out.length;
      draw(chunks([shots.slice(-3).map((u) => html`<img src="${u}" alt="" loading="lazy" decoding="async">`), n > 3 ? html`<span>+${n - 3}</span>` : ""]), $("[data-cam-shots]", dlg));
      done.disabled = false; draw(html`${ic("check", "sm")}Pronto (${n})`, done); // O ícone de certo fica depois da primeira foto
      shoot.disabled = n >= max;
      hint.textContent = n >= max ? "Limite de fotos deste item." : "";
    }
    dlg.addEventListener("click", async (e) => {
      const b = e.target.closest("[data-cam]");
      if (!b) return;
      const a = b.dataset.cam;
      if (a === "close") { out = []; requestClose(entry, { force: true }); }
      else if (a === "shoot") snap();
      else if (a === "done") finish(out);
      else if (a === "pick") finish("pick");
      else if (a === "torch" && track) {
        try { await track.applyConstraints({ advanced: [{ torch: !torch }] }); torch = !torch; b.setAttribute("aria-pressed", String(torch)); }
        catch { b.hidden = true; }
      }
    });
  });
}
["#pick-files", "#pick-camera"].forEach((s) => $(s).addEventListener("change", (e) => {
  const files = [...e.target.files];
  e.target.value = "";
  if (files.length && pickCb) pickCb(files);
}));
// Alguns seletores do Android devolvem a foto sem tipo: aceita e deixa a leitura da imagem decidir.
const IMG_EXT = /\.(jpe?g|png|webp|gif|bmp|heic|heif|avif)$/i;
export function imageFiles(list) { return [...(list || [])].filter((f) => /^image\//.test(f.type || "") || (!f.type && (IMG_EXT.test(f.name || "") || !/\.[a-z0-9]{2,5}$/i.test(f.name || "")))); }
export function wireDrop(entry, el, onFiles) {
  entry.onFiles = onFiles;
  el.addEventListener("dragover", (e) => { if ([...e.dataTransfer.types].includes("Files")) { e.preventDefault(); el.classList.add("over"); } });
  el.addEventListener("dragleave", (e) => { if (!el.contains(e.relatedTarget)) el.classList.remove("over"); });
  el.addEventListener("drop", (e) => { e.preventDefault(); el.classList.remove("over"); const f = [...(e.dataTransfer.files || [])]; if (f.length) onFiles(f); });
}
document.addEventListener("paste", (e) => {
  const top = topEntry();
  if (!top || !top.onFiles) return;
  const allItems = pastedFiles(e);
  const f = imageFiles(allItems).concat(top.pdfs ? allItems.filter((x) => x.type === "application/pdf") : []);
  if (f.length) { e.preventDefault(); top.onFiles(f); }
});

export function roomPhotoPicker(roomId, already = []) {
  const r = D.roomById.get(roomId);
  const photos = (r?.photos || []).filter((p) => !already.includes(p.file));
  return new Promise((resolve) => {
    let chosen = [];
    const entry = openDialog({
      cls: "modal wide", label: "Fotos do cômodo",
      html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("images", `Fotos de ${asText(r?.name || "cômodo")}`)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
          <div class="dlg-b">${photos.length ? html`<div class="pick">${photos.map((p, k) => html`<label><span class="nfce-ck"><input type="checkbox" class="nfce-chk" value="${p.file}" aria-label="${p.label || `Foto ${k + 1}`}"><span class="pk" aria-hidden="true">${ic("check", "sm")}</span></span><img src="${src(p.file)}" alt="" width="72" height="72" loading="lazy" decoding="async">${p.label ? html`<span>${p.label}</span>` : ""}</label>`)}</div>`
          : html`<p class="muted" style="margin:0">Este cômodo ainda não tem outras fotos.</p>`}</div>
          <div class="dlg-f"><button class="btn primary" data-ok disabled>${ic("check")}<span>Usar fotos</span></button></div></div>`,
      onClose: () => resolve(chosen),
    });
    const okBtn = $("[data-ok]", entry.dlg);
    entry.dlg.addEventListener("change", () => {
      const n = $$("input:checked", entry.dlg).length;
      okBtn.disabled = !n;
      // Só o nome muda; o ícone fica (o textContent no botão apagava o check)
      $("span", okBtn).textContent = n > 1 ? `Usar ${n} fotos` : "Usar foto";
    });
    entry.dlg.addEventListener("click", (e) => {
      if (e.target.closest("[data-x]")) requestClose(entry, { force: true });
      if (e.target.closest("[data-ok]")) { chosen = $$("input:checked", entry.dlg).map((i) => i.value); requestClose(entry, { force: true }); }
    });
  });
}
