/* Ler o código de barras com a câmera, com uma foto ou digitado. */
import { $, COARSE, cursorNo, ic } from "../helpers/format.js";
import { html } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { openDialog, requestClose } from "./dialog.js";
import { dlgT, oti } from "./item-row.js";

export const leCodigos = () => typeof window.BarcodeDetector === "function" && !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
// o leitor do navegador com os formatos pedidos que ele tem
export async function leitorDe(formatos) {
  const tem = window.BarcodeDetector.getSupportedFormats ? await window.BarcodeDetector.getSupportedFormats() : formatos;
  return new window.BarcodeDetector({ formats: formatos.filter((f) => tem.includes(f)) });
}
export const abrirCamera = () => navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
/* A janela do Ler código de barras: a câmera, onde o navegador lê códigos, e o campo para os números ou o link do QR Code. O
   gs1.js entende o código de sempre e os novos, com a validade e o lote. Devolve {ean, validade, lote, serie} ou null. */
export function lerCodigo() {
  return new Promise((resolve) => {
    let out = null, stream = null, timer = 0, achado = null, vezes = 0;
    const parar = () => { clearTimeout(timer); if (stream) stream.getTracks().forEach((t) => t.stop()); stream = null; };
    const entry = openDialog({
      cls: "modal narrow", label: "Ler código de barras",
      html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("scan-barcode", "Ler código de barras")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
          <form class="dlg-b nfce-corpo" data-cod novalidate autocomplete="off">
            <div class="cod-alto" data-cod-alto hidden><div class="nfce-qr-box" data-cod-cam hidden><video playsinline muted autoplay></video></div>
              <p class="help" data-cod-msg role="status"></p></div>
            <div class="field"><label for="cod-txt">${oti("scan")}Números do código ou link do QR Code</label><input id="cod-txt" class="input" maxlength="400" spellcheck="false" enterkeyhint="done" aria-describedby="err-cod-txt">
              <p id="err-cod-txt" class="err" hidden></p></div>
          </form>
          <div class="dlg-f"><button type="button" class="btn primary" data-ok>${ic("check")}Usar código</button></div></div>`,
      onClose: () => { parar(); resolve(out); },
    });
    const dlg = entry.dlg, txt = $("#cod-txt", dlg), err = $("#err-cod-txt", dlg), cam = $("[data-cod-cam]", dlg), video = $("video", dlg);
    const diz = (t) => { $("[data-cod-msg]", dlg).textContent = t; $("[data-cod-alto]", dlg).hidden = false; };
    const usar = (c) => { out = c; requestClose(entry, { force: true }); };
    const usarTxt = () => {
      const c = window.gs1.ler(txt.value);
      if (c) { usar(c); return; }
      err.textContent = txt.value.trim() ? "Este código não é de um produto. Confira os números." : "Escreva os números ou cole o link do QR Code.";
      err.hidden = false;
      recusar(txt);
    };
    txt.addEventListener("input", () => { err.hidden = true; });
    $("[data-cod]", dlg).addEventListener("submit", (e) => { e.preventDefault(); usarTxt(); });
    dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry, { force: true }); else if (e.target.closest("[data-ok]")) usarTxt(); });
    if (!COARSE) cursorNo(txt);
    if (!leCodigos()) { if (COARSE) diz("Este navegador não lê códigos pela câmera."); return; }
    diz("Abrindo a câmera…");
    const olhar = async (leitor) => {
      if (!stream) return;
      if (video.readyState >= 2) {
        try {
          const vi = (await leitor.detect(video)).map((x) => x.rawValue), c = window.gs1.melhor(vi);
          if (!stream) return; // fechou enquanto lia
          if (c && (!achado || (c.validade && !achado.validade))) achado = c;
          if (!achado && vi.length) diz("Este código não é de um produto.");
        } catch { /* um quadro ruim: o próximo lê */ }
        // só com o número do produto, mais três olhadas: a embalagem pode ter também o código com a validade
        if (achado && (achado.validade || ++vezes > 3)) { try { navigator.vibrate && navigator.vibrate(12); } catch { /* sem vibração */ } usar(achado); return; }
      }
      timer = setTimeout(() => olhar(leitor), 300);
    };
    (async () => {
      try {
        const leitor = await leitorDe(window.gs1.FORMATOS), st = await abrirCamera();
        if (!document.contains(dlg)) { st.getTracks().forEach((t) => t.stop()); return; }
        stream = st; video.srcObject = st; video.play().catch(() => {}); cam.hidden = false;
        diz("Aponte para o código de barras ou o QR Code da embalagem.");
        olhar(leitor);
      } catch (e) {
        diz(e && e.name === "NotAllowedError" ? "A câmera está bloqueada. Libere nas permissões do app ou escreva os números." : "Não consegui abrir a câmera. Escreva os números.");
      }
    })();
  });
}
