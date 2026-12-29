/* A câmera dentro do app. */
import { MAX_ANEXOS, poeAnexo } from "../api/chat.js";
import { noCelular } from "../core/events.js";
import { render } from "../core/render.js";
import { camTopo } from "../core/shared-html.js";
import { S } from "../core/state.js";
import { CAM, caixaCamera, desligarCamera, fotografar, ligarCamera, setCAM } from "../shared/camera.js";
import { desenhar, html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { $, ic } from "./icons.js";

/* ---------- Tirar foto: a câmera aqui dentro, como nos outros apps (em http não abre: dá para escolher a foto) */
export function abrirCamera() {
  fecharCamera(true);
  setCAM({ status: 'abrindo' });
  history.pushState({ tela: S.tela || '', cam: true, ...(S.cheia ? { cheia: 1 } : {}) }, '');
  return ligarCamera();
}
export function pintarCamera() {
  const ui = caixaCamera('Tirar foto');
  if (ui) desenhar(html`${camTopo('Tirar foto')}
      ${CAM.status === 'erro' ? html`<div class="cam-msg">${ic('camera')}<p>${CAM.erro}</p><button class="btn pri" data-a="cam-galeria">${ic('image', 'ic-s')}Tirar ou escolher foto</button></div>`
      : html`<div class="cam-meio"></div><p class="cam-dica">${CAM.status === 'abrindo' ? 'Abrindo a câmera…' : CAM.n ? `${CAM.n} ${CAM.n === 1 ? 'foto' : 'fotos'}. Tire outra ou toque em Pronto` : 'Enquadre e toque no botão'}</p>
      <div class="cam-baixo"><span class="cam-lado">${CAM.ult ? html`<img class="cam-ult" src="${CAM.ult}" alt="" width="52" height="52" decoding="async"><b class="cam-n">${CAM.n}</b>` : ''}</span><button class="cam-disparo" data-a="cam-foto" aria-label="Fotografar" ?disabled=${CAM.status !== 'ao-vivo'}><span></span></button>
        <span class="cam-lado">${CAM.n ? html`<button class="cam-pronto" data-a="cam-fechar">${ic('check', 'ic-s')}Pronto</button>` : ''}</span></div>`}`, ui);
}
export function fecharCamera(semHistorico) {
  if (!CAM) return;
  desligarCamera();
  if (!semHistorico && history.state && history.state.cam) history.back();
}
export function camFoto() {
  const b64 = fotografar(), agora = new Date();
  if (!b64) return;
  // A câmera fica aberta para a próxima; o Pronto (ou o X, ou o Voltar) fecha com as fotos tiradas
  if (!poeAnexo({ nome: `Foto ${agora.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}`, b64 })) return camPronto();
  CAM.n = (CAM.n || 0) + 1; CAM.ult = b64;
  render();
  if (S.ch.anexos.length >= MAX_ANEXOS) { toast(`Até ${MAX_ANEXOS} arquivos por mensagem.`); return camPronto(); }
  pintarCamera();
}
export function camPronto() {
  fecharCamera();
  render();
  if (!noCelular()) setTimeout(() => { const t = $('#ch-txt'); if (t) t.focus(); }, 60);
}
