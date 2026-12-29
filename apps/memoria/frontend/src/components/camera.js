// O que a câmera dentro do app (shared/camera.js) tem só no MemorIA. Mixed into <memoria-app>.
import { CameraBase } from "../shared/camera.js";
import { LADO_DA_FOTO } from "./photos.js";

export const CameraMixin = (Base) =>
  class extends CameraBase(Base) {
    get _camTexto() {
      return ["página", "páginas", "Enquadre a anotação e toque no botão"];
    }

    /** As fotos vão para dentro de uma folha (photos.js). */
    _camOutra({ folha }) {
      return folha ? { usa: (shots) => this._poeFotosNaFolha(shots, folha), escolhe: () => this._escolherFotoDaFolha(folha) } : null;
    }
    _camLado({ folha }) {
      return folha ? LADO_DA_FOTO : 0;
    }

    /** O navegador não deixa usar a câmera: direto para a escolha da foto. */
    _camSemCamera(outra, chat) {
      if (outra) return outra.escolhe();
      if (chat) return this._chatAttach("fotos");
      this._pickFiles("scan");
    }

    _camDaqui() {
      return this._sheet === "new";
    }

    _abreIA() {
      return this._openNew("pick");
    }
  };
