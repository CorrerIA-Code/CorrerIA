/* A câmera dentro do app. */
import { MAX_ATTACHMENTS, putAttachment } from "../api/chat.js";
import { onCellphone } from "../core/events.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { CAM, cameraBox, camTop, disableCamera, takePhoto, startCamera, setCAM } from "../shared/camera.js";
import { draw, html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { $, ic } from "./icons.js";

/* ---------- Tirar foto: a câmera aqui dentro, como nos outros apps (em http não abre: dá para escolher a foto) */
export function openCamera() {
  closeCamera(true);
  setCAM({ status: 'abrindo' });
  history.pushState({ tela: S.tela || '', cam: true, ...(S.cheia ? { cheia: 1 } : {}) }, '');
  return startCamera();
}
export function renderCamera() {
  const ui = cameraBox('Tirar foto');
  if (ui) draw(html`${camTop('Tirar foto')}
      ${CAM.status === 'erro' ? html`<div class="cam-msg">${ic('camera')}<p>${CAM.erro}</p><button class="btn pri" data-a="cam-galeria">${ic('image', 'ic-s')}Tirar ou escolher foto</button></div>`
      : html`<div class="cam-middle"></div><p class="cam-tip">${CAM.status === 'abrindo' ? 'Abrindo a câmera…' : CAM.n ? `${CAM.n} ${CAM.n === 1 ? 'foto' : 'fotos'}. Tire outra ou toque em Pronto` : 'Enquadre e toque no botão'}</p>
      <div class="cam-below"><span class="cam-side">${CAM.ult ? html`<img class="cam-last" src="${CAM.ult}" alt="" width="52" height="52" decoding="async"><b class="cam-n">${CAM.n}</b>` : ''}</span><button class="cam-trigger" data-a="cam-foto" aria-label="Fotografar" ?disabled=${CAM.status !== 'ao-vivo'}><span></span></button>
        <span class="cam-side">${CAM.n ? html`<button class="cam-ready" data-a="cam-fechar">${ic('check', 'ic-s')}Pronto</button>` : ''}</span></div>`}`, ui);
}
export function closeCamera(noHistory) {
  if (!CAM) return;
  disableCamera();
  if (!noHistory && history.state && history.state.cam) history.back();
}
export function camPhoto() {
  const b64 = takePhoto(), now = new Date();
  if (!b64) return;
  // A câmera fica aberta para a próxima; o Pronto (ou o X, ou o Voltar) fecha com as fotos tiradas
  if (!putAttachment({ nome: `Foto ${now.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}`, b64 })) return camReady();
  CAM.n = (CAM.n || 0) + 1; CAM.ult = b64;
  render();
  if (S.ch.anexos.length >= MAX_ATTACHMENTS) { toast(`Até ${MAX_ATTACHMENTS} arquivos por mensagem.`); return camReady(); }
  renderCamera();
}
export function camReady() {
  closeCamera();
  render();
  if (!onCellphone()) setTimeout(() => { const t = $('#ch-txt'); if (t) t.focus(); }, 60);
}
