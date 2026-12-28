/* A câmera dentro do app: ligar, fotografar e desligar. */
/* global $, daCasa, ic, pintarCamera -- de cada app */
/* A câmera aqui dentro, como no ResolvIA. O CAM é o estado dela ({ status: 'abrindo', 'ao-vivo' ou 'erro', erro, stream, temLuz }), ou
   null, fechada; o pintarCamera de cada app desenha */
export let CAM = null;
export function setCAM(v) { return (CAM = v); }
export const camOk = () => !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
// semFoto: o que a pessoa faz sem ela, depois de «ou» e depois de «Você pode»
export async function ligarCamera(semFoto = ['escolha uma foto.', 'escolher uma foto.']) {
  const falhou = erro => { Object.assign(CAM, { status: 'erro', erro }); pintarCamera(); };
  pintarCamera();
  if (!camOk()) return falhou(window.isSecureContext === false ? 'A câmera não abre aqui. Escolha uma foto.' : 'Este navegador não deixa usar a câmera aqui. Dá para tirar a foto pelo celular e escolher.');
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1440 } } });
    if (!CAM) { stream.getTracks().forEach(t => t.stop()); return; }  // fechou enquanto abria
    const tr = stream.getVideoTracks()[0], pode = tr && tr.getCapabilities ? tr.getCapabilities() : {};
    Object.assign(CAM, { stream, status: 'ao-vivo', temLuz: !!pode.torch });
    pintarCamera();
    const v = $('#camera video');
    if (v) { v.srcObject = stream; v.play().catch(() => {}); }
  } catch (e) {
    if (!CAM) return;
    const negado = e && (e.name === 'NotAllowedError' || e.name === 'SecurityError');
    falhou(negado ? `Sem permissão para usar a câmera. ${daCasa().camera}, ou ${semFoto[0]}` : `Não consegui abrir a câmera. Você pode ${semFoto[1]}`);
  }
}
// a caixa da câmera na página (o vídeo e, por cima, o cam-ui), ou null com ela fechada
export function caixaCamera(titulo) {
  let el = $('#camera');
  if (!CAM) { if (el) el.remove(); return null; }
  if (!el) {
    el = document.createElement('div');
    el.id = 'camera'; el.className = 'cam'; el.setAttribute('role', 'dialog');
    el.innerHTML = '<video playsinline muted autoplay></video><div class="cam-ui"></div>';
    document.body.appendChild(el);
  }
  el.setAttribute('aria-label', titulo);
  return $('.cam-ui', el);
}
export const camTopo = (titulo, direita = '<span class="cam-btn vazio"></span>') => `<div class="cam-top"><button class="cam-btn" data-a="cam-fechar" aria-label="Fechar">${ic('x')}</button><span class="cam-titulo">${titulo}</span>${direita}</div>`;
export function desligarCamera() {
  if (CAM.stream) CAM.stream.getTracks().forEach(t => t.stop());
  CAM = null;
  pintarCamera();
}
// a foto do que está no vídeo, em JPEG (data:), com o lado maior de 1600; null se ainda não há imagem
export function fotografar() {
  const v = $('#camera video');
  if (!CAM || !v || !v.videoWidth) return null;
  const k = Math.min(1, 1600 / Math.max(v.videoWidth, v.videoHeight)), cv = document.createElement('canvas');
  cv.width = Math.round(v.videoWidth * k); cv.height = Math.round(v.videoHeight * k);
  cv.getContext('2d').drawImage(v, 0, 0, cv.width, cv.height);
  try { if (navigator.vibrate) navigator.vibrate(15); } catch { /* ok */ }
  return cv.toDataURL('image/jpeg', 0.86);
}
