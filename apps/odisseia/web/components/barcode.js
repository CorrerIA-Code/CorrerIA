/* Ler o código de barras com a câmera, com uma foto ou digitado. */
import { buscarTMDB } from "../api/lists.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { decodificaEAN, eanValido } from "../shared/ean-reader.js";
import { desenhar, html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { ic } from "./icons.js";

/* ---------- o código de barras de um livro (o ISBN), pela câmera do app: o número vai para a busca. Sem o leitor do navegador (o
   iPhone, o Firefox, o computador), o leitor de EAN do EconomIA lê os quadros do vídeo; e a foto do código, que abre a câmera do celular
   também sem https */
export const COD = { aberto: false, fluxo: null, el: null, t: 0 };
export const camPode = () => !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
const ehISBN = c => /^97[89]\d{10}$/.test(c || '');
function leitorDoNavegador() {
  try { return 'BarcodeDetector' in window ? new window.BarcodeDetector({ formats: ['ean_13'] }) : null; } catch { return null; }
}
export function fecharCodigo() {
  clearTimeout(COD.t);
  if (COD.fluxo) COD.fluxo.getTracks().forEach(x => x.stop());
  if (COD.el) COD.el.remove();
  Object.assign(COD, { aberto: false, fluxo: null, el: null });
}
function achouCodigo(n) {
  S.add.q = n;
  S.add.res = null;
  history.back();  // fecha a câmera (o popstate) e a busca começa
  setTimeout(buscarTMDB, 60);
}
export async function lerCodigo() {  // só com a câmera ao vivo (o camPode): sem ela, o botão nem aparece
  try { COD.fluxo = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false }); } catch {
    toast('Não consegui abrir a câmera. Você pode escolher uma foto ou escrever o número do código.');
    return;
  }
  const el = document.createElement('div');
  el.className = 'cod-cam';
  desenhar(html`<video playsinline muted></video><div class="cod-guia"></div><p>Aponte para o código de barras do livro</p><button class="btn out" data-a="cod-fechar">${ic('x', 'ic-s')}Fechar</button>`, el);
  document.body.appendChild(el);
  Object.assign(COD, { aberto: true, el });
  history.pushState(Object.assign({}, history.state, { cod: 1 }), '');
  const v = el.querySelector('video');
  v.srcObject = COD.fluxo;
  const toca = v.play();  // sem esperar: o vídeo começa quando der
  if (toca && toca.catch) toca.catch(() => {});
  const det = leitorDoNavegador(), cv = document.createElement('canvas');
  const olhar = async () => {
    if (!COD.aberto) return;
    try {
      let c = null;
      if (det) c = (await det.detect(v)).map(x => String(x.rawValue || '')).find(ehISBN);
      else if (v.videoWidth) {  // sem o leitor do navegador: o quadro do vídeo pelo leitor daqui
        cv.width = v.videoWidth;
        cv.height = v.videoHeight;
        cv.getContext('2d').drawImage(v, 0, 0);
        c = decodificaEAN(cv, { lados: [800], tipos: [13] });
      }
      if (ehISBN(c)) { achouCodigo(c); return; }
    } catch { /* um quadro que não deu: o próximo */ }
    COD.t = setTimeout(olhar, det ? 250 : 400);
  };
  olhar();
}
// a foto do código de barras: o número vai para a busca
export async function lerFoto(arq) {
  const c = await codigoDaFoto(arq);
  if (!c) { toast('Não deu para ler o código na foto: chegue mais perto, com luz, ou escreva o número que fica embaixo dele.'); return; }
  if (!ehISBN(c)) { toast('Esse código não é de um livro: o ISBN começa com 978 ou 979.'); return; }
  S.add.q = c;
  S.add.res = null;
  render();
  buscarTMDB();
}
function codigoDaFoto(arq) {
  return new Promise(ok => {
    const url = URL.createObjectURL(arq), img = new Image();
    const fim = r => { URL.revokeObjectURL(url); ok(r); };
    img.onload = async () => {
      const det = leitorDoNavegador();
      try {
        const c = det && (await det.detect(img)).map(x => String(x.rawValue || '')).find(eanValido);
        if (c) { fim(c); return; }
      } catch { /* o leitor do navegador não deu: o daqui */ }
      fim(decodificaEAN(img, { tipos: [13] }));
    };
    img.onerror = () => fim(null);
    img.src = url;
  });
}
