/* A câmera dentro do app. */
import { $ } from "../core/constants.js";
import { plural } from "../helpers/format.js";
import { CAM, cameraBox, camTop, disableCamera, takePhoto, startCamera, setCAM } from "../shared/camera.js";
import { draw, html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { ic } from "./date-field.js";
import { chooseFile, jpgImage } from "./photos.js";
import { markHist, level, backHist } from "./sheet.js";

/* --------- Digitalizar com IA: a câmera aqui dentro, como no ResolvIA (várias páginas viram uma leitura só) */
const CAM_MAX = 4;
export function openCamera(onUse, code) {
  closeCamera(true);
  setCAM({ status: 'abrindo', fotos: [], luz: false, temLuz: false, aoUsar: onUse, codigo: !!code, h: level() + 1 });
  markHist(CAM.h);
  return startCamera(code ? ['cole o código.', 'colar o código.'] : undefined);
}
export function renderCamera() {
  const ui = cameraBox(CAM && CAM.codigo ? 'Ler o código' : 'Digitalizar com IA');
  if (!ui) return;
  const c = CAM, n = c.fotos.length, title = c.codigo ? 'Ler o código' : 'Digitalizar com IA';
  draw(html`${camTop(title, c.temLuz ? html`<button class="cam-btn${c.luz ? ' on' : ''}" data-a="cam-luz" aria-label="Lanterna" aria-pressed="${c.luz}">${ic('zap')}</button>` : undefined)}
    ${c.status === 'erro' ? html`<div class="cam-msg">${ic('camera')}<p>${c.erro}</p>${c.codigo ? '' : html`<button class="btn pri" data-a="cam-galeria">${ic('image')}Tirar ou escolher foto</button>`}</div>`
      : html`<div class="cam-moldura"><i></i><i></i><i></i><i></i></div>
    <p class="cam-dica">${c.status === 'abrindo' ? 'Abrindo a câmera…' : n ? `${plural(n, 'página', 'páginas')}. ${n < CAM_MAX ? 'Fotografe outra ou toque em Pronto.' : 'Toque em Pronto.'}` : c.codigo ? 'Enquadre o código de barras ou o QR Code' : 'Enquadre a fatura, a nota ou a lista e toque no botão'}</p>`}
    ${c.status === 'erro' || c.codigo ? '' : html`<div class="cam-baixo"><div class="cam-fotos">${c.fotos.slice(-3).map(f => html`<img src="${f}" alt="" width="44" height="44" decoding="async">`)}${n > 3 ? html`<span>+${n - 3}</span>` : ''}</div>
      <button class="cam-disparo" data-a="cam-foto" aria-label="Fotografar" ?disabled=${c.status !== 'ao-vivo' || n >= CAM_MAX}><span></span></button>
      <button class="cam-pronto" data-a="cam-pronto" ?disabled=${!n}>${ic('check', 'ic-s')}Pronto${n ? ` (${n})` : ''}</button></div>`}`, ui);
}
export function closeCamera(noHistory) {
  if (!CAM) return;
  disableCamera();
  if (!noHistory) backHist(level());
}
export function camPhoto() {
  const photo = CAM && CAM.fotos.length < CAM_MAX && takePhoto();
  if (!photo) return;
  CAM.fotos.push(photo);
  const fl = document.createElement('div'); fl.className = 'cam-flash'; $('#camera').appendChild(fl); setTimeout(() => fl.remove(), 400);
  renderCamera();
}
export function camReady() {
  if (!CAM || !CAM.fotos.length) return;
  const { fotos: photos, aoUsar: onUse } = CAM;
  // a folha da leitura entra no lugar da câmera no histórico (sem voltar e avançar de novo)
  const h = CAM.h; closeCamera(true);
  onUse(photos);
  if (level() < h) backHist(level());
}
export async function camLight() {
  const tr = CAM && CAM.stream && CAM.stream.getVideoTracks()[0];
  if (!tr) return;
  try { await tr.applyConstraints({ advanced: [{ torch: !CAM.luz }] }); CAM.luz = !CAM.luz; } catch { CAM.temLuz = false; }
  renderCamera();
}
export function camGallery() {
  const onUse = CAM && CAM.aoUsar;
  closeCamera();
  if (!onUse) return;
  chooseFile('image/*', true).then(async f => {
    if (!f) return;
    try { onUse([await jpgImage(f)]); } catch (e) { toast(e.message); }
  });
}
