/* A câmera dentro do app: ligar, fotografar e desligar. */
import { buildElement, html } from "./lit.js";
/* global $, ofHome, ic, renderCamera -- de cada app */
/* A câmera aqui dentro, como no ResolvIA. O CAM é o estado dela ({ status: 'abrindo', 'ao-vivo' ou 'erro', erro, stream, temLuz }), ou
   null, fechada; o renderCamera de cada app desenha */
export let CAM = null;
export function setCAM(v) { return (CAM = v); }
export const camOk = () => !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
// semFoto: o que a pessoa faz sem ela, depois de «ou» e depois de «Você pode»
export async function startCamera(noPhoto = ['escolha uma foto.', 'escolher uma foto.']) {
  const mine = CAM;  // fechou enquanto abria, e talvez já abriu de novo: o CAM é outro
  const failed = error => { Object.assign(CAM, { status: 'erro', erro: error }); renderCamera(); };
  renderCamera();
  if (!camOk()) return failed(window.isSecureContext === false ? 'A câmera não abre aqui. Escolha uma foto.' : 'Este navegador não deixa usar a câmera aqui. Dá para tirar a foto pelo celular e escolher.');
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1440 } } });
    if (CAM !== mine) { stream.getTracks().forEach(t => t.stop()); return; }
    const tr = stream.getVideoTracks()[0], can = tr && tr.getCapabilities ? tr.getCapabilities() : {};
    Object.assign(CAM, { stream, status: 'ao-vivo', temLuz: !!can.torch });
    renderCamera();
    const v = $('#camera video');
    if (v) { v.srcObject = stream; v.play().catch(() => {}); }
  } catch (e) {
    if (CAM !== mine) return;
    const denied = e && (e.name === 'NotAllowedError' || e.name === 'SecurityError');
    failed(denied ? `Sem permissão para usar a câmera. ${ofHome().camera}, ou ${noPhoto[0]}` : `Não consegui abrir a câmera. Você pode ${noPhoto[1]}`);
  }
}
// a caixa da câmera na página (o vídeo e, por cima, o cam-ui), ou null com ela fechada
export function cameraBox(title) {
  let el = $('#camera');
  if (!CAM) { if (el) el.remove(); return null; }
  if (!el) {
    el = buildElement(html`<div id="camera" class="cam" role="dialog"><video playsinline muted autoplay></video><div class="cam-ui"></div></div>`);
    document.body.appendChild(el);
  }
  el.setAttribute('aria-label', title);
  return $('.cam-ui', el);
}
export const camTop = (title, right = html`<span class="cam-btn empty-text"></span>`) => html`<div class="cam-top"><button class="cam-btn" data-a="cam-fechar" aria-label="Fechar">${ic('x')}</button><span class="cam-heading">${title}</span>${right}</div>`;
export function disableCamera() {
  if (CAM.stream) CAM.stream.getTracks().forEach(t => t.stop());
  CAM = null;
  renderCamera();
}
// a foto do que está no vídeo, em JPEG (data:), com o lado maior de 1600; null se ainda não há imagem
export function takePhoto() {
  const v = $('#camera video');
  if (!CAM || !v || !v.videoWidth) return null;
  const k = Math.min(1, 1600 / Math.max(v.videoWidth, v.videoHeight)), cv = document.createElement('canvas');
  cv.width = Math.round(v.videoWidth * k); cv.height = Math.round(v.videoHeight * k);
  cv.getContext('2d').drawImage(v, 0, 0, cv.width, cv.height);
  try { if (navigator.vibrate) navigator.vibrate(15); } catch { /* ok */ }
  return cv.toDataURL('image/jpeg', 0.86);
}
