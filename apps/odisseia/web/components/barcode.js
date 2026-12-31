/* Ler o código de barras com a câmera, com uma foto ou digitado. */
import { searchTMDB } from "../api/lists.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { decodeEAN, validEan } from "../shared/ean-reader.js";
import { draw, html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { ic } from "./icons.js";

/* ---------- o código de barras de um livro (o ISBN), pela câmera do app: o número vai para a busca. Sem o leitor do navegador (o
   iPhone, o Firefox, o computador), o leitor de EAN do EconomIA lê os quadros do vídeo; e a foto do código, que abre a câmera do celular
   também sem https */
export const CODE_ID = { aberto: false, fluxo: null, el: null, t: 0 };
export const camCan = () => !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
const isISBN = c => /^97[89]\d{10}$/.test(c || '');
function browserReader() {
  try { return 'BarcodeDetector' in window ? new window.BarcodeDetector({ formats: ['ean_13'] }) : null; } catch { return null; }
}
export function closeCode() {
  clearTimeout(CODE_ID.t);
  if (CODE_ID.fluxo) CODE_ID.fluxo.getTracks().forEach(x => x.stop());
  if (CODE_ID.el) CODE_ID.el.remove();
  Object.assign(CODE_ID, { aberto: false, fluxo: null, el: null });
}
function foundCode(n) {
  S.add.q = n;
  S.add.res = null;
  history.back();  // fecha a câmera (o popstate) e a busca começa
  setTimeout(searchTMDB, 60);
}
let opening = false;  // pedida e ainda sem resposta: outro toque ligaria uma segunda câmera, que ninguém desliga
export async function readCode() {  // só com a câmera ao vivo (o camCan): sem ela, o botão nem aparece
  if (opening || CODE_ID.aberto) return;
  opening = true;
  try { CODE_ID.fluxo = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false }); } catch {
    toast('Não consegui abrir a câmera. Você pode escolher uma foto ou escrever o número do código.');
    return;
  } finally { opening = false; }
  const el = document.createElement('div');
  el.className = 'code-cam';
  draw(html`<video playsinline muted></video><div class="code-guide"></div><p>Aponte para o código de barras do livro</p><button class="btn out" data-a="cod-fechar">${ic('x', 'ic-s')}Fechar</button>`, el);
  document.body.appendChild(el);
  Object.assign(CODE_ID, { aberto: true, el });
  history.pushState(Object.assign({}, history.state, { cod: 1 }), '');
  const v = el.querySelector('video');
  v.srcObject = CODE_ID.fluxo;
  const plays = v.play();  // sem esperar: o vídeo começa quando der
  if (plays && plays.catch) plays.catch(() => {});
  const det = browserReader(), cv = document.createElement('canvas');
  const lookAt = async () => {
    if (!CODE_ID.aberto) return;
    try {
      let c = null;
      if (det) c = (await det.detect(v)).map(x => String(x.rawValue || '')).find(isISBN);
      else if (v.videoWidth) {  // sem o leitor do navegador: o quadro do vídeo pelo leitor daqui
        cv.width = v.videoWidth;
        cv.height = v.videoHeight;
        cv.getContext('2d').drawImage(v, 0, 0);
        c = decodeEAN(cv, { lados: [800], tipos: [13] });
      }
      if (isISBN(c)) { foundCode(c); return; }
    } catch { /* um quadro que não deu: o próximo */ }
    CODE_ID.t = setTimeout(lookAt, det ? 250 : 400);
  };
  lookAt();
}
// a foto do código de barras: o número vai para a busca
export async function readPhoto(file) {
  const c = await photoCode(file);
  if (!c) { toast('Não deu para ler o código na foto: chegue mais perto, com luz, ou escreva o número que fica embaixo dele.'); return; }
  if (!isISBN(c)) { toast('Esse código não é de um livro: o ISBN começa com 978 ou 979.'); return; }
  S.add.q = c;
  S.add.res = null;
  render();
  searchTMDB();
}
function photoCode(file) {
  return new Promise(ok => {
    const url = URL.createObjectURL(file), img = new Image();
    const end = r => { URL.revokeObjectURL(url); ok(r); };
    img.onload = async () => {
      const det = browserReader();
      try {
        const c = det && (await det.detect(img)).map(x => String(x.rawValue || '')).find(validEan);
        if (c) { end(c); return; }
      } catch { /* o leitor do navegador não deu: o daqui */ }
      end(decodeEAN(img, { tipos: [13] }));
    };
    img.onerror = () => end(null);
    img.src = url;
  });
}
