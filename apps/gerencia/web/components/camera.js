/* A câmera dentro do app. */
import { $ } from "../core/constants.js";
import { camTopo } from "../core/shared-html.js";
import { plural } from "../helpers/format.js";
import { CAM, caixaCamera, desligarCamera, fotografar, ligarCamera, setCAM } from "../shared/camera.js";
import { desenhar, html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { ic, icTexto } from "./date-field.js";
import { escolherArquivo, imagemJPG } from "./photos.js";
import { marcarHist, nivel, voltarHist } from "./sheet.js";

/* --------- Digitalizar com IA: a câmera aqui dentro, como no ResolvIA (várias páginas viram uma leitura só) */
const CAM_MAX = 4;
export function abrirCamera(aoUsar, codigo) {
  fecharCamera(true);
  setCAM({ status: 'abrindo', fotos: [], luz: false, temLuz: false, aoUsar, codigo: !!codigo, h: nivel() + 1 });
  marcarHist(CAM.h);
  return ligarCamera(codigo ? ['cole o código.', 'colar o código.'] : undefined);
}
export function pintarCamera() {
  const ui = caixaCamera(CAM && CAM.codigo ? 'Ler o código' : 'Digitalizar com IA');
  if (!ui) return;
  const c = CAM, n = c.fotos.length, titulo = c.codigo ? 'Ler o código' : 'Digitalizar com IA';
  desenhar(html`${camTopo(titulo, c.temLuz ? `<button class="cam-btn${c.luz ? ' on' : ''}" data-a="cam-luz" aria-label="Lanterna" aria-pressed="${c.luz}">${icTexto('zap')}</button>` : undefined)}
    ${c.status === 'erro' ? html`<div class="cam-msg">${ic('camera')}<p>${c.erro}</p>${c.codigo ? '' : html`<button class="btn pri" data-a="cam-galeria">${ic('image')}Tirar ou escolher foto</button>`}</div>`
      : html`<div class="cam-moldura"><i></i><i></i><i></i><i></i></div>
    <p class="cam-dica">${c.status === 'abrindo' ? 'Abrindo a câmera…' : n ? `${plural(n, 'página', 'páginas')}. ${n < CAM_MAX ? 'Fotografe outra ou toque em Pronto.' : 'Toque em Pronto.'}` : c.codigo ? 'Enquadre o código de barras ou o QR Code' : 'Enquadre a fatura, a nota ou a lista e toque no botão'}</p>`}
    ${c.status === 'erro' || c.codigo ? '' : html`<div class="cam-baixo"><div class="cam-fotos">${c.fotos.slice(-3).map(f => html`<img src="${f}" alt="" width="44" height="44" decoding="async">`)}${n > 3 ? html`<span>+${n - 3}</span>` : ''}</div>
      <button class="cam-disparo" data-a="cam-foto" aria-label="Fotografar" ?disabled=${c.status !== 'ao-vivo' || n >= CAM_MAX}><span></span></button>
      <button class="cam-pronto" data-a="cam-pronto" ?disabled=${!n}>${ic('check', 'ic-s')}Pronto${n ? ` (${n})` : ''}</button></div>`}`, ui);
}
export function fecharCamera(semHistorico) {
  if (!CAM) return;
  desligarCamera();
  if (!semHistorico) voltarHist(nivel());
}
export function camFoto() {
  const foto = CAM && CAM.fotos.length < CAM_MAX && fotografar();
  if (!foto) return;
  CAM.fotos.push(foto);
  const fl = document.createElement('div'); fl.className = 'cam-flash'; $('#camera').appendChild(fl); setTimeout(() => fl.remove(), 400);
  pintarCamera();
}
export function camPronto() {
  if (!CAM || !CAM.fotos.length) return;
  const { fotos, aoUsar } = CAM;
  // a folha da leitura entra no lugar da câmera no histórico (sem voltar e avançar de novo)
  const h = CAM.h; fecharCamera(true);
  aoUsar(fotos);
  if (nivel() < h) voltarHist(nivel());
}
export async function camLuz() {
  const tr = CAM && CAM.stream && CAM.stream.getVideoTracks()[0];
  if (!tr) return;
  try { await tr.applyConstraints({ advanced: [{ torch: !CAM.luz }] }); CAM.luz = !CAM.luz; } catch { CAM.temLuz = false; }
  pintarCamera();
}
export function camGaleria() {
  const aoUsar = CAM && CAM.aoUsar;
  fecharCamera();
  if (!aoUsar) return;
  escolherArquivo('image/*', true).then(async f => {
    if (!f) return;
    try { aoUsar([await imagemJPG(f)]); } catch (e) { toast(e.message); }
  });
}
