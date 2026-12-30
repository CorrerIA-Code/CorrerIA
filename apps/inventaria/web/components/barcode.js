/* Ler o código de barras com a câmera, com uma foto ou digitado. */
import { $, COARSE, cursorNo, ic } from "../helpers/format.js";
import { html } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { openDialog, requestClose } from "./dialog.js";
import { dlgT, oti } from "./item-row.js";

export const readCodes = () => typeof window.BarcodeDetector === "function" && !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
// o leitor do navegador com os formatos pedidos que ele tem
export async function readerOf(formats) {
  const has = window.BarcodeDetector.getSupportedFormats ? await window.BarcodeDetector.getSupportedFormats() : formats;
  return new window.BarcodeDetector({ formats: formats.filter((f) => has.includes(f)) });
}
export const openCamera = () => navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
/* A janela do Ler código de barras: a câmera, onde o navegador lê códigos, e o campo para os números ou o link do QR Code. O
   gs1.js entende o código de sempre e os novos, com a validade e o lote. Devolve {ean, validade, lote, serie} ou null. */
export function readCode() {
  return new Promise((resolve) => {
    let out = null, stream = null, timer = 0, found = null, times = 0;
    const stop = () => { clearTimeout(timer); if (stream) stream.getTracks().forEach((t) => t.stop()); stream = null; };
    const entry = openDialog({
      cls: "modal narrow", label: "Ler código de barras",
      html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("scan-barcode", "Ler código de barras")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
          <form class="dlg-b nfce-body" data-cod novalidate autocomplete="off">
            <div class="code-upper" data-cod-alto hidden><div class="nfce-qr-box" data-cod-cam hidden><video playsinline muted autoplay></video></div>
              <p class="help" data-cod-msg role="status"></p></div>
            <div class="field"><label for="code-txt">${oti("scan")}Números do código ou link do QR Code</label><input id="code-txt" class="input" maxlength="400" spellcheck="false" enterkeyhint="done" aria-describedby="err-code-txt">
              <p id="err-code-txt" class="err" hidden></p></div>
          </form>
          <div class="dlg-f"><button type="button" class="btn primary" data-ok>${ic("check")}Usar código</button></div></div>`,
      onClose: () => { stop(); resolve(out); },
    });
    const dlg = entry.dlg, txt = $("#code-txt", dlg), err = $("#err-code-txt", dlg), cam = $("[data-cod-cam]", dlg), video = $("video", dlg);
    const says = (t) => { $("[data-cod-msg]", dlg).textContent = t; $("[data-cod-alto]", dlg).hidden = false; };
    const use = (c) => { out = c; requestClose(entry, { force: true }); };
    const useTxt = () => {
      const c = window.gs1.ler(txt.value);
      if (c) { use(c); return; }
      err.textContent = txt.value.trim() ? "Este código não é de um produto. Confira os números." : "Escreva os números ou cole o link do QR Code.";
      err.hidden = false;
      refuse(txt);
    };
    txt.addEventListener("input", () => { err.hidden = true; });
    $("[data-cod]", dlg).addEventListener("submit", (e) => { e.preventDefault(); useTxt(); });
    dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry, { force: true }); else if (e.target.closest("[data-ok]")) useTxt(); });
    if (!COARSE) cursorNo(txt);
    if (!readCodes()) { if (COARSE) says("Este navegador não lê códigos pela câmera."); return; }
    says("Abrindo a câmera…");
    const lookAt = async (reader) => {
      if (!stream) return;
      if (video.readyState >= 2) {
        try {
          const vi = (await reader.detect(video)).map((x) => x.rawValue), c = window.gs1.melhor(vi);
          if (!stream) return; // fechou enquanto lia
          if (c && (!found || (c.validade && !found.validade))) found = c;
          if (!found && vi.length) says("Este código não é de um produto.");
        } catch { /* um quadro ruim: o próximo lê */ }
        // só com o número do produto, mais três olhadas: a embalagem pode ter também o código com a validade
        if (found && (found.validade || ++times > 3)) { try { navigator.vibrate && navigator.vibrate(12); } catch { /* sem vibração */ } use(found); return; }
      }
      timer = setTimeout(() => lookAt(reader), 300);
    };
    (async () => {
      try {
        const reader = await readerOf(window.gs1.FORMATOS), st = await openCamera();
        if (!document.contains(dlg)) { st.getTracks().forEach((t) => t.stop()); return; }
        stream = st; video.srcObject = st; video.play().catch(() => {}); cam.hidden = false;
        says("Aponte para o código de barras ou o QR Code da embalagem.");
        lookAt(reader);
      } catch (e) {
        says(e && e.name === "NotAllowedError" ? "A câmera está bloqueada. Libere nas permissões do app ou escreva os números." : "Não consegui abrir a câmera. Escreva os números.");
      }
    })();
  });
}
